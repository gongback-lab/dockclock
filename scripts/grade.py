#!/usr/bin/env python3
"""Grade the decisions DockClock recorded against tests/truth.json.

Usage:
    python scripts/grade.py before-1.0.0 after-2.0.0

Reads  runs/<release>/decisions/<invoice>.json
Writes runs/<release>/score.json and prints a comparison table.
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TRUTH = json.loads((ROOT / "tests" / "truth.json").read_text())


def grade_release(release: str) -> dict:
    decisions_dir = ROOT / "runs" / release / "decisions"
    per_invoice = {}
    lines_right = lines_total = 0
    for invoice_id, truth in TRUTH.items():
        path = decisions_dir / f"{invoice_id}.json"
        if not path.exists():
            per_invoice[invoice_id] = {"decision": None, "correct_decision": False,
                                       "lines_right": 0, "lines_total": len(truth["lines"]),
                                       "allowed_total": None, "overpayment_usd": None}
            lines_total += len(truth["lines"])
            continue
        record = json.loads(path.read_text())
        lines = {str(line["line"]): line["allowed_usd"] for line in record.get("lines", [])}
        right = sum(1 for k, v in truth["lines"].items() if k in lines and abs(lines[k] - v) < 0.005)
        allowed_total = record.get("approved_total_usd")
        if allowed_total is None and lines:
            allowed_total = round(sum(lines.values()), 2)
        decision = record.get("decision")
        correct_decision = (decision == truth["decision"])
        overpayment = None
        if allowed_total is not None:
            # > 0: approved more than the evidence supports (an overcharge we would pay)
            # < 0: allowed less than the evidence supports (a charge we would wrongly dispute)
            overpayment = round(allowed_total - truth["allowed_total"], 2)
        per_invoice[invoice_id] = {
            "decision": decision, "correct_decision": correct_decision,
            "lines_right": right, "lines_total": len(truth["lines"]),
            "allowed_total": allowed_total, "truth_allowed_total": truth["allowed_total"],
            "dispute_total": record.get("dispute_total_usd"),
            "overpayment_usd": overpayment,
        }
        lines_right += right
        lines_total += len(truth["lines"])

    score = {
        "release": release,
        "invoices": per_invoice,
        "invoices_correct": sum(1 for v in per_invoice.values() if v["correct_decision"] and v["lines_right"] == v["lines_total"]),
        "lines_right": lines_right,
        "lines_total": lines_total,
        "net_overpayment_usd": round(sum(v["overpayment_usd"] or 0.0 for v in per_invoice.values()), 2),
    }
    out = ROOT / "runs" / release / "score.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(score, indent=2))
    return score


def main() -> None:
    for release in sys.argv[1:]:
        score = grade_release(release)
        print(f"\n== {release}: invoices fully correct {score['invoices_correct']}/3 · "
              f"lines {score['lines_right']}/{score['lines_total']} · "
              f"net mis-amount ${score['net_overpayment_usd']:+,.2f}")
        for inv, row in score["invoices"].items():
            print(f"   {inv}: decision={row['decision']} (correct={row['correct_decision']}) "
                  f"lines={row['lines_right']}/{row['lines_total']} allowed={row['allowed_total']} "
                  f"truth={row['truth_allowed_total']} overpayment={row['overpayment_usd']}")


if __name__ == "__main__":
    main()
