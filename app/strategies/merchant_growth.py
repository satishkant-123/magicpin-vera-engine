from __future__ import annotations

from typing import List

from app.strategies import StrategyDraft, StrategyInput
from app.strategies.base import build_delta_phrase, build_perf_summary, merchant_salutation
from app.utils.formatting import format_inr


def compose_merchant_growth(inp: StrategyInput) -> StrategyDraft:
    ctx = inp.ctx
    m = ctx.merchant
    c = ctx.category
    t = ctx.trigger
    kind = str(t.get("kind", "")).lower()
    payload = t.get("payload") if isinstance(t.get("payload"), dict) else {}
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    sub = m.get("subscription") if isinstance(m.get("subscription"), dict) else {}
    cagg = m.get("customer_aggregate") if isinstance(m.get("customer_aggregate"), dict) else {}

    sal = merchant_salutation(m, ctx.category_slug, inp.language)
    biz = ident.get("name", "your listing")
    evidence: List[str] = []

    if kind == "renewal_due":
        days_rem = payload.get("days_remaining") if payload.get("days_remaining") is not None else sub.get("days_remaining")
        plan = payload.get("plan") or sub.get("plan") or "Pro"
        amount = payload.get("renewal_amount")
        amt_txt = f" ({format_inr(amount)})" if amount is not None else ""
        days_txt = f"in {days_rem} days" if days_rem is not None else "soon"
        perf_str = build_perf_summary(m, c)
        lapsed = cagg.get("lapsed_180d_plus") or cagg.get("lapsed_90d_plus")
        lapsed_txt = f" and {lapsed} lapsed customers you can re-engage" if lapsed else ""
        evidence.append(f"subscription.days_remaining={days_rem}")

        if inp.language in ("hi", "hi-en mix"):
            body = (
                f"{sal}, {biz} ka {plan} plan {days_txt} expire ho raha hai{amt_txt}. "
                f"Abhi listing par {perf_str}{lapsed_txt}. "
                f"Kya main renewal steps aur ek quick recovery checklist bhejun?"
            )
        else:
            body = (
                f"{sal}, {biz}'s {plan} plan renews {days_txt}{amt_txt}. "
                f"Current 30d snapshot: {perf_str}{lapsed_txt}. "
                f"Want me to send the renewal summary and a quick plan to lift next month's calls?"
            )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_growth_nudge_v1",
            template_params=[sal, f"{plan} expires {days_txt}", "Send renewal summary"],
            rationale=f"Renewal reminder grounded in {days_rem} days remaining, plan {plan}, and 30d performance.",
            evidence_used=evidence,
            topic="renewal_due",
        )

    if kind == "winback_eligible":
        days_exp = payload.get("days_since_expiry") or sub.get("days_since_expiry")
        lapsed_added = payload.get("lapsed_customers_added_since_expiry") or cagg.get("lapsed_90d_plus")
        delta_txt = build_delta_phrase(m)
        days_txt = f"{days_exp} days ago" if days_exp is not None else "recently"
        lapsed_txt = f" with {lapsed_added} lapsed customers waiting for follow-up" if lapsed_added else ""
        evidence.append(f"subscription.days_since_expiry={days_exp}")

        body = (
            f"{sal}, {biz}'s plan paused {days_txt} — since then {delta_txt or build_perf_summary(m, c)}"
            f"{lapsed_txt}. "
            f"Want me to show a 2-step restart plan (GBP refresh + lapsed-client follow-up)?"
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_growth_nudge_v1",
            template_params=[sal, f"paused {days_txt}", "Show restart plan"],
            rationale="Winback outreach anchored to subscription expiry duration, metric drop, and lapsed cohort.",
            evidence_used=evidence,
            topic="winback_eligible",
        )

    # dormant_with_vera
    days_dormant = payload.get("days_since_last_merchant_message")
    last_topic = str(payload.get("last_topic") or "").replace("_", " ")
    perf_str = build_perf_summary(m, c)
    sub_status = str(sub.get("status", "")).lower()
    dormant_txt = f"it's been {days_dormant} days since we last connected" if days_dormant else "checking in on your listing"
    topic_txt = f" (last note: {last_topic})" if last_topic else ""
    evidence.append("trigger.kind=dormant_with_vera")

    if sub_status == "expired":
        delta_txt = build_delta_phrase(m)
        hook_next = (
            f"Since your {sub.get('plan', 'Pro')} plan paused ({sub.get('days_since_expiry', days_dormant)} days ago), "
            f"{delta_txt or perf_str}."
        )
        if inp.digest_item:
            hook_next += f" Also worth noting: {inp.digest_item['title']} ({inp.digest_item.get('source', '')})."
            evidence.append(f"category.digest:{inp.digest_item.get('id')}")
    elif inp.digest_item:
        hook_next = f"Quick industry insight: {inp.digest_item['title']} ({inp.digest_item.get('source', '')})."
        evidence.append(f"category.digest:{inp.digest_item.get('id')}")
    elif inp.active_offer:
        hook_next = f"Your active offer '{inp.active_offer['title']}' can be refreshed into a new GBP post."
        evidence.append(f"merchant.offer:{inp.active_offer['title']}")
    else:
        hook_next = f"Your 30d snapshot shows {perf_str}."

    body = (
        f"{sal}, {dormant_txt}{topic_txt} for {biz}. {hook_next} "
        f"Want me to draft one quick GBP update for this week?"
    )
    return StrategyDraft(
        body=body.strip(),
        cta="binary_yes_no",
        send_as="vera",
        template_name="vera_growth_nudge_v1",
        template_params=[sal, biz, "Draft quick GBP update"],
        rationale="Re-engagement check-in bringing fresh category/merchant value rather than an empty bump.",
        evidence_used=evidence,
        topic="dormant_with_vera",
    )
