from __future__ import annotations

from typing import Dict, List


TEMPLATE_REGISTRY: Dict[str, str] = {
    "vera_research_digest_v1": "{{1}}, research update: {{2}}. {{3}}?",
    "vera_compliance_alert_v1": "{{1}}, compliance alert: {{2}}. {{3}}?",
    "vera_cde_invite_v1": "{{1}}, session update: {{2}} ({{3}}).",
    "vera_trend_alert_v1": "{{1}}, local search trend: {{2}}. {{3}}?",
    "vera_performance_insight_v1": "{{1}}, listing update: {{2}}. {{3}}?",
    "vera_milestone_v1": "{{1}}, milestone update: {{2}}. {{3}}?",
    "vera_review_theme_v1": "{{1}}, review insight: {{2}}. {{3}}?",
    "vera_competitor_alert_v1": "{{1}}, local update: {{2}}. {{3}}?",
    "vera_gbp_verify_v1": "{{1}}, GBP verification for {{2}} via {{3}}.",
    "vera_seasonal_opportunity_v1": "{{1}}, timely opportunity: {{2}}. {{3}}?",
    "vera_festival_offer_v1": "{{1}}, festive update: {{2}}. {{3}}?",
    "vera_planning_draft_v1": "{{1}}, starter draft for {{2}}. {{3}}.",
    "vera_curious_ask_v1": "{{1}}, quick question for {{2}}: {{3}}?",
    "vera_growth_nudge_v1": "{{1}}, account update ({{2}}). {{3}}?",
    "vera_generic_update_v1": "{{1}}, update: {{2}}. {{3}}?",
    "merchant_recall_reminder_v1": "{{1}} — {{2}} recall reminder. {{3}}.",
    "merchant_refill_reminder_v1": "{{1}} — refill due for {{2}} ({{3}}).",
    "merchant_appointment_reminder_v1": "{{1}} — reminder for {{2}} ({{3}}).",
    "merchant_winback_v1": "{{1}} — {{2}}. {{3}}.",
    "merchant_followup_v1": "{{1}} — follow-up on {{2}}. {{3}}.",
}


def normalize_template(template_name: str, params: List[str]) -> tuple[str, List[str]]:
    name = template_name if template_name in TEMPLATE_REGISTRY else "vera_generic_update_v1"
    clean_params = [str(p).strip() for p in (params or []) if str(p).strip()]
    if not clean_params:
        clean_params = ["Update"]
    return name, clean_params[:5]
