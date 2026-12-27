"""Purely offline tests. No bank credentials or network connections."""

import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import bank
import demo
import ledger
import planning
from vault import Vault, VaultError


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.a = ledger.add_account(self.data, "Giro", "budget", 50000, "DE111")
        self.b = ledger.add_account(self.data, "Tagesgeld", "reserve", 10000, "DE222")

    def book(self, day, cents=-1200, name="Test Shop", text="Kino", peer=""):
        ledger.ingest(self.data, self.a, 50000, [(day, name, text, cents, "", peer)])
        return next(reversed(self.data["entries"]))

    def view(self):
        return ledger.overview(self.data, demo.DAY)

    def test_demo_matches_plan(self):
        d = ledger.overview(demo.example(), demo.DAY)
        plan = d["plan"]
        self.assertEqual(d["suggested"]["samples"], 12)
        self.assertEqual(plan["limits"], d["suggested"]["limits"])
        self.assertEqual(plan["income"], 550000)
        self.assertEqual(
            plan["income"]
            - plan["fixed"]
            - plan["housing"]
            - sum(plan["limits"].values())
            - sum(g["monthly"] for g in d["goals"]),
            40000,
        )
        self.assertEqual(sum(plan["limits"].values()) - sum(d["spending"].values()), 37000)
        self.assertEqual(d["forecast"]["points"][4]["balance"], 62000)
        self.assertEqual(d["stats"][-1]["total"], 60000)
        self.assertEqual(d["stats"][-1]["reserve"], 35000)
        self.assertEqual([x["period"] for x in d["series"] if x["status"] == "suggested"], ["quarter"])

    def test_idempotent_overlapping_import_keeps_twins_and_edits(self):
        item = ("2026-12-01", "Bäcker", "Brot", -345, "")
        self.assertEqual(ledger.ingest(self.data, self.a, 1000, [item, item]), 2)
        key = next(iter(self.data["entries"]))
        ledger.edit(self.data, key, {"category": "Frühstück"})
        self.assertEqual(ledger.ingest(self.data, self.a, 2000, [item, item]), 0)
        self.assertEqual(self.data["entries"][key]["category"], "Frühstück")
        self.assertEqual(len(self.data["entries"]), 2)
        self.assertEqual(self.view()["balance"], 2000)
        self.assertEqual(ledger.ingest(self.data, self.b, 0, [item]), 1)

    def test_rule_priority_and_exceptions(self):
        key = self.book("2026-12-15")
        self.book("2026-12-16", text="Treffer")
        self.book("2026-12-17", name="Alternative")
        self.book("2026-12-18", name="Andere")
        self.book("2026-12-19", text="Treffer", cents=1500)
        rule = dict(
            name="Kinohaus",
            category="Freizeit",
            retro=True,
            conditions=[
                dict(field="name", value="Test"),
                dict(field="purpose", value="Treffer", join="and"),
                dict(field="direction", value="out", join="and"),
                dict(field="name", value="Alternative"),
            ],
        )
        self.assertEqual(len(ledger.preview(self.data, rule)), 2)
        ledger.save_rule(self.data, rule)
        ledger.edit(self.data, key, dict(category="Persönlich"))
        ledger.save_rule(
            self.data,
            dict(
                name="Laden",
                category="Mobilität",
                retro=True,
                conditions=[dict(field="exact", value="Test Shop")],
            ),
        )
        v = self.view()["entries"]
        self.assertEqual(v[-1]["category"], "Persönlich")
        self.assertEqual(v[-2]["category"], "Mobilität")
        self.assertEqual(v[-3]["shop"], "Kinohaus")

    def test_no_retroactive_changes(self):
        self.book("2026-12-01")
        rule = dict(name="Laden", category="Baumarkt", conditions=[dict(field="name", value="Test")])
        ledger.save_rule(self.data, rule)
        self.book("2026-12-02")
        rule.update(id=next(iter(self.data["rules"])), category="Freizeit")
        ledger.save_rule(self.data, rule)
        self.book("2026-12-03")
        self.assertEqual([r["category"] for r in self.view()["entries"]], ["Freizeit", "Baumarkt", ""])

    def test_own_transfer_only_counts_savings_once(self):
        self.book("2026-12-01", name="Mia", peer="DE222")
        ledger.ingest(self.data, self.b, 1200, [("2026-12-01", "Giro", "", 1200, "", "DE111")])
        self.assertEqual([x["category"] for x in self.view()["entries"]], ["Umbuchung"] * 2)
        planning.save_goal(
            self.data, dict(name="Mia", kind="plan", rate=1200, account=self.b, match="Mia"), demo.DAY
        )
        v = self.view()
        self.assertFalse(v["spending"])
        self.assertEqual(v["stats"][-1]["total"], 1200)
        self.assertEqual(v["stats"][-1]["income"], 0)
        self.assertEqual(v["goals"][0]["open"], 0)

    def test_recurrence_and_rejection(self):
        for day in ("2026-10-31", "2026-11-30", "2026-12-27"):
            self.book(day)
        g = self.view()["series"][0]
        self.assertEqual(g["period"], "month")
        self.assertEqual(g["status"], "suggested")
        self.assertFalse(self.view()["forecast"]["events"])
        ledger.edit(self.data, g["id"], dict(period=g["period"], status="ignored"))
        self.assertFalse(self.view()["series"])

    def test_month_end_and_leap_year(self):
        self.assertEqual(ledger.shift(date(2024, 2, 29), "year"), date(2025, 2, 28))
        self.assertEqual(ledger.shift(date(2026, 1, 31), "month", 2), date(2026, 3, 31))

    def test_reserve_catchup_virtual_and_separate(self):
        g = dict(name="Auto", kind="reserve", due="2027-03-01", target=60000, day=28)
        planning.save_goal(self.data, g, demo.DAY)
        goal = self.view()["goals"][0]
        self.assertEqual(goal["monthly"], 20000)
        self.assertFalse(any(x["kind"] == "saving" for x in self.view()["forecast"]["events"]))
        planning.save_goal(self.data, dict(g, id=goal["id"], account=self.b), demo.DAY)
        self.assertEqual(self.view()["forecast"]["events"][0]["cents"], -20000)
        ledger.change(
            self.data, "movement", dict(goal=goal["id"], date="2026-12-15", cents=20000), demo.DAY
        )
        self.assertEqual(self.view()["goals"][0]["open"], 0)

    def test_linked_bill_not_counted_twice(self):
        anchor = self.book("2026-01-02", cents=-60000)
        ledger.edit(self.data, anchor, dict(period="year"))
        planning.save_goal(
            self.data,
            dict(name="Auto", kind="reserve", due="2027-01-02", target=60000, bill=anchor),
            demo.DAY,
        )
        result = self.view()["forecast"]["events"]
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["cents"], -60000)

    def test_virtual_reserve_released_when_due(self):
        planning.save_goal(
            self.data,
            dict(name="Verein", kind="reserve", due="2026-12-29", target=30000, opening=30000),
            demo.DAY,
        )
        points = self.view()["forecast"]["points"]
        self.assertEqual(points[0]["balance"] - points[0]["reserved"], 20000)
        self.assertEqual(points[2]["balance"], 20000)
        self.assertEqual(points[2]["reserved"], 0)

    def test_reject_unsafe_logo(self):
        with self.assertRaises(ValueError):
            ledger.save_rule(
                self.data,
                dict(
                    name="a",
                    conditions=[dict(field="name", value="x")],
                    logo="https://invalid.example/pixel",
                ),
            )

    def test_external_child_plan(self):
        fields = dict(
            name="Sparen Leo",
            kind="plan",
            rate=10000,
            account="external",
            day=29,
            match="Kinderkonto Leo",
        )
        for invalid in [dict(match="---"), dict(account=self.a)]:
            with self.assertRaises(ValueError):
                planning.save_goal(self.data, {**fields, **invalid}, demo.DAY)
        planning.save_goal(self.data, fields, demo.DAY)
        self.assertEqual(self.view()["forecast"]["events"][0]["cents"], -10000)
        self.book("2026-12-24", -9000, "Musterbank", "Dauerauftrag Kinderkonto Leo")
        v = self.view()
        self.assertEqual(v["forecast"]["events"][0]["cents"], -1000)
        self.assertEqual(v["stats"][-1]["plan"], 9000)
        self.assertFalse(v["spending"])
        self.assertEqual(len(v["stats"]), 36)

    def test_delete_manual_bill_keeps_reserve(self):
        account = ledger.add_account(self.data, "Bargeld", "budget", 13000)
        ledger.change(
            self.data,
            "booking",
            dict(account=account, name="Verein", purpose="Jahr", date="2026-02-01", cents=-7500),
            demo.DAY,
        )
        key = next(iter(self.data["entries"]))
        ledger.edit(self.data, key, dict(period="year"))
        planning.save_goal(
            self.data,
            dict(name="Verein", kind="reserve", bill=key, target=7500, due="2027-02-01"),
            demo.DAY,
        )
        ledger.change(self.data, "delete-booking", dict(id=key), demo.DAY)
        v = self.view()
        self.assertEqual(v["balance"], 63000)
        self.assertEqual(v["goals"][0]["bill"], "")
        self.assertFalse(self.data["series"])
        self.assertEqual(len(v["forecast"]["events"]), 1)

    def test_paypal_uses_merchant_in_description(self):
        self.book("2026-12-01", name="PayPal Europe", text="PAYPAL *SPOTIFY")
        item = self.view()["entries"][0]
        self.assertEqual(
            (item["shop"], item["category"], item["logo"]), ("Spotify", "Freizeit", "spotify")
        )

    def test_future_assignments_keep_exceptions(self):
        key = self.book("2026-10-01", name="Brot & Co.")
        ledger.change(
            self.data,
            "edit",
            dict(id=key, shop="Bäckerei", category="Lebensmittel", remember=True),
            demo.DAY,
        )
        self.book("2026-11-02", name="Brot & Co.")
        self.book("2026-12-01", name="Brot & Co.", cents=2000)
        rows = self.view()["entries"]
        self.assertEqual(rows[1]["shop"], "Bäckerei")
        self.assertEqual(rows[0]["category"], "Einkommen")
        self.assertEqual(rows[2]["category"], "Lebensmittel")


class VaultTests(unittest.TestCase):
    def test_encrypted_authenticated_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "a.vault"
            v = Vault(path)
            secret = "Nur ein Testpasswort!"
            initial = {"login": "Private Login", "category": "Testwert"}
            v.open(secret, initial)
            first = path.read_bytes()
            v.save(initial)
            blob = path.read_bytes()
            self.assertNotEqual(first, blob)
            for value in [secret, *initial.values()]:
                self.assertNotIn(value.encode(), blob)
            self.assertEqual([path], list(path.parent.iterdir()))
            v.lock()
            with self.assertRaises(VaultError):
                v.open(secret, {})
            with self.assertRaises(VaultError):
                v.open("Passwort falsch")
            self.assertIsNone(v.data)
            v.open(secret)
            self.assertEqual(v.data, initial)
            v.lock()
            path.write_bytes(blob[:-1] + bytes([blob[-1] ^ 1]))
            with self.assertRaises(VaultError):
                v.open(secret)

    def test_ingress_idle_and_no_finance_access(self):
        with tempfile.TemporaryDirectory() as root:
            server = app.create_app(root, demo=False)
            client = server.test_client()
            self.assertEqual(client.get("/").status_code, 403)
            client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
            self.assertEqual(client.post("/api/state", json={}).status_code, 403)
            headers = {"X-Talerhoernchen": "1", "X-Remote-User-Id": "user"}

            def post(path, **values):
                return client.post("/api/" + path, json=values, headers=headers)

            self.assertEqual(post("state").status_code, 401)
            headers["X-Vault"] = post("unlock", password="Langer Testwert", create=True).json["token"]
            self.assertEqual(post("sync").status_code, 403)
            self.assertEqual(post("state").status_code, 200)
            headers["X-Remote-User-Id"] = "other"
            self.assertEqual(post("state").status_code, 401)
            headers["X-Remote-User-Id"] = "user"
            server.extensions["active"].expires = 0
            self.assertEqual(post("state").status_code, 401)
            self.assertIsNone(server.extensions["active"].vault.key)

    def test_separate_demo(self):
        with tempfile.TemporaryDirectory() as root:
            server = app.create_app(root, demo=True, local=True, fints=True)
            client = server.test_client()
            self.assertFalse(client.get("/api/info").json["fints"])
            for route in ["sync", "select"]:
                self.assertEqual(
                    client.post("/api/" + route, json={}, headers={"X-Talerhoernchen": "1"}).status_code,
                    403,
                )
            self.assertEqual(list(Path(root).iterdir()), [])


class AdapterTests(unittest.TestCase):
    def test_fictional_statement(self):
        amount = SimpleNamespace(amount=Decimal("-1.37"), currency="EUR")
        row = {
            "amount": amount,
            "entry_date": date(2026, 10, 1),
            "applicant_name": "Laden",
            "purpose": "Kauf",
        }
        with patch.object(bank, "FinTS3PinTanClient") as factory:
            client = factory.return_value
            client.get_tan_mechanisms.return_value = {"940": None}
            client.init_tan_response = None
            client.get_sepa_accounts.return_value = [SimpleNamespace(iban="DEMO")]
            client.get_balance.return_value = SimpleNamespace(amount=amount)
            client.get_transactions.return_value = [SimpleNamespace(data=row)]
            result = bank.read_dkb(
                "test", "fake", "test", 90, lambda _: None, lambda _: {"DEMO": "budget"}
            )
            self.assertEqual(
                result[0][:-1],
                ("DEMO", "budget", -137, [("2026-10-01", "Laden", "Kauf", -137, "", "")], ""),
            )
            self.assertFalse(client.get_transactions.call_args.kwargs["include_pending"])

    def test_foreign_currency(self):
        with self.assertRaises(bank.BankError):
            bank.cents(SimpleNamespace(amount=1, currency="USD"))
