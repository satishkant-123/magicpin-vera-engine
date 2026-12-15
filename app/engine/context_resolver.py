from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from app.storage.context_store import ContextSnapshot


@dataclass(frozen=True)
class ResolvedContext:
    category: Dict[str, Any]
    merchant: Dict[str, Any]
    trigger: Dict[str, Any]
    customer: Optional[Dict[str, Any]]
    category_version: int = 1
    merchant_version: int = 1
    trigger_version: int = 1
    customer_version: int = 1
    category_slug: str = ""
    merchant_id: str = ""
    trigger_id: str = ""
    customer_id: Optional[str] = None


def extract_trigger_refs(trigger: Dict[str, Any]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Extract (merchant_id, customer_id, category_slug) checking top-level and documented payload aliases."""
    payload = trigger.get("payload") if isinstance(trigger.get("payload"), dict) else {}
    merchant_id = trigger.get("merchant_id") or payload.get("merchant_id")
    customer_id = (
        trigger.get("customer_id")
        or payload.get("customer_id")
        or payload.get("patient_id")
    )
    category_slug = (
        trigger.get("category_slug")
        or payload.get("category")
        or payload.get("category_slug")
    )
    return merchant_id, customer_id, category_slug


def get_category_taboos(category: Dict[str, Any]) -> List[str]:
    """Read taboo vocabulary from either 'vocab_taboo' (dataset) or 'taboos' (testing-brief)."""
    voice = category.get("voice") if isinstance(category.get("voice"), dict) else {}
    raw = voice.get("vocab_taboo")
    if raw is None:
        raw = voice.get("taboos")
    if not isinstance(raw, list):
        return []
    out: List[str] = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            # Strip parenthetical qualifiers like "(use only when actually applicable)"
            cleaned = item.split("(")[0].strip()
            if cleaned:
                out.append(cleaned)
    return out


def resolve_from_dicts(
    category: Dict[str, Any],
    merchant: Dict[str, Any],
    trigger: Dict[str, Any],
    customer: Optional[Dict[str, Any]] = None,
) -> ResolvedContext:
    """Create an isolated read-only-safe ResolvedContext without mutating caller dicts."""
    cat_copy = copy.deepcopy(category or {})
    merch_copy = copy.deepcopy(merchant or {})
    trg_copy = copy.deepcopy(trigger or {})
    cust_copy = copy.deepcopy(customer) if customer is not None else None

    t_mid, t_cid, t_cat = extract_trigger_refs(trg_copy)
    merchant_id = str(merch_copy.get("merchant_id") or t_mid or "")
    customer_id = str(cust_copy.get("customer_id") or t_cid) if (cust_copy or t_cid) else None
    category_slug = str(cat_copy.get("slug") or merch_copy.get("category_slug") or t_cat or "")
    trigger_id = str(trg_copy.get("id") or trg_copy.get("trigger_id") or "")

    return ResolvedContext(
        category=cat_copy,
        merchant=merch_copy,
        trigger=trg_copy,
        customer=cust_copy,
        category_slug=category_slug,
        merchant_id=merchant_id,
        trigger_id=trigger_id,
        customer_id=customer_id,
    )


def resolve_from_snapshot(
    snapshot: ContextSnapshot,
    trigger_id: str,
) -> Tuple[Optional[ResolvedContext], Optional[str]]:
    """Resolve all 4 contexts from a consistent ContextSnapshot for a trigger_id."""
    trg_entry = snapshot.triggers.get(trigger_id)
    if trg_entry is None:
        return None, "missing_trigger_context"
    trg = trg_entry.payload

    t_mid, t_cid, t_cat = extract_trigger_refs(trg)
    if not t_mid:
        return None, "missing_merchant_id_on_trigger"

    merch_entry = snapshot.merchants.get(t_mid)
    if merch_entry is None:
        return None, "missing_merchant_context"
    merch = merch_entry.payload

    cat_slug = merch.get("category_slug") or t_cat
    if not cat_slug:
        return None, "missing_category_slug"

    cat_entry = snapshot.categories.get(cat_slug)
    if cat_entry is None:
        return None, "missing_category_context"

    cust_entry = None
    if trg.get("scope") == "customer" or t_cid is not None:
        if not t_cid:
            return None, "missing_customer_id_on_customer_trigger"
        cust_entry = snapshot.customers.get(t_cid)
        if cust_entry is None:
            return None, "missing_customer_context"

    return (
        ResolvedContext(
            category=cat_entry.payload,
            merchant=merch,
            trigger=trg,
            customer=cust_entry.payload if cust_entry else None,
            category_version=cat_entry.version,
            merchant_version=merch_entry.version,
            trigger_version=trg_entry.version,
            customer_version=cust_entry.version if cust_entry else 0,
            category_slug=cat_slug,
            merchant_id=t_mid,
            trigger_id=trigger_id,
            customer_id=t_cid,
        ),
        None,
    )
