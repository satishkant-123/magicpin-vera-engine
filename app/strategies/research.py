from __future__ import annotations

from typing import List

from app.strategies import StrategyDraft, StrategyInput
from app.strategies.base import build_perf_summary, merchant_salutation
from app.utils.formatting import format_rate_pct
from app.utils.time_utils import format_human_date


def compose_research(inp: StrategyInput) -> StrategyDraft:
    ctx = inp.ctx
    m = ctx.merchant
    c = ctx.category
    t = ctx.trigger
    kind = str(t.get("kind", "")).lower()
    payload = t.get("payload") if isinstance(t.get("payload"), dict) else {}
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    cagg = m.get("customer_aggregate") if isinstance(m.get("customer_aggregate"), dict) else {}
    pstats = c.get("peer_stats") if isinstance(c.get("peer_stats"), dict) else {}
    perf = m.get("performance") if isinstance(m.get("performance"), dict) else {}

    sal = merchant_salutation(m, ctx.category_slug, inp.language)
    digest = inp.digest_item
    evidence: List[str] = []

    if kind == "regulation_change":
        title = (digest or {}).get("title") or payload.get("title") or "Compliance update"
        source = (digest or {}).get("source") or payload.get("source") or "Regulatory circular"
        summary = (digest or {}).get("summary") or payload.get("summary") or ""
        actionable = (digest or {}).get("actionable") or ""
        deadline = payload.get("deadline_iso")
        deadline_txt = f" Effective {format_human_date(deadline)}." if (deadline and str(deadline) not in str(title)) else ""

        if digest:
            evidence.append(f"category.digest:{digest.get('id', 'compliance')}")
        if deadline:
            evidence.append(f"trigger.payload.deadline_iso={deadline}")

        detail = f" {summary}" if summary else ""
        step = f" {actionable}." if actionable else ""
        if inp.language in ("hi", "hi-en mix"):
            body = (
                f"{sal}, ek zaroori compliance update ({source}): {title}.{deadline_txt}{detail}"
                f" Kya main aapke clinic ke liye quick compliance checklist draft kar doon?"
            )
        else:
            body = (
                f"{sal}, important compliance update ({source}): {title}.{deadline_txt}{detail}{step}"
                f" Want me to prepare a short SOP checklist for your setup?"
            )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_compliance_alert_v1",
            template_params=[sal, f"{title} ({source})", "Prepare SOP checklist"],
            rationale=f"Time-sensitive regulation_change grounded in {source}" + (f" with deadline {deadline}" if deadline else ""),
            evidence_used=evidence,
            topic="regulation_change",
        )

    if kind == "cde_opportunity":
        title = (digest or {}).get("title") or payload.get("title") or "Upcoming professional training"
        source = (digest or {}).get("source") or payload.get("source") or "Category calendar"
        summary = (digest or {}).get("summary") or ""
        credits = payload.get("credits") or (digest or {}).get("credits")
        actionable_fee = (digest or {}).get("actionable") or ""
        fee = actionable_fee if actionable_fee else str(payload.get("fee") or "").replace("_", " ")
        date_str = (digest or {}).get("date")
        date_txt = f" on {format_human_date(date_str)}" if date_str else ""
        cred_txt = f" ({credits} CDE credits)" if credits else ""
        fee_txt = f" {fee}." if fee else ""

        # Avoid repeating organization prefix like "from IDA Delhi chapter calendar: IDA Delhi: ..."
        clean_title = title
        src_prefix = source.split(" calendar")[0].strip()
        if src_prefix and clean_title.lower().startswith(src_prefix.lower() + ":"):
            clean_title = clean_title[len(src_prefix) + 1:].strip()

        if digest:
            evidence.append(f"category.digest:{digest.get('id', 'cde')}")
        if credits:
            evidence.append(f"credits={credits}")

        if inp.language in ("hi", "hi-en mix"):
            body = (
                f"{sal}, {source} par ek relevant session hai{date_txt}: {clean_title}{cred_txt}."
                f"{(' ' + summary) if summary else ''}{fee_txt} Kya main calendar reminder set kar doon?"
            )
        else:
            body = (
                f"{sal}, upcoming session from {source}{date_txt}: {clean_title}{cred_txt}."
                f"{(' ' + summary) if summary else ''}{fee_txt} Want me to share the session notes and set a calendar reminder?"
            )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_cde_invite_v1",
            template_params=[sal, title, f"{source}{date_txt}"],
            rationale=f"CDE opportunity from {source} matched to merchant category {ctx.category_slug}.",
            evidence_used=evidence,
            topic="cde_opportunity",
        )

    if kind == "category_trend_movement":
        trends = c.get("trend_signals") or []
        top_trend = trends[0] if trends and isinstance(trends[0], dict) else {}
        query = payload.get("query") or (digest or {}).get("title") or top_trend.get("query") or "category demand"
        delta_yoy = payload.get("delta_yoy") if payload.get("delta_yoy") is not None else top_trend.get("delta_yoy")
        delta_txt = f" (+{round(float(delta_yoy) * 100)}% YoY)" if delta_yoy is not None else ""
        city = ident.get("city") or ""
        evidence.append(f"trend:{query}")

        perf_txt = ""
        if perf.get("ctr") is not None and pstats.get("avg_ctr") is not None:
            perf_txt = f" Your current CTR is {format_rate_pct(float(perf['ctr']))} vs category avg {format_rate_pct(float(pstats['avg_ctr']))}."
            evidence.append("merchant.performance.ctr")

        body = (
            f"{sal}, search demand for '{query}'{delta_txt} is rising"
            f"{(' in ' + city) if city else ''}.{perf_txt} "
            f"Want me to draft a Google post highlighting this service for your listing?"
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_trend_alert_v1",
            template_params=[sal, f"{query}{delta_txt}", "Draft Google post"],
            rationale=f"Category trend movement on '{query}' anchored to merchant listing CTR.",
            evidence_used=evidence,
            topic="category_trend_movement",
        )

    # research_digest / category_research_digest_release / research_digest_release
    if digest:
        title = digest.get("title", "New category research update")
        source = digest.get("source", "Category digest")
        trial_n = digest.get("trial_n")
        summary = digest.get("summary", "")
        actionable = digest.get("actionable", "")
        seg = digest.get("patient_segment")
        evidence.append(f"category.digest:{digest.get('id', 'item')}:{source}")

        anchor_bits: List[str] = []
        if seg == "high_risk_adults" and cagg.get("high_risk_adult_count"):
            anchor_bits.append(f"relevant for your {cagg['high_risk_adult_count']} high-risk adult patients")
            evidence.append(f"merchant.customer_aggregate.high_risk_adult_count={cagg['high_risk_adult_count']}")
        elif cagg.get("lapsed_180d_plus"):
            anchor_bits.append(f"especially with {cagg['lapsed_180d_plus']} patients overdue 180+ days")
            evidence.append(f"merchant.customer_aggregate.lapsed_180d_plus={cagg['lapsed_180d_plus']}")
        elif perf.get("ctr") is not None and pstats.get("avg_ctr") is not None:
            anchor_bits.append(
                f"useful while lifting your {format_rate_pct(float(perf['ctr']))} CTR toward the {format_rate_pct(float(pstats['avg_ctr']))} category avg"
            )
            evidence.append("merchant.performance.ctr")

        trial_txt = f" (n={trial_n:,})" if isinstance(trial_n, int) else ""
        anchor_txt = f" ({anchor_bits[0]})" if anchor_bits else ""
        # Use summary concisely only if it adds key numbers not already in title
        summary_short = ""
        if summary:
            first_sent = summary.split(". ")[0].strip().rstrip(".")
            if first_sent and first_sent.lower() not in title.lower():
                summary_short = f" {first_sent}."
        pc_note = " + a patient-ed WhatsApp draft" if ctx.category_slug in ("dentists", "pharmacies", "gyms", "salons") else ""

        if inp.language in ("hi", "hi-en mix"):
            body = (
                f"{sal}, {source} mein ek kaam ka update aaya hai{anchor_txt}: "
                f"{title}{trial_txt}.{summary_short} "
                f"Kya main iske short takeaways{pc_note} draft karke bhejun?"
            )
        else:
            body = (
                f"{sal}, {source}: {title}{trial_txt}{anchor_txt}.{summary_short}"
                f"{(' ' + actionable + '.') if actionable else ''} "
                f"Want me to send the brief takeaways{pc_note}?"
            )
        return StrategyDraft(
            body=body.strip(),
            cta="open_ended",
            send_as="vera",
            template_name="vera_research_digest_v1",
            template_params=[sal, f"{title} — {source}", "Send takeaways"],
            rationale=f"Grounded research digest item from {source} linked to merchant metrics/cohort.",
            evidence_used=evidence,
            topic="research_digest",
        )

    # Sparse fallback if no digest item existed
    perf_str = build_perf_summary(m, c)
    evidence.append("merchant.performance")
    body = (
        f"{sal}, sharing this week's {c.get('display_name', ctx.category_slug)} clinical & growth brief"
        f"{(' alongside your 30d snapshot (' + perf_str + ')') if perf_str else ''}. "
        f"Which service focus would you like me to draft an educational post for this week?"
    )
    return StrategyDraft(
        body=body.strip(),
        cta="open_ended",
        send_as="vera",
        template_name="vera_research_digest_v1",
        template_params=[sal, c.get("display_name", ctx.category_slug), "Draft educational post"],
        rationale="Research digest trigger with merchant performance baseline.",
        evidence_used=evidence,
        topic="research_digest",
    )
