#!/usr/bin/env python3
"""Generate submission.jsonl (30 lines for the 30 canonical test pairs)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot import compose


def generate_submission(expanded_dir: Path, out_path: Path) -> int:
    pairs = json.loads((expanded_dir / "test_pairs.json").read_text())["pairs"]
    lines = []
    for pair in pairs:
        tid = pair["trigger_id"]
        mid = pair["merchant_id"]
        cid = pair.get("customer_id")

        trg = json.loads((expanded_dir / "triggers" / f"{tid}.json").read_text())
        merch = json.loads((expanded_dir / "merchants" / f"{mid}.json").read_text())
        cat = json.loads((expanded_dir / "categories" / f"{merch['category_slug']}.json").read_text())
        cust = json.loads((expanded_dir / "customers" / f"{cid}.json").read_text()) if cid else None

        res = compose(cat, merch, trg, cust)
        row = {
            "test_id": pair["test_id"],
            "body": res["body"],
            "cta": res["cta"],
            "send_as": res["send_as"],
            "suppression_key": res["suppression_key"],
            "rationale": res["rationale"],
        }
        lines.append(json.dumps(row, ensure_ascii=False))

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(lines)


if __name__ == "__main__":
    n = generate_submission(ROOT / "expanded", ROOT / "submission.jsonl")
    print(f"Wrote {n} lines to {ROOT / 'submission.jsonl'}")
