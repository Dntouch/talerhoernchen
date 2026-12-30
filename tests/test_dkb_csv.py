"""Synthetic DKB exports. No account data, files or network required."""

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import dkb_csv
import forecasting
import ledger

NOW = date(2026, 12, 27)
ACCOUNT = "DE00" + "0" * 14 + "4821"
PREFIX = f'"Girokonto";"{ACCOUNT}"\r\n""\r\n"Kontostand vom 23.12.2026:";"2.035,71\u00a0€"\r\n""\r\n'
HEADER = '"Buchungsdatum";"Wertstellung";"Status";"Zahlungspflichtige*r";"Zahlungsempfänger*in";"Verwendungszweck";"Umsatztyp";"IBAN";"Betrag\u00a0(€)";"Gläubiger-ID";"Mandatsreferenz";"Kundenreferenz"\r\n'
BUY = '22.12.26;23.12.26;Gebucht;Haushalt;REWE Markt;"Brot; Äpfel\nund ""Käse""";Ausgang;TESTSHOP;-36,70;;;Kasse 2\r\n'
INCOME = "18.12.26;18.12.26;Gebucht;Musterbüro;Haushalt;Gehalt;Eingang;;1.800,00;;;\r\n"
PENDING = ";;Vorgemerkt;Haushalt;Café;Karte;Ausgang;;-5,10;;;\r\n"
ORIGINAL = (PREFIX + HEADER + BUY + INCOME + PENDING).encode("utf-8-sig")
LOAN = (
    f'Kreditkonto;{ACCOUNT}\nSaldo vom 27.12.2026;-9.700,00 EUR\n'
    'Buchungstag;Buchungstext;Verwendungszweck;Betrag\n'
    '24.12.2026;Gutschrift;Rate;350,00\n'
    '24.12.2026;Sollzinsen;Abrechnung Dezember;-50,00\n'
).encode()


class CSVTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()

    def preview(self, raw=ORIGINAL, target=""):
        return dkb_csv.Preview(self.data, raw, target, NOW)

    def test_booked_amounts_multiline_and_bom(self):
        p = self.preview()
        s = p.summary()
        self.assertEqual(self.data, ledger.empty())
        self.assertEqual((s["balance"], s["asof"], s["suffix"]), (203571, "2026-12-23", "4821"))
        self.assertEqual((s["added"], s["pending"], s["outgoing"], s["incoming"]), (2, 1, 3670, 180000))
        self.assertEqual((s["first"], s["last"]), ("2026-12-18", "2026-12-22"))
        self.assertEqual([x["shop"] for x in s["sample"]], ["REWE", "Musterbüro"])
        self.assertEqual(p.added[0]["purpose"], 'Brot; Äpfel und "Käse"')
        self.assertEqual(p.added[0]["peer"], "TESTSHOP")
        result = p.confirm(dict(mode="file", name="Haushalt", role="budget"))
        view = ledger.overview(result, NOW)
        self.assertEqual(view["balance"], 203571)
        self.assertEqual(view["entries"][0]["category"], "Lebensmittel")
        self.assertEqual(view["accounts"][0]["csv"]["last"], "2026-12-22")
        self.assertEqual(view["accounts"][0]["iban"], ACCOUNT)

    def test_old_girokonto(self):
        raw = (
            f'"Kontonummer:";"{ACCOUNT} / Girokonto"\n'
            "Buchungstag;Wertstellung;Buchungstext;Auftraggeber / Begünstigter;Verwendungszweck;Kontonummer;BLZ;Betrag (EUR);Gläubiger-ID;Mandatsreferenz;Kundenreferenz;\n"
            "01.09.2025;01.09.2025;Lastschrift;Bäckerei Süd;Kuchen;;;-7,05;;;;\n"
        ).encode("cp1252")
        p = self.preview(raw)
        self.assertEqual(p.added[0]["name"], "Bäckerei Süd")
        self.assertEqual(p.added[0]["cents"], -705)
        self.assertFalse(p.file_balance_ok)
        with self.assertRaises(ValueError):
            p.confirm(dict(mode="file", name="Giro", role="budget"))
        self.assertEqual(
            p.confirm(dict(mode="manual", balance=-3000, name="Giro", role="budget"))["accounts"][
                p.account["id"]
            ]["balance"],
            -3000,
        )

    def test_historical_salary_and_follow_up_year(self):
        def statement(year):
            return (
                PREFIX
                + HEADER
                + "".join(
                    INCOME.replace(".12.26", f".{month:02}.{year}").replace(
                        ";Gehalt;Eingang;", f";Abrechnung {month};Lohn/Gehalt;"
                    )
                    for month in range(1, 13)
                )
            ).encode()

        self.data = self.preview(statement(25)).confirm(dict(mode="file", name="Giro", role="budget"))
        view = ledger.overview(self.data, NOW)
        self.assertEqual(view["entries"][0]["date"], "2025-12-18")
        self.assertEqual(len(view["entries"]), 12)
        self.assertTrue(all(r["incomeType"] == "salary" for r in view["entries"]))
        self.assertEqual(view["entries"][0]["purpose"], "Abrechnung 12")
        self.assertFalse(view["income"]["sources"])
        self.assertEqual(view["income"]["monthly"], 0)
        self.assertEqual(view["stats"][-1]["income"], 0)

        self.data = self.preview(statement(26)).confirm(dict(mode="keep"))
        view = ledger.overview(self.data, NOW)
        self.assertEqual(len(view["accounts"]), 1)
        self.assertEqual(len(view["entries"]), 24)
        (salary,) = view["income"]["sources"]
        self.assertEqual(
            (salary["kind"], salary["count"], salary["status"]), ("salary", 24, "suggested")
        )
        self.assertEqual(view["income"]["monthly"], 180000)
        self.assertEqual(view["stats"][-1]["income"], 180000)
        self.assertFalse(view["forecast"]["events"])
        self.assertEqual(self.preview(statement(26)).summary()["duplicates"], 12)

    def test_zero_amount_statement_line_stays_visible_without_affecting_plan(self):
        zero = INCOME.replace("Gehalt", "Abschluss").replace("1.800,00", "0,00")
        p = self.preview((PREFIX + HEADER + INCOME + zero).encode())
        data = p.confirm(dict(mode="file", name="Giro", role="budget"))
        view = ledger.overview(data, NOW)
        self.assertEqual(len(view["entries"]), 2)
        self.assertEqual(view["stats"][-1]["income"], 180000)
        self.assertFalse(view["series"])
        self.assertFalse(view["spending"])

    def test_additional_salary_text_does_not_override_kind_or_identity(self):
        header = "Buchungstag;Buchungstext;Auftraggeber / Begünstigter;Verwendungszweck;Betrag (EUR)\n"
        rows = [
            ("Gehaltsgutschrift", "Abrechnung", "salary"),
            ("SALA", "Reisekostenerstattung", "refund"),
            ("Lohn/Gehalt", "Weihnachtsgeld", "christmas"),
            ("Lohn/Gehalt/Rente", "Überweisung", "other"),
            ("Eingang", "Gehaltsüberweisung", "salary"),
        ]
        raw = (
            header
            + "".join(
                f"{day}.12.26;{label};Büro;{purpose};1800,00\n"
                for day, (label, purpose, _) in enumerate(rows, 1)
            )
        ).encode()
        p = self.preview(raw)
        self.data = p.confirm(dict(mode="manual", balance=0, role="budget", name="Giro"))
        view = ledger.overview(self.data, NOW)
        self.assertEqual([r["incomeType"] for r in reversed(view["entries"])], [r[2] for r in rows])
        first = view["entries"][-1]["id"]
        ledger.edit(self.data, first, dict(incomeKind="other"))
        self.assertEqual(ledger.overview(self.data, NOW)["entries"][-1]["incomeType"], "other")
        repeat = self.preview(raw.replace(b"Gehaltsgutschrift", b"Eingang"), p.account["id"])
        self.assertEqual(repeat.summary()["duplicates"], len(rows))

    def test_keep_does_not_refresh_balance_and_undated_file_stays_undated(self):
        self.data = self.preview().confirm(dict(mode="file", name="Giro", role="budget"))
        first = next(iter(self.data["accounts"].values()))
        self.assertEqual(first["balanceSource"], "csv")
        self.assertEqual(first["asof"], "2026-12-23")
        self.assertEqual(first["balanceUpdated"], first["csv"]["imported"])
        first["balanceUpdated"] = "2026-12-24T11:30:00+01:00"
        p = self.preview((PREFIX + HEADER + BUY + BUY).encode())
        self.data = p.confirm(dict(mode="keep"))
        self.assertEqual(p.account["balanceUpdated"], first["balanceUpdated"])
        self.assertNotEqual(p.account["csv"]["imported"], first["balanceUpdated"])
        self.assertEqual(p.account["asof"], first["asof"])
        p = self.preview(ORIGINAL.replace(b" vom 23.12.2026", b""))
        self.data = p.confirm(dict(mode="file"))
        self.assertEqual(p.account["asof"], "")
        self.assertEqual(p.account["balanceUpdated"], p.account["csv"]["imported"])
        p = self.preview()
        self.data = p.confirm(dict(mode="manual", balance=1234))
        self.assertEqual(p.account["balanceSource"], "manual")
        self.assertEqual(p.account["asof"], NOW.isoformat())
        self.assertEqual(p.account["balance"], 1234)

    def test_manual_balance_changes_and_rename(self):
        create = dict(name="Test", role="budget", balance=1234)
        ledger.change(self.data, "account", create, NOW)
        key, acc = next(iter(self.data["accounts"].items()))
        self.assertEqual(acc["asof"], NOW.isoformat())
        self.assertEqual(acc["balanceSource"], "manual")
        stamp = acc["balanceUpdated"]
        tomorrow = date(2026, 12, 28)
        renamed = dict(create, name="Giro", id=key)
        ledger.change(self.data, "account", renamed, tomorrow)
        self.assertEqual(acc["balanceUpdated"], stamp)
        self.assertEqual(acc["asof"], NOW.isoformat())
        ledger.change(self.data, "account", dict(renamed, verified=True), tomorrow)
        self.assertEqual(acc["asof"], tomorrow.isoformat())
        ledger.change(
            self.data,
            "booking",
            dict(account=key, date="2026-12-27", name="Markt", purpose="", cents=-100),
            tomorrow,
        )
        self.assertEqual(acc["balance"], 1134)
        ledger.change(
            self.data, "delete-booking", dict(id=next(iter(self.data["entries"]))), date(2026, 12, 29)
        )
        self.assertEqual((acc["balance"], acc["asof"]), (1234, "2026-12-29"))

    def test_overlap_identical_payments_rules_and_older_balance(self):
        self.data = self.preview().confirm(dict(mode="file", name="Giro", role="budget"))
        key = next(iter(self.data["entries"]))
        ledger.edit(self.data, key, dict(category="Für Gäste"))
        p = self.preview((PREFIX.replace("23.12", "22.12") + HEADER + BUY + BUY).encode())
        self.assertEqual((p.summary()["duplicates"], len(p.added)), (1, 1))
        self.assertFalse(p.file_balance_ok)
        with self.assertRaises(ValueError):
            p.confirm(dict(mode="file"))
        self.data = p.confirm(dict(mode="keep"))
        self.assertEqual(len(self.data["entries"]), 3)
        self.assertEqual(self.data["entries"][key]["category"], "Für Gäste")
        self.assertEqual(len(self.preview((PREFIX + HEADER + BUY + BUY).encode()).added), 0)
        self.assertEqual(len(self.preview().added), 0)
        self.assertEqual(len(self.data["accounts"]), 1)

    def test_cross_source_reference_differences(self):
        p = self.preview()
        self.data = p.confirm(dict(mode="file", name="Giro", role="budget"))
        row = (*p.statement.rows[0][:4], "other reference", "TESTSHOP")
        ident = p.account["id"]
        self.assertEqual(ledger.ingest(self.data, ident, 100, [row, row], source="fints"), 1)
        self.assertEqual(ledger.ingest(self.data, ident, 100, [row, row], source="fints"), 0)
        self.assertEqual(len(self.preview((PREFIX + HEADER + BUY + BUY).encode()).added), 0)
        self.assertEqual(len(self.data["entries"]), 3)

    def test_account_selection(self):
        other = ledger.add_account(self.data, "Privat", "budget", 123)
        with self.assertRaisesRegex(ValueError, "IBAN"):
            self.preview(target=other)
        raw = (HEADER + BUY).encode()
        with self.assertRaisesRegex(ValueError, "Zielkonto"):
            self.preview(raw)
        self.assertEqual(self.preview(raw, other).account["id"], other)
        self.assertNotEqual(self.preview(raw, "new").account["id"], other)
        p = self.preview(ORIGINAL.replace(b"Girokonto", b"Tagesgeld"))
        self.assertEqual(p.account["role"], "reserve")
        self.data = p.confirm(dict(mode="file", name="Tagesgeld", role="reserve"))
        with self.assertRaises(ValueError):
            self.preview(target="new")

    def test_loan_csv_can_link_manual_account_and_keep_identity(self):
        ledger.change(self.data, "account", dict(name="Privatdarlehen", role="loan", balance=-1000000), NOW)
        key = next(iter(self.data["accounts"]))
        p = self.preview(LOAN, key)
        self.assertTrue(p.summary()["linkIban"])
        self.assertFalse(self.data["accounts"][key]["iban"])
        self.assertFalse(self.data["entries"])
        self.data = p.confirm(dict(mode="file"))
        self.assertEqual(self.data["accounts"][key]["iban"], ACCOUNT)
        self.assertEqual(self.data["accounts"][key]["balance"], -970000)
        self.assertEqual(self.preview(LOAN).summary()["duplicates"], 2)
        self.assertEqual(ledger.add_account(self.data, "Privatdarlehen", "loan", -970000, ACCOUNT), key)
        self.assertEqual(len(self.data["accounts"]), 1)
        other = ledger.add_account(self.data, "Anderes Darlehen", "loan", -500000)
        with self.assertRaisesRegex(ValueError, "IBAN"):
            self.preview(LOAN, other)
        with self.assertRaisesRegex(ValueError, "IBAN"):
            self.preview(LOAN.replace(ACCOUNT.encode(), b"DE" + b"1" * 20), key)

    def test_loan_statement_does_not_turn_giro_instalment_into_transfer(self):
        giro = ledger.add_account(self.data, "Giro", "budget", 500000, "GIRO")
        rows = [("2026-12-24", "Bank", "Rate", -35000, "1", ACCOUNT)]
        ledger.ingest(self.data, giro, 465000, rows, source="fints", asof="2026-12-27")
        before = ledger.overview(self.data, NOW)
        p = self.preview(LOAN)
        self.assertEqual(p.summary()["role"], "loan")
        self.assertEqual([r["category"] for r in p.summary()["sample"]], ["Gutschrift", "Zinsen"])
        self.data = p.confirm(dict(mode="file", role="loan", name="Kredit"))
        view = ledger.overview(self.data, NOW)
        self.assertEqual(view["balance"], 465000)
        self.assertEqual(view["wealth"][-1]["net"], 465000 - 970000)
        self.assertEqual(view["monthlyReviews"][-1]["everyday"], 35000)
        self.assertEqual(view["monthlyReviews"][-1]["transfers"], 0)
        for field in ("allowance", "spending", "forecast", "income", "monthlyReviews"):
            self.assertEqual(view[field], before[field], field)

    def test_follow_up_never_replaces_newer_balance_and_preserves_role(self):
        self.data = self.preview().confirm(dict(mode="file", name="Rücklagen", role="reserve"))
        raw = ORIGINAL.replace(b"23.12.2026", b"24.12.2026").replace(b"2.035,71", b"2.735,71")
        newer = self.preview(raw)
        self.assertEqual(newer.summary()["previousDate"], "2026-12-23")
        self.data = newer.confirm(dict(mode="file"))
        self.assertEqual(newer.account["asof"], "2026-12-24")
        self.assertEqual(newer.account["balance"], 273571)
        self.assertEqual(newer.account["role"], "reserve")
        self.assertEqual(newer.account["name"], "Rücklagen")
        self.assertFalse(self.preview().file_balance_ok)

    def test_csv_limit_and_bulk_classification(self):
        raw = (PREFIX + HEADER + BUY * dkb_csv.MAX_ROWS).encode()
        p = self.preview(raw)
        self.data = p.confirm(dict(mode="file", name="Giro", role="budget"))
        self.assertEqual(len(ledger.overview(self.data, NOW)["entries"]), dkb_csv.MAX_ROWS)
        with self.assertRaisesRegex(ValueError, "10.000"):
            self.preview(raw + BUY.encode())

    def test_invalid_export_does_not_change_data_or_echo_details(self):
        for row in (
            BUY.replace("-36,70", "-36,701"),
            BUY.replace("22.12.26", "31.11.26"),
            BUY.replace("Gebucht", "Fehler"),
            "x;y\n",
            '"a;z',
        ):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "Zeile") as caught:
                self.preview((PREFIX + HEADER + INCOME + row).encode())
            self.assertNotIn("REWE", str(caught.exception))
            self.assertEqual(self.data, ledger.empty())
        for raw in [b"", b"PDF\x00", b"data;123\n", b"x" * (dkb_csv.MAX_BYTES + 1)]:
            with self.assertRaises(ValueError):
                self.preview(raw)
        with self.assertRaises(ValueError):
            self.preview((PREFIX + HEADER + PENDING).encode()).confirm(
                dict(mode="file", name="x", role="budget")
            )

    def test_strict_decimal(self):
        for value, want in [
            ("-1.234,56", -123456),
            ("1 000,1 EUR", 100010),
            ("−0,01 €", -1),
            ("0", 0),
            ("+0,3", 30),
        ]:
            self.assertEqual(dkb_csv.money(value), want)
        for value in ["130.99", "1.2.3", "1,002", "USD 300", "", "NaN"]:
            with self.assertRaises(ValueError):
                dkb_csv.money(value)

    def test_repeated_csv_learns_rules_and_recurring(self):
        ledger.save_rule(
            self.data,
            dict(name="Supermarkt", category="Essen", conditions=[dict(field="name", value="REWE")]),
        )
        for month in ["10", "11", "12"]:
            p = self.preview((PREFIX + HEADER + BUY.replace(".12.26", "." + month + ".26")).encode())
            self.data = p.confirm(dict(mode="file", name="Mein Konto", role="budget"))
        result = ledger.overview(self.data, NOW)
        self.assertEqual(len(result["accounts"]), 1)
        self.assertTrue(all(x["category"] == "Essen" for x in result["entries"]))
        self.assertEqual(result["series"][0]["period"], "month")


class CSVApiTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.server = app.create_app(temp.name, demo=False, fints=False)
        self.client = self.server.test_client()
        self.client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        self.headers = {"X-Talerhoernchen": "1", "X-Remote-User-Id": "test"}
        self.clock = patch.object(ledger, "today", return_value=NOW)
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def post(self, path, **params):
        return self.client.post("/api/" + path, json=params, headers=self.headers)

    def upload(self, raw=ORIGINAL):
        return self.client.post(
            "/api/csv-preview", data=raw, content_type="application/octet-stream", headers=self.headers
        )

    def unlock(self):
        self.headers["X-Vault"] = self.post("unlock", password="Verschlüsselter Test", create=True).json[
            "token"
        ]

    def test_reconciliation_preview_cancel_reopen_and_late_posting(self):
        self.unlock()
        state = self.post(
            "csv-import", token=self.upload().json["token"], mode="file", name="Giro", role="budget"
        ).json["state"]
        key = state["accounts"][0]["id"]
        self.assertEqual(state["reconciliations"][key]["status"], "initial")
        # A lower balance despite no new postings. One debit was missing in the export.
        raw = ORIGINAL.replace(b"23.12.2026", b"24.12.2026").replace(b"2.035,71", b"1.999,01")
        preview = self.upload(raw).json
        self.assertEqual(preview["added"], 0)
        issue = preview["checks"]["file"]
        self.assertEqual(issue["latest"]["difference"], -3670)
        self.assertEqual(issue["latest"]["pending"], 1)
        self.assertEqual(self.post("csv-cancel", token=preview["token"]).status_code, 200)
        self.assertEqual(self.post("state").json["reconciliations"], state["reconciliations"])
        self.post("csv-import", token=self.upload(raw).json["token"], mode="file")
        self.post("lock")
        self.client = app.create_app(self.root).test_client()
        self.client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        self.headers["X-Vault"] = self.post("unlock", password="Verschlüsselter Test").json["token"]
        saved = self.post("state").json
        self.assertEqual(saved["reconciliations"][key], issue)
        self.assertEqual((saved["balance"], len(saved["entries"])), (199901, 2))
        backfill = self.upload(ORIGINAL + BUY.replace("22.12.", "24.12.").encode()).json
        self.assertFalse(backfill["fileBalanceOk"])
        self.assertEqual(backfill["checks"]["keep"]["status"], "matched")
        fixed = self.post("csv-import", token=backfill["token"], mode="keep").json["state"]
        self.assertEqual(fixed["reconciliations"][key]["status"], "matched")
        self.assertEqual((fixed["balance"], len(fixed["entries"])), (199901, 3))

    def test_import_only_replays_from_the_backfilled_month_and_saves_once(self):
        self.unlock()
        # Vary prices so the purchases aren't classified as a subscription.
        purchases = "".join(
            BUY.replace("22.12.26", f"02.{m:02}.26").replace("23.12.26", f"03.{m:02}.26")
            .replace("36,70", f"{10 + 5 * m},00") for m in range(1, 13)
        )
        raw = (PREFIX + HEADER + purchases).encode("utf-8-sig")
        initial = self.post("csv-import", token=self.upload(raw).json["token"], mode="file",
                            name="Giro", role="budget").json["state"]
        self.assertGreater(len(initial["forecast"]["model"]["comparisons"]), 4)
        vault = self.server.extensions["active"].vault
        before = vault.backup()
        corrected = raw + BUY.replace("12.26", "10.26").encode()
        preview = self.upload(corrected).json
        self.assertEqual(preview["added"], 1)
        self.assertEqual(vault.backup(), before)
        with (patch.object(vault, "save", wraps=vault.save) as save,
              patch.object(forecasting, "replay_month", wraps=forecasting.replay_month) as run):
            state = self.post("csv-import", token=preview["token"], mode="keep").json["state"]
            self.assertEqual([x.args[2].month for x in run.call_args_list], [10, 11])
            self.assertEqual(self.post("state").json["forecast"], state["forecast"])
            self.assertEqual(save.call_count, 1)
        self.assertNotEqual(vault.backup(), before)
        self.assertNotEqual(initial["forecast"]["model"]["comparisons"], state["forecast"]["model"]["comparisons"])

    def test_follow_up_import_preserves_notes_and_budget_assignment_after_unlock(self):
        self.unlock()
        state = self.post(
            "csv-import", token=self.upload().json["token"], mode="file", name="Giro", role="budget"
        ).json["state"]
        debit = state["entries"][0]
        text = "Einzug\nEssen für Helfer"
        self.assertEqual(
            self.post("edit", id=debit["id"], note=text, noteScope="future").status_code, 200
        )
        saved = self.post("assign-category", category="Lebensmittel", single="housing", recurring="")
        self.assertEqual(saved.status_code, 200)
        follow_up = self.upload(ORIGINAL + BUY.replace("22.12.", "23.12.").encode()).json
        self.assertEqual((follow_up["added"], follow_up["duplicates"]), (1, 2))
        self.assertEqual(follow_up["sample"][0]["note"], text)
        self.assertEqual(self.post("csv-import", token=follow_up["token"], mode="keep").status_code, 200)
        self.post("lock")
        self.client = app.create_app(self.root).test_client()
        self.client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        self.headers["X-Vault"] = self.post("unlock", password="Verschlüsselter Test").json["token"]
        reopened = self.post("state").json
        new, old, salary = reopened["entries"]
        self.assertEqual((old["id"], old["purpose"]), (debit["id"], debit["purpose"]))
        self.assertEqual([r["note"] for r in (old, new, salary)], [text, text, ""])
        self.assertTrue(old["manualNote"])
        self.assertFalse(new["manualNote"])
        self.assertEqual([r["costKey"] for r in (old, new)], ["housing", "housing"])
        self.assertFalse(reopened["spending"])

    def test_watch_alerts_only_on_confirmed_new_bookings_and_persist_until_review(self):
        self.unlock()
        state = self.post(
            "csv-import", token=self.upload().json["token"], mode="file", name="Giro", role="budget"
        ).json["state"]
        debit = state["entries"][0]
        self.assertEqual(self.post("edit", id=debit["id"], watch={"add": ["shop"]}).status_code, 200)
        snapshot = self.post("state").json
        self.assertFalse(any("watchAlert" in r for r in snapshot["entries"]))
        raw = ORIGINAL + BUY.replace("REWE Markt", "REWE City").encode() * 2
        preview = self.upload(raw).json
        self.assertEqual((preview["added"], preview["duplicates"]), (2, 2))
        self.assertEqual(self.post("state").json, snapshot)
        self.post("csv-cancel", token=preview["token"])
        self.assertEqual(self.post("state").json, snapshot)
        result = self.post("csv-import", token=self.upload(raw).json["token"], mode="keep").json
        hits = [r for r in result["state"]["entries"] if r.get("watchAlert")]
        self.assertEqual([r["watchAlert"]["value"] for r in hits], ["REWE", "REWE"])
        self.post("lock")
        self.assertEqual(
            self.post("review-alerts", through=result["state"]["sequence"]).status_code, 401
        )
        self.client = app.create_app(self.root).test_client()
        self.client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        self.headers["X-Vault"] = self.post("unlock", password="Verschlüsselter Test").json["token"]
        self.assertEqual(self.post("state").json, result["state"])
        self.post("review-alerts", through=result["state"]["sequence"])
        repeat = self.post("csv-import", token=self.upload(raw).json["token"], mode="keep").json
        self.assertEqual(repeat["count"], 0)
        self.assertFalse(any("watchAlert" in r for r in repeat["state"]["entries"]))

    def test_payday_and_automatic_plan_are_saved_together_on_confirmation(self):
        self.unlock()

        def statement(months):
            rows = "".join(INCOME.replace("18.12.26", f"{day}.{month:02}.26") for month, day in months)
            return (PREFIX + HEADER + rows).encode("utf-8-sig")

        old = self.upload(statement([(9, 28), (10, 28), (11, 27)])).json
        self.post("csv-import", token=old["token"], mode="file", name="Giro", role="budget")
        self.post("budget", month="2026-12", income=180000, fixed=5000, housing=60000, limits={"Sport": 7000})
        before = self.post("vault-backup").data
        new = self.upload(statement([(12, 22)])).json
        self.assertEqual(self.post("state").json["budgetPeriod"]["month"], "2026-12")
        self.assertEqual(self.post("vault-backup").data, before)
        imported = self.post("csv-import", token=new["token"], mode="keep").json["state"]
        self.assertEqual(imported["budgetPeriod"]["month"], "2027-01")
        self.assertEqual(imported["automaticFrom"], "2026-12")
        self.assertEqual(imported["budgetHistory"][-1]["plan"]["Sport"], 7000)
        after = self.post("vault-backup").data
        self.assertEqual(self.post("state").json, imported)
        self.assertEqual(self.post("vault-backup").data, after)

    def test_second_import_and_reopen_with_zero_amount(self):
        self.unlock()
        self.post("setup")
        first = self.post(
            "csv-import", token=self.upload().json["token"], mode="file", name="Giro", role="budget"
        ).json["state"]
        zero = INCOME.replace("Gehalt", "Abschluss").replace("1.800,00", "0,00")
        second = self.upload(ORIGINAL + zero.encode()).json
        self.assertEqual((second["added"], second["duplicates"]), (1, 2))
        imported = self.post("csv-import", token=second["token"], mode="keep", month="2026-11").json[
            "state"
        ]
        self.assertEqual(imported, self.post("state", month="2026-11").json)
        snapshot = self.post("vault-backup").data
        self.post("lock")

        # An update may start with the default demo option again.
        self.client = app.create_app(self.root).test_client()
        self.client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        info = self.client.get("/api/info").json
        self.assertFalse(info["demo"])
        self.assertTrue(info["exists"])
        self.assertEqual(self.post("state").status_code, 401)
        self.assertEqual(self.post("reset-demo").status_code, 401)
        self.assertEqual((self.root / "konto.vault").read_bytes(), snapshot)
        self.headers["X-Vault"] = self.post("unlock", password="Verschlüsselter Test").json["token"]
        reopened = self.post("state").json
        self.assertEqual(len(reopened["entries"]), 3)
        (zero_row,) = [row for row in reopened["entries"] if not row["cents"]]
        self.assertEqual(zero_row["purpose"], "Abschluss")
        self.assertNotIn("series", zero_row)
        for key in ("balance", "plan", "stats", "spending", "forecast", "series"):
            self.assertEqual(reopened[key], first[key], key)
        self.assertEqual(self.post("vault-backup").data, snapshot)

    def test_failed_csv_evaluation_leaves_previous_vault_usable(self):
        self.unlock()
        self.post(
            "csv-import", token=self.upload().json["token"], mode="file", name="Giro", role="budget"
        )
        snapshot = self.post("vault-backup").data
        before = self.post("state").json
        preview = self.upload(ORIGINAL + BUY.encode()).json
        with patch("planning.suggest", side_effect=KeyError("private booking text")):
            response = self.post("csv-import", token=preview["token"], mode="manual", balance=123)
            self.assertEqual(response.status_code, 422)
            self.assertIn("nicht gespeichert", response.json["error"])
            self.assertNotIn("private booking text", response.json["error"])
            self.assertEqual(self.post("state").status_code, 500)
            self.assertEqual(self.post("vault-backup").data, snapshot)
        self.assertEqual(self.post("state").json, before)
        self.assertEqual((self.root / "konto.vault").read_bytes(), snapshot)
        retry = self.post("csv-import", token=preview["token"], mode="keep").json["state"]
        self.assertEqual(retry["balance"], before["balance"])
        self.assertEqual(retry["reconciliations"], before["reconciliations"])

    def test_protected_and_one_use(self):
        self.assertEqual(self.upload().status_code, 401)
        self.unlock()
        file = self.root / "konto.vault"
        initial = file.read_bytes()
        p = self.upload().json
        self.assertFalse(self.post("state").json["accounts"])
        self.assertEqual(initial, file.read_bytes())
        values = dict(token=p["token"], name="Giro", role="budget", mode="file")
        self.assertEqual(self.post("csv-import", **values).json["count"], 2)
        self.assertEqual(self.post("csv-import", **values).status_code, 409)
        self.assertEqual(self.post("sync").status_code, 403)
        self.assertEqual(list(self.root.iterdir()), [file])
        self.assertNotIn(b"REWE", file.read_bytes())
        self.assertNotIn(ACCOUNT.encode(), file.read_bytes())
        self.assertEqual(self.upload().json["duplicates"], 2)
        self.post("lock")
        self.assertIsNone(self.server.extensions["active"].csv)

    def test_cancel_stale_and_large(self):
        self.unlock()
        raw = (PREFIX + HEADER + BUY * 2500).encode()
        self.assertGreater(len(raw), 196608)
        p = self.upload(raw).json
        self.assertEqual(p["added"], 2500)
        self.post("csv-cancel", token=p["token"])
        self.assertEqual(self.post("csv-import", token=p["token"]).status_code, 409)
        p = self.upload().json
        self.post("account", name="Giro", role="budget", balance=123)
        self.assertEqual(self.post("csv-import", token=p["token"]).status_code, 409)
        self.assertEqual(self.post("state").json["balance"], 123)
        self.assertEqual(self.upload(b"X" * (dkb_csv.MAX_BYTES + 1)).status_code, 413)

    def test_no_upload_in_demo(self):
        self.client = app.create_app(self.root, demo=True).test_client()
        self.client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        self.assertEqual(self.upload().status_code, 403)
        self.assertEqual(self.post("csv-import").status_code, 403)
        self.assertFalse(list(self.root.iterdir()))
