"""Regression cases for household estimates, scenarios and dated forecast errors."""

import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import forecasting
import ledger
import planning

NOW = date(2026, 12, 27)


class ForecastTest(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.key = ledger.add_account(self.data, "Giro", "budget", 500000)
        self.plan = dict(income=500000, housing=0, fixed=0, limits={"Lebensmittel": 31000})
        self.data["budgets"]["2026-12"] = self.plan

    def buy(self, age, amount, category="Lebensmittel", shop=None):
        day = (NOW - timedelta(days=age)).isoformat()
        name = shop or f'Laden {self.data["sequence"]}'
        fields = dict(account=self.key, date=day, name=name, category=category, cents=-amount, purpose="")
        ledger.change(self.data, "booking", fields, NOW)
        return next(reversed(self.data["entries"]))

    def view(self):
        return ledger.overview(self.data, NOW)

    def test_budget_and_estimate_reconcile_every_day_and_partial_period(self):
        self.plan["limits"] = {"Lebensmittel": 60001, "Freizeit": 10003}
        for age in range(1, 150):
            self.buy(age, 800 if age % 4 else 1300)
        self.buy(0, 13000, "Freizeit")
        view = self.view()
        f = view["forecast"]
        first = f["budgetPlans"][0]
        self.assertEqual(first["amount"], view["allowance"]["left"])
        self.assertEqual(first["groups"][0]["amount"], 0)  # Leisure is already over budget.
        self.assertEqual(f["points"][4]["budgetLeft"], 0)
        self.assertEqual(f["points"][4]["balance"], view["balance"] - first["amount"])
        budget = estimate = view["balance"]
        for point in f["points"]:
            day = date.fromisoformat(point["date"])
            period = next(p for p in f["budgetPlans"] if p["start"] <= point["date"] <= p["end"])
            offset = (day - date.fromisoformat(period["start"])).days
            self.assertEqual(-point["variable"], sum(g["daily"][offset] for g in period["groups"]))
            groups = f["model"]["estimates"][point["date"][:7]]["groups"]
            self.assertEqual(-point["estimateVariable"], sum(g["daily"][day.day - 1] for g in groups))
            fixed = sum(point.get(k, 0) for k in ("income", "fixed", "recurring", "saving"))
            budget += fixed + point["variable"]
            estimate += fixed + point["estimateVariable"]
            self.assertEqual((point["balance"], point["estimateBalance"]), (budget, estimate))

    def test_available_cash_is_distinct_from_plan_and_pending_charges_are_itemized(self):
        bill = self.buy(29, 6000, shop="Lieferdienst")
        ledger.edit(self.data, bill, dict(period="month"))
        ledger.change(self.data, "assign-category",
                      dict(category="Lebensmittel", single="", recurring="Lebensmittel"), NOW)
        self.buy(0, 8000)
        self.data["accounts"][self.key]["balance"] = 20000
        view = self.view()
        a = view["allowance"]
        self.assertEqual((a["left"], a["pending"], a["ceiling"], a["usable"]), (23000, 6000, 14000, 14000))
        self.assertEqual(a["pending"], -sum(e["cents"] for e in a["payments"]))
        self.assertEqual(a["payments"][0]["bucket"], "Lebensmittel")
        f = view["forecast"]
        self.assertEqual(f["budgetPlans"][0]["amount"], 17000)
        self.assertEqual(f["points"][4]["balance"], -3000)
        self.assertEqual(f["points"][4]["budgetLeft"], 0)

    def test_no_saved_plan_uses_estimate_and_records_no_budget_measurement(self):
        self.data["budgets"].clear()
        self.buy(1, 2000)
        ledger.manual_balance(self.data, self.key, 40000, NOW)
        view = self.view()
        self.assertFalse(view["forecast"]["budgetPlans"])
        for p in view["forecast"]["points"]:
            self.assertEqual(p["balance"], p["estimateBalance"])
        tracked = forecasting.track(self.data, view, NOW)
        self.assertFalse(tracked["forecastHistory"][NOW.isoformat()]["planPredictions"])

    def test_weighted_windows_complete_days_and_no_double_count(self):
        for age in range(1, 91):
            self.buy(age, 3000 if age <= 7 else 2000 if age <= 30 else 1000)
        self.buy(91, 5000)
        self.buy(0, 4000)
        f = self.view()["forecast"]
        model = f["model"]
        profile, = model["profiles"]
        self.assertEqual(profile["rates"], [1411, 2233, 3000])
        daily = .5 * 127000 / 90 + .3 * 67000 / 30 + .2 * 3000
        group, = model["estimates"]["2026-12"]["groups"]
        self.assertEqual(group["weight"], 70)
        self.assertEqual(group["observed"], round(daily * 31))
        self.assertEqual(group["expected"], round(.7 * group["observed"] + .3 * 31000))
        self.assertGreater(f["pace"], 1000)  # Persistent overspending is not capped.
        self.assertEqual(f["points"][0]["estimateBalance"], 500000 - 127000 - 9000 - f["pace"])
        self.assertEqual(f["points"][0]["estimateLeft"], f["budgetLeft"] - f["pace"])
        self.assertEqual(f["points"][0]["balance"], 500000 - 127000 - 9000)
        self.assertEqual(f["points"][0]["budgetLeft"], f["budgetLeft"])

    def test_washing_machine_deducted_once_and_unusual_category_does_not_leak_through_draft(self):
        self.data["budgets"].clear()
        for age in range(1, 91):
            self.buy(age, 4000)
        baseline = self.view()["forecast"]
        self.assertEqual(baseline["pace"], 4000)
        large = self.buy(1, 70000)
        after = self.view()["forecast"]
        self.assertEqual(after["pace"], baseline["pace"])
        self.assertEqual(after["model"]["excluded"][0]["id"], large)
        for before, point in zip(baseline["points"], after["points"]):
            for key in ("balance", "frugal", "highSpending"):
                self.assertEqual(point[key], before[key] - 70000)
        self.buy(1, 70000, "Einkäufe")
        self.buy(3, 10000, "Möbel")
        f = self.view()["forecast"]
        self.assertEqual(f["pace"], 4000)
        self.assertCountEqual([e["reason"] for e in f["model"]["excluded"]], ["outlier", "outlier", "rare"])

    def test_manual_exception_reversible_and_all_parts_affect_budget(self):
        k = self.buy(1, 12000)
        ledger.change(self.data, "split", dict(id=k, parts=[
            dict(category="Lebensmittel", amount=4000), dict(category="Drogerie", amount=8000),
        ]), NOW)
        before = self.view()
        ledger.change(self.data, "edit", dict(id=k, oneOff=True), NOW)
        view = self.view()
        self.assertEqual(view["spending"], before["spending"])
        self.assertEqual(view["balance"], before["balance"])
        self.assertEqual(view["forecast"]["pace"], 1000)
        self.assertEqual(sum(r["amount"] for r in view["forecast"]["model"]["excluded"]), 12000)
        ledger.edit(self.data, k, dict(oneOff=False))
        self.assertEqual(self.view()["forecast"], before["forecast"])
        with self.assertRaises(ValueError):
            ledger.edit(self.data, k, dict(oneOff="false"))
        credit = self.buy(1, -1200, "Einkommen")
        with self.assertRaises(ValueError):
            ledger.edit(self.data, credit, dict(oneOff=True))

    def test_grouped_budget_and_category_methods(self):
        self.plan["limits"] = {planning.FOOD: 62000, "Mobilität": 31000}
        for age in (90, 60, 30, 2):
            self.buy(age, 2100)
            self.buy(age, 900, "Drogerie")
        for age, amount in ((3, 8000), (13, 7500), (23, 10000)):
            self.buy(age, amount, "Mobilität", "Aral")
        model = self.view()["forecast"]["model"]
        fuel, = [p for p in model["profiles"] if p["method"] == "fuel"]
        self.assertEqual((fuel["interval"], fuel["daily"]), (10, 800))
        store, = [p for p in model["profiles"] if p["category"] == "Drogerie"]
        self.assertEqual((store["method"], store["daily"]), ("long", 40))
        groups = model["estimates"]["2026-12"]["groups"]
        self.assertEqual(len(groups), 2)
        self.assertEqual(len(groups[0]["indices"]), 2)
        self.assertEqual(groups[0]["planned"], 62000)

    def test_short_history_future_limits_and_recurring_costs(self):
        self.plan["limits"] = {"Lebensmittel": 34100}
        self.data["budgets"]["2027-01"] = dict(self.plan, limits={"Lebensmittel": 65100})
        key = self.buy(29, 3100, shop="Lieferdienst")
        ledger.edit(self.data, key, dict(period="month"))
        ledger.change(self.data, "assign-category",
                      dict(category="Lebensmittel", single="", recurring="Lebensmittel"), NOW)
        self.buy(1, 3000)
        f = self.view()["forecast"]
        self.assertEqual(f["events"][0]["kind"], "recurring")
        december, = f["model"]["estimates"]["2026-12"]["groups"]
        january, = f["model"]["estimates"]["2027-01"]["groups"]
        self.assertEqual((december["planned"], january["planned"]), (31000, 62000))
        self.assertLess(december["weight"], 30)
        self.assertEqual(sum(p["variable"] for p in f["points"][5:36]), -january["expected"])
        self.assertEqual(sum(p.get("recurring", 0) for p in f["points"][5:36]), -3100)
        self.assertEqual(ledger.overview(self.data, NOW, budget_offset=1)["forecast"], f)

    def test_future_limit_reclassifies_the_payment_without_a_second_debit(self):
        key = self.buy(24, 8200, category="Mobilität", shop="Auto-Abo")
        ledger.edit(self.data, key, dict(period="month"))
        self.data["budgets"]["2027-01"] = dict(self.plan, limits={"Mobilität": 10000})
        self.data["budgets"]["2027-02"] = self.plan
        before = deepcopy(self.data)
        forecast = self.view()["forecast"]
        january = ledger.overview(self.data, NOW, budget_offset=1)
        self.assertEqual(january["forecast"], forecast)
        self.assertEqual(january["allowance"]["pending"], 8200)
        self.assertEqual(january["allowance"]["left"], 18200)
        self.assertEqual(january["allowance"]["payments"], forecast["events"][:1])
        self.assertEqual(forecast["events"][0]["bucket"], "Mobilität")
        self.assertEqual(forecast["events"][1]["kind"], "fixed")
        points = {p["date"]: p for p in forecast["points"]}
        self.assertEqual(points["2027-01-03"]["recurring"], -8200)
        self.assertEqual(points["2027-01-31"]["balance"], points["2026-12-31"]["balance"] - 18200)
        self.assertEqual(points["2027-01-31"]["budgetLeft"], 0)
        self.assertEqual(points["2027-02-28"]["balance"], points["2027-01-31"]["balance"] - 31000 - 8200)
        self.assertEqual(self.data, before)

    def test_future_virtual_rate_is_separate_from_cash_and_prior_reservations(self):
        ledger.change(self.data, "goal", dict(kind="plan", name="Reserve", day=29, rate=12000), NOW)
        ledger.change(self.data, "goal", dict(kind="plan", name="Depot", account="external", day=29, rate=3000), NOW)
        view = ledger.overview(self.data, NOW, budget_offset=1)
        forecast = view["forecast"]
        goal = next(g["id"] for g in view["goals"] if g["name"] == "Reserve")
        self.assertEqual(forecast["virtualRates"][0], dict(date="2027-01-29", goal=goal, amount=12000))
        first, last = forecast["points"][4], forecast["points"][35]
        self.assertEqual(last["balance"], first["balance"] - 31000 - 3000)
        self.assertEqual(last["reserved"], first["reserved"] + 12000)
        self.assertEqual([e["name"] for e in forecast["events"] if first["date"] < e["date"] <= last["date"]], ["Depot"])

    def test_spread_uses_weekly_variation_and_never_spends_negative_amounts(self):
        for age in range(1, 91):
            self.buy(age, 1200 if (age - 1) // 7 % 2 else 800)
        f = self.view()["forecast"]
        self.assertGreater(f["model"]["deviation"], 0)
        self.assertGreater(f["points"][89]["frugal"] - f["points"][89]["estimateBalance"],
                           f["points"][6]["frugal"] - f["points"][6]["estimateBalance"])
        spent = 0
        for p in f["points"]:
            spent -= p["estimateVariable"]
            self.assertLessEqual(p["highSpending"], p["estimateBalance"])
            self.assertLessEqual(p["estimateBalance"], p["frugal"])
            self.assertLessEqual(p["frugal"] - p["estimateBalance"], spent)

    def test_empty_history_budget_only(self):
        f = self.view()["forecast"]
        self.assertEqual(f["pace"], 1000)
        self.assertIsNone(f["model"]["deviation"])
        self.assertEqual(f["points"][0]["highSpending"], 498800)
        self.assertEqual(f["points"][0]["frugal"], 499200)


class AccuracyTest(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.key = ledger.add_account(self.data, "Giro", "budget", 100000)

    def observe(self, offset, amount, effective=None):
        current = NOW + timedelta(days=offset)
        stamp = current if effective is None else NOW + timedelta(days=effective)
        ledger.manual_balance(self.data, self.key, amount, stamp)
        state = ledger.overview(self.data, current)
        before = deepcopy(self.data)
        updated = forecasting.track(self.data, state, current)
        self.assertEqual(before, self.data)
        self.data = updated
        return state["forecast"]["accuracy"]

    def test_planned_and_estimated_balances_are_scored_independently(self):
        self.data["budgets"]["2026-12"] = dict(income=100000, fixed=0, housing=0, limits={"Kino": 31000})
        self.observe(0, 100000)
        row = self.data["forecastHistory"][NOW.isoformat()]
        self.assertEqual(row["planPredictions"]["7"], 66000)
        self.assertEqual(row["predictions"]["7"], 92000)
        result = self.observe(7, 67000)["results"][0]
        self.assertEqual((result["planCount"], result["planError"]), (1, 1000))
        self.assertEqual((result["count"], result["error"]), (1, 25000))

    def test_latest_prediction_per_day_and_exact_comparison_not_reconstructed(self):
        self.observe(0, 110000)
        self.observe(0, 100000)
        self.assertEqual(len(self.data["forecastHistory"]), 1)
        self.assertEqual(self.observe(6, 110000)["results"][0]["count"], 0)
        result = self.observe(8, 97000, effective=7)
        self.assertFalse(result["fresh"])
        self.assertEqual(result["results"][0]["error"], 3000)
        self.assertNotIn("predictions", self.data["forecastHistory"]["2027-01-03"])
        self.assertEqual(self.observe(13, 111000)["results"][0]["error"], 2000)
        self.assertEqual(self.observe(30, 115000)["results"][1]["error"], 15000)
        self.assertEqual(self.observe(90, 130000)["results"][2]["error"], 30000)
        self.observe(500, 140000)
        self.assertNotIn(NOW.isoformat(), self.data["forecastHistory"])

    def test_incomplete_or_different_household_is_not_compared(self):
        other = ledger.add_account(self.data, "Giro 2", "budget", 50000)
        ledger.manual_balance(self.data, other, 50000, NOW)
        self.observe(0, 100000)
        self.assertEqual(self.observe(7, 95000)["results"][0]["count"], 0)
        ledger.manual_balance(self.data, other, 55000, NOW + timedelta(days=7))
        self.assertEqual(self.observe(7, 95000)["results"][0]["error"], 0)
        self.data["accounts"][other]["role"] = "other"
        self.assertEqual(self.observe(7, 95000)["results"][0]["count"], 0)

    def test_api_persists_in_vault_across_restart_and_skips_identical_writes(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(ledger, "today", return_value=NOW) as clock:
            headers = {"X-Talerhoernchen": "1"}

            def post(action, **fields):
                response = client.post("/api/" + action, json=fields, headers=headers)
                self.assertEqual(response.status_code, 200)
                return response.json

            client = app.create_app(folder, False, True).test_client()
            password = "Verschlüsselter Test"
            headers["X-Vault"] = post("unlock", password=password, create=True)["token"]
            post("account", name="Giro", balance=100000, role="budget")
            state = post("state")
            key = state["accounts"][0]["id"]
            self.assertTrue(state["forecast"]["accuracy"]["fresh"])
            path = Path(folder) / "konto.vault"
            snapshot = path.read_bytes()
            post("state")
            self.assertEqual(path.read_bytes(), snapshot)
            post("lock")
            client = app.create_app(folder, False, True).test_client()
            headers["X-Vault"] = post("unlock", password=password)["token"]
            clock.return_value = NOW + timedelta(days=7)
            post("account", id=key, name="Giro", balance=98700, role="budget")
            result = post("state")["forecast"]["accuracy"]["results"][0]
            self.assertEqual((result["count"], result["error"]), (1, 1300))
