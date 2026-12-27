"""One short-lived process per explicitly requested, read-only DKB dialog."""

import logging
import time
import warnings
from datetime import timedelta
from decimal import Decimal
from functools import partial

from fints.camt_parser import camt053_to_dict
from fints.client import FinTS3PinTanClient, NeedTANResponse
from fints.exceptions import FinTSClientPINError, FinTSClientTemporaryAuthError, FinTSConnectionError

from ledger import today

ENDPOINT = "https://fints.dkb.de/fints"
BLZ = "12030000"
APP = "940"


class BankError(Exception):
    """Only provide messages written here to the UI."""


def cents(amount):
    if amount.currency != "EUR":
        raise BankError("Nur Buchungen und Salden in EUR werden unterstützt.")
    value = Decimal(str(amount.amount)) * 100
    if not value.is_finite() or value != value.to_integral_value():
        raise BankError("Ungültiger Betrag im Kontoauszug.")
    return int(value)


def text(value):
    if isinstance(value, (list, tuple)):
        return " ".join(text(part) for part in value)
    return " ".join(str(value or "").split())


def convert(record):
    day = record.get("entry_date") or record.get("guessed_entry_date") or record["date"]
    name = text(record.get("applicant_name"))
    purpose = text(record.get("purpose")) or text(record.get("transaction_details"))
    return (
        day.isoformat(),
        name or purpose or "Unbekannt",
        purpose,
        cents(record["amount"]),
        text(record.get("bank_reference")),
        text(record.get("applicant_iban")).replace(" ", "").upper(),
    )


def approve(client, result, notify):
    if not isinstance(result, NeedTANResponse):
        return result
    deadline = time.monotonic() + 120
    notify("approval")
    while isinstance(result, NeedTANResponse):
        if not result.decoupled:
            raise BankError("Das Konto verlangt ein anderes Verfahren als die DKB-App.")
        if time.monotonic() >= deadline:
            raise BankError("Zeit für die DKB-Freigabe abgelaufen.")
        time.sleep(5)
        result = client.send_tan(result, "")
    notify("loading")
    return result


def read_dkb(login, pin, product, days, notify, choose):
    client = FinTS3PinTanClient(BLZ, login, pin, ENDPOINT, product_id=product, product_version="0.1")
    session = client.connection.session
    session.trust_env = False
    session.post = partial(session.post, timeout=(10, 30), allow_redirects=False)
    with session:
        client.fetch_tan_mechanisms()
        if APP not in client.get_tan_mechanisms():
            raise BankError("Die Bank bietet für diesen Zugang keine DKB-App-Freigabe (940) an.")
        client.set_tan_mechanism(APP)
        with client:
            client.init_tan_response = approve(client, client.init_tan_response, notify)
            accounts = approve(client, client.get_sepa_accounts(), notify)
            if not accounts:
                raise BankError("Keine Konten im DKB-Zugang gefunden.")
            selected = choose([a.iban for a in accounts])
            results = []
            for account in accounts:
                if account.iban in selected:
                    balance, records = statement(client, account, days, notify)
                    results.append((account.iban, selected[account.iban], balance, records))
            if not results:
                raise BankError("Kein Konto ausgewählt.")
            return results


def statement(client, account, days, notify):
    balance = approve(client, client.get_balance(account), notify)
    if balance is None:
        raise BankError("Die DKB hat keinen gebuchten Saldo geliefert.")
    end = today()
    result = approve(
        client,
        client.get_transactions(
            account, start_date=end - timedelta(days=days - 1), end_date=end, include_pending=False
        ),
        notify,
    )
    # After a TAN the CAMT continuation returns (booked, pending) XML.
    if isinstance(result, tuple):
        records = (r for stream in result[0] for r in camt053_to_dict(stream))
    else:
        records = (t.data for t in result)
    return cents(balance.amount), [convert(r) for r in records]


def worker(pipe, login, pin, product, days):
    def choose(accounts):
        pipe.send(("selection", accounts))
        if not pipe.poll(130):
            raise BankError("Kontoauswahl abgelaufen.")
        return pipe.recv()

    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    try:
        try:
            result = read_dkb(login, pin, product, days, lambda s: pipe.send((s, None)), choose)
        except BankError as error:
            pipe.send(("error", str(error)))
        except (FinTSClientPINError, FinTSClientTemporaryAuthError):
            pipe.send(("error", "DKB-Anmeldung abgelehnt. Bitte Zugang vor erneutem Versuch prüfen."))
        except FinTSConnectionError:
            pipe.send(("error", "Die DKB-Verbindung ist fehlgeschlagen."))
        except Exception:
            pipe.send(("error", "DKB-Abruf fehlgeschlagen. Zugang, Produkt-ID und Freigabe prüfen."))
        else:
            pipe.send(("result", result))
    except (BrokenPipeError, OSError):
        pass
    finally:
        pipe.close()
