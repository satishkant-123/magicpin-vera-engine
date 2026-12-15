from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.engine.context_resolver import ResolvedContext
from app.engine.fact_extractor import EvidenceFact


@dataclass(frozen=True)
class StrategyInput:
    ctx: ResolvedContext
    facts: Dict[str, EvidenceFact]
    active_offer: Optional[Dict[str, Any]]
    catalog_suggestion: Optional[Dict[str, Any]]
    digest_item: Optional[Dict[str, Any]]
    patient_content: Optional[Dict[str, Any]]
    language: str
    now_dt: Optional[datetime] = None


@dataclass(frozen=True)
class StrategyDraft:
    body: str
    cta: str
    send_as: str
    template_name: str
    template_params: List[str]
    rationale: str
    evidence_used: List[str] = field(default_factory=list)
    offered_slots: List[str] = field(default_factory=list)
    offer_title: Optional[str] = None
    topic: str = ""
