"""Fictional statements and local FinTS doubles. No network or banking secrets."""

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from werkzeug.exceptions import Conflict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import bank
import banks
import dkb_csv
import ledger

NOW = date(2026, 12, 27)
ACCOUNT = "DE00" + "0" * 18
VR = (
    "Bezeichnung Auftragskonto;IBAN Auftragskonto;Buchungstag;Valutadatum;Name Zahlungsbeteiligter;IBAN Zahlungsbeteiligter;Buchungstext;Verwendungszweck;Betrag;Waehrung",
    f"Giro;{ACCOUNT};13.11.26;13.11.26;Testladen;GEGEN;Karte;Test;-23,46;EUR",
)
DB = (
    "Buchungstag;Wert;Umsatzart;Begünstigter / Auftraggeber;Verwendungszweck;IBAN / Kontonummer;Betrag;Soll;Haben;Währung",
    "13.11.26;14.11.26;Karte;Testladen;Test;GEGEN;-23,46;23,46;;EUR",
)
ING = (
    "Buchung;Valuta;Auftraggeber/Empfänger;Buchungstext;Verwendungszweck;Saldo;Währung;Betrag;Währung",
    "13.11.26;14.11.26;Testladen;Karte;Test;500,11;EUR;-23,46;EUR",
)
SPK = (
    "Auftragskonto;Buchungstag;Valutadatum;Buchungstext;Verwendungszweck;Beguenstigter/Zahlungspflichtiger;Kontonummer/IBAN;Betrag;Waehrung;Info",
    f"{ACCOUNT};13.11.26;14.11.26;Karte;Test;Testladen;GEGEN;-23,46;EUR;Umsatz gebucht",
)
EXAMPLES = {
    "sparkasse": SPK,
    "vr": VR,
    "ing": ING,
    "deutsche": DB,
    "bbbank": VR,
    "postbank": (
        "Buchungstag;Begünstigter / Auftraggeber;Verwendungszweck;Soll;Haben;Währung",
        "13.11.26;Testladen;Test;23,46;;EUR",
    ),
    "comdirect": (
        "Buchungstag;Wertstellung (Valuta);Vorgang;Buchungstext;Umsatz in EUR",
        "13.11.26;14.11.26;Karte;Empfänger: Testladen Buchungstext: Test;-23,46",
    ),
    "commerzbank": (
        "Buchungstag;Wertstellung;Umsatzart;Auftraggeber/Empfänger;Buchungstext;IBAN;BIC;Auftragskonto;Referenz;Betrag;Währung",
        f"13.11.26;14.11.26;Karte;Testladen;Test;GEGEN;;{ACCOUNT};;-23,46;EUR",
    ),
    "hvb": (
        "Kontonummer;Bankleitzahl;Betrag;Buchungstext;Betrag - Währung;Buchungstag;Begünstigter/Absender - Name",
        "123;00000000;-23,46;Test;EUR;13.11.26;Testladen",
    ),
    "consors": (
        "Buchung;Wertstellung;Buchungstext;Auftraggeber / Empfänger;Verwendungszweck;Betrag;Währung",
        "13.11.26;14.11.26;Karte;Testladen;Test;-23,46;EUR",
    ),
}


class Statements(unittest.TestCase):
    def test_new_profiles_and_repeat_uploads(self):
        self.assertEqual(set(EXAMPLES) | {"dkb"}, set(banks.BANKS))
        for name, (header, row) in EXAMPLES.items():
            with self.subTest(bank=name):
                raw = (header + "\r\n" + row).encode("cp1252")
                preview = dkb_csv.Preview(ledger.empty(), raw, "", NOW, name)
                self.assertEqual(preview.summary()["outgoing"], 2346)
                entry = preview.added[0]
                self.assertEqual(entry["name"], "Testladen")
                self.assertEqual(entry["date"], "2026-11-13")
                self.assertIn("Test", entry["purpose"])
                result = preview.confirm(dict(mode="manual", balance=7010, role="budget", name="Giro"))
                key = preview.account["id"]
                self.assertEqual(result["accounts"][key]["bank"], name)
                self.assertEqual(dkb_csv.Preview(result, raw, key, NOW, name).summary()["duplicates"], 1)
                if ACCOUNT in row:
                    self.assertEqual(preview.account["iban"], ACCOUNT)
                    self.assertEqual(entry["peer"], "GEGEN")

    def test_reject_ambiguous_or_mixed_export(self):
        for name, raw in [
            ("vr", "\n".join((*VR, VR[1].replace(ACCOUNT, "DE00" + "1" * 18)))),
            ("ing", "\n".join(ING)[:-3] + "USD"),
            ("deutsche", "\n".join(DB).replace(";;EUR", ";1;EUR")),
            ("deutsche", "\n".join(DB).replace(";23,46;", ";20,00;")),
            ("deutsche", "\n".join(DB).replace(";23,46;;", ";;23,46;")),
            ("unknown", "\n".join(ING)),
        ]:
            with self.subTest(bank=name), self.assertRaises(ValueError):
                dkb_csv.parse(raw.encode(), NOW, name)

    def test_pending_and_split_credit(self):
        raw = "\n".join((*SPK, SPK[1].replace("Umsatz gebucht", "Umsatz vorgemerkt")))
        self.assertEqual(dkb_csv.parse(raw.encode(), NOW, "sparkasse").pending, 1)
        raw = "\n".join(EXAMPLES["postbank"]).replace(";23,46;;", ";;23,46;")
        self.assertEqual(dkb_csv.parse(raw.encode(), NOW, "postbank").rows[0][3], 2346)

    def test_existing_bank_must_match(self):
        raw = "\n".join(ING).encode()
        preview = dkb_csv.Preview(ledger.empty(), raw, "", NOW, "ing")
        data = preview.confirm(dict(mode="manual", balance=0, role="budget", name="Test"))
        with self.assertRaisesRegex(ValueError, "Bankprofil"):
            dkb_csv.Preview(data, "\n".join(DB).encode(), preview.account["id"], NOW, "deutsche")


class Dialog(unittest.TestCase):
    def test_destinations_and_blz(self):
        for key, entry in banks.public().items():
            for route, server in entry["routes"].items():
                config = banks.resolve(dict(bank=key, route=route, blz=server["blz"] or "00000000"))
                self.assertTrue(config.url.startswith("https://"))
                self.assertEqual(config.url, server["url"])
                self.assertEqual(config.bank, key)
        for fields in [
            dict(url="https://invalid.example"),
            dict(bank="invalid"),
            dict(bank="vr", route="3", blz="12345678"),
            dict(bank="sparkasse", route="12345678"),
            dict(bank="ing", blz="12345678"),
            dict(bank="postbank", blz="abc"),
        ]:
            with self.assertRaises(ValueError):
                banks.resolve(fields)

    def test_selected_method_and_scoped_session(self):
        with patch.object(bank, "FinTS3PinTanClient") as factory:
            client = factory.return_value
            client.get_tan_mechanisms.return_value = {
                "900": SimpleNamespace(name="Test A"),
                "910": SimpleNamespace(name="Test B"),
            }
            client.init_tan_response = None
            client.get_sepa_accounts.return_value = [SimpleNamespace(iban=ACCOUNT)]
            client.get_balance.return_value = SimpleNamespace(
                amount=SimpleNamespace(currency="EUR", amount=150), date=date(2026, 12, 24)
            )
            client.get_transactions.return_value = []
            cfg = banks.resolve({"bank": "ing"})
            notify = Mock(return_value="910")
            (result,) = bank.read_bank(
                cfg, "user", "test", "id", 60, notify, lambda _: {ACCOUNT: "budget"}
            )
            self.assertEqual(result[:-1], (ACCOUNT, "budget", 15000, [], "2026-12-24"))
            self.assertIn("T", result[-1])
            self.assertEqual(factory.call_args.args[3], "https://fints.ing.de/fints/")
            self.assertFalse(client.connection.session.trust_env)
            self.assertFalse(client.connection.session.post.keywords["allow_redirects"])
            client.set_tan_mechanism.assert_called_once_with("910")
            notify.assert_called_once_with("method", {"choices": {"900": "Test A", "910": "Test B"}})

    def test_both_approval_types(self):
        client = Mock()
        client.send_tan.return_value = "done"
        notify = Mock(return_value="123456")
        challenge = Mock(
            spec=bank.NeedTANResponse,
            decoupled=False,
            challenge="<Text>",
            challenge_matrix=("image/png", b"data"),
        )
        self.assertEqual(bank.approve(client, challenge, notify), "done")
        client.send_tan.assert_called_once_with(challenge, "123456")
        self.assertEqual(notify.call_args_list[0].args[1]["challenge"], "<Text>")
        challenge.decoupled = True
        with patch.object(bank.time, "sleep"):
            self.assertEqual(bank.approve(client, challenge, notify), "done")
        client.send_tan.assert_called_with(challenge, "")

    def test_discrepancy_requires_confirmation_of_the_current_batch(self):
        with tempfile.TemporaryDirectory() as folder:
            session = app.Session(Path(folder) / "test", False, 90)
            session.vault.open("Nur ein lokales Beispiel", ledger.empty())

            def receive(day, amount, rows):
                process = session.process = Mock()
                process.is_alive.return_value = False
                reader = Mock(__enter__=Mock(), __exit__=Mock(return_value=False))
                received = day + "T09:10:00+01:00"
                reader.recv.return_value = ("result", [(ACCOUNT, "budget", amount, rows, day, received)])
                session.monitor(process, reader, banks.resolve(dict(bank="ing")), None, None)
                return session.status

            self.assertEqual(receive("2026-12-23", 10000, [])["stage"], "done")
            rows = [("2026-12-24", "Markt", "Einkauf", -800, "")]
            first = receive("2026-12-24", 9000, rows)
            self.assertEqual(first["stage"], "reconcile")
            self.assertEqual(first["accounts"][0]["check"]["latest"]["difference"], -200)
            self.assertFalse(session.vault.data["entries"])
            session.cancel()
            self.assertIsNone(session.bank_preview)
            second = receive("2026-12-24", 9000, rows)
            with self.assertRaises(Conflict):
                session.select(dict(accept=True, token=first["token"]))
            self.assertFalse(session.vault.data["entries"])
            session.select(dict(accept=True, token=second["token"]))
            self.assertEqual(session.status, dict(stage="done", count=1))
            self.assertIsNone(session.bank_preview)
            self.assertEqual(len(session.vault.data["entries"]), 1)
            self.assertEqual(next(iter(session.vault.data["accounts"].values()))["balance"], 9000)

    def test_existing_manual_loan_can_receive_a_bank_statement(self):
        with tempfile.TemporaryDirectory() as folder:
            session = app.Session(Path(folder) / "test", False, 90)
            data = ledger.empty()
            giro = ledger.add_account(data, "Giro", "budget", 500000)
            loan = ledger.add_account(data, "Privatdarlehen", "loan", -1000000)
            session.vault.open("Nur ein lokales Beispiel", data)
            session.pipe = Mock()
            session.status = {"stage": "selection", "accounts": [ACCOUNT, "SECOND"]}
            target = "loan:" + loan
            with self.assertRaises(ValueError):
                session.select({"selected": {ACCOUNT: "loan:" + giro}})
            with self.assertRaises(ValueError):
                session.select({"selected": {ACCOUNT: target, "SECOND": target}})
            session.select({"selected": {ACCOUNT: target}})
            session.pipe.send.assert_called_once_with({ACCOUNT: target})
            self.assertFalse(session.vault.data["accounts"][loan]["iban"])

            process = session.process = Mock()
            process.is_alive.return_value = False
            reader = Mock(__enter__=Mock(), __exit__=Mock(return_value=False))
            day = NOW.isoformat()
            rows = [(day, "Giro", "Rate", 35000, "1"), (day, "Bank", "Sollzinsen", -5000, "2")]
            reader.recv.return_value = ("result", [(ACCOUNT, target, -970000, rows, day, day + "T12:00:00")])
            session.monitor(process, reader, banks.resolve(dict(bank="ing")), None, None)
            self.assertEqual(session.status, dict(stage="done", count=2))
            self.assertEqual(session.vault.data["accounts"][loan]["iban"], ACCOUNT)
            view = ledger.overview(session.vault.data, NOW)
            self.assertEqual(len(view["accounts"]), 2)
            self.assertEqual(view["balance"], 500000)
            self.assertEqual(view["wealth"][-1]["debt"], 970000)

    def test_dialog_only_persists_opted_in_login(self):
        with tempfile.TemporaryDirectory() as folder:
            session = app.Session(Path(folder) / "test", False, 90)
            session.vault.open("Nur ein lokales Beispiel", dict(ledger.empty(), login="dkb-beispiel"))
            session.pipe = Mock()
            session.status = {"stage": "tan"}
            with self.assertRaises(ValueError):
                session.select({"tan": "!"})
            session.select({"tan": "123456"})
            session.pipe.send.assert_called_once_with("123456")
            self.assertEqual(session.status, {"stage": "loading"})
            process = session.process = Mock()
            process.is_alive.return_value = False
            reader = Mock()
            reader.__enter__ = Mock()
            reader.__exit__ = Mock(return_value=False)
            received = "2026-12-27T09:10:00+01:00"
            reader.recv.return_value = ("result", [(ACCOUNT, "budget", 100, [], "2026-12-23", received)])
            session.monitor(process, reader, banks.resolve(dict(bank="ing")), "ing-beispiel", "test")
            session.lock()
            session.vault.open("Nur ein lokales Beispiel")
            data = session.vault.data
            self.assertEqual(
                ledger.bank_logins(data),
                {"dkb:12030000": "dkb-beispiel", "ing:50010517": "ing-beispiel"},
            )
            account = next(iter(data["accounts"].values()))
            self.assertEqual(account["bank"], "ing")
            self.assertEqual(account["balanceSource"], "fints")
            self.assertEqual(account["balanceUpdated"], received)
            self.assertEqual(account["asof"], "2026-12-23")
            self.assertNotIn("123456", str(data))
            ledger.change(data, "forget", {}, NOW)
            self.assertFalse(ledger.bank_logins(data))
