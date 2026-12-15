from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional, Set

from app.engine.context_resolver import ResolvedContext
from app.engine.digest_selector import select_digest_item
from app.engine.offer_selector import get_active_merchant_offers
from app.storage.conversation_store import ConversationStore
from app.storage.suppression_store import SuppressionStore
from app.utils.time_utils import is_expired, parse_iso_datetime


CONSENT_PURPOSE_MAP: Dict[str, Set[str]] = {
    "recall_due": {"recall_reminders", "appointment_reminders"},
    "appointment_tomorrow": {"appointment_reminders"},
    "chronic_refill_due": {"refill_reminders", "recall_alerts", "delivery_notifications"},
    "wedding_package_followup": {"bridal_package_followup", "appointment_reminders", "promotional_offers"},
    "trial_followup": {"kids_program_updates", "program_updates", "appointment_reminders", "promotional_offers"},
    "customer_lapsed_soft": {"winback_offers", "promotional_offers", "renewal_reminders", "recall_reminders"},
    "customer_lapsed_hard": {"winback_offers", "promotional_offers", "renewal_reminders"},
    "unplanned_slot_open": {"promotional_offers", "appointment_reminders", "recall_reminders"},
}


@dataclass(frozen=True)
class EligibilityResult:
    eligible: bool
    reason: Optional[str] = None
    checks: Dict[str, bool] = field(default_factory=dict)
    has_valid_consent: bool = False
    is_placeholder: bool = False


def check_customer_consent(
    customer: Dict[str, Any],
    trigger_kind: str,
    now_dt: Optional[datetime],
) -> tuple[bool, Optional[str]]:
    """Verify explicit, valid, non-revoked, non-future consent matching trigger purpose."""
    prefs = customer.get("preferences") if isinstance(customer.get("preferences"), dict) else {}
    if prefs.get("reminder_opt_in") is False:
        return False, "customer_reminder_opt_in_false"

    channel = str(prefs.get("channel", "")).lower().strip()
    if channel in ("none_recorded", "none", "opt_out", "opted_out"):
        return False, "customer_no_valid_channel"

    consent = customer.get("consent") if isinstance(customer.get("consent"), dict) else {}
    if consent.get("revoked") is True or consent.get("opted_out") is True:
        return False, "customer_consent_revoked"

    opted_in_at = consent.get("opted_in_at")
    if not opted_in_at:
        return False, "customer_missing_opted_in_at"

    opted_dt = parse_iso_datetime(str(opted_in_at))
    if opted_dt is None:
        return False, "customer_invalid_opted_in_at"
    if now_dt is not None and opted_dt > now_dt:
        return False, "customer_future_dated_consent"

    scope_list = consent.get("scope")
    if not isinstance(scope_list, list) or not scope_list:
        return False, "customer_empty_consent_scope"
    scopes = {str(s).strip().lower() for s in scope_list if isinstance(s, str)}

    allowed_scopes = CONSENT_PURPOSE_MAP.get(trigger_kind)
    if allowed_scopes is None:
        # Unknown customer trigger: fail closed unless exact trigger_kind is in scope
        if trigger_kind.lower() in scopes:
            return True, None
        return False, f"consent_scope_mismatch_unknown_trigger:{trigger_kind}"

    if not (scopes & allowed_scopes):
        return False, f"consent_scope_mismatch:{trigger_kind}"

    return True, None


def _check_domain_facts_and_contradictions(
    ctx: ResolvedContext,
    now_dt: Optional[datetime],
) -> tuple[bool, Optional[str], bool]:
    trg = ctx.trigger
    kind = str(trg.get("kind", "")).lower().strip()
    payload = trg.get("payload") if isinstance(trg.get("payload"), dict) else {}
    is_ph = bool(payload.get("placeholder"))
    cat_slug = ctx.category_slug
    m = ctx.merchant
    cust = ctx.customer

    # 1. Appointment reminder requires real appointment slot/time
    if kind == "appointment_tomorrow":
        has_time = any(
            payload.get(k)
            for k in ("appointment_time", "appointment_at", "slot", "slot_label", "time", "available_slots")
        )
        if not has_time:
            return False, "missing_appointment_time", is_ph

    # 2. Chronic refill requires pharmacy category and molecule/chronic Rx history
    if kind == "chronic_refill_due":
        if cat_slug != "pharmacies":
            return False, "category_mismatch_chronic_refill", is_ph
        has_molecules = bool(payload.get("molecule_list"))
        services = ((cust or {}).get("relationship") or {}).get("services_received") or []
        has_rx_service = any("rx" in str(s).lower() or "chronic" in str(s).lower() for s in services)
        if not (has_molecules or has_rx_service):
            return False, "missing_chronic_rx_evidence", is_ph

    # 3. Recall due on placeholder without services_received or service_due
    if kind == "recall_due" and is_ph:
        services = ((cust or {}).get("relationship") or {}).get("services_received") or []
        if not payload.get("service_due") and not services:
            return False, "missing_recall_service_evidence", is_ph

    # 4. Trial followup on placeholder without trial_date or trial service
    if kind == "trial_followup" and is_ph:
        services = ((cust or {}).get("relationship") or {}).get("services_received") or []
        has_trial_svc = any("trial" in str(s).lower() for s in services)
        if not payload.get("trial_date") and not has_trial_svc and not get_active_merchant_offers(m, now_dt):
            return False, "missing_trial_evidence", is_ph

    # 5. Perf dip / spike contradiction check on placeholder triggers
    perf = m.get("performance") if isinstance(m.get("performance"), dict) else {}
    d7 = perf.get("delta_7d") if isinstance(perf.get("delta_7d"), dict) else {}
    if kind == "perf_dip" and is_ph:
        neg = any(isinstance(d7.get(k), (int, float)) and d7[k] < 0 for k in ("views_pct", "calls_pct", "ctr_pct"))
        if not neg:
            return False, "perf_dip_contradicts_positive_metrics", is_ph
    if kind == "perf_spike" and is_ph:
        pos = any(isinstance(d7.get(k), (int, float)) and d7[k] > 0 for k in ("views_pct", "calls_pct", "ctr_pct"))
        if not pos:
            return False, "perf_spike_contradicts_negative_metrics", is_ph

    # 6. Festival category relevance check
    if kind == "festival_upcoming":
        cat_rel = payload.get("category_relevance")
        if isinstance(cat_rel, list) and cat_rel and cat_slug not in cat_rel:
            return False, f"festival_not_relevant_to_category:{cat_slug}", is_ph

    # 7. Research/regulation/CDE digest availability
    if kind in ("research_digest", "category_research_digest_release", "research_digest_release", "regulation_change", "cde_opportunity"):
        digest_item = select_digest_item(ctx.category, trg, m)
        has_payload_facts = any(payload.get(k) for k in ("title", "source", "summary", "top_item"))
        if digest_item is None and not has_payload_facts:
            return False, "missing_digest_item", is_ph

    # 8. Supply alert requires concrete product/batch/alert
    if kind == "supply_alert":
        digest_item = select_digest_item(ctx.category, trg, m)
        if not (payload.get("molecule") or payload.get("affected_batches") or payload.get("product") or digest_item):
            return False, "missing_supply_alert_details", is_ph

    # 9. Customer lapsed soft/hard requires either active offer or concrete customer history
    if kind in ("customer_lapsed_soft", "customer_lapsed_hard") and is_ph:
        services = ((cust or {}).get("relationship") or {}).get("services_received") or []
        offers = get_active_merchant_offers(m, now_dt)
        if not services and not offers:
            return False, "missing_winback_offer_or_service_history", is_ph

    # 10. Unknown trigger kind check
    known_kinds = {
        "research_digest", "category_research_digest_release", "research_digest_release",
        "regulation_change", "cde_opportunity", "category_trend_movement",
        "perf_spike", "perf_dip", "seasonal_perf_dip", "milestone_reached",
        "review_theme_emerged", "competitor_opened", "gbp_unverified",
        "festival_upcoming", "ipl_match_today", "category_seasonal",
        "weather_heatwave", "local_news_event",
        "recall_due", "customer_lapsed_soft", "customer_lapsed_hard",
        "appointment_tomorrow", "wedding_package_followup", "trial_followup",
        "chronic_refill_due", "unplanned_slot_open",
        "renewal_due", "winback_eligible", "dormant_with_vera",
        "curious_ask_due", "active_planning_intent", "scheduled_recurring",
        "supply_alert",
    }
    if kind not in known_kinds:
        meaningful_keys = [
            k for k, v in payload.items()
            if k not in ("placeholder", "metric_or_topic") and v is not None and v != ""
        ]
        if is_ph or not meaningful_keys:
            return False, "insufficient_evidence_for_unknown_trigger", is_ph

    return True, None, is_ph


def check_eligibility(
    ctx: ResolvedContext,
    now_dt: Optional[datetime],
    suppression_store: Optional[SuppressionStore] = None,
    conversation_store: Optional[ConversationStore] = None,
) -> EligibilityResult:
    """Run Stage A hard eligibility gates. Any failed gate blocks sending."""
    checks: Dict[str, bool] = {}
    trg = ctx.trigger
    m = ctx.merchant
    c = ctx.category
    cust = ctx.customer

    # 1. Context presence
    if not trg or not m or not c:
        checks["contexts_present"] = False
        return EligibilityResult(False, "missing_required_context", checks)
    checks["contexts_present"] = True

    # 2. Merchant and category match
    trg_mid = trg.get("merchant_id") or (trg.get("payload") or {}).get("merchant_id")
    if trg_mid and m.get("merchant_id") and trg_mid != m.get("merchant_id"):
        checks["merchant_match"] = False
        return EligibilityResult(False, "merchant_id_mismatch", checks)
    checks["merchant_match"] = True

    if m.get("category_slug") and c.get("slug") and m.get("category_slug") != c.get("slug"):
        checks["category_match"] = False
        return EligibilityResult(False, "category_slug_mismatch", checks)
    checks["category_match"] = True

    # 3. Trigger expiry
    if is_expired(trg.get("expires_at"), now_dt):
        checks["not_expired"] = False
        return EligibilityResult(False, "trigger_expired", checks)
    checks["not_expired"] = True

    # 4. Merchant opt-out
    signals = [str(s).lower() for s in (m.get("signals") or [])]
    if any(tok in signals for tok in ("opted_out", "do_not_contact", "unsubscribed")):
        checks["merchant_not_opted_out"] = False
        return EligibilityResult(False, "merchant_opted_out_signal", checks)
    if suppression_store and suppression_store.is_opted_out(ctx.merchant_id, None):
        checks["merchant_not_opted_out"] = False
        return EligibilityResult(False, "merchant_opted_out_store", checks)
    checks["merchant_not_opted_out"] = True

    # 5. Customer checks & consent when customer-scoped
    is_customer_scope = str(trg.get("scope", "")).lower() == "customer" or ctx.customer_id is not None
    has_valid_consent = False
    kind = str(trg.get("kind", "")).lower().strip()

    if is_customer_scope:
        if cust is None:
            checks["customer_present"] = False
            return EligibilityResult(False, "missing_customer_context", checks)
        checks["customer_present"] = True

        if cust.get("merchant_id") != m.get("merchant_id"):
            checks["customer_belongs_to_merchant"] = False
            return EligibilityResult(False, "customer_merchant_mismatch", checks)
        checks["customer_belongs_to_merchant"] = True

        if str(cust.get("state", "")).lower() == "churned" and kind not in ("customer_lapsed_hard",):
            checks["customer_not_churned"] = False
            return EligibilityResult(False, "customer_churned", checks)
        checks["customer_not_churned"] = True

        if kind in ("customer_lapsed_soft", "customer_lapsed_hard") and str(cust.get("state", "")).lower() in ("active", "new"):
            checks["customer_state_matches_lapse"] = False
            return EligibilityResult(False, "customer_not_lapsed", checks)

        consent_ok, consent_reason = check_customer_consent(cust, kind, now_dt)
        checks["customer_consent"] = consent_ok
        if not consent_ok:
            return EligibilityResult(False, consent_reason, checks, has_valid_consent=False)
        has_valid_consent = True

    # 6. Domain facts & contradiction checks
    facts_ok, facts_reason, is_ph = _check_domain_facts_and_contradictions(ctx, now_dt)
    checks["domain_facts_valid"] = facts_ok
    if not facts_ok:
        return EligibilityResult(
            False,
            facts_reason,
            checks,
            has_valid_consent=has_valid_consent,
            is_placeholder=is_ph,
        )

    # 7. Suppression & active conversation gates (when stateful stores provided)
    supp_key = str(trg.get("suppression_key") or f"{kind}:{ctx.merchant_id}:{ctx.trigger_id}")
    urgency = int(trg.get("urgency", 2) or 2)
    recipient_cust_id = ctx.customer_id if is_customer_scope else None

    if suppression_store is not None and now_dt is not None:
        sup_ok, sup_reason = suppression_store.check_eligible(
            merchant_id=ctx.merchant_id,
            customer_id=recipient_cust_id,
            trigger_id=ctx.trigger_id,
            suppression_key=supp_key,
            now_dt=now_dt,
            urgency=urgency,
            trigger_kind=kind,
            has_valid_consent=has_valid_consent,
        )
        checks["not_suppressed"] = sup_ok
        if not sup_ok:
            return EligibilityResult(
                False,
                sup_reason,
                checks,
                has_valid_consent=has_valid_consent,
                is_placeholder=is_ph,
            )

    if conversation_store is not None:
        if conversation_store.has_active_for_action(
            merchant_id=ctx.merchant_id,
            customer_id=recipient_cust_id,
            suppression_key=supp_key,
            trigger_id=ctx.trigger_id,
        ):
            checks["no_active_conversation"] = False
            return EligibilityResult(
                False,
                "active_conversation_exists",
                checks,
                has_valid_consent=has_valid_consent,
                is_placeholder=is_ph,
            )
        checks["no_active_conversation"] = True

    return EligibilityResult(
        eligible=True,
        reason=None,
        checks=checks,
        has_valid_consent=has_valid_consent,
        is_placeholder=is_ph,
    )
