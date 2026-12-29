"""Plan/actual reporting for fictional households and saved monthly drafts."""

import sys
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import ledger
import planning

TODAY = date(2026, 12, 27)


class BudgetHistoryTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.main = ledger.add_account(self.data, "Giro", "budget", 300000)
        self.other = ledger.add_account(self.data, "Tagesgeld", "reserve", 100000)

    def plan(self, month, limits, fixed=0):
        ledger.change(self.data, "budget", dict(
            month=month, income=300000, fixed=fixed, housing=0, limits=limits,
        ), TODAY)

    def book(self, day, cents, name, category, period=None, account=None):
        ledger.ingest(self.data, account or self.main, 300000, [(day, name, "", cents, "")])
        key = next(reversed(self.data["entries"]))
        fields = dict(category=category)
        if period:
            fields["period"] = period
        ledger.edit(self.data, key, fields)
        return key

    def view(self, offset=0, when=TODAY):
        return ledger.overview(self.data, when, budget_offset=offset)

    def test_two_car_insurances_are_only_in_the_due_period(self):
        self.plan("2026-11", {"Mobilität": 20000})
        self.book("2025-12-29", -45000, "Kfz A", "Mobilität", "year")
        self.book("2026-09-10", -35000, "Kfz B", "Mobilität", "quarter")
        self.book("2026-12-10", -35000, "Kfz B", "Mobilität")
        self.book("2026-12-11", -22000, "Werkstatt", "Mobilität")
        draft = self.view()
        self.assertFalse(draft["planSaved"])
        self.assertEqual(draft["planSource"], "2026-11")
        self.assertEqual(draft["budgetLimits"], {"Mobilität": 100000})
        self.assertEqual([x["booked"] for x in draft["periodCosts"]], [True, False])
        self.assertNotIn("2026-12", self.data["budgets"])
        self.plan("2026-12", draft["plan"]["limits"])
        current = self.view()["budgetHistory"][-1]
        self.assertEqual(current["plan"]["Mobilität"], 100000)
        self.assertEqual(current["spent"]["Mobilität"], 57000)
        self.book("2026-12-29", -45000, "Kfz A", "Mobilität")
        paid = self.view(when=date(2026, 12, 30))["budgetHistory"][-1]
        self.assertEqual(paid["plan"], current["plan"])
        self.assertEqual(paid["spent"]["Mobilität"], 102000)
        self.assertEqual(len(paid["bookings"]["Mobilität"]), 3)
        self.assertEqual(len(paid["costs"]), 2)
        january = self.view(when=date(2027, 1, 2))
        self.assertFalse(january["planSaved"])
        self.assertEqual(january["budgetLimits"], {"Mobilität": 20000})
        self.assertFalse(january["periodCosts"])
        self.assertEqual(january["budgetHistory"][-2], dict(paid, offset=-1, through="2026-12-31"))
        self.plan("2027-01", {"Mobilität": 24000})
        self.assertEqual(self.view(when=date(2027, 1, 2))["budgetHistory"][-2]["plan"], paid["plan"])
        self.assertEqual(self.view(when=date(2027, 3, 5))["budgetLimits"], {"Mobilität": 59000})

    def test_saved_months_and_unbudgeted_spending_are_distinct_from_missing_plans(self):
        for month in (9, 10, 11, 12):
            self.book(f"2026-{month:02}-05", -2150, f"Kino {month}", "Freizeit")
        self.plan("2026-10", {planning.DAILY: 5000})
        self.plan("2026-12", {"Freizeit": 0})
        self.book("2026-12-06", -600, "Parkhaus", "Mobilität")
        self.book("2026-12-07", 100, "Gutschrift", "Freizeit")
        self.book("2026-12-08", -2000, "Übertrag", "Umbuchung")
        self.book("2026-12-09", -800, "Ausflug", "Freizeit", account=self.other)
        self.book("2026-12-30", -5000, "Später", "Freizeit")
        before = deepcopy(self.data)
        history = self.view()["budgetHistory"]
        self.assertEqual(len(history), 12)
        sep, oct_, nov, dec = history[-4:]
        self.assertIsNone(sep["plan"])
        self.assertEqual(oct_["spent"], {planning.DAILY: 2150})
        self.assertIsNone(nov["plan"])
        self.assertEqual(nov["spent"], {planning.DAILY: 2150})
        self.assertEqual(dec["spent"], {"Freizeit": 2150, "Sonstiges": 600})
        self.assertEqual(dec["plan"], {"Freizeit": 0, "housing": 0, "fixed": 0})
        self.assertFalse(history[0]["hasData"])
        self.assertEqual(self.view(-2)["budgetHistory"][-1], oct_)
        self.assertEqual(self.view(1)["budgetHistory"], history)
        self.assertEqual(self.data, before)

    def test_automatic_recurring_cost_changes_bucket_with_its_month(self):
        self.plan("2026-11", {}, fixed=3500)
        self.plan("2026-12", {"Mobilität": 20000}, fixed=3500)
        self.book("2026-11-03", -3500, "Bus", "Mobilität", "month")
        self.book("2026-12-03", -3500, "Bus", "Mobilität")
        view = self.view()
        nov, dec = view["budgetHistory"][-2:]
        self.assertEqual(nov["spent"], {"fixed": 3500})
        self.assertEqual(nov["plan"], self.view(-1)["budgetFixed"])
        self.assertEqual(dec["spent"], {"Mobilität": 3500})
        self.assertEqual(dec["plan"], view["budgetLimits"] | view["budgetFixed"])
        self.assertEqual(dec["plan"]["Mobilität"], 23500)
        self.assertEqual(view["series"][0]["budgetKey"], "Mobilität")

    def test_monthly_saving_rates_and_deposits_are_separate_from_expenses(self):
        fields = dict(name="Kinder", kind="plan", rate=5000, account=self.other, match="Kinder")
        ledger.change(self.data, "goal", fields, date(2026, 11, 1))
        self.plan("2026-11", {})
        self.plan("2026-12", {})
        key = next(iter(self.data["goals"]))
        ledger.change(self.data, "goal", dict(fields, id=key, rate=8000), TODAY)
        self.book("2026-11-12", -5000, "Kinder", "Umbuchung")
        self.book("2026-12-12", -7000, "Kinder", "Umbuchung")
        ledger.change(self.data, "movement", dict(goal=key, date="2026-12-13", cents=-600), TODAY)
        nov, dec = self.view()["budgetHistory"][-2:]
        self.assertEqual(nov["savingPlan"], {"plan": 5000})
        self.assertEqual(dec["savingPlan"], {"plan": 8000})
        self.assertEqual(nov["saved"], {"plan": 5000})
        self.assertEqual(dec["saved"], {"plan": 7000})
        self.assertFalse(dec["spent"])
        self.assertFalse(dec["bookings"])

    def test_payday_month_and_annual_bills_are_not_counted_twice(self):
        for month, day in ((9, 28), (10, 28), (11, 27), (12, 22)):
            ledger.ingest(self.data, self.main, 300000, [(f"2026-{month:02}-{day}", "Studio", "Gehalt", 300000, "")])
        self.plan("2026-12", {"Mobilität": 10000})
        self.plan("2027-01", {"Mobilität": 20000})
        self.book("2026-12-21", -3100, "Tankstelle", "Mobilität")
        self.book("2026-12-22", -40000, "Kfz", "Mobilität", "year")
        history = self.view()["budgetHistory"]
        self.assertTrue(all(a["end"] < b["start"] for a, b in zip(history, history[1:])))
        dec, jan = history[-2:]
        self.assertEqual((dec["month"], jan["month"]), ("2026-12", "2027-01"))
        self.assertEqual(dec["spent"], {"Mobilität": 3100})
        self.assertEqual(jan["spent"], {"Mobilität": 40000})
        self.assertEqual(jan["plan"]["Mobilität"], 60000)

    def test_prorated_period_needs_both_months_for_a_plan(self):
        for month in (10, 11, 12):
            for day, employer in ((10, "Werkstatt"), (27, "Studio")):
                ledger.ingest(self.data, self.main, 300000, [(f"2026-{month}-{day}", employer, "Gehalt", 100000, "")])
        self.data["paydayChoice"] = "next"
        self.plan("2026-12", {"Kino": 31000}, fixed=3101)
        self.assertIsNone(self.view()["budgetHistory"][-1]["plan"])
        self.plan("2027-01", {"Kino": 62000}, fixed=6202)
        latest = self.view()["budgetHistory"][-1]
        self.assertTrue(latest["prorated"])
        self.assertEqual(latest["plan"]["Kino"], 5000 + 18000)
        self.assertEqual(latest["plan"]["fixed"], 3101 - 3101 * 26 // 31 + 6202 * 9 // 31)
