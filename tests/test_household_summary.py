"""Fictional household balances, completed statements and minimum cash levels."""

import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import demo
import ledger
import planning

TODAY = date(2026, 12, 27)


class MonthlyReviewTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.giro = ledger.add_account(self.data, "Giro", "budget", 100000, "GIRO")
        self.savings = ledger.add_account(self.data, "Sparen", "reserve", 500000, "SPAR")

    def book(self, day, cents, name, category="", peer="", account=None):
        account = account or self.giro
        row = (day, name, "", cents, "", peer)
        ledger.ingest(self.data, account, self.data["accounts"][account]["balance"], [row])
        key = next(reversed(self.data["entries"]))
        if category:
            ledger.edit(self.data, key, dict(category=category))
        return key

    def change(self, action, **fields):
        ledger.change(self.data, action, fields, TODAY)

    def test_completed_period_with_real_savings_and_three_insights(self):
        self.change("budget", month="2026-11", income=550000, fixed=285000, housing=0,
                    limits={"Lebensmittel": 183500})
        self.change("assign-category", category="Versicherungen", single="fixed", recurring="")
        self.book("2026-10-01", 550000, "Firma")
        self.book("2026-10-02", -283800, "Versicherer", "Versicherungen")
        self.book("2026-10-03", -191200, "Markt", "Lebensmittel")
        self.book("2026-11-01", 550000, "Firma")
        self.book("2026-11-02", -285000, "Versicherer", "Versicherungen")
        self.book("2026-11-03", -175000, "Markt", "Lebensmittel")
        self.book("2026-11-30", -40000, "Sparen", peer="SPAR")
        self.book("2026-11-30", 40000, "Giro", peer="GIRO", account=self.savings)
        self.book("2026-12-01", -1, "Nächster Monat")
        r = ledger.overview(self.data, TODAY)["monthlyReviews"][-2]
        self.assertEqual((r["income"], r["fixed"], r["everyday"]), (550000, 285000, 175000))
        self.assertEqual((r["saving"], r["change"], r["surplus"]), (40000, 50000, 90000))
        self.assertEqual((r["count"], r["delta"]), (4, 15000))
        self.assertEqual(r["increase"], dict(name="Versicherungen", amount=1200))
        self.assertEqual(r["underPlan"], dict(name="Lebensmittel", amount=8500))
        self.assertEqual(r, ledger.overview(self.data, TODAY, budget_offset=-1)["monthlyReviews"][-1])

    def test_internal_transfers_withdrawal_refund_and_split(self):
        joint = ledger.add_account(self.data, "Gemeinsam", "budget", 0, "JOINT")
        self.book("2026-11-02", -50000, "Gemeinsam", peer="JOINT")
        self.book("2026-11-02", 50000, "Giro", peer="GIRO", account=joint)
        self.book("2026-11-03", 35000, "Entnahme", peer="SPAR")
        self.book("2026-11-03", -35000, "Giro", peer="GIRO", account=self.savings)
        self.book("2026-11-04", 3200, "Rückerstattung")
        key = self.book("2026-11-05", -5011, "Markt")
        self.change("split", id=key, parts=[dict(category="Lebensmittel", amount=4000),
                                            dict(category="Drogerie", amount=1011)])
        self.change("assign-category", category="Drogerie", single="fixed", recurring="")
        r = ledger.overview(self.data, TODAY)["monthlyReviews"][-2]
        self.assertEqual((r["count"], r["transfers"], r["refunds"], r["income"]), (5, 0, 3200, 0))
        self.assertEqual((r["fixed"], r["everyday"]), (1011, 4000))
        self.assertEqual((r["saving"], r["change"], r["surplus"]), (-35000, 33189, -1811))
        self.assertNotIn("delta", r)

    def test_credit_card_and_virtual_movements_do_not_duplicate_spending(self):
        self.change("debt", kind="card", name="Karte", opening=0, start="2026-10-01", day=30, account=self.giro)
        card = next(iter(self.data["debts"]))
        self.change("card-purchase", id=card, date="2026-10-12", name="Markt", category="Lebensmittel", amount=5570)
        self.change("debt-link", id=card, booking=self.book("2026-11-02", -5570, "Abrechnung"))
        planning.save_goal(self.data, dict(name="Rad", kind="goal", target=90000, due="2027-03-01",
                                           account="", rate=5000), date(2026, 10, 1))
        result = ledger.overview(self.data, TODAY)
        self.assertTrue(any(m.get("virtual") for m in result["movements"]))
        october, november = result["monthlyReviews"][-3:-1]
        self.assertFalse(october["count"])
        self.assertEqual((november["cards"], november["saving"], november["surplus"]), (5570, 0, -5570))

    def test_salary_period_honours_the_actual_payday_and_incomplete_reconciliation(self):
        for day in ("2026-09-28", "2026-10-28", "2026-11-27", "2026-12-22"):
            self.book(day, 200000, "Gehalt")
        self.book("2026-12-21", -19000, "Letzter Tag")
        self.book("2026-12-22", -9000, "Neuer Zeitraum")
        for day in ("2026-12-20", "2026-12-21"):
            ledger.observe_balance(self.data, self.giro, 50000, "csv", day, day + "T12:00:00")
        closed, active = ledger.overview(self.data, TODAY)["monthlyReviews"][-2:]
        self.assertEqual((closed["start"], closed["through"]), ("2026-11-27", "2026-12-21"))
        self.assertEqual((closed["surplus"], active["surplus"]), (181000, 191000))
        self.assertTrue(closed["unchecked"])
        self.assertFalse(active["unchecked"])
        self.assertNotIn("delta", closed)
        self.assertNotIn("delta", active)


class SafetyBufferTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.key = ledger.add_account(self.data, "Giro", "budget", 91000)
        ledger.change(self.data, "budget", dict(month="2026-12", income=100000, housing=0,
                                              fixed=0, limits={"Freizeit": 100000}), TODAY)

    def set_buffer(self, amount):
        ledger.change(self.data, "safety-buffer", dict(amount=amount), TODAY)

    def test_demo_cents_and_disabled_state_restore_original_without_fictitious_debits(self):
        self.data = demo.example()
        original = deepcopy(self.data)
        before = ledger.overview(self.data, TODAY)
        self.set_buffer(50001)
        view = ledger.overview(self.data, TODAY)
        self.assertEqual((view["allowance"]["usable"], view["allowance"]["daily"]), (26999, 5399))
        self.assertEqual(view["payday"]["total"], 26999)
        for key in ("balance", "forecast", "monthlyReviews", "wealth", "entries", "movements", "budgetLimits"):
            self.assertEqual(view[key], before[key])
        self.assertEqual(self.data, dict(original, safetyBuffer=50001))
        self.set_buffer(0)
        self.assertEqual(ledger.overview(self.data, TODAY), before)

    def test_no_payday_combines_household_only_and_protects_existing_virtual_savings(self):
        ledger.add_account(self.data, "Giro 2", "budget", 9000)
        ledger.add_account(self.data, "Sparbuch", "reserve", 800000)
        planning.save_goal(self.data, dict(name="Rad", kind="goal", target=90000, rate=10000,
                                           account="", due="2027-04-01"), TODAY)
        self.data["budgets"]["2026-12"]["income"] = 110000
        self.set_buffer(60000)
        view = ledger.overview(self.data, TODAY)
        self.assertIsNone(view["payday"])
        self.assertEqual(view["forecast"]["openingReserved"], 10000)
        self.assertEqual((view["allowance"]["usable"], view["allowance"]["daily"]), (30000, 6000))
        self.set_buffer(120000)
        view = ledger.overview(self.data, TODAY)
        self.assertEqual((view["allowance"]["usable"], view["allowance"]["daily"]), (0, 0))
        self.assertEqual(view["allowance"]["ceiling"], -30000)

    def test_replenishment_only_needs_missing_opening_balance(self):
        self.set_buffer(50000)
        for start, expected in ((70000, 0), (20000, 30000), (-10000, 50000)):
            with self.subTest(start=start):
                ledger.record_balance(self.data["accounts"][self.key], start, "csv", "2026-11-30", "2026-11-30T12:00:00")
                view = ledger.overview(self.data, TODAY)
                self.assertEqual(view["bufferTopUp"], expected)
                self.assertEqual(view["savingsBudget"]["current"], -expected + min(start, 0))
                self.assertEqual(view["savingsBudget"]["next"], 0)

    def test_minimum_before_a_late_credit_limits_daily_spending(self):
        for m in ("09", "10", "11"):
            for day, name, amount in ((23, "Gehalt", 300000), (15, "Kindergeld", 50000), (12, "Miete", -90000)):
                ledger.ingest(self.data, self.key, 100000, [(f"2026-{m}-{day}", name, name, amount, "")])
        self.data["budgets"]["2026-11"] = self.data["budgets"]["2026-12"].copy()
        self.set_buffer(5000)
        view = ledger.overview(self.data, date(2026, 12, 10))
        self.assertEqual((view["payday"]["total"], view["payday"]["available"]), (55000, 5000))
        self.assertEqual(view["allowance"]["daily"], 1000)
        self.set_buffer(15000)
        view = ledger.overview(self.data, date(2026, 12, 10))
        self.assertEqual((view["payday"]["shortfall"], view["payday"]["lowDate"]), (5000, "2026-12-12"))
        self.assertEqual(view["allowance"]["usable"], 0)

    def test_vault_reopens_with_buffer_and_rejects_bad_values(self):
        with tempfile.TemporaryDirectory() as root, patch.object(ledger, "today", return_value=TODAY):
            headers = {"X-Talerhoernchen": "1"}
            for create in (True, False):
                client = app.create_app(root, demo=False, local=True).test_client()

                def post(path, **values):
                    return client.post("/api/" + path, json=values, headers=headers)

                headers["X-Vault"] = post("unlock", password="Lokaler Testhaushalt", create=create).json["token"]
                if create:
                    for invalid in (-1, True, 1.5, "23", 10**12 + 1):
                        self.assertEqual(post("safety-buffer", amount=invalid).status_code, 400)
                    self.assertEqual(post("safety-buffer", amount=35099).status_code, 200)
                self.assertEqual(post("state").json["safetyBuffer"], 35099)
                post("lock")
            self.assertNotIn(b"safetyBuffer", (Path(root) / "konto.vault").read_bytes())
