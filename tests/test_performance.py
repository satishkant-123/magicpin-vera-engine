from __future__ import annotations

import copy
import time
from concurrent.futures import ThreadPoolExecutor

from bot import compose
from tests.conftest import load_category, load_merchant, load_trigger


def test_concurrent_ticks_no_duplicate_sends(client):
    cat = load_category("dentists")
    m = load_merchant("m_001_drmeera_dentist_delhi")
    t = load_trigger("trg_001_research_digest_dentists")

    client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "merchant", "context_id": m["merchant_id"], "version": 1, "payload": m, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "trigger", "context_id": t["id"], "version": 1, "payload": t, "delivered_at": "2026-04-26T09:00:00Z"})

    def call_tick(_):
        return client.post("/v1/tick", json={"now": "2026-04-26T10:00:00Z", "available_triggers": [t["id"]]}).json()["actions"]

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(call_tick, range(12)))

    total_actions = sum(len(a) for a in results)
    assert total_actions == 1


def test_concurrent_context_updates_and_latency_targets(client):
    cat = load_category("restaurants")
    m = load_merchant("m_006_southindiancafe_restaurant_bangalore")
    t = load_trigger("trg_013_corporate_thali_planning")

    client.post("/v1/context", json={"scope": "category", "context_id": "restaurants", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "merchant", "context_id": m["merchant_id"], "version": 1, "payload": m, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "trigger", "context_id": t["id"], "version": 1, "payload": t, "delivered_at": "2026-04-26T09:00:00Z"})

    # Latency checks
    t0 = time.perf_counter()
    assert client.get("/v1/healthz").status_code == 200
    health_ms = (time.perf_counter() - t0) * 1000.0
    assert health_ms < 100.0

    t1 = time.perf_counter()
    compose(cat, m, t)
    compose_ms = (time.perf_counter() - t1) * 1000.0
    assert compose_ms < 100.0

    t2 = time.perf_counter()
    tick_res = client.post("/v1/tick", json={"now": "2026-04-26T10:00:00Z", "available_triggers": [t["id"]]})
    tick_ms = (time.perf_counter() - t2) * 1000.0
    assert tick_res.status_code == 200
    assert tick_ms < 1000.0

    conv_id = tick_res.json()["actions"][0]["conversation_id"]
    t3 = time.perf_counter()
    rep_res = client.post("/v1/reply", json={
        "conversation_id": conv_id,
        "merchant_id": m["merchant_id"],
        "from_role": "merchant",
        "message": "Yes, go ahead!",
        "received_at": "2026-04-26T10:05:00Z",
        "turn_number": 2,
    })
    reply_ms = (time.perf_counter() - t3) * 1000.0
    assert rep_res.status_code == 200
    assert reply_ms < 1000.0

    # Concurrent version pushes (v2..v11) must converge cleanly to v11
    def push_v(ver: int):
        mv = copy.deepcopy(m)
        mv["performance"]["views"] = 12400 + ver
        return client.post("/v1/context", json={
            "scope": "merchant",
            "context_id": m["merchant_id"],
            "version": ver,
            "payload": mv,
            "delivered_at": "2026-04-26T10:10:00Z",
        }).status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = list(pool.map(push_v, range(2, 12)))
    assert all(c in (200, 409) for c in codes)
    # Sending v10 afterwards must be 409 stale_version with current_version=11
    stale = client.post("/v1/context", json={
        "scope": "merchant",
        "context_id": m["merchant_id"],
        "version": 10,
        "payload": m,
        "delivered_at": "2026-04-26T10:11:00Z",
    })
    assert stale.status_code == 409
    assert stale.json()["current_version"] == 11
