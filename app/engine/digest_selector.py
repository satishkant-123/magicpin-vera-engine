from __future__ import annotations

from typing import Any, Dict, List, Optional


_KIND_TO_DIGEST_KIND = {
    "research_digest": "research",
    "category_research_digest_release": "research",
    "research_digest_release": "research",
    "regulation_change": "compliance",
    "cde_opportunity": "cde",
    "category_trend_movement": "trend",
    "category_seasonal": "seasonal",
    "supply_alert": "alert",
    "competitor_opened": "compete",
}


def select_digest_item(
    category: Dict[str, Any],
    trigger: Dict[str, Any],
    merchant: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Resolve the most relevant CategoryContext.digest item or embedded trigger payload item."""
    payload = trigger.get("payload") if isinstance(trigger.get("payload"), dict) else {}

    # 1. Embedded top_item directly in trigger payload
    embedded = payload.get("top_item")
    if isinstance(embedded, dict) and embedded.get("title"):
        return embedded

    digest: List[Dict[str, Any]] = [
        d for d in (category.get("digest") or []) if isinstance(d, dict) and d.get("title")
    ]
    if not digest:
        return None

    # 2. Explicit ID reference
    target_id = payload.get("top_item_id") or payload.get("digest_item_id") or payload.get("alert_id") or payload.get("item_id")
    if target_id:
        for item in digest:
            if item.get("id") == target_id:
                return item

    # 3. Match by mapped digest kind (and prefer newer/last items on tie? Keep deterministic order)
    trg_kind = str(trigger.get("kind", "")).lower()
    desired_digest_kind = _KIND_TO_DIGEST_KIND.get(trg_kind)

    # Also check merchant signals/cohort relevance for scoring
    signals_str = " ".join(str(s) for s in (merchant or {}).get("signals", [])).lower()
    cagg_str = " ".join(str(k) for k in ((merchant or {}).get("customer_aggregate") or {}).keys()).lower()

    best_score = -1
    best_item: Optional[Dict[str, Any]] = None
    for idx, item in enumerate(digest):
        score = 0
        item_kind = str(item.get("kind", "")).lower()
        if desired_digest_kind and item_kind == desired_digest_kind:
            score += 10
        seg = str(item.get("patient_segment", "")).lower()
        if seg and (seg in signals_str or seg in cagg_str):
            score += 4
        # Slight preference for later items in digest list if newly appended (adaptive injection appends new items!)
        score_tuple = (score, idx)
        if best_item is None or score_tuple > (best_score, -1):
            # Only take non-matching kinds if trigger actually expects a digest item
            if desired_digest_kind is None or item_kind == desired_digest_kind:
                best_score = score
                best_item = item

    if best_item is not None:
        return best_item

    if trg_kind in ("research_digest", "category_research_digest_release", "research_digest_release"):
        # Return most recent digest item if kind wasn't explicitly 'research'
        return digest[-1]
    return None


def select_patient_content(
    category: Dict[str, Any],
    trigger: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    lib = [p for p in (category.get("patient_content_library") or []) if isinstance(p, dict) and p.get("title")]
    if not lib:
        return None
    trg_text = str(trigger.get("payload", {})).lower() + " " + str(trigger.get("kind", "")).lower()
    for item in lib:
        title_words = [w for w in str(item["title"]).lower().split() if len(w) > 4]
        if any(w in trg_text for w in title_words):
            return item
    return lib[0]
