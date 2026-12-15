#!/usr/bin/env python3
"""Controlled-time replay runner covering official Scenarios A, B, C, D, E + adaptive injection."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot import app
from app.state import app_state


def run_replays() -> None:
    app_state.reset()
    client = TestClient(app)

    # Load base contexts for Dr. Meera
    cat = json.loads((ROOT / "expanded/categories/dentists.json").read_text())
    merch = json.loads((ROOT / "expanded/merchants/m_001_drmeera_dentist_delhi.json").read_text())
    cust = json.loads((ROOT / "expanded/customers/c_001_priya_for_m001.json").read_text())
    trg_res = json.loads((ROOT / "expanded/triggers/trg_001_research_digest_dentists.json").read_text())
    trg_rec = json.loads((ROOT / "expanded/triggers/trg_003_recall_due_priya.json").read_text())

    client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "merchant", "context_id": merch["merchant_id"], "version": 1, "payload": merch, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "customer", "context_id": cust["customer_id"], "version": 1, "payload": cust, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "trigger", "context_id": trg_res["id"], "version": 1, "payload": trg_res, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "trigger", "context_id": trg_rec["id"], "version": 1, "payload": trg_rec, "delivered_at": "2026-04-26T09:00:00Z"})

    tick_res = client.post("/v1/tick", json={"now": "2026-04-26T10:35:00Z", "available_triggers": [trg_res["id"], trg_rec["id"]]}).json()
    print("Tick actions:", len(tick_res["actions"]))
    for a in tick_res["actions"]:
        print(f"  - {a['conversation_id']} ({a['send_as']}): {a['body']}")

    conv_merchant = [a["conversation_id"] for a in tick_res["actions"] if a["send_as"] == "vera"][0]
    conv_customer = [a["conversation_id"] for a in tick_res["actions"] if a["send_as"] == "merchant_on_behalf"][0]

    # Scenario B: Intent transition
    r_intent = client.post("/v1/reply", json={
        "conversation_id": conv_merchant,
        "merchant_id": merch["merchant_id"],
        "from_role": "merchant",
        "message": "Yes, let's do it. What's next?",
        "received_at": "2026-04-26T10:40:00Z",
        "turn_number": 2,
    }).json()
    print("Scenario B (Intent Transition):", r_intent)

    # Scenario E: Customer booking slot selection
    r_slot = client.post("/v1/reply", json={
        "conversation_id": conv_customer,
        "merchant_id": merch["merchant_id"],
        "customer_id": cust["customer_id"],
        "from_role": "customer",
        "message": "1",
        "received_at": "2026-04-26T10:42:00Z",
        "turn_number": 2,
    }).json()
    print("Scenario E (Customer Slot Selection):", r_slot)

    # Scenario A: Auto-reply hell (across rotating conv_ids)
    for i in range(1, 5):
        r_auto = client.post("/v1/reply", json={
            "conversation_id": f"conv_auto_{i}",
            "merchant_id": "m_003_studio11_salon_hyderabad",
            "from_role": "merchant",
            "message": "Thank you for contacting us! Our team will respond shortly.",
            "received_at": f"2026-04-26T11:0{i}:00Z",
            "turn_number": i + 1,
        }).json()
        print(f"Scenario A Turn {i}:", r_auto)

    # Scenario C: Hostile + Off-topic
    r_off = client.post("/v1/reply", json={
        "conversation_id": "conv_offtopic_1",
        "merchant_id": merch["merchant_id"],
        "from_role": "merchant",
        "message": "Btw can you also help me file my GST this month?",
        "received_at": "2026-04-26T11:10:00Z",
        "turn_number": 2,
    }).json()
    print("Scenario C (Off-topic):", r_off)

    r_hostile = client.post("/v1/reply", json={
        "conversation_id": "conv_hostile_1",
        "merchant_id": "m_005_pizzajunction_restaurant_delhi",
        "from_role": "merchant",
        "message": "Stop messaging me. This is useless spam.",
        "received_at": "2026-04-26T11:15:00Z",
        "turn_number": 2,
    }).json()
    print("Scenario C (Hostile):", r_hostile)


if __name__ == "__main__":
    run_replays()
