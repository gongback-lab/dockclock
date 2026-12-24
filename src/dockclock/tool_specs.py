"""Tool registry for DockClock v2.0.0 — compact descriptions, staged exposure.

Before: all 18 catalogue tools, with the full internal catalogue description,
were sent to the model on every call (~4,300 tokens of tool definitions per
model call; 60k+ tokens on a single invoice).

After: each tool has a one-line contract, and the harness only exposes the
stage the agent is in (intake -> evidence -> decide -> closing). The intake
call carries three tools, evidence five, the decision five, and a follow-up
question two.
"""

from __future__ import annotations

from . import tools as T

_STR = {"type": "string"}

# name -> compact spec
TOOL_SPECS_V2: dict[str, dict] = {
    "get_invoice": {
        "fn": T.tool_get_invoice,
        "short_description": "Load a carrier invoice (header, lines, terminal per line).",
        "description": "Load one carrier invoice by ID: header, lines (code, terminal, qty, rate, amount USD), total, appointment_id, gate_note_ref.",
        "parameters": {"type": "object", "properties": {"invoice_id": _STR}, "required": ["invoice_id"]},
    },
    "get_appointment": {
        "fn": T.tool_get_appointment,
        "short_description": "Load the carrier appointment: appointment terminal, gate-open (Pacific, offset), free minutes.",
        "description": "Load the appointment by ID: the appointment terminal (where the box was handled), gate_open in Pacific time with offset, free_minutes.",
        "parameters": {"type": "object", "properties": {"appointment_id": _STR}, "required": ["appointment_id"]},
    },
    "get_gate_note": {
        "fn": T.tool_get_gate_note,
        "short_description": "Load a Korean night-shift gate note (KST wall-clock gate_out_local).",
        "description": "Load a night-shift gate note by ID: text_ko, gate_out_local ('YYYY-MM-DD HH:MM', no offset), gate_out_tz ('KST'), container, dock.",
        "parameters": {"type": "object", "properties": {"note_id": _STR}, "required": ["note_id"]},
    },
    "convert_to_pacific": {
        "fn": T.tool_convert_to_pacific,
        "short_description": "Convert a dock KST wall-clock time to Pacific time (ISO-8601 with offset).",
        "description": "Convert a KST wall-clock reading ('YYYY-MM-DD HH:MM') to Pacific time. Returns pacific_time as ISO-8601 with the Pacific UTC offset.",
        "parameters": {"type": "object", "properties": {"local_time": _STR, "source_tz": _STR}, "required": ["local_time"]},
    },
    "get_tariff": {
        "fn": T.tool_get_tariff,
        "short_description": "Tariff for one (terminal, charge_code): rate, free/increment/minimum minutes, basis.",
        "description": "Look up the tariff of a terminal (e.g. LGB-LBCT) for a charge code (DET, CHS, PRE): rate_usd, unit, free_minutes, increment_minutes, minimum_minutes, basis.",
        "parameters": {
            "type": "object",
            "properties": {"terminal": _STR, "charge_code": _STR},
            "required": ["terminal", "charge_code"],
        },
    },
    "compute_detention": {
        "fn": T.tool_compute_detention,
        "short_description": "Compute billable DET from a Pacific gate-out, gate-open, free time and tariff terms.",
        "description": "Compute detention: overrun = gate_out_pacific - (gate_open_pacific + free_minutes); round up to increment_minutes; apply minimum_minutes; multiply by rate_usd/h. Returns billable_hours, amount_usd and the inputs used.",
        "parameters": {
            "type": "object",
            "properties": {
                "gate_out_pacific": _STR, "gate_open_pacific": _STR,
                "free_minutes": {"type": "integer"}, "increment_minutes": {"type": "integer"},
                "minimum_minutes": {"type": "integer"}, "rate_usd": {"type": "number"},
            },
            "required": ["gate_out_pacific", "gate_open_pacific", "free_minutes", "increment_minutes",
                         "minimum_minutes", "rate_usd"],
        },
    },
    "get_container_events": {
        "fn": T.tool_get_container_events,
        "short_description": "Charge-relevant container events (gate-in/out, charge codes, waivers). Raises if the portal is down.",
        "description": "Return the charge-relevant rows of the carrier's container event feed (events with a charge_code, a waiver, or type GATE_IN/GATE_OUT), plus total_events. A portal outage raises PortalUnavailable and is retried once.",
        "parameters": {"type": "object", "properties": {"container_id": _STR}, "required": ["container_id"]},
    },
    "get_contract_rider": {
        "fn": T.tool_get_contract_rider,
        "short_description": "Contract rider text governing a charge code (DET, CHS, PRE).",
        "description": "Return the service-contract rider (rider, title, text) that governs a charge code.",
        "parameters": {"type": "object", "properties": {"charge_code": _STR}, "required": ["charge_code"]},
    },
    "approve_invoice": {
        "fn": T.tool_approve_invoice,
        "short_description": "Record APPROVE for the invoice total (only when every line reconciles).",
        "description": "Record the decision to pay the invoice as billed. Only when every line reconciles. Args: invoice_id, approved_total_usd, note.",
        "parameters": {
            "type": "object",
            "properties": {"invoice_id": _STR, "approved_total_usd": {"type": "number"}, "note": _STR},
            "required": ["invoice_id", "approved_total_usd", "note"],
        },
    },
    "draft_dispute": {
        "fn": T.tool_draft_dispute,
        "short_description": "Record a DISPUTE: per-line allowed_usd + reason, total to dispute, evidence summary.",
        "description": "Record a dispute. Args: invoice_id, dispute_total_usd (invoice total minus allowed total), line_adjustments [{line, code, invoice_usd, allowed_usd, reason}], evidence_summary. Lines not listed keep the invoiced amount.",
        "parameters": {
            "type": "object",
            "properties": {
                "invoice_id": _STR,
                "dispute_total_usd": {"type": "number"},
                "line_adjustments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "line": {"type": "integer"}, "code": _STR,
                            "invoice_usd": {"type": "number"}, "allowed_usd": {"type": "number"},
                            "reason": _STR,
                        },
                        "required": ["line", "allowed_usd", "reason"],
                    },
                },
                "evidence_summary": _STR,
            },
            "required": ["invoice_id", "dispute_total_usd", "line_adjustments", "evidence_summary"],
        },
    },
    "escalate_to_human": {
        "fn": T.tool_escalate_to_human,
        "short_description": "Record ESCALATE: stop, approve nothing, when required evidence is missing.",
        "description": "Hand the invoice to finance without approving or disputing it. Use when the evidence is missing or a tool still fails after retry. Args: invoice_id, reason, missing_evidence.",
        "parameters": {
            "type": "object",
            "properties": {"invoice_id": _STR, "reason": _STR, "missing_evidence": _STR},
            "required": ["invoice_id", "reason", "missing_evidence"],
        },
    },
    "get_fx_rate": {
        "fn": T.tool_get_fx_rate,
        "short_description": "USD/KRW base rate for a date (YYYY-MM-DD).",
        "description": "Return the USD/KRW base rate for one date ('YYYY-MM-DD').",
        "parameters": {"type": "object", "properties": {"date": _STR}, "required": ["date"]},
    },
    "convert_currency": {
        "fn": T.tool_convert_currency,
        "short_description": "Convert USD to KRW at the published rate for a date.",
        "description": "Convert an amount_usd to KRW using the bank base rate of a date ('YYYY-MM-DD'). Returns amount_krw, krw_per_usd.",
        "parameters": {
            "type": "object",
            "properties": {"amount_usd": {"type": "number"}, "date": _STR},
            "required": ["amount_usd", "date"],
        },
    },
}

# The order in which a run exposes tools. Each stage is a progressive-
# disclosure cut of the registry: the model only sees the tools the current
# stage can use.
STAGE_TOOLS: dict[str, list[str]] = {
    "intake": ["get_invoice", "get_appointment", "get_gate_note"],
    "working": ["convert_to_pacific", "get_tariff", "compute_detention",
                "get_container_events", "get_contract_rider",
                "approve_invoice", "draft_dispute", "escalate_to_human",
                "get_fx_rate", "convert_currency"],
    "closing": ["get_fx_rate", "convert_currency"],
}

INTAKE_TOOLS = set(STAGE_TOOLS["intake"])
DECISION_TOOLS = {"approve_invoice", "draft_dispute", "escalate_to_human"}

SPECS_BY_NAME_V2: dict[str, dict] = TOOL_SPECS_V2


def specs_for_stage(stage: str) -> list[dict]:
    return [TOOL_SPECS_V2[name] for name in STAGE_TOOLS[stage]]
