"""Tool implementations for DockClock (v2.0.0 — after the trace review).

Three things changed here after reading the before-1.0.0 traces:

1. `get_container_events` no longer swallows a portal outage. A 503 raises
   `PortalUnavailable` (retryable) so the span turns red, the harness retries
   once, and the model is told the evidence is missing instead of being handed
   an empty list.
2. `get_tariff` keys its cache by (terminal, charge_code). Before it keyed by
   charge code only, so a look-up for LGB-LBCT/PRE returned the cached
   LAX-WILM/PRE record.
3. `get_container_events` and `get_tariff` return only the fields the decision
   uses. The 143-event portal feed was ~14k tokens; the charge-relevant
   projection is five rows.
"""

from __future__ import annotations

import json
from typing import Any, Callable

import sentry_sdk

from . import clock, portal, store
from .billing import compute_detention
from .tracing import AGENT_NAME

# Event types that the audit needs even when they carry no charge code.
_GATE_EVENT_TYPES = {"GATE_IN", "GATE_OUT"}


# --------------------------------------------------------------------------
# Read-only lookups
# --------------------------------------------------------------------------
def tool_get_invoice(invoice_id: str) -> dict:
    return store.get_invoice(invoice_id)


def tool_get_appointment(appointment_id: str) -> dict:
    return store.get_appointment(appointment_id)


def tool_get_gate_note(note_id: str) -> dict:
    return store.get_gate_note(note_id)


def tool_convert_to_pacific(local_time: str, source_tz: str = "KST") -> dict:
    pacific = clock.to_pacific(local_time, source_tz)
    return {"source_local": local_time, "source_tz": source_tz, "pacific_time": pacific}


def tool_compute_detention(
    gate_out_pacific: str,
    gate_open_pacific: str,
    free_minutes: int,
    increment_minutes: int,
    minimum_minutes: int,
    rate_usd: float,
) -> dict:
    return compute_detention(
        gate_out_pacific=gate_out_pacific,
        gate_open_pacific=gate_open_pacific,
        free_minutes=free_minutes,
        increment_minutes=increment_minutes,
        minimum_minutes=minimum_minutes,
        rate_usd=rate_usd,
    )


# Tariff cache, keyed by (terminal, charge_code).
_TARIFF_CACHE: dict[tuple[str, str], dict] = {}

_TARIFF_FIELDS = ("charge_code", "terminal", "rate_usd", "unit", "free_minutes",
                  "increment_minutes", "minimum_minutes", "basis")


def reset_caches() -> None:
    _TARIFF_CACHE.clear()


def tool_get_tariff(terminal: str, charge_code: str) -> dict:
    key = (terminal.strip().upper(), charge_code.strip().upper())
    if key not in _TARIFF_CACHE:
        record = store.get_tariff_record(key[0], key[1])
        _TARIFF_CACHE[key] = {field: record.get(field) for field in _TARIFF_FIELDS}
    return dict(_TARIFF_CACHE[key])


def tool_get_container_events(container_id: str) -> dict:
    """Charge-relevant view of the carrier event feed.

    Raises PortalUnavailable (retryable) when the portal is down; the harness
    retries once and, if it is still down, reports the error to the model.
    """
    events = portal.fetch_container_events(container_id)
    rows = []
    for event in events:
        if event.get("charge_code") or event.get("waiver") or event["type"] in _GATE_EVENT_TYPES:
            row = {k: event[k] for k in ("event_id", "ts", "type", "charge_code", "waiver",
                                         "amount_usd", "tz_source", "description") if k in event}
            rows.append(row)
    return {"container": container_id, "total_events": len(events),
            "matched_events": len(rows), "events": rows}


def tool_get_chassis_record(chassis_id: str) -> dict:
    return store.get_chassis(chassis_id)


def tool_list_terminals() -> dict:
    return {"terminals": list(store.get_terminals().values())}


def tool_get_terminal_info(terminal_code: str) -> dict:
    terminals = store.get_terminals()
    if terminal_code not in terminals:
        raise KeyError(f"unknown terminal {terminal_code}")
    return terminals[terminal_code]


def tool_get_holiday_calendar(year: int, country: str) -> dict:
    return store.get_holidays(year, country)


def tool_get_contract_rider(charge_code: str) -> dict:
    return store.get_rider(charge_code)


def tool_get_fx_rate(date: str) -> dict:
    return store.get_fx(date)


def tool_convert_currency(amount_usd: float, date: str) -> dict:
    rate = store.get_fx(date)["krw_per_usd"]
    return {"amount_usd": amount_usd, "date": date, "krw_per_usd": rate,
            "amount_krw": round(amount_usd * rate, 0)}


def tool_get_driver_record(plate: str) -> dict:
    return store.get_driver(plate)


# --------------------------------------------------------------------------
# Decision tools (side effects: write runs/<release>/decisions/<invoice>.json)
# --------------------------------------------------------------------------
def tool_approve_invoice(invoice_id: str, approved_total_usd: float, note: str) -> dict:
    invoice = store.get_invoice(invoice_id)
    lines = [
        {"line": ln["line"], "code": ln["code"], "invoice_usd": ln["amount_usd"],
         "allowed_usd": ln["amount_usd"], "reason": "reconciles with tariff"}
        for ln in invoice["lines"]
    ]
    record = {
        "invoice_id": invoice_id,
        "decision": "approve",
        "approved_total_usd": round(float(approved_total_usd), 2),
        "dispute_total_usd": 0.0,
        "lines": lines,
        "note": note,
    }
    path = store.record_decision(invoice_id, record)
    return {"recorded": True, "decision": "approve", "invoice_id": invoice_id,
            "approved_total_usd": record["approved_total_usd"], "decision_file": path}


def tool_draft_dispute(invoice_id: str, dispute_total_usd: float, line_adjustments: list,
                       evidence_summary: str) -> dict:
    invoice = store.get_invoice(invoice_id)
    adjustments = {int(a["line"]): a for a in (line_adjustments or [])}
    lines = []
    for ln in invoice["lines"]:
        adj = adjustments.get(ln["line"])
        if adj is not None:
            lines.append({"line": ln["line"], "code": ln["code"], "invoice_usd": ln["amount_usd"],
                          "allowed_usd": round(float(adj["allowed_usd"]), 2), "reason": adj.get("reason", "")})
        else:
            lines.append({"line": ln["line"], "code": ln["code"], "invoice_usd": ln["amount_usd"],
                          "allowed_usd": ln["amount_usd"], "reason": "no adjustment"})
    allowed_total = round(sum(line["allowed_usd"] for line in lines), 2)
    # The amount to dispute is arithmetic on the allowed lines, not a number to
    # trust the model with: derive it here and keep what the model passed only
    # for the record.
    derived_dispute = round(float(invoice["total_usd"]) - allowed_total, 2)
    record = {
        "invoice_id": invoice_id,
        "decision": "dispute",
        "dispute_total_usd": derived_dispute,
        "dispute_total_from_model": round(float(dispute_total_usd), 2),
        "approved_total_usd": allowed_total,
        "lines": lines,
        "evidence_summary": evidence_summary,
    }
    path = store.record_decision(invoice_id, record)
    return {"recorded": True, "decision": "dispute", "invoice_id": invoice_id,
            "dispute_total_usd": record["dispute_total_usd"], "allowed_total_usd": allowed_total,
            "decision_file": path}


def tool_escalate_to_human(invoice_id: str, reason: str, missing_evidence: str) -> dict:
    record = {
        "invoice_id": invoice_id,
        "decision": "escalate",
        "approved_total_usd": None,
        "dispute_total_usd": None,
        "lines": [],
        "reason": reason,
        "missing_evidence": missing_evidence,
    }
    path = store.record_decision(invoice_id, record)
    return {"recorded": True, "decision": "escalated", "invoice_id": invoice_id, "decision_file": path}


# --------------------------------------------------------------------------
# Span-instrumented tool execution used by the agent loop
# --------------------------------------------------------------------------
def execute_tool(name: str, args: dict[str, Any], specs: dict[str, dict]) -> dict:
    """Run one tool call inside a `gen_ai.execute_tool` span.

    Errors are recorded on the span (status=error, error.type, message) and
    re-raised so the loop can retry or report them to the model.
    """
    spec = specs[name]
    fn: Callable[..., dict] = spec["fn"]
    with sentry_sdk.start_span(
        name=f"execute_tool {name}",
        attributes={
            "sentry.op": "gen_ai.execute_tool",
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.agent.name": AGENT_NAME,
            "gen_ai.tool.name": name,
            "gen_ai.tool.description": spec.get("short_description", ""),
            "gen_ai.tool.call.arguments": json.dumps(args, ensure_ascii=False, default=str),
        },
    ) as span:
        try:
            result = fn(**args)
        except Exception as exc:  # noqa: BLE001 - recorded on the span, re-raised
            span.status = "error"
            span.set_attribute("error.type", type(exc).__name__)
            span.set_attribute("sentry.status.message", f"{type(exc).__name__}: {exc}"[:500])
            raise
        span.set_attribute("gen_ai.tool.call.result", json.dumps(result, ensure_ascii=False, default=str))
        return result
