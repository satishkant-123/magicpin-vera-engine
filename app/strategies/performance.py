from __future__ import annotations

from typing import List

from app.strategies import StrategyDraft, StrategyInput
from app.strategies.base import (
    build_delta_phrase,
    build_perf_summary,
    format_offer_clause,
    merchant_salutation,
)
from app.utils.formatting import format_pct_change, format_rate_pct
from app.utils.time_utils import format_human_date


def compose_performance(inp: StrategyInput) -> StrategyDraft:
    ctx = inp.ctx
    m = ctx.merchant
    c = ctx.category
    t = ctx.trigger
    kind = str(t.get("kind", "")).lower()
    payload = t.get("payload") if isinstance(t.get("payload"), dict) else {}
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    perf = m.get("performance") if isinstance(m.get("performance"), dict) else {}
    pstats = c.get("peer_stats") if isinstance(c.get("peer_stats"), dict) else {}
    cagg = m.get("customer_aggregate") if isinstance(m.get("customer_aggregate"), dict) else {}
    sub = m.get("subscription") if isinstance(m.get("subscription"), dict) else {}
    d7 = perf.get("delta_7d") if isinstance(perf.get("delta_7d"), dict) else {}

    sal = merchant_salutation(m, ctx.category_slug, inp.language)
    biz = ident.get("name", "your listing")
    locality = ident.get("locality", "")
    loc_txt = f" in {locality}" if locality else ""
    evidence: List[str] = []

    if kind == "perf_dip":
        metric = payload.get("metric")
        delta = payload.get("delta_pct")
        window = payload.get("window", "7d")
        baseline = payload.get("vs_baseline")
        has_neg_7d = any(isinstance(d7.get(k), (int, float)) and d7[k] < 0 for k in ("views_pct", "calls_pct", "ctr_pct"))

        if metric and delta is not None:
            delta_txt = f"{metric} dropped {abs(round(float(delta) * 100))}% over {window}"
            if baseline is not None:
                delta_txt += f" (vs {baseline} category avg)" if baseline == pstats.get("avg_calls_30d") else f" (vs {baseline} baseline)"
            evidence.append(f"trigger.payload:{metric}={delta}")
            is_actual_dip = float(delta) < 0
        else:
            delta_txt = build_delta_phrase(m) or f"30d snapshot shows {build_perf_summary(m, c)}"
            evidence.append("merchant.performance.delta_7d")
            is_actual_dip = has_neg_7d

        perf_30 = build_perf_summary(m, c)
        extra_notes: List[str] = []
        if ident.get("verified") is False:
            extra_notes.append("Your GBP listing is still unverified, which limits local search visibility.")
            evidence.append("merchant.identity.verified=False")
        elif inp.active_offer:
            extra_notes.append(f"Spotlighting your active offer ({inp.active_offer['title']}) in a fresh GBP post can lift inquiries.")
            evidence.append(f"merchant.offer:{inp.active_offer['title']}")
        elif inp.catalog_suggestion:
            extra_notes.append(f"Adding a clear service-price hook like '{inp.catalog_suggestion['title']}' can lift conversion.")
            evidence.append(f"category.offer_catalog:{inp.catalog_suggestion['title']}")

        if sub.get("status") == "active" and isinstance(sub.get("days_remaining"), int) and sub["days_remaining"] <= 14:
            extra_notes.append(f"Also noting your {sub.get('plan', 'Pro')} plan has {sub['days_remaining']} days remaining.")
            evidence.append(f"subscription.days_remaining={sub['days_remaining']}")

        note_str = (" " + " ".join(extra_notes)) if extra_notes else ""
        if inp.language in ("hi", "hi-en mix"):
            lead = f"dip alert" if is_actual_dip else "performance update"
            body = (
                f"{sal}, {biz} ka {lead}: {delta_txt}; 30d total: {perf_30}.{note_str} "
                f"Kya main ek fresh GBP update draft karun?"
            )
            rationale = f"Performance {'dip' if is_actual_dip else 'check'} grounded in {delta_txt}."
        else:
            if is_actual_dip:
                body = (
                    f"{sal}, flagging a dip at {biz}{loc_txt}: {delta_txt}; 30d total: {perf_30}.{note_str} "
                    f"Want me to draft a recovery GBP update to help bring inquiries back?"
                )
                rationale = f"Performance dip grounded in {delta_txt} and merchant listing state."
            else:
                body = (
                    f"{sal}, performance check for {biz}{loc_txt}: {delta_txt}; 30d total: {perf_30}.{note_str} "
                    f"Want me to draft a fresh GBP update to convert more of those views into calls?"
                )
                rationale = f"Performance check grounded honestly in non-negative 7d deltas ({delta_txt}) without mislabeling as a dip."

        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_performance_insight_v1",
            template_params=[sal, delta_txt, "Draft GBP update"],
            rationale=rationale,
            evidence_used=evidence,
            topic="perf_dip",
        )

    if kind == "seasonal_perf_dip":
        metric = payload.get("metric", "views")
        delta = payload.get("delta_pct")
        d_txt = format_pct_change(float(delta)) if delta is not None else build_delta_phrase(m)
        members = cagg.get("total_active_members")
        member_txt = f" on your {members} active members" if members else ""
        evidence.append("trigger.payload.is_expected_seasonal=True")
        if members:
            evidence.append(f"merchant.customer_aggregate.total_active_members={members}")

        season_note = ""
        for sb in c.get("seasonal_beats") or []:
            if isinstance(sb, dict) and "apr" in str(sb.get("month_range", "")).lower():
                season_note = f" ({sb['note']})"
                evidence.append(f"category.seasonal_beats:{sb['month_range']}")
                break

        body = (
            f"{sal}, your {metric} are {d_txt} this week — this lines up with the expected seasonal lull"
            f"{season_note}. Rather than pushing paid acquisition now, focusing retention{member_txt} gives better ROI. "
            f"Want me to draft an attendance check-in for your current roster?"
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_performance_insight_v1",
            template_params=[sal, f"{metric} {d_txt} seasonal lull", "Draft retention check-in"],
            rationale="Reframes expected seasonal performance dip toward member retention using category seasonal beat.",
            evidence_used=evidence,
            topic="seasonal_perf_dip",
        )

    if kind == "perf_spike":
        metric = payload.get("metric")
        delta = payload.get("delta_pct")
        driver = payload.get("likely_driver")
        has_pos_7d = any(isinstance(d7.get(k), (int, float)) and d7[k] > 0 for k in ("views_pct", "calls_pct", "ctr_pct"))

        if metric and delta is not None:
            spike_txt = f"{metric} up {format_pct_change(float(delta))} ({payload.get('window', '7d')})"
            evidence.append(f"trigger.payload:{metric}={delta}")
            is_actual_spike = float(delta) > 0
        else:
            spike_txt = build_delta_phrase(m) or build_perf_summary(m, c)
            evidence.append("merchant.performance.delta_7d")
            is_actual_spike = has_pos_7d

        driver_txt = f" — likely driven by {driver.replace('_', ' ')}" if driver else ""
        offer_txt = f" {format_offer_clause(inp.active_offer, inp.language)}" if inp.active_offer else ""
        lead = "strong momentum" if is_actual_spike else "recent activity snapshot"

        body = (
            f"{sal}, {lead} at {biz}{loc_txt}: {spike_txt}{driver_txt}; "
            f"30d: {build_perf_summary(m, c)}.{offer_txt} "
            f"Want me to draft a follow-up Google post to build on this?"
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_performance_insight_v1",
            template_params=[sal, spike_txt, "Draft follow-up post"],
            rationale=f"Performance update ({spike_txt}) leveraged for a grounded GBP follow-up draft.",
            evidence_used=evidence,
            topic="perf_spike",
        )

    if kind == "milestone_reached":
        metric = payload.get("metric")
        val_now = payload.get("value_now")
        milestone = payload.get("milestone_value")
        if metric and val_now is not None and milestone is not None:
            m_label = "reviews" if "review" in str(metric).lower() else str(metric).replace("_", " ")
            diff = max(0, int(milestone) - int(val_now))
            hook = f"{biz}{loc_txt} is at {val_now} {m_label} — just {diff} away from {milestone}"
            evidence.append(f"trigger.payload.value_now={val_now},milestone={milestone}")
            ask_step = "A short thank-you note asking happy recent visitors for a quick Google review can cross the mark cleanly. Want me to draft a 2-line review request?"
        else:
            perf_str = build_perf_summary(m, c)
            hook = f"{biz}{loc_txt} logged {perf_str} over the last {perf.get('window_days', 30)} days"
            evidence.append("merchant.performance.views")
            if inp.active_offer:
                ask_step = f"Spotlight '{inp.active_offer['title']}' in a fresh GBP post to convert more views into calls. Want me to draft it?"
            elif inp.catalog_suggestion:
                ask_step = f"Adding a clear hook like '{inp.catalog_suggestion['title']}' can lift calls from your existing views. Want me to draft a GBP post?"
            else:
                ask_step = "Want me to draft a quick thank-you + review-request note for recent visitors?"

        body = f"{sal}, milestone check: {hook}. {ask_step}"
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_milestone_v1",
            template_params=[sal, hook, "Draft follow-up"],
            rationale="Celebrates concrete milestone/volume and proposes a tailored, low-friction next step.",
            evidence_used=evidence,
            topic="milestone_reached",
        )

    if kind == "review_theme_emerged":
        theme = payload.get("theme")
        occ = payload.get("occurrences_30d")
        quote = payload.get("common_quote")
        if not theme and isinstance(m.get("review_themes"), list) and m["review_themes"]:
            neg_themes = [rt for rt in m["review_themes"] if isinstance(rt, dict) and rt.get("sentiment") == "neg"]
            picked = neg_themes[0] if neg_themes else m["review_themes"][0]
            theme = picked.get("theme")
            occ = picked.get("occurrences_30d")
            quote = picked.get("common_quote")

        theme_clean = str(theme or "customer feedback").replace("_", " ")
        occ_txt = f" ({occ} mentions in 30d)" if occ else ""
        quote_txt = f' — e.g. "{quote}"' if quote else ""
        evidence.append(f"review_theme:{theme_clean}")

        body = (
            f"{sal}, spotted a recurring review theme at {biz}: '{theme_clean}'{occ_txt}{quote_txt}. "
            f"Addressing this in your listing FAQ and a polite reply template helps protect your rating "
            f"(category avg: {pstats.get('avg_rating', 4.4)}★). "
            f"Want me to draft a response template + quick FAQ note?"
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_review_theme_v1",
            template_params=[sal, f"{theme_clean}{occ_txt}", "Draft response template"],
            rationale=f"Surfaces concrete review theme '{theme_clean}' with occurrence count and response draft offer.",
            evidence_used=evidence,
            topic="review_theme_emerged",
        )

    if kind == "competitor_opened":
        comp_name = payload.get("competitor_name")
        dist = payload.get("distance_km")
        their_offer = payload.get("their_offer")
        opened = payload.get("opened_date")
        if comp_name:
            dist_txt = f" ({dist} km away)" if dist is not None else ""
            offer_txt = f" running '{their_offer}'" if their_offer else ""
            opened_txt = f" (opened {format_human_date(opened)})" if opened else ""
            hook = f"local competition alert: {comp_name} opened{dist_txt}{loc_txt}{opened_txt}{offer_txt}."
            evidence.append(f"trigger.payload.competitor_name={comp_name}")
        else:
            hook = f"local competition in {locality or ident.get('city', 'your area')} is shifting."
            evidence.append("merchant.identity.locality")

        my_offer = f" Your '{inp.active_offer['title']}' is already active" if inp.active_offer else ""
        ctr_txt = ""
        if perf.get("ctr") is not None and pstats.get("avg_ctr") is not None:
            ctr_txt = f" (your CTR is {format_rate_pct(float(perf['ctr']))} vs {format_rate_pct(float(pstats['avg_ctr']))} category avg)"

        body = (
            f"{sal}, {hook}{my_offer}{ctr_txt}. "
            f"Refreshing your Google posts and highlighting your differentiator helps retain local searchers. "
            f"Want me to draft a positioning post for {biz}?"
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="vera",
            template_name="vera_competitor_alert_v1",
            template_params=[sal, hook, "Draft positioning post"],
            rationale="Grounded competitor alert without attributing unverified causal drops.",
            evidence_used=evidence,
            topic="competitor_opened",
        )

    # gbp_unverified
    uplift = payload.get("estimated_uplift_pct")
    v_path = str(payload.get("verification_path") or "phone or postcard").replace("_", " ")
    uplift_txt = f" (verified listings often see ~{round(float(uplift) * 100)}% more discovery)" if uplift else ""
    evidence.append(f"merchant.identity.verified={ident.get('verified', False)}")

    body = (
        f"{sal}, {biz}{loc_txt} still shows as unverified on Google Business Profile — "
        f"current 30d views are {perf.get('views', 0):,} with {perf.get('calls', 0)} calls{uplift_txt}. "
        f"Verification is available via {v_path}. Want me to send the 3-step verification checklist?"
    )
    return StrategyDraft(
        body=body.strip(),
        cta="binary_yes_no",
        send_as="vera",
        template_name="vera_gbp_verify_v1",
        template_params=[sal, biz, v_path],
        rationale="Targets unverified GBP status with merchant's current 30d view/call baseline and verification path.",
        evidence_used=evidence,
        topic="gbp_unverified",
    )
