from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from app.engine.fact_extractor import owner_greeting_name
from app.engine.language_engine import regional_greeting
from app.utils.formatting import format_inr, format_pct_change, format_rate_pct
from app.utils.hashing import short_hash


@dataclass(frozen=True)
class CategoryVoiceAdapter:
    slug: str
    tone: str
    register: str
    domain_noun: str
    customer_noun: str


_DEFAULT_CATEGORY_NOUNS = {
    "dentists": ("clinic", "patients"),
    "salons": ("salon", "clients"),
    "restaurants": ("outlet", "diners"),
    "gyms": ("studio", "members"),
    "pharmacies": ("pharmacy", "patients"),
}


def get_voice_adapter(category: Dict[str, Any]) -> CategoryVoiceAdapter:
    slug = str(category.get("slug", "general")).lower()
    voice = category.get("voice") if isinstance(category.get("voice"), dict) else {}
    tone = str(voice.get("tone", "practical"))
    register = str(voice.get("register", "fellow_operator"))
    domain_noun, customer_noun = _DEFAULT_CATEGORY_NOUNS.get(slug, ("business", "customers"))
    return CategoryVoiceAdapter(
        slug=slug,
        tone=tone,
        register=register,
        domain_noun=domain_noun,
        customer_noun=customer_noun,
    )


def merchant_salutation(merchant: Dict[str, Any], category_slug: str, lang: str) -> str:
    name = owner_greeting_name(merchant, category_slug)
    if lang == "hi":
        return f"Namaste {name}"
    if lang == "hi-en mix":
        return f"Hi {name}"
    return name


def customer_salutation(customer: Dict[str, Any], merchant: Dict[str, Any], lang: str, category_slug: str) -> str:
    cident = customer.get("identity") if isinstance(customer.get("identity"), dict) else {}
    raw_name = str(cident.get("name") or "there").strip()
    # Handle "Aanya (parent: Sneha)" or "(walk-in, no profile)"
    if raw_name.startswith("("):
        cust_name = "there"
    elif "(parent:" in raw_name:
        parent = raw_name.split("(parent:")[-1].rstrip(")").strip()
        child = raw_name.split("(parent:")[0].strip()
        cust_name = parent if parent else child
    else:
        cust_name = raw_name

    mident = merchant.get("identity") if isinstance(merchant.get("identity"), dict) else {}
    biz = str(mident.get("name") or "our team").strip()
    owner = str(mident.get("owner_first_name") or "").strip()
    prefs = customer.get("preferences") if isinstance(customer.get("preferences"), dict) else {}
    channel = str(prefs.get("channel", "")).lower()

    greet = regional_greeting(lang)
    if channel == "whatsapp_via_son" or cident.get("senior_citizen"):
        return f"{greet} — {biz} se" if lang in ("hi", "hi-en mix") else f"{greet} — {biz} here"
    if owner and category_slug in ("salons", "gyms") and not owner.lower().startswith("dr"):
        return f"{greet} {cust_name}, {owner} from {biz} here"
    return f"{greet} {cust_name}, {biz} here"


def choose_variant(merchant_id: str, trigger_id: str, num_variants: int) -> int:
    if num_variants <= 1:
        return 0
    digest = short_hash({"m": merchant_id, "t": trigger_id}, length=8)
    return int(digest, 16) % num_variants


def format_offer_clause(offer: Optional[Dict[str, Any]], lang: str) -> str:
    if not offer or not offer.get("title"):
        return ""
    title = str(offer["title"]).strip()
    if lang in ("hi", "hi-en mix"):
        return f"Aapka active offer ({title}) abhi live hai."
    return f"Active offer: {title}."


def build_perf_summary(merchant: Dict[str, Any], category: Dict[str, Any]) -> str:
    perf = merchant.get("performance") if isinstance(merchant.get("performance"), dict) else {}
    pstats = category.get("peer_stats") if isinstance(category.get("peer_stats"), dict) else {}
    parts: List[str] = []
    if perf.get("views") is not None:
        parts.append(f"{perf['views']:,} views")
    if perf.get("calls") is not None:
        parts.append(f"{perf['calls']} calls")
    if perf.get("ctr") is not None:
        ctr_str = format_rate_pct(float(perf["ctr"]))
        avg_ctr = pstats.get("avg_ctr")
        if avg_ctr is not None:
            parts.append(f"CTR {ctr_str} vs category avg {format_rate_pct(float(avg_ctr))}")
        else:
            parts.append(f"CTR {ctr_str}")
    return ", ".join(parts)


def build_delta_phrase(merchant: Dict[str, Any]) -> str:
    perf = merchant.get("performance") if isinstance(merchant.get("performance"), dict) else {}
    d7 = perf.get("delta_7d") if isinstance(perf.get("delta_7d"), dict) else {}
    bits: List[str] = []
    if d7.get("calls_pct") is not None:
        bits.append(f"calls {format_pct_change(float(d7['calls_pct']))} (7d)")
    if d7.get("views_pct") is not None:
        bits.append(f"views {format_pct_change(float(d7['views_pct']))} (7d)")
    return ", ".join(bits)


def format_price_if_present(val: Any) -> str:
    if val is None or val == "":
        return ""
    try:
        return format_inr(val)
    except Exception:
        return str(val)
