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

    def test_opening_balance_before_payday_uses_all_household_accounts_only(self):
        joint = ledger.add_account(self.data, "Gemeinsam", "budget", 5000)
        for month, day in ((9, 28), (10, 28), (11, 27), (12, 22)):
            ledger.ingest(self.data, self.main, 300000, [(f"2026-{month:02}-{day}", "Studio", "Gehalt", 300000, "")])
        self.book("2026-12-22", -12000, "Tagesgeld", "Umbuchung")
        self.book("2026-12-23", -7000, "Einkauf", "Alltag")
        ledger.change(self.data, "debt", dict(kind="card", name="Karte", opening=0, start="2026-12-01",
                                              day=30, account=self.main), TODAY)
        ledger.change(self.data, "card-purchase", dict(id=next(iter(self.data["debts"])), date="2026-12-24",
                                                       name="Bus", category="Mobilität", amount=2000), TODAY)
        self.book("2026-12-28", -1400, "Zukunft", "Freizeit")
        self.book("2026-12-25", -1000, "Rücklage", "Freizeit", account=self.other)
        self.data["accounts"][self.main]["balanceChanges"] = {"2026-12-20": 500, "2026-12-26": 800}
        ledger.manual_balance(self.data, self.main, 251800, TODAY)
        # An undated balance on the second account cannot establish a household total.
        self.assertIsNone(self.view()["budgetOpening"])
        ledger.manual_balance(self.data, joint, 5000, TODAY)
        self.assertEqual(self.view()["budgetOpening"], dict(start="2026-12-22", balance=-25000, estimated=True))
        future = self.view(1)
        self.assertIsNone(future["budgetOpening"])
        self.assertEqual(future["activeOpening"]["balance"], -25000)
        self.data["forecastHistory"] = {"2026-12-21": {"balances": {self.main: -20000, joint: 6000}}}
        measured = self.view()
        self.assertEqual(measured["budgetOpening"], dict(start="2026-12-22", balance=-14000, estimated=False))
        self.assertEqual(measured["balance"], 256800)
        self.assertEqual(measured["forecast"]["points"][0]["balance"], future["forecast"]["points"][0]["balance"])

    def test_assigned_monthly_rates_across_an_early_payday(self):
        for month, day in ((8, 28), (9, 28), (10, 28), (11, 27), (12, 23)):
            ledger.ingest(self.data, self.main, 300000, [(f"2026-{month:02}-{day}", "Studio", "Gehalt", 300000, "")])
        self.data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
        self.book("2026-11-25", -999, "Auto-Abo", "Mobilität", "month")
        self.book("2026-12-28", -999, "Auto-Abo", "Mobilität")
        self.book("2026-12-03", -36291, "Leasing", "Mobilität", "month")
        self.book("2026-12-14", -8200, "Ladestrom", "Mobilität", "month")
        self.book("2026-10-01", -33671, "Versicherung", "Mobilität", "quarter")
        self.book("2026-01-02", -46942, "Versicherung", "Mobilität", "year")
        for month in ("2026-12", "2027-01"):
            self.plan(month, {"Mobilität": 45490})
        before = deepcopy(self.data)
        day = date(2026, 12, 29)
        view = self.view(when=day)
        period = view["budgetPeriod"]
        self.assertEqual((period["start"], period["end"]), ("2026-12-23", "2027-01-27"))
        self.assertEqual(view["budgetLimits"], {"Mobilität": 127102})
        self.assertEqual(view["spending"], {"Mobilität": 999})
        self.assertEqual(view["allowance"]["pending"], 126103)
        self.assertEqual(view["allowance"]["usable"], 0)
        self.assertEqual(view["remainder"]["available"], {"Mobilität": 0})
        self.assertEqual(view["forecast"]["budgetPlans"][0]["amount"], 0)
        self.assertEqual(view["activeBillTotal"], 80613 + 999)
        previous, current = view["budgetHistory"][-2:]
        self.assertEqual(previous["plan"]["Mobilität"], 45490 - 999)
        self.assertEqual(current["plan"]["Mobilität"], 127102)
        self.assertEqual([(i["date"], i["booked"]) for i in current["costs"] if i["amount"] == 999],
                         [("2026-12-28", True), ("2027-01-25", False)])
        self.assertEqual(self.view(-1, day)["budgetLimits"]["Mobilität"], 45490 - 999)
        self.assertEqual(self.view(1, day)["budgetLimits"]["Mobilität"], 45490)
        self.assertEqual(self.data, before)

        # A late posting replaces the scheduled debit. An extra amount for
        # purchases survives the replacement and remains available just once.
        self.plan("2027-01", {"Mobilität": 50490})
        self.book("2027-01-26", -999, "Auto-Abo", "Mobilität")
        paid = self.view(when=date(2027, 1, 26))
        self.assertEqual(paid["budgetLimits"]["Mobilität"], 132102)
        self.assertEqual(paid["spending"]["Mobilität"], 1998)
        self.assertEqual(paid["allowance"]["pending"], 125104)
        self.assertEqual(paid["allowance"]["usable"], 5000)
        self.assertEqual(paid["forecast"]["budgetPlans"][0]["amount"], 5000)
        self.assertEqual(paid["remainder"]["available"], {"Mobilität": 5000})

    def test_savings_follow_salary_period_and_one_rate_across_new_year(self):
        for month, day in ((8, 28), (9, 28), (10, 28), (11, 27), (12, 23)):
            ledger.ingest(self.data, self.main, 300000, [(f"2026-{month:02}-{day}", "Studio", "Gehalt", 300000, "")])
        self.book("2026-11-25", -999, "Auto-Abo", "Mobilität", "month")
        self.book("2026-12-26", -999, "Auto-Abo", "Mobilität")
        self.data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
        self.plan("2026-12", {"Mobilität": 999}, fixed=20000)
        self.plan("2027-01", {"Mobilität": 999}, fixed=243002)
        self.data["forecastHistory"] = {"2026-12-22": {"balances": {self.main: -25000}}}
        planning.save_goal(self.data, dict(name="Armaturen", kind="goal", target=120000,
                                           day=27, due="2027-03-31"), TODAY)
        first = self.view()
        self.assertEqual(first["savingsPeriods"]["current"], dict(
            start="2026-12-23", end="2027-01-27", income=300000, expenses=245000, deficit=25000, available=30000))
        self.assertEqual(first["savingsBudget"], dict(current=30000, next=55999))
        self.assertEqual(first["goals"][0]["monthly"], 40000)
        self.assertEqual(first["goals"][0]["paid"], 30000)
        self.assertEqual(first["goals"][0]["nextRate"], 45000)
        self.assertEqual(first["forecast"]["points"][5]["reserved"], 30000)
        for offset in (-1, 0, 1):
            after = self.view(offset, date(2027, 1, 1))
            self.assertEqual(after["savingsPeriods"], first["savingsPeriods"])
            self.assertEqual(after["movements"], first["movements"])
            self.assertEqual(after["goals"], first["goals"])
        ledger.ingest(self.data, self.main, 300000, [("2027-01-28", "Studio", "Gehalt", 300000, "")])
        following = self.view(when=date(2027, 1, 28))
        self.assertEqual(following["goals"][0]["saved"], 30000)
        self.assertEqual(following["goals"][0]["virtualPending"], 45000)
        self.assertEqual(following["goals"][0]["paid"], 0)
        self.assertEqual(following["savingsBudget"]["current"], 55999)

    def test_virtual_savings_payment_day_and_edit_stay_in_salary_period(self):
        for month, day in ((9, 28), (10, 28), (11, 27), (12, 23)):
            ledger.ingest(self.data, self.main, 300000, [(f"2026-{month:02}-{day}", "Studio", "Gehalt", 300000, "")])
        self.plan("2027-01", {}, fixed=290000)
        goal = dict(name="Rad", kind="plan", rate=15000, day=1)
        planning.save_goal(self.data, goal, TODAY)
        key = next(iter(self.data["goals"]))
        first = self.view()
        self.assertEqual(first["goals"][0]["virtualPending"], 10000)
        self.assertEqual(first["goals"][0]["virtualDate"], "2027-01-01")
        self.assertEqual(first["forecast"]["points"][5]["reserved"], 10000)
        edit_day = date(2027, 1, 15)
        planning.save_goal(self.data, dict(goal, id=key, rate=8000), edit_day)
        self.assertEqual(self.view(when=edit_day)["goals"][0]["saved"], 8000)
        ledger.ingest(self.data, self.main, 300000, [("2027-01-28", "Studio", "Gehalt", 300000, "")])
        planning.save_goal(self.data, dict(goal, id=key, rate=5000), date(2027, 1, 28))
        following = self.view(when=date(2027, 2, 1))
        self.assertEqual([(m["date"], m["cents"]) for m in following["movements"]],
                         [("2027-02-01", 5000), ("2027-01-01", 8000)])

    def test_short_pay_periods_prorate_only_the_discretionary_part(self):
        for month in (10, 11, 12):
            for day, employer in ((10, "Werkstatt"), (27, "Studio")):
                ledger.ingest(self.data, self.main, 300000, [(f"2026-{month}-{day}", employer, "Gehalt", 100000, "")])
        self.data["paydayChoice"] = "next"
        self.data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
        self.book("2026-12-10", -999, "Ticket", "Mobilität", "month")
        self.book("2026-12-09", -8000, "Verein", "Sport", "month")
        for month in ("2026-12", "2027-01"):
            self.plan(month, {"Mobilität": 31999}, fixed=8000)
        current, following = self.view(), self.view(1)
        self.assertEqual(current["budgetPeriod"]["end"], "2027-01-09")
        self.assertEqual(current["budgetLimits"]["Mobilität"], 14000)
        self.assertEqual(current["budgetFixed"]["fixed"], 8000)
        self.assertEqual(following["budgetLimits"]["Mobilität"], 17000 + 999)
        self.assertEqual(following["budgetFixed"]["fixed"], 0)
        self.assertEqual(current["budgetHistory"][-1]["plan"], current["budgetLimits"] | current["budgetFixed"])
        self.assertEqual(current["forecast"]["budgetPlans"][1]["amount"], 17000)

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

    def test_explicit_zero_override_only_applies_to_the_saved_month(self):
        self.book("2026-12-03", -3500, "Bus", "Mobilität", "month")
        self.data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
        self.data["budgets"]["2026-11"] = dict(income=300000, housing=0, fixed=0, limits={"Mobilität": 0})
        self.assertEqual(self.view()["zeroLimits"], [])
        self.plan("2026-12", {"Mobilität": 0, "Sport": 7000})
        self.assertEqual(self.view()["zeroLimits"], ["Mobilität"])
        self.assertEqual(self.view()["budgetHistory"][-1]["plan"]["Mobilität"], 0)
        self.assertEqual(self.view(-1)["zeroLimits"], [])
        self.assertEqual(self.view(1)["zeroLimits"], [])
        self.plan("2026-12", {"Mobilität": 3500})
        self.assertEqual(self.view()["zeroLimits"], [])
        self.assertEqual(self.view()["budgetLimits"], {"Mobilität": 3500})

    def test_editing_total_does_not_repeat_the_bills_or_manual_top_up(self):
        self.book("2026-12-04", -5800, "Monatskarte", "Mobilität", "month")
        self.book("2025-12-29", -35000, "Fahrzeug A", "Mobilität", "year")
        self.book("2026-09-30", -45000, "Fahrzeug B", "Mobilität", "quarter")
        self.data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
        params = dict(month="2026-12", income=300000, fixed=0, housing=0,
                      limits={"Mobilität": 10345, "Sport": 7000}, regularLimits={"Mobilität": 5800})
        for _ in range(2):
            ledger.change(self.data, "budget", params, TODAY)
            current = self.view()
            self.assertEqual(current["budgetLimits"]["Mobilität"], 90345)
            self.assertEqual(current["budgetHistory"][-1]["plan"]["Mobilität"], 90345)
            self.assertEqual(current["savingsBudget"]["current"], 300000 - 90345 - 7000)
            self.assertEqual(self.view(1)["budgetLimits"], {"Mobilität": 5800, "Sport": 7000})
            self.assertNotIn("2027-01", self.data["budgets"])
        self.plan("2027-01", {"Mobilität": 14000})
        self.assertEqual(self.view(1)["budgetLimits"]["Mobilität"], 14000)

    def test_smaller_total_keeps_payments_in_cash_forecast_and_actuals(self):
        self.book("2025-12-29", -35000, "Fahrzeug A", "Mobilität", "year")
        self.book("2026-09-30", -45000, "Fahrzeug B", "Mobilität", "quarter")
        params = dict(month="2026-12", income=300000, fixed=0, housing=0, limits={"Mobilität": 0})
        ledger.change(self.data, "budget", dict(params, billCaps={"Mobilität": 60000}), TODAY)
        current = self.view()
        self.assertEqual(current["budgetLimits"]["Mobilität"], 60000)
        self.assertEqual(current["activeBillTotal"], 60000)
        self.assertEqual(current["allowance"]["pending"], 80000)
        self.assertEqual([x["planned"] for x in current["periodCosts"]], [35000, 25000])
        self.assertEqual(current["forecast"]["points"][3]["balance"], 220000)
        self.book("2026-12-29", -35000, "Fahrzeug A", "Mobilität")
        self.book("2026-12-30", -45000, "Fahrzeug B", "Mobilität")
        paid = self.view(when=date(2026, 12, 31))
        latest = paid["budgetHistory"][-1]
        self.assertEqual(latest["plan"]["Mobilität"], 60000)
        self.assertEqual(latest["spent"]["Mobilität"], 80000)
        self.assertEqual(paid["allowance"]["left"], -20000)
        self.assertEqual(self.view(1)["budgetLimits"]["Mobilität"], 0)
        ledger.change(self.data, "budget", params, date(2026, 12, 31))
        self.assertEqual(self.view(when=date(2026, 12, 31))["budgetLimits"]["Mobilität"], 80000)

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
