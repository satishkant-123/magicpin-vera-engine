from __future__ import annotations

import copy
from app.conversation.intent_classifier import classify_intent
from tests.conftest import load_category, load_customer, load_merchant, load_trigger


def test_intent_classifier_multilingual_and_negation():
    assert classify_intent("Yes, let's do it").intent == "ACTION_REQUEST"
    assert classify_intent("Yes, do it.").intent == "ACTION_REQUEST"
    assert classify_intent("Haan kar do").intent == "ACTION_REQUEST"
    assert classify_intent("Can you show me a draft?").intent == "ACTION_REQUEST"
    assert classify_intent("Mujhe magicpin se judna hai").intent == "ACTION_REQUEST"
    assert classify_intent("Yes, but not today.").intent == "REQUEST_WAIT"
    assert classify_intent("Yes, but only after Sunday.").intent == "REQUEST_WAIT"
    assert classify_intent("Haan, lekin abhi nahi.").intent == "REQUEST_WAIT"
    assert classify_intent("Why are my views decreasing?").intent == "PERFORMANCE_QUESTION"
    assert classify_intent("How much will it cost?").intent == "PRICE_QUESTION"
    assert classify_intent("I already have an offer running.").intent == "OBJECTION"
    assert classify_intent("I am interested in a different service.").intent == "DIFFERENT_SERVICE"
    assert classify_intent("I don't want to proceed.").intent == "REJECTION"
    assert classify_intent("Mat bhejo, stop messaging me").intent == "OPT_OUT"
    assert classify_intent("Stop sending me messages.").intent == "OPT_OUT"


def test_realistic_merchant_reply_suite(client):
    cat = load_category("dentists")
    m = load_merchant("m_001_drmeera_dentist_delhi")
    trg = load_trigger("trg_001_research_digest_dentists")
    client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "merchant", "context_id": m["merchant_id"], "version": 1, "payload": m, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg, "delivered_at": "2026-04-26T09:00:00Z"})
    tick = client.post("/v1/tick", json={"now": "2026-04-26T10:00:00Z", "available_triggers": [trg["id"]]}).json()
    conv_id = tick["actions"][0]["conversation_id"]

    # Turn 2: performance diagnostic question
    r2 = client.post("/v1/reply", json={
        "conversation_id": conv_id, "merchant_id": m["merchant_id"], "from_role": "merchant",
        "message": "Why are my views decreasing?", "received_at": "2026-04-26T10:05:00Z", "turn_number": 2,
    }).json()
    assert r2["action"] == "send"
    assert "2,410" in r2["body"] and "2.1%" in r2["body"]

    # Turn 3: pivot to different service
    r3 = client.post("/v1/reply", json={
        "conversation_id": conv_id, "merchant_id": m["merchant_id"], "from_role": "merchant",
        "message": "I am interested in a different service.", "received_at": "2026-04-26T10:06:00Z", "turn_number": 3,
    }).json()
    assert r3["action"] == "send"
    assert "Dental Cleaning @ ₹299" in r3["body"]

    # Turn 4: conditional wait
    r4 = client.post("/v1/reply", json={
        "conversation_id": conv_id, "merchant_id": m["merchant_id"], "from_role": "merchant",
        "message": "Yes, but only after Sunday.", "received_at": "2026-04-26T10:07:00Z", "turn_number": 4,
    }).json()
    assert r4["action"] == "wait"


def test_auto_reply_hell_across_different_conversation_ids(client):
    actions = []
    for i in range(1, 5):
        r = client.post("/v1/reply", json={
            "conversation_id": f"conv_auto_{i}",
            "merchant_id": "m_001_drmeera_dentist_delhi",
            "from_role": "merchant",
            "message": "Thank you for contacting us! Our team will respond shortly.",
            "received_at": f"2026-04-26T10:0{i}:00Z",
            "turn_number": i + 1,
        })
        assert r.status_code == 200
        actions.append(r.json()["action"])
    # Ends no later than 3rd repeated canned response
    assert "end" in actions[:3]


def test_intent_transition_and_expired_offer_check(client):
    cat = load_category("dentists")
    m = load_merchant("m_001_drmeera_dentist_delhi")
    cust = load_customer("c_001_priya_for_m001")
    trg = load_trigger("trg_003_recall_due_priya")

    client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "merchant", "context_id": m["merchant_id"], "version": 1, "payload": m, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "customer", "context_id": cust["customer_id"], "version": 1, "payload": cust, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg, "delivered_at": "2026-04-26T09:00:00Z"})

    tick_res = client.post("/v1/tick", json={"now": "2026-04-26T10:00:00Z", "available_triggers": [trg["id"]]}).json()
    conv_id = tick_res["actions"][0]["conversation_id"]

    # Expire the offered Dental Cleaning @ ₹299 before customer accepts
    m_v2 = copy.deepcopy(m)
    m_v2["offers"] = [{"id": "o_meera_001", "title": "Dental Cleaning @ ₹299", "status": "expired"}]
    client.post("/v1/context", json={"scope": "merchant", "context_id": m["merchant_id"], "version": 2, "payload": m_v2, "delivered_at": "2026-04-26T10:05:00Z"})

    r = client.post("/v1/reply", json={
        "conversation_id": conv_id,
        "merchant_id": m["merchant_id"],
        "customer_id": cust["customer_id"],
        "from_role": "customer",
        "message": "Yes please book it",
        "received_at": "2026-04-26T10:10:00Z",
        "turn_number": 2,
    }).json()
    assert r["action"] == "send"
    assert "no longer active" in r["body"].lower()


def test_hostile_opt_out_blocks_future_ticks(client):
    cat = load_category("restaurants")
    m = load_merchant("m_005_pizzajunction_restaurant_delhi")
    trg = load_trigger("trg_011_review_theme_late_delivery")
    client.post("/v1/context", json={"scope": "category", "context_id": "restaurants", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "merchant", "context_id": m["merchant_id"], "version": 1, "payload": m, "delivered_at": "2026-04-26T09:00:00Z"})
    client.post("/v1/context", json={"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg, "delivered_at": "2026-04-26T09:00:00Z"})

    r_hostile = client.post("/v1/reply", json={
        "conversation_id": "conv_h_1",
        "merchant_id": m["merchant_id"],
        "from_role": "merchant",
        "message": "Stop messaging me. This is useless spam.",
        "received_at": "2026-04-26T10:00:00Z",
        "turn_number": 2,
    }).json()
    assert r_hostile["action"] == "end"

    # Future proactive tick must be blocked for this opted-out merchant
    r_tick = client.post("/v1/tick", json={"now": "2026-04-26T10:15:00Z", "available_triggers": [trg["id"]]}).json()
    assert r_tick["actions"] == []
