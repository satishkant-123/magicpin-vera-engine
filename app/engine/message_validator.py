from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from app.engine.context_resolver import ResolvedContext, get_category_taboos
from app.schemas import VALID_CTAS
from app.utils.formatting import contains_url, has_unresolved_placeholders


_INTERNAL_JARGON = (
    "suppression_key",
    "trigger_context",
    "merchant_context",
    "category_context",
    "customer_context",
    "send_as",
    "stage a",
    "stage b",
    "auto_reply_suspected",
    "opted_out",
)

_FALSE_EXECUTION_PHRASES = (
    "i have booked your",
    "your appointment is confirmed",
    "we have dispatched your order",
    "campaign is now live",
    "i have updated your google profile",
    "already posted on google",
)

# Small structural numbers used in natural WhatsApp formatting (step counts, bullet indices, reply choices)
_ALLOWED_STRUCTURAL_INTS = {1, 2, 3, 4, 5, 6, 7, 10, 15, 24, 30, 60, 90}


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    errors: List[str] = field(default_factory=list)


def _collect_grounded_numbers(obj: Any, out: Set[float]) -> None:
    """Recursively extract all numeric values and numbers embedded inside context strings."""
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        v = float(obj)
        out.add(v)
        out.add(abs(v))
        # Also record percentage conversions for ratios (e.g. 0.021 -> 2.1, 0.38 -> 38)
        if -10.0 <= v <= 10.0:
            pct = abs(v) * 100.0
            out.add(round(pct, 2))
            out.add(round(pct, 1))
            out.add(float(round(pct)))
        return
    if isinstance(obj, str):
        for raw in re.findall(r"\d+(?:,\d+)*(?:\.\d+)?", obj):
            try:
                v = float(raw.replace(",", ""))
                out.add(v)
                out.add(float(round(v)))
            except ValueError:
                pass
        return
    if isinstance(obj, list):
        for item in obj:
            _collect_grounded_numbers(item, out)
        return
    if isinstance(obj, dict):
        for k, val in obj.items():
            # Skip internal metadata keys that aren't domain facts
            if k in ("place_id",):
                continue
            if isinstance(k, str):
                for raw in re.findall(r"\d+(?:\.\d+)?", k):
                    try:
                        grounded_val = float(raw)
                        out.add(grounded_val)
                    except ValueError:
                        pass
            _collect_grounded_numbers(val, out)


def _build_grounded_number_set(ctx: ResolvedContext) -> Set[float]:
    grounded: Set[float] = set()
    _collect_grounded_numbers(ctx.category, grounded)
    _collect_grounded_numbers(ctx.merchant, grounded)
    _collect_grounded_numbers(ctx.trigger, grounded)
    if ctx.customer is not None:
        _collect_grounded_numbers(ctx.customer, grounded)

    # Safe arithmetic derivations from compatible fields
    payload = ctx.trigger.get("payload") if isinstance(ctx.trigger.get("payload"), dict) else {}
    val_now = payload.get("value_now")
    milestone = payload.get("milestone_value")
    if isinstance(val_now, (int, float)) and isinstance(milestone, (int, float)):
        grounded.add(float(max(0, milestone - val_now)))

    # Days remaining/since expiry and 30d/7d windows
    grounded.update({7.0, 30.0})
    return grounded


def _number_is_grounded(val: float, grounded: Set[float]) -> bool:
    for g in grounded:
        if abs(val - g) <= 0.11:
            return True
    return False


def _audit_numeric_grounding(body: str, ctx: ResolvedContext) -> List[str]:
    errors: List[str] = []
    grounded = _build_grounded_number_set(ctx)

    # 1. Every ₹ price claim MUST appear in input contexts
    for m in re.finditer(r"₹\s*(\d+(?:,\d+)*(?:\.\d+)?)", body):
        raw_num = m.group(1).replace(",", "")
        try:
            val = float(raw_num)
            if not _number_is_grounded(val, grounded):
                errors.append(f"ungrounded_price:₹{m.group(1)}")
        except ValueError:
            pass

    # 2. Every percentage claim MUST appear in input contexts (or derived ratio/delta)
    for m in re.finditer(r"([+-]?\d+(?:\.\d+)?)\s*%", body):
        try:
            val = abs(float(m.group(1)))
            if not _number_is_grounded(val, grounded):
                errors.append(f"ungrounded_percentage:{m.group(1)}%")
        except ValueError:
            pass

    # 3. Multi-digit numbers (>= 10) or decimals outside time strings (e.g. 6pm) and structural list tokens
    cleaned_body = re.sub(r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b", "", body, flags=re.IGNORECASE)
    for m in re.finditer(r"\b(\d+(?:,\d+)*(?:\.\d+)?)\b", cleaned_body):
        raw = m.group(1).replace(",", "")
        try:
            val = float(raw)
        except ValueError:
            continue
        if val in _ALLOWED_STRUCTURAL_INTS and "." not in raw:
            continue
        if val >= 10.0 or "." in raw:
            if not _number_is_grounded(val, grounded):
                errors.append(f"ungrounded_number:{m.group(1)}")

    return errors


def validate_composed_message(
    result: Dict[str, Any],
    ctx: Optional[ResolvedContext] = None,
) -> ValidationResult:
    errors: List[str] = []

    for req_key in ("body", "cta", "send_as", "suppression_key", "rationale"):
        if req_key not in result or result[req_key] is None:
            errors.append(f"missing_field:{req_key}")

    body = str(result.get("body") or "").strip()
    cta = str(result.get("cta") or "").strip()
    send_as = str(result.get("send_as") or "").strip()
    rationale = str(result.get("rationale") or "").strip()

    if not body:
        errors.append("empty_body")
    if not rationale:
        errors.append("empty_rationale")
    if cta not in VALID_CTAS:
        errors.append(f"invalid_cta:{cta}")
    if send_as not in ("vera", "merchant_on_behalf"):
        errors.append(f"invalid_send_as:{send_as}")

    if contains_url(body):
        errors.append("url_not_allowed_in_body")
    if has_unresolved_placeholders(body):
        errors.append("unresolved_placeholder_in_body")

    body_lower = body.lower()

    if send_as == "merchant_on_behalf" and re.search(r"\bvera\b", body_lower):
        errors.append("customer_message_mentions_vera")

    for jarg in _INTERNAL_JARGON:
        if jarg in body_lower:
            errors.append(f"internal_jargon:{jarg}")

    for fp in _FALSE_EXECUTION_PHRASES:
        if fp in body_lower:
            errors.append(f"false_execution_claim:{fp}")

    # CTA alignment
    if cta in ("binary_yes_no", "open_ended", "multi_choice_slot", "binary_confirm_cancel"):
        has_ask = ("?" in body) or any(
            w in body_lower
            for w in ("reply", "confirm", "share", "batayein", "karein", "want", "would you", "shall", "chah", "kya")
        )
        if not has_ask:
            errors.append(f"cta_mismatch_missing_ask:{cta}")

    if ctx is not None:
        # Category taboos
        for taboo in get_category_taboos(ctx.category):
            t_low = taboo.lower()
            if len(t_low) >= 4 and re.search(rf"\b{re.escape(t_low)}\b", body_lower):
                errors.append(f"category_taboo_violation:{taboo}")

        # Never present an expired or paused merchant offer as active
        for offer in ctx.merchant.get("offers") or []:
            if not isinstance(offer, dict):
                continue
            status = str(offer.get("status", "")).lower()
            title = str(offer.get("title", "")).strip()
            if status in ("expired", "paused") and title and title.lower() in body_lower:
                errors.append(f"non_active_offer_referenced:{title}")

        # Never leak phone numbers
        if ctx.customer:
            phone = (ctx.customer.get("identity") or {}).get("phone_redacted")
            if phone and phone != "<phone>" and str(phone) in body:
                errors.append("sensitive_phone_exposed")

        # Audit numeric grounding (prices, percentages, counts, dates)
        errors.extend(_audit_numeric_grounding(body, ctx))

    return ValidationResult(valid=len(errors) == 0, errors=errors)
