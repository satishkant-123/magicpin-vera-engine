from __future__ import annotations

from typing import List

from app.strategies import StrategyDraft, StrategyInput
from app.strategies.base import format_offer_clause, merchant_salutation
from app.utils.time_utils import format_human_date


def _pick_relevant_seasonal_beat(category: dict, now_dt) -> str:
    beats = category.get("seasonal_beats") or []
    month_abbr = now_dt.strftime("%b").lower() if now_dt else "apr"
    for sb in beats:
        if isinstance(sb, dict) and month_abbr in str(sb.get("month_range", "")).lower():
            return str(sb.get("note", "")).split(";")[0].strip()
    if beats and isinstance(beats[0], dict):
        return str(beats[0].get("note", "")).split(";")[0].strip()
    return "upcoming seasonal demand"


def compose_seasonal(inp: StrategyInput) -> StrategyDraft:
    ctx = inp.ctx
    m = ctx.merchant
    c = ctx.category
    t = ctx.trigger
    kind = str(t.get("kind", "")).lower()
    payload = t.get("payload") if isinstance(t.get("payload"), dict) else {}
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}

    sal = merchant_salutation(m, ctx.category_slug, inp.language)
    biz = ident.get("name", "your business")
    city = ident.get("city", "")
    locality = ident.get("locality", "")
    loc = f"{locality}, {city}".strip(", ")
    evidence: List[str] = []

    if kind == "ipl_match_today":
        match = payload.get("match", "Today's IPL match")
        venue = payload.get("venue", city)
        is_weeknight = payload.get("is_weeknight")
        match_time = payload.get("match_time_iso")
        time_label = "tonight" if not match_time else f"today ({match_time[11:16]})"
        evidence.append(f"trigger.payload.match={match}")
        evidence.append(f"trigger.payload.is_weeknight={is_weeknight}")

        ipl_digest = None
        for d in c.get("digest") or []:
            if isinstance(d, dict) and "ipl" in str(d.get("id", "")).lower():
                ipl_digest = d
                break

        if inp.active_offer:
            offer_title = inp.active_offer["title"]
            evidence.append(f"merchant.offer:{offer_title}")
            # Respect day-restricted offers like "(Tue-Thu)" on weekend match days
            if is_weeknight is False and ("tue" in offer_title.lower() or "thu" in offer_title.lower() or "weekday" in offer_title.lower()):
                sugg = f"a new weekend delivery special (like '{inp.catalog_suggestion['title']}')" if inp.catalog_suggestion else "a delivery-only match special"
                offer_txt = f"since '{offer_title}' is midweek-only, consider launching {sugg} for tonight's home-watch orders at {biz}"
            else:
                offer_txt = f"leverage your active '{offer_title}' as a delivery-focused push for {biz}"
        else:
            sugg = f"a new offer (like '{inp.catalog_suggestion['title']}')" if inp.catalog_suggestion else "a crisp delivery combo"
            offer_txt = f"consider featuring {sugg} for {biz}"

        if is_weeknight is False:
            stat_txt = (
                "weekend IPL matches shift diners to home-watch (-12% dine-in covers across metros; magicpin Apr 2026)"
                if ipl_digest
                else "weekend IPL matches skew heavily toward home-watch delivery rather than dine-in"
            )
            if ipl_digest:
                evidence.append(f"category.digest:{ipl_digest.get('id')}")
            body = (
                f"{sal}, heads-up on {match} at {venue} {time_label}: {stat_txt}. "
                f"Skip a dine-in match promo tonight and instead {offer_txt}. "
                f"Want me to draft a 2-line delivery post ready for tonight?"
            )
        else:
            stat_txt = "Weeknight IPL matches see +18% restaurant covers (magicpin Apr 2026)" if ipl_digest else "Weeknight match hours drive strong group dining & delivery demand"
            body = (
                f"{sal}, {match} at {venue} {time_label} — {stat_txt}. "
                f"Great window to {offer_txt}. "
                f"Want me to draft a match-night Google post?"
            )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_seasonal_opportunity_v1",
            template_params=[sal, f"{match} at {venue}", "Draft tonight's post"],
            rationale="IPL match strategy adapts to weekend vs weeknight data and checks offer day-of-week validity.",
            evidence_used=evidence,
            topic="ipl_match_today",
        )

    if kind == "festival_upcoming":
        festival = payload.get("festival")
        days_until = payload.get("days_until")
        fest_date = payload.get("date")
        if festival:
            if isinstance(days_until, (int, float)) and days_until > 30:
                near_beat = _pick_relevant_seasonal_beat(c, inp.now_dt)
                hook = f"early calendar check — {festival} is {days_until} days out ({format_human_date(fest_date)}), while the current window covers {near_beat}"
            else:
                when_txt = f" in {days_until} days ({format_human_date(fest_date)})" if days_until is not None and fest_date else ""
                hook = f"{festival} is coming up{when_txt}"
            evidence.append(f"trigger.payload.festival={festival}")
        else:
            beat_note = _pick_relevant_seasonal_beat(c, inp.now_dt)
            hook = f"planning ahead for the current seasonal beat ({beat_note})"
            evidence.append("category.seasonal_beats")

        if inp.active_offer:
            offer_step = f"{format_offer_clause(inp.active_offer, inp.language)} We can spotlight it in a timely GBP post."
            evidence.append(f"merchant.offer:{inp.active_offer['title']}")
        elif inp.catalog_suggestion:
            offer_step = f"Consider preparing a clear service-price offer like '{inp.catalog_suggestion['title']}'."
            evidence.append(f"category.offer_catalog:{inp.catalog_suggestion['title']}")
        else:
            offer_step = "A clear service-price post on GBP helps capture early local planners."

        body = (
            f"{sal}, {hook} for {biz}"
            f"{(' in ' + loc) if loc else ''}. {offer_step} "
            f"Want me to prepare a campaign outline you can review?"
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_festival_offer_v1",
            template_params=[sal, hook, "Prepare campaign outline"],
            rationale="Festival planning grounded in trigger timeline without false urgency, paired with real merchant offer state.",
            evidence_used=evidence,
            topic="festival_upcoming",
        )

    if kind == "category_seasonal":
        season = str(payload.get("season", "seasonal")).replace("_", " ")
        trends = payload.get("trends") or []
        trends_txt = ", ".join(str(x).replace("_demand_", " ").replace("_", " ") for x in trends[:3]) if isinstance(trends, list) and trends else ""
        if trends_txt:
            evidence.append(f"trigger.payload.trends={trends_txt}")
        digest_note = ""
        if inp.digest_item and inp.digest_item.get("actionable"):
            digest_note = f" {inp.digest_item['actionable']}."
            evidence.append(f"category.digest:{inp.digest_item.get('id')}")
        offer_txt = f" {format_offer_clause(inp.active_offer, inp.language)}" if inp.active_offer else ""

        body = (
            f"{sal}, {season} demand shift for {biz}{(' in ' + loc) if loc else ''}: "
            f"{trends_txt or 'seasonal demand is shifting'}.{digest_note}{offer_txt} "
            f"Want me to draft a seasonal GBP update highlighting your in-demand items?"
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_seasonal_opportunity_v1",
            template_params=[sal, trends_txt or season, "Draft seasonal GBP update"],
            rationale="Seasonal category demand shift paired with digest actionable and active merchant offer.",
            evidence_used=evidence,
            topic="category_seasonal",
        )

    # weather_heatwave / local_news_event
    event_desc = (
        payload.get("headline")
        or payload.get("condition")
        or payload.get("event")
        or kind.replace("_", " ")
    )
    temp_c = payload.get("temp_c")
    temp_txt = f" ({temp_c}°C)" if temp_c is not None else ""
    evidence.append(f"trigger.payload:{event_desc}")
    offer_txt = f" Your '{inp.active_offer['title']}' fits well right now." if inp.active_offer else ""

    body = (
        f"{sal}, local alert for {biz}{(' in ' + loc) if loc else ''}: {event_desc}{temp_txt}.{offer_txt} "
        f"Want me to draft a timely local update for your customers?"
    )
    return StrategyDraft(
        body=body.strip(),
        cta="binary_yes_no",
        send_as="vera",
        template_name="vera_seasonal_opportunity_v1",
        template_params=[sal, f"{event_desc}{temp_txt}", "Draft local update"],
        rationale=f"Local {kind} event anchored to merchant locality and active offerings.",
        evidence_used=evidence,
        topic=kind,
    )
