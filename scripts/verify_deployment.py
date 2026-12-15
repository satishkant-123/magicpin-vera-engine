#!/usr/bin/env python3
"""External end-to-end smoke test for the deployed public Vera service."""
from __future__ import annotations

import json
import sys
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent


def verify(base_url: str) -> None:
    base = base_url.rstrip("/")
    print(f"Verifying public deployment at: {base}")

    cat = json.loads((ROOT / "expanded/categories/dentists.json").read_text())
    merch = json.loads((ROOT / "expanded/merchants/m_001_drmeera_dentist_delhi.json").read_text())
    trg = json.loads((ROOT / "expanded/triggers/trg_001_research_digest_dentists.json").read_text())

    with httpx.Client(base_url=base, timeout=15.0) as client:
        # 1. GET /v1/healthz
        r_hz = client.get("/v1/healthz")
        assert r_hz.status_code == 200, f"healthz failed: {r_hz.status_code} {r_hz.text}"
        print("[PASS] GET /v1/healthz:", r_hz.json())

        # 2. GET /v1/metadata
        r_meta = client.get("/v1/metadata")
        assert r_meta.status_code == 200, f"metadata failed: {r_meta.status_code} {r_meta.text}"
        print("[PASS] GET /v1/metadata:", r_meta.json())

        # 3. POST /v1/context (category, merchant, trigger)
        for scope, cid, pl in [
            ("category", "dentists", cat),
            ("merchant", merch["merchant_id"], merch),
            ("trigger", trg["id"], trg),
        ]:
            r_ctx = client.post("/v1/context", json={
                "scope": scope,
                "context_id": cid,
                "version": 1,
                "payload": pl,
                "delivered_at": "2026-04-26T09:00:00Z",
            })
            assert r_ctx.status_code == 200 and r_ctx.json().get("accepted") is True, r_ctx.text
        print("[PASS] POST /v1/context accepted category, merchant, and trigger")

        # 4. POST /v1/tick (first tick sends, duplicate tick suppresses)
        r_t1 = client.post("/v1/tick", json={"now": "2026-04-26T10:30:00Z", "available_triggers": [trg["id"]]})
        assert r_t1.status_code == 200, r_t1.text
        actions = r_t1.json()["actions"]
        assert len(actions) == 1, f"Expected 1 action, got {actions}"
        conv_id = actions[0]["conversation_id"]
        print("[PASS] POST /v1/tick (1st):", actions[0]["body"][:100], "...")

        r_t2 = client.post("/v1/tick", json={"now": "2026-04-26T10:35:00Z", "available_triggers": [trg["id"]]})
        assert r_t2.status_code == 200 and r_t2.json()["actions"] == [], r_t2.text
        print("[PASS] POST /v1/tick (duplicate suppressed): []")

        # 5. POST /v1/reply
        r_rep = client.post("/v1/reply", json={
            "conversation_id": conv_id,
            "merchant_id": merch["merchant_id"],
            "customer_id": None,
            "from_role": "merchant",
            "message": "Yes, let's do it.",
            "received_at": "2026-04-26T10:40:00Z",
            "turn_number": 2,
        })
        assert r_rep.status_code == 200 and r_rep.json().get("action") == "send", r_rep.text
        print("[PASS] POST /v1/reply:", r_rep.json())

        # 6. POST /v1/teardown cleanup
        r_td = client.post("/v1/teardown")
        assert r_td.status_code == 200, r_td.text
        r_hz_after = client.get("/v1/healthz").json()
        assert r_hz_after["contexts_loaded"] == {"category": 0, "merchant": 0, "customer": 0, "trigger": 0}
        print("[PASS] POST /v1/teardown wiped smoke-test state:", r_hz_after)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python scripts/verify_deployment.py https://<public-host>")
        sys.exit(1)
    verify(sys.argv[1])
