from __future__ import annotations

from typing import Any, List

from app.strategies import StrategyDraft, StrategyInput
from app.strategies.base import merchant_salutation


def compose_supply_alert(inp: StrategyInput) -> StrategyDraft:
    ctx = inp.ctx
    m = ctx.merchant
    t = ctx.trigger
    payload = t.get("payload") if isinstance(t.get("payload"), dict) else {}
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    cagg = m.get("customer_aggregate") if isinstance(m.get("customer_aggregate"), dict) else {}

    sal = merchant_salutation(m, ctx.category_slug, inp.language)
    biz = ident.get("name", "your pharmacy")
    molecule = payload.get("molecule") or "listed medicine"
    batches = payload.get("affected_batches") or []
    batch_txt = ", ".join(str(b) for b in batches) if isinstance(batches, list) and batches else "flagged batches"
    mfr = payload.get("manufacturer")
    mfr_txt = f" by {mfr}" if mfr else ""
    digest = inp.digest_item
    source_txt = f" ({digest['source']})" if digest and digest.get("source") else ""
    summary_txt = f" {digest['summary']}" if digest and digest.get("summary") else ""

    chronic_cnt = cagg.get("chronic_rx_count")
    chronic_txt = (
        f" With {chronic_cnt} chronic-Rx customers in your roster, checking dispense records is high priority."
        if chronic_cnt
        else ""
    )
    evidence: List[str] = [f"molecule={molecule}", f"batches={batch_txt}"]
    if digest:
        evidence.append(f"category.digest:{digest.get('id')}")

    body = (
        f"{sal}, urgent supply alert for {biz}{source_txt}: voluntary recall on {molecule} "
        f"(batches: {batch_txt}){mfr_txt}.{summary_txt}{chronic_txt} "
        f"Want me to draft a patient replacement-pickup WhatsApp note + shelf-check list?"
    )
    return StrategyDraft(
        body=body.strip(),
        cta="binary_yes_no",
        send_as="vera",
        template_name="vera_compliance_alert_v1",
        template_params=[sal, f"{molecule} recall ({batch_txt})", "Draft patient replacement note"],
        rationale=f"Urgent supply alert naming exact molecule ({molecule}), batches ({batch_txt}), and source without unauthorized medical advice.",
        evidence_used=evidence,
        topic="supply_alert",
    )


def compose_unknown_trigger(inp: StrategyInput) -> StrategyDraft:
    """Safe adaptive strategy for unfamiliar trigger kinds with meaningful structured payloads."""
    ctx = inp.ctx
    m = ctx.merchant
    t = ctx.trigger
    kind = str(t.get("kind", "update"))
    payload = t.get("payload") if isinstance(t.get("payload"), dict) else {}
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    sal = merchant_salutation(m, ctx.category_slug, inp.language)
    biz = ident.get("name", "your business")

    # Extract up to 3 clean semantic key-value facts from unseen trigger payload
    extracted: List[str] = []
    evidence: List[str] = []
    for k in sorted(payload.keys()):
        if k in ("placeholder", "metric_or_topic", "merchant_id", "customer_id"):
            continue
        v = payload[k]
        if v is None or v == "" or isinstance(v, (dict, list)):
            continue
        label = k.replace("_", " ")
        extracted.append(f"{label}: {v}")
        evidence.append(f"trigger.payload.{k}={v}")
        if len(extracted) >= 3:
            break

    facts_txt = "; ".join(extracted) if extracted else f"update regarding {kind.replace('_', ' ')}"
    send_as = "merchant_on_behalf" if (t.get("scope") == "customer" and ctx.customer is not None) else "vera"
    offer_txt = f" Active offer: {inp.active_offer['title']}." if inp.active_offer else ""

    if send_as == "merchant_on_behalf" and ctx.customer is not None:
        cust_name = ((ctx.customer.get("identity") or {}).get("name")) or "there"
        body = (
            f"Hi {cust_name}, {biz} here — sharing a quick update ({facts_txt}).{offer_txt} "
            f"Reply YES if you would like more details."
        )
    else:
        body = (
            f"{sal}, quick update for {biz} ({kind.replace('_', ' ')}): {facts_txt}.{offer_txt} "
            f"Want me to prepare a short next-step draft based on this?"
        )

    return StrategyDraft(
        body=body.strip(),
        cta="binary_yes_no",
        send_as=send_as,
        template_name="vera_generic_update_v1" if send_as == "vera" else "merchant_followup_v1",
        template_params=[sal, facts_txt, "Prepare next step"],
        rationale=f"Adaptive composition for unseen trigger kind '{kind}' grounded strictly in extracted payload fields.",
        evidence_used=evidence,
        topic=kind,
    )
