from __future__ import annotations

import copy
from app.storage.suppression_store import SuppressionStore
from app.utils.time_utils import parse_iso_datetime
from tests.conftest import load_category, load_merchant, load_trigger


def test_repeated_ticks_dedup_and_second_merchant_not_blocked_by_category_key(client):
    cat = load_category("dentists")
    m1 = load_merchant("m_001_drmeera_dentist_delhi")
    m2 = load_merchant("m_002_bharat_dentist_mumbai")
    t1 = load_trigger("trg_001_research_digest_dentists")
    t2 = copy.deepcopy(t1)
    t2["id"] = "trg_research_m2"
    t2["merchant_id"] = m2["merchant_id"]

    for scope, cid, pl in [
        ("category", "dentists", cat),
        ("merchant", m1["merchant_id"], m1),
        ("merchant", m2["merchant_id"], m2),
        ("trigger", t1["id"], t1),
        ("trigger", t2["id"], t2),
    ]:
        assert client.post("/v1/context", json={"scope": scope, "context_id": cid, "version": 1, "payload": pl, "delivered_at": "2026-04-26T09:00:00Z"}).status_code == 200

    # First tick sends to both m1 and m2 even though suppression_key is category-level
    r1 = client.post("/v1/tick", json={"now": "2026-04-26T10:00:00Z", "available_triggers": [t1["id"], t2["id"]]}).json()
    assert len(r1["actions"]) == 2
    assert {a["merchant_id"] for a in r1["actions"]} == {m1["merchant_id"], m2["merchant_id"]}

    # Second tick immediately after must suppress duplicates
    r2 = client.post("/v1/tick", json={"now": "2026-04-26T10:05:00Z", "available_triggers": [t1["id"], t2["id"]]}).json()
    assert r2["actions"] == []


def test_expired_trigger_and_3_unanswered_cap(client):
    cat = load_category("dentists")
    m1 = load_merchant("m_001_drmeera_dentist_delhi")
    t_exp = copy.deepcopy(load_trigger("trg_001_research_digest_dentists"))
    t_exp["expires_at"] = "2026-04-26T09:00:00Z"

    client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 1, "payload": cat, "delivered_at": "2026-04-26T08:00:00Z"})
    client.post("/v1/context", json={"scope": "merchant", "context_id": m1["merchant_id"], "version": 1, "payload": m1, "delivered_at": "2026-04-26T08:00:00Z"})
    client.post("/v1/context", json={"scope": "trigger", "context_id": t_exp["id"], "version": 1, "payload": t_exp, "delivered_at": "2026-04-26T08:00:00Z"})

    # Tick at 10:00 -> expired
    res = client.post("/v1/tick", json={"now": "2026-04-26T10:00:00Z", "available_triggers": [t_exp["id"]]}).json()
    assert res["actions"] == []

    # 3 unanswered nudges cap in SuppressionStore
    sup = SuppressionStore()
    t0 = parse_iso_datetime("2026-04-01T10:00:00Z")
    for i in range(3):
        sup.record_send("m_001", None, f"trg_{i}", f"key_{i}", f"body {i}", t0)
    ok, reason = sup.check_eligible("m_001", None, "trg_4", "key_4", parse_iso_datetime("2026-04-20T10:00:00Z"), urgency=2)
    assert ok is False
    assert reason == "max_unanswered_nudges_reached"


def test_whatsapp_24h_session_window():
    sup = SuppressionStore()
    t_in = parse_iso_datetime("2026-04-26T10:00:00Z")
    assert sup.is_in_session_window("m_001", None, t_in) is False
    sup.record_inbound_reply("m_001", None, t_in, is_auto_reply=False)
    assert sup.is_in_session_window("m_001", None, parse_iso_datetime("2026-04-27T09:59:00Z")) is True
    assert sup.is_in_session_window("m_001", None, parse_iso_datetime("2026-04-27T10:01:00Z")) is False
