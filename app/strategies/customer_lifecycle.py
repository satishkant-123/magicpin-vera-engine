from __future__ import annotations

from typing import Any, Dict, List

from app.strategies import StrategyDraft, StrategyInput
from app.strategies.base import customer_salutation
from app.utils.time_utils import format_human_date


def _extract_slot_labels(payload: Dict[str, Any]) -> List[str]:
    slots: List[str] = []
    for key in ("available_slots", "next_session_options"):
        raw = payload.get(key)
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, dict) and item.get("label"):
                    slots.append(str(item["label"]))
                elif isinstance(item, str) and item.strip():
                    slots.append(item.strip())
    for key in ("appointment_time", "slot_label", "slot", "time"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            slots.append(val.strip())
    return slots


def _category_recall_label(cat_slug: str, raw_service: Any) -> str:
    if raw_service:
        return f"{str(raw_service).replace('_', ' ')} recall"
    if cat_slug == "gyms":
        return "fitness check-in"
    if cat_slug == "salons":
        return "salon care visit"
    if cat_slug == "pharmacies":
        return "health & refill check-in"
    return "routine check-up recall"


def compose_customer_lifecycle(inp: StrategyInput) -> StrategyDraft:
    ctx = inp.ctx
    m = ctx.merchant
    t = ctx.trigger
    cust = ctx.customer or {}
    kind = str(t.get("kind", "")).lower()
    payload = t.get("payload") if isinstance(t.get("payload"), dict) else {}

    mident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    biz = str(mident.get("name") or "our business").strip()
    locality = str(mident.get("locality") or "").strip()
    rel = cust.get("relationship") if isinstance(cust.get("relationship"), dict) else {}
    prefs = cust.get("preferences") if isinstance(cust.get("preferences"), dict) else {}

    sal = customer_salutation(cust, m, inp.language, ctx.category_slug)
    slots = _extract_slot_labels(payload)
    offer_title = inp.active_offer["title"] if inp.active_offer else None
    evidence: List[str] = []

    if kind == "recall_due":
        recall_label = _category_recall_label(ctx.category_slug, payload.get("service_due"))
        last_visit = payload.get("last_service_date") or rel.get("last_visit")
        last_txt = f" (last visit: {format_human_date(last_visit)})" if last_visit else ""
        if offer_title:
            offer_txt_hi = f" {offer_title} abhi available hai."
            offer_txt_en = f" {offer_title} is available."
            evidence.append(f"merchant.offer:{offer_title}")
        else:
            offer_txt_hi = ""
            offer_txt_en = ""
        evidence.append(f"recall:{recall_label}")

        if len(slots) >= 2:
            if inp.language in ("hi", "hi-en mix"):
                body = (
                    f"{sal} — aapka {recall_label} due hai{last_txt}.{offer_txt_hi} "
                    f"Available slots: {slots[0]} ya {slots[1]}. "
                    f"Reply 1 for {slots[0]}, 2 for {slots[1]}, ya apna convenient time batayein."
                )
            else:
                body = (
                    f"{sal} — your {recall_label} is due{last_txt}.{offer_txt_en} "
                    f"We have open slots on {slots[0]} or {slots[1]}. "
                    f"Reply 1 for {slots[0]}, 2 for {slots[1]}, or share a time that suits you."
                )
            cta = "multi_choice_slot"
            evidence.append("trigger.payload.available_slots")
        elif len(slots) == 1:
            body = (
                f"{sal} — your {recall_label} is due{last_txt}.{offer_txt_en} "
                f"We have {slots[0]} open. Want us to hold that slot for you?"
            )
            cta = "binary_yes_no"
            evidence.append("trigger.payload.available_slots")
        else:
            pref_slot = str(prefs.get("preferred_slots", "")).replace("_", " ")
            pref_txt = f" around your usual {pref_slot} preference" if pref_slot else ""
            if inp.language in ("hi", "hi-en mix"):
                body = (
                    f"{sal} — aapka {recall_label} due hai{last_txt}.{offer_txt_hi} "
                    f"Kya hum aapke liye{pref_txt} open times share karein?"
                )
            else:
                body = (
                    f"{sal} — your {recall_label} is due{last_txt}.{offer_txt_en} "
                    f"Would you like us to share open times{pref_txt}?"
                )
            cta = "binary_yes_no"

        return StrategyDraft(
            body=body.strip(),
            cta=cta,
            send_as="merchant_on_behalf",
            template_name="merchant_recall_reminder_v1",
            template_params=[sal, recall_label, slots[0] if slots else "open times"],
            rationale=f"Customer-facing recall reminder sent as merchant_on_behalf honoring {inp.language} and real slots/offers.",
            evidence_used=evidence,
            offered_slots=slots,
            offer_title=offer_title,
            topic="recall_due",
        )

    if kind == "chronic_refill_due":
        mols = payload.get("molecule_list")
        if not mols:
            svcs = [str(s).replace("chronic_rx_", "") for s in (rel.get("services_received") or []) if "rx" in str(s).lower()]
            mols = svcs
        has_named_mols = bool(mols)
        mol_txt = ", ".join(str(x) for x in mols) if has_named_mols else "regular prescription medicines"
        due_iso = payload.get("stock_runs_out_iso")
        due_date_human = format_human_date(due_iso) if due_iso else ""
        addr_txt = " Home delivery to your saved address is ready." if payload.get("delivery_address_saved") or prefs.get("delivery_address") == "saved" else ""
        offer_txt = f" ({offer_title})" if offer_title else ""
        evidence.append(f"molecules:{mol_txt}")
        if due_iso:
            evidence.append(f"trigger.payload.stock_runs_out_iso={due_iso}")

        loc_clause = f" ({locality})" if locality else ""
        if inp.language in ("hi", "hi-en mix"):
            due_hi = f" {due_date_human} ko" if due_date_human else " jald"
            body = (
                f"{sal}{loc_clause} — aapki regular medicines ({mol_txt}) ka stock"
                f"{due_hi} khatam hone wala hai.{addr_txt}{offer_txt} "
                f"Same prescription pack prepare karne ke liye CONFIRM reply karein, ya koi badlav ho to batayein."
            )
        else:
            due_en = f" on {due_date_human}" if due_date_human else " soon"
            body = (
                f"{sal}{loc_clause} — your refill for {mol_txt} is due{due_en}."
                f"{addr_txt}{offer_txt} Reply CONFIRM to prepare your refill request, or let us know if your prescription changed."
            )
        rat = (
            f"Consented chronic refill reminder naming exact molecules ({mol_txt}) and due date."
            if has_named_mols
            else "Refill check-in template when no specific molecule list was supplied."
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_confirm_cancel",
            send_as="merchant_on_behalf",
            template_name="merchant_refill_reminder_v1",
            template_params=[sal, mol_txt, due_date_human or "soon"],
            rationale=rat,
            evidence_used=evidence,
            offer_title=offer_title,
            topic="chronic_refill_due",
        )

    if kind == "appointment_tomorrow":
        slot_str = slots[0] if slots else ""
        raw_svc = payload.get("service")
        svc = str(raw_svc).replace("_", " ") if raw_svc else ""
        evidence.append(f"appointment:{slot_str or 'tomorrow'}")
        if inp.language in ("hi", "hi-en mix"):
            svc_hi = f"{svc} " if svc else ""
            time_hi = f" ({slot_str})" if slot_str else ""
            body = (
                f"{sal} — reminder ki aapka {svc_hi}appointment kal{time_hi} scheduled hai. "
                f"Confirm karne ke liye CONFIRM reply karein, ya reschedule ke liye time batayein."
            )
        else:
            svc_en = svc or "your scheduled visit"
            time_en = f" ({slot_str})" if slot_str else ""
            body = (
                f"{sal} — quick reminder for {svc_en} tomorrow{time_en}. "
                f"Reply CONFIRM to keep your slot, or let us know if you need to reschedule."
            )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_confirm_cancel",
            send_as="merchant_on_behalf",
            template_name="merchant_appointment_reminder_v1",
            template_params=[sal, svc or "scheduled visit", slot_str or "tomorrow"],
            rationale="Consented appointment reminder using supplied appointment slot.",
            evidence_used=evidence,
            offered_slots=slots,
            topic="appointment_tomorrow",
        )

    if kind == "wedding_package_followup":
        days_to = payload.get("days_to_wedding")
        wedding_date = payload.get("wedding_date") or prefs.get("wedding_date")
        days_txt = f"{days_to} days to your wedding" if days_to is not None else f"your wedding on {format_human_date(wedding_date)}"
        pref_slot = str(prefs.get("preferred_slots") or "").replace("_", " ")
        slot_ask = f" your preferred {pref_slot} slot" if pref_slot else " a consultation slot"
        offer_txt = f" Current offer: {offer_title}." if offer_title else ""
        evidence.append(f"wedding_date:{wedding_date}")

        body = (
            f"{sal} — with {days_txt}, this is a great window to plan your pre-bridal skin & hair schedule "
            f"following your bridal trial.{offer_txt} Want us to check{slot_ask} for next week?"
        )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="merchant_on_behalf",
            template_name="merchant_followup_v1",
            template_params=[sal, days_txt, "Schedule next session"],
            rationale="Bridal followup anchored to trial history, days to wedding, and customer slot preference.",
            evidence_used=evidence,
            offer_title=offer_title,
            topic="wedding_package_followup",
        )

    if kind == "trial_followup":
        trial_date = payload.get("trial_date") or rel.get("last_visit")
        trial_txt = f" on {format_human_date(trial_date)}" if trial_date else ""
        offer_txt = f" Active offer: {offer_title}." if offer_title else ""
        evidence.append(f"trial_date:{trial_date}")
        if slots:
            body = (
                f"{sal} — hope you enjoyed the trial session{trial_txt}!{offer_txt} "
                f"Next session option: {slots[0]}. Want us to reserve a spot for you?"
            )
        else:
            body = (
                f"{sal} — thanks for visiting for a trial{trial_txt}!{offer_txt} "
                f"Would you like to book your next session with {biz}?"
            )
        return StrategyDraft(
            body=body.strip(),
            cta="binary_yes_no",
            send_as="merchant_on_behalf",
            template_name="merchant_followup_v1",
            template_params=[sal, f"trial{trial_txt}", "Reserve next spot"],
            rationale="Trial followup anchored to trial visit date, real slots, and active offer.",
            evidence_used=evidence,
            offered_slots=slots,
            offer_title=offer_title,
            topic="trial_followup",
        )

    # customer_lapsed_soft / customer_lapsed_hard / unplanned_slot_open
    days_since = payload.get("days_since_last_visit")
    focus = payload.get("previous_focus") or prefs.get("training_focus") or rel.get("favourite_dish")
    services = [str(s).replace("_", " ") for s in (rel.get("services_received") or []) if s != "..."]
    since_txt = f"it's been {days_since} days since your last visit" if days_since else "we haven't seen you in a little while"
    focus_txt = f" for {str(focus).replace('_', ' ')}" if focus else (f" ({services[0]})" if services else "")
    offer_txt = f" Active offer: {offer_title}." if offer_title else ""
    evidence.append(f"customer.state={cust.get('state', 'lapsed')}")
    if offer_title:
        evidence.append(f"merchant.offer:{offer_title}")

    is_pharmacy = ctx.category_slug == "pharmacies"
    if inp.language in ("hi", "hi-en mix"):
        action_hi = (
            "home delivery ya store pickup ke liye reply YES karein."
            if is_pharmacy
            else "kya hum aapke liye convenient slot options share karein?"
        )
        body = f"{sal} — {since_txt}{focus_txt}.{offer_txt} Agar aap wapas order/visit karna chahein, to {action_hi}"
    else:
        action_en = (
            "Reply YES if you'd like help with a refill or pickup."
            if is_pharmacy
            else "Reply YES if you'd like us to share available slots — no pressure."
        )
        body = f"{sal} — {since_txt}{focus_txt}, and we'd love to welcome you back at {biz}.{offer_txt} {action_en}"
    return StrategyDraft(
        body=body.strip(),
        cta="binary_yes_no",
        send_as="merchant_on_behalf",
        template_name="merchant_winback_v1",
        template_params=[sal, since_txt, offer_title or "Share options"],
        rationale=f"Consented {kind} outreach using customer history and active merchant offer without shaming or pressure.",
        evidence_used=evidence,
        offer_title=offer_title,
        topic=kind,
    )
