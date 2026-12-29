import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import budget_update
import demo
import ledger
import planning

NEXT = date(2027, 1, 1)


class RemainderTests(unittest.TestCase):
    def setUp(self):
        self.data = demo.example()
        self.data["budgetAutoFrom"] = "2026-12"
        self.data["paydayChoice"] = "month"

    def change(self, action="remainder", **kwargs):
        ledger.change(self.data, action, dict(start="2026-12-01", **kwargs), demo.DAY)

    def view(self, day=demo.DAY):
        self.data = budget_update.rollover(self.data, day)
        return ledger.overview(self.data, day)

    def test_move_is_once_and_undoable(self):
        before = self.view()
        self.change("shift-budget", source="Mobilität", target=planning.DAILY, amount=8000)
        after = self.view()
        self.assertEqual(after["allowance"], before["allowance"])
        self.assertEqual(after["budgetLimits"][planning.DAILY], 60500)
        self.assertEqual(after["budgetHistory"][-1]["plan"]["Mobilität"], 37000)
        self.assertEqual(self.view(NEXT)["budgetLimits"]["Mobilität"], 45000)
        self.change("undo-shift", id=after["remainder"]["shifts"][0]["id"])
        self.assertEqual(self.view()["budgetLimits"], before["budgetLimits"])

    def test_each_rule_preserves_base_and_free_default(self):
        self.change(source="Mobilität", mode="other", target=planning.DAILY)
        self.change(source=planning.FOOD, mode="carry")
        after = self.view(NEXT)
        self.assertEqual(after["remainder"]["carry"], {planning.DAILY: 8000, planning.FOOD: 17000})
        self.assertEqual(after["plan"]["limits"][planning.FOOD], 85000)
        self.assertEqual(after["budgetLimits"][planning.FOOD], 102000)
        self.assertEqual(after["forecast"]["budgetLeft"], sum(after["budgetLimits"].values()))
        self.assertEqual(self.view(NEXT)["budgetLimits"], after["budgetLimits"])
        self.assertEqual(self.view(date(2027, 2, 1))["budgetLimits"][planning.FOOD], 187000)

    def test_virtual_saving_late_import_and_no_duplicate(self):
        self.change(source=planning.FOOD, mode="save", newPlan="Ausflug")
        self.assertEqual(self.view()["goals"][-1]["saved"], 0)
        after = self.view(NEXT)
        self.assertEqual(after["goals"][-1]["saved"], 17000)
        self.assertEqual(after["balance"], 91000)
        self.assertEqual(after["forecast"]["openingReserved"], 17000)
        ledger.change(self.data, "booking", dict(account=next(iter(self.data["accounts"])), name="Laden",
                      date="2026-12-31", purpose="", cents=-3000, category="Lebensmittel"), NEXT)
        for _ in range(2):
            self.assertEqual(self.view(NEXT)["goals"][-1]["saved"], 14000)
        ledger.change(self.data, "remainder", dict(start="2027-01-01", source=planning.FOOD, mode="free"), NEXT)
        self.assertEqual(self.view(date(2027, 2, 1))["goals"][-1]["saved"], 14000)

    def test_overrun_never_creates_negative_carry_and_shift_uses_earlier_date(self):
        self.change("shift-budget", source="Mobilität", target=planning.DAILY, amount=8000)
        day = date(2026, 12, 30)
        for key in ("Mobilität", planning.DAILY):
            ledger.change(self.data, "remainder", dict(start="2026-12-01", source=key, mode="carry"), day)
        ledger.change(self.data, "booking", dict(account=next(iter(self.data["accounts"])), name="Tanken",
                      date="2026-12-31", purpose="", cents=-1000, category="Mobilität"), NEXT)
        after = self.view(NEXT)
        self.assertEqual(after["remainder"]["carry"], {planning.DAILY: 20000})
        self.assertEqual(after["budgetLimits"]["Mobilität"], 45000)
        self.assertEqual(after["budgetHistory"][-2]["plan"]["Mobilität"], 37000)

    def test_protect_pending_and_validate(self):
        for amount in (0, -1, 8001):
            with self.assertRaises(ValueError):
                self.change("shift-budget", source="Mobilität", target=planning.FOOD, amount=amount)
        with self.assertRaises(ValueError):
            self.change(source=planning.FOOD, mode="save", target=next(iter(self.data["goals"])))
        self.change(source=planning.DAILY, mode="carry")
        self.assertEqual(self.view(NEXT)["remainder"]["carry"][planning.DAILY], 12000)

    def test_virtual_saving_keeps_monthly_rate_and_respects_target(self):
        # Fund the ordinary rate as well as the separate surplus. The demo's
        # inferred opening overdraft would consume the savings budget.
        self.data["forecastHistory"] = {"2026-11-30": {"balances": {
            key: 0 for key, account in self.data["accounts"].items() if account["role"] == "budget"
        }}}
        goal = dict(kind="goal", name="Rad", rate=3000, target=11000)
        ledger.change(self.data, "goal", goal, demo.DAY)
        key = next(reversed(self.data["goals"]))
        self.change(source=planning.FOOD, mode="save", target=key)
        view = self.view(NEXT)
        self.assertEqual(view["goals"][-1]["saved"], 11000)
        self.assertEqual([x["cents"] for x in view["movements"] if x["goal"] == key], [8000, 3000])
        ledger.change(self.data, "goal", dict(goal, id=key, account="external"), NEXT)
        view = self.view(NEXT)
        self.assertEqual(view["goals"][-1]["saved"], 11000)
        self.assertNotIn(planning.FOOD, view["remainder"]["rules"])

    def test_carry_follows_actual_salary_even_when_late(self):
        self.data = ledger.empty()
        key = ledger.add_account(self.data, "Giro", "budget", 250000)
        ledger.ingest(self.data, key, 250000, [(f"2026-{m:02}-10", "Studio", "Gehalt", 250000, "")
                                              for m in (9, 10, 11, 12)])
        self.data["budgets"]["2026-12"] = dict(income=250000, fixed=0, housing=0, limits={"Freizeit": 12000})
        ledger.change(self.data, "remainder", dict(start="2026-12-10", source="Freizeit", mode="carry"), demo.DAY)
        late = date(2027, 1, 11)
        self.assertEqual(self.view(late)["remainder"]["carry"], {})
        ledger.ingest(self.data, key, 495000, [("2027-01-11", "Studio", "Gehalt", 250000, "")])
        ledger.change(self.data, "booking", dict(account=key, date="2027-01-10", name="Kino", purpose="",
                                                category="Freizeit", cents=-5000), late)
        self.assertEqual(self.view(late)["remainder"]["carry"], {"Freizeit": 7000})
