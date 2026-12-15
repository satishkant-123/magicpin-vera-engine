# Vera — Intelligent Merchant Growth Engine

**Vera** is a deterministic, evidence-grounded WhatsApp engagement engine built for the **magicpin AI Challenge**. Instead of acting as a generic LLM wrapper, it enforces strict customer consent and eligibility gates, deterministic next-best-action ranking, numeric factual grounding, and stateful multi-turn conversation handling with zero external LLM API dependency.

## Architecture & Decision Strategy

1. **Versioned Context Store (`app/storage/context_store.py`)**: Thread-safe store keyed by `(scope, context_id)` supporting atomic higher-version replacement, same-version idempotency (HTTP `200`), stale lower-version conflict rejection (HTTP `409`), `500 KB` payload cap (HTTP `400`), and point-in-time consistent snapshots.
2. **Two-Stage Decision Pipeline (`app/engine/eligibility.py`, `app/engine/signal_ranker.py`)**:
   - **Stage A (Hard Gates)**: Enforces context alignment, simulated-time expiry (`now`), customer consent scope & `reminder_opt_in` (never inferring promo consent from appointment scope), customer state consistency (`customer_not_lapsed`, `customer_churned`), recipient-scoped suppression, 3-unanswered-nudge cap, active conversation dedup, and metric contradictions.
   - **Stage B (Deterministic Ranking)**: Scores eligible opportunities across 7 normalized weights — trigger relevance (25%), merchant fit (20%), urgency (15%), actionability (15%), evidence quality (10%), category fit (10%), and engagement opportunity (5%) — capped at 20 actions per tick.
3. **Grounding, Voice & Consent (`app/engine/fact_extractor.py`, `offer_selector.py`, `message_validator.py`)**:
   - Supports all 5 categories (`dentists`, `salons`, `restaurants`, `gyms`, `pharmacies`) and 26+ trigger kinds plus unseen trigger fallback.
   - Separates active `merchant.offers` from `category.offer_catalog` templates, enforces category taboos, validates `₹` prices, `%` rates, and multi-digit counts against input contexts, blocks URLs, and enforces `send_as="vera"` vs `send_as="merchant_on_behalf"`.
4. **Multi-Turn FSM (`app/conversation/`)**: Handles English, Hindi, and Hinglish replies with negation-aware intent classification (`"Yes, but only after Sunday"` -> `wait`, `"Can you show me a draft?"` -> action draft, `"Why are my views decreasing?"` -> metric diagnosis), cross-conversation auto-reply termination, opt-out suppression, and 24-hour WhatsApp session tracking.

## Tech Stack

Python 3.11 (`Dockerfile` & GitHub Actions; locally verified on Python 3.9.6), FastAPI, Pydantic, Uvicorn (single worker `--workers 1`), HTTPX, Pytest, Docker, Render.

## Local Setup & Verification

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest -v
.venv/bin/python scripts/evaluate_canonical.py
.venv/bin/python scripts/run_unseen_scenarios.py
.venv/bin/python scripts/generate_submission.py
.venv/bin/uvicorn bot:app --host 0.0.0.0 --port 8080 --workers 1
```

## Model Choice, Tradeoffs & Verification Note

- **Deterministic Core vs Mandatory LLM**: A deterministic engine guarantees sub-millisecond composition (`~0.5 ms` p50), zero external LLM API key/quota failure risk during the 60-minute test window, 100% process-level reproducibility, and strict numeric grounding. Tradeoff: copy variety uses curated vertical templates rather than free-form LLM generation.
- **Additional Context That Would Help Most**: Real-time merchant appointment calendars, SKU-level restaurant/pharmacy inventory & pricing, and per-merchant historical send-time conversion curves.
- **Evaluation Status**: Verified `31/31` Pytest tests, `55/55` unseen synthetic scenarios, `30/30` valid canonical outputs in `submission.jsonl`, and live HTTP benchmarks; **official LLM judge scoring (`judge_simulator.py`) was not performed**. See [audit_report.md](file:///Users/satishkant/Desktop/magicpin-vera-project/audit_report.md), [canonical_message_review.md](file:///Users/satishkant/Desktop/magicpin-vera-project/canonical_message_review.md), and [evaluation_report.md](file:///Users/satishkant/Desktop/magicpin-vera-project/evaluation_report.md).
- **Public Deployment URL**: Pending Render deployment (`GET /v1/healthz` and `GET /v1/metadata`).
