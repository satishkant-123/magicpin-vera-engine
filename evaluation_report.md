# Vera — Evaluation Report

**Evaluation Date**: 2026-12-15 (Controlled Simulated Time: `2026-04-26T10:30:00Z`)  
**Engine Version**: `1.0.0` (`deterministic-context-engine-v1`)

---

## 1. Automated Pytest Suite

Executed `.venv/bin/pytest -v`:
- **Total**: **31 passed, 0 failed** (`0.55s`)
- Covers: API contract (`healthz`, `metadata`, `context`, `tick`, `reply`, `teardown`), version conflict (`409`) & idempotency (`200`), 500 KB cap (`400`), action cap (`20`), all 5 categories, all 25 seed triggers, fabricated claim rejection (`₹`, `%`, counts, URLs, false execution claims, expired offers, jargon, taboos), customer consent & opt-out gates, active-vs-lapsed contradiction, 24h WhatsApp session window, adaptive mid-test context injections, EN/HI/Hinglish intent transitions & auto-reply hell, concurrency (10+ concurrent threads), and process-level determinism.

---

## 2. Canonical 30-Pair Evaluation (`scripts/evaluate_canonical.py`)

- **Pure Compositions Valid**: **30 / 30** (all 30 lines in `submission.jsonl` pass strict schema + numeric grounding validation; `0` validation fallbacks triggered).
- **Stage A Eligible for Live `/v1/tick`**: **23 / 30**.
- **Stage A Suppressed in Live `/v1/tick` (7 / 30)** — all 7 are justified by official safety, consent, or contradiction rules:
  1. `T03` (`salons/appointment_tomorrow`): `consent_scope_mismatch:appointment_tomorrow` — generated customer has `["promotional_offers"]` only and placeholder trigger lacks appointment slot time.
  2. `T04` (`salons/appointment_tomorrow`): `consent_scope_mismatch:appointment_tomorrow` — same consent & missing slot gap.
  3. `T08` (`dentists/chronic_refill_due`): `consent_scope_mismatch:chronic_refill_due` — generated dentist customer lacks refill consent and has no chronic Rx history.
  4. `T14` (`dentists/customer_lapsed_soft`): `customer_churned` — customer `state="churned"` contradicts soft-lapse reminder.
  5. `T15` (`pharmacies/customer_lapsed_soft`): `customer_not_lapsed` — customer `state="active"` (plus merchant has `offers=[]` and customer has `services_received=[]`).
  6. `T25` (`salons/perf_dip`): `perf_dip_contradicts_positive_metrics` — merchant `delta_7d` is positive (`+8% views, +2% calls`).
  7. `T29` (`gyms/recall_due`): `consent_scope_mismatch:recall_due` — generated gym customer has `["promotional_offers"]` only.

> **Note on Canonical `submission.jsonl`**: Per `challenge-brief.md` §7.2, `submission.jsonl` contains all 30 composed rows for like-for-like comparison, while live `/v1/tick` strictly suppresses the 7 ineligible pairs above rather than sending unauthorized or contradictory messages.

---

## 3. Expanded 100-Trigger Coverage (`expanded/triggers/`)

Evaluated under controlled simulated `now = 2026-04-26T10:30:00Z`:

| Category | Total Triggers | Stage A Eligible | Valid Pure Compositions |
|---|---:|---:|---:|
| `dentists` | 17 | 12 | 17 |
| `gyms` | 24 | 15 | 24 |
| `pharmacies` | 22 | 16 | 22 |
| `restaurants` | 15 | 12 | 15 |
| `salons` | 22 | 17 | 22 |
| **Total** | **100** | **72** | **100** |

**Suppression Breakdown (28 / 100)**:
- Consent & Opt-in Gates (16): `consent_scope_mismatch:appointment_tomorrow` (4), `consent_scope_mismatch:chronic_refill_due` (4), `consent_scope_mismatch:recall_due` (4), `customer_reminder_opt_in_false` (4).
- State & Metric Contradictions (7): `customer_not_lapsed` (3), `perf_dip_contradicts_positive_metrics` (2), `perf_spike_contradicts_negative_metrics` (1), `customer_churned` (1).
- Missing Required Domain Evidence on Placeholder Triggers (5): `missing_trial_evidence` (4), `missing_winback_offer_or_service_history` (1).

Zero triggers were suppressed by overly restrictive implementation logic; all 28 suppressions stem from generated placeholder/consent/state mismatches in `generate_dataset.py`.

---

## 4. Unseen Synthetic Scenarios (`scripts/run_unseen_scenarios.py`)

- **Result**: **55 / 55 passed** (saved in `unseen_scenario_results.json`).
- Covers unseen merchants/cities (Kochi, Indore, Surat, Nagpur, Mysore, Guwahati, Bhubaneswar, Vadodara), unseen offers & newly injected digest items, metric version shifts, contradictory triggers, missing/zero fields, expired offers, revoked/future/mismatched consent, unseen structured vs empty triggers, multi-trigger ranking, and 10 realistic EN/HI/Hinglish multi-turn replies.

---

## 5. Measured Latency Benchmarks (Live Uvicorn `127.0.0.1:18080`, 255 Base + 100 Trigger Contexts)

| Operation | p50 (ms) | p95 (ms) | max (ms) | Target |
|---|---:|---:|---:|---|
| `compose()` (in-process) | 0.425 | 0.546 | 0.973 | < 100 ms |
| `GET /v1/healthz` (HTTP) | 0.478 | 0.985 | 0.985 | < 100 ms |
| `POST /v1/context` (HTTP) | 0.460 | 0.552 | 1.606 | < 5000 ms |
| `POST /v1/tick` (HTTP) | 2.733 | 6.499 | 6.499 | < 1000 ms |
| `POST /v1/reply` (HTTP) | 0.556 | 2.663 | 2.663 | < 1000 ms |

---

## 6. Official Judge Simulator (`magicpin-ai-challenge/judge_simulator.py`)

- **Supported `LLM_PROVIDER` values**: `"openai"`, `"anthropic"`, `"gemini"`, `"deepseek"`, `"groq"`, `"ollama"`, `"openrouter"`.
- **Configuration variables in `judge_simulator.py` (lines 24–39)**:
  - `BOT_URL = "http://localhost:8080"`
  - `LLM_PROVIDER = "<provider>"`
  - `LLM_API_KEY = "<your-key>"` (or leave empty if using local `ollama`)
  - `LLM_MODEL = ""` (optional)
  - `TEST_SCENARIO = "all"` or `"full_evaluation"`
- **Execution status**: Live LLM judge evaluation was **not executed** because no external LLM API key is configured in the environment. Heuristic/fallback scores are intentionally omitted to avoid confusing fallback metrics with genuine LLM judge evaluation.
- **Controlled-time vs wall-clock note**: `judge_simulator.py` sends `datetime.utcnow()` in `/v1/tick`, while several seed triggers in `triggers_seed.json` expire in `2026-04`–`2026-06` (prior to `2026-12-15`). In live simulator runs on historical seeds, legitimate expiry gates will suppress expired seed triggers; `scripts/evaluate_canonical.py` and `scripts/replay_scenarios.py` provide controlled-time (`2026-04-26T10:30:00Z`) evaluation without weakening expiry enforcement.

---

## 7. Deployment Readiness Checklist

- [x] Python 3.11 target configured in `Dockerfile` and `.github/workflows/ci.yml` (verified locally on Python 3.9.6).
- [x] Dynamic `PORT` environment variable supported (`uvicorn bot:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1`).
- [x] Single-worker enforcement (`--workers 1`) prevents split in-memory context/conversation stores.
- [x] No API keys, PII, or non-LLM external calls; `/v1/teardown` wipes all runtime state.
- [ ] Local `docker build` (blocked locally: `docker` CLI is not installed on this machine; verify via CI or hosting build).
- [ ] Public HTTPS hosting deployment (Render / Railway) + live external URL smoke test.
