from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app.utils.time_utils import parse_iso_datetime


def get_active_merchant_offers(
    merchant: Dict[str, Any],
    now_dt: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    """Return ONLY active, non-expired offers explicitly belonging to this merchant."""
    offers = merchant.get("offers")
    if not isinstance(offers, list):
        return []
    active: List[Dict[str, Any]] = []
    for offer in offers:
        if not isinstance(offer, dict):
            continue
        status = str(offer.get("status", "")).lower().strip()
        if status != "active":
            continue
        # Check explicit expiry/ended date if present and simulated time is known
        end_str = offer.get("expires_at") or offer.get("ended") or offer.get("valid_until")
        if end_str and now_dt is not None:
            end_dt = parse_iso_datetime(str(end_str))
            if end_dt is not None and end_dt <= now_dt:
                continue
        if offer.get("title"):
            active.append(offer)
    return active


def _offer_relevance_score(
    offer: Dict[str, Any],
    trigger: Dict[str, Any],
    customer: Optional[Dict[str, Any]] = None,
) -> int:
    title = str(offer.get("title", "")).lower()
    kind = str(trigger.get("kind", "")).lower()
    payload = trigger.get("payload") if isinstance(trigger.get("payload"), dict) else {}
    score = 1

    # Prefer service+price or free-trial/delivery offers over generic percentage discounts
    if "@" in title or "₹" in title:
        score += 3
    if "free" in title:
        score += 1

    # Match trigger keywords
    if "recall" in kind or "cleaning" in str(payload.get("service_due", "")).lower():
        if any(k in title for k in ("clean", "checkup", "consult")):
            score += 5
    if "ipl" in kind or "match" in kind:
        if any(k in title for k in ("pizza", "bogo", "combo", "delivery", "thali")):
            score += 4
    if "bridal" in kind or "wedding" in kind:
        if any(k in title for k in ("bridal", "facial", "spa", "skin")):
            score += 5
    if "refill" in kind or "chronic" in kind:
        if any(k in title for k in ("delivery", "senior")):
            score += 5
    if "trial" in kind or "lapsed" in kind:
        if any(k in title for k in ("trial", "first month", "haircut", "cleaning", "spa")):
            score += 4

    # Customer eligibility checks
    if customer:
        ident = customer.get("identity") if isinstance(customer.get("identity"), dict) else {}
        is_senior = bool(ident.get("senior_citizen"))
        if "senior" in title and not is_senior:
            score -= 10  # Ineligible for senior discount
        elif "senior" in title and is_senior:
            score += 6
        rel = customer.get("relationship") if isinstance(customer.get("relationship"), dict) else {}
        services = " ".join(str(s) for s in rel.get("services_received", [])).lower()
        for token in re.findall(r"[a-z]{4,}", title):
            if token in services:
                score += 2

    return score


def select_best_offer(
    merchant: Dict[str, Any],
    trigger: Dict[str, Any],
    customer: Optional[Dict[str, Any]] = None,
    now_dt: Optional[datetime] = None,
) -> Optional[Dict[str, Any]]:
    """Select the single best active merchant offer, or None if none are active/eligible."""
    active = get_active_merchant_offers(merchant, now_dt=now_dt)
    if not active:
        return None
    ranked: List[Tuple[int, str, Dict[str, Any]]] = []
    for offer in active:
        s = _offer_relevance_score(offer, trigger, customer)
        if s >= 0:
            ranked.append((s, str(offer.get("title", "")), offer))
    if not ranked:
        return None
    ranked.sort(key=lambda x: (-x[0], x[1]))
    return ranked[0][2]


def select_catalog_suggestion(
    category: Dict[str, Any],
    trigger: Dict[str, Any],
    merchant: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Return a category offer_catalog template ONLY for proposing a new offer idea (never as a live offer)."""
    catalog = category.get("offer_catalog")
    if not isinstance(catalog, list) or not catalog:
        return None
    existing_titles = {str(o.get("title", "")).lower() for o in merchant.get("offers", []) if isinstance(o, dict)}
    biz_name = str(((merchant.get("identity") or {}).get("name")) or "").lower()
    kind = str(trigger.get("kind", "")).lower()
    best: Optional[Tuple[int, Dict[str, Any]]] = None
    for item in catalog:
        if not isinstance(item, dict) or not item.get("title"):
            continue
        title_l = str(item["title"]).lower()
        if title_l in existing_titles:
            continue
        score = 1
        if item.get("type") == "service_at_price":
            score += 4
        if "ipl" in kind and "match" in title_l:
            score += 6
        if "summer" in str(trigger.get("payload", {})).lower() and "delivery" in title_l:
            score += 3
        if "pizza" in biz_name and "thali" in title_l:
            score -= 4
        if "pizza" in biz_name and ("pizza" in title_l or "combo" in title_l):
            score += 4
        if "yoga" in biz_name and "yoga" in title_l:
            score += 4
        if best is None or score > best[0]:
            best = (score, item)
    return best[1] if best else None
