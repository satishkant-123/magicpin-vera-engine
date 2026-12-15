from __future__ import annotations

import copy
from tests.conftest import load_category, load_customer, load_merchant, load_trigger


def test_healthz_and_metadata(client):
    r1 = client.get("/v1/healthz")
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["status"] == "ok"
    assert d1["contexts_loaded"] == {"category": 0, "merchant": 0, "customer": 0, "trigger": 0}

    r2 = client.get("/v1/metadata")
    assert r2.status_code == 200
    meta = r2.json()
    for k in ("team_name", "team_members", "model", "approach", "contact_email", "version", "submitted_at"):
        assert k in meta


def test_context_versioning_and_validation(client):
    cat = load_category("dentists")
    # Invalid scope -> 400
    bad_scope = client.post("/v1/context", json={
        "scope": "invalid_scope",
        "context_id": "dentists",
        "version": 1,
        "payload": cat,
        "delivered_at": "2026-04-26T10:00:00Z",
    })
    assert bad_scope.status_code == 400
    assert bad_scope.json()["reason"] == "invalid_scope"

    # Malformed JSON -> 400
    bad_json = client.post("/v1/context", data="{not-json", headers={"Content-Type": "application/json"})
    assert bad_json.status_code == 400

    # Missing required field -> 400 (not 422)
    missing = client.post("/v1/context", json={"scope": "category"})
    assert missing.status_code == 400

    # Oversized payload (>500KB) -> 400
    big_payload = {"slug": "dentists", "blob": "x" * (510 * 1024)}
    too_big = client.post("/v1/context", json={
        "scope": "category",
        "context_id": "dentists",
        "version": 1,
        "payload": big_payload,
        "delivered_at": "2026-04-26T10:00:00Z",
    })
    assert too_big.status_code == 400
    assert too_big.json()["reason"] == "payload_too_large"

    # Version 2 accepted
    r_v2 = client.post("/v1/context", json={
        "scope": "category",
        "context_id": "dentists",
        "version": 2,
        "payload": cat,
        "delivered_at": "2026-04-26T10:00:00Z",
    })
    assert r_v2.status_code == 200
    ack_v2 = r_v2.json()
    assert ack_v2["accepted"] is True

    # Same version 2 -> idempotent 200 with same ack_id & no overwrite
    cat_modified = copy.deepcopy(cat)
    cat_modified["display_name"] = "SHOULD_NOT_OVERWRITE"
    r_same = client.post("/v1/context", json={
        "scope": "category",
        "context_id": "dentists",
        "version": 2,
        "payload": cat_modified,
        "delivered_at": "2026-04-26T10:01:00Z",
    })
    assert r_same.status_code == 200
    assert r_same.json()["ack_id"] == ack_v2["ack_id"]

    # Lower version 1 -> 409 stale_version
    r_stale = client.post("/v1/context", json={
        "scope": "category",
        "context_id": "dentists",
        "version": 1,
        "payload": cat,
        "delivered_at": "2026-04-26T10:02:00Z",
    })
    assert r_stale.status_code == 409
    assert r_stale.json() == {"accepted": False, "reason": "stale_version", "current_version": 2}

    # Higher version 3 -> atomically replaces without merging old extra fields
    r_v3 = client.post("/v1/context", json={
        "scope": "category",
        "context_id": "dentists",
        "version": 3,
        "payload": cat,
        "delivered_at": "2026-04-26T10:03:00Z",
    })
    assert r_v3.status_code == 200
    assert r_v3.json()["ack_id"] != ack_v2["ack_id"]

    # Healthz reflects exact count
    assert client.get("/v1/healthz").json()["contexts_loaded"]["category"] == 1


def test_tick_edge_cases_and_action_cap_of_20(client):
    # Empty trigger list
    assert client.post("/v1/tick", json={"now": "2026-04-26T10:30:00Z", "available_triggers": []}).json() == {"actions": []}

    # Unknown trigger ID
    assert client.post("/v1/tick", json={"now": "2026-04-26T10:30:00Z", "available_triggers": ["trg_missing"]}).json() == {"actions": []}

    # Push 1 category, 25 merchants, 25 triggers -> cap at 20 actions
    cat = load_category("dentists")
    base_m = load_merchant("m_001_drmeera_dentist_delhi")
    base_t = load_trigger("trg_001_research_digest_dentists")
    client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})

    tids = []
    for i in range(1, 26):
        mid = f"m_cap_{i:02d}"
        m = copy.deepcopy(base_m)
        m["merchant_id"] = mid
        m["identity"]["name"] = f"Clinic {i}"
        tid = f"trg_cap_{i:02d}"
        t = copy.deepcopy(base_t)
        t["id"] = tid
        t["merchant_id"] = mid
        t["suppression_key"] = f"research:dentists:cap_{i}"
        client.post("/v1/context", json={"scope": "merchant", "context_id": mid, "version": 1, "payload": m, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "trigger", "context_id": tid, "version": 1, "payload": t, "delivered_at": "2026-04-26T09:00:00Z"})
        tids.append(tid)

    res = client.post("/v1/tick", json={"now": "2026-04-26T10:30:00Z", "available_triggers": tids})
    assert res.status_code == 200
    actions = res.json()["actions"]
    assert len(actions) == 20
    # Conversation IDs must all be unique
    assert len({a["conversation_id"] for a in actions}) == 20

    # Teardown wipes all state
    td = client.post("/v1/teardown")
    assert td.status_code == 200
    assert client.get("/v1/healthz").json()["contexts_loaded"] == {"category": 0, "merchant": 0, "customer": 0, "trigger": 0}


def test_reply_unknown_conversation_and_idempotency(client):
    payload = {
        "conversation_id": "conv_unseen_99",
        "merchant_id": "m_001_drmeera_dentist_delhi",
        "customer_id": None,
        "from_role": "merchant",
        "message": "Yes, let's proceed",
        "received_at": "2026-04-26T10:45:00Z",
        "turn_number": 2,
    }
    r1 = client.post("/v1/reply", json=payload)
    assert r1.status_code == 200
    assert r1.json()["action"] == "send"

    # Exact duplicate turn -> idempotent 200 identical output
    r2 = client.post("/v1/reply", json=payload)
    assert r2.status_code == 200
    assert r2.json() == r1.json()

    # Conflicting turn 2 with different message -> 409
    conflict = dict(payload)
    conflict["message"] = "Actually stop messaging me"
    r3 = client.post("/v1/reply", json=conflict)
    assert r3.status_code == 409
