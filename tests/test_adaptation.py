from __future__ import annotations

import copy
from tests.conftest import load_category, load_customer, load_merchant, load_trigger


def test_adaptive_new_research_and_perf_shift_and_offer_expiry(client):
    cat = load_category("dentists")
    m = load_merchant("m_001_drmeera_dentist_delhi")
    client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "merchant", "context_id": m["merchant_id"], "version": 1, "payload": m, "delivered_at": "2026-04-26T09:00:00Z"})

    # 1. Push v2 category with unseen digest item + trigger referencing it
    cat_v2 = copy.deepcopy(cat)
    cat_v2["digest"].append({
        "id": "d_unseen_999",
        "kind": "research",
        "title": "Laser desensitization reduces dentin hypersensitivity by 47%",
        "source": "IJDR May 2026, p.22",
        "trial_n": 680,
        "summary": "Split-mouth randomized trial across 4 Indian dental colleges.",
    })
    assert client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 2, "payload": cat_v2, "delivered_at": "2026-04-26T10:00:00Z"}).status_code == 200

    trg_new = {
        "id": "trg_unseen_research",
        "scope": "merchant",
        "kind": "research_digest",
        "source": "external",
        "merchant_id": m["merchant_id"],
        "customer_id": None,
        "payload": {"category": "dentists", "top_item_id": "d_unseen_999"},
        "urgency": 3,
        "suppression_key": "research:dentists:unseen_999",
        "expires_at": "2026-05-10T00:00:00Z",
    }
    client.post("/v1/context", json={"scope": "trigger", "context_id": trg_new["id"], "version": 1, "payload": trg_new, "delivered_at": "2026-04-26T10:01:00Z"})
    r1 = client.post("/v1/tick", json={"now": "2026-04-26T10:05:00Z", "available_triggers": [trg_new["id"]]}).json()
    assert len(r1["actions"]) == 1
    assert "IJDR May 2026" in r1["actions"][0]["body"]
    assert "47%" in r1["actions"][0]["body"]

    # 2. Performance shift + offer expiry
    m_v2 = copy.deepcopy(m)
    m_v2["performance"] = {
        "window_days": 30,
        "views": 3950,
        "calls": 8,
        "directions": 60,
        "ctr": 0.015,
        "delta_7d": {"views_pct": 0.12, "calls_pct": -0.55},
    }
    m_v2["offers"] = [{"id": "o_meera_001", "title": "Dental Cleaning @ ₹299", "status": "expired"}]
    client.post("/v1/context", json={"scope": "merchant", "context_id": m["merchant_id"], "version": 2, "payload": m_v2, "delivered_at": "2026-04-28T10:00:00Z"})

    trg_dip = {
        "id": "trg_new_dip",
        "scope": "merchant",
        "kind": "perf_dip",
        "source": "internal",
        "merchant_id": m["merchant_id"],
        "customer_id": None,
        "payload": {"metric": "calls", "delta_pct": -0.55, "window": "7d"},
        "urgency": 4,
        "suppression_key": "perf_dip:m_001:new_55",
        "expires_at": "2026-05-10T00:00:00Z",
    }
    client.post("/v1/context", json={"scope": "trigger", "context_id": trg_dip["id"], "version": 1, "payload": trg_dip, "delivered_at": "2026-04-28T10:01:00Z"})
    r2 = client.post("/v1/tick", json={"now": "2026-04-28T10:05:00Z", "available_triggers": [trg_dip["id"]]}).json()
    assert len(r2["actions"]) == 1
    body2 = r2["actions"][0]["body"]
    assert "55%" in body2
    assert "3,950" in body2
    assert "2,410" not in body2  # No stale views
    assert "Dental Cleaning @ ₹299" not in body2  # Expired offer must not appear as active


def test_adaptive_new_customer_and_consent_revocation(client):
    cat = load_category("salons")
    m = load_merchant("m_003_studio11_salon_hyderabad")
    client.post("/v1/context", json={"scope": "category", "context_id": "salons", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "merchant", "context_id": m["merchant_id"], "version": 1, "payload": m, "delivered_at": "2026-04-26T09:00:00Z"})

    new_cust = {
        "customer_id": "c_new_999",
        "merchant_id": m["merchant_id"],
        "identity": {"name": "Meghna", "phone_redacted": "<phone>", "language_pref": "hi-en mix"},
        "relationship": {"first_visit": "2025-12-01", "last_visit": "2026-01-15", "visits_total": 3, "services_received": ["hair_spa"]},
        "state": "lapsed_soft",
        "preferences": {"preferred_slots": "weekend_morning", "channel": "whatsapp", "reminder_opt_in": True},
        "consent": {"opted_in_at": "2025-12-01", "scope": ["recall_reminders", "promotional_offers"]},
    }
    trg = {
        "id": "trg_new_cust_recall",
        "scope": "customer",
        "kind": "recall_due",
        "source": "internal",
        "merchant_id": m["merchant_id"],
        "customer_id": "c_new_999",
        "payload": {"service_due": "hair_spa_refresh"},
        "urgency": 3,
        "suppression_key": "recall:c_new_999:v1",
        "expires_at": "2026-06-01T00:00:00Z",
    }
    client.post("/v1/context", json={"scope": "customer", "context_id": "c_new_999", "version": 1, "payload": new_cust, "delivered_at": "2026-04-26T10:00:00Z"})
    client.post("/v1/context", json={"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg, "delivered_at": "2026-04-26T10:00:00Z"})

    r1 = client.post("/v1/tick", json={"now": "2026-04-26T10:05:00Z", "available_triggers": [trg["id"]]}).json()
    assert len(r1["actions"]) == 1
    assert r1["actions"][0]["send_as"] == "merchant_on_behalf"
    assert "Meghna" in r1["actions"][0]["body"]

    # Revoke consent in v2 + new trigger -> must block
    revoked_cust = copy.deepcopy(new_cust)
    revoked_cust["preferences"]["reminder_opt_in"] = False
    revoked_cust["consent"]["scope"] = []
    client.post("/v1/context", json={"scope": "customer", "context_id": "c_new_999", "version": 2, "payload": revoked_cust, "delivered_at": "2026-04-28T10:00:00Z"})
    trg2 = copy.deepcopy(trg)
    trg2["id"] = "trg_new_cust_recall_2"
    trg2["suppression_key"] = "recall:c_new_999:v2"
    client.post("/v1/context", json={"scope": "trigger", "context_id": trg2["id"], "version": 1, "payload": trg2, "delivered_at": "2026-04-28T10:01:00Z"})

    r2 = client.post("/v1/tick", json={"now": "2026-04-28T10:05:00Z", "available_triggers": [trg2["id"]]}).json()
    assert r2["actions"] == []
