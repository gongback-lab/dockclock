#!/usr/bin/env python3
"""Build demo/data.js for the GitHub Pages trace replay from real Sentry data.

Pulls the two INV-LAX-88213 traces (before-1.0.0 and after-2.0.0) from the
Sentry spans API — including tool arguments and results — and merges them
with the recorded session transcripts and decisions.

Usage:  python scripts/export_demo.py
"""

from __future__ import annotations

import json
import os
import pathlib
import urllib.parse
import urllib.request
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
ORG = "gongback-lab"
PROJECT_ID = "4512657490837504"

BEFORE_TRACE = "db066713a18d4a70bf17593ef20b53b9"
AFTER_TRACE = "449b838612b047d29d1c0c24f297107c"

FIELDS = ["trace", "span.op", "span.status", "span.duration", "timestamp", "gen_ai.tool.name",
          "gen_ai.tool.call.arguments", "gen_ai.tool.call.result", "gen_ai.usage.input_tokens",
          "gen_ai.usage.output_tokens", "gen_ai.cost.total_tokens", "gen_ai.usage.cache_read.input_tokens",
          "sentry.status.message", "error.type"]

RUN_DIRS = {"before": "before-1.0.0", "after": "after-2.0.0"}
CONV = {"before": "conv-88213-before", "after": "conv-88213-after"}


def fetch_trace(trace: str, token: str) -> list[dict]:
    params = {"dataset": "spans", "project": PROJECT_ID, "statsPeriod": "24h",
              "query": f"trace:{trace}", "per_page": "200", "field": FIELDS}
    url = f"https://sentry.io/api/0/organizations/{ORG}/events/?" + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)["data"]


def _ms(ts: str) -> float:
    return datetime.fromisoformat(ts).timestamp() * 1000.0


def _scrub(text: str) -> str:
    """Keep local workspace paths out of the public demo data."""
    return text.replace(str(ROOT) + "/", "").replace(str(ROOT), ".") if text else text


def build_spans(rows: list[dict]) -> list[dict]:
    rows = [r for r in rows if r.get("span.op") in ("gen_ai.chat", "gen_ai.execute_tool")]
    rows.sort(key=lambda r: (_ms(r["timestamp"]), 0 if r["span.op"] == "gen_ai.execute_tool" else 1))
    spans = []
    for r in rows:
        if r["span.op"] == "gen_ai.chat":
            spans.append({"op": "chat", "in": int(r.get("gen_ai.usage.input_tokens") or 0),
                          "out": int(r.get("gen_ai.usage.output_tokens") or 0),
                          "cache": int(r.get("gen_ai.usage.cache_read.input_tokens") or 0),
                          "cost": round(float(r.get("gen_ai.cost.total_tokens") or 0), 6),
                          "ms": round(float(r.get("span.duration") or 0), 1),
                          "status": r.get("span.status") or "ok"})
        else:
            args = r.get("gen_ai.tool.call.arguments") or "{}"
            result = r.get("gen_ai.tool.call.result")
            spans.append({"op": "tool", "name": r.get("gen_ai.tool.name"),
                          "args": _scrub(args if isinstance(args, str) else json.dumps(args)),
                          "result": _scrub((result if isinstance(result, str) else json.dumps(result)) if result is not None else ""),
                          "error": r.get("sentry.status.message") or "",
                          "ms": round(float(r.get("span.duration") or 0), 1),
                          "status": r.get("span.status") or "ok"})
    return spans


def main() -> None:
    token = os.environ.get("SENTRY_AUTH_TOKEN")
    if not token:
        raise SystemExit("SENTRY_AUTH_TOKEN is not set")
    summary = json.loads((ROOT / "runs" / "sentry_summary.json").read_text())
    truth = json.loads((ROOT / "tests" / "truth.json").read_text())

    runs = {}
    for key, trace in (("before", BEFORE_TRACE), ("after", AFTER_TRACE)):
        rel = RUN_DIRS[key]
        session = json.loads((ROOT / "runs" / rel / "sessions" / f"{CONV[key]}.json").read_text())
        decision = json.loads((ROOT / "runs" / rel / "decisions" / "INV-LAX-88213.json").read_text())
        trace_summary = next(t for t in summary[rel]["traces"] if t["trace"] == trace)
        runs[key] = {
            "release": rel,
            "conversation": CONV[key],
            "trace": trace,
            "totals": trace_summary,
            "decision": {"decision": decision["decision"], "allowed_total": decision.get("approved_total_usd"),
                         "dispute_total": decision.get("dispute_total_usd"),
                         "lines": [{"line": l["line"], "code": l["code"], "invoice_usd": l["invoice_usd"],
                                    "allowed_usd": l["allowed_usd"], "reason": l.get("reason", "")}
                                   for l in decision.get("lines", [])],
                         "summary": decision.get("evidence_summary") or decision.get("note") or ""},
            "turns": [{"user": None, "answer": t["text"], "steps": t["steps"]} for t in session["turns"]],
            "spans": build_spans(fetch_trace(trace, token)),
        }

    invoice = json.loads((ROOT / "src/dockclock/fixtures/invoices.json").read_text())["INV-LAX-88213"]

    matrix = []
    for inv_id, truth_row in truth.items():
        entry = {"invoice": inv_id, "truth": truth_row}
        for key, rel in RUN_DIRS.items():
            d = json.loads((ROOT / "runs" / rel / "decisions" / f"{inv_id}.json").read_text())
            t = next((x for x in summary[rel]["traces"] if x["conversation"].endswith(inv_id.split("-")[-1] + "-" + key)), None)
            entry[key] = {
                "decision": d["decision"], "allowed_total": d.get("approved_total_usd"),
                "dispute_total": d.get("dispute_total_usd"),
                "llm_calls": t["llm_calls"] if t else None, "tool_calls": t["tool_calls"] if t else None,
                "tokens": t["total_tokens"] if t else None, "cost_usd": t["cost_usd"] if t else None,
                "wall_seconds": t["wall_seconds"] if t else None,
            }
        matrix.append(entry)

    payload = {"invoice": invoice, "truth_88213": truth["INV-LAX-88213"], "runs": runs, "matrix": matrix,
               "totals": {k: summary[RUN_DIRS[k]]["totals"] for k in ("before", "after")}}
    out = ROOT / "demo" / "data.js"
    out.write_text("window.DOCKCLOCK_DEMO = " + json.dumps(payload, ensure_ascii=False) + ";\n", encoding="utf-8")
    print("wrote", out.relative_to(ROOT), f"{out.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
