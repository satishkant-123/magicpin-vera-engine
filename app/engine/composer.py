from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.engine.context_resolver import ResolvedContext, resolve_from_dicts
from app.engine.digest_selector import select_digest_item, select_patient_content
from app.engine.fact_extractor import extract_facts, owner_greeting_name
from app.engine.language_engine import resolve_target_language
from app.engine.message_validator import validate_composed_message
from app.engine.offer_selector import select_best_offer, select_catalog_suggestion
from app.engine.whatsapp_templates import normalize_template
from app.strategies import StrategyDraft, StrategyInput
from app.strategies.compliance import compose_supply_alert, compose_unknown_trigger
from app.strategies.customer_lifecycle import compose_customer_lifecycle
from app.strategies.merchant_growth import compose_merchant_growth
from app.strategies.performance import compose_performance
from app.strategies.planning import compose_planning
from app.strategies.research import compose_research
from app.strategies.seasonal import compose_seasonal
from app.utils.formatting import sanitize_whitespace


_STRATEGY_ROUTER = {
    "research_digest": compose_research,
    "category_research_digest_release": compose_research,
    "research_digest_release": compose_research,
    "regulation_change": compose_research,
    "cde_opportunity": compose_research,
    "category_trend_movement": compose_research,
    "perf_spike": compose_performance,
    "perf_dip": compose_performance,
    "seasonal_perf_dip": compose_performance,
    "milestone_reached": compose_performance,
    "review_theme_emerged": compose_performance,
    "competitor_opened": compose_performance,
    "gbp_unverified": compose_performance,
    "festival_upcoming": compose_seasonal,
    "ipl_match_today": compose_seasonal,
    "category_seasonal": compose_seasonal,
    "weather_heatwave": compose_seasonal,
    "local_news_event": compose_seasonal,
    "recall_due": compose_customer_lifecycle,
    "customer_lapsed_soft": compose_customer_lifecycle,
    "customer_lapsed_hard": compose_customer_lifecycle,
    "appointment_tomorrow": compose_customer_lifecycle,
    "wedding_package_followup": compose_customer_lifecycle,
    "trial_followup": compose_customer_lifecycle,
    "chronic_refill_due": compose_customer_lifecycle,
    "unplanned_slot_open": compose_customer_lifecycle,
    "active_planning_intent": compose_planning,
    "curious_ask_due": compose_planning,
    "scheduled_recurring": compose_planning,
    "renewal_due": compose_merchant_growth,
    "winback_eligible": compose_merchant_growth,
    "dormant_with_vera": compose_merchant_growth,
    "supply_alert": compose_supply_alert,
}


@dataclass(frozen=True)
class CompositionOutput:
    body: str
    cta: str
    send_as: str
    suppression_key: str
    rationale: str
    template_name: str
    template_params: List[str]
    offered_slots: List[str]
    offer_title: Optional[str]
    topic: str
    evidence_used: List[str]
    validation_errors: List[str]

    def to_compose_dict(self) -> Dict[str, Any]:
        return {
            "body": self.body,
            "cta": self.cta,
            "send_as": self.send_as,
            "suppression_key": self.suppression_key,
            "rationale": self.rationale,
        }


def _safe_fallback_draft(ctx: ResolvedContext, send_as: str, lang: str) -> StrategyDraft:
    m = ctx.merchant
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    biz = str(ident.get("name") or "your business").strip()
    kind = str(ctx.trigger.get("kind", "update")).replace("_", " ")
    if send_as == "merchant_on_behalf" and ctx.customer is not None:
        cust_name = str(((ctx.customer.get("identity") or {}).get("name")) or "there").strip()
        if cust_name.startswith("("):
            cust_name = "there"
        body = f"Hi {cust_name}, {biz} here — sharing a quick {kind} update. Reply YES if you'd like details."
        tname = "merchant_followup_v1"
        tparams = [cust_name, biz, kind]
    else:
        sal = owner_greeting_name(m, ctx.category_slug)
        body = f"{sal}, quick {kind} update for {biz}. Want me to prepare a short next-step draft for you?"
        tname = "vera_generic_update_v1"
        tparams = [sal, biz, kind]
    return StrategyDraft(
        body=body,
        cta="binary_yes_no",
        send_as=send_as,
        template_name=tname,
        template_params=tparams,
        rationale=f"Safe grounded fallback for {kind}.",
        topic=kind,
    )


def compose_resolved(
    ctx: ResolvedContext,
    now_dt: Optional[datetime] = None,
    live_reply_messages: Optional[List[str]] = None,
) -> CompositionOutput:
    """Pure deterministic composition over an isolated ResolvedContext."""
    trg = ctx.trigger
    kind = str(trg.get("kind", "")).lower().strip()
    is_customer_scope = str(trg.get("scope", "")).lower() == "customer" and ctx.customer is not None
    send_as = "merchant_on_behalf" if is_customer_scope else "vera"

    lang = resolve_target_language(
        ctx.merchant,
        customer=ctx.customer,
        send_as=send_as,
        live_reply_messages=live_reply_messages,
    )
    facts = extract_facts(ctx)
    active_offer = select_best_offer(ctx.merchant, trg, customer=ctx.customer, now_dt=now_dt)
    catalog_sugg = select_catalog_suggestion(ctx.category, trg, ctx.merchant)
    digest_item = select_digest_item(ctx.category, trg, ctx.merchant)
    patient_content = select_patient_content(ctx.category, trg)

    strat_input = StrategyInput(
        ctx=ctx,
        facts=facts,
        active_offer=active_offer,
        catalog_suggestion=catalog_sugg,
        digest_item=digest_item,
        patient_content=patient_content,
        language=lang,
        now_dt=now_dt,
    )

    strategy_fn = _STRATEGY_ROUTER.get(kind, compose_unknown_trigger)
    draft = strategy_fn(strat_input)

    # Enforce customer vs merchant send_as invariant
    final_send_as = "merchant_on_behalf" if is_customer_scope else "vera"
    clean_body = sanitize_whitespace(draft.body)
    supp_key = str(trg.get("suppression_key") or f"{kind or 'trigger'}:{ctx.merchant_id}:{ctx.trigger_id}")
    t_name, t_params = normalize_template(draft.template_name, draft.template_params)

    candidate_dict = {
        "body": clean_body,
        "cta": draft.cta,
        "send_as": final_send_as,
        "suppression_key": supp_key,
        "rationale": draft.rationale,
    }
    validation = validate_composed_message(candidate_dict, ctx)

    if not validation.valid:
        fallback = _safe_fallback_draft(ctx, final_send_as, lang)
        fb_body = sanitize_whitespace(fallback.body)
        t_name, t_params = normalize_template(fallback.template_name, fallback.template_params)
        fb_dict = {
            "body": fb_body,
            "cta": fallback.cta,
            "send_as": final_send_as,
            "suppression_key": supp_key,
            "rationale": f"{fallback.rationale} (Safe fallback triggered by: {', '.join(validation.errors)})",
        }
        fb_val = validate_composed_message(fb_dict, ctx)
        return CompositionOutput(
            body=fb_body,
            cta=fallback.cta,
            send_as=final_send_as,
            suppression_key=supp_key,
            rationale=fb_dict["rationale"],
            template_name=t_name,
            template_params=t_params,
            offered_slots=[],
            offer_title=None,
            topic=fallback.topic,
            evidence_used=[],
            validation_errors=fb_val.errors,
        )

    return CompositionOutput(
        body=clean_body,
        cta=draft.cta,
        send_as=final_send_as,
        suppression_key=supp_key,
        rationale=draft.rationale,
        template_name=t_name,
        template_params=t_params,
        offered_slots=draft.offered_slots,
        offer_title=draft.offer_title,
        topic=draft.topic,
        evidence_used=draft.evidence_used,
        validation_errors=[],
    )


def compose_pure(
    category: Dict[str, Any],
    merchant: Dict[str, Any],
    trigger: Dict[str, Any],
    customer: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Pure 4-context composition entrypoint matching official contract."""
    ctx = resolve_from_dicts(category, merchant, trigger, customer)
    return compose_resolved(ctx).to_compose_dict()
