from __future__ import annotations

import copy
from app.engine.context_resolver import resolve_from_dicts
from app.engine.digest_selector import select_digest_item
from app.engine.eligibility import check_eligibility
from app.engine.fact_extractor import extract_facts
from app.engine.language_engine import detect_message_language, resolve_target_language
from app.engine.offer_selector import get_active_merchant_offers, select_best_offer
from app.engine.signal_ranker import score_candidate
from app.utils.formatting import format_inr, format_pct_change, format_rate_pct
from app.utils.time_utils import parse_iso_datetime
from tests.conftest import load_category, load_customer, load_merchant, load_trigger


def test_formatting_and_language_engine():
    assert format_inr(1499) == "₹1,499"
    assert format_inr(100000) == "₹1,00,000"
    assert format_rate_pct(0.021) == "2.1%"
    assert format_pct_change(-0.30) == "-30%"
    assert format_pct_change(0.18) == "+18%"

    assert detect_message_language("Haan kar do abhi") == "hi-en mix"
    assert detect_message_language("Yes please proceed") == "en"

    # Must NOT assume Hindi merely because 'hi' is in supported languages
    m = load_merchant("m_001_drmeera_dentist_delhi")
    assert "hi" in m["identity"]["languages"]
    assert resolve_target_language(m, send_as="vera") == "en"

    # Customer language_pref IS honored
    cust = load_customer("c_001_priya_for_m001")
    assert resolve_target_language(m, customer=cust, send_as="merchant_on_behalf") == "hi-en mix"


def test_fact_offer_digest_and_signal_ranker():
    cat = load_category("dentists")
    m = load_merchant("m_001_drmeera_dentist_delhi")
    t_res = load_trigger("trg_001_research_digest_dentists")
    t_reg = load_trigger("trg_002_compliance_dci_radiograph")

    ctx_res = resolve_from_dicts(cat, m, t_res)
    ctx_reg = resolve_from_dicts(cat, m, t_reg)

    facts = extract_facts(ctx_res)
    assert facts["perf.ctr"].value == 0.021
    assert facts["peer.avg_ctr"].value == 0.030

    active = get_active_merchant_offers(m)
    assert len(active) == 1
    assert active[0]["title"] == "Dental Cleaning @ ₹299"

    best = select_best_offer(m, load_trigger("trg_003_recall_due_priya"), load_customer("c_001_priya_for_m001"))
    assert best is not None and best["title"] == "Dental Cleaning @ ₹299"

    digest_item = select_digest_item(cat, t_res, m)
    assert digest_item is not None and digest_item["id"] == "d_2026W17_jida_fluoride"

    now_dt = parse_iso_datetime("2026-04-26T10:30:00Z")
    r_res = score_candidate(ctx_res, check_eligibility(ctx_res, now_dt), now_dt)
    r_reg = score_candidate(ctx_reg, check_eligibility(ctx_reg, now_dt), now_dt)
    # Urgent compliance regulation_change (urgency=4 + boost) outranks routine research_digest (urgency=2)
    assert r_reg.score > r_res.score
