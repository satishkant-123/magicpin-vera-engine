from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Optional

from app.config import RankingWeights, settings
from app.engine.context_resolver import ResolvedContext
from app.engine.digest_selector import select_digest_item
from app.engine.eligibility import EligibilityResult
from app.engine.fact_extractor import extract_facts
from app.engine.offer_selector import get_active_merchant_offers
from app.storage.suppression_store import SuppressionStore
from app.utils.time_utils import parse_iso_datetime


@dataclass(frozen=True)
class RankedCandidate:
    ctx: ResolvedContext
    eligibility: EligibilityResult
    score: float
    components: Dict[str, float] = field(default_factory=dict)
    penalties: Dict[str, float] = field(default_factory=dict)
    boosts: Dict[str, float] = field(default_factory=dict)

    def sort_key(self) -> tuple:
        urgency = int(self.ctx.trigger.get("urgency", 2) or 2)
        exp_dt = parse_iso_datetime(self.ctx.trigger.get("expires_at"))
        exp_ts = exp_dt.timestamp() if exp_dt else float("inf")
        return (-round(self.score, 6), -urgency, exp_ts, self.ctx.trigger_id)


def score_candidate(
    ctx: ResolvedContext,
    eligibility: EligibilityResult,
    now_dt: Optional[datetime],
    suppression_store: Optional[SuppressionStore] = None,
    weights: RankingWeights = settings.ranking_weights,
) -> RankedCandidate:
    """Stage B deterministic opportunity ranking across 7 normalized dimensions."""
    trg = ctx.trigger
    m = ctx.merchant
    c = ctx.category
    kind = str(trg.get("kind", "")).lower().strip()
    urgency_raw = max(1, min(5, int(trg.get("urgency", 2) or 2)))
    payload = trg.get("payload") if isinstance(trg.get("payload"), dict) else {}
    facts = extract_facts(ctx)

    # 1. Trigger relevance (0..1)
    rel_score = 0.65
    if not eligibility.is_placeholder:
        rel_score += 0.25
    if kind in ("active_planning_intent", "supply_alert", "regulation_change", "recall_due", "chronic_refill_due", "appointment_tomorrow"):
        rel_score += 0.10
    rel_score = min(1.0, rel_score)

    # 2. Merchant fit (0..1)
    m_fit = 0.45
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    if ident.get("owner_first_name"):
        m_fit += 0.15
    if ident.get("locality"):
        m_fit += 0.10
    if m.get("performance"):
        m_fit += 0.15
    if get_active_merchant_offers(m, now_dt):
        m_fit += 0.15
    m_fit = min(1.0, m_fit)

    # 3. Urgency (0..1)
    urg_score = urgency_raw / 5.0

    # 4. Actionability (0..1)
    act_score = 0.55
    if kind in ("active_planning_intent", "supply_alert", "regulation_change", "recall_due", "chronic_refill_due", "appointment_tomorrow", "renewal_due", "gbp_unverified"):
        act_score = 0.92
    elif kind in ("perf_dip", "review_theme_emerged", "ipl_match_today", "customer_lapsed_hard", "wedding_package_followup", "trial_followup"):
        act_score = 0.80
    elif kind in ("research_digest", "curious_ask_due", "competitor_opened", "category_seasonal", "seasonal_perf_dip"):
        act_score = 0.72

    # 5. Evidence quality (0..1)
    ev_score = 0.35
    if not eligibility.is_placeholder:
        ev_score += 0.35
    if len(facts) >= 8:
        ev_score += 0.15
    if select_digest_item(c, trg, m) is not None or any(k.startswith("trigger.") for k in facts):
        ev_score += 0.15
    ev_score = min(1.0, ev_score)

    # 6. Category fit (0..1)
    cat_fit = 0.70
    if c.get("voice") and c.get("peer_stats"):
        cat_fit += 0.20
    if select_digest_item(c, trg, m) is not None or c.get("seasonal_beats"):
        cat_fit += 0.10
    cat_fit = min(1.0, cat_fit)

    # 7. Engagement opportunity (0..1)
    eng_opp = 0.55
    history = m.get("conversation_history") or []
    if any(isinstance(h, dict) and h.get("from") == "merchant" for h in history):
        eng_opp += 0.25
    if kind in ("curious_ask_due", "active_planning_intent", "research_digest", "ipl_match_today"):
        eng_opp += 0.20
    eng_opp = min(1.0, eng_opp)

    components = {
        "trigger_relevance": round(rel_score, 4),
        "merchant_fit": round(m_fit, 4),
        "urgency": round(urg_score, 4),
        "actionability": round(act_score, 4),
        "evidence_quality": round(ev_score, 4),
        "category_fit": round(cat_fit, 4),
        "engagement_opportunity": round(eng_opp, 4),
    }

    base = (
        rel_score * weights.trigger_relevance
        + m_fit * weights.merchant_fit
        + urg_score * weights.urgency
        + act_score * weights.actionability
        + ev_score * weights.evidence_quality
        + cat_fit * weights.category_fit
        + eng_opp * weights.engagement_opportunity
    )

    penalties: Dict[str, float] = {}
    if eligibility.is_placeholder:
        penalties["weak_placeholder_evidence"] = 0.18
    if suppression_store is not None:
        rec_cust = ctx.customer_id if str(trg.get("scope", "")).lower() == "customer" else None
        unans = suppression_store.unanswered_count(ctx.merchant_id, rec_cust)
        if unans > 0:
            penalties["unanswered_outreach"] = round(min(0.24, unans * 0.08), 4)
    if not get_active_merchant_offers(m, now_dt) and kind in ("festival_upcoming", "customer_lapsed_soft", "customer_lapsed_hard"):
        penalties["no_active_offer"] = 0.05

    boosts: Dict[str, float] = {}
    if kind == "active_planning_intent":
        boosts["explicit_merchant_intent"] = 0.15
    elif kind in ("supply_alert", "regulation_change"):
        boosts["time_sensitive_compliance"] = 0.14
    elif eligibility.has_valid_consent and kind in ("appointment_tomorrow", "chronic_refill_due", "recall_due"):
        boosts["consented_customer_service"] = 0.08

    final_score = max(0.0, min(1.25, base + sum(boosts.values()) - sum(penalties.values())))
    return RankedCandidate(
        ctx=ctx,
        eligibility=eligibility,
        score=round(final_score, 6),
        components=components,
        penalties=penalties,
        boosts=boosts,
    )
