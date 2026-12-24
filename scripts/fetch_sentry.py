#!/usr/bin/env python3
"""Pull DockClock spans from Sentry and summarise them per release and trace.

Usage:
    export SENTRY_AUTH_TOKEN=...          # a personal token with event:read
    python scripts/fetch_sentry.py before-1.0.0 after-2.0.0

Writes runs/sentry_spans.json (raw) and runs/sentry_summary.json (aggregates).
"""

from __future__ import annotations

import json
import os
import pathlib
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
ORG = "gongback-lab"
PROJECT_ID = "4512657490837504"
API = "https://sentry.io/api/0/organizations/{org}/events/"

FIELDS = [
    "trace", "span.op", "span.status", "release", "span.duration", "timestamp", "id", "parent_span",
    "gen_ai.tool.name", "gen_ai.conversation.id", "gen_ai.request.model",
    "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens", "gen_ai.usage.cache_read.input_tokens",
    "gen_ai.cost.total_tokens", "transaction",
]


def _num(value) -> float:
    if value in (None, ""):
        return 0.0
    return float(value)


def fetch_release(release: str, token: str, stats_period: str = "24h") -> list[dict]:
    params = {
        "dataset": "spans", "project": PROJECT_ID, "statsPeriod": stats_period,
        "query": f'release:"{release}"', "per_page": "200",
    }
    params["field"] = FIELDS
    url = API.format(org=ORG) + "?" + urllib.parse.urlencode(params, doseq=True)
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = json.load(response)
    rows = payload.get("data", [])
    for row in rows:
        row["release"] = row.get("release") or release
    return rows


def _dt(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def summarise(rows: list[dict]) -> dict:
    by_trace: dict[str, dict] = defaultdict(
        lambda: {"in": 0, "out": 0, "cache": 0, "cost": 0.0, "llm_calls": 0, "tool_calls": 0,
                 "errors": 0, "chat_errors": 0, "tool_errors": 0, "conversation": "", "start": None,
                 "end": None, "tools": defaultdict(int), "duration_ms": 0.0}
    )
    for row in rows:
        trace = row["trace"]
        t = by_trace[trace]
        op = row.get("span.op")
        ts = _dt(row["timestamp"])
        dur_ms = _num(row.get("span.duration"))
        end = ts.timestamp() + dur_ms / 1000.0
        t["start"] = ts if t["start"] is None else min(t["start"], ts)
        t["end"] = end if t["end"] is None else max(t["end"], end)
        if op == "gen_ai.chat":
            t["llm_calls"] += 1
            t["in"] += int(_num(row.get("gen_ai.usage.input_tokens")))
            t["out"] += int(_num(row.get("gen_ai.usage.output_tokens")))
            t["cache"] += int(_num(row.get("gen_ai.usage.cache_read.input_tokens")))
            t["cost"] += _num(row.get("gen_ai.cost.total_tokens"))
            t["conversation"] = row.get("gen_ai.conversation.id") or t["conversation"]
        elif op == "gen_ai.execute_tool":
            t["tool_calls"] += 1
            t["tools"][row.get("gen_ai.tool.name") or "?"] += 1
        elif op == "gen_ai.invoke_agent":
            t["duration_ms"] += dur_ms
            t["conversation"] = row.get("gen_ai.conversation.id") or t["conversation"]
        if row.get("span.status") == "error":
            t["errors"] += 1
            if op == "gen_ai.chat":
                t["chat_errors"] += 1
            elif op == "gen_ai.execute_tool":
                t["tool_errors"] += 1

    traces = []
    for trace, t in by_trace.items():
        traces.append({
            "trace": trace, "conversation": t["conversation"], "llm_calls": t["llm_calls"],
            "tool_calls": t["tool_calls"], "errors": t["errors"], "chat_errors": t["chat_errors"],
            "tool_errors": t["tool_errors"], "input_tokens": t["in"], "output_tokens": t["out"],
            "total_tokens": t["in"] + t["out"], "cache_read_tokens": t["cache"],
            "cost_usd": round(t["cost"], 6),
            "wall_seconds": round(t["end"] - t["start"].timestamp(), 1) if t["start"] else 0.0,
            "tools": dict(t["tools"]),
        })
    traces.sort(key=lambda x: x["conversation"])

    totals = {
        "traces": len(traces), "llm_calls": sum(x["llm_calls"] for x in traces),
        "tool_calls": sum(x["tool_calls"] for x in traces), "errors": sum(x["errors"] for x in traces),
        "tool_errors": sum(x["tool_errors"] for x in traces),
        "input_tokens": sum(x["input_tokens"] for x in traces),
        "output_tokens": sum(x["output_tokens"] for x in traces),
        "total_tokens": sum(x["total_tokens"] for x in traces),
        "cache_read_tokens": sum(x["cache_read_tokens"] for x in traces),
        "cost_usd": round(sum(x["cost_usd"] for x in traces), 6),
    }
    return {"traces": traces, "totals": totals}


def main() -> None:
    releases = sys.argv[1:] or ["before-1.0.0", "after-2.0.0"]
    token = os.environ.get("SENTRY_AUTH_TOKEN")
    if not token:
        raise SystemExit("SENTRY_AUTH_TOKEN is not set")
    all_rows: list[dict] = []
    summary: dict[str, dict] = {}
    for release in releases:
        rows = fetch_release(release, token)
        all_rows.extend(rows)
        summary[release] = summarise(rows)
        t = summary[release]["totals"]
        print(f"{release}: {t['traces']} traces, {t['llm_calls']} llm calls, {t['tool_calls']} tool calls, "
              f"{t['errors']} errors ({t['tool_errors']} tool), {t['total_tokens']:,} tokens, ${t['cost_usd']}")
    (ROOT / "runs" / "sentry_spans.json").write_text(json.dumps(all_rows, ensure_ascii=False))
    (ROOT / "runs" / "sentry_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print("wrote runs/sentry_spans.json, runs/sentry_summary.json")


if __name__ == "__main__":
    main()
