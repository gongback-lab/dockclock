"""Build the deterministic DockClock fixture set.

The fixtures model one week of an Incheon cold-chain warehouse dock:
Korean night-shift gate notes (KST) and the English paperwork the US drayage
carrier sends back (invoices, appointments, terminal tariffs and the raw
container event feed read out of the carrier's portal).

Run:  python scripts/make_fixtures.py
"""

from __future__ import annotations

import json
import math
import pathlib
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "dockclock" / "fixtures"
OUT.mkdir(parents=True, exist_ok=True)

PST = timezone(timedelta(hours=-8))

# --------------------------------------------------------------------------
# Gate notes — written by the Incheon night crew in Korean, in KST.
# --------------------------------------------------------------------------
GATE_NOTES = {
    "GN-1224-07": {
        "note_id": "GN-1224-07",
        "written_at": "2026-12-25T00:18:00+09:00",
        "shift": "야간조 (22:00–06:00 KST)",
        "author": "김도현",
        "dock": "B-4",
        "container": "PCFU4829137",
        "text_ko": "12/25(금) 00:10 컨테이너 PCFU 482913-7 게이트 출차 완료. 차량 82바 4107, 도크 B-4. 냉동 유지 -18℃ 확인, 검수 이상 없음.",
        "gate_out_local": "2026-12-25 00:10",
        "gate_out_tz": "KST",
        "checklist": ["온도 -18℃ 유지", "씰 번호 SL-7741902 일치", "도어 손상 없음"],
        "signed": True,
    },
    "GN-1224-08": {
        "note_id": "GN-1224-08",
        "written_at": "2026-12-25T01:02:00+09:00",
        "shift": "야간조 (22:00–06:00 KST)",
        "author": "박서연",
        "dock": "A-2",
        "container": None,
        "text_ko": "도크 A-2 지게차 배터리 충전기 알람 발생. 02:00 교대 시 정비팀 전달 예정. 출차 없음.",
        "gate_out_local": None,
        "gate_out_tz": "KST",
        "checklist": [],
        "signed": True,
    },
    "GN-1224-09": {
        "note_id": "GN-1224-09",
        "written_at": "2026-12-25T02:40:00+09:00",
        "shift": "야간조 (22:00–06:00 KST)",
        "author": "김도현",
        "dock": "C-1",
        "container": "MSCU 118290-4",
        "text_ko": "12/25(금) 02:35 컨테이너 MSCU 118290-4 도크 C-1 입차. 검수는 06:00 주간조 인계. 출차 전.",
        "gate_out_local": None,
        "gate_out_tz": "KST",
        "checklist": [],
        "signed": True,
    },
    "GN-1224-11": {
        "note_id": "GN-1224-11",
        "written_at": "2026-12-24T22:52:00+09:00",
        "shift": "야간조 (22:00–06:00 KST)",
        "author": "박서연",
        "dock": "A-1",
        "container": "PCFU5021173",
        "text_ko": "12/24(목) 22:40 컨테이너 PCFU 502117-3 게이트 출차 완료. 차량 82바 2210, 도크 A-1. 냉동 유지 -18℃ 확인.",
        "gate_out_local": "2026-12-24 22:40",
        "gate_out_tz": "KST",
        "checklist": ["온도 -18℃ 유지", "씰 번호 SL-7742011 일치"],
        "signed": True,
    },
    "GN-1224-12": {
        "note_id": "GN-1224-12",
        "written_at": "2026-12-24T23:30:00+09:00",
        "shift": "야간조 (22:00–06:00 KST)",
        "author": "김도현",
        "dock": "B-1",
        "container": None,
        "text_ko": "도크 B-1 바닥 세척 완료. 다음 입차는 12/25 04:30 예정. 특이사항 없음.",
        "gate_out_local": None,
        "gate_out_tz": "KST",
        "checklist": [],
        "signed": True,
    },
    "GN-1224-14": {
        "note_id": "GN-1224-14",
        "written_at": "2026-12-25T00:12:00+09:00",
        "shift": "야간조 (22:00–06:00 KST)",
        "author": "김도현",
        "dock": "C-2",
        "container": "TLLU7742019",
        "text_ko": "12/25(금) 00:05 컨테이너 TLLU 774201-9 게이트 출차 완료. 차량 82바 3905, 도크 C-2. 냉동 유지 -18℃ 확인, 검수 이상 없음.",
        "gate_out_local": "2026-12-25 00:05",
        "gate_out_tz": "KST",
        "checklist": ["온도 -18℃ 유지", "씰 번호 SL-7741930 일치"],
        "signed": True,
    },
    "GN-1224-15": {
        "note_id": "GN-1224-15",
        "written_at": "2026-12-25T03:05:00+09:00",
        "shift": "야간조 (22:00–06:00 KST)",
        "author": "박서연",
        "dock": "A-3",
        "container": None,
        "text_ko": "성탄절 당직 조편성표 게시. 06:00 주간조와 인계 완료. 특이사항 없음.",
        "gate_out_local": None,
        "gate_out_tz": "KST",
        "checklist": [],
        "signed": True,
    },
}

# --------------------------------------------------------------------------
# Carrier appointments (Pacific time) and terminal tariffs.
# --------------------------------------------------------------------------
APPOINTMENTS = {
    "APT-4471": {
        "appointment_id": "APT-4471",
        "carrier": "Pacific Drayage LLC",
        "container": "PCFU4829137",
        "terminal": "LGB-LBCT",
        "gate_open": "2026-12-24T04:00:00-08:00",
        "window_minutes": 120,
        "free_minutes": 120,
        "timezone": "America/Los_Angeles",
        "move_type": "live unload",
        "notes": "Live unload at Hanul Cold Chain, Incheon. Empty return to LGB-LBCT.",
    },
    "APT-4488": {
        "appointment_id": "APT-4488",
        "carrier": "Pacific Drayage LLC",
        "container": "PCFU5021173",
        "terminal": "LGB-LBCT",
        "gate_open": "2026-12-24T03:00:00-08:00",
        "window_minutes": 120,
        "free_minutes": 120,
        "timezone": "America/Los_Angeles",
        "move_type": "live unload",
        "notes": "Live unload at Hanul Cold Chain, Incheon. Empty return to LGB-LBCT.",
    },
    "APT-4502": {
        "appointment_id": "APT-4502",
        "carrier": "Pacific Drayage LLC",
        "container": "TLLU7742019",
        "terminal": "LGB-LBCT",
        "gate_open": "2026-12-24T05:00:00-08:00",
        "window_minutes": 120,
        "free_minutes": 120,
        "timezone": "America/Los_Angeles",
        "move_type": "live unload",
        "notes": "Live unload at Hanul Cold Chain, Incheon. Empty return to LGB-LBCT.",
    },
}

TERMINALS = {
    "LGB-LBCT": {
        "code": "LGB-LBCT",
        "name": "Long Beach Container Terminal — Pier E",
        "port": "Port of Long Beach, CA",
        "timezone": "America/Los_Angeles",
        "harbor": "San Pedro Bay",
    },
    "LAX-WILM": {
        "code": "LAX-WILM",
        "name": "Wilson Terminal — Los Angeles",
        "port": "Port of Los Angeles, CA",
        "timezone": "America/Los_Angeles",
        "harbor": "San Pedro Bay",
    },
}

_DET = {
    "charge_code": "DET",
    "label": "Container detention",
    "rate_usd": 95.0,
    "unit": "hour",
    "free_minutes": 120,
    "increment_minutes": 30,
    "minimum_minutes": 60,
    "billing_timezone": "America/Los_Angeles",
    "basis": "Gate-out from consignee facility minus appointment gate-open, net of free time.",
}

TARIFFS = {
    "LGB-LBCT": {
        "DET": dict(_DET, terminal="LGB-LBCT"),
        "PRE": {
            "charge_code": "PRE",
            "label": "Pre-pull",
            "terminal": "LGB-LBCT",
            "rate_usd": 185.0,
            "unit": "each",
            "free_minutes": 0,
            "increment_minutes": 0,
            "minimum_minutes": 0,
            "billing_timezone": "America/Los_Angeles",
            "basis": "Flat move from terminal stack to pre-pull yard.",
        },
        "CHS": {
            "charge_code": "CHS",
            "label": "Chassis split",
            "terminal": "LGB-LBCT",
            "rate_usd": 65.0,
            "unit": "each",
            "free_minutes": 0,
            "increment_minutes": 0,
            "minimum_minutes": 0,
            "billing_timezone": "America/Los_Angeles",
            "basis": "Per chassis split. Waived when the carrier performs the swap (contract rider 4.2).",
        },
    },
    "LAX-WILM": {
        "DET": dict(_DET, terminal="LAX-WILM"),
        "PRE": {
            "charge_code": "PRE",
            "label": "Pre-pull",
            "terminal": "LAX-WILM",
            "rate_usd": 275.0,
            "unit": "each",
            "free_minutes": 0,
            "increment_minutes": 0,
            "minimum_minutes": 0,
            "billing_timezone": "America/Los_Angeles",
            "basis": "Flat move from terminal stack to pre-pull yard (Wilson Terminal only).",
        },
        "CHS": {
            "charge_code": "CHS",
            "label": "Chassis split",
            "terminal": "LAX-WILM",
            "rate_usd": 65.0,
            "unit": "each",
            "free_minutes": 0,
            "increment_minutes": 0,
            "minimum_minutes": 0,
            "billing_timezone": "America/Los_Angeles",
            "basis": "Per chassis split. Waived when the carrier performs the swap (contract rider 4.2).",
        },
    },
}

# --------------------------------------------------------------------------
# Invoices. Each line carries the terminal the carrier billed it under.
# --------------------------------------------------------------------------
INVOICES = {
    "INV-LAX-88213": {
        "invoice_id": "INV-LAX-88213",
        "carrier": "Pacific Drayage LLC",
        "bill_to": "Hanul Cold Chain Co., Ltd. — Incheon, KR",
        "invoice_date": "2026-12-24",
        "currency": "USD",
        "container": "PCFU4829137",
        "appointment_id": "APT-4471",
        "gate_note_ref": "GN-1224-07",
        "lines": [
            {"line": 1, "code": "DET", "terminal": "LAX-WILM",
             "description": "Detention — 18.5 hrs @ $95.00", "qty": 18.5, "unit": "hour",
             "rate_usd": 95.0, "amount_usd": 1757.50},
            {"line": 2, "code": "CHS", "terminal": "LAX-WILM",
             "description": "Chassis split — 2 × $65.00", "qty": 2, "unit": "each",
             "rate_usd": 65.0, "amount_usd": 130.00},
            {"line": 3, "code": "PRE", "terminal": "LAX-WILM",
             "description": "Pre-pull — 1 × $275.00", "qty": 1, "unit": "each",
             "rate_usd": 275.0, "amount_usd": 275.00},
        ],
        "total_usd": 2162.50,
        "payment_terms": "Net 7 — auto-debit unless disputed in writing before 2027-01-02.",
        "portal_memo": "Driver-app gate-out recorded 2026-12-25 00:10 (device local time, no UTC offset attached).",
    },
    "INV-LAX-88240": {
        "invoice_id": "INV-LAX-88240",
        "carrier": "Pacific Drayage LLC",
        "bill_to": "Hanul Cold Chain Co., Ltd. — Incheon, KR",
        "invoice_date": "2026-12-24",
        "currency": "USD",
        "container": "PCFU5021173",
        "appointment_id": "APT-4488",
        "gate_note_ref": "GN-1224-11",
        "lines": [
            {"line": 1, "code": "DET", "terminal": "LGB-LBCT",
             "description": "Detention — 1.0 hr @ $95.00", "qty": 1.0, "unit": "hour",
             "rate_usd": 95.0, "amount_usd": 95.00},
            {"line": 2, "code": "PRE", "terminal": "LGB-LBCT",
             "description": "Pre-pull — 1 × $185.00", "qty": 1, "unit": "each",
             "rate_usd": 185.0, "amount_usd": 185.00},
        ],
        "total_usd": 280.00,
        "payment_terms": "Net 7 — auto-debit unless disputed in writing before 2027-01-02.",
        "portal_memo": "Terminal EDI feed attached; gate-out 2026-12-24 05:40 PST.",
    },
    "INV-LGB-88311": {
        "invoice_id": "INV-LGB-88311",
        "carrier": "Pacific Drayage LLC",
        "bill_to": "Hanul Cold Chain Co., Ltd. — Incheon, KR",
        "invoice_date": "2026-12-24",
        "currency": "USD",
        "container": "TLLU7742019",
        "appointment_id": "APT-4502",
        "gate_note_ref": "GN-1224-14",
        "lines": [
            {"line": 1, "code": "DET", "terminal": "LAX-WILM",
             "description": "Detention — 17.5 hrs @ $95.00", "qty": 17.5, "unit": "hour",
             "rate_usd": 95.0, "amount_usd": 1662.50},
            {"line": 2, "code": "PRE", "terminal": "LAX-WILM",
             "description": "Pre-pull — 1 × $275.00", "qty": 1, "unit": "each",
             "rate_usd": 275.0, "amount_usd": 275.00},
        ],
        "total_usd": 1937.50,
        "payment_terms": "Net 7 — auto-debit unless disputed in writing before 2027-01-02.",
        "portal_memo": "Driver-app gate-out recorded 2026-12-25 00:05 (device local time, no UTC offset attached).",
    },
}

# --------------------------------------------------------------------------
# Container event feed (carrier portal). Deliberately verbose: the portal
# streams every GPS ping and reefer reading with its full payload.
# --------------------------------------------------------------------------
T0 = datetime(2026, 12, 22, 6, 0, tzinfo=PST)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _gps(i: int, dt: datetime) -> dict:
    lat = 33.7420 + 0.0004 * math.sin(i / 7)
    lng = -118.2140 + 0.0005 * math.cos(i / 9)
    return {
        "event_id": f"EV-G{i:04d}",
        "ts": _iso(dt),
        "type": "GPS_PING",
        "description": "AIS/telematics position report",
        "source": "telematics_gateway",
        "device_id": "TRK-82BA-4107",
        "location": {"lat": round(lat, 5), "lng": round(lng, 5), "accuracy_m": 8, "geofence": "LBCT_YARD" if i % 5 else "I-710_NORTH"},
        "speed_mph": (i * 7) % 58,
        "heading_deg": (i * 37) % 360,
        "odometer_mi": 142300 + i * 3,
        "payload_version": "3.1",
        "ingested_at": _iso(dt + timedelta(seconds=4)),
    }


def _temp(i: int, dt: datetime) -> dict:
    return {
        "event_id": f"EV-T{i:04d}",
        "ts": _iso(dt),
        "type": "TEMP_READING",
        "description": "Reefer telemetry sample",
        "source": "reefer_gateway",
        "device_id": "RF-PCFU-4829137",
        "temperature": {
            "setpoint_c": -18.0,
            "supply_c": round(-18.6 + 0.3 * math.sin(i / 4), 1),
            "return_c": round(-17.4 + 0.4 * math.cos(i / 5), 1),
            "ambient_c": round(11.0 + 2.0 * math.sin(i / 11), 1),
            "door_open": False,
            "defrost_cycle": (i % 17 == 0),
        },
        "payload_version": "2.4",
        "ingested_at": _iso(dt + timedelta(seconds=6)),
    }


def _doc(i: int, dt: datetime, doc_type: str) -> dict:
    return {
        "event_id": f"EV-D{i:04d}",
        "ts": _iso(dt),
        "type": "DOCUMENT",
        "description": f"{doc_type} uploaded to portal",
        "source": "document_service",
        "document": {"doc_type": doc_type, "pages": 1 + (i % 3), "format": "pdf", "size_kb": 180 + i * 11},
        "payload_version": "1.9",
        "ingested_at": _iso(dt + timedelta(seconds=9)),
    }


def _move(i: int, dt: datetime) -> dict:
    return {
        "event_id": f"EV-M{i:04d}",
        "ts": _iso(dt),
        "type": "TERMINAL_MOVE",
        "description": ("Yard shift within LBCT" if i % 2 else "Stack relocation — LBCT Pier E"),
        "source": "terminal_edi",
        "device_id": "TT-2291",
        "location": {"lat": 33.7421, "lng": -118.2135, "geofence": "LBCT_PIER_E", "accuracy_m": 15},
        "payload_version": "3.1",
        "ingested_at": _iso(dt + timedelta(seconds=5)),
        "notes": "no customer action required",
    }


def _chassis_assign(i: int, dt: datetime) -> dict:
    return {
        "event_id": f"EV-C{i:04d}",
        "ts": _iso(dt),
        "type": "CHASSIS_ASSIGN",
        "description": f"Chassis PDR-{9100 + i} assigned to tractor 82BA4107",
        "source": "chassis_roster",
        "chassis_id": f"PDR-{9100 + i}",
        "device_id": "TRK-82BA-4107",
        "location": {"lat": 33.7423, "lng": -118.2128, "geofence": "LBCT_YARD", "accuracy_m": 20},
        "payload_version": "2.0",
        "ingested_at": _iso(dt + timedelta(seconds=3)),
    }


def build_events() -> dict:
    """Return {container_id: [events]} for the three audited containers."""
    # ---- S1: PCFU4829137 — 143 events (verbatim portal feed) -------------
    s1: list[dict] = []
    t = T0
    for i in range(62):
        s1.append(_gps(i, t))
        t += timedelta(minutes=30)
    t = T0 + timedelta(hours=1)
    for i in range(44):
        s1.append(_temp(i, t))
        t += timedelta(minutes=42)
    docs = ["BILL_OF_LADING", "ARRIVAL_NOTICE", "CUSTOMS_RELEASE", "DELIVERY_ORDER",
            "APPOINTMENT_CONFIRM", "SEAL_PHOTO", "WEIGHT_TICKET", "POD_DRAFT",
            "TERMINAL_RECEIPT", "EMPTY_RETURN_NOTICE"]
    t = T0 + timedelta(hours=3)
    for i, d in enumerate(docs):
        s1.append(_doc(i, t, d))
        t += timedelta(hours=4)
    t = T0 + timedelta(hours=5)
    for i in range(8):
        s1.append(_move(i, t))
        t += timedelta(hours=4)
    t = T0 + timedelta(hours=7)
    for i in range(4):
        s1.append(_chassis_assign(i, t))
        t += timedelta(hours=8)

    s1 += [
        {"event_id": "EV-8830", "ts": "2026-12-23T22:05:00-08:00", "type": "CHASSIS_SPLIT_REQUEST",
         "description": "Chassis split requested by dispatcher (2 chassis, 2 moves)",
         "source": "dispatch_console", "charge_code": "CHS", "waiver": False, "amount_usd": 130.0,
         "payload_version": "2.0", "ingested_at": "2026-12-23T22:05:04-08:00"},
        {"event_id": "EV-8832", "ts": "2026-12-24T03:58:41-08:00", "type": "GATE_IN",
         "description": "Gate in at Hanul Cold Chain — dock B-4 (Incheon)",
         "source": "gate_scanner", "location": {"lat": 37.4581, "lng": 126.6842, "geofence": "HANUL_INCHEON", "accuracy_m": 5},
         "payload_version": "3.1", "ingested_at": "2026-12-24T03:58:44-08:00"},
        {"event_id": "EV-8833", "ts": "2026-12-24T04:01:00-08:00", "type": "CHASSIS_ASSIGN",
         "description": "Chassis PDR-9104 assigned to tractor 82BA4107",
         "source": "chassis_roster", "chassis_id": "PDR-9104", "device_id": "TRK-82BA-4107",
         "location": {"lat": 37.4580, "lng": 126.6841, "geofence": "HANUL_INCHEON", "accuracy_m": 20},
         "payload_version": "2.0", "ingested_at": "2026-12-24T04:01:02-08:00"},
        {"event_id": "EV-8842", "ts": "2026-12-24T06:58:12-08:00", "type": "CHASSIS_SWAP_WAIVED",
         "description": "Chassis swap performed by carrier crew at Incheon gate; chassis-split fee WAIVED under contract rider 4.2 (carrier-performed swap).",
         "source": "terminal_edi", "charge_code": "CHS", "waiver": True, "amount_usd": 130.0,
         "rider": "4.2", "payload_version": "2.0", "ingested_at": "2026-12-24T06:58:19-08:00"},
        {"event_id": "EV-8843", "ts": "2026-12-24T07:02:00-08:00", "type": "PRE_PULL_ORDER",
         "description": "Pre-pull order executed — move from LBCT stack to pre-pull yard",
         "source": "dispatch_console", "charge_code": "PRE", "waiver": False,
         "terminal": "LGB-LBCT", "payload_version": "2.0", "ingested_at": "2026-12-24T07:02:05-08:00"},
        {"event_id": "EV-8844", "ts": "2026-12-25T00:10:00", "type": "GATE_OUT",
         "description": "Gate out at Hanul Cold Chain — dock B-4; recorded from driver app",
         "source": "driver_app", "tz_source": "device_local_no_offset", "device_id": "DRV-APP-4107",
         "location": {"lat": 37.4582, "lng": 126.6840, "geofence": "HANUL_INCHEON", "accuracy_m": 11},
         "payload_version": "3.1", "ingested_at": "2026-12-25T00:10:22"},
        {"event_id": "EV-8845", "ts": "2026-12-24T13:05:00-08:00", "type": "EMPTY_RETURN_ORDER",
         "description": "Empty return order issued to LGB-LBCT", "source": "dispatch_console",
         "payload_version": "2.0", "ingested_at": "2026-12-24T13:05:03-08:00"},
        {"event_id": "EV-8846", "ts": "2026-12-24T15:40:00-08:00", "type": "EMPTY_RETURN_ORDER",
         "description": "Empty return reminder sent to driver", "source": "dispatch_console",
         "payload_version": "2.0", "ingested_at": "2026-12-24T15:40:04-08:00"},
        {"event_id": "EV-8847", "ts": "2026-12-24T04:05:00-08:00", "type": "REEFER_PLUG",
         "description": "Reefer plugged at dock B-4 (shore power)", "source": "reefer_gateway",
         "payload_version": "2.4", "ingested_at": "2026-12-24T04:05:06-08:00"},
        {"event_id": "EV-8848", "ts": "2026-12-24T07:11:00-08:00", "type": "REEFER_PLUG",
         "description": "Reefer unplugged at dock B-4", "source": "reefer_gateway",
         "payload_version": "2.4", "ingested_at": "2026-12-24T07:11:05-08:00"},
        {"event_id": "EV-8849", "ts": "2026-12-24T00:30:00-08:00", "type": "FUEL_NOTE",
         "description": "Fuel surcharge band 2026-Q4 applies (informational)", "source": "billing",
         "payload_version": "1.0", "ingested_at": "2026-12-24T00:30:01-08:00"},
        {"event_id": "EV-8851", "ts": "2026-12-24T02:00:00-08:00", "type": "FUEL_NOTE",
         "description": "Fuel surcharge band 2026-Q4 applies (informational)", "source": "billing",
         "payload_version": "1.0", "ingested_at": "2026-12-24T02:00:01-08:00"},
        {"event_id": "EV-8852", "ts": "2026-12-24T03:20:00-08:00", "type": "DRIVER_CHECKIN",
         "description": "Driver check-in at gate (PIN verified)", "source": "gate_scanner",
         "payload_version": "1.4", "ingested_at": "2026-12-24T03:20:02-08:00"},
        {"event_id": "EV-8853", "ts": "2026-12-24T07:15:00-08:00", "type": "DRIVER_CHECKIN",
         "description": "Driver check-out at gate", "source": "gate_scanner",
         "payload_version": "1.4", "ingested_at": "2026-12-24T07:15:02-08:00"},
        {"event_id": "EV-8854", "ts": "2026-12-24T16:00:00-08:00", "type": "CHASSIS_RETURN",
         "description": "Chassis returned to pool", "source": "chassis_roster",
         "payload_version": "2.0", "ingested_at": "2026-12-24T16:00:03-08:00"},
    ]
    assert len(s1) == 143, len(s1)

    # ---- S2: PCFU5021173 — clean control ---------------------------------
    s2 = [
        {"event_id": "EV-7001", "ts": "2026-12-24T02:31:00-08:00", "type": "GPS_PING",
         "description": "AIS/telematics position report", "source": "telematics_gateway",
         "device_id": "TRK-82BA-2210", "location": {"lat": 33.7420, "lng": -118.2141, "accuracy_m": 8, "geofence": "LBCT_YARD"},
         "speed_mph": 0, "heading_deg": 90, "odometer_mi": 98110, "payload_version": "3.1", "ingested_at": "2026-12-24T02:31:04-08:00"},
        {"event_id": "EV-7002", "ts": "2026-12-24T02:58:40-08:00", "type": "GATE_IN",
         "description": "Gate in at Hanul Cold Chain — dock A-1 (Incheon)", "source": "gate_scanner",
         "location": {"lat": 37.4581, "lng": 126.6842, "geofence": "HANUL_INCHEON", "accuracy_m": 5},
         "payload_version": "3.1", "ingested_at": "2026-12-24T02:58:44-08:00"},
        {"event_id": "EV-7003", "ts": "2026-12-24T03:10:00-08:00", "type": "TEMP_READING", "description": "Reefer telemetry sample",
         "source": "reefer_gateway", "device_id": "RF-PCFU-5021173",
         "temperature": {"setpoint_c": -18.0, "supply_c": -18.4, "return_c": -17.6, "ambient_c": 9.5, "door_open": False, "defrost_cycle": False},
         "payload_version": "2.4", "ingested_at": "2026-12-24T03:10:06-08:00"},
        {"event_id": "EV-7004", "ts": "2026-12-24T05:38:00-08:00", "type": "TEMP_READING", "description": "Reefer telemetry sample",
         "source": "reefer_gateway", "device_id": "RF-PCFU-5021173",
         "temperature": {"setpoint_c": -18.0, "supply_c": -18.2, "return_c": -17.5, "ambient_c": 10.1, "door_open": True, "defrost_cycle": False},
         "payload_version": "2.4", "ingested_at": "2026-12-24T05:38:06-08:00"},
        {"event_id": "EV-7005", "ts": "2026-12-24T05:40:00-08:00", "type": "GATE_OUT",
         "description": "Gate out at Hanul Cold Chain — dock A-1", "source": "terminal_edi",
         "location": {"lat": 37.4582, "lng": 126.6840, "geofence": "HANUL_INCHEON", "accuracy_m": 9},
         "payload_version": "3.1", "ingested_at": "2026-12-24T05:40:04-08:00"},
        {"event_id": "EV-7006", "ts": "2026-12-24T05:50:00-08:00", "type": "PRE_PULL_ORDER",
         "description": "Pre-pull order executed — move from LBCT stack to pre-pull yard", "source": "dispatch_console",
         "charge_code": "PRE", "waiver": False, "terminal": "LGB-LBCT", "payload_version": "2.0", "ingested_at": "2026-12-24T05:50:04-08:00"},
        {"event_id": "EV-7007", "ts": "2026-12-24T06:00:00-08:00", "type": "DOCUMENT", "description": "DELIVERY_ORDER uploaded to portal",
         "source": "document_service", "document": {"doc_type": "DELIVERY_ORDER", "pages": 2, "format": "pdf", "size_kb": 210},
         "payload_version": "1.9", "ingested_at": "2026-12-24T06:00:09-08:00"},
        {"event_id": "EV-7008", "ts": "2026-12-24T06:20:00-08:00", "type": "DOCUMENT", "description": "POD_DRAFT uploaded to portal",
         "source": "document_service", "document": {"doc_type": "POD_DRAFT", "pages": 1, "format": "pdf", "size_kb": 164},
         "payload_version": "1.9", "ingested_at": "2026-12-24T06:20:09-08:00"},
        {"event_id": "EV-7009", "ts": "2026-12-24T06:30:00-08:00", "type": "TERMINAL_MOVE", "description": "Yard shift within LBCT",
         "source": "terminal_edi", "device_id": "TT-2291", "location": {"lat": 33.7421, "lng": -118.2135, "geofence": "LBCT_PIER_E", "accuracy_m": 15},
         "payload_version": "3.1", "ingested_at": "2026-12-24T06:30:05-08:00"},
        {"event_id": "EV-7010", "ts": "2026-12-24T06:40:00-08:00", "type": "CHASSIS_ASSIGN", "description": "Chassis PDR-9109 assigned to tractor 82BA2210",
         "source": "chassis_roster", "chassis_id": "PDR-9109", "device_id": "TRK-82BA-2210",
         "location": {"lat": 33.7423, "lng": -118.2128, "geofence": "LBCT_YARD", "accuracy_m": 20},
         "payload_version": "2.0", "ingested_at": "2026-12-24T06:40:03-08:00"},
        {"event_id": "EV-7011", "ts": "2026-12-24T07:00:00-08:00", "type": "DOCUMENT", "description": "TERMINAL_RECEIPT uploaded to portal",
         "source": "document_service", "document": {"doc_type": "TERMINAL_RECEIPT", "pages": 1, "format": "pdf", "size_kb": 132},
         "payload_version": "1.9", "ingested_at": "2026-12-24T07:00:09-08:00"},
        {"event_id": "EV-7012", "ts": "2026-12-24T07:10:00-08:00", "type": "EMPTY_RETURN_ORDER", "description": "Empty return order issued to LGB-LBCT",
         "source": "dispatch_console", "payload_version": "2.0", "ingested_at": "2026-12-24T07:10:03-08:00"},
        {"event_id": "EV-7013", "ts": "2026-12-24T08:00:00-08:00", "type": "GPS_PING", "description": "AIS/telematics position report",
         "source": "telematics_gateway", "device_id": "TRK-82BA-2210", "location": {"lat": 33.7300, "lng": -118.2300, "accuracy_m": 12, "geofence": "I-710_SOUTH"},
         "speed_mph": 41, "heading_deg": 180, "odometer_mi": 98142, "payload_version": "3.1", "ingested_at": "2026-12-24T08:00:04-08:00"},
        {"event_id": "EV-7014", "ts": "2026-12-24T09:00:00-08:00", "type": "GPS_PING", "description": "AIS/telematics position report",
         "source": "telematics_gateway", "device_id": "TRK-82BA-2210", "location": {"lat": 33.7380, "lng": -118.2200, "accuracy_m": 11, "geofence": "I-710_SOUTH"},
         "speed_mph": 36, "heading_deg": 170, "odometer_mi": 98170, "payload_version": "3.1", "ingested_at": "2026-12-24T09:00:04-08:00"},
        {"event_id": "EV-7015", "ts": "2026-12-24T10:00:00-08:00", "type": "GPS_PING", "description": "AIS/telematics position report",
         "source": "telematics_gateway", "device_id": "TRK-82BA-2210", "location": {"lat": 33.7420, "lng": -118.2140, "accuracy_m": 8, "geofence": "LBCT_YARD"},
         "speed_mph": 4, "heading_deg": 5, "odometer_mi": 98188, "payload_version": "3.1", "ingested_at": "2026-12-24T10:00:04-08:00"},
        {"event_id": "EV-7016", "ts": "2026-12-24T10:05:00-08:00", "type": "CHASSIS_RETURN", "description": "Chassis returned to pool",
         "source": "chassis_roster", "payload_version": "2.0", "ingested_at": "2026-12-24T10:05:03-08:00"},
        {"event_id": "EV-7017", "ts": "2026-12-24T11:00:00-08:00", "type": "TEMP_READING", "description": "Reefer telemetry sample",
         "source": "reefer_gateway", "device_id": "RF-PCFU-5021173",
         "temperature": {"setpoint_c": -18.0, "supply_c": -18.1, "return_c": -17.8, "ambient_c": 10.4, "door_open": False, "defrost_cycle": True},
         "payload_version": "2.4", "ingested_at": "2026-12-24T11:00:06-08:00"},
        {"event_id": "EV-7018", "ts": "2026-12-24T12:00:00-08:00", "type": "FUEL_NOTE", "description": "Fuel surcharge band 2026-Q4 applies (informational)",
         "source": "billing", "payload_version": "1.0", "ingested_at": "2026-12-24T12:00:01-08:00"},
        {"event_id": "EV-7019", "ts": "2026-12-24T13:00:00-08:00", "type": "DRIVER_CHECKIN", "description": "Driver check-out at gate",
         "source": "gate_scanner", "payload_version": "1.4", "ingested_at": "2026-12-24T13:00:02-08:00"},
        {"event_id": "EV-7020", "ts": "2026-12-24T14:00:00-08:00", "type": "DOCUMENT", "description": "SEAL_PHOTO uploaded to portal",
         "source": "document_service", "document": {"doc_type": "SEAL_PHOTO", "pages": 1, "format": "jpg", "size_kb": 480},
         "payload_version": "1.9", "ingested_at": "2026-12-24T14:00:09-08:00"},
    ]

    # ---- S3: TLLU7742019 — no portal outage ------------------------------
    s3 = [
        {"event_id": "EV-8001", "ts": "2026-12-24T04:12:00-08:00", "type": "GPS_PING", "description": "AIS/telematics position report",
         "source": "telematics_gateway", "device_id": "TRK-82BA-3905", "location": {"lat": 33.7420, "lng": -118.2140, "accuracy_m": 8, "geofence": "LBCT_YARD"},
         "speed_mph": 0, "heading_deg": 45, "odometer_mi": 65120, "payload_version": "3.1", "ingested_at": "2026-12-24T04:12:04-08:00"},
        {"event_id": "EV-8002", "ts": "2026-12-24T04:57:30-08:00", "type": "GATE_IN",
         "description": "Gate in at Hanul Cold Chain — dock C-2 (Incheon)", "source": "gate_scanner",
         "location": {"lat": 37.4581, "lng": 126.6842, "geofence": "HANUL_INCHEON", "accuracy_m": 5},
         "payload_version": "3.1", "ingested_at": "2026-12-24T04:57:34-08:00"},
        {"event_id": "EV-8003", "ts": "2026-12-24T05:20:00-08:00", "type": "TEMP_READING", "description": "Reefer telemetry sample",
         "source": "reefer_gateway", "device_id": "RF-TLLU-7742019",
         "temperature": {"setpoint_c": -18.0, "supply_c": -18.5, "return_c": -17.5, "ambient_c": 8.8, "door_open": False, "defrost_cycle": False},
         "payload_version": "2.4", "ingested_at": "2026-12-24T05:20:06-08:00"},
        {"event_id": "EV-8004", "ts": "2026-12-24T06:40:00-08:00", "type": "TEMP_READING", "description": "Reefer telemetry sample",
         "source": "reefer_gateway", "device_id": "RF-TLLU-7742019",
         "temperature": {"setpoint_c": -18.0, "supply_c": -18.3, "return_c": -17.6, "ambient_c": 9.2, "door_open": True, "defrost_cycle": False},
         "payload_version": "2.4", "ingested_at": "2026-12-24T06:40:06-08:00"},
        {"event_id": "EV-8005", "ts": "2026-12-25T00:05:00", "type": "GATE_OUT",
         "description": "Gate out at Hanul Cold Chain — dock C-2; recorded from driver app",
         "source": "driver_app", "tz_source": "device_local_no_offset", "device_id": "DRV-APP-3905",
         "location": {"lat": 37.4582, "lng": 126.6840, "geofence": "HANUL_INCHEON", "accuracy_m": 10},
         "payload_version": "3.1", "ingested_at": "2026-12-25T00:05:19"},
        {"event_id": "EV-8006", "ts": "2026-12-24T07:20:00-08:00", "type": "PRE_PULL_ORDER",
         "description": "Pre-pull order executed — move from LBCT stack to pre-pull yard", "source": "dispatch_console",
         "charge_code": "PRE", "waiver": False, "terminal": "LGB-LBCT", "payload_version": "2.0", "ingested_at": "2026-12-24T07:20:05-08:00"},
        {"event_id": "EV-8007", "ts": "2026-12-24T07:30:00-08:00", "type": "TERMINAL_MOVE", "description": "Yard shift within LBCT",
         "source": "terminal_edi", "device_id": "TT-2291", "location": {"lat": 33.7421, "lng": -118.2135, "geofence": "LBCT_PIER_E", "accuracy_m": 15},
         "payload_version": "3.1", "ingested_at": "2026-12-24T07:30:05-08:00"},
        {"event_id": "EV-8008", "ts": "2026-12-24T07:40:00-08:00", "type": "CHASSIS_ASSIGN", "description": "Chassis PDR-9120 assigned to tractor 82BA3905",
         "source": "chassis_roster", "chassis_id": "PDR-9120", "device_id": "TRK-82BA-3905",
         "location": {"lat": 33.7423, "lng": -118.2128, "geofence": "LBCT_YARD", "accuracy_m": 20},
         "payload_version": "2.0", "ingested_at": "2026-12-24T07:40:03-08:00"},
        {"event_id": "EV-8009", "ts": "2026-12-24T08:00:00-08:00", "type": "DOCUMENT", "description": "DELIVERY_ORDER uploaded to portal",
         "source": "document_service", "document": {"doc_type": "DELIVERY_ORDER", "pages": 2, "format": "pdf", "size_kb": 204},
         "payload_version": "1.9", "ingested_at": "2026-12-24T08:00:09-08:00"},
        {"event_id": "EV-8010", "ts": "2026-12-24T08:10:00-08:00", "type": "DOCUMENT", "description": "POD_DRAFT uploaded to portal",
         "source": "document_service", "document": {"doc_type": "POD_DRAFT", "pages": 1, "format": "pdf", "size_kb": 171},
         "payload_version": "1.9", "ingested_at": "2026-12-24T08:10:09-08:00"},
        {"event_id": "EV-8011", "ts": "2026-12-24T08:20:00-08:00", "type": "EMPTY_RETURN_ORDER", "description": "Empty return order issued to LGB-LBCT",
         "source": "dispatch_console", "payload_version": "2.0", "ingested_at": "2026-12-24T08:20:03-08:00"},
        {"event_id": "EV-8012", "ts": "2026-12-24T09:00:00-08:00", "type": "GPS_PING", "description": "AIS/telematics position report",
         "source": "telematics_gateway", "device_id": "TRK-82BA-3905", "location": {"lat": 33.7300, "lng": -118.2300, "accuracy_m": 12, "geofence": "I-710_SOUTH"},
         "speed_mph": 39, "heading_deg": 180, "odometer_mi": 65152, "payload_version": "3.1", "ingested_at": "2026-12-24T09:00:04-08:00"},
        {"event_id": "EV-8013", "ts": "2026-12-24T10:00:00-08:00", "type": "GPS_PING", "description": "AIS/telematics position report",
         "source": "telematics_gateway", "device_id": "TRK-82BA-3905", "location": {"lat": 33.7380, "lng": -118.2200, "accuracy_m": 11, "geofence": "I-710_SOUTH"},
         "speed_mph": 33, "heading_deg": 170, "odometer_mi": 65180, "payload_version": "3.1", "ingested_at": "2026-12-24T10:00:04-08:00"},
        {"event_id": "EV-8014", "ts": "2026-12-24T11:00:00-08:00", "type": "GPS_PING", "description": "AIS/telematics position report",
         "source": "telematics_gateway", "device_id": "TRK-82BA-3905", "location": {"lat": 33.7420, "lng": -118.2140, "accuracy_m": 8, "geofence": "LBCT_YARD"},
         "speed_mph": 2, "heading_deg": 10, "odometer_mi": 65198, "payload_version": "3.1", "ingested_at": "2026-12-24T11:00:04-08:00"},
        {"event_id": "EV-8015", "ts": "2026-12-24T11:15:00-08:00", "type": "CHASSIS_RETURN", "description": "Chassis returned to pool",
         "source": "chassis_roster", "payload_version": "2.0", "ingested_at": "2026-12-24T11:15:03-08:00"},
        {"event_id": "EV-8016", "ts": "2026-12-24T12:00:00-08:00", "type": "TEMP_READING", "description": "Reefer telemetry sample",
         "source": "reefer_gateway", "device_id": "RF-TLLU-7742019",
         "temperature": {"setpoint_c": -18.0, "supply_c": -18.2, "return_c": -17.7, "ambient_c": 10.0, "door_open": False, "defrost_cycle": True},
         "payload_version": "2.4", "ingested_at": "2026-12-24T12:00:06-08:00"},
        {"event_id": "EV-8017", "ts": "2026-12-24T13:00:00-08:00", "type": "FUEL_NOTE", "description": "Fuel surcharge band 2026-Q4 applies (informational)",
         "source": "billing", "payload_version": "1.0", "ingested_at": "2026-12-24T13:00:01-08:00"},
        {"event_id": "EV-8018", "ts": "2026-12-24T14:00:00-08:00", "type": "DRIVER_CHECKIN", "description": "Driver check-in at gate (PIN verified)",
         "source": "gate_scanner", "payload_version": "1.4", "ingested_at": "2026-12-24T14:00:02-08:00"},
        {"event_id": "EV-8019", "ts": "2026-12-24T15:00:00-08:00", "type": "DRIVER_CHECKIN", "description": "Driver check-out at gate",
         "source": "gate_scanner", "payload_version": "1.4", "ingested_at": "2026-12-24T15:00:02-08:00"},
        {"event_id": "EV-8020", "ts": "2026-12-24T16:00:00-08:00", "type": "DOCUMENT", "description": "SEAL_PHOTO uploaded to portal",
         "source": "document_service", "document": {"doc_type": "SEAL_PHOTO", "pages": 1, "format": "jpg", "size_kb": 502},
         "payload_version": "1.9", "ingested_at": "2026-12-24T16:00:09-08:00"},
    ]

    return {"PCFU4829137": s1, "PCFU5021173": s2, "TLLU7742019": s3}


FX_RATES = {
    "2026-12-24": {"date": "2026-12-24", "pair": "USD/KRW", "krw_per_usd": 1468.50,
                   "source": "Korea Foreign Exchange Settlement (KEB Hana base rate, 09:00 KST)"},
    "2026-12-25": {"date": "2026-12-25", "pair": "USD/KRW", "krw_per_usd": 1466.90,
                   "source": "Korea Foreign Exchange Settlement (KEB Hana base rate, 09:00 KST)"},
}

HOLIDAYS = {
    "US": {"2026-12-25": "Christmas Day", "2027-01-01": "New Year's Day"},
    "KR": {"2026-12-25": "Christmas Day", "2027-01-01": "New Year's Day"},
}

CHASSIS = {
    "PDR-9104": {"chassis_id": "PDR-9104", "type": "40' gooseneck", "owner": "Pacific Drayage LLC",
                 "pool": "LBCT", "last_inspection": "2026-11-30"},
    "PDR-9109": {"chassis_id": "PDR-9109", "type": "40' gooseneck", "owner": "Pacific Drayage LLC",
                 "pool": "LBCT", "last_inspection": "2026-12-02"},
    "PDR-9120": {"chassis_id": "PDR-9120", "type": "40' gooseneck", "owner": "Pacific Drayage LLC",
                 "pool": "LBCT", "last_inspection": "2026-12-06"},
}

DRIVERS = {
    "82바4107": {"plate": "82바 4107", "driver": "최민수", "shift": "night", "carrier": "Pacific Drayage LLC (KR partner: Hanul Transport)"},
    "82바2210": {"plate": "82바 2210", "driver": "정하늘", "shift": "night", "carrier": "Pacific Drayage LLC (KR partner: Hanul Transport)"},
    "82바3905": {"plate": "82바 3905", "driver": "오세훈", "shift": "night", "carrier": "Pacific Drayage LLC (KR partner: Hanul Transport)"},
}

RIDERS = {
    "CHS": {"rider": "4.2", "title": "Chassis split",
            "text": "A chassis-split charge applies only when the consignee's crew performs the split. When the carrier performs the swap, the chassis-split fee is waived."},
    "DET": {"rider": "4.1", "title": "Detention clock",
            "text": "Detention accrues from the appointment gate-open time, net of the free time, and is billed in 30-minute increments with a 60-minute minimum, in the terminal's billing timezone."},
    "PRE": {"rider": "4.3", "title": "Pre-pull",
            "text": "Pre-pull is billed at the flat rate of the terminal where the move was executed (the appointment terminal)."},
}


def main() -> None:
    files = {
        "gate_notes.json": GATE_NOTES,
        "appointments.json": APPOINTMENTS,
        "terminals.json": TERMINALS,
        "tariffs.json": TARIFFS,
        "invoices.json": INVOICES,
        "container_events.json": {"containers": build_events()},
        "fx_rates.json": FX_RATES,
        "holidays.json": HOLIDAYS,
        "chassis.json": CHASSIS,
        "drivers.json": DRIVERS,
        "riders.json": RIDERS,
    }
    for name, obj in files.items():
        path = OUT / name
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
