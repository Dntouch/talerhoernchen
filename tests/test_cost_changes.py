"""Synthetic recurring debits, independent contracts and explicitly approved rates."""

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

NOW = date(2026, 12, 27)


class CostChangeTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.key = ledger.add_account(self.data, "Giro", "budget", 250000)
        self.data["budgets"]["2026-12"] = dict(income=300000, fixed=5000, housing=15000, limits={"Energie": 7000})

    def add(self, day, amount, name="Stadtwerke", purpose="Abschlag", peer="DEST", account=None):
        row = (day, name, purpose, -amount, "", peer)
        ledger.ingest(self.data, account or self.key, 250000, [row], source="csv")
        return next(reversed(self.data["entries"]))

    def view(self, day=NOW):
        return ledger.overview(self.data, day)

    def decide(self, item, decision="confirm", day=NOW):
        ledger.change(self.data, "cost-change", dict(item, decision=decision), day)

    def test_confirm_new_price_using_original_contract_and_next_due_date(self):
        anchor = self.add("2026-09-07", 7000)
        self.add("2026-10-07", 7000)
        previous = self.add("2026-11-07", 7000)
        ledger.edit(self.data, anchor, dict(period="month"))
        ledger.change(self.data, "series-end", dict(id=anchor, last=previous, mode="date", endDate="2027-03-31"), NOW)
        increased = self.add("2026-12-09", 8500)
        original = deepcopy(self.data)
        before = self.view()
        alert, = before["costChanges"]
        self.assertEqual(self.data, original)
        self.assertEqual((alert["id"], alert["previous"], alert["delta"], alert["annual"]),
                         (increased, previous, 1500, 18000))
        self.assertTrue(alert["confirmed"])
        self.assertFalse(alert["linked"])
        self.assertTrue(before["forecast"]["events"][0]["overdue"])
        self.decide(alert)
        after = self.view()
        self.assertFalse(after["costChanges"])
        self.assertEqual(after["balance"], before["balance"])
        self.assertEqual(self.data["entries"], original["entries"])
        self.assertEqual(self.data["budgets"], original["budgets"])
        self.assertEqual({row["series"] for row in after["entries"]}, {anchor})
        self.assertEqual(after["series"][0]["endDate"], "2027-03-31")
        self.assertEqual([(e["date"], e["cents"]) for e in after["forecast"]["events"]],
                         [(f"2027-0{m}-07", -8500) for m in (1, 2, 3)])
        self.assertEqual(after["budgetHistory"][-2]["spent"]["housing"], 7000)
        self.assertEqual(after["budgetHistory"][-1]["spent"]["Energie"], 8500)
        # Re-saving a recurrence and a second increase both keep prior instalments.
        ledger.edit(self.data, increased, dict(period="month", anchor=anchor))
        self.add("2027-01-07", 8500)
        self.assertFalse(self.view(date(2027, 1, 9))["costChanges"])
        self.add("2027-02-07", 10000)
        day = date(2027, 2, 8)
        next_alert, = self.view(day)["costChanges"]
        self.decide(next_alert, day=day)
        final = self.view(day)
        self.assertEqual(final["series"][0]["count"], 6)
        self.assertEqual(final["forecast"]["events"][0]["cents"], -10000)
        self.assertFalse(final["costChanges"])

    def test_reduction_clears_old_due_date_and_can_rise_again(self):
        anchor = self.add("2026-10-07", 8500)
        self.add("2026-11-07", 8500)
        ledger.edit(self.data, anchor, dict(period="month"))
        first = self.add("2026-12-07", 7000)
        before = deepcopy(self.data)
        item, = self.view()["costChanges"]
        self.assertEqual((item["id"], item["delta"], item["annual"]), (first, -1500, -18000))
        self.assertFalse(item["linked"])
        self.assertEqual(self.data, before)
        self.decide(item)
        updated = self.view()
        self.assertFalse(updated["costChanges"])
        self.assertEqual(self.data["entries"], before["entries"])
        self.assertEqual(self.data["budgets"], before["budgets"])
        event = updated["forecast"]["events"][0]
        self.assertEqual((event["date"], event["cents"], event["overdue"]), ("2027-01-07", -7000, False))
        self.add("2027-01-07", 8500)
        day = date(2027, 1, 9)
        rise, = self.view(day)["costChanges"]
        self.assertEqual((rise["previous"], rise["delta"]), (first, 1500))
        self.decide(rise, day=day)
        self.assertEqual(self.view(day)["series"][0]["count"], 4)
        self.assertEqual(self.view(day)["forecast"]["events"][0]["cents"], -8500)

    def test_mixed_changes_sorted_by_magnitude_and_dismissed_independently(self):
        for month in (10, 11, 12):
            self.add(f"2026-{month}-07", 7000 if month == 12 else 8500)
            self.add(f"2026-{month}-10", 1599 if month == 12 else 1299, "Netflix")
        drop, rise = self.view()["costChanges"]
        self.assertEqual((drop["annual"], rise["annual"]), (-18000, 3600))
        self.decide(drop, "dismiss")
        self.assertEqual(self.view()["costChanges"], [rise])
        self.assertFalse(self.data["series"])

    def test_inferred_subscription_persists_until_reviewed_even_when_repeated(self):
        self.add("2026-09-30", 1299, "Netflix")
        self.add("2026-10-31", 1299, "Netflix")
        first = self.add("2026-11-30", 1599, "Netflix")
        last = self.add("2026-12-26", 1599, "Netflix")
        alert, = self.view()["costChanges"]
        self.assertFalse(alert["confirmed"])
        self.assertEqual((alert["id"], alert["last"], alert["count"], alert["annual"]), (first, last, 2, 3600))
        self.decide(alert)
        view = self.view()
        self.assertEqual(view["series"][0]["count"], 4)
        self.assertEqual(view["forecast"]["events"][0]["cents"], -1599)
        self.assertFalse(view["costChanges"])

    def test_dismiss_is_specific_to_a_change_and_rejects_stale_requests(self):
        self.add("2026-09-01", 1000)
        self.add("2026-10-01", 1000)
        self.add("2026-11-01", 1200)
        old, = self.view(date(2026, 11, 3))["costChanges"]
        self.add("2026-12-01", 1200)
        before = deepcopy(self.data)
        with self.assertRaises(ValueError):
            self.decide(old)
        self.assertEqual(self.data, before)
        new, = self.view()["costChanges"]
        self.decide(new, "dismiss")
        self.assertFalse(self.view()["costChanges"])
        self.assertEqual(self.data["series"], before["series"])
        with self.assertRaises(ValueError):
            self.decide(new)
        self.add("2027-01-01", 1200)
        self.assertFalse(self.view(date(2027, 1, 10))["costChanges"])
        self.add("2027-02-01", 1300)
        new, = self.view(date(2027, 2, 2))["costChanges"]
        self.assertEqual(new["delta"], 100)

    def test_supported_frequencies_and_small_changes_inside_existing_tolerance(self):
        for period, date_before, factor in (
            ("week", "2026-12-17", 52), ("month", "2026-11-24", 12),
            ("quarter", "2026-09-24", 4), ("half", "2026-06-24", 2), ("year", "2025-12-24", 1),
        ):
            for delta in (125, -50):
                with self.subTest(period=period, delta=delta):
                    self.setUp()
                    anchor = self.add(date_before, 10000)
                    ledger.edit(self.data, anchor, dict(period=period))
                    self.add("2026-12-24", 10000 + delta)
                    alert, = self.view()["costChanges"]
                    self.assertEqual((alert["period"], alert["linked"], alert["annual"]), (period, True, delta * factor))
                    self.decide(alert)
                    self.assertFalse(self.view()["costChanges"])

    def test_yearly_insurance_with_only_one_previous_premium(self):
        for year, amount in [(2025, 55000), (2026, 58400)]:
            key = self.add(f"{year}-12-02", amount, "Versicherung", "Police 9123")
            ledger.edit(self.data, key, dict(category="Versicherungen"))
        item, = self.view()["costChanges"]
        self.assertEqual((item["period"], item["annual"], item["confirmed"]), ("year", 3400, False))
        self.decide(item)
        event = self.view()["forecast"]["events"][0]
        self.assertEqual((event["date"], event["cents"]), ("2027-12-02", -58400))

    def test_unrelated_debits_are_not_price_changes(self):
        for reason in ("small drop", "cents", "variable", "duplicate", "gap", "peer", "other", "transfer", "income",
                       "special", "split", "ignored", "ended", "contract", "wrong day", "stale", "shopping"):
            with self.subTest(reason=reason):
                self.setUp()
                self.add("2026-10-10", 1200 if reason == "variable" else 1000)
                anchor = self.add("2026-11-10" if reason != "gap" else "2026-09-10", 1000)
                if reason == "duplicate":
                    self.add("2026-12-10", 1000)
                if reason == "ignored":
                    ledger.edit(self.data, anchor, dict(period="month", status="ignored"))
                if reason == "ended":
                    ledger.edit(self.data, anchor, dict(period="month"))
                    ledger.change(self.data, "series-end", dict(id=anchor, last=anchor, mode="now"), date(2026, 11, 20))
                account = ledger.add_account(self.data, "Ausweichkonto", "budget", 0) if reason == "other" else self.key
                amount = {"small drop": 951, "cents": 1049, "income": -1200}.get(reason, 1200)
                new = self.add("2026-12-20" if reason == "wrong day" else "2026-12-10", amount,
                               purpose="Vertrag 77" if reason == "contract" else "Abschlag",
                               peer="OTHER" if reason == "peer" else "DEST", account=account)
                row = self.data["entries"][new]
                if reason == "transfer":
                    row["category"] = "Umbuchung"
                if reason == "shopping":
                    row["category"] = "Lebensmittel"
                if reason == "special":
                    row["oneOff"] = True
                if reason == "split":
                    ledger.change(self.data, "split", dict(id=new, parts=[
                        dict(category="Lebensmittel", amount=600), dict(category="Drogerie", amount=600)]), NOW)
                self.assertFalse(self.view(date(2027, 5, 1) if reason == "stale" else NOW)["costChanges"])

    def test_two_contracts_of_same_provider_and_duplicate_import(self):
        for month in (10, 11, 12):
            first = self.add(f"2026-{month}-10", 7000 if month != 12 else 8500, purpose=f"VK 100 Strom {month}")
            self.add(f"2026-{month}-10", 6000, purpose=f"VK 200 Gas {month}")
        self.assertFalse(self.view()["costChanges"])
        ledger.change(self.data, "edit", dict(id=first, category="Energie", categoryScope="all",
                                             assignmentPurpose="VK 100"), NOW)
        item, = self.view()["costChanges"]
        self.assertEqual(item["delta"], 1500)
        self.add("2026-12-10", 8500, purpose="VK 100 Strom 12")
        self.assertEqual(self.view()["costChanges"], [item])
        self.decide(item)
        self.assertEqual(next(s for s in self.view()["series"] if s["id"] == item["anchor"])["count"], 3)

    def test_decision_is_saved_in_vault_and_amount_is_derived_from_bookings(self):
        with tempfile.TemporaryDirectory() as root, patch.object(ledger, "today", return_value=NOW):
            headers = {"X-Talerhoernchen": "1"}
            for create in (True, False):
                client = app.create_app(root, demo=False, local=True).test_client()

                def post(path, **values):
                    return client.post("/api/" + path, json=values, headers=headers)

                headers["X-Vault"] = post("unlock", password="Lokaler Testhaushalt", create=create).json["token"]
                if create:
                    post("account", name="Giro", role="budget", balance=70000)
                    account = post("state").json["accounts"][0]["id"]
                    for month in (10, 11, 12):
                        post("booking", account=account, date=f"2026-{month}-02", name="Strom", purpose="Rate",
                             cents=-7000 if month < 12 else -8500)
                    item, = post("state").json["costChanges"]
                    result = post("cost-change", **dict(item, delta=999999, decision="confirm"))
                    self.assertEqual(result.status_code, 200)
                view = post("state").json
                self.assertFalse(view["costChanges"])
                self.assertEqual(view["forecast"]["events"][0]["cents"], -8500)
                post("lock")
