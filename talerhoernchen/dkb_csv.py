"""Read German bank statements in memory, retaining the original DKB import API."""

import csv
import io
import re
import secrets
from dataclasses import dataclass, field
from datetime import date, datetime

import income
import ledger
import reconciliation
from banks import BANKS
from merchants import interest_label, label, number

MAX_BYTES = 4 * 1024 * 1024
MAX_ROWS = 10000
DAY = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})\b")
IBAN = re.compile(r"\bDE(?:\s*\d){20}(?!\d)", re.I)
MONEY = re.compile(r"([+-]?)(\d{1,12}|\d{1,3}(?:\.\d{3}){1,3})(?:,(\d{1,2}))?(?:€|EUR)?", re.I)


def clean(text):
    return " ".join(text.split())


def column(text):
    return re.sub(
        "[^a-z0-9]", "", text.casefold().replace("ä", "ae").replace("ü", "ue").replace("ö", "oe")
    )


def money(value):
    m = MONEY.fullmatch(re.sub(r"\s+", "", value).replace("−", "-"))
    if not m:
        raise ValueError("Ungültiger Eurobetrag. Erwartet wird z. B. −1.234,56.")
    sign, whole, cents = m.groups()
    value = int(whole.replace(".", "")) * 100 + int((cents or "").ljust(2, "0"))
    return number(-value if sign == "-" else value, -(10**12))


def day(value):
    m = DAY.fullmatch(value)
    try:
        if m:
            d, month, year = m.groups()
            return date(int(year) + (2000 if len(year) == 2 else 0), int(month), int(d)).isoformat()
        if re.fullmatch(r"\d{4}-\d\d-\d\d", value):
            return date.fromisoformat(value).isoformat()
    except ValueError:
        pass
    raise ValueError("Ungültiges Buchungsdatum.")


@dataclass
class Statement:
    bank: str = "dkb"
    iban: str = ""
    owner: str = ""
    savings: bool = False
    loan: bool = False
    balance: int | None = None
    asof: str = ""
    pending: int = 0
    rows: list = field(default_factory=list)

    @property
    def title(self):
        if self.loan:
            return BANKS[self.bank].name + "-Kreditkonto"
        return BANKS[self.bank].name + ("-Tagesgeld" if self.savings else "-Girokonto")

    def own_account(self, value):
        account = value.replace(" ", "").upper()
        if not account:
            return
        if self.owner and self.owner != account:
            raise ValueError("Bitte pro Datei genau ein Konto importieren.")
        self.owner = account
        if IBAN.fullmatch(account):
            if self.iban and self.iban != account:
                raise ValueError("Bitte pro Datei genau ein Konto importieren.")
            self.iban = account

    def metadata(self, cells):
        if not cells:
            return
        text = clean(" ".join(cells))
        first = column(cells[0])
        if "tagesgeld" in text.casefold():
            self.savings = True
        if re.search(r"\b(?:kreditkonto|privatkredit|(?:privat)?darlehe?n(?:skonto)?)\b", text, re.I):
            self.loan = True
        if match := IBAN.search(text):
            iban = re.sub(r"\s+", "", match.group()).upper()
            if self.iban and self.iban != iban:
                raise ValueError("Bitte pro Datei genau ein Konto importieren.")
            self.iban = iban
        if first.startswith(("kontostand", "saldo", "endsaldo")):
            stamp = DAY.search(text)
            self.asof = day(stamp.group()) if stamp else ""
            tail = text[stamp.end() :] if stamp else " ".join(cells[1:])
            try:
                self.balance = money(tail.strip(" :"))
            except ValueError:
                # The closing balance can be supplied manually. Never infer it from a filtered file.
                self.balance = None


FIELDS = {
    "date": {"buchungsdatum", "buchungstag", "buchung"},
    "amount": {"betrag", "betrageur", "betragineur", "umsatzineur", "umsatzineuro", "umsatzeur"},
    "debit": {"soll", "solleur", "sollbetrag", "belastung"},
    "credit": {"haben", "habeneur", "habenbetrag", "gutschrift"},
    "direction": {"sollhaben", "sollhabenkennzeichen", "sh"},
    "owner": {"auftragskonto", "ibanauftragskonto", "eigeneiban"},
    "text": {"buchungstext"},
    "status": {"status", "buchungsstatus"},
    "sender": {"zahlungspflichtiger", "zahlungspflichtige", "auftraggeber", "absender"},
    "receiver": {"zahlungsempfaengerin", "zahlungsempfaenger", "empfaenger", "beguenstigter"},
    "partner": {
        "auftraggeberbeguenstigter",
        "beguenstigterauftraggeber",
        "auftraggeberempfaenger",
        "zahlungspartner",
        "empfaengerauftraggeber",
        "empfaengerauftraggebername",
        "beguenstigterzahlungspflichtiger",
        "beguenstigterabsender",
        "beguenstigterabsendername",
        "namezahlungsbeteiligter",
        "zahlungsbeteiligter",
        "empfaengerabsender",
        "auftraggeberbeguenstigtername",
    },
    "purpose": {"verwendungszweck"},
    "peer": {
        "iban",
        "kontonummer",
        "ibankontonummer",
        "kontonummeriban",
        "gegeniban",
        "ibanzahlungsbeteiligter",
        "empfaengerauftraggeberiban",
    },
    "reference": {"kundenreferenz"},
    "currency": {"waehrung", "betragwaehrung", "waehrungbetrag", "whrg"},
}


def header(row, bank):
    mapping = {}
    currencies = []
    keys = [column(c) for c in row]
    for i, cell in enumerate(row):
        key = keys[i]
        if key in ("umsatztyp", "umsatzart", "vorgang"):
            mapping.setdefault("kind", i)
            continue
        if key in FIELDS["currency"]:
            currencies.append(i)
            continue
        if bank == "sparkasse" and key == "info":
            key = "status"
        if bank == "hvb" and key == "kontonummer" and "beguenstigterabsendername" in keys:
            key = "auftragskonto"
        if key == "kontonummer" and "iban" in keys:
            continue
        for name, aliases in FIELDS.items():
            if key in aliases:
                if name in mapping:
                    raise ValueError("Spalte mehrfach vorhanden. Bitte den Originalexport verwenden.")
                mapping[name] = i
    if len(currencies) == 1:
        mapping["currency"] = currencies[0]
    elif currencies:
        # ING exports may pair each of Saldo and Betrag with a Währung column.
        if bank != "ing" or "amount" not in mapping or mapping["amount"] + 1 not in currencies:
            raise ValueError("Währung des Betrags ist nicht eindeutig.")
        mapping["currency"] = mapping["amount"] + 1
    return mapping


def signed_amount(get):
    debit, credit = get("debit"), get("credit")
    outgoing, incoming = money(debit or "0"), money(credit or "0")
    if outgoing and incoming:
        raise ValueError("Soll und Haben sind beide belegt.")
    direction = column(get("direction"))
    sign = {"s": -1, "soll": -1, "h": 1, "haben": 1}.get(direction)
    if direction and not sign:
        raise ValueError("Unbekanntes Soll/Haben-Kennzeichen.")
    if get("amount"):
        amount = money(get("amount"))
        if outgoing or incoming:
            if abs(amount) != abs(outgoing or incoming):
                raise ValueError("Betrag passt nicht zu Soll und Haben.")
            sign = sign or (-1 if outgoing else 1)
    elif debit or credit:
        amount = -abs(outgoing) if outgoing else incoming
    else:
        raise ValueError("Der Betrag fehlt.")
    if (sign == 1 and (amount < 0 or outgoing)) or (sign == -1 and incoming) or incoming < 0:
        raise ValueError("Widersprüchliche Vorzeichen für Soll und Haben.")
    return -abs(amount) if sign == -1 else amount


def read_row(statement, mapping, row, current):
    def get(key):
        return clean(row[mapping[key]]) if key in mapping else ""

    status = column(get("status"))
    statement.own_account(get("owner"))
    if status in (
        "vorgemerkt",
        "ausstehend",
        "reserviert",
        "pending",
        "nichtgebucht",
        "umsatzvorgemerkt",
        "vorgemerkterumsatz",
    ):
        statement.pending += 1
        return
    if "status" in mapping and status not in ("gebucht", "booked", "umsatzgebucht"):
        raise ValueError("Unbekannter Buchungsstatus.")
    when = day(get("date"))
    if when > current.isoformat() or when < "1900-01-01":
        raise ValueError("Das Buchungsdatum liegt außerhalb des zulässigen Zeitraums.")
    if get("currency").upper() not in ("", "EUR", "€"):
        raise ValueError("Nur Buchungen in Euro werden unterstützt.")
    amount = signed_amount(get)
    purpose = get("purpose") if "purpose" in mapping else get("text")
    # The bank may put SALA only in the transaction type or a separate booking text.
    # Keep the original purpose intact for duplicate matching with earlier imports.
    detail = get("kind") + " " + (get("text") if "purpose" in mapping else "")
    salary_hint = amount > 0 and income.salary_label(detail)
    name = get("sender" if amount > 0 else "receiver") or get("partner")
    if statement.bank == "comdirect" and not name:
        match = re.search(
            r"(?:Auftraggeber|Empfänger|Begünstigter):\s*(.+?)(?=\s+(?:Buchungstext|Verwendungszweck|Konto|IBAN):|$)",
            purpose,
            re.I,
        )
        name = match[1] if match else ""
    peer = get("peer").replace(" ", "").upper()
    reference = get("reference")
    if len(name) > 500 or len(purpose) > 10000 or len(peer) > 80 or len(reference) > 512:
        raise ValueError("Ein Buchungsfeld ist ungewöhnlich lang.")
    # Keep counterparty IBAN and customer reference in the signature, not the original CSV.
    statement.rows.append(
        (
            when,
            name or purpose[:160] or "Unbekannt",
            purpose,
            amount,
            "csv|" + peer + "|" + reference,
            peer,
            salary_hint,
            amount < 0 and interest_label(detail),
        )
    )


def parse(raw, current, bank="dkb", *, loan=False):
    if bank not in BANKS:
        raise ValueError("Unbekanntes Bankprofil.")
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Bitte eine CSV-Datei mit höchstens 4 MiB auswählen.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("cp1252")
        except UnicodeDecodeError:
            raise ValueError("Bitte die Datei als UTF-8 oder Windows-1252 exportieren.") from None
    if "\x00" in text:
        raise ValueError("Bitte die CSV-Datei direkt aus dem Onlinebanking verwenden.")
    # Seek the actual header after any metadata lines.
    for delimiter in (";", "\t", ","):
        reader = csv.reader(
            io.StringIO(text, newline=""), delimiter=delimiter, strict=True, skipinitialspace=True
        )
        preamble = []
        try:
            for row in reader:
                if reader.line_num > 40:
                    break
                if len(row) >= 3 and any(column(c) in FIELDS["date"] for c in row):
                    break
                preamble.append(row)
            else:
                continue
        except csv.Error:
            continue
        if reader.line_num > 40:
            continue
        mapping = header(row, bank)
        if "amount" not in mapping and not {"debit", "credit"} <= mapping.keys():
            continue
        if "purpose" not in mapping and "text" not in mapping:
            continue
        statement = Statement(bank=bank)
        for meta in preamble:
            statement.metadata(meta)
        if (
            "partner" not in mapping
            and not {"sender", "receiver"} <= mapping.keys()
            and not (bank in ("comdirect", "commerzbank", "consors") and "text" in mapping)
            and not (loan or statement.loan)
        ):
            continue
        width = len(row)
        while width and not row[width - 1].strip():
            width -= 1
        try:
            for row in reader:
                if not any(c.strip() for c in row):
                    continue
                if len(statement.rows) + statement.pending >= MAX_ROWS:
                    raise ValueError(
                        "Maximal 10.000 Umsätze pro Datei. Bitte in kleinere Zeiträume aufteilen."
                    )
                if len(row) < width or any(c.strip() for c in row[width:]):
                    raise ValueError("Die Anzahl der Spalten stimmt nicht mit der Kopfzeile überein.")
                read_row(statement, mapping, row, current)
        except csv.Error:
            raise ValueError(
                f"CSV-Zeile {reader.line_num} ist ungültig. Bitte den Originalexport verwenden."
            ) from None
        except ValueError as exc:
            raise ValueError(f"CSV-Zeile {reader.line_num} · {exc}") from None
        if not statement.rows and not statement.pending:
            raise ValueError("Die Datei enthält keine Umsätze.")
        return statement
    raise ValueError(
        f"Kein passender Export für {BANKS[bank].name} erkannt. Bitte Bank und Spalten der Umsatzliste prüfen."
    )


class Preview:
    """One-use preview scoped to the current session and invalidated by every write."""

    def __init__(self, data, raw, target, current, bank="dkb"):
        accounts = data["accounts"]
        selected = accounts.get(target)
        statement = parse(raw, current, bank, loan=bool(selected and selected["role"] == "loan"))
        self.token = secrets.token_urlsafe(24)
        self.current = current.isoformat()
        self.statement = statement
        existing = ledger.account_by_iban(data, statement.iban)
        if target == "new":
            if existing:
                raise ValueError(
                    "Für diese IBAN gibt es bereits ein Konto. Bitte automatische Zuordnung wählen."
                )
        elif target:
            if not selected or (statement.iban and existing != selected and selected["role"] != "loan"):
                raise ValueError(
                    "Das gewählte Konto passt nicht zur CSV-IBAN. Bitte automatische Zuordnung wählen."
                )
            if statement.iban and existing != selected:
                ledger.unbound_loan(data, target, statement.iban)
            existing = selected
        elif not statement.iban and accounts:
            raise ValueError(
                "Keine eigene IBAN erkannt. Wähle ein Zielkonto oder ausdrücklich „Neues Konto“."
            )
        self.existing = existing
        # The staging copy shares unchanged rows only. ingest appends new rows and changes one account.
        self.data = dict(data, entries=data["entries"].copy(), accounts=accounts.copy())
        if existing:
            if (
                existing.get("bank", "dkb" if existing.get("csv") or existing.get("iban") else bank)
                != bank
            ):
                raise ValueError("Das Bankprofil passt nicht zum Zielkonto.")
            key = existing["id"]
            self.data["accounts"][key] = existing.copy()
            if statement.iban:
                self.data["accounts"][key]["iban"] = statement.iban
        else:
            title = statement.title + (" ·· " + statement.iban[-4:] if statement.iban else "")
            role = "loan" if statement.loan else "reserve" if statement.savings else "budget"
            key = ledger.add_account(self.data, title, role, 0, statement.iban)
        self.account = self.data["accounts"][key]
        self.account["bank"] = bank
        self.added = []
        ledger.ingest(
            self.data, key, self.account["balance"], statement.rows, source="csv", added=self.added
        )
        self.staged = self.data
        last_day = reconciliation.last_day(self.data, self.account)
        self.file_balance_ok = statement.balance is not None and (
            not statement.asof or last_day <= statement.asof <= self.current
        )

    def checks(self):
        """Preview each balance option without recording dates or changing the vault."""
        s = self.statement
        account = self.account
        points = reconciliation.history(self.data, account)
        rows = reconciliation.postings(self.data, account["id"])

        def result(day, balance):
            return reconciliation.assess(reconciliation.with_balance(points, day, balance, s.pending), rows, day)

        checks = {"manual": result(self.current, None)}
        if self.existing:
            checks["keep"] = reconciliation.assess(points, rows, account.get("asof"), account["balance"])
        if self.file_balance_ok:
            checks["file"] = result(s.asof, s.balance)
        return checks

    def summary(self):
        s = self.statement
        days = [r[0] for r in s.rows]
        describe = ledger.merchant_lookup(self.data)
        sample = []
        for r in sorted(self.added, key=lambda r: r["date"], reverse=True)[:5]:
            classified = describe(r)
            sample.append(
                {key: classified[key] for key in ("date", "shop", "category", "note", "cents", "logo")}
            )
        return dict(
            token=self.token,
            bank=BANKS[s.bank].name,
            existing=bool(self.existing),
            account=self.account["name"],
            role=self.account["role"],
            linkIban=bool(s.iban and self.existing and not self.existing["iban"]),
            suffix=s.iban[-4:],
            asof=s.asof,
            balance=s.balance,
            previousDate=self.account.get("asof", ""),
            previous=self.existing["balance"] if self.existing else None,
            fileBalanceOk=self.file_balance_ok,
            checks=self.checks(),
            first=min(days, default=""),
            last=max(days, default=""),
            added=len(self.added),
            duplicates=len(days) - len(self.added),
            pending=s.pending,
            incoming=sum(r["cents"] for r in self.added if r["cents"] > 0),
            outgoing=-sum(r["cents"] for r in self.added if r["cents"] < 0),
            sample=sample,
        )

    def confirm(self, fields):
        if not self.added and not (self.existing and self.statement.rows):
            raise ValueError("Die Datei enthält keine gebuchten Umsätze.")
        # A failed evaluation may be retried with a different balance option.
        key = self.account["id"]
        self.account = self.staged["accounts"][key].copy()
        self.data = dict(self.staged, accounts=self.staged["accounts"] | {key: self.account})
        mode = fields.get("mode")
        updated = datetime.now(ledger.BERLIN).isoformat()
        if not self.existing:
            if fields.get("role") not in ledger.ROLES:
                raise ValueError("Bitte eine Kontorolle wählen.")
            self.account.update(name=label(fields["name"]), role=fields["role"])
        if mode == "file" and self.file_balance_ok:
            ledger.observe_balance(self.data, self.account["id"], self.statement.balance, "csv",
                                   self.statement.asof, updated, self.statement.pending)
        elif mode == "manual":
            ledger.observe_balance(self.data, self.account["id"], fields["balance"], "manual",
                                   self.current, updated, self.statement.pending)
        elif mode != "keep" or not self.existing:
            raise ValueError("Bitte den aktuellen Kontostand angeben.")
        else:
            reconciliation.remember(self.data, self.account)
        self.data["updated"] = updated
        dates = [r[0] for r in self.statement.rows]
        self.account["csv"] = dict(
            imported=self.data["updated"],
            first=min(dates),
            last=max(dates),
            added=len(self.added),
            total=len(dates),
        )
        return self.data
