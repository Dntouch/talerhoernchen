"""Reproducible loan and card activity, with no external bank or service."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import ledger

NOW = date(2026, 12, 27)


class WealthTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.giro = ledger.add_account(self.data, "Giro", "budget", 500000)
        self.savings = ledger.add_account(self.data, "Reserve", "reserve", 50000)
        self.change("budget", month="2026-12", limits={"Lebensmittel": 40000, "Mobilität": 30000},
                    fixed=0, housing=0, income=200000)

    def change(self, action, **params):
        ledger.change(self.data, action, params, NOW)

    def view(self):
        return ledger.overview(self.data, NOW)

    def pay(self, day, amount=35000, purpose="Vertrag A", shop="Testbank"):
        self.change("booking", account=self.giro, name=shop, purpose=purpose, date=day, cents=-amount)
        return next(reversed(self.data["entries"]))

    def loan(self, **args):
        self.change("debt", kind="loan", name="Auto", opening=1000000, start="2026-01-01", **args)
        return next(reversed(self.data["debts"]))

    def test_loan_statement_only_changes_wealth(self):
        before = self.view()
        self.change("account", name="Privatdarlehen", role="loan", balance=-1000000)
        key = next(reversed(self.data["accounts"]))
        for month in (10, 11, 12):
            for purpose, cents in (("Gutschrift", 35000), ("Sollzinsen", -5000)):
                self.change("booking", account=key, name="Bank", purpose=purpose,
                            date=f"2026-{month}-01", cents=cents)
        view = self.view()
        self.assertEqual(self.data["accounts"][key]["balance"], -910000)
        self.assertEqual([p["debt"] for p in view["wealth"]], [970000, 940000, 910000])
        self.assertEqual(view["wealth"][-1], dict(month="2026-12", accounts=500000, reserves=50000,
                                                debt=910000, net=-360000))
        for field in ("balance", "allowance", "spending", "income", "forecast", "payday", "series",
                      "monthlyReviews", "savingsBudget", "budgetOpening"):
            self.assertEqual(view[field], before[field], field)
        self.assertEqual([r["category"] for r in view["entries"]], ["Zinsen", "Gutschrift"] * 3)
        self.assertFalse(any(r["household"] or r.get("incomeType") for r in view["entries"]))
        self.assertFalse(view["debts"])
        self.change("delete-booking", id=view["entries"][0]["id"])
        self.assertEqual(self.view()["wealth"][-1]["debt"], 905000)
        self.change("account", id=key, name="Kredit", role="loan", balance=-900000)
        self.assertEqual([p["debt"] for p in self.view()["wealth"]], [970000, 940000, 900000])

    def test_loan_account_cannot_hold_savings(self):
        key = ledger.add_account(self.data, "Darlehen", "loan", -20000)
        goal = dict(name="Rad", kind="goal", target=10000, due="2027-04-01")
        with self.assertRaises(ValueError):
            self.change("goal", **goal, account=key)
        self.change("goal", **goal, account=self.savings)
        with self.assertRaises(ValueError):
            self.change("account", id=self.savings, name="Kredit", role="loan", balance=-20000)

    def test_reference_to_loan_account_never_posts_a_second_repayment(self):
        account = ledger.add_account(self.data, "Darlehen", "loan", -970000)
        first = self.pay("2026-10-01")
        before = self.view()
        self.change("debt-link", id=account, booking=first, automatic=True, contains="Vertrag A")
        view = self.view()
        self.assertEqual(view["entries"][0]["debt"], account)
        self.assertEqual(view["entries"][0]["category"], "Kreditrate")
        for field in ("balance", "allowance", "wealth", "monthlyReviews"):
            self.assertEqual(view[field], before[field], field)
        for field in ("points", "events"):
            self.assertEqual(view["forecast"][field], before["forecast"][field], field)
        self.assertEqual(len(view["entries"]), 1)
        self.assertFalse(view["debts"])
        second = self.pay("2026-11-01")
        self.assertTrue(self.view()["entries"][0]["autoDebt"])
        with self.assertRaises(ValueError):
            self.change("account", id=account, role="budget", name="Giro", balance=0)
        self.change("stop-debt-rule", id=account)
        self.assertEqual(self.data["entries"][second]["debt"], account)
        self.pay("2026-12-01")
        self.assertFalse(self.view()["entries"][0].get("debt"))
        with self.assertRaises(ValueError):
            self.change("debt-link", id=self.savings, booking=first)
        classic = self.loan(booking=first, interest=5000)
        self.assertEqual(self.view()["debts"][0]["remaining"], 970000)
        self.change("debt-link", id=account, booking=first)
        self.assertNotIn("interest", self.data["entries"][first])
        self.assertEqual(self.view()["debts"][0]["remaining"], 1000000)
        self.change("debt-link", id="", booking=second)
        self.change("debt-link", id=classic, booking=first, interest=5000)
        self.assertEqual(self.view()["wealth"][-1]["debt"], 1940000)
        self.change("account", id=account, role="other", name="Geändert", balance=0)

    def test_loan_account_and_classic_rule_conflict_needs_manual_choice(self):
        account = ledger.add_account(self.data, "Darlehen", "loan", -500000)
        self.loan(booking=self.pay("2026-10-01"), automatic=True, rateMilli=0)
        self.change("debt-link", id=account, booking=self.pay("2026-11-01"), automatic=True)
        self.pay("2026-12-01")
        view = self.view()
        self.assertTrue(view["entries"][0]["debtConflict"])
        self.assertEqual(view["wealth"][-1]["debt"], 1465000)

    def test_annuity_and_manual_corrections(self):
        first = self.pay("2026-01-01")
        key = self.loan(booking=first, rateMilli=6000, automatic=True, contains="Vertrag A")
        payments = [self.pay(f"2026-{month:02}-01") for month in range(2, 13)]
        v = self.view()
        loan = v["debts"][0]
        self.assertEqual([x["interest"] for x in loan["activity"][:3]], [5000, 4850, 4699])
        self.assertEqual(loan["remaining"], 629933)
        self.assertEqual(loan["repaid"] + loan["interest"], 420000)
        self.assertEqual(v["wealth"][-1]["net"], 550000 - 420000 - 629933)
        self.assertEqual(v["wealth"][0]["net"], 550000 - 35000 - 970000)
        self.change("debt-link", id=key, booking=payments[0], interest=4000)
        changed = self.view()["debts"][0]
        self.assertFalse(changed["activity"][1]["estimated"])
        self.assertEqual(changed["activity"][2]["interest"], 4695)
        self.change("stop-debt-rule", id=key)
        self.assertEqual(self.view()["debts"][0]["remaining"], changed["remaining"])
        self.pay("2026-12-20")
        self.assertEqual(len(self.view()["debts"][0]["activity"]), 12)

    def test_unknown_interest_and_special_payment(self):
        first = self.pay("2026-10-04")
        key = self.loan(booking=first, automatic=True, interest=5000)
        second = self.pay("2026-11-04")
        self.assertEqual(self.view()["debts"][0]["pending"], 1)
        self.assertEqual(self.view()["debts"][0]["remaining"], 970000)
        self.change("debt-link", id=key, booking=second, interest=0)
        self.assertEqual(self.view()["debts"][0]["remaining"], 935000)
        self.change("debt-link", id="", booking=second)
        self.assertEqual(self.view()["debts"][0]["remaining"], 970000)

    def test_contract_matching_and_rule_conflicts(self):
        self.loan(booking=self.pay("2026-08-03"), automatic=True, rateMilli=0, contains="Vertrag A")
        self.loan(booking=self.pay("2026-08-04", purpose="Vertrag B"), automatic=True,
                  rateMilli=0, contains="Vertrag B")
        self.pay("2026-09-04", purpose="Vertrag B")
        self.pay("2026-09-05", purpose="Vertrag A und Vertrag B")
        view = self.view()
        self.assertTrue(view["entries"][0]["debtConflict"])
        self.assertEqual([d["remaining"] for d in view["debts"]], [965000, 930000])

    def test_replacing_rule_does_not_remove_previous_payments(self):
        key = self.loan(booking=self.pay("2026-07-02"), automatic=True, rateMilli=0)
        previous = self.pay("2026-08-02")
        self.change("debt-link", id=key, booking=self.pay("2026-09-02", shop="Neue Bank"), automatic=True)
        self.pay("2026-10-02")
        self.pay("2026-10-02", shop="Neue Bank")
        v = self.view()
        self.assertEqual(v["debts"][0]["remaining"], 860000)
        self.assertEqual(self.data["entries"][previous]["debt"], key)
        self.assertFalse(v["entries"][1].get("debt"))

    def test_only_single_expenses_can_be_split(self):
        key = self.pay("2026-11-02")
        ledger.edit(self.data, key, dict(period="month"))
        matched = self.pay("2026-12-02")
        parts = [dict(category="Mobilität", amount=15000), dict(category="Lebensmittel", amount=20000)]
        with self.assertRaises(ValueError):
            self.change("split", id=matched, parts=parts)
        ledger.edit(self.data, key, dict(period="month", status="ignored"))
        self.change("split", id=key, parts=parts)
        self.assertEqual(len(self.data["entries"][key]["splits"]), 2)

    def test_no_double_interest_for_second_debit_and_no_negative_loan(self):
        first = self.pay("2026-12-01")
        key = self.loan(booking=first, automatic=True, rateMilli=6000)
        second = self.pay("2026-12-10", 1000000)
        loan = self.view()["debts"][0]
        self.assertEqual(loan["remaining"], 970000)
        self.assertTrue(loan["activity"][-1]["pending"])
        self.change("debt-link", id=key, booking=second, interest=0)
        loan = self.view()["debts"][0]
        self.assertEqual(loan["remaining"], 0)
        self.assertEqual(loan["activity"][-1]["extra"], 30000)

    def test_card_purchase_and_bank_debit_only_count_once(self):
        self.change("debt", kind="card", name="Karte", opening=0, start="2026-12-01", day=30, account=self.giro)
        key = next(iter(self.data["debts"]))
        self.change("card-purchase", id=key, date="2026-12-02", name="Laden", category="Lebensmittel", amount=6700)
        purchase = next(reversed(self.data["entries"]))
        before = self.view()
        self.assertEqual(before["balance"], 500000)
        self.assertEqual(before["spending"]["Lebensmittel"], 6700)
        self.assertEqual(before["wealth"][-1]["net"], 543300)
        self.assertEqual(before["forecast"]["events"][0]["cents"], -6700)
        self.assertEqual(before["forecast"]["events"][0]["account"], self.giro)
        payment = self.pay("2026-12-23", 6700)
        self.change("debt-link", id=key, booking=payment)
        after = self.view()
        self.assertEqual(after["wealth"][-1]["net"], 543300)
        self.assertEqual(after["balance"], 493300)
        self.assertEqual(sum(after["spending"].values()), 6700)
        self.assertEqual(after["debts"][0]["remaining"], 0)
        self.assertFalse(after["forecast"]["events"])
        self.change("delete-booking", id=purchase)
        self.assertEqual(self.view()["balance"], 493300)

    def test_split_reversible_and_cent_exact(self):
        key = self.pay("2026-12-21", 3345, shop="Laden")
        initial = self.view()
        fields = [dict(category="Mobilität", amount=1201), dict(category="Lebensmittel", amount=2144)]
        self.change("split", id=key, parts=fields)
        after = self.view()
        self.assertEqual(len(after["entries"]), 1)
        self.assertEqual(after["wealth"], initial["wealth"])
        self.assertEqual(after["spending"], {"Mobilität": 1201, "Lebensmittel": 2144})
        self.assertEqual(after["budgetHistory"][-1]["spent"], after["spending"])
        with self.assertRaises(ValueError):
            self.change("split", id=key, parts=fields + [dict(category="Freizeit", amount=1)])
        self.change("split", id=key, parts=[])
        self.assertEqual(self.view()["spending"], initial["spending"])

    def test_saved_report(self):
        self.change("report", **{"name": "Fahrten", "from": "2026-01-01", "to": "2026-12-20",
                                 "mode": "line", "category": "Mobilität"})
        report = self.view()["reports"][0]
        self.assertEqual(report["category"], "Mobilität")
        self.change("delete-report", id=report["id"])
        self.assertFalse(self.view()["reports"])

    def test_manual_balance_changes_only_affect_the_current_month(self):
        self.pay("2026-10-01", 10000)
        self.change("account", id=self.giro, name="Giro", role="budget", balance=410000)
        history = self.view()["wealth"]
        self.assertEqual([p["net"] for p in history], [540000, 540000, 460000])
        self.assertEqual([p["reserves"] for p in history], [50000] * 3)
