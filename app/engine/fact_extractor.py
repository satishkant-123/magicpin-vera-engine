from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from app.engine.context_resolver import ResolvedContext


@dataclass(frozen=True)
class EvidenceFact:
    key: str
    value: Any
    source_context: str
    field_path: str
    context_version: int = 1
    window_or_ts: Optional[str] = None
    unit: Optional[str] = None

    def to_citation(self) -> str:
        return f"{self.source_context}.{self.field_path}={self.value}"


def extract_facts(ctx: ResolvedContext) -> Dict[str, EvidenceFact]:
    """Extract structured, source-traced evidence facts across all context layers."""
    facts: Dict[str, EvidenceFact] = {}
    m = ctx.merchant
    c = ctx.category
    t = ctx.trigger
    cust = ctx.customer

    # Merchant identity
    ident = m.get("identity") if isinstance(m.get("identity"), dict) else {}
    for field_name in ("name", "owner_first_name", "city", "locality", "verified"):
        if ident.get(field_name) is not None:
            facts[f"merchant.{field_name}"] = EvidenceFact(
                key=f"merchant.{field_name}",
                value=ident.get(field_name),
                source_context="merchant",
                field_path=f"identity.{field_name}",
                context_version=ctx.merchant_version,
            )

    # Subscription
    sub = m.get("subscription") if isinstance(m.get("subscription"), dict) else {}
    for field_name in ("status", "plan", "days_remaining", "days_since_expiry"):
        if sub.get(field_name) is not None:
            facts[f"subscription.{field_name}"] = EvidenceFact(
                key=f"subscription.{field_name}",
                value=sub.get(field_name),
                source_context="merchant",
                field_path=f"subscription.{field_name}",
                context_version=ctx.merchant_version,
                unit="days" if "days" in field_name else None,
            )

    # Performance metrics
    perf = m.get("performance") if isinstance(m.get("performance"), dict) else {}
    win_days = perf.get("window_days")
    win_label = f"{win_days}d" if win_days is not None else None
    for metric in ("views", "calls", "directions", "ctr", "leads"):
        if perf.get(metric) is not None:
            facts[f"perf.{metric}"] = EvidenceFact(
                key=f"perf.{metric}",
                value=perf.get(metric),
                source_context="merchant",
                field_path=f"performance.{metric}",
                context_version=ctx.merchant_version,
                window_or_ts=win_label,
                unit="ratio" if metric == "ctr" else "count",
            )
    delta_7d = perf.get("delta_7d") if isinstance(perf.get("delta_7d"), dict) else {}
    for dkey in ("views_pct", "calls_pct", "ctr_pct"):
        if delta_7d.get(dkey) is not None:
            facts[f"perf.delta_7d.{dkey}"] = EvidenceFact(
                key=f"perf.delta_7d.{dkey}",
                value=delta_7d.get(dkey),
                source_context="merchant",
                field_path=f"performance.delta_7d.{dkey}",
                context_version=ctx.merchant_version,
                window_or_ts="7d",
                unit="pct_change",
            )

    # Customer aggregate
    cagg = m.get("customer_aggregate") if isinstance(m.get("customer_aggregate"), dict) else {}
    for k, v in cagg.items():
        if v is not None:
            facts[f"merchant.agg.{k}"] = EvidenceFact(
                key=f"merchant.agg.{k}",
                value=v,
                source_context="merchant",
                field_path=f"customer_aggregate.{k}",
                context_version=ctx.merchant_version,
                unit="ratio" if "pct" in k else "count",
            )

    # Category peer benchmarks
    pstats = c.get("peer_stats") if isinstance(c.get("peer_stats"), dict) else {}
    for k, v in pstats.items():
        if v is not None and k != "scope":
            facts[f"peer.{k}"] = EvidenceFact(
                key=f"peer.{k}",
                value=v,
                source_context="category",
                field_path=f"peer_stats.{k}",
                context_version=ctx.category_version,
                window_or_ts="30d" if "30d" in k else None,
            )

    # Trigger payload facts
    payload = t.get("payload") if isinstance(t.get("payload"), dict) else {}
    for k, v in payload.items():
        if v is not None and k != "placeholder":
            facts[f"trigger.{k}"] = EvidenceFact(
                key=f"trigger.{k}",
                value=v,
                source_context="trigger",
                field_path=f"payload.{k}",
                context_version=ctx.trigger_version,
            )

    # Customer facts
    if cust:
        cident = cust.get("identity") if isinstance(cust.get("identity"), dict) else {}
        if cident.get("name"):
            facts["customer.name"] = EvidenceFact(
                key="customer.name",
                value=cident.get("name"),
                source_context="customer",
                field_path="identity.name",
                context_version=ctx.customer_version,
            )
        rel = cust.get("relationship") if isinstance(cust.get("relationship"), dict) else {}
        for k in ("first_visit", "last_visit", "visits_total", "services_received", "favourite_dish", "chronic_conditions"):
            if rel.get(k) is not None:
                facts[f"customer.{k}"] = EvidenceFact(
                    key=f"customer.{k}",
                    value=rel.get(k),
                    source_context="customer",
                    field_path=f"relationship.{k}",
                    context_version=ctx.customer_version,
                )

    return facts


def extract_numeric_claims_evidence(ctx: ResolvedContext) -> List[EvidenceFact]:
    return [f for f in extract_facts(ctx).values() if isinstance(f.value, (int, float)) and not isinstance(f.value, bool)]


def owner_greeting_name(merchant: Dict[str, Any], category_slug: str) -> str:
    """Return appropriate merchant owner or business name honoring category conventions."""
    ident = merchant.get("identity") if isinstance(merchant.get("identity"), dict) else {}
    owner = (ident.get("owner_first_name") or "").strip()
    biz_name = (ident.get("name") or "").strip()
    if owner:
        if category_slug == "dentists" and not owner.lower().startswith("dr"):
            return f"Dr. {owner}"
        return owner
    if biz_name:
        return f"{biz_name} team"
    return "there"
