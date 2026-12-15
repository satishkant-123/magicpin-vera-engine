from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from app.conversation.auto_reply_detector import detect_auto_reply
from app.conversation.intent_classifier import classify_intent
from app.conversation.state_machine import ConversationState
from app.engine.fact_extractor import owner_greeting_name
from app.engine.language_engine import detect_message_language, resolve_target_language
from app.engine.offer_selector import get_active_merchant_offers
from app.schemas import ReplyRequest
from app.storage.context_store import ContextStore
from app.storage.conversation_store import ConversationRecord, ConversationStore
from app.storage.suppression_store import SuppressionStore
from app.utils.hashing import canonical_hash, normalize_text_for_fingerprint
from app.utils.time_utils import parse_iso_datetime


class ReplyEngine:
    """Stateful multi-turn conversation engine for /v1/reply."""

    def __init__(
        self,
        context_store: ContextStore,
        conversation_store: ConversationStore,
        suppression_store: SuppressionStore,
    ) -> None:
        self.context_store = context_store
        self.conversation_store = conversation_store
        self.suppression_store = suppression_store

    def handle_reply(self, req: ReplyRequest) -> Tuple[int, Dict[str, Any]]:
        received_dt = parse_iso_datetime(req.received_at)
        if received_dt is None:
            return 400, {
                "accepted": False,
                "reason": "invalid_timestamp",
                "details": f"Invalid ISO-8601 received_at: '{req.received_at}'.",
            }

        payload_hash = canonical_hash(
            {
                "conversation_id": req.conversation_id,
                "merchant_id": req.merchant_id,
                "customer_id": req.customer_id,
                "from_role": req.from_role,
                "message": req.message,
                "turn_number": req.turn_number,
            }
        )

        lock = self.conversation_store.get_lock()
        with lock:
            existing = self.conversation_store.get(req.conversation_id)
            if existing is not None:
                # Validate recipient identity if conversation already exists
                if req.merchant_id and existing.merchant_id != "unknown_merchant" and req.merchant_id != existing.merchant_id:
                    return 400, {
                        "accepted": False,
                        "reason": "recipient_mismatch",
                        "details": "merchant_id does not match existing conversation.",
                    }
                if req.customer_id is not None and existing.customer_id is not None and req.customer_id != existing.customer_id:
                    return 400, {
                        "accepted": False,
                        "reason": "recipient_mismatch",
                        "details": "customer_id does not match existing conversation.",
                    }

                # Idempotency check on (conversation_id, turn_number)
                if req.turn_number in existing.processed_turns:
                    prev_hash = existing.turn_payload_hashes.get(req.turn_number)
                    if prev_hash == payload_hash:
                        return 200, dict(existing.processed_turns[req.turn_number])
                    return 409, {
                        "accepted": False,
                        "reason": "conflicting_duplicate_turn",
                        "details": f"Turn {req.turn_number} already processed with different content.",
                    }

            rec = self.conversation_store.get_or_create_for_reply(
                conversation_id=req.conversation_id,
                merchant_id=req.merchant_id,
                customer_id=req.customer_id,
                from_role=req.from_role,
            )

            resp = self._compute_next_turn(rec, req, received_dt)
            self.conversation_store.save_turn_result(
                req.conversation_id, req.turn_number, payload_hash, resp
            )
            return 200, resp

    def _compute_next_turn(
        self,
        rec: ConversationRecord,
        req: ReplyRequest,
        received_dt: Any,
    ) -> Dict[str, Any]:
        # Resolve fresh contexts if available
        m_entry = self.context_store.get("merchant", rec.merchant_id)
        merchant = m_entry.payload if m_entry else {}
        cat_slug = str(merchant.get("category_slug", ""))
        c_entry = self.context_store.get("category", cat_slug) if cat_slug else None
        category = c_entry.payload if c_entry else {}
        cust_entry = self.context_store.get("customer", rec.customer_id) if rec.customer_id else None
        customer = cust_entry.payload if cust_entry else None

        # Language detection per turn
        turn_lang = detect_message_language(req.message)
        if turn_lang != "en":
            rec.preferred_language = turn_lang
        elif rec.preferred_language is None:
            rec.preferred_language = resolve_target_language(
                merchant, customer=customer, send_as=rec.send_as, live_reply_messages=[req.message]
            )
        lang = rec.preferred_language or "en"

        rec.turn_count = max(rec.turn_count, req.turn_number)
        rec.inbound_history.append(
            {"turn": req.turn_number, "from": req.from_role, "message": req.message, "ts": req.received_at}
        )

        msg_fp = normalize_text_for_fingerprint(req.message)
        if msg_fp:
            rec.repeated_reply_fingerprints[msg_fp] = rec.repeated_reply_fingerprints.get(msg_fp, 0) + 1
        conv_rep = rec.repeated_reply_fingerprints.get(msg_fp, 0)
        recip_rep = self.conversation_store.record_recipient_message_fingerprint(
            rec.merchant_id, rec.customer_id, req.message
        )

        # 1. Auto-reply detection (Scenario A)
        auto = detect_auto_reply(
            req.message,
            conv_repeat_count=conv_rep,
            recipient_repeat_count=recip_rep,
        )
        if auto.is_auto_reply:
            rec.consecutive_auto_replies += 1
            rec.detected_intents.append("AUTO_REPLY")
            self.suppression_store.record_inbound_reply(
                rec.merchant_id, rec.customer_id, received_dt, is_auto_reply=True
            )
            max_seen = max(rec.consecutive_auto_replies, auto.repeat_count)

            # End no later than the 3rd repeated canned response
            if max_seen >= 3:
                rec.state = ConversationState.ENDED.value
                return {
                    "action": "end",
                    "rationale": (
                        f"Detected repeated canned auto-reply ({max_seen}x via {auto.matched_pattern}); "
                        f"ending gracefully without wasting further turns."
                    ),
                }
            # On 2nd auto-reply, wait 24h
            if max_seen == 2:
                rec.state = ConversationState.AUTO_REPLY_SUSPECTED.value
                self.suppression_store.record_deferral(rec.merchant_id, rec.customer_id, received_dt, 86400)
                return {
                    "action": "wait",
                    "wait_seconds": 86400,
                    "rationale": "Repeated auto-reply detected (2x); backing off 24h for owner availability.",
                }
            # On 1st auto-reply: if ambiguous, allow one owner-flag prompt; if clear, wait or send one owner-flag prompt
            rec.state = ConversationState.AUTO_REPLY_SUSPECTED.value
            sal = owner_greeting_name(merchant, cat_slug) if merchant else ""
            who = f"{sal}, when you see this" if sal and sal != "there" else "when the owner sees this"
            body = self._ensure_non_duplicate(
                rec,
                f"Looks like an automated reply — {who}, just reply YES if you'd like me to proceed.",
                "Just checking when the owner is available — reply YES anytime to continue.",
            )
            return {
                "action": "send",
                "body": body,
                "cta": "binary_yes_no",
                "rationale": "Detected first auto-reply; sent one brief owner-flag prompt.",
            }

        # Human inbound message resets consecutive auto-replies & opens 24h WhatsApp session window
        rec.consecutive_auto_replies = 0
        rec.last_inbound_at = received_dt
        self.suppression_store.record_inbound_reply(
            rec.merchant_id, rec.customer_id, received_dt, is_auto_reply=False
        )

        # 2. Classify human intent
        offered_slots = rec.original_proposal.get("offered_slots") or []
        intent_res = classify_intent(req.message, offered_slots=offered_slots)
        rec.detected_intents.append(intent_res.intent)

        # 3. Opt-out / Hostility (Scenario C)
        if intent_res.intent in ("OPT_OUT", "HOSTILITY"):
            rec.state = ConversationState.OPTED_OUT.value
            self.suppression_store.record_opt_out(rec.merchant_id, rec.customer_id, intent_res.intent)
            return {
                "action": "end",
                "rationale": f"Recipient signaled {intent_res.intent.lower()}; ending immediately and suppressing future proactive outreach.",
            }

        # 4. Rejection
        if intent_res.intent == "REJECTION":
            rec.state = ConversationState.ENDED.value
            return {
                "action": "end",
                "rationale": "Recipient declined the proposal; gracefully ending conversation without re-pitching.",
            }

        # 5. Request to wait / deferral
        if intent_res.intent == "REQUEST_WAIT":
            rec.state = ConversationState.DEFERRED.value
            self.suppression_store.record_deferral(rec.merchant_id, rec.customer_id, received_dt, 1800)
            return {
                "action": "wait",
                "wait_seconds": 1800,
                "rationale": "Recipient asked to defer; backing off 30 minutes before follow-up.",
            }

        # 6. Off-topic curveball (Scenario C)
        if intent_res.intent == "OFF_TOPIC":
            rec.state = ConversationState.ENGAGED.value
            raw_topic = rec.original_proposal.get("topic")
            topic_phrase = f"your {raw_topic.replace('_', ' ')}" if raw_topic else "your listing growth"
            body = self._ensure_non_duplicate(
                rec,
                f"I can only help with your business listing, customer outreach, and {topic_phrase} — "
                f"you'll want a specialist for that request. Want to continue with {topic_phrase}?",
                "That topic is outside Vera's listing-growth scope — want to pick up where we left off on your listing?",
            )
            return {
                "action": "send",
                "body": body,
                "cta": "binary_yes_no",
                "rationale": "Polite boundary on off-topic request while keeping conversation focused on merchant growth.",
            }

        # 7. Slot selection (Scenario E: customer booking)
        if intent_res.intent == "SLOT_SELECTION" and intent_res.selected_slot_index is not None:
            chosen = offered_slots[intent_res.selected_slot_index]
            rec.selected_slot = chosen
            rec.state = ConversationState.AWAITING_CONFIRMATION.value
            biz = ((merchant.get("identity") or {}).get("name")) or "the clinic"
            if lang in ("hi", "hi-en mix"):
                body = (
                    f"Noted — aapki {chosen} slot request {biz} ke schedule ke liye note kar li hai. "
                    f"Team slot verify karke final confirmation bhejegi. CONFIRM reply karein to lock request."
                )
            else:
                body = (
                    f"Got it — I've recorded your request for {chosen} with {biz}. "
                    f"Our team will verify availability and send final booking confirmation shortly. Reply CONFIRM to submit this request."
                )
            body = self._ensure_non_duplicate(rec, body, f"Recorded your {chosen} slot request — reply CONFIRM to submit.")
            return {
                "action": "send",
                "body": body,
                "cta": "binary_confirm_cancel",
                "rationale": f"Customer selected offered slot '{chosen}'; clearly distinguishes booking request from confirmed booking.",
            }

        # 8. Reschedule request
        if intent_res.intent == "RESCHEDULE":
            rec.state = ConversationState.ENGAGED.value
            body = self._ensure_non_duplicate(
                rec,
                "No problem — share your preferred day and time window (for example weekday evening or Saturday morning) and we'll check open slots.",
                "Please reply with a day and time window that suits you best.",
            )
            return {
                "action": "send",
                "body": body,
                "cta": "open_ended",
                "rationale": "Customer requested rescheduling; asking for preferred day/time window.",
            }

        # 9. Intent transition: Acceptance / Action Request (Scenario B)
        if intent_res.intent in ("ACTION_REQUEST", "ACCEPTANCE"):
            return self._handle_acceptance(rec, merchant, category, lang)

        # 10. Objections (Scenario D)
        if intent_res.intent == "OBJECTION":
            return self._handle_objection(rec, merchant, category, intent_res.objection_type or "general", lang)

        # 11. Price / performance / service pivot questions
        if intent_res.intent == "DIFFERENT_SERVICE":
            return self._handle_different_service(rec, merchant, category)

        if intent_res.intent == "PERFORMANCE_QUESTION":
            return self._handle_performance_question(rec, merchant, category)

        if intent_res.intent == "PRICE_QUESTION":
            return self._handle_price_question(rec, merchant, lang)

        # 12. Substantive answer (e.g., merchant answered curious_ask_due)
        if intent_res.intent == "SUBSTANTIVE_ANSWER":
            rec.state = ConversationState.ACTION_READY.value
            sal = owner_greeting_name(merchant, cat_slug) if merchant else "there"
            biz = ((merchant.get("identity") or {}).get("name")) or "your business"
            body = self._ensure_non_duplicate(
                rec,
                f"Thanks {sal} — here is a ready draft based on '{req.message.strip()}':\n"
                f"GBP Post: \"{biz} — featured this week: {req.message.strip()}. Book or call us for details.\"\n"
                f"Reply CONFIRM if you'd like me to save this draft for publishing.",
                f"Drafted your GBP post around '{req.message.strip()}'. Reply CONFIRM to finalize.",
            )
            return {
                "action": "send",
                "body": body,
                "cta": "binary_confirm_cancel",
                "rationale": "Converted merchant's substantive reply into an actionable GBP post draft without re-qualifying.",
            }

        # 13. Details request / Ambiguous
        rec.state = ConversationState.ENGAGED.value
        topic = rec.original_proposal.get("topic", "listing growth")
        body = self._ensure_non_duplicate(
            rec,
            f"Happy to clarify — this focuses on {topic.replace('_', ' ')} using your listing's current data so you can review a ready draft before anything goes out. Reply YES if you'd like me to prepare the draft.",
            "Here's the quick summary: I can prepare a ready draft for your review with zero changes made until you confirm. Reply YES to see the draft.",
        )
        return {
            "action": "send",
            "body": body,
            "cta": "binary_yes_no",
            "rationale": "Clarified proposal scope grounded in existing context with low-friction binary CTA.",
        }

    def _handle_acceptance(
        self,
        rec: ConversationRecord,
        merchant: Dict[str, Any],
        category: Dict[str, Any],
        lang: str,
    ) -> Dict[str, Any]:
        # Check if originally proposed offer is still active
        proposed_offer = rec.original_proposal.get("offer_title")
        if proposed_offer and merchant:
            active_titles = {o.get("title") for o in get_active_merchant_offers(merchant)}
            if proposed_offer not in active_titles:
                rec.state = ConversationState.ENGAGED.value
                alt = next(iter(active_titles), None)
                alt_txt = f" Active right now: {alt}." if alt else " No other active offer is currently listed."
                body = self._ensure_non_duplicate(
                    rec,
                    f"Heads up before proceeding: '{proposed_offer}' is no longer active in your latest catalog.{alt_txt} "
                    f"Reply CONFIRM if you want the draft updated without that offer, or share what you'd like featured.",
                    f"Note: '{proposed_offer}' expired in your updated catalog. Let me know how you'd like to proceed.",
                )
                return {
                    "action": "send",
                    "body": body,
                    "cta": "open_ended",
                    "rationale": "Detected that previously proposed offer is no longer active; explained change instead of silently substituting.",
                }

        rec.state = ConversationState.ACTION_READY.value
        cat_slug = str(merchant.get("category_slug", ""))
        sal = owner_greeting_name(merchant, cat_slug) if merchant else "there"
        biz = ((merchant.get("identity") or {}).get("name")) or "your business"
        topic = str(rec.original_proposal.get("topic") or "").lower()

        if rec.synthetic or not topic:
            # Unknown conversation_id (e.g. simulator conv_intent_1) -> switch immediately to concrete action mode, ZERO qualifying questions
            if lang in ("hi", "hi-en mix"):
                body = (
                    f"Done — action mode shuru. Main abhi aapke liye GBP update aur customer outreach draft ready kar rahi hoon. "
                    f"Bas CONFIRM likh dein ya apna preferred service/offer bhej dein taaki draft finalize ho."
                )
            else:
                body = (
                    "Proceeding right away — I'm preparing your ready-to-review draft and next-step checklist now. "
                    "Reply CONFIRM with the exact service or update you want prioritized, and I'll finalize the copy here."
                )
        elif "research" in topic or "cde" in topic or "regulation" in topic:
            body = (
                f"{sal}, here is your ready draft for {biz} — copy or edit before sharing:\n"
                f"\"Sharing an evidence-backed update from our team: preventive check-ins make a measurable difference. Message us to schedule your visit.\"\n"
                f"Reply CONFIRM to mark this draft ready for your GBP post."
            )
        elif "refill" in topic or "recall" in topic or "appointment" in topic:
            body = (
                f"Thank you — we've noted your confirmation for {biz} and queued your request for team verification. "
                f"We'll message you once the slot/dispatch is confirmed."
            )
            rec.state = ConversationState.COMPLETED.value
            return {
                "action": "send",
                "body": self._ensure_non_duplicate(rec, body, "Confirmation noted — our team will verify and follow up shortly."),
                "cta": "none",
                "rationale": "Customer confirmed request; recorded cleanly without fabricating external confirmation.",
            }
        else:
            offer_part = f" featuring '{proposed_offer}'" if proposed_offer else ""
            body = (
                f"{sal}, here is the ready draft for {biz}{offer_part} (prepared for review, not yet published):\n"
                f"\"Visit {biz} this week{offer_part}. Message us to book your slot.\"\n"
                f"Reply CONFIRM to finalize this draft or reply with any edit."
            )

        body = self._ensure_non_duplicate(
            rec,
            body,
            "Proceeding now — here is the next step draft for your review. Reply CONFIRM to finalize.",
        )
        return {
            "action": "send",
            "body": body,
            "cta": "binary_confirm_cancel",
            "rationale": "Honored explicit commitment by switching immediately to action draft with zero re-qualification.",
        }

    def _handle_objection(
        self,
        rec: ConversationRecord,
        merchant: Dict[str, Any],
        category: Dict[str, Any],
        obj_type: str,
        lang: str,
    ) -> Dict[str, Any]:
        rec.known_objections.append(obj_type)
        rec.state = ConversationState.ENGAGED.value
        perf = merchant.get("performance") if isinstance(merchant.get("performance"), dict) else {}
        views = perf.get("views")
        calls = perf.get("calls")
        active_offers = get_active_merchant_offers(merchant)

        if obj_type == "no_time":
            body = (
                "Completely understand — I'll do the drafting so your review takes under 2 minutes, "
                "and nothing goes live without your confirm. Want me to drop a 3-line draft right here?"
            )
        elif obj_type == "expensive":
            plan_txt = ((merchant.get("subscription") or {}).get("plan")) or "current"
            body = (
                f"Fair concern — using your existing {plan_txt} setup and Google Business Profile posts requires zero extra ad spend. "
                f"Want to start with a free GBP post draft first?"
            )
        elif obj_type == "already_running":
            offer_txt = f" (like '{active_offers[0]['title']}')" if active_offers else ""
            body = (
                f"That's great — instead of adding a new discount, we can spotlight your existing offer{offer_txt} "
                f"on GBP where you already had {views:,} views. Want a quick post draft?"
                if views
                else f"Great — we can simply amplify your existing offer{offer_txt} without changing pricing. Want a quick draft?"
            )
        else:
            perf_bit = f"Your listing currently gets {views:,} views and {calls} calls over 30d. " if (views and calls is not None) else ""
            body = (
                f"{perf_bit}Keeping your GBP active with concrete, verifiable updates helps turn existing views into calls without extra ad spend. "
                f"Want to preview one short draft?"
            )

        body = self._ensure_non_duplicate(rec, body, "Understood — would you like a 2-minute no-obligation draft to review?")
        return {
            "action": "send",
            "body": body,
            "cta": "binary_yes_no",
            "rationale": f"Addressed '{obj_type}' objection using grounded merchant context without inventing ROI or discounts.",
        }

    def _handle_price_question(
        self,
        rec: ConversationRecord,
        merchant: Dict[str, Any],
        lang: str,
    ) -> Dict[str, Any]:
        rec.state = ConversationState.ENGAGED.value
        active = get_active_merchant_offers(merchant)
        if active:
            titles = ", ".join(o["title"] for o in active[:2])
            body = f"Currently active: {titles}. Would you like to proceed with that?"
        else:
            body = "There is no pre-set offer price attached here — share the service and price you want to feature and I'll draft it."
            return {
                "action": "send",
                "body": self._ensure_non_duplicate(rec, body, "Please share the service and price you'd like to use."),
                "cta": "open_ended",
                "rationale": "Answered price question honestly without inventing prices.",
            }
        return {
            "action": "send",
            "body": self._ensure_non_duplicate(rec, body, f"Active listing: {active[0]['title']}. Reply YES to use it."),
            "cta": "binary_yes_no",
            "rationale": "Answered price question strictly from active merchant offers.",
        }

    def _handle_different_service(
        self,
        rec: ConversationRecord,
        merchant: Dict[str, Any],
        category: Dict[str, Any],
    ) -> Dict[str, Any]:
        rec.state = ConversationState.ENGAGED.value
        active = get_active_merchant_offers(merchant)
        if active:
            hint = f" (currently active: {', '.join(o['title'] for o in active[:2])})"
        else:
            cat_items = [x.get("title") for x in (category.get("offer_catalog") or []) if isinstance(x, dict) and x.get("title")]
            hint = f" (examples in your category: {', '.join(cat_items[:2])})" if cat_items else ""
        body = self._ensure_non_duplicate(
            rec,
            f"Got it — which specific service would you like to focus on instead{hint}? Reply with the service name and I'll prepare a fresh draft.",
            "Please share which service you'd like to prioritize and I'll prepare a tailored draft.",
        )
        return {
            "action": "send",
            "body": body,
            "cta": "open_ended",
            "rationale": "Pivoted cleanly to merchant's preferred service anchored to active offers/category catalog.",
        }

    def _handle_performance_question(
        self,
        rec: ConversationRecord,
        merchant: Dict[str, Any],
        category: Dict[str, Any],
    ) -> Dict[str, Any]:
        rec.state = ConversationState.ENGAGED.value
        perf = merchant.get("performance") if isinstance(merchant.get("performance"), dict) else {}
        ident = merchant.get("identity") if isinstance(merchant.get("identity"), dict) else {}
        pstats = category.get("peer_stats") if isinstance(category.get("peer_stats"), dict) else {}
        d7 = perf.get("delta_7d") if isinstance(perf.get("delta_7d"), dict) else {}

        bits = []
        if perf.get("views") is not None:
            bits.append(f"{perf['views']:,} views (30d)")
        if d7.get("views_pct") is not None:
            bits.append(f"7d views {round(float(d7['views_pct']) * 100):+d}%")
        if perf.get("ctr") is not None and pstats.get("avg_ctr") is not None:
            bits.append(f"CTR {float(perf['ctr']) * 100:.1f}% vs {float(pstats['avg_ctr']) * 100:.1f}% category avg")

        diag = []
        if ident.get("verified") is False:
            diag.append("your GBP listing is unverified")
        signals = [str(s) for s in (merchant.get("signals") or [])]
        if any("stale_posts" in s for s in signals):
            diag.append("Google posts are stale")
        if not get_active_merchant_offers(merchant):
            diag.append("no active offer is live")

        summary = "; ".join(bits) if bits else "latest listing metrics"
        cause_txt = f" Likely contributors in your data: {', '.join(diag)}." if diag else " Fresh GBP posts and review responses can help recover visibility."
        body = self._ensure_non_duplicate(
            rec,
            f"Looking at your snapshot ({summary}):{cause_txt} Want me to draft a fresh GBP update to help lift views?",
            f"Your latest snapshot shows {summary}.{cause_txt} Want a quick GBP recovery draft?",
        )
        return {
            "action": "send",
            "body": body,
            "cta": "binary_yes_no",
            "rationale": "Answered performance question directly from merchant performance metrics, signals, and category benchmarks.",
        }

    def _ensure_non_duplicate(self, rec: ConversationRecord, candidate: str, fallback: str) -> str:
        fp = normalize_text_for_fingerprint(candidate)
        if fp and fp not in rec.outbound_fingerprints:
            return candidate
        fp2 = normalize_text_for_fingerprint(fallback)
        if fp2 and fp2 not in rec.outbound_fingerprints:
            return fallback
        return f"{fallback} (Turn {rec.turn_count})"
