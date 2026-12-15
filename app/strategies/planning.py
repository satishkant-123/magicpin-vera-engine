from __future__ import annotations

from typing import List

from app.strategies import StrategyDraft, StrategyInput
from app.strategies.base import build_perf_summary, merchant_salutation


def compose_planning(inp: StrategyInput) -> StrategyDraft:
    ctx = inp.ctx
    m = ctx.merchant
    c = ctx.category
    t = ctx.trigger
    kind = str(t.get("kind", "")).lower()
    payload = t.get("payload") if isinstance(t.get("payload"), dict) else {}
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    cagg = m.get("customer_aggregate") if isinstance(m.get("customer_aggregate"), dict) else {}

    sal = merchant_salutation(m, ctx.category_slug, inp.language)
    biz = ident.get("name", "your business")
    locality = ident.get("locality", "")
    city = ident.get("city", "")
    loc = f"{locality}, {city}".strip(", ")
    evidence: List[str] = []

    if kind == "active_planning_intent":
        topic = str(payload.get("intent_topic") or "new campaign").replace("_", " ")
        evidence.append(f"trigger.payload.intent_topic={topic}")
        offer_ref = f" anchored to your '{inp.active_offer['title']}'" if inp.active_offer else ""
        if inp.active_offer:
            evidence.append(f"merchant.offer:{inp.active_offer['title']}")

        if "thali" in topic or ctx.category_slug == "restaurants":
            views = (m.get("performance") or {}).get("views")
            vol_note = f" (building on your {views:,} monthly views)" if views else ""
            body = (
                f"{sal}, here is an editable starter outline for {biz}'s {topic}"
                f"{(' in ' + locality) if locality else ''}{offer_ref}{vol_note}:\n"
                f"1) Pre-order cutoff: day-before ordering for lunch delivery\n"
                f"2) Tiered office packs: team & floor packs priced off your active menu\n"
                f"3) Outreach: 3-line WhatsApp + GBP post for {locality or 'local'} offices\n"
                f"Reply with your preferred pack prices or say CONFIRM and I'll draft the GBP post + office WhatsApp copy."
            )
            cta = "open_ended"
        elif "kids" in topic or "yoga" in topic or ctx.category_slug == "gyms":
            members = cagg.get("total_active_members")
            m_note = f" (building on your {members}-member base)" if members else ""
            body = (
                f"{sal}, here is an editable launch draft for {biz}'s {topic}{m_note}:\n"
                f"1) Cadence: 3 sessions/week (4-week batch) in morning or weekend slots\n"
                f"2) Launch channels: 1 GBP post for {locality or 'local'} parents + 1 member-referral WhatsApp\n"
                f"3) First-step offer: {inp.active_offer['title'] if inp.active_offer else 'intro trial session'}\n"
                f"Want me to draft the GBP post and parent WhatsApp invite with your final fee & timings?"
            )
            cta = "binary_yes_no"
        else:
            body = (
                f"{sal}, here is a ready-to-edit action draft for {biz}'s {topic}"
                f"{(' in ' + loc) if loc else ''}{offer_ref}: "
                f"(1) clear service-price hook, (2) GBP post update, (3) customer WhatsApp note. "
                f"Share any price or timing tweaks and I'll finalize the copy right away."
            )
            cta = "open_ended"

        return StrategyDraft(
            body=body.strip(),
            cta=cta,
            send_as="vera",
            template_name="vera_planning_draft_v1",
            template_params=[sal, topic, "Finalize draft"],
            rationale=f"Immediate editable draft for active_planning_intent ({topic}) instead of re-qualifying.",
            evidence_used=evidence,
            offer_title=inp.active_offer["title"] if inp.active_offer else None,
            topic="active_planning_intent",
        )

    # curious_ask_due / scheduled_recurring
    perf_str = build_perf_summary(m, c)
    trends = c.get("trend_signals") or []
    top_query = trends[0].get("query") if trends and isinstance(trends[0], dict) else None
    trend_hint = f" (local searches like '{top_query}' are trending)" if top_query else ""
    evidence.append(f"merchant.performance:{perf_str}" if perf_str else "merchant.identity")

    if ctx.category_slug == "salons":
        question = f"which service at {biz} saw the most client requests this week"
    elif ctx.category_slug == "restaurants":
        question = f"which dish or combo at {biz} is moving fastest this week"
    elif ctx.category_slug == "dentists":
        question = f"which treatment or patient question came up most at {biz} this week"
    elif ctx.category_slug == "gyms":
        question = f"which class slot or goal is bringing the most inquiries at {biz} this week"
    elif ctx.category_slug == "pharmacies":
        question = f"which seasonal or OTC category is moving fastest at {biz} this week"
    else:
        question = f"what service is most in demand at {biz} this week"

    if inp.language in ("hi", "hi-en mix"):
        body = (
            f"{sal}, ek quick sawal — is hafte {question}{trend_hint}? "
            f"Aap bas 1 line reply kar dein, main us par ek Google post aur customer WhatsApp reply draft kar doongi."
        )
    else:
        body = (
            f"{sal}, quick question — {question}{trend_hint}? "
            f"Reply with one line and I'll turn it into a Google post plus a ready-to-send WhatsApp reply for inquiries."
        )
    return StrategyDraft(
        body=body.strip(),
        cta="open_ended",
        send_as="vera",
        template_name="vera_curious_ask_v1",
        template_params=[sal, biz, "Share top service"],
        rationale="Low-friction curiosity ask offering upfront effort externalization (GBP post + WhatsApp reply draft).",
        evidence_used=evidence,
        topic=kind,
    )
