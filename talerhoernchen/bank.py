"""One short-lived process per explicitly requested, read-only FinTS dialog."""

import base64
import logging
import time
import warnings
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import partial

from fints.camt_parser import camt053_to_dict
from fints.client import FinTS3PinTanClient, NeedTANResponse
from fints.exceptions import FinTSClientPINError, FinTSClientTemporaryAuthError, FinTSConnectionError

from banks import resolve
from ledger import BERLIN, today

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
    while isinstance(result, NeedTANResponse):
        if time.monotonic() >= deadline:
            raise BankError("Zeit für die Freigabe abgelaufen.")
        if result.decoupled:
            notify("approval")
            time.sleep(5)
            result = client.send_tan(result, "")
        else:
            message = {"challenge": text(result.challenge)[:2000]}
            if result.challenge_matrix:
                mime, image = result.challenge_matrix
                if mime not in ("image/png", "image/jpeg") or len(image) > 262144:
                    raise BankError("Dieses TAN-Bild wird nicht unterstützt.")
                message["image"] = f"data:{mime};base64," + base64.b64encode(image).decode("ascii")
            elif result.challenge_hhduc:
                raise BankError("Für dieses Verfahren wird ein optischer TAN-Generator benötigt.")
            tan = notify("tan", message)
            if time.monotonic() >= deadline:
                raise BankError("Zeit für die TAN-Eingabe abgelaufen.")
            result = client.send_tan(result, tan)
    notify("loading")
    return result


def read_dkb(login, pin, product, days, notify, choose):
    return read_bank(resolve({}), login, pin, product, days, notify, choose)


def select_method(client, connection, notify):
    client.fetch_tan_mechanisms()
    methods = {
        key: method
        for key, method in client.get_tan_mechanisms().items()
        if getattr(method, "tan_process", "2") == "2"
    }
    if connection.bank == "dkb" and APP in methods:
        method = APP
    elif len(methods) == 1:
        method = next(iter(methods))
    elif methods:
        choices = {key: text(value.name) or str(key) for key, value in methods.items()}
        method = notify("method", {"choices": choices})
        if method not in choices:
            raise BankError("Ungültiges Freigabeverfahren.")
    elif client.get_current_tan_mechanism() == "999" and (
        not client.allowed_security_functions or "999" in client.allowed_security_functions
    ):
        return
    else:
        raise BankError("Kein unterstütztes Freigabeverfahren verfügbar.")
    client.set_tan_mechanism(method)


def read_bank(connection, login, pin, product, days, notify, choose, medium=None, customer=None):
    client = FinTS3PinTanClient(
        connection.blz,
        login,
        pin,
        connection.url,
        product_id=product,
        product_version="0.5",
        tan_medium=medium,
        customer_id=customer,
    )
    session = client.connection.session
    session.trust_env = False
    session.post = partial(session.post, timeout=(10, 30), allow_redirects=False)
    with session:
        select_method(client, connection, notify)
        with client:
            client.init_tan_response = approve(client, client.init_tan_response, notify)
            accounts = approve(client, client.get_sepa_accounts(), notify)
            if not accounts:
                raise BankError("Keine Konten im Bankzugang gefunden.")
            selected = choose([a.iban for a in accounts])
            results = []
            for account in accounts:
                if account.iban in selected:
                    results.append(
                        (account.iban, selected[account.iban], *statement(client, account, days, notify))
                    )
            if not results:
                raise BankError("Kein Konto ausgewählt.")
            return results


def statement(client, account, days, notify):
    balance = approve(client, client.get_balance(account), notify)
    if balance is None:
        raise BankError("Die Bank hat keinen gebuchten Saldo geliefert.")
    received = datetime.now(BERLIN).isoformat()
    stamp = getattr(balance, "date", None)
    asof = stamp.isoformat()[:10] if isinstance(stamp, date) else ""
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
    return cents(balance.amount), [convert(r) for r in records], asof, received


def worker(pipe, connection, login, pin, product, days, medium, customer):
    def notify(stage, payload=None):
        pipe.send((stage, payload))
        if stage not in ("selection", "method", "tan"):
            return
        if not pipe.poll(130):
            raise BankError("Zeit für die Eingabe abgelaufen.")
        return pipe.recv()

    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    try:
        try:
            result = read_bank(
                connection,
                login,
                pin,
                product,
                days,
                notify,
                lambda accounts: notify("selection", {"accounts": accounts}),
                medium,
                customer,
            )
        except BankError as error:
            pipe.send(("error", str(error)))
        except (FinTSClientPINError, FinTSClientTemporaryAuthError):
            pipe.send(("error", "Bankanmeldung abgelehnt. Bitte Zugang vor erneutem Versuch prüfen."))
        except FinTSConnectionError:
            pipe.send(("error", "Die Bankverbindung ist fehlgeschlagen."))
        except Exception:
            pipe.send(("error", "FinTS-Abruf fehlgeschlagen. Zugang, Produkt-ID und Freigabe prüfen."))
        else:
            pipe.send(("result", result))
    except (BrokenPipeError, OSError):
        pass
    finally:
        pipe.close()
