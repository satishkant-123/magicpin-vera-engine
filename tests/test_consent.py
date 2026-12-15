from __future__ import annotations

import copy
from app.engine.context_resolver import resolve_from_dicts
from app.engine.eligibility import check_eligibility
from app.utils.time_utils import parse_iso_datetime
from tests.conftest import load_category, load_customer, load_merchant, load_trigger


NOW = parse_iso_datetime("2026-04-26T10:30:00Z")


def test_valid_consented_customer_recall():
    cat = load_category("dentists")
    merch = load_merchant("m_001_drmeera_dentist_delhi")
    trg = load_trigger("trg_003_recall_due_priya")
    cust = load_customer("c_001_priya_for_m001")
    res = check_eligibility(resolve_from_dicts(cat, merch, trg, cust), now_dt=NOW)
    assert res.eligible is True
    assert res.has_valid_consent is True


def test_missing_or_empty_consent_blocks_outreach():
    cat = load_category("pharmacies")
    merch = load_merchant("m_010_sunrisepharm_pharmacy_lucknow")
    cust = load_customer("c_015_anonymous_for_m010")
    trg = {
        "id": "trg_test_noconsent",
        "scope": "customer",
        "kind": "customer_lapsed_soft",
        "source": "internal",
        "merchant_id": merch["merchant_id"],
        "customer_id": cust["customer_id"],
        "payload": {"days_since_last_visit": 30},
        "urgency": 2,
        "suppression_key": "test:noconsent",
        "expires_at": "2026-06-01T00:00:00Z",
    }
    res = check_eligibility(resolve_from_dicts(cat, merch, trg, cust), now_dt=NOW)
    assert res.eligible is False


def test_appointment_consent_cannot_authorize_promotional_winback():
    cat = load_category("dentists")
    merch = load_merchant("m_001_drmeera_dentist_delhi")
    cust = copy.deepcopy(load_customer("c_001_priya_for_m001"))
    cust["consent"]["scope"] = ["appointment_reminders"]
    trg = {
        "id": "trg_promo_test",
        "scope": "customer",
        "kind": "customer_lapsed_hard",
        "source": "internal",
        "merchant_id": merch["merchant_id"],
        "customer_id": cust["customer_id"],
        "payload": {"days_since_last_visit": 180},
        "urgency": 2,
        "suppression_key": "promo:priya",
        "expires_at": "2026-06-01T00:00:00Z",
    }
    res = check_eligibility(resolve_from_dicts(cat, merch, trg, cust), now_dt=NOW)
    assert res.eligible is False
    assert "consent_scope_mismatch" in (res.reason or "")


def test_future_dated_consent_and_merchant_mismatch_blocked():
    cat = load_category("dentists")
    merch = load_merchant("m_001_drmeera_dentist_delhi")
    trg = load_trigger("trg_003_recall_due_priya")
    cust = copy.deepcopy(load_customer("c_001_priya_for_m001"))
    cust["consent"]["opted_in_at"] = "2026-05-15"  # future relative to 2026-04-26
    res = check_eligibility(resolve_from_dicts(cat, merch, trg, cust), now_dt=NOW)
    assert res.eligible is False
    assert res.reason == "customer_future_dated_consent"

    # Wrong merchant_id on customer
    cust2 = copy.deepcopy(load_customer("c_001_priya_for_m001"))
    cust2["merchant_id"] = "m_002_bharat_dentist_mumbai"
    res2 = check_eligibility(resolve_from_dicts(cat, merch, trg, cust2), now_dt=NOW)
    assert res2.eligible is False
    assert res2.reason == "customer_merchant_mismatch"
