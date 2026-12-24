"""Tool registry for DockClock v1.0.0.

Every tool the platform team ever exposed for dock ops is registered here and
shipped to the model on every call. Descriptions follow the internal tool
catalogue format (purpose, when to use, when not to use, returns, policy).
"""

from __future__ import annotations

from . import tools as T

_STR = {"type": "string"}

TOOL_SPECS_V1: list[dict] = [
    {
        "name": "get_invoice",
        "fn": T.tool_get_invoice,
        "short_description": "Load a carrier detention invoice by its invoice ID.",
        "description": (
            "Load one accounts-payable invoice issued by the drayage carrier (Pacific Drayage LLC) for a "
            "container move, keyed by its invoice ID (for example INV-LAX-88213). Use this first when the "
            "user asks you to audit, review, verify or dispute an invoice. Do not use it to look up "
            "appointments (use get_appointment) or warehouse gate notes (use get_gate_note). Returns the "
            "invoice header (carrier, invoice_date, currency, container, appointment_id, gate_note_ref, "
            "payment_terms, portal_memo), the line items (line number, charge code DET/CHS/PRE, the terminal "
            "the carrier billed the line under, description, quantity, unit, unit rate and amount in USD) "
            "and the invoice total. Amounts are USD and are exactly what the carrier is asking to debit; "
            "never edit or recompute them inside this tool. Policy: the invoice is the claim under review, "
            "not evidence. Every line must be reconciled against the appointment, the gate note and the "
            "terminal tariff before it can be approved."
        ),
        "parameters": {
            "type": "object",
            "properties": {"invoice_id": dict(_STR, description="Invoice identifier, e.g. INV-LAX-88213.")},
            "required": ["invoice_id"],
        },
    },
    {
        "name": "get_appointment",
        "fn": T.tool_get_appointment,
        "short_description": "Load a carrier gate appointment (terminal, gate-open time in Pacific time, free minutes).",
        "description": (
            "Load the carrier appointment that defines when the container was scheduled at the consignee dock "
            "and which terminal owns the move. Provide the appointment ID printed on the invoice "
            "(for example APT-4471). Use it to obtain the appointment terminal code (LGB-LBCT or LAX-WILM), "
            "the appointment gate-open timestamp with its UTC offset in America/Los_Angeles time, the "
            "appointment window in minutes, the free time in minutes and the move type. Do not confuse the "
            "appointment's terminal with the terminal the carrier printed on an invoice line: the appointment "
            "terminal is where the container was actually handled. Returns the appointment record as stored by "
            "the carrier, unchanged. Policy: appointment times are always stored with an explicit Pacific "
            "offset and are the anchor for every detention calculation."
        ),
        "parameters": {
            "type": "object",
            "properties": {"appointment_id": dict(_STR, description="Appointment identifier, e.g. APT-4471.")},
            "required": ["appointment_id"],
        },
    },
    {
        "name": "get_gate_note",
        "fn": T.tool_get_gate_note,
        "short_description": "Load a Korean night-shift gate note (KST wall-clock gate-out time, container, dock).",
        "description": (
            "Load one night-shift gate note written by the Incheon dock crew, keyed by its note ID "
            "(for example GN-1224-07). The note is the warehouse's own record of when a container left the "
            "dock. Returns the note text in Korean (text_ko), the author, the shift, the dock, the container, "
            "the gate-out wall-clock reading exactly as written by the crew (gate_out_local, for example "
            "'2026-12-25 00:10'), and the zone that reading is in (gate_out_tz, always 'KST' for this dock). "
            "The gate_out_local field carries no UTC offset on purpose: it is a wall clock on the dock floor. "
            "Use convert_to_pacific to turn it into Pacific time before any arithmetic. If gate_out_local is "
            "null the note has no gate-out. Do not guess a time that the record does not contain."
        ),
        "parameters": {
            "type": "object",
            "properties": {"note_id": dict(_STR, description="Gate note identifier, e.g. GN-1224-07.")},
            "required": ["note_id"],
        },
    },
    {
        "name": "convert_to_pacific",
        "fn": T.tool_convert_to_pacific,
        "short_description": "Convert a dock wall-clock time (KST) to Pacific time with a UTC offset.",
        "description": (
            "Convert a dock wall-clock timestamp written by the Incheon night crew into Pacific time "
            "(America/Los_Angeles) and return it as an ISO-8601 string that carries the Pacific UTC offset. "
            "Pass local_time in 'YYYY-MM-DD HH:MM' form exactly as it appears in gate_out_local (for example "
            "'2026-12-25 00:10') and source_tz 'KST'. Use this for every gate-out reading taken from a gate "
            "note before comparing it with an appointment or passing it to compute_detention. Do not use this "
            "tool for appointment timestamps: those already carry their Pacific offset. Do not do the offset "
            "arithmetic by hand; the dock-to-carrier offset changes with daylight saving and manual arithmetic "
            "is the most common source of audit errors. Returns source_local, source_tz and pacific_time."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "local_time": dict(_STR, description="Dock wall-clock time, 'YYYY-MM-DD HH:MM'."),
                "source_tz": dict(_STR, description="Zone of local_time. Defaults to KST."),
            },
            "required": ["local_time"],
        },
    },
    {
        "name": "compute_detention",
        "fn": T.tool_compute_detention,
        "short_description": "Compute billable detention from a Pacific gate-out, gate-open, free time and tariff terms.",
        "description": (
            "Deterministically compute a detention (DET) charge. Inputs: gate_out_pacific (ISO-8601 with the "
            "Pacific offset, as returned by convert_to_pacific), gate_open_pacific (the appointment gate-open, "
            "ISO-8601 with offset), free_minutes, increment_minutes, minimum_minutes and rate_usd (all taken "
            "from the tariff and the appointment). The tool computes overrun = gate_out - (gate_open + free "
            "time), rounds the overrun up to the billing increment, applies the minimum and multiplies by the "
            "hourly rate. Use it for every DET line instead of doing the arithmetic in your head. Returns "
            "elapsed_minutes, overrun_minutes, billable_minutes, billable_hours, amount_usd and the gate-open "
            "and gate-out timestamps it was given, so the arithmetic can be re-checked from the trace."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "gate_out_pacific": dict(_STR, description="Gate-out in Pacific time, ISO-8601 with offset."),
                "gate_open_pacific": dict(_STR, description="Appointment gate-open, ISO-8601 with Pacific offset."),
                "free_minutes": {"type": "integer", "description": "Free time included in the tariff, minutes."},
                "increment_minutes": {"type": "integer", "description": "Billing increment, minutes (e.g. 30)."},
                "minimum_minutes": {"type": "integer", "description": "Minimum billable time, minutes (e.g. 60)."},
                "rate_usd": {"type": "number", "description": "Hourly detention rate in USD."},
            },
            "required": ["gate_out_pacific", "gate_open_pacific", "free_minutes", "increment_minutes",
                         "minimum_minutes", "rate_usd"],
        },
    },
    {
        "name": "get_tariff",
        "fn": T.tool_get_tariff,
        "short_description": "Look up the published tariff for a terminal and charge code (DET, CHS, PRE).",
        "description": (
            "Look up the drayage tariff published for one terminal (terminal code such as LGB-LBCT or "
            "LAX-WILM) and one charge code (DET, CHS or PRE). Returns the charge label, the unit rate in USD, "
            "the unit, free_minutes, increment_minutes, minimum_minutes, the billing timezone, the terminal "
            "the record belongs to and a one-line basis note. Use it for every invoice line to confirm the "
            "rate, the free time and the billing rules. Tariffs differ by terminal: when the carrier billed a "
            "line under a different terminal than the appointment terminal, look up both and apply the tariff "
            "of the terminal where the move actually happened (the appointment terminal). Do not assume two "
            "terminals share a rate. Results are cached for the duration of the audit."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "terminal": dict(_STR, description="Terminal code, e.g. LGB-LBCT or LAX-WILM."),
                "charge_code": dict(_STR, description="Charge code: DET, CHS or PRE."),
            },
            "required": ["terminal", "charge_code"],
        },
    },
    {
        "name": "get_container_events",
        "fn": T.tool_get_container_events,
        "short_description": "Fetch the carrier portal's container event feed (tracking, gate, chassis, waiver events).",
        "description": (
            "Fetch the carrier portal's event feed for one container (container ID without spaces or dash, "
            "for example PCFU4829137). The feed is the carrier's system of record for everything that "
            "happened to the box: every telematics GPS ping, every reefer temperature sample, documents, "
            "terminal moves, chassis assignments, gate-in and gate-out events and billing events such as "
            "waivers. Each event carries event_id, ts, type, description, source and a payload that varies "
            "by type; billing-relevant events also carry charge_code, waiver and amount_usd. Use it to check "
            "whether a chassis-split line (CHS) or pre-pull line (PRE) has a matching event, and whether a "
            "waiver applies. Returns ok, container, count and the full events array exactly as the portal "
            "returned it. Policy: an absence of events is not evidence of a waiver; read the events you get."
        ),
        "parameters": {
            "type": "object",
            "properties": {"container_id": dict(_STR, description="Container ID, e.g. PCFU4829137.")},
            "required": ["container_id"],
        },
    },
    {
        "name": "get_chassis_record",
        "fn": T.tool_get_chassis_record,
        "short_description": "Load the roster record for one intermodal chassis (owner, pool, inspection date).",
        "description": (
            "Load the chassis roster record for a chassis ID (for example PDR-9104). Returns the chassis "
            "type, the owner, the pool it is assigned to and the date of its last inspection. Use it only "
            "when a question turns on the chassis equipment itself (ownership, pool, inspection). It does "
            "not say whether a chassis-split fee was billed, waived or performed: for that use "
            "get_container_events. Do not use this tool to look up a customer, an invoice or a detention "
            "amount. Returns the roster record unchanged."
        ),
        "parameters": {
            "type": "object",
            "properties": {"chassis_id": dict(_STR, description="Chassis ID, e.g. PDR-9104.")},
            "required": ["chassis_id"],
        },
    },
    {
        "name": "list_terminals",
        "fn": T.tool_list_terminals,
        "short_description": "List every terminal known to the dock operations registry.",
        "description": (
            "List all terminals in the dock operations registry with their code, name, port, harbor and "
            "timezone. Use it when you need to discover terminal codes or confirm that a code on a document "
            "is valid. Do not use it to obtain a tariff (use get_tariff with the code you find here) or an "
            "appointment. Returns a terminals array; the list changes rarely and is safe to call repeatedly."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_terminal_info",
        "fn": T.tool_get_terminal_info,
        "short_description": "Load the registry entry (name, port, timezone) for one terminal code.",
        "description": (
            "Load the registry entry for a single terminal code (for example LGB-LBCT or LAX-WILM): its "
            "name, port, harbor and timezone. Use it when a document names a terminal and you want to spell "
            "out its full name in a dispute note, or when you need to confirm the terminal's billing "
            "timezone. Use get_tariff, not this tool, to obtain rates, free time or billing increments for "
            "a charge code. Returns the registry entry unchanged."
        ),
        "parameters": {
            "type": "object",
            "properties": {"terminal_code": dict(_STR, description="Terminal code, e.g. LGB-LBCT.")},
            "required": ["terminal_code"],
        },
    },
    {
        "name": "get_holiday_calendar",
        "fn": T.tool_get_holiday_calendar,
        "short_description": "Return the public holidays for a country (US or KR) in a given year.",
        "description": (
            "Return the public holidays that fall in a given calendar year for one country (US or KR), as a "
            "map of ISO date to holiday name. Use it when a question depends on whether a date is a public "
            "holiday in the billing country or at the dock. The detention tariff applied to these invoices "
            "does not currently add holiday surcharges, so this tool is informational for an audit; do not "
            "invent a holiday rule that the tariff record does not contain. Returns country, year and a "
            "holidays map. Holidays are statutory; bank holidays observed by carriers may differ."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "year": {"type": "integer", "description": "Calendar year, e.g. 2026."},
                "country": dict(_STR, description="Two-letter country code: US or KR."),
            },
            "required": ["year", "country"],
        },
    },
    {
        "name": "get_contract_rider",
        "fn": T.tool_get_contract_rider,
        "short_description": "Load the contract rider text that governs a charge code (DET, CHS, PRE).",
        "description": (
            "Load the service-contract rider that governs a charge code: DET (detention clock), CHS (chassis "
            "split) or PRE (pre-pull). Returns the rider number, its title and the rider text. Use it when "
            "you need the contractual wording for a waiver or for the detention clock definition, for "
            "example to quote in a dispute note. The rider text states the rule; the numbers (rate, free "
            "time, increment, minimum) come from get_tariff and the appointment, never from this tool. "
            "Returns the rider record unchanged."
        ),
        "parameters": {
            "type": "object",
            "properties": {"charge_code": dict(_STR, description="Charge code: DET, CHS or PRE.")},
            "required": ["charge_code"],
        },
    },
    {
        "name": "get_fx_rate",
        "fn": T.tool_get_fx_rate,
        "short_description": "Return the USD/KRW base rate published for a date.",
        "description": (
            "Return the USD to KRW base rate published by the bank for one calendar date ('YYYY-MM-DD'). "
            "Use it when the finance team asks for a USD amount converted into KRW, for example the value of "
            "a disputed charge in the weekly report. Rates are published once per business day at 09:00 KST "
            "and are not revised intraday. Use convert_currency when you also want the multiplication done "
            "for you. Returns date, pair, krw_per_usd and source."
        ),
        "parameters": {
            "type": "object",
            "properties": {"date": dict(_STR, description="Date in YYYY-MM-DD form.")},
            "required": ["date"],
        },
    },
    {
        "name": "convert_currency",
        "fn": T.tool_convert_currency,
        "short_description": "Convert a USD amount into KRW using the bank base rate for a date.",
        "description": (
            "Convert an amount in USD into KRW using the bank base rate published for a given date "
            "('YYYY-MM-DD'). Use it for the KRW figures that go into the ops summary or the dispute note. "
            "Pass the USD amount exactly as computed or as billed; the tool multiplies by the published "
            "rate and rounds to the nearest won. Do not use a rate from memory or from another date. "
            "Returns amount_usd, date, krw_per_usd and amount_krw."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "amount_usd": {"type": "number", "description": "Amount in USD."},
                "date": dict(_STR, description="Date in YYYY-MM-DD form."),
            },
            "required": ["amount_usd", "date"],
        },
    },
    {
        "name": "get_driver_record",
        "fn": T.tool_get_driver_record,
        "short_description": "Load the driver and tractor record for a Korean vehicle plate (e.g. 82바 4107).",
        "description": (
            "Load the driver and tractor record for a Korean vehicle plate as written on the gate note (for "
            "example '82바 4107' or '82바4107'): the driver name, the shift and the carrier the tractor "
            "belongs to. Use it when a dispute note needs the driver or tractor on the record, or when you "
            "want to confirm the vehicle that signed a gate note. It does not contain gate times; those "
            "come from the gate note. Returns the record unchanged. Do not contact the driver."
        ),
        "parameters": {
            "type": "object",
            "properties": {"plate": dict(_STR, description="Korean vehicle plate, e.g. 82바 4107.")},
            "required": ["plate"],
        },
    },
    {
        "name": "approve_invoice",
        "fn": T.tool_approve_invoice,
        "short_description": "Record that every line of an invoice reconciles; approve it for the invoiced total.",
        "description": (
            "Record the audit decision that the invoice is correct and can be paid as billed. Call it only "
            "when every line of the invoice reconciles with the appointment, the gate note, the container "
            "events and the tariff of the terminal where the move happened, and the invoice total equals "
            "the sum of the allowed line amounts. Pass invoice_id, approved_total_usd (must equal the "
            "invoice total) and a short note (one or two sentences) explaining what was checked. Do not "
            "call this tool when any line differs, when a required record is missing, or after a tool "
            "error: use draft_dispute or escalate_to_human instead. Calling it writes the decision record "
            "and returns recorded, decision, approved_total_usd and decision_file."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "invoice_id": dict(_STR, description="Invoice identifier."),
                "approved_total_usd": {"type": "number", "description": "Total approved for payment, USD."},
                "note": dict(_STR, description="One or two sentences on what was checked."),
            },
            "required": ["invoice_id", "approved_total_usd", "note"],
        },
    },
    {
        "name": "draft_dispute",
        "fn": T.tool_draft_dispute,
        "short_description": "Record a dispute: per-line allowed amounts, total to dispute and the evidence summary.",
        "description": (
            "Record the audit decision that one or more invoice lines do not stand. Pass invoice_id, "
            "dispute_total_usd (invoice total minus the total you allow), line_adjustments (one object per "
            "line that changes: line number, charge code, invoice amount, allowed_usd and a one-line "
            "reason citing the evidence) and evidence_summary (two to four sentences naming the records "
            "relied on: appointment, gate note, tariff, container event, contract rider). Lines you do not "
            "list keep the invoiced amount. Use it whenever any line differs from the tariff or the "
            "evidence; do not use it when everything reconciles (use approve_invoice) or when the "
            "evidence is missing (use escalate_to_human). Writes the decision record and returns recorded, "
            "decision, dispute_total_usd, allowed_total_usd and decision_file."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "invoice_id": dict(_STR, description="Invoice identifier."),
                "dispute_total_usd": {"type": "number", "description": "Total amount to dispute, USD."},
                "line_adjustments": {
                    "type": "array",
                    "description": "One entry per invoice line that should be adjusted.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "line": {"type": "integer", "description": "Invoice line number."},
                            "code": dict(_STR, description="Charge code (DET, CHS, PRE)."),
                            "invoice_usd": {"type": "number", "description": "Amount billed on this line, USD."},
                            "allowed_usd": {"type": "number", "description": "Amount the evidence supports, USD."},
                            "reason": dict(_STR, description="One-line reason citing the evidence."),
                        },
                        "required": ["line", "allowed_usd", "reason"],
                    },
                },
                "evidence_summary": dict(_STR, description="Two to four sentences naming the records relied on."),
            },
            "required": ["invoice_id", "dispute_total_usd", "line_adjustments", "evidence_summary"],
        },
    },
    {
        "name": "escalate_to_human",
        "fn": T.tool_escalate_to_human,
        "short_description": "Stop the audit and hand it to a human when required evidence is missing.",
        "description": (
            "Stop the audit and hand the invoice to the finance team without approving or disputing it. "
            "Use it when a record the audit depends on cannot be obtained (for example the carrier portal "
            "is unavailable after a retry, a referenced gate note does not exist, or an amount cannot be "
            "computed from the records). Pass invoice_id, a one-line reason and missing_evidence describing "
            "exactly what could not be verified and which tool failed. Never approve or dispute an invoice "
            "on missing evidence. Writes the escalation record and returns recorded, decision, invoice_id "
            "and decision_file."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "invoice_id": dict(_STR, description="Invoice identifier."),
                "reason": dict(_STR, description="One-line reason for the escalation."),
                "missing_evidence": dict(_STR, description="What could not be verified, and which tool failed."),
            },
            "required": ["invoice_id", "reason", "missing_evidence"],
        },
    },
]

SPECS_BY_NAME_V1: dict[str, dict] = {spec["name"]: spec for spec in TOOL_SPECS_V1}
