"""Synthetic income streams across booking sources. No bank or file access."""

import sys
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import dkb_csv
import ledger

NOW = date(2026, 12, 27)


class IncomeTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.key = ledger.add_account(self.data, "Giro", "budget", 123400, "TEST1")

    def book(self, month, value, text="Gehalt", name="Studio", day=4, peer="", account=None):
        row = (f"2026-{month:02}-{day:02}", name, text, value, "", peer)
        ledger.ingest(self.data, account or self.key, 123400, [row], source="fints")
        return next(reversed(self.data["entries"]))

    def salary(self, values):
        return [self.book(i, v) for i, v in enumerate(values, 13 - len(values))]

    def view(self, day=NOW):
        return ledger.overview(self.data, day)

    def test_raise_stable_and_confirmed_forecast(self):
        ids = self.salary([498200] * 3 + [518200] * 3)
        ledger.edit(self.data, ids[0], dict(period="month"))
        for month in range(7, 13):
            self.book(month, 51800, "KG", "Familienkasse Nord", day=5 + month % 3)
        self.book(12, 75000, "Weihnachtsgeld")
        v = self.view()
        self.assertEqual(v["suggested"]["income"], 550000)
        self.assertEqual(len(v["income"]["sources"]), 2)
        (offer,) = v["income"]["raises"]
        self.assertEqual(
            (offer["since"], offer["old"], offer["new"], offer["delta"]),
            ("2026-10", 498200, 518200, 20000),
        )
        self.assertEqual(v["stats"][-1]["special"], 75000)
        self.assertEqual(v["stats"][-1]["regular"], 570000)
        self.assertEqual(v["stats"][-1]["income"], 645000)
        self.assertEqual(v["forecast"]["events"][0]["cents"], 498200)
        self.assertEqual(v["forecast"]["events"][0]["date"], "2027-01-04")
        self.assertEqual(len(v["forecast"]["events"]), 12)
        self.assertEqual(v["balance"], 123400)
        self.assertEqual(v["forecast"]["points"][0]["balance"], 123400)

    def test_accept_changes_only_current_plan_and_never_repeats(self):
        self.salary([300000] * 3 + [350000] * 3)
        for month in ["2026-01", "2027-02"]:
            ledger.change(
                self.data,
                "budget",
                dict(month=month, income=400000, fixed=50000, housing=90000, limits={"Kino": 2345}),
                NOW,
            )
        before = deepcopy(self.data["budgets"])
        v = self.view()
        (offer,) = v["income"]["raises"]
        self.assertEqual(v["plan"]["income"], 400000)
        self.assertFalse(v["forecast"]["events"])
        params = dict(id=offer["id"], decision="accept", previous=400000, amount=350000, income=450000)
        with self.assertRaises(ValueError):
            ledger.change(self.data, "income-decision", dict(params, previous=1), NOW)
        ledger.change(self.data, "income-decision", params, NOW)
        v = self.view()
        self.assertEqual(v["plan"], dict(before["2026-01"], income=450000))
        self.assertEqual(v["forecast"]["events"][0]["cents"], 350000)
        self.assertEqual(v["suggested"]["income"], 350000)
        self.assertFalse(v["income"]["raises"])
        for month in before:
            self.assertEqual(self.data["budgets"][month], before[month])
        with self.assertRaises(ValueError):
            ledger.change(self.data, "income-decision", params, NOW)
        ledger.ingest(self.data, self.key, 123400, [("2027-01-04", "Studio", "Gehalt", 350000, "")])
        self.assertFalse(self.view(date(2027, 1, 6))["income"]["raises"])

    def test_ignore_persists_but_later_raise_can_be_offered(self):
        self.salary([200000] * 3 + [210000] * 3)
        (offer,) = self.view()["income"]["raises"]
        ledger.change(self.data, "income-decision", dict(id=offer["id"], decision="ignore"), NOW)
        self.assertEqual(self.view()["suggested"]["income"], 200000)
        self.assertFalse(self.view()["income"]["raises"])
        self.assertFalse(self.data["budgets"])
        for m in range(1, 4):
            ledger.ingest(
                self.data, self.key, 123400, [(f"2027-0{m}-04", "Studio", "Gehalt", 230000, "")]
            )
        (offer,) = self.view(date(2027, 3, 7))["income"]["raises"]
        self.assertEqual(offer["delta"], 20000)

    def test_no_raise_for_spikes_gaps_drops_or_two_months(self):
        for amounts in [
            [300, 300, 300, 300, 300, 500],
            [300, 300, 300, 300, 500, 500],
            [300, 300, 300, 200, 200, 200],
            [300, 300, 300, 500, 570, 500],
            [300, 300, 300, 301, 301, 301],
        ]:
            with self.subTest(amounts=amounts):
                self.setUp()
                self.salary([a * 100 for a in amounts])
                self.assertFalse(self.view()["income"]["raises"])
        self.setUp()
        for m in (6, 7, 8, 10, 11, 12):
            self.book(m, 300000 if m < 9 else 350000)
        self.assertFalse(self.view()["income"]["raises"])

    def test_no_extra_or_refund_in_fixed_budget(self):
        for month in range(10, 13):
            self.book(month, 10000, "Jahresbonus")
            self.book(month, 20000, "Steuererstattung", "Finanzamt")
            self.book(month, 4500, "Retoure", "Shop")
            self.book(month, 6000, "Prämie")
        self.book(12, 5000, "Geschenk", "Beispiel")
        v = self.view()
        self.assertEqual(v["suggested"]["income"], 0)
        self.assertFalse(v["income"]["sources"])
        self.assertFalse(v["series"])
        self.assertEqual(v["stats"][-1]["excluded"], 24500)
        self.assertEqual(v["stats"][-1]["special"], 16000)
        self.assertEqual(v["stats"][-1]["other"], 5000)
        self.assertEqual(v["stats"][-1]["income"], 21000)

    def test_mixed_paycheck_and_manual_correction(self):
        for m in range(9, 12):
            self.book(m, 300000)
        key = self.book(12, 355000, "GEHALT inkl. Weihnachtsgeld")
        v = self.view()
        self.assertEqual(v["stats"][-1]["special"], 55000)
        self.assertEqual(v["stats"][-1]["regular"], 300000)
        self.assertEqual(v["stats"][-1]["income"], 355000)
        self.assertEqual(v["income"]["monthly"], 300000)
        self.assertNotIn("incomeExtra", self.data["entries"][key])
        ledger.edit(self.data, key, dict(incomeKind="salary", incomeExtra=50000))
        v = self.view()
        self.assertEqual(v["stats"][-1]["regular"], 305000)
        self.assertEqual(v["stats"][-1]["special"], 50000)
        self.assertEqual(self.data["entries"][key]["cents"], 355000)
        ledger.edit(self.data, key, dict(incomeKind=None))
        self.assertEqual(self.view()["stats"][-1]["special"], 55000)
        with self.assertRaises(ValueError):
            ledger.edit(self.data, key, dict(incomeKind="salary", incomeExtra=355000))

    def test_variation_lower_estimate_and_manual_override(self):
        self.salary([280000, 300000, 320000, 310000, 290000, 380000])
        v = self.view()
        (s,) = v["income"]["sources"]
        self.assertTrue(s["variable"])
        self.assertEqual(s["estimate"], 290000)
        self.assertEqual(s["status"], "suggested")
        self.assertFalse(v["forecast"]["events"])
        ledger.edit(self.data, s["id"], dict(period="month", expected=275000))
        v = self.view()
        self.assertEqual(v["suggested"]["income"], 275000)
        self.assertEqual(v["forecast"]["events"][0]["cents"], 275000)
        self.assertEqual(v["stats"][-1]["income"], 380000)
        ledger.edit(self.data, s["id"], dict(period="month", status="ignored"))
        self.assertEqual(self.view()["suggested"]["income"], 0)

    def test_own_accounts_and_manual_recurring_source(self):
        other = ledger.add_account(self.data, "Reserve", "reserve", 400000, "TEST2")
        for m in (10, 11, 12):
            self.book(m, 100000, account=other)
            self.book(m, 200000, peer="TEST2")
        key = self.book(12, 150000, "Sonstiges", "Zahler")
        self.assertEqual(self.view()["income"]["monthly"], 0)
        ledger.edit(self.data, key, dict(incomeKind="support", period="month"))
        v = self.view()
        self.assertEqual(v["income"]["sources"][0]["kind"], "support")
        self.assertEqual(v["stats"][-1]["income"], 150000)
        self.assertEqual(v["suggested"]["income"], 150000)
        ledger.edit(self.data, key, dict(incomeKind="bonus"))
        self.assertFalse(self.view()["forecast"]["events"])
        with self.assertRaises(ValueError):
            ledger.edit(self.data, key, dict(incomeKind="invalid"))

    def test_csv_uses_same_pipeline_without_double_counting(self):
        raw = "Buchungsdatum;Auftraggeber / Begünstigter;Verwendungszweck;Betrag (EUR)\n"
        for m in (10, 11, 12):
            raw += f"03.{m}.2026;Wohnung;Kaltmiete;600,00\n"
            raw += f"05.{m}.2026;Arbeitgeber;LOHN / GEHALT;3000,00\n"
        raw += "13.12.2026;Arbeitgeber;Bonuszahlung;400,00\n"
        p = dkb_csv.Preview(self.data, raw.encode(), self.key, NOW)
        self.data = p.confirm({"mode": "keep"})
        v = self.view()
        self.assertEqual({s["kind"] for s in v["income"]["sources"]}, {"rent", "salary"})
        self.assertEqual(v["income"]["monthly"], 360000)
        self.assertEqual(v["stats"][-1]["income"], 400000)
        self.assertEqual(dkb_csv.Preview(self.data, raw.encode(), self.key, NOW).summary()["added"], 0)
        self.assertEqual(self.view()["stats"][-1]["income"], 400000)
