"""Read German DKB statements in memory. Preview and commit use the same staged entries."""

import csv
import io
import re
import secrets
from dataclasses import dataclass, field
from datetime import date, datetime

import ledger
from merchants import decorate, label, number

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
    iban: str = ""
    title: str = "DKB-Girokonto"
    balance: int | None = None
    asof: str = ""
    pending: int = 0
    rows: list = field(default_factory=list)

    def metadata(self, cells):
        if not cells:
            return
        text = clean(" ".join(cells))
        first = column(cells[0])
        if "tagesgeld" in text.casefold():
            self.title = "DKB-Tagesgeld"
        if match := IBAN.search(text):
            iban = re.sub(r"\s+", "", match.group()).upper()
            if self.iban and self.iban != iban:
                raise ValueError("Bitte pro Datei genau ein Konto importieren.")
            self.iban = iban
        if first.startswith(("kontostand", "saldo", "endsaldo")):
            stamp = DAY.search(text)
            if stamp:
                self.asof = day(stamp.group())
            tail = text[stamp.end() :] if stamp else " ".join(cells[1:])
            try:
                self.balance = money(tail.strip(" :"))
            except ValueError:
                # The closing balance can be supplied manually. Never infer it from a filtered file.
                self.balance = None


FIELDS = {
    "date": {"buchungsdatum", "buchungstag"},
    "amount": {"betrag", "betrageur", "betragineur"},
    "status": {"status", "buchungsstatus"},
    "sender": {"zahlungspflichtiger", "zahlungspflichtige", "auftraggeber", "absender"},
    "receiver": {"zahlungsempfaengerin", "zahlungsempfaenger", "empfaenger", "beguenstigter"},
    "partner": {
        "auftraggeberbeguenstigter",
        "beguenstigterauftraggeber",
        "auftraggeberempfaenger",
        "zahlungspartner",
        "empfaengerauftraggeber",
    },
    "purpose": {"verwendungszweck"},
    "peer": {"iban", "kontonummer", "ibankontonummer", "kontonummeriban", "gegeniban"},
    "reference": {"kundenreferenz"},
    "currency": {"waehrung"},
}


def header(row):
    mapping = {}
    for i, cell in enumerate(row):
        key = column(cell)
        for name, aliases in FIELDS.items():
            if key in aliases:
                if name in mapping:
                    raise ValueError("Spalte mehrfach vorhanden. Bitte den Originalexport verwenden.")
                mapping[name] = i
    return mapping


def read_row(statement, mapping, row, current):
    def get(key):
        return clean(row[mapping[key]]) if key in mapping else ""

    status = column(get("status"))
    if status in ("vorgemerkt", "ausstehend", "reserviert", "pending", "nichtgebucht"):
        statement.pending += 1
        return
    if "status" in mapping and status not in ("gebucht", "booked"):
        raise ValueError("Unbekannter Buchungsstatus.")
    when = day(get("date"))
    if when > current.isoformat() or when < "1900-01-01":
        raise ValueError("Das Buchungsdatum liegt außerhalb des zulässigen Zeitraums.")
    if get("currency").upper() not in ("", "EUR", "€"):
        raise ValueError("Nur Buchungen in Euro werden unterstützt.")
    amount = money(get("amount"))
    purpose = get("purpose")
    name = get("sender" if amount > 0 else "receiver") or get("partner")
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
        )
    )


def parse(raw, current):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Bitte eine CSV-Datei mit höchstens 4 MiB auswählen.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("cp1252")
        except UnicodeDecodeError:
            raise ValueError("Bitte die DKB-Datei als UTF-8 oder Windows-1252 exportieren.") from None
    if "\x00" in text:
        raise ValueError("Bitte die CSV-Datei direkt aus dem DKB-Banking verwenden.")
    # Seek the actual header. The number of metadata lines varies between DKB exports.
    for delimiter in (";", "\t", ","):
        reader = csv.reader(
            io.StringIO(text, newline=""), delimiter=delimiter, strict=True, skipinitialspace=True
        )
        preamble = []
        try:
            for row in reader:
                if reader.line_num > 40:
                    break
                if any(column(c) in FIELDS["date"] for c in row):
                    break
                preamble.append(row)
            else:
                continue
        except csv.Error:
            continue
        if reader.line_num > 40:
            continue
        mapping = header(row)
        if not {"date", "amount", "purpose"} <= mapping.keys() or not (
            "partner" in mapping or {"sender", "receiver"} <= mapping.keys()
        ):
            continue
        statement = Statement()
        for meta in preamble:
            statement.metadata(meta)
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
        "Kein passender DKB-Export erkannt. Bitte Girokonto oder Tagesgeld als CSV exportieren."
    )


class Preview:
    """One-use preview scoped to the current session and invalidated by every write."""

    def __init__(self, data, raw, target, current):
        statement = parse(raw, current)
        self.token = secrets.token_urlsafe(24)
        self.current = current.isoformat()
        self.statement = statement
        accounts = data["accounts"]
        existing = next(
            (a for a in accounts.values() if a["iban"] and a["iban"] == statement.iban), None
        )
        if target == "new":
            if existing:
                raise ValueError(
                    "Für diese IBAN gibt es bereits ein Konto. Bitte automatische Zuordnung wählen."
                )
        elif target:
            selected = accounts.get(target)
            if not selected or (statement.iban and existing != selected):
                raise ValueError(
                    "Das gewählte Konto passt nicht zur CSV-IBAN. Bitte automatische Zuordnung wählen."
                )
            existing = selected
        elif not statement.iban and accounts:
            raise ValueError(
                "Keine eigene IBAN erkannt. Wähle ein Zielkonto oder ausdrücklich „Neues Konto“."
            )
        self.existing = existing
        # The staging copy shares unchanged rows only. ingest appends new rows and changes one account.
        self.data = dict(data, entries=data["entries"].copy(), accounts=accounts.copy())
        if existing:
            key = existing["id"]
            self.data["accounts"][key] = existing.copy()
        else:
            title = statement.title + (" ·· " + statement.iban[-4:] if statement.iban else "")
            key = ledger.add_account(
                self.data, title, "reserve" if "Tagesgeld" in title else "budget", 0, statement.iban
            )
        self.account = self.data["accounts"][key]
        self.added = []
        ledger.ingest(
            self.data, key, self.account["balance"], statement.rows, source="csv", added=self.added
        )
        self.file_balance_ok = statement.balance is not None and (
            not statement.asof or self.account.get("asof", "") <= statement.asof <= self.current
        )

    def summary(self):
        s = self.statement
        days = [r[0] for r in s.rows]
        rules = sorted(self.data["rules"].values(), key=lambda rule: rule["priority"], reverse=True)
        own = {a["iban"] for a in self.data["accounts"].values() if a["iban"]}
        sample = []
        for r in sorted(self.added, key=lambda r: r["date"], reverse=True)[:5]:
            classified = decorate(r, [rule for rule in rules if r["seq"] > rule["after"]], own)
            sample.append(
                {key: classified[key] for key in ("date", "shop", "category", "cents", "logo")}
            )
        return dict(
            token=self.token,
            existing=bool(self.existing),
            account=self.account["name"],
            role=self.account["role"],
            suffix=s.iban[-4:],
            asof=s.asof,
            balance=s.balance,
            previousDate=self.account.get("asof", ""),
            previous=self.existing["balance"] if self.existing else None,
            fileBalanceOk=self.file_balance_ok,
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
        mode = fields.get("mode")
        if mode == "file" and self.file_balance_ok:
            self.account.update(balance=self.statement.balance, asof=self.statement.asof or "")
        elif mode == "manual":
            self.account.update(balance=number(fields["balance"], -(10**12)), asof=self.current)
        elif mode != "keep" or not self.existing:
            raise ValueError("Bitte den aktuellen Kontostand angeben.")
        if not self.existing:
            if fields.get("role") not in ledger.ROLES:
                raise ValueError("Bitte eine Kontorolle wählen.")
            self.account.update(name=label(fields["name"]), role=fields["role"])
        self.data["updated"] = datetime.now(ledger.BERLIN).isoformat()
        dates = [r[0] for r in self.statement.rows]
        self.account["csv"] = dict(
            imported=self.data["updated"],
            first=min(dates),
            last=max(dates),
            added=len(self.added),
            total=len(dates),
        )
        return self.data
