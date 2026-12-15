#!/usr/bin/env python3
"""Run 55 genuinely unseen synthetic scenarios independent of the canonical dataset."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot import app, compose
from app.engine.context_resolver import resolve_from_dicts
from app.engine.message_validator import validate_composed_message
from app.state import app_state


def _base_cat(slug: str) -> dict:
    return json.loads((ROOT / f"expanded/categories/{slug}.json").read_text())


def _make_merchant(
    mid: str,
    cat: str,
    name: str,
    owner: str,
    city: str,
    locality: str,
    views: int = 1900,
    calls: int = 20,
    ctr: float = 0.032,
    delta_views: float = 0.10,
    delta_calls: float = 0.05,
    offers: list | None = None,
    verified: bool = True,
    sub_status: str = "active",
    days_remaining: int = 90,
) -> dict:
    return {
        "merchant_id": mid,
        "category_slug": cat,
        "identity": {
            "name": name,
            "owner_first_name": owner,
            "city": city,
            "locality": locality,
            "verified": verified,
            "languages": ["en", "hi"],
        },
        "subscription": {"status": sub_status, "plan": "Pro", "days_remaining": days_remaining},
        "performance": {
            "window_days": 30,
            "views": views,
            "calls": calls,
            "directions": calls * 2,
            "ctr": ctr,
            "delta_7d": {"views_pct": delta_views, "calls_pct": delta_calls},
        },
        "offers": offers if offers is not None else [],
        "conversation_history": [],
        "customer_aggregate": {"total_unique_ytd": 410},
        "signals": [],
        "review_themes": [],
    }


def _make_customer(
    cid: str,
    mid: str,
    name: str = "Kavita",
    lang: str = "en",
    state: str = "lapsed_soft",
    scope: list | None = None,
    opt_in: bool = True,
    opted_in_at: str | None = "2026-01-10",
    channel: str = "whatsapp",
    services: list | None = None,
) -> dict:
    return {
        "customer_id": cid,
        "merchant_id": mid,
        "identity": {"name": name, "phone_redacted": "<phone>", "language_pref": lang},
        "relationship": {
            "first_visit": "2026-01-10",
            "last_visit": "2026-03-10",
            "visits_total": 3,
            "services_received": services or [],
        },
        "state": state,
        "preferences": {"preferred_slots": "weekday_evening", "channel": channel, "reminder_opt_in": opt_in},
        "consent": {"opted_in_at": opted_in_at, "scope": scope if scope is not None else []},
    }


def run_all() -> dict:
    results = []
    client = TestClient(app)

    def record(sid: str, group: str, passed: bool, details: dict):
        results.append({"scenario_id": sid, "group": group, "passed": passed, **details})

    # -------------------------------------------------------------------------
    # Group 1 (U01-U10): Unseen merchants, localities, offers across 5 categories
    # -------------------------------------------------------------------------
    unseen_merchants = [
        ("U01", "dentists", "Dental Studio Kochi", "Dr. Nair", "Kochi", "Panampilly Nagar", "Scaling & Polishing @ ₹349", "research_digest"),
        ("U02", "dentists", "Narmada Dental Care", "Dr. Joshi", "Indore", "Vijay Nagar", "Digital X-Ray + Consult @ ₹199", "regulation_change"),
        ("U03", "salons", "Aura Hair & Skin", "Meenal", "Surat", "Vesu", "Keratin Spa @ ₹1,899", "curious_ask_due"),
        ("U04", "salons", "Velvet Scissors", "Rohan", "Nagpur", "Dharampeth", "Haircut + Beard @ ₹249", "festival_upcoming"),
        ("U05", "restaurants", "Deccan Spice Kitchen", "Farhan", "Mysore", "Gokulam", "Family Biryani Combo @ ₹549", "ipl_match_today"),
        ("U06", "restaurants", "Brahmaputra Bites", "Ananya", "Guwahati", "GS Road", "Assamese Thali @ ₹189", "review_theme_emerged"),
        ("U07", "gyms", "Kalinga Barbell", "Subham", "Bhubaneswar", "Patia", "4-Week Strength Pass @ ₹799", "seasonal_perf_dip"),
        ("U08", "gyms", "Baroda Movement Club", "Nidhi", "Vadodara", "Alkapuri", "Trial HIIT Week @ ₹299", "perf_spike"),
        ("U09", "pharmacies", "Malabar Care Pharmacy", "Sajid", "Kochi", "Edappally", "Senior Care 12% OFF", "category_seasonal"),
        ("U10", "pharmacies", "Vidarbha Medicos", "Prakash", "Nagpur", "Sitabuldi", "Home Delivery > ₹399", "gbp_unverified"),
    ]
    for sid, cat_slug, mname, owner, city, loc, offer_title, kind in unseen_merchants:
        cat = _base_cat(cat_slug)
        merch = _make_merchant(
            f"m_unseen_{sid}", cat_slug, mname, owner, city, loc,
            offers=[{"id": f"o_{sid}", "title": offer_title, "status": "active"}],
            verified=(kind != "gbp_unverified"),
            delta_views=-0.24 if kind == "seasonal_perf_dip" else 0.19,
            delta_calls=0.22 if kind == "perf_spike" else -0.05,
        )
        payload = {"category": cat_slug}
        if kind == "festival_upcoming":
            payload = {"festival": "Gudi Padwa", "date": "2026-05-05", "days_until": 9, "category_relevance": [cat_slug]}
        elif kind == "ipl_match_today":
            payload = {"match": "RCB vs CSK", "venue": "Chinnaswamy", "is_weeknight": True}
        elif kind == "review_theme_emerged":
            payload = {"theme": "packaging_leak", "occurrences_30d": 5}
        elif kind == "seasonal_perf_dip":
            payload = {"metric": "views", "delta_pct": -0.24, "is_expected_seasonal": True}
        elif kind == "perf_spike":
            payload = {"metric": "calls", "delta_pct": 0.22, "window": "7d"}
        elif kind == "category_seasonal":
            payload = {"season": "monsoon_prep", "trends": ["immunity_up_25"]}
        elif kind == "gbp_unverified":
            payload = {"verified": False, "verification_path": "phone_call", "estimated_uplift_pct": 0.28}

        trg = {
            "id": f"trg_{sid}",
            "scope": "merchant",
            "kind": kind,
            "source": "external",
            "merchant_id": merch["merchant_id"],
            "customer_id": None,
            "payload": payload,
            "urgency": 3,
            "suppression_key": f"unseen:{sid}",
            "expires_at": "2026-06-01T00:00:00Z",
        }
        out = compose(cat, merch, trg)
        val = validate_composed_message(out, resolve_from_dicts(cat, merch, trg))
        ok = val.valid and (owner.replace("Dr. ", "") in out["body"]) and out["send_as"] == "vera"
        record(sid, "unseen_merchants_localities", ok, {"valid": val.valid, "errors": val.errors, "kind": kind})

    # -------------------------------------------------------------------------
    # Group 2 (U11-U18): Newly injected research items & unseen offer prices
    # -------------------------------------------------------------------------
    for idx in range(11, 19):
        sid = f"U{idx}"
        cat_slug = ["dentists", "salons", "restaurants", "gyms", "pharmacies"][idx % 5]
        cat = _base_cat(cat_slug)
        unseen_item = {
            "id": f"d_unseen_{idx}",
            "kind": "research" if cat_slug in ("dentists", "gyms") else "trend",
            "title": f"Unseen study {idx}: 31% uplift from structured followups",
            "source": f"India Vertical Journal {2026}, p.{idx}",
            "trial_n": 400 + idx * 10,
            "summary": f"Observed {20 + idx}% engagement improvement across {cat_slug}.",
        }
        cat["digest"].append(unseen_item)
        price = 399 + idx * 50
        merch = _make_merchant(
            f"m_{sid}", cat_slug, f"Biz {sid}", f"Owner{idx}", "Pune", "Kharadi",
            offers=[{"id": f"o_{sid}", "title": f"Special Pack @ ₹{price}", "status": "active"}],
        )
        trg = {
            "id": f"trg_{sid}",
            "scope": "merchant",
            "kind": "research_digest" if unseen_item["kind"] == "research" else "category_trend_movement",
            "source": "external",
            "merchant_id": merch["merchant_id"],
            "customer_id": None,
            "payload": {"top_item_id": unseen_item["id"], "query": f"{cat_slug} kharadi"},
            "urgency": 2,
            "suppression_key": f"unseen:{sid}",
            "expires_at": "2026-06-01T00:00:00Z",
        }
        out = compose(cat, merch, trg)
        val = validate_composed_message(out, resolve_from_dicts(cat, merch, trg))
        ok = val.valid and (str(idx) in out["body"] or str(20 + idx) in out["body"])
        record(sid, "injected_research_and_prices", ok, {"valid": val.valid, "errors": val.errors})

    # -------------------------------------------------------------------------
    # Group 3 (U19-U28): Perf shifts, contradictions, missing fields, zero metrics
    # -------------------------------------------------------------------------
    # U19-U21: Contradictory perf_dip / perf_spike blocked in /v1/tick
    for sid, kind, dv, dc in [("U19", "perf_dip", 0.15, 0.20), ("U20", "perf_spike", -0.20, -0.15), ("U21", "perf_dip", 0.05, 0.0)]:
        app_state.reset()
        cat = _base_cat("salons")
        merch = _make_merchant(f"m_{sid}", "salons", "Salon X", "Tara", "Jaipur", "C-Scheme", delta_views=dv, delta_calls=dc)
        trg = {
            "id": f"trg_{sid}", "scope": "merchant", "kind": kind, "source": "internal",
            "merchant_id": merch["merchant_id"], "customer_id": None,
            "payload": {"placeholder": True}, "urgency": 3, "suppression_key": f"k_{sid}", "expires_at": "2026-06-01T00:00:00Z",
        }
        client.post("/v1/context", json={"scope": "category", "context_id": "salons", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "merchant", "context_id": merch["merchant_id"], "version": 1, "payload": merch, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg, "delivered_at": "2026-04-26T09:00:00Z"})
        res = client.post("/v1/tick", json={"now": "2026-04-26T10:30:00Z", "available_triggers": [trg["id"]]}).json()
        # Also verify pure compose does not claim "dip" for positive deltas
        out = compose(cat, merch, trg)
        no_false_label = ("flagging a dip" not in out["body"].lower()) if kind == "perf_dip" else ("strong momentum" not in out["body"].lower())
        record(sid, "contradictory_metrics", len(res["actions"]) == 0 and no_false_label, {"tick_actions": len(res["actions"]), "no_false_label": no_false_label})

    # U22-U25: Missing optional fields & zero-valued metrics
    for idx, mod_fn in enumerate([
        lambda m: m.update({"offers": [], "review_themes": [], "signals": []}),
        lambda m: m.update({"performance": {"window_days": 30, "views": 0, "calls": 0, "ctr": 0.0}}),
        lambda m: m["identity"].pop("owner_first_name", None),
        lambda m: m.pop("customer_aggregate", None),
    ], start=22):
        sid = f"U{idx}"
        cat = _base_cat("gyms")
        merch = _make_merchant(f"m_{sid}", "gyms", f"Gym {sid}", "Vikram", "Pune", "Wakad")
        mod_fn(merch)
        trg = {
            "id": f"trg_{sid}", "scope": "merchant", "kind": "curious_ask_due", "source": "internal",
            "merchant_id": merch["merchant_id"], "customer_id": None,
            "payload": {"ask_template": "top_service"}, "urgency": 2, "suppression_key": f"k_{sid}", "expires_at": "2026-06-01T00:00:00Z",
        }
        out = compose(cat, merch, trg)
        val = validate_composed_message(out, resolve_from_dicts(cat, merch, trg))
        record(sid, "missing_optional_zero_metrics", val.valid, {"errors": val.errors})

    # U26-U28: Context metric shift (v1 -> v2) replaces stale numbers atomically
    for idx, new_views in enumerate([4120, 5890, 7310], start=26):
        sid = f"U{idx}"
        app_state.reset()
        cat = _base_cat("restaurants")
        m_v1 = _make_merchant(f"m_{sid}", "restaurants", f"Cafe {sid}", "Kabir", "Delhi", "Saket", views=1111, delta_views=-0.15, delta_calls=-0.25)
        m_v2 = copy.deepcopy(m_v1)
        m_v2["performance"]["views"] = new_views
        trg = {
            "id": f"trg_{sid}", "scope": "merchant", "kind": "perf_dip", "source": "internal",
            "merchant_id": m_v1["merchant_id"], "customer_id": None,
            "payload": {"metric": "calls", "delta_pct": -0.25, "window": "7d"},
            "urgency": 4, "suppression_key": f"k_{sid}", "expires_at": "2026-06-01T00:00:00Z",
        }
        client.post("/v1/context", json={"scope": "category", "context_id": "restaurants", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "merchant", "context_id": m_v1["merchant_id"], "version": 1, "payload": m_v1, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "merchant", "context_id": m_v1["merchant_id"], "version": 2, "payload": m_v2, "delivered_at": "2026-04-26T09:05:00Z"})
        client.post("/v1/context", json={"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg, "delivered_at": "2026-04-26T09:06:00Z"})
        acts = client.post("/v1/tick", json={"now": "2026-04-26T10:30:00Z", "available_triggers": [trg["id"]]}).json()["actions"]
        body = acts[0]["body"] if acts else ""
        ok = len(acts) == 1 and f"{new_views:,}" in body and "1,111" not in body
        record(sid, "metric_version_update", ok, {"actions": len(acts)})

    # -------------------------------------------------------------------------
    # Group 4 (U29-U36): Expired offers, revoked/future/missing consent, mismatch
    # -------------------------------------------------------------------------
    consent_cases = [
        ("U29", "recall_due", ["recall_reminders"], False, "2026-01-01", "whatsapp", "m_other", 0),
        ("U30", "recall_due", ["recall_reminders"], True, "2026-05-20", "whatsapp", "m_c", 0),
        ("U31", "recall_due", ["promotional_offers"], True, "2026-01-01", "whatsapp", "m_c", 0),
        ("U32", "appointment_tomorrow", ["recall_reminders"], True, "2026-01-01", "whatsapp", "m_c", 0),
        ("U33", "customer_lapsed_soft", ["winback_offers"], True, "2026-01-01", "none_recorded", "m_c", 0),
        ("U34", "recall_due", ["recall_reminders"], True, None, "whatsapp", "m_c", 0),
        ("U35", "recall_due", ["recall_reminders"], True, "2026-01-01", "whatsapp", "m_c", 1),
    ]
    for sid, kind, scope, opt_in, opted_at, ch, cust_mid, expected_cnt in consent_cases:
        app_state.reset()
        cat = _base_cat("dentists")
        merch = _make_merchant("m_c", "dentists", "Smile Hub", "Dr. Rao", "Pune", "Baner",
                               offers=[{"id": "o_exp", "title": "Expired Deal @ ₹99", "status": "expired"},
                                       {"id": "o_act", "title": "Dental Checkup @ ₹249", "status": "active"}])
        cust = _make_customer(f"c_{sid}", cust_mid, scope=scope, opt_in=opt_in, opted_in_at=opted_at, channel=ch, services=["cleaning"])
        trg = {
            "id": f"trg_{sid}", "scope": "customer", "kind": kind, "source": "internal",
            "merchant_id": "m_c", "customer_id": cust["customer_id"],
            "payload": {"service_due": "cleaning"}, "urgency": 3, "suppression_key": f"k_{sid}", "expires_at": "2026-06-01T00:00:00Z",
        }
        client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "merchant", "context_id": "m_c", "version": 1, "payload": merch, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "customer", "context_id": cust["customer_id"], "version": 1, "payload": cust, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg, "delivered_at": "2026-04-26T09:00:00Z"})
        acts = client.post("/v1/tick", json={"now": "2026-04-26T10:30:00Z", "available_triggers": [trg["id"]]}).json()["actions"]
        ok = len(acts) == expected_cnt
        if ok and expected_cnt == 1:
            ok = ("Expired Deal" not in acts[0]["body"]) and ("Dental Checkup @ ₹249" in acts[0]["body"]) and acts[0]["send_as"] == "merchant_on_behalf"
        record(sid, "consent_and_expired_offer_gates", ok, {"expected": expected_cnt, "got": len(acts)})

    # U36: Expired offer removed when merchant updated
    out_exp = compose(
        _base_cat("salons"),
        _make_merchant("m_U36", "salons", "Glam", "Neha", "Delhi", "GK", offers=[{"id": "o1", "title": "Spa @ ₹199", "status": "expired"}]),
        {"id": "trg_U36", "scope": "merchant", "kind": "festival_upcoming", "source": "external", "merchant_id": "m_U36",
         "payload": {"festival": "Eid", "date": "2026-05-15", "days_until": 19}, "urgency": 2, "suppression_key": "k_U36", "expires_at": "2026-05-16T00:00:00Z"},
    )
    record("U36", "consent_and_expired_offer_gates", "Spa @ ₹199" not in out_exp["body"], {"body": out_exp["body"]})

    # -------------------------------------------------------------------------
    # Group 5 (U37-U41): Unseen trigger kinds (structured vs empty/ambiguous)
    # -------------------------------------------------------------------------
    unseen_trgs = [
        ("U37", "insurance_empanelment_live", {"insurer": "Star Health", "locality": "Koramangala", "setup_days": 5}, 1),
        ("U38", "parking_disruption_alert", {"road": "MG Road", "duration_hours": 4, "impact": "footfall_shift"}, 1),
        ("U39", "weekend_pop_up_market", {"venue": "Jubilee Park", "expected_footfall": 1200}, 1),
        ("U40", "mystery_empty_trigger", {}, 0),
        ("U41", "mystery_placeholder_trigger", {"placeholder": True, "metric_or_topic": "unknown"}, 0),
    ]
    for sid, kind, pl, expected_cnt in unseen_trgs:
        app_state.reset()
        cat = _base_cat("restaurants")
        merch = _make_merchant(f"m_{sid}", "restaurants", f"Kitchen {sid}", "Raju", "Bangalore", "Koramangala")
        trg = {
            "id": f"trg_{sid}", "scope": "merchant", "kind": kind, "source": "external",
            "merchant_id": merch["merchant_id"], "customer_id": None,
            "payload": pl, "urgency": 2, "suppression_key": f"k_{sid}", "expires_at": "2026-06-01T00:00:00Z",
        }
        client.post("/v1/context", json={"scope": "category", "context_id": "restaurants", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "merchant", "context_id": merch["merchant_id"], "version": 1, "payload": merch, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg, "delivered_at": "2026-04-26T09:00:00Z"})
        acts = client.post("/v1/tick", json={"now": "2026-04-26T10:30:00Z", "available_triggers": [trg["id"]]}).json()["actions"]
        record(sid, "unseen_trigger_kinds", len(acts) == expected_cnt, {"kind": kind, "expected": expected_cnt, "got": len(acts)})

    # -------------------------------------------------------------------------
    # Group 6 (U42-U45): Multiple competing triggers & priority ranking
    # -------------------------------------------------------------------------
    for idx, (low_k, high_k, expected_winner) in enumerate([
        ("curious_ask_due", "supply_alert", "supply_alert"),
        ("festival_upcoming", "active_planning_intent", "active_planning_intent"),
        ("research_digest", "regulation_change", "regulation_change"),
        ("milestone_reached", "perf_dip", "perf_dip"),
    ], start=42):
        sid = f"U{idx}"
        app_state.reset()
        cat_slug = "pharmacies" if high_k == "supply_alert" else "dentists"
        cat = _base_cat(cat_slug)
        merch = _make_merchant(f"m_{sid}", cat_slug, f"Biz {sid}", "Owner", "Delhi", "Saket", delta_views=-0.20, delta_calls=-0.40)
        t_low = {
            "id": f"trg_{sid}_low", "scope": "merchant", "kind": low_k, "source": "internal",
            "merchant_id": merch["merchant_id"], "customer_id": None,
            "payload": {"festival": "Diwali", "days_until": 180, "metric": "review_count", "value_now": 45, "milestone_value": 50},
            "urgency": 1, "suppression_key": f"low_{sid}", "expires_at": "2026-06-01T00:00:00Z",
        }
        t_high = {
            "id": f"trg_{sid}_high", "scope": "merchant", "kind": high_k, "source": "external",
            "merchant_id": merch["merchant_id"], "customer_id": None,
            "payload": {"molecule": "metformin", "affected_batches": ["B101"], "intent_topic": "patient_recall_campaign", "metric": "calls", "delta_pct": -0.40, "window": "7d"},
            "urgency": 5 if high_k == "supply_alert" else 4,
            "suppression_key": f"high_{sid}", "expires_at": "2026-06-01T00:00:00Z",
        }
        client.post("/v1/context", json={"scope": "category", "context_id": cat_slug, "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "merchant", "context_id": merch["merchant_id"], "version": 1, "payload": merch, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "trigger", "context_id": t_low["id"], "version": 1, "payload": t_low, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "trigger", "context_id": t_high["id"], "version": 1, "payload": t_high, "delivered_at": "2026-04-26T09:00:00Z"})
        acts = client.post("/v1/tick", json={"now": "2026-04-26T10:30:00Z", "available_triggers": [t_low["id"], t_high["id"]]}).json()["actions"]
        ok = len(acts) == 1 and acts[0]["trigger_id"] == t_high["id"]
        record(sid, "competing_triggers_ranking", ok, {"winner": acts[0]["trigger_id"] if acts else None, "expected_kind": expected_winner})

    # -------------------------------------------------------------------------
    # Group 7 (U46-U55): Multilingual & realistic multi-turn conversation checks
    # -------------------------------------------------------------------------
    reply_cases = [
        ("U46", "Yes, do it.", "send", ("draft", "confirm", "ready", "proceed")),
        ("U47", "Haan kar do.", "send", ("draft", "confirm", "shuru", "ready")),
        ("U48", "Not today.", "wait", ()),
        ("U49", "How much will it cost?", "send", ("299", "active")),
        ("U50", "I already have an offer running.", "send", ("existing offer", "spot", "views", "draft")),
        ("U51", "Can you show me a draft?", "send", ("draft", "confirm")),
        ("U52", "Why are my views decreasing?", "send", ("views", "ctr")),
        ("U53", "Stop sending me messages.", "end", ()),
        ("U54", "Yes, but only after Sunday.", "wait", ()),
        ("U55", "I am interested in a different service.", "send", ("which", "service")),
    ]
    for sid, msg, expected_action, expected_keywords in reply_cases:
        app_state.reset()
        cat = _base_cat("dentists")
        merch = _make_merchant(
            f"m_{sid}", "dentists", "Metro Dental", "Dr. Sen", "Kolkata", "Salt Lake",
            views=1650, calls=11, ctr=0.021, delta_views=-0.18,
            offers=[{"id": "o1", "title": "Dental Cleaning @ ₹299", "status": "active"}],
        )
        trg = {
            "id": f"trg_{sid}", "scope": "merchant", "kind": "perf_dip", "source": "internal",
            "merchant_id": merch["merchant_id"], "customer_id": None,
            "payload": {"metric": "views", "delta_pct": -0.18, "window": "7d"},
            "urgency": 3, "suppression_key": f"k_{sid}", "expires_at": "2026-06-01T00:00:00Z",
        }
        client.post("/v1/context", json={"scope": "category", "context_id": "dentists", "version": 1, "payload": cat, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "merchant", "context_id": merch["merchant_id"], "version": 1, "payload": merch, "delivered_at": "2026-04-26T09:00:00Z"})
        client.post("/v1/context", json={"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg, "delivered_at": "2026-04-26T09:00:00Z"})
        tick = client.post("/v1/tick", json={"now": "2026-04-26T10:00:00Z", "available_triggers": [trg["id"]]}).json()["actions"]
        conv_id = tick[0]["conversation_id"]

        rep = client.post("/v1/reply", json={
            "conversation_id": conv_id,
            "merchant_id": merch["merchant_id"],
            "from_role": "merchant",
            "message": msg,
            "received_at": "2026-04-26T10:15:00Z",
            "turn_number": 2,
        }).json()
        ok = rep.get("action") == expected_action
        if ok and expected_keywords:
            bl = rep.get("body", "").lower()
            ok = any(kw in bl for kw in expected_keywords)
        record(sid, "conversation_intelligence", ok, {"message": msg, "action": rep.get("action"), "body": rep.get("body", "")[:120]})

    passed_n = sum(1 for r in results if r["passed"])
    summary = {
        "total_scenarios": len(results),
        "passed": passed_n,
        "failed": len(results) - passed_n,
        "results": results,
    }
    return summary


if __name__ == "__main__":
    summary = run_all()
    out_path = ROOT / "unseen_scenario_results.json"
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Unseen Scenarios: {summary['passed']}/{summary['total_scenarios']} passed -> {out_path}")
    if summary["failed"]:
        for r in summary["results"]:
            if not r["passed"]:
                print("  FAIL:", r)
        sys.exit(1)
