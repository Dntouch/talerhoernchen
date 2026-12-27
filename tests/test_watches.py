"""Watch changes, pending alerts and deduplication across payment sources."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import ledger

NOW = date(2026, 12, 27)


class WatchTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        # Simulate a vault from before watches were introduced.
        del self.data["watches"]
        self.main = ledger.add_account(self.data, "Giro", "budget", 5000)
        self.other = ledger.add_account(self.data, "Zweitkonto", "other", 0)
        self.original = self.ingest("Test-Laden GmbH", purpose="Vertrag 76-A", peer="DE00TEST")

    def ingest(self, name, *, purpose="", peer="", amount=-500, account=None):
        rows = [("2026-12-10", name, purpose, amount, "ref", peer)]
        added = []
        ledger.ingest(self.data, account or self.main, 5000, rows, source="fints", added=added)
        return added[0]

    def change(self, action, **fields):
        ledger.change(self.data, action, fields, NOW)

    def watch(self, *kinds, **changes):
        self.change("edit", id=self.original["id"], watch=dict(add=list(kinds), **changes))

    def test_only_new_payments_and_review_is_independent_of_watch(self):
        self.assertEqual(ledger.overview(self.data, NOW)["watches"], [])
        self.watch("name", "peer")
        self.watch("name")
        state = ledger.overview(self.data, NOW)
        self.assertEqual(len(state["watches"]), 2)
        self.assertNotIn("watchAlert", state["entries"][0])
        self.assertNotIn("watchIds", self.original)
        self.assertNotIn("watchAlert", self.ingest("Test-Laden GmbH Süd"))
        self.assertNotIn("watchAlert", self.ingest("Test-Laden GmbH", amount=0))
        by_name = self.ingest("Test LADEN gmbh", amount=3, account=self.other)
        self.assertEqual(by_name["watchAlert"]["kind"], "name")
        changed = self.ingest("Neuer Name", peer="de00 test")
        self.assertEqual(changed["watchAlert"]["kind"], "peer")
        both = self.ingest("Test-Laden GmbH", peer="DE00TEST")
        state = ledger.overview(self.data, NOW)
        self.assertEqual(len(state["entries"][0]["watchIds"]), 2)
        self.assertEqual(sum("watchAlert" in r for r in state["entries"]), 3)
        self.change("edit", id=both["id"], note="Prüfen")
        self.assertIn("watchAlert", both)
        self.change("edit", id=both["id"], reviewAlert=True)
        self.assertNotIn("watchAlert", both)
        newer = self.ingest("Test-Laden GmbH", amount=-100)
        self.change("review-alerts", through=state["sequence"])
        self.assertIn("watchAlert", newer)
        self.assertNotIn("watchAlert", changed)
        self.assertNotIn("watchAlert", by_name)
        self.watch(remove=[w["id"] for w in state["watches"]])
        self.assertNotIn("watchAlert", self.ingest("Test-Laden GmbH", peer="DE00TEST", amount=-7))
        self.assertIn("watchAlert", newer)
        self.assertNotIn("watchIds", ledger.overview(self.data, NOW)["entries"][1])

    def test_specific_purpose_and_manual_booking_deletion(self):
        self.watch("purpose", purpose="76 A")
        self.assertNotIn("watchAlert", self.ingest("Test-Laden GmbH", purpose="Vertrag 77-A"))
        self.change(
            "booking",
            name="PayPal",
            purpose="Einzug 76-a Test",
            date="2026-11-25",
            account=self.main,
            cents=-101,
        )
        manual = next(reversed(self.data["entries"].values()))
        self.assertEqual(manual["watchAlert"]["value"], "76 A")
        self.change("delete-booking", id=manual["id"])
        self.assertFalse(any("watchAlert" in r for r in self.data["entries"].values()))
        self.assertEqual(len(self.data["watches"]), 1)

    def test_merchant_group_follows_rules_without_retroactive_alerts(self):
        self.change("rule", name="Beispiel", retro=True, conditions=[dict(field="name", value="Laden")])
        self.watch("shop")
        other = self.ingest("Neuer Laden")
        self.assertEqual(other["watchAlert"]["value"], "Beispiel")
        self.change("delete-rule", id=next(iter(self.data["rules"])))
        state = ledger.overview(self.data, NOW)
        self.assertFalse(any(r.get("watchIds") for r in state["entries"]))
        self.assertNotIn("watchAlert", self.original)
        self.assertIn("watchAlert", other)
        self.assertNotIn("watchAlert", self.ingest("Dritter Laden"))
        self.change("delete-watch", id=state["watches"][0]["id"])
        self.assertEqual(self.data["watches"], {})

    def test_invalid_or_unrelated_selection(self):
        for kind, purpose in [("purpose", ""), ("purpose", "fremd"), ("purpose", "!!!"), ("id", "")]:
            with self.subTest(kind=kind, purpose=purpose), self.assertRaises(ValueError):
                self.watch(kind, purpose=purpose)
        self.watch("name")
        unrelated = self.ingest("Anderer Laden")
        with self.assertRaises(ValueError):
            self.change("edit", id=unrelated["id"], watch=dict(remove=list(self.data["watches"])))
