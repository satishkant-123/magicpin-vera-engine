from __future__ import annotations

from typing import Dict, List, Set, Tuple

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.config import settings
from app.conversation.state_machine import ConversationState
from app.engine.composer import compose_resolved
from app.engine.context_resolver import resolve_from_snapshot
from app.engine.eligibility import check_eligibility
from app.engine.signal_ranker import RankedCandidate, score_candidate
from app.schemas import TickAction, TickRequest, TickResponse
from app.state import app_state
from app.storage.conversation_store import ConversationRecord
from app.utils.time_utils import parse_iso_datetime


router = APIRouter(prefix="/v1", tags=["tick"])


@router.post("/tick", response_model=TickResponse)
async def tick(body: TickRequest):
    now_dt = parse_iso_datetime(body.now)
    if now_dt is None:
        return JSONResponse(
            status_code=400,
            content={
                "accepted": False,
                "reason": "invalid_timestamp",
                "details": f"Invalid ISO-8601 'now': '{body.now}'.",
            },
        )

    if not body.available_triggers:
        return TickResponse(actions=[])

    # Deduplicate trigger IDs deterministically preserving input order
    seen_tids: Set[str] = set()
    unique_tids: List[str] = []
    for tid in body.available_triggers:
        if tid and tid not in seen_tids:
            seen_tids.add(tid)
            unique_tids.append(tid)

    # Take an atomic point-in-time snapshot of all 4 context scopes
    snapshot = app_state.context_store.snapshot()

    actions: List[TickAction] = []
    with app_state.tick_lock:
        ranked: List[RankedCandidate] = []
        for tid in unique_tids:
            ctx, _ = resolve_from_snapshot(snapshot, tid)
            if ctx is None:
                continue
            elig = check_eligibility(
                ctx=ctx,
                now_dt=now_dt,
                suppression_store=app_state.suppression_store,
                conversation_store=app_state.conversation_store,
            )
            if not elig.eligible:
                continue
            ranked.append(score_candidate(ctx, elig, now_dt, app_state.suppression_store))

        ranked.sort(key=lambda r: r.sort_key())

        chosen_recipients: Set[Tuple[str, str]] = set()
        for cand in ranked:
            if len(actions) >= settings.max_tick_actions:
                break

            ctx = cand.ctx
            is_cust = str(ctx.trigger.get("scope", "")).lower() == "customer" and ctx.customer is not None
            rec_cust_id = ctx.customer_id if is_cust else None
            recip_pair = (ctx.merchant_id, rec_cust_id or "__merchant__")

            # At most one proactive message per recipient per tick
            if recip_pair in chosen_recipients:
                continue

            comp = compose_resolved(ctx, now_dt=now_dt)
            if comp.validation_errors or not comp.body:
                # Both primary and fallback validation failed; suppress safely
                continue

            if app_state.suppression_store.is_duplicate_body(ctx.merchant_id, rec_cust_id, comp.body):
                continue

            conv_id = app_state.next_conversation_id(ctx.merchant_id, ctx.trigger_id, rec_cust_id)

            action = TickAction(
                conversation_id=conv_id,
                merchant_id=ctx.merchant_id,
                customer_id=rec_cust_id,
                send_as="merchant_on_behalf" if is_cust else "vera",
                trigger_id=ctx.trigger_id,
                template_name=comp.template_name,
                template_params=comp.template_params,
                body=comp.body,
                cta=comp.cta,
                suppression_key=comp.suppression_key,
                rationale=comp.rationale,
            )

            # Atomically commit suppression & conversation state
            app_state.suppression_store.record_send(
                merchant_id=ctx.merchant_id,
                customer_id=rec_cust_id,
                trigger_id=ctx.trigger_id,
                suppression_key=comp.suppression_key,
                body=comp.body,
                sent_at=now_dt,
                is_proactive_nudge=True,
            )

            conv_rec = ConversationRecord(
                conversation_id=conv_id,
                merchant_id=ctx.merchant_id,
                customer_id=rec_cust_id,
                send_as=action.send_as,
                trigger_id=ctx.trigger_id,
                trigger_kind=str(ctx.trigger.get("kind", "")),
                suppression_key=comp.suppression_key,
                state=ConversationState.INITIATED.value,
                original_proposal={
                    "body": comp.body,
                    "cta": comp.cta,
                    "offer_title": comp.offer_title,
                    "offered_slots": comp.offered_slots,
                    "trigger_kind": str(ctx.trigger.get("kind", "")),
                    "topic": comp.topic,
                    "evidence_used": comp.evidence_used,
                },
                last_cta=comp.cta,
                last_outbound_body=comp.body,
                created_at=now_dt,
                turn_count=1,
            )
            app_state.conversation_store.create(conv_rec)

            chosen_recipients.add(recip_pair)
            actions.append(action)

    return TickResponse(actions=actions)
