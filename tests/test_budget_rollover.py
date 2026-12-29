"""Automatic monthly plans for fictional households."""

import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import budget_update
import ledger
from vault import Vault


DAY = date(2026, 12, 27)


class BudgetRolloverTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(ledger.empty(), budgetUpdate={})
        self.account = ledger.add_account(self.data, "Giro", "budget", 300000)

    def plan(self, month, amount=20000):
        ledger.change(self.data, "budget", dict(
            month=month, income=300000, fixed=0, housing=0, limits={"Mobilität": amount, "Sport": 7000},
        ), DAY)

    def book(self, day, name, amount, purpose="", period=None):
        ledger.ingest(self.data, self.account, 300000, [(day, name, purpose, amount, "")])
        if period:
            ledger.edit(self.data, next(reversed(self.data["entries"])), dict(category="Mobilität", period=period))

    def test_only_started_months_after_initial_setup(self):
        self.assertIs(budget_update.rollover(self.data, DAY), self.data)
        self.plan("2027-02", 12300)
        self.assertIs(budget_update.rollover(self.data, DAY), self.data)
        self.plan("2026-09")
        original = deepcopy(self.data)
        # Looking at a future page must not save that proposal or fill old gaps.
        future = ledger.overview(self.data, DAY, budget_offset=1)
        rolled = budget_update.rollover(self.data, DAY, future)
        self.assertEqual(self.data, original)
        self.assertEqual(rolled["budgets"].keys() - self.data["budgets"].keys(), {"2026-12"})
        self.assertIs(budget_update.rollover(rolled, DAY), rolled)
        self.assertEqual(rolled["automaticBudgets"], {"2026-12": "2026-09"})
        # An unopened January is caught up, and the explicit February plan wins.
        later = budget_update.rollover(rolled, date(2027, 3, 5))
        self.assertEqual(later["budgets"]["2027-01"]["limits"]["Mobilität"], 20000)
        self.assertEqual(later["budgets"]["2027-02"], self.data["budgets"]["2027-02"])
        self.assertEqual(later["budgets"]["2027-03"]["limits"]["Mobilität"], 12300)
        self.assertNotIn("2027-02", later["automaticBudgets"])
        self.assertNotIn("2026-11", later["budgets"])
        later = budget_update.rollover(later, date(2028, 8, 15))
        self.assertIn("2027-04", later["budgets"])
        self.assertEqual(later["budgets"]["2028-08"]["limits"]["Mobilität"], 12300)

    def test_real_salary_starts_plan_once_with_rates_savings_and_bills(self):
        self.plan("2026-12", 70000)
        for day in ("2026-09-28", "2026-10-28", "2026-11-27"):
            self.book(day, "Werkstatt", 300000, "Gehalt")
        self.book("2026-01-03", "Versicherung A", -35000, period="year")
        self.book("2026-10-04", "Versicherung B", -45000, period="quarter")
        self.book("2026-12-10", "Fahrkarte", -5800, period="month")
        self.data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
        ledger.change(self.data, "goal", dict(name="Sparrate", kind="plan", rate=5500, account="external"), DAY)
        self.data = budget_update.rollover(self.data, date(2026, 12, 31))
        self.assertNotIn("2027-01", self.data["budgets"])
        self.book("2026-12-22", "Werkstatt", 300000, "Gehalt")
        self.data = budget_update.rollover(self.data, DAY)
        view = ledger.overview(self.data, DAY)
        self.assertEqual(view["budgetPeriod"]["month"], "2027-01")
        self.assertTrue(view["planSaved"])
        self.assertEqual(view["plan"]["limits"]["Mobilität"], 5800)
        self.assertEqual(view["budgetLimits"]["Mobilität"], 85800)
        history = view["budgetHistory"][-1]
        self.assertEqual(history["plan"]["Mobilität"], 85800)
        self.assertEqual(history["savingPlan"], {"plan": 5500})
        self.assertTrue(history["automatic"])
        self.assertEqual(self.data["budgets"]["2026-12"]["limits"]["Mobilität"], 70000)
        self.assertNotIn("2027-02", self.data["budgets"])
        self.plan("2027-01", 10000)
        self.assertIs(budget_update.rollover(self.data, date(2027, 1, 1)), self.data)
        manual = ledger.overview(self.data, date(2027, 1, 1))
        self.assertEqual(manual["budgetLimits"]["Mobilität"], 90000)
        self.assertFalse(manual["automaticFrom"])
        self.assertFalse(manual["budgetHistory"][-1]["automatic"])

    def test_split_period_uses_both_months_without_touching_existing_plan(self):
        self.plan("2026-12", 31000)
        for month in (10, 11, 12):
            for day, name in ((10, "Werkstatt"), (27, "Studio")):
                self.book(f"2026-{month}-{day}", name, 100000, "Gehalt")
        self.data["paydayChoice"] = "next"
        rolled = budget_update.rollover(self.data, DAY)
        history = ledger.overview(rolled, DAY)["budgetHistory"][-1]
        self.assertTrue(history["prorated"])
        self.assertEqual(history["plan"]["Mobilität"], 5000 + 9000)
        self.assertEqual(rolled["automaticBudgets"], {"2027-01": "2026-12"})
        self.assertNotIn("2027-02", rolled["budgets"])

    def test_open_insurances_stay_in_original_plan_and_reduce_cash_once(self):
        self.plan("2026-12", 20000)
        self.book("2026-01-01", "Fahrzeug A", -35000, period="year")
        self.book("2026-10-02", "Fahrzeug B", -45000, period="quarter")
        self.data = budget_update.rollover(self.data, date(2027, 1, 15))
        january = ledger.overview(self.data, date(2027, 1, 15))
        self.assertEqual(january["budgetLimits"]["Mobilität"], 100000)
        self.assertEqual(january["allowance"]["pending"], 80000)
        self.assertEqual([x["date"] for x in january["periodCosts"]], ["2027-01-01", "2027-01-02"])

        day = date(2027, 2, 1)
        self.data["accounts"][self.account]["balance"] = 100000
        self.data = budget_update.rollover(self.data, day)
        for choice in ("auto", "month"):
            self.data["paydayChoice"] = choice
            view = ledger.overview(self.data, day)
            self.assertEqual(view["budgetLimits"]["Mobilität"], 20000)
            self.assertFalse(view["periodCosts"])
            self.assertEqual(view["activeBillTotal"], 0)
            old, new = view["budgetHistory"][-2:]
            self.assertEqual(old["plan"]["Mobilität"], 100000)
            self.assertEqual(old["costs"], january["periodCosts"])
            self.assertEqual(new["plan"]["Mobilität"], 20000)
            self.assertEqual(view["allowance"]["usable"], 100000 - 80000)
            self.assertNotIn("pending", view["allowance"])
            # The overdue January bills still reduce cash, but are not part
            # of the February plan a second time.
            self.assertEqual(view["savingsBudget"]["current"], 300000 - 20000 - 7000)
            forecast = view["forecast"]
            first = forecast["points"][0]
            self.assertEqual(first["balance"], 100000 - 80000 + first["variable"])
            self.assertEqual(first["budgetLeft"], 20000 + 7000 + first["variable"])
            self.assertEqual(ledger.overview(self.data, day, budget_offset=-1)["forecast"], forecast)
            april = ledger.overview(self.data, day, budget_offset=2)
            self.assertEqual(april["budgetLimits"]["Mobilität"], 20000 + 45000)

    def test_late_debit_across_payday_keeps_due_plan_and_actual_booking_date(self):
        self.plan("2026-12", 20000)
        for day in ("2026-09-28", "2026-10-28", "2026-11-27", "2026-12-28"):
            self.book(day, "Werkstatt", 300000, "Gehalt")
        self.book("2026-07-26", "Fahrzeug A", -35000, period="half")
        self.book("2026-07-28", "Fahrzeug B", -45000, period="half")
        self.data = budget_update.rollover(self.data, date(2027, 1, 25))
        self.book("2027-01-28", "Werkstatt", 300000, "Gehalt")
        day = date(2027, 1, 29)
        self.data = budget_update.rollover(self.data, day)
        view = ledger.overview(self.data, day)
        self.assertEqual(view["budgetPeriod"]["start"], "2027-01-28")
        self.assertEqual(view["budgetLimits"]["Mobilität"], 20000 + 45000)
        self.assertEqual(view["allowance"]["pending"], 45000)
        self.assertEqual(view["payday"]["total"], 300000 - 80000)
        self.assertEqual(view["budgetHistory"][-2]["plan"]["Mobilität"], 20000 + 35000)

        self.book("2027-01-29", "Fahrzeug A", -35000)
        ledger.edit(self.data, next(reversed(self.data["entries"])), dict(category="Mobilität"))
        self.data["accounts"][self.account]["balance"] -= 35000
        paid = ledger.overview(self.data, day)
        self.assertEqual(paid["payday"]["total"], view["payday"]["total"])
        self.assertEqual(paid["budgetLimits"], view["budgetLimits"])
        before, after = paid["budgetHistory"][-2:]
        self.assertEqual(before["plan"]["Mobilität"], 20000 + 35000)
        self.assertTrue(before["costs"][0]["booked"])
        self.assertEqual(after["spent"]["Mobilität"], 35000)
        self.assertEqual(after["plan"]["Mobilität"], 20000 + 45000)

    def test_encrypted_rollover_at_midnight_retry_and_restart(self):
        self.plan("2026-12")
        password = "Fiktiver Testhaushalt"
        with tempfile.TemporaryDirectory() as folder, patch.object(ledger, "today", return_value=DAY) as today:
            path = Path(folder) / "konto.vault"
            Vault(path).open(password, self.data)

            def open_session():
                server = app.create_app(folder, demo=False, local=True)
                client = server.test_client()
                headers = {"X-Talerhoernchen": "1"}
                response = client.post("/api/unlock", json={"password": password}, headers=headers)
                headers["X-Vault"] = response.json["token"]
                return server.extensions["active"], lambda action, **args: client.post(
                    "/api/" + action, json=args, headers=headers
                )

            session, post = open_session()
            self.assertFalse(post("state", budgetOffset=1).json["planSaved"])
            before = path.read_bytes()
            today.return_value = date(2027, 1, 1)
            with patch("os.replace", side_effect=OSError):
                session.tick()
                self.assertEqual(post("state").status_code, 503)
            self.assertEqual(before, path.read_bytes())
            self.assertNotIn("2027-01", session.vault.data["budgets"])
            self.assertTrue(post("state").json["planSaved"])
            today.return_value = date(2027, 2, 1)
            session.tick()
            self.assertIn("2027-02", session.vault.data["budgets"])
            snapshot = path.read_bytes()
            post("lock")
            session, post = open_session()
            self.assertEqual(post("state").json["automaticFrom"], "2027-01")
            self.assertEqual(snapshot, path.read_bytes())
            post("lock")
            today.return_value = date(2027, 3, 1)
            session.tick()
            self.assertEqual(snapshot, path.read_bytes())
