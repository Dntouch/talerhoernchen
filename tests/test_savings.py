"""Virtual earmarks, booked deposits and shared monthly account growth."""

import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import ledger
import planning
from vault import Vault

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
        self.assertEqual([g["paid"] for g in self.view()["goals"]], [2000, 4001, 0, 2500, 0, 0])
        self.transfer(-6001, "2026-12-30")
        self.assertEqual([g["paid"] for g in self.view()["goals"]], [0, 0, 0, 2500, 0, 0])

    def test_savings_goals_before_reserves_then_shared_surplus(self):
        # Creation order must not decide who receives the first cents.
        self.goal(kind="reserve", target=20000)
        self.goal(kind="reserve")
        self.goal()
        self.goal(target=20000)
        for delta, expected in [
            (3000, [0, 0, 1000, 2000]),
            (4500, [0, 0, 2500, 5000]),
            (3001, [2001, 1000, 2500, 5000]),
            (4499, [5000, 2500, 2500, 5000]),
            (6000, [7000, 3500, 3500, 7000]),
            (100000, [20000, 10000, 10000, 20000]),
        ]:
            with self.subTest(expected=expected):
                self.transfer(delta)
                view = self.view()
                self.assertEqual([g["paid"] for g in view["goals"]], expected)
                self.assertEqual(view["stats"][-1]["total"], sum(expected[2:]))
                self.assertEqual(view["stats"][-1].get("reserve", 0), sum(expected[:2]))
        self.transfer(-115000)
        self.assertEqual([g["paid"] for g in self.view()["goals"]], [0, 0, 2000, 4000])

    def test_reserve_explicit_payment_priority_and_next_rate(self):
        self.goal()
        reserve = self.goal(kind="reserve", match="Kfz")
        self.goal(kind="reserve", share=False)
        self.goal(kind="reserve", account="external")
        self.goal(kind="plan", rate=5000, share=True)
        self.transfer(3000)
        ledger.ingest(self.data, self.main, 499000, [("2026-12-20", "Kfz", "", -1000, "")])
        goals = self.view()["goals"]
        self.assertEqual([g["paid"] for g in goals], [2000, 1000, 0, 0, 0])
        self.assertEqual([g["shareFrom"] for g in goals], ["2026-12-01"] * 2 + [""] * 3)
        self.transfer(1000)
        goal = self.view()["goals"][1]
        self.assertEqual(
            (goal["monthly"], goal["paid"], goal["open"], goal["nextRate"]),
            (2500, 1500, 1000, 2834),
        )
        self.assertEqual(self.view(NEXT)["goals"][1]["monthly"], 2834)
        self.transfer(5000, "2027-01-01")
        self.assertEqual([g["paid"] for g in self.view(NEXT)["goals"]], [2500, 2500, 0, 0, 0])
        changed = dict(self.data["goals"][reserve], share=False)
        planning.save_goal(self.data, changed, NEXT)
        self.transfer(1000, "2027-01-01")
        self.assertEqual([g["paid"] for g in self.view(NEXT)["goals"]], [3500, 2500, 0, 0, 0])

    def test_existing_reserve_can_join_from_today_without_backfilling(self):
        key = self.goal(kind="reserve", share=False)
        self.transfer(4000)
        old = self.data["goals"][key]
        planning.save_goal(self.data, dict(old, name="Auto"), END)
        self.assertFalse(self.view()["goals"][0]["shareFrom"])
        planning.save_goal(self.data, dict(old, share=True), END)
        self.transfer(1200, END.isoformat())
        reserve = self.view()["goals"][0]
        self.assertEqual(reserve["shareFrom"], END.isoformat())
        self.assertEqual((reserve["saved"], reserve["paid"], reserve["open"]), (1200, 1200, 1300))

    def test_linked_bill_reopens_reserve_at_its_next_recurring_rate(self):
        ledger.ingest(self.data, self.main, 500000, [("2026-09-10", "Verein", "", -9000, "")])
        bill = next(iter(self.data["entries"]))
        ledger.edit(self.data, bill, dict(period="quarter"))
        self.goal(kind="reserve", target=9000, opening=9000, bill=bill, due="2026-12-10", period="quarter")
        self.goal(kind="reserve", target=9000, due="2027-03-10")
        ledger.ingest(self.data, self.main, 491000, [("2026-12-10", "Verein", "", -9000, "")])
        self.transfer(3000)
        view = self.view()
        for g in view["goals"]:
            self.assertEqual(
                (g["next"], g["saved"], g["monthly"], g["open"], g["nextRate"]),
                ("2027-03-10", 1500, 3000, 1500, 3750),
            )
        self.assertEqual(sum(m["cents"] for m in view["movements"]), 3000)
        self.assertEqual([g["monthly"] for g in self.view(NEXT)["goals"]], [3750, 3750])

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

    def test_forecast_caps_reserve_until_the_bill_then_restarts(self):
        self.goal(kind="reserve", opening=9100, rate=500, due="2026-04-15")
        events = self.view()["forecast"]["events"]
        before = [e["cents"] for e in events if e["date"] < "2027-04-15"]
        self.assertEqual(before, [-500, -400])
        self.assertEqual(events[2]["cents"], -10000)
        self.assertEqual((events[3]["date"], events[3]["cents"]), ("2027-05-01", -833))

    def test_virtual_goal_tops_up_only_the_unpaid_part_and_stops_at_target(self):
        key = self.goal(account="", due="2027-03-31", target=30000)
        ledger.change(self.data, "movement", dict(goal=key, date="2026-12-26", cents=6000), END)
        before = deepcopy(self.data)
        view = self.view()
        goal = view["goals"][0]
        self.assertEqual((goal["monthly"], goal["paid"], goal["open"], goal["nextRate"]), (10000, 10000, 0, 10000))
        self.assertEqual([m["cents"] for m in view["movements"] if m.get("virtual")], [4000])
        self.assertEqual(view["stats"][-1]["total"], 10000)
        self.assertEqual(view["forecast"]["openingReserved"], 10000)
        self.assertEqual(view["balance"], 500000)
        self.assertFalse(view["entries"])
        self.assertFalse(view["forecast"]["events"])
        self.assertEqual(self.view()["movements"], view["movements"])
        self.assertEqual(self.view(NEXT)["goals"][0]["saved"], 20000)
        later = self.view(date(2027, 4, 1))
        self.assertEqual(later["goals"][0]["saved"], 30000)
        self.assertEqual([m["total"] for m in later["stats"][-5:]], [10000, 10000, 10000, 0, 0])
        self.assertEqual(self.data, before)

    def test_virtual_plan_day_short_months_edits_and_switch_to_external(self):
        key = self.goal(kind="plan", account="", target=0, due="", day=31, rate=4000)
        before = self.view(date(2026, 12, 30))
        self.assertFalse(before["movements"])
        self.assertEqual(before["goals"][0]["virtualPending"], 4000)
        self.assertEqual(before["forecast"]["openingReserved"], 4000)
        self.assertEqual(self.view()["forecast"]["openingReserved"], 4000)
        feb = date(2027, 2, 28)
        self.assertEqual(self.view(feb)["goals"][0]["saved"], 12000)
        planning.save_goal(self.data, dict(self.data["goals"][key], rate=5000), feb)
        expected = [("2027-02-28", 5000), ("2027-01-31", 4000), ("2026-12-31", 4000)]
        self.assertEqual([(m["date"], m["cents"]) for m in self.view(feb)["movements"]], expected)
        march = date(2027, 3, 5)
        planning.save_goal(self.data, dict(self.data["goals"][key], account="external"), march)
        view = self.view(march)
        self.assertEqual(view["goals"][0]["saved"], 13000)
        self.assertEqual(view["goals"][0]["open"], 5000)
        self.assertEqual(view["forecast"]["openingReserved"], 0)
        self.assertEqual(view["forecast"]["events"][0]["cents"], -5000)

    def test_virtual_priority_even_before_the_goals_rate_day_and_delete(self):
        self.data["budgets"]["2026-12"] = dict(income=100000, housing=80000, fixed=10000, limits={"A": 6000})
        reserve = self.goal(kind="reserve", account="", day=1, rate=2500)
        goal = self.goal(account="", day=20, rate=2500)
        view = self.view(START)
        self.assertEqual([g["paid"] for g in view["goals"]], [1500, 0])
        self.assertEqual(view["forecast"]["openingReserved"], 4000)
        view = self.view()
        self.assertEqual([g["paid"] for g in view["goals"]], [1500, 2500])
        self.assertEqual(view["stats"][-1]["total"], 2500)
        self.assertEqual(view["stats"][-1]["reserve"], 1500)
        ledger.change(self.data, "delete-goal", dict(id=goal), NEXT)
        self.assertEqual(self.view(NEXT)["goals"][0]["saved"], 4000)
        ledger.change(self.data, "delete-goal", dict(id=reserve), NEXT)
        self.assertFalse(self.view(NEXT)["movements"])
        self.assertEqual(self.view(NEXT)["forecast"]["openingReserved"], 0)

    def test_virtual_rate_on_creation_and_matched_payment(self):
        planning.save_goal(self.data, dict(kind="plan", name="Rad", match="Rad", rate=3500), END)
        self.assertEqual(self.view()["movements"][0]["date"], END.isoformat())
        ledger.ingest(self.data, self.main, 496500, [("2026-12-30", "Rad", "", -3500, "")])
        view = self.view()
        self.assertEqual(view["goals"][0]["saved"], 3500)
        self.assertEqual(len(view["movements"]), 1)
        self.assertTrue(view["movements"][0]["booked"])

    def test_virtual_withdrawal_is_not_refilled_or_counted_as_a_bank_payment(self):
        key = self.goal(account="", due="2027-01-01", target=10000)
        ledger.change(self.data, "movement", dict(goal=key, date="2026-12-20", cents=-3000), END)
        view = self.view()
        goal = view["goals"][0]
        self.assertEqual((goal["monthly"], goal["paid"], goal["saved"]), (10000, 10000, 7000))
        self.assertEqual(view["forecast"]["openingReserved"], 7000)
        self.assertEqual(view["stats"][-1]["total"], 7000)
        self.assertEqual(view["balance"], 500000)
        self.assertEqual(self.view(NEXT)["goals"][0]["paid"], 3000)

    def test_existing_virtual_reserve_starts_on_update_and_survives_restart(self):
        key = self.goal(kind="reserve", account="", rate=1000)
        del self.data["goals"][key]["virtualFrom"]
        self.data["goals"][key]["start"] = "2026-03-01"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "konto.vault"
            password = "Beispiel für virtuelle Rücklagen"
            Vault(path).open(password, self.data)

            def read(day):
                client = app.create_app(folder, demo=False, local=True).test_client()
                headers = {"X-Talerhoernchen": "1"}
                response = client.post("/api/unlock", json={"password": password}, headers=headers)
                headers["X-Vault"] = response.json["token"]
                with patch.object(ledger, "today", return_value=day):
                    return client.post("/api/state", json={}, headers=headers).json

            first = read(END)
            self.assertEqual(first["goals"][0]["saved"], 1000)
            self.assertEqual(first["movements"][0]["date"], END.isoformat())
            updated = path.read_bytes()
            self.assertEqual(read(NEXT)["goals"][0]["saved"], 2000)
            self.assertEqual(path.read_bytes(), updated)

    def test_annual_bill_leaves_only_the_remaining_room_for_virtual_savings(self):
        self.data["budgets"]["2026-12"] = dict(income=100000, housing=50000, fixed=0, limits={"Sport": 20000})
        ledger.ingest(self.data, self.main, 500000, [("2025-12-29", "Verein", "", -28000, "")])
        bill = next(iter(self.data["entries"]))
        ledger.edit(self.data, bill, dict(category="Sport", period="year"))
        self.goal(account="", rate=5000)
        view = self.view(START)
        self.assertEqual(view["budgetLimits"]["Sport"], 48000)
        self.assertEqual(view["savingsBudget"], dict(current=2000, next=30000))
        self.assertEqual(view["goals"][0]["paid"], 2000)
        self.assertEqual(view["forecast"]["openingReserved"], 2000)
        ledger.ingest(self.data, self.main, 472000, [("2026-12-29", "Verein", "", -28000, "")])
        self.assertEqual(self.view()["goals"][0]["paid"], 2000)

    def test_virtual_savings_account_for_four_and_five_weekly_debits(self):
        self.data["budgets"]["2026-12"] = dict(income=100000, housing=72000, fixed=4333, limits={"Sport": 20000})
        ledger.ingest(self.data, self.main, 500000, [("2026-11-27", "Trainer", "", -1000, "")])
        bill = next(iter(self.data["entries"]))
        ledger.edit(self.data, bill, dict(category="Sport", period="week"))
        self.goal(account="", rate=5000)
        view = self.view(START)
        self.assertEqual(view["budgetFixed"]["fixed"], 0)
        self.assertEqual(view["budgetLimits"]["Sport"], 24000)
        self.assertEqual(view["savingsBudget"], dict(current=4000, next=3000))
        self.assertEqual(view["goals"][0]["paid"], 4000)
        self.assertEqual(view["forecast"]["openingReserved"], 4000)
        january = next(p for p in view["forecast"]["points"] if p["date"] == "2027-01-01")
        self.assertEqual(january["reserved"], 7000)

    def test_virtual_linked_bill_releases_money_once(self):
        ledger.ingest(self.data, self.main, 500000, [("2026-09-10", "Verein", "", -9000, "")])
        bill = next(iter(self.data["entries"]))
        ledger.edit(self.data, bill, dict(period="quarter"))
        self.goal(kind="reserve", account="", target=9000, opening=6000, bill=bill, due="2026-12-10", period="quarter")
        before = self.view(START)
        self.assertEqual(before["forecast"]["openingReserved"], 9000)
        self.assertFalse(before["periodCosts"])
        ledger.ingest(self.data, self.main, 491000, [("2026-12-10", "Verein", "", -9000, "")])
        view = self.view()
        self.assertFalse(view["periodCosts"])
        self.assertEqual(view["goals"][0]["saved"], 0)
        self.assertEqual(view["forecast"]["openingReserved"], 0)
        self.assertEqual(self.view(NEXT)["goals"][0]["paid"], 4500)

    def test_external_goal_and_last_month(self):
        key = self.goal(account="external", due="2027-03-31", target=30000)
        ledger.change(self.data, "movement", dict(goal=key, date="2026-12-26", cents=6000), END)
        goal = self.view()["goals"][0]
        self.assertEqual((goal["monthly"], goal["open"], goal["nextRate"]), (10000, 4000, 12000))
        self.assertEqual(self.view(NEXT)["goals"][0]["monthly"], 12000)
        last = self.view(date(2027, 2, 1))["goals"][0]
        self.assertEqual((last["monthly"], last["nextRate"]), (24000, 0))
        self.assertEqual(self.view(date(2027, 4, 1))["goals"][0]["monthly"], 24000)
