#!/usr/bin/env python3
"""Evaluate all 30 canonical test pairs independently under controlled simulated time."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot import compose
from app.engine.context_resolver import resolve_from_dicts
from app.engine.eligibility import check_eligibility
from app.engine.message_validator import validate_composed_message
from app.utils.time_utils import parse_iso_datetime


CONTROLLED_NOW = "2026-04-26T10:30:00Z"


def evaluate(expanded_dir: Path, now_str: str = CONTROLLED_NOW) -> dict:
    pairs = json.loads((expanded_dir / "test_pairs.json").read_text())["pairs"]
    now_dt = parse_iso_datetime(now_str)

    results = []
    eligible_count = 0
    suppressed_reasons = {}
    validation_failures = 0
    latencies_ms = []

    for pair in pairs:
        tid = pair["trigger_id"]
        mid = pair["merchant_id"]
        cid = pair.get("customer_id")

        trg = json.loads((expanded_dir / "triggers" / f"{tid}.json").read_text())
        merch = json.loads((expanded_dir / "merchants" / f"{mid}.json").read_text())
        cat = json.loads((expanded_dir / "categories" / f"{merch['category_slug']}.json").read_text())
        cust = json.loads((expanded_dir / "customers" / f"{cid}.json").read_text()) if cid else None

        ctx = resolve_from_dicts(cat, merch, trg, cust)
        elig = check_eligibility(ctx, now_dt=now_dt)

        t0 = time.perf_counter()
        composed = compose(cat, merch, trg, cust)
        lat_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(lat_ms)

        val = validate_composed_message(composed, ctx)
        if not val.valid:
            validation_failures += 1

        if elig.eligible:
            eligible_count += 1
        else:
            r = elig.reason or "unknown"
            suppressed_reasons[r] = suppressed_reasons.get(r, 0) + 1

        results.append(
            {
                "test_id": pair["test_id"],
                "category": merch["category_slug"],
                "trigger_kind": trg["kind"],
                "scope": trg["scope"],
                "is_placeholder": elig.is_placeholder,
                "stage_a_eligible": elig.eligible,
                "stage_a_reason": elig.reason,
                "valid_composition": val.valid,
                "validation_errors": val.errors,
                "latency_ms": round(lat_ms, 3),
                "composed": composed,
            }
        )

    lat_sorted = sorted(latencies_ms)
    n = len(lat_sorted)
    summary = {
        "total_pairs": len(pairs),
        "stage_a_eligible": eligible_count,
        "stage_a_suppressed": len(pairs) - eligible_count,
        "suppressed_reasons": suppressed_reasons,
        "valid_compositions": len(pairs) - validation_failures,
        "validation_failures": validation_failures,
        "latency_ms": {
            "p50": round(lat_sorted[n // 2], 3) if n else 0,
            "p95": round(lat_sorted[min(n - 1, int(n * 0.95))], 3) if n else 0,
            "max": round(max(lat_sorted), 3) if n else 0,
        },
        "results": results,
    }
    return summary


def main() -> None:
    report = evaluate(ROOT / "expanded")
    print(f"Canonical Evaluation ({report['total_pairs']} pairs, controlled now={CONTROLLED_NOW})")
    print(f"  Stage A Eligible: {report['stage_a_eligible']}/{report['total_pairs']}")
    print(f"  Stage A Suppressed (live /tick would block): {report['stage_a_suppressed']}")
    for r, cnt in sorted(report["suppressed_reasons"].items()):
        print(f"    - {r}: {cnt}")
    print(f"  Valid Pure Compositions: {report['valid_compositions']}/{report['total_pairs']}")
    print(f"  Latency ms: p50={report['latency_ms']['p50']} p95={report['latency_ms']['p95']} max={report['latency_ms']['max']}")
    print("\n--- Sample Outputs ---")
    for item in report["results"]:
        flag = "ELIGIBLE" if item["stage_a_eligible"] else f"GATE_BLOCKED({item['stage_a_reason']})"
        print(f"[{item['test_id']}] {item['category']}/{item['trigger_kind']} [{flag}]")
        print(f"  body ({len(item['composed']['body'])}c): {item['composed']['body']}")
        print(f"  cta={item['composed']['cta']} send_as={item['composed']['send_as']}")


if __name__ == "__main__":
    main()
