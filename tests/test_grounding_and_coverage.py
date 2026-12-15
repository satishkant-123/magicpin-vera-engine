from __future__ import annotations

import copy
import subprocess
import sys
from pathlib import Path

from bot import compose
from app.engine.context_resolver import resolve_from_dicts
from app.engine.eligibility import check_eligibility
from app.engine.message_validator import validate_composed_message
from app.engine.whatsapp_templates import TEMPLATE_REGISTRY, normalize_template
from app.utils.time_utils import parse_iso_datetime
from tests.conftest import load_category, load_customer, load_merchant, load_trigger

ROOT = Path(__file__).resolve().parent.parent


def test_validator_rejects_fabricated_claims():
    cat = load_category("dentists")
    merch = load_merchant("m_001_drmeera_dentist_delhi")
    trg = load_trigger("trg_001_research_digest_dentists")
    ctx = resolve_from_dicts(cat, merch, trg)

    base = {
        "cta": "binary_yes_no",
        "send_as": "vera",
        "suppression_key": "research:dentists:2026-W17",
        "rationale": "Test validation",
    }

    # 1. Fabricated price not in contexts (₹888)
    r_price = validate_composed_message({**base, "body": "Dr. Meera, launch Cleaning @ ₹888?"}, ctx)
    assert not r_price.valid and any("ungrounded_price" in e for e in r_price.errors)

    # 2. Fabricated percentage not in contexts (77%)
    r_pct = validate_composed_message({**base, "body": "Dr. Meera, this boosts visits by 77%?"}, ctx)
    assert not r_pct.valid and any("ungrounded_percentage" in e for e in r_pct.errors)

    # 3. Fabricated statistic count not in contexts (4,321)
    r_num = validate_composed_message({**base, "body": "Dr. Meera, 4,321 patients searched today?"}, ctx)
    assert not r_num.valid and any("ungrounded_number" in e for e in r_num.errors)

    # 4. Fabricated URL
    r_url = validate_composed_message({**base, "body": "Dr. Meera, read https://fake-url.example.com?"}, ctx)
    assert not r_url.valid and "url_not_allowed_in_body" in r_url.errors

    # 5. False execution claim
    r_exec = validate_composed_message({**base, "body": "Dr. Meera, I have updated your Google profile?"}, ctx)
    assert not r_exec.valid and any("false_execution_claim" in e for e in r_exec.errors)

    # 6. Expired offer referenced as active
    r_exp = validate_composed_message({**base, "body": "Dr. Meera, promote Deep Cleaning @ ₹499?"}, ctx)
    assert not r_exp.valid and any("non_active_offer_referenced" in e for e in r_exp.errors)

    # 7. Internal jargon leaked
    r_jarg = validate_composed_message({**base, "body": "Dr. Meera, checking suppression_key for you?"}, ctx)
    assert not r_jarg.valid and any("internal_jargon" in e for e in r_jarg.errors)


def test_active_customer_blocked_for_lapsed_trigger():
    cat = load_category("dentists")
    merch = load_merchant("m_001_drmeera_dentist_delhi")
    cust = copy.deepcopy(load_customer("c_002_rohit_for_m001"))  # state == "active"
    cust["consent"]["scope"] = ["promotional_offers"]
    trg = {
        "id": "trg_lapse_active",
        "scope": "customer",
        "kind": "customer_lapsed_soft",
        "source": "internal",
        "merchant_id": merch["merchant_id"],
        "customer_id": cust["customer_id"],
        "payload": {"placeholder": False},
        "urgency": 2,
        "suppression_key": "lapse:rohit",
        "expires_at": "2026-06-01T00:00:00Z",
    }
    res = check_eligibility(resolve_from_dicts(cat, merch, trg, cust), now_dt=parse_iso_datetime("2026-04-26T10:30:00Z"))
    assert res.eligible is False
    assert res.reason == "customer_not_lapsed"


def test_template_registry_and_process_level_determinism():
    for name in TEMPLATE_REGISTRY:
        norm_name, params = normalize_template(name, ["Dr. Meera", "Fact", "CTA"])
        assert norm_name == name
        assert len(params) == 3

    code = (
        "import json; from bot import compose; "
        "c=json.load(open('expanded/categories/dentists.json')); "
        "m=json.load(open('expanded/merchants/m_001_drmeera_dentist_delhi.json')); "
        "t=json.load(open('expanded/triggers/trg_001_research_digest_dentists.json')); "
        "print(json.dumps(compose(c,m,t), sort_keys=True))"
    )
    out_a = subprocess.check_output([sys.executable, "-c", code], cwd=str(ROOT), text=True).strip()
    out_b = subprocess.check_output([sys.executable, "-c", code], cwd=str(ROOT), text=True).strip()
    assert out_a == out_b
