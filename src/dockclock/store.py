"""Fixture-backed data access and decision recording."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .config import FIXTURES, run_dir


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def get_invoice(invoice_id: str) -> dict:
    invoices = _load("invoices.json")
    if invoice_id not in invoices:
        raise KeyError(f"unknown invoice {invoice_id}")
    return invoices[invoice_id]


def get_appointment(appointment_id: str) -> dict:
    appointments = _load("appointments.json")
    if appointment_id not in appointments:
        raise KeyError(f"unknown appointment {appointment_id}")
    return appointments[appointment_id]


def get_gate_note(note_id: str) -> dict:
    notes = _load("gate_notes.json")
    if note_id not in notes:
        raise KeyError(f"unknown gate note {note_id}")
    return notes[note_id]


def get_tariff_record(terminal: str, charge_code: str) -> dict:
    tariffs = _load("tariffs.json")
    if terminal not in tariffs or charge_code not in tariffs[terminal]:
        raise KeyError(f"no tariff for {terminal}/{charge_code}")
    return tariffs[terminal][charge_code]


def get_terminals() -> dict:
    return _load("terminals.json")


def get_chassis(chassis_id: str) -> dict:
    chassis = _load("chassis.json")
    if chassis_id not in chassis:
        raise KeyError(f"unknown chassis {chassis_id}")
    return chassis[chassis_id]


def get_driver(plate: str) -> dict:
    drivers = _load("drivers.json")
    key = plate.replace(" ", "")
    if key not in drivers:
        raise KeyError(f"unknown vehicle {plate}")
    return drivers[key]


def get_fx(date: str) -> dict:
    rates = _load("fx_rates.json")
    if date not in rates:
        raise KeyError(f"no FX rate for {date}")
    return rates[date]


def get_holidays(year: int, country: str) -> dict:
    holidays = _load("holidays.json")
    country = country.upper()
    if country not in holidays:
        raise KeyError(f"unknown country {country}")
    return {"country": country, "year": year,
            "holidays": {d: n for d, n in holidays[country].items() if d.startswith(str(year))}}


def get_rider(charge_code: str) -> dict:
    riders = _load("riders.json")
    if charge_code not in riders:
        raise KeyError(f"no contract rider for {charge_code}")
    return riders[charge_code]


# --------------------------------------------------------------------------
# Decisions written by the action tools. One JSON file per invoice + release.
# --------------------------------------------------------------------------
def record_decision(invoice_id: str, record: dict, release: str | None = None) -> str:
    directory = run_dir(release) / "decisions"
    directory.mkdir(parents=True, exist_ok=True)
    path: Path = directory / f"{invoice_id}.json"
    record = dict(record)
    record["recorded_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)
