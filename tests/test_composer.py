from __future__ import annotations

import copy
import glob
import json
from pathlib import Path

from bot import compose
from app.engine.message_validator import validate_composed_message
from app.engine.context_resolver import resolve_from_dicts
from app.utils.formatting import contains_url
from tests.conftest import load_category, load_customer, load_merchant, load_trigger

EXPANDED = Path(__file__).resolve().parent.parent / "expanded"


def test_all_seed_triggers_compose_validly():
    seed_triggers = json.loads((Path(__file__).resolve().parent.parent / "magicpin-ai-challenge/dataset/triggers_seed.json").read_text())["triggers"]
    for trg in seed_triggers:
        merch = load_merchant(trg["merchant_id"])
        cat = load_category(merch["category_slug"])
        cust = load_customer(trg["customer_id"]) if trg.get("customer_id") else None
        out = compose(cat, merch, trg, cust)
        for k in ("body", "cta", "send_as", "suppression_key", "rationale"):
            assert k in out and out[k]
        assert not contains_url(out["body"])
        val = validate_composed_message(out, resolve_from_dicts(cat, merch, trg, cust))
        assert val.valid, f"Validation errors for {trg['id']}: {val.errors}"


def test_expired_offers_never_presented_as_active():
    cat = load_category("dentists")
    merch = load_merchant("m_001_drmeera_dentist_delhi")
    # Make all offers expired
    merch["offers"] = [{"id": "o_exp", "title": "Deep Cleaning @ ₹499", "status": "expired"}]
    trg = load_trigger("trg_003_recall_due_priya")
    cust = load_customer("c_001_priya_for_m001")
    out = compose(cat, merch, trg, cust)
    assert "499" not in out["body"]
    assert "Deep Cleaning" not in out["body"]


def test_missing_perf_and_zero_values_and_unicode():
    cat = load_category("salons")
    merch = load_merchant("m_004_glamour_salon_pune")
    merch["performance"] = {"window_days": 30, "views": 0, "calls": 0, "ctr": 0.0}
    merch["offers"] = []
    trg = load_trigger("trg_025_dormancy_glamour")
    out = compose(cat, merch, trg)
    assert out["body"]
    assert out["send_as"] == "vera"


def test_prompt_injection_and_taboo_sanitization():
    cat = load_category("dentists")
    merch = load_merchant("m_001_drmeera_dentist_delhi")
    trg = copy.deepcopy(load_trigger("trg_001_research_digest_dentists"))
    # Inject a taboo word into digest title
    cat["digest"][0]["title"] = "Guaranteed miracle cure for caries"
    out = compose(cat, merch, trg)
    # Validator must catch taboo and fall back safely without taboo words
    assert "guaranteed" not in out["body"].lower()
    assert "miracle" not in out["body"].lower()


def test_unknown_trigger_adaptive_composition():
    cat = load_category("restaurants")
    merch = load_merchant("m_006_southindiancafe_restaurant_bangalore")
    trg = {
        "id": "trg_unseen_01",
        "scope": "merchant",
        "kind": "delivery_surge_zone",
        "source": "external",
        "merchant_id": merch["merchant_id"],
        "customer_id": None,
        "payload": {"zone": "Indiranagar 100ft Rd", "demand_index": "1.4x", "peak_window": "12:30-2pm"},
        "urgency": 3,
        "suppression_key": "surge:m_006:indiranagar",
        "expires_at": "2026-05-10T00:00:00Z",
    }
    out = compose(cat, merch, trg)
    assert "Indiranagar 100ft Rd" in out["body"]
    assert "1.4x" in out["body"]
    assert out["send_as"] == "vera"
