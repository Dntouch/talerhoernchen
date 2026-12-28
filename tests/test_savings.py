"""Savings goals use real deposits and share only the unassigned monthly increase."""

import sys
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import ledger
import planning

START = date(2026, 12, 1)
END = date(2026, 12, 31)
NEXT = date(2027, 1, 1)


class SavingsTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.main = ledger.add_account(self.data, "Giro", "budget", 500000)
        self.account = ledger.add_account(self.data, "Tagesgeld", "reserve", 100000)

    def goal(self, **fields):
        values = dict(name="Rad", kind="goal", target=10000, due="2027-04-01", account=self.account)
        planning.save_goal(self.data, {**values, **fields}, START)
        return next(reversed(self.data["goals"]))

    def view(self, day=END):
        return ledger.overview(self.data, day)

    def transfer(self, cents, day="2026-12-20"):
        balance = self.data["accounts"][self.account]["balance"]
        ledger.ingest(self.data, self.account, balance + cents, [(day, "Giro", "Umbuchung", cents, "")])

    def test_partial_full_and_extra_contributions_across_year_end(self):
        for i in range(3):
            self.goal(name=str(i))
        for delta, paid, missing, next_rate in [
            (0, 0, 2500, 3334), (6000, 2000, 500, 2667),
            (1500, 2500, 0, 2500), (600, 2700, 0, 2434),
        ]:
            with self.subTest(paid=paid):
                if delta:
                    self.transfer(delta)
                before = deepcopy(self.data)
                view = self.view()
                self.assertEqual(sum(g["monthly"] for g in view["goals"]), 7500)
                self.assertEqual(view["stats"][-1]["total"], paid * 3)
                for g in view["goals"]:
                    self.assertEqual((g["saved"], g["paid"], g["open"]), (paid, paid, missing))
                    self.assertEqual(g["nextRate"], next_rate)
                for g in self.view(NEXT)["goals"]:
                    self.assertEqual((g["saved"], g["paid"], g["monthly"]), (paid, 0, next_rate))
                self.assertEqual(self.data, before)

    def test_net_growth_separate_accounts_and_cents(self):
        self.goal(target=10000)
        self.goal(target=20000)
        self.goal(account=ledger.add_account(self.data, "Anderes Konto", "reserve", 50000))
        self.goal(account="")
        self.goal(account="external")
        self.goal(share=False)
        self.transfer(500000, "2026-11-30")
        self.transfer(7500)
        self.transfer(-1499, "2026-12-29")
        self.transfer(18000, "2027-01-03")
        self.assertEqual([g["paid"] for g in self.view()["goals"]], [2000, 4001, 0, 0, 0, 0])
        self.transfer(-6001, "2026-12-30")
        self.assertFalse(any(g["paid"] for g in self.view()["goals"]))

    def test_explicit_and_matched_transfers_are_not_counted_twice(self):
        self.goal(match="Fahrrad")
        second = self.goal()
        self.goal()
        self.transfer(7500)
        ledger.ingest(self.data, self.main, 497500, [("2026-12-20", "Fahrrad", "", -2500, "")])
        ledger.change(self.data, "movement", dict(goal=second, date="2026-12-22", cents=2000), END)
        view = self.view()
        self.assertEqual([g["paid"] for g in view["goals"]], [2500] * 3)
        self.assertEqual(sum(m["cents"] for m in view["movements"] if m.get("shared")), 3000)
        self.assertEqual(view["stats"][-1]["goal"], 7500)

    def test_existing_balance_and_manual_changes(self):
        self.goal()
        fields = dict(id=self.account, name="Tagesgeld", role="reserve", balance=102000)
        ledger.change(self.data, "account", fields, END)
        ledger.change(self.data, "account", dict(fields, verified=True), END)
        self.assertEqual(self.view()["goals"][0]["paid"], 2000)
        ledger.change(self.data, "account", dict(fields, balance=103000), NEXT)
        self.assertEqual(self.view(NEXT)["goals"][0]["saved"], 3000)

    def test_edit_preserves_shares_and_allows_booking_corrections(self):
        first = self.goal()
        second = self.goal()
        self.goal()
        self.transfer(6000)
        changed = dict(self.data["goals"][first], due="2027-05-01")
        planning.save_goal(self.data, changed, END)
        goals = self.view()["goals"]
        self.assertEqual([g["saved"] for g in goals], [2000] * 3)
        self.assertEqual([g["nextRate"] for g in goals], [2000, 2667, 2667])
        self.transfer(-3000, "2026-12-29")
        self.assertEqual([g["saved"] for g in self.view()["goals"]], [1000] * 3)
        self.transfer(4000, "2026-12-30")
        self.assertEqual([g["saved"] for g in self.view()["goals"]], [2000, 2500, 2500])
        ledger.change(self.data, "delete-goal", dict(id=second), NEXT)
        self.assertEqual([g["saved"] for g in self.view(NEXT)["goals"]], [2000, 2500])
        planning.save_goal(self.data, dict(changed, share=False), NEXT)
        self.transfer(1200, "2027-01-01")
        self.assertEqual([g["saved"] for g in self.view(NEXT)["goals"]], [2000, 3700])

    def test_following_month_uses_new_weights_and_budget(self):
        self.goal()
        self.goal(target=20000)
        self.transfer(6000)
        self.assertEqual(self.view()["savingsBudget"], dict(current=None, next=None))
        self.data["budgets"]["2027-01"] = dict(income=100000, housing=50000, fixed=20000, limits={"A": 22000})
        self.assertEqual(self.view()["savingsBudget"], dict(current=None, next=8000))
        self.transfer(8001, "2027-01-01")
        self.assertEqual([g["paid"] for g in self.view(NEXT)["goals"]], [2667, 5334])

    def test_manual_balance_and_booking_do_not_duplicate_deposits(self):
        self.goal()
        fields = dict(account=self.account, name="Giro", purpose="", date="2026-12-30", cents=2000)
        ledger.change(self.data, "booking", fields, END)
        self.assertEqual(self.view()["goals"][0]["paid"], 2000)
        ledger.change(self.data, "delete-booking", dict(id=next(iter(self.data["entries"]))), END)
        self.assertEqual(self.view()["goals"][0]["paid"], 0)

    def test_fixed_rates_and_cap_at_target(self):
        self.goal(rate=2500, opening=9900)
        self.goal(rate=2500)
        self.transfer(2000)
        self.assertEqual([g["saved"] for g in self.view()["goals"]], [9977, 1923])
        self.transfer(1000)
        self.assertEqual([g["saved"] for g in self.view()["goals"]], [10000, 2900])
        self.assertEqual([g["monthly"] for g in self.view(NEXT)["goals"]], [0, 2500])
        self.transfer(30000, "2027-01-01")
        self.assertEqual([g["saved"] for g in self.view(NEXT)["goals"]], [10000, 10000])

    def test_forecast_does_not_add_shortfall_twice(self):
        self.goal()
        self.transfer(2000)

        def amounts():
            return [-e["cents"] for e in self.view()["forecast"]["events"] if e["kind"] == "saving"]

        self.assertEqual(amounts(), [500, 2500, 2500, 2500])
        self.transfer(1000)
        self.assertEqual(amounts(), [2334, 2333, 2333])

    def test_virtual_goal_and_last_month(self):
        key = self.goal(account="", due="2027-03-31", target=30000)
        ledger.change(self.data, "movement", dict(goal=key, date="2026-12-26", cents=6000), END)
        goal = self.view()["goals"][0]
        self.assertEqual((goal["monthly"], goal["open"], goal["nextRate"]), (10000, 4000, 12000))
        self.assertEqual(self.view(NEXT)["goals"][0]["monthly"], 12000)
        last = self.view(date(2027, 2, 1))["goals"][0]
        self.assertEqual((last["monthly"], last["nextRate"]), (24000, 0))
        self.assertEqual(self.view(date(2027, 4, 1))["goals"][0]["monthly"], 24000)
