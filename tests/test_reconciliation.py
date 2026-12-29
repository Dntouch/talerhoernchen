"""Reconcile synthetic statements against actual postings, before budget allocations."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import ledger
import reconciliation


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.key = ledger.add_account(self.data, "Giro", "budget", 150000)

    def observe(self, day, balance, key=None):
        ledger.observe_balance(self.data, key or self.key, balance, "csv", day, "2026-12-27T09:00:00")

    def status(self):
        return reconciliation.summaries(self.data)[self.key]

    def test_intervals_remain_open_until_the_missing_posting_is_imported(self):
        self.observe("2026-12-20", 150000)
        rows = [
            ("2026-12-20", "Vorher", "", -1234, ""),
            ("2026-12-21", "Firma", "Gehalt", 250000, ""),
            ("2026-12-22", "Vermieter", "Miete", -95000, ""),
            ("2026-12-23", "Bank", "Rate", -15000, ""),
            ("2026-12-24", "Markt", "", -8000, ""),
            ("2026-12-25", "Energie", "", -12000, ""),
            ("2026-12-26", "Später", "", 101, ""),
        ]
        ledger.ingest(self.data, self.key, 265000, rows, source="fints", asof="2026-12-25")
        check = self.status()["latest"]
        self.assertEqual((check["count"], check["incoming"], check["outgoing"]), (5, 250000, 130000))
        self.assertEqual((check["expected"], check["difference"]), (270000, -5000))
        self.observe("2026-12-26", 265101)
        result = self.status()
        self.assertEqual(result["status"], "difference")
        self.assertEqual(result["latest"]["difference"], 0)
        self.assertEqual(result["earlier"], [check])
        extra = ("2026-12-23", "Apotheke", "", -5000, "")
        self.assertEqual(ledger.ingest(self.data, self.key, 0, [*rows, extra], source="csv"), 1)
        self.assertEqual(self.status()["status"], "matched")
        self.assertEqual(self.status()["earlier"], [])
        self.assertEqual(self.data["accounts"][self.key]["balance"], 265101)

    def test_same_day_is_a_replacement_and_no_date_is_not_confirmation(self):
        self.observe("2026-12-20", 150000)
        self.observe("2026-12-20", 150005)
        self.assertEqual(self.status()["status"], "initial")
        self.observe("2026-12-22", 150000)
        self.assertEqual(self.status()["latest"]["difference"], -5)
        self.observe("2026-12-22", 150005)
        self.assertEqual(self.status()["status"], "matched")
        ledger.ingest(self.data, self.key, 0, [("2026-12-23", "Neu", "", 40, "")], source="csv")
        self.assertEqual(self.status()["status"], "outdated")
        self.observe("", 150045)
        self.assertEqual(self.status()["status"], "undated")
        ledger.ingest(self.data, self.key, 1, [], source="fints", asof="2026-12-21")
        self.assertEqual(self.data["accounts"][self.key]["balance"], 150045)
        self.observe("2026-12-23", 150045)
        self.assertEqual(self.status()["status"], "matched")

    def test_legacy_bank_balance_and_duplicate_clues(self):
        account = self.data["accounts"][self.key]
        ledger.record_balance(account, 150000, "csv", "2026-12-20", "2026-12-21T11:00:00")
        self.assertNotIn("balanceChecks", self.data)
        ledger.change(self.data, "booking", dict(account=self.key, date="2026-12-22", name="Markt",
                                                purpose="Einkauf", cents=-1100), date(2026, 12, 22))
        self.assertEqual(reconciliation.history(self.data, account), {"2026-12-20": dict(balance=150000)})
        row = ("2026-12-22", "Markt", "Kartenzahlung", -1100, "")
        ledger.ingest(self.data, self.key, 148900, [row], source="fints", asof="2026-12-25")
        check = self.status()["latest"]
        self.assertEqual(check["difference"], 1100)
        self.assertEqual(check["gap"], dict(first="2026-12-23", last="2026-12-25"))
        self.assertTrue(check["similar"][0]["manual"])
        self.assertTrue(check["similar"][0]["changed"])
        self.assertEqual(len(self.data["entries"]), 2)

    def test_manual_start_includes_opening_day_and_needs_independent_confirmation(self):
        fields = dict(name="Bar", role="other", balance=10000)
        ledger.change(self.data, "account", fields, date(2026, 12, 20))
        key = next(reversed(self.data["accounts"]))
        ledger.change(self.data, "booking", dict(account=key, date="2026-12-20", name="Markt",
                                                purpose="", cents=-300), date(2026, 12, 21))
        self.assertEqual(reconciliation.summaries(self.data)[key]["status"], "initial")
        ledger.change(self.data, "account", dict(fields, id=key, balance=9700, verified=True), date(2026, 12, 22))
        check = reconciliation.summaries(self.data)[key]
        self.assertEqual(check["status"], "matched")
        self.assertEqual(check["latest"]["count"], 1)

    def test_transfer_card_split_and_loan_count_only_actual_account_movements(self):
        reserve = ledger.add_account(self.data, "Sparen", "reserve", 2000)
        self.observe("2026-12-01", 150000)
        self.observe("2026-12-01", 2000, reserve)
        current = date(2026, 12, 27)

        def change(action, **fields):
            ledger.change(self.data, action, fields, current)

        def pay(name, amount, key=self.key):
            change("booking", account=key, date="2026-12-20", name=name, purpose="", cents=amount)
            return next(reversed(self.data["entries"]))

        pay("Umbuchung", -3000)
        pay("Umbuchung", 3000, reserve)
        change("split", id=pay("Markt", -3345), parts=[
            dict(category="Mobilität", amount=1201), dict(category="Lebensmittel", amount=2144)])
        change("debt", kind="card", name="Karte", opening=0, start="2026-12-01", day=30, account=self.key)
        card = next(iter(self.data["debts"]))
        change("card-purchase", id=card, date="2026-12-02", name="Laden", category="Lebensmittel", amount=6700)
        change("debt-link", id=card, booking=pay("Abrechnung", -6700))
        change("debt", kind="loan", name="Auto", opening=1000000, start="2026-01-01",
               booking=pay("Rate", -35000), interest=5000)
        self.observe("2026-12-27", 101955)
        self.observe("2026-12-27", 5000, reserve)
        results = ledger.overview(self.data, current)["reconciliations"]
        self.assertEqual(results[self.key]["status"], "matched")
        self.assertEqual(results[self.key]["latest"]["count"], 4)
        self.assertEqual(results[reserve]["status"], "matched")
        self.assertEqual(results[reserve]["latest"]["incoming"], 3000)
