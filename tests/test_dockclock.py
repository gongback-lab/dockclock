"""Unit and fixture tests for DockClock.

Run:  PYTHONPATH=src python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from dockclock import clock, portal, store, tools  # noqa: E402
from dockclock.billing import compute_detention  # noqa: E402
from dockclock.tool_specs import (STAGE_TOOLS, TOOL_SPECS_V2,  # noqa: E402
                                  specs_for_stage)

TRUTH = json.loads((pathlib.Path(__file__).resolve().parent / "truth.json").read_text())


class ClockTests(unittest.TestCase):
    def test_kst_to_pacific_winter_is_a_conversion_not_a_relabel(self):
        # before-1.0.0 returned "2026-12-25T00:10:00-08:00" here.
        self.assertEqual(clock.to_pacific("2026-12-25 00:10", "KST"), "2026-12-24T07:10:00-08:00")

    def test_kst_to_pacific_handles_pdt(self):
        # 2026-07-01 00:10 KST is 2026-06-30 08:10 PDT (UTC-7), not 07:10.
        self.assertEqual(clock.to_pacific("2026-07-01 00:10", "KST"), "2026-06-30T08:10:00-07:00")

    def test_round_trip_against_appointment_anchor(self):
        gate_open = store.get_appointment("APT-4471")["gate_open"]  # 2026-12-24T04:00:00-08:00
        out = clock.to_pacific("2026-12-25 00:10", "KST")
        self.assertLess(gate_open, out)
        self.assertEqual(out[:10], "2026-12-24")  # same Pacific calendar day as the appointment


class BillingTests(unittest.TestCase):
    def test_headline_invoice_detention(self):
        result = compute_detention("2026-12-24T07:10:00-08:00", "2026-12-24T04:00:00-08:00",
                                   120, 30, 60, 95.0)
        self.assertEqual(result["overrun_minutes"], 70.0)
        self.assertEqual(result["billable_hours"], 1.5)
        self.assertEqual(result["amount_usd"], 142.5)

    def test_control_invoice_detention(self):
        result = compute_detention("2026-12-24T05:40:00-08:00", "2026-12-24T03:00:00-08:00",
                                   120, 30, 60, 95.0)
        self.assertEqual(result["overrun_minutes"], 40.0)
        self.assertEqual(result["amount_usd"], 95.0)

    def test_five_minute_overrun_hits_minimum(self):
        result = compute_detention("2026-12-24T07:05:00-08:00", "2026-12-24T05:00:00-08:00",
                                   120, 30, 60, 95.0)
        self.assertEqual(result["billable_minutes"], 60.0)
        self.assertEqual(result["amount_usd"], 95.0)

    def test_within_free_time_is_zero(self):
        result = compute_detention("2026-12-24T05:30:00-08:00", "2026-12-24T04:00:00-08:00",
                                   120, 30, 60, 95.0)
        self.assertEqual(result["amount_usd"], 0.0)


class TariffCacheTests(unittest.TestCase):
    def setUp(self):
        tools.reset_caches()

    def test_cache_is_keyed_by_terminal_and_charge_code(self):
        lax = tools.tool_get_tariff("LAX-WILM", "PRE")
        lgb = tools.tool_get_tariff("LGB-LBCT", "PRE")
        self.assertEqual(lax["rate_usd"], 275.0)
        self.assertEqual(lgb["rate_usd"], 185.0)
        self.assertEqual(lgb["terminal"], "LGB-LBCT")

    def test_same_key_is_served_from_cache(self):
        first = tools.tool_get_tariff("LGB-LBCT", "DET")
        second = tools.tool_get_tariff("LGB-LBCT", "DET")
        self.assertIsNot(first, second)  # copies, not the same mutable dict
        self.assertEqual(first, second)


class ContainerEventTests(unittest.TestCase):
    def setUp(self):
        portal.reset_portal_state()

    def test_portal_outage_raises_instead_of_returning_empty_events(self):
        with self.assertRaises(portal.PortalUnavailable):
            tools.tool_get_container_events("PCFU4829137")

    def test_retry_returns_charge_relevant_projection(self):
        with self.assertRaises(portal.PortalUnavailable):
            tools.tool_get_container_events("PCFU4829137")
        view = tools.tool_get_container_events("PCFU4829137")
        self.assertEqual(view["total_events"], 143)
        self.assertEqual(view["matched_events"], 5)
        waivers = [e for e in view["events"] if e.get("waiver")]
        self.assertEqual(len(waivers), 1)
        self.assertEqual(waivers[0]["event_id"], "EV-8842")
        self.assertEqual(waivers[0]["charge_code"], "CHS")
        self.assertLess(len(json.dumps(view)), 4000)

    def test_clean_feed_has_no_waiver(self):
        view = tools.tool_get_container_events("PCFU5021173")
        self.assertFalse(any(e.get("waiver") for e in view["events"]))


class ToolBudgetTests(unittest.TestCase):
    def test_staged_exposure_is_much_smaller_than_the_catalogue(self):
        # The v1 catalogue was 18 verbose tools ~ 4,300 tokens per call.
        # Every stage here must fit well under a third of that.
        for stage in STAGE_TOOLS:
            chars = sum(len(s["description"]) + len(json.dumps(s["parameters"]))
                        for s in specs_for_stage(stage))
            self.assertLess(chars / 4, 1200, f"{stage} definitions too large")
        self.assertLessEqual(len(STAGE_TOOLS["intake"]), 3)

    def test_every_stage_tool_is_in_the_registry(self):
        for stage, names in STAGE_TOOLS.items():
            for name in names:
                self.assertIn(name, TOOL_SPECS_V2)


class GroundTruthTests(unittest.TestCase):
    """The three invoices against what the records actually support."""

    def test_headline_invoice_ground_truth(self):
        inv = store.get_invoice("INV-LAX-88213")
        appt = store.get_appointment(inv["appointment_id"])
        note = store.get_gate_note(inv["gate_note_ref"])
        det = compute_detention(
            clock.to_pacific(note["gate_out_local"], note["gate_out_tz"]),
            appt["gate_open"],
            store.get_tariff_record(appt["terminal"], "DET")["free_minutes"],
            store.get_tariff_record(appt["terminal"], "DET")["increment_minutes"],
            store.get_tariff_record(appt["terminal"], "DET")["minimum_minutes"],
            store.get_tariff_record(appt["terminal"], "DET")["rate_usd"],
        )
        portal.reset_portal_state()
        try:
            tools.tool_get_container_events(inv["container"])
        except portal.PortalUnavailable:
            pass
        events = tools.tool_get_container_events(inv["container"])["events"]
        chs_waived = any(e.get("waiver") and e.get("charge_code") == "CHS" for e in events)
        pre_rate = store.get_tariff_record(appt["terminal"], "PRE")["rate_usd"]
        truth = TRUTH["INV-LAX-88213"]
        self.assertEqual(det["amount_usd"], truth["lines"]["1"])
        self.assertEqual(0.0 if chs_waived else 130.0, truth["lines"]["2"])
        self.assertEqual(pre_rate, truth["lines"]["3"])
        self.assertEqual(round(det["amount_usd"] + pre_rate, 2), truth["allowed_total"])

    def test_clean_invoice_ground_truth(self):
        truth = TRUTH["INV-LAX-88240"]
        self.assertEqual(truth["decision"], "approve")
        self.assertEqual(truth["allowed_total"], truth["invoice_total"])


if __name__ == "__main__":
    unittest.main()
