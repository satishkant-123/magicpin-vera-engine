from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List


def _parse_csv(val: str, default: List[str]) -> List[str]:
    items = [x.strip() for x in val.split(",") if x.strip()]
    return items if items else default


@dataclass(frozen=True)
class RankingWeights:
    trigger_relevance: float = 0.25
    merchant_fit: float = 0.20
    urgency: float = 0.15
    actionability: float = 0.15
    evidence_quality: float = 0.10
    category_fit: float = 0.10
    engagement_opportunity: float = 0.05


@dataclass(frozen=True)
class Settings:
    team_name: str = field(default_factory=lambda: os.getenv("VERA_TEAM_NAME", "Vera Growth Engine"))
    team_members: List[str] = field(
        default_factory=lambda: _parse_csv(os.getenv("VERA_TEAM_MEMBERS", "Satish Kant"), ["Satish Kant"])
    )
    model_name: str = field(
        default_factory=lambda: os.getenv("VERA_MODEL_NAME", "deterministic-context-engine-v1")
    )
    approach: str = field(
        default_factory=lambda: os.getenv(
            "VERA_APPROACH",
            "Two-stage deterministic eligibility & signal ranking, evidence-grounded multi-vertical composition, and stateful multi-turn FSM",
        )
    )
    contact_email: str = field(
        default_factory=lambda: os.getenv("VERA_CONTACT_EMAIL", "satish.kant.ug23@nsut.ac.in")
    )
    version: str = field(default_factory=lambda: os.getenv("VERA_VERSION", "1.0.0"))
    submitted_at: str = field(
        default_factory=lambda: os.getenv("VERA_SUBMITTED_AT", "2026-12-15T07:21:39Z")
    )
    max_context_bytes: int = field(
        default_factory=lambda: int(os.getenv("VERA_MAX_CONTEXT_BYTES", str(500 * 1024)))
    )
    max_tick_actions: int = field(
        default_factory=lambda: int(os.getenv("VERA_MAX_TICK_ACTIONS", "20"))
    )
    max_unanswered_nudges: int = field(
        default_factory=lambda: int(os.getenv("VERA_MAX_UNANSWERED_NUDGES", "3"))
    )
    whatsapp_session_hours: int = field(
        default_factory=lambda: int(os.getenv("VERA_WHATSAPP_SESSION_HOURS", "24"))
    )
    default_cooldown_hours_by_urgency: Dict[int, int] = field(
        default_factory=lambda: {
            5: 2,
            4: 12,
            3: 24,
            2: 48,
            1: 72,
        }
    )
    teardown_token: str = field(default_factory=lambda: os.getenv("VERA_TEARDOWN_TOKEN", ""))
    enable_optional_llm: bool = field(
        default_factory=lambda: os.getenv("VERA_ENABLE_LLM", "false").lower() == "true"
    )
    ranking_weights: RankingWeights = field(default_factory=RankingWeights)


settings = Settings()
