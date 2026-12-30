"""Single-process Ingress server. Every live operation needs an unlocked session."""

import argparse
import json
import multiprocessing
import os
import re
import secrets
import sys
import threading
import time
from copy import deepcopy
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, request
from waitress import serve

import bank
import banks
import budget_update
import dkb_csv
import demo as sample
from forecast_cache import Learning
import forecasting
import ha_calendar
import ledger
import reconciliation
from product import bundled_id, valid_id
from vault import CIPHERS, PROFILES, Vault, VaultError

IDLE = 15 * 60
# Keep bank access disabled until Talerhörnchen has a registered product ID.
FINTS_AVAILABLE = False


class Session:
    def __init__(self, path, demo, days):
        self.mutex = threading.RLock()
        self.vault = Vault(path)
        self.demo = demo
        self.days = days
        self.process = None
        self.next_try = 0
        self.lock()
        if demo:
            self.vault.data = sample.example()

    def cancel(self):
        if self.process is not None:
            self.process.terminate()
            self.process = None
        self.status = {"stage": "idle"}
        self.bank_preview = None

    def lock(self):
        self.cancel()
        self.csv = None
        self.budget_day = None
        self.token = None
        self.expires = 0
        self.owner = None
        self.vault.lock()

    def expire(self):
        with self.mutex:
            if self.token and time.monotonic() >= self.expires:
                self.lock()

    def start_period(self, current, view=None, *, learning=None):
        if self.budget_day == current or self.csv is not None or self.bank_preview is not None:
            return
        if view is None:
            # The midnight tick has no subsequent state_for call to save its work.
            updated = self.rolled_snapshot(self.vault.data, current)
        else:
            updated = budget_update.rollover(self.vault.data, current, view, learning=learning)
        if updated is not self.vault.data:
            self.save(updated)
        self.budget_day = current

    def tick(self):
        with self.mutex:
            self.expire()
            if self.token and self.budget_day is not None:
                # A session can cross midnight. Never unlock a vault or extend
                # its lifetime. Failed writes are retried on the next data access.
                try:
                    self.start_period(ledger.today())
                except (OSError, VaultError, ValueError, ArithmeticError, LookupError, TypeError):
                    self.budget_day = None

    def save(self, data):
        if self.demo:
            self.vault.data = data
        else:
            self.vault.save(data)
        self.csv = None
        if self.bank_preview is not None:
            self.bank_preview = None
            self.status = {"stage": "idle"}

    @staticmethod
    def rolled_snapshot(data, current):
        # If rollover needs an overview, keep its learning with the edit.
        if not data["budgets"]:
            return data
        learning = Learning(data)
        updated = budget_update.rollover(data, current, learning=learning)
        return learning.attach(updated)

    def update_budget(self, current):
        data = self.vault.data
        if self.demo or "budgetUpdate" in data:
            return
        updated = budget_update.prepare(data, current)
        if updated is None:
            # Do not rewrite an unaffected vault just for opening it. The next
            # ordinary save will include the marker before any new assignments.
            data["budgetUpdate"] = {}
        else:
            self.save(updated)

    def enable_virtual_savings(self, current):
        # Older vaults have no start date for automatic earmarks. Do not invent
        # savings in months the user managed manually before the update.
        data = self.vault.data
        updates = {
            key: dict(goal, virtualFrom=current.isoformat())
            for key, goal in data["goals"].items()
            if not goal["account"] and "virtualFrom" not in goal
        }
        if updates:
            self.save(dict(data, goals=data["goals"] | updates))

    def start(self, fields, image_product=""):
        if self.demo or self.process is not None or self.bank_preview is not None:
            abort(409)
        data = self.vault.data
        connection = banks.resolve(fields)
        medium, customer = fields.get("medium", ""), fields.get("customer", "")
        if not all(isinstance(s, str) and len(s) <= 128 for s in (medium, customer)):
            raise ValueError("Bitte TAN-Medium und Kunden-ID prüfen.")
        login, pin = fields.get("login"), fields.get("pin")
        if not all(isinstance(s, str) and 0 < len(s) <= 128 for s in (login, pin)):
            raise ValueError("Anmeldename und PIN sind erforderlich.")
        product = image_product or fields.get("product")
        if not valid_id(product):
            raise ValueError("Bitte eine gültige FinTS-Produkt-ID eintragen.")
        if fields.get("remember") is not True:
            logins = ledger.bank_logins(data)
            if connection.key in logins:
                del logins[connection.key]
                self.save(dict(data, login="", logins=logins))
        ctx = multiprocessing.get_context("spawn")
        reader, writer = ctx.Pipe()
        process = ctx.Process(
            target=bank.worker,
            args=(writer, connection, login, pin, product, self.days, medium or None, customer or None),
            daemon=True,
        )
        process.start()
        writer.close()
        self.process = process
        self.status = {"stage": "loading"}
        remembered_login = login if fields.get("remember") is True else ""
        threading.Thread(
            target=self.monitor,
            daemon=True,
            args=(process, reader, connection, remembered_login, None if image_product else product),
        ).start()

    def select(self, fields):
        stage = self.status["stage"]
        if stage == "reconcile":
            if fields.get("accept") is not True or fields.get("token") != self.status["token"]:
                abort(409)
            count = self.status["count"]
            self.save(self.rolled_snapshot(self.bank_preview, ledger.today()))
            self.status = {"stage": "done", "count": count}
            return
        if stage in ("tan", "method"):
            value = fields.get(stage)
            if stage == "method" and value not in self.status["choices"]:
                raise ValueError("Bitte ein angebotenes Verfahren auswählen.")
            if stage == "tan" and (
                not isinstance(value, str) or not re.fullmatch("[0-9A-Za-z]{4,16}", value)
            ):
                raise ValueError("Bitte die TAN prüfen.")
            self.pipe.send(value)
            self.status = {"stage": "loading"}
            return
        if stage != "selection":
            abort(409)
        selection = {}
        for account, role in fields["selected"].items():
            if account not in self.status["accounts"] or not isinstance(role, str):
                raise ValueError("Ungültige Kontoauswahl.")
            if role.startswith("loan:"):
                ledger.unbound_loan(self.vault.data, role.removeprefix("loan:"), account)
                if role in selection.values():
                    raise ValueError("Bitte jede IBAN einem eigenen Kreditkonto zuordnen.")
            elif role not in ledger.ROLES:
                raise ValueError("Ungültige Kontoauswahl.")
            selection[account] = role
        if not selection:
            raise ValueError("Bitte mindestens ein Konto wählen.")
        self.pipe.send(selection)
        self.status = {"stage": "loading"}

    def monitor(self, process, reader, connection, login, product):
        error = "Der Abruf wurde unterbrochen oder dauerte zu lange."
        deadline = time.monotonic() + 420
        try:
            with reader:
                while reader.poll(max(0, deadline - time.monotonic())):
                    stage, payload = reader.recv()
                    with self.mutex:
                        if self.process is not process:
                            return
                        if stage == "error":
                            error = payload
                            break
                        if stage in ("selection", "method", "tan"):
                            self.status = {"stage": stage, **payload}
                            self.pipe = reader
                            continue
                        if stage == "result":
                            updated = deepcopy(self.vault.data)
                            count = 0
                            imported = []
                            for iban, role, balance, rows, asof, received in payload:
                                if role.startswith("loan:"):
                                    old = ledger.unbound_loan(updated, role.removeprefix("loan:"), iban)
                                    if old.get("bank", connection.bank) != connection.bank:
                                        raise ValueError("Das Bankprofil passt nicht zum Kreditkonto.")
                                    old["iban"] = iban
                                    role = "loan"
                                else:
                                    old = ledger.account_by_iban(updated, iban)
                                name = (
                                    old["name"]
                                    if old
                                    else banks.BANKS[connection.bank].name + " ·· " + iban[-4:]
                                )
                                # Keep the last observed balance until ingest has captured it.
                                key = ledger.add_account(updated, name, role, old["balance"] if old else balance, iban)
                                imported.append(key)
                                updated["accounts"][key]["bank"] = connection.bank
                                count += ledger.ingest(
                                    updated,
                                    key,
                                    balance,
                                    rows,
                                    source="fints",
                                    asof=asof,
                                    received=received,
                                )
                            logins = ledger.bank_logins(updated)
                            if login:
                                logins[connection.key] = login
                            updated.update(login="", logins=logins)
                            if product is not None:
                                updated["product"] = product
                            checks = reconciliation.summaries(updated)
                            issues = [dict(name=updated["accounts"][key]["name"], check=checks[key])
                                      for key in imported if checks[key]["status"] == "difference"]
                            if issues:
                                # Close the bank connection now. Keep the whole batch in memory
                                # until accepted, cancelled, locked or invalidated by a write.
                                self.bank_preview = updated
                                self.status = dict(stage="reconcile", count=count, accounts=issues,
                                                   token=secrets.token_urlsafe(24))
                            else:
                                self.save(self.rolled_snapshot(updated, ledger.today()))
                                self.status = {"stage": "done", "count": count}
                            self.process = None
                            return
                        self.status = {"stage": stage}
        except (EOFError, OSError, VaultError, ValueError):
            pass
        finally:
            with self.mutex:
                if self.process is process:
                    self.process = None
                    self.status = {"stage": "error", "message": error}
            process.join(1)
            if process.is_alive():
                process.kill()
                process.join()
            process.close()


def create_app(folder, demo=True, local=False, days=90, fints=False):
    vault_path = Path(folder) / "konto.vault"
    fints = FINTS_AVAILABLE and fints and not demo and not local
    image_product = bundled_id() if fints else ""
    # A reset option must not hide an installed vault. Keep local --demo isolated.
    if not local and demo and vault_path.exists():
        demo = False
    calendar_enabled = not local and not demo
    app = Flask(__name__)
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"] = 196608
    active = Session(vault_path, demo, days)
    app.extensions["active"] = active

    @app.before_request
    def guard():
        allowed = "127.0.0.1" if local else "172.30.32.2"
        if request.remote_addr != allowed or (
            local and request.host.split(":")[0] not in ("localhost", "127.0.0.1")
        ):
            abort(403)
        if request.method == "POST":
            upload = request.path == "/api/csv-preview"
            if upload:
                request.max_content_length = dkb_csv.MAX_BYTES
            valid_format = request.mimetype == "application/octet-stream" if upload else request.is_json
            if not valid_format or request.headers.get("X-Talerhoernchen") != "1":
                abort(403)

    @app.after_request
    def headers(response):
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'",
            }
        )
        return response

    @app.get("/")
    def index():
        # Expose the password field to autofill before the first JavaScript fetch.
        return render_template("index.html", demo=demo, exists=not demo and vault_path.exists())

    @app.get("/api/info")
    def info():
        exists = not demo and active.vault.path.exists()
        try:
            spec = active.vault.read_format() if exists else None
        except (OSError, VaultError):
            spec = None
        return jsonify(
            demo=demo,
            exists=exists,
            idle=IDLE,
            days=days,
            fints=fints,
            haCalendar=calendar_enabled,
            bundledProduct=bool(image_product),
            keyfile=bool(spec and spec.keyfile),
            passkeyScope=spec.passkey_scope(request.headers.get("X-Remote-User-Id")) if spec else None,
            banks=banks.public(),
            profiles={k: dict(memory=m // 1024, passes=p) for k, (_, p, m) in PROFILES.items()},
            ciphers={str(k): name for k, (name, _) in CIPHERS.items()},
        )

    def state_for(data, current, fields, *, importing=False):
        learning = Learning(data)

        def overview(snapshot):
            return ledger.overview(snapshot, current, fields.get("month"), fields.get("budgetOffset"),
                                   learning=learning)

        state = overview(data)
        if importing:
            # Keep the new plan and its triggering salary in one atomic save.
            updated = budget_update.rollover(data, current, state, learning=learning)
        else:
            active.start_period(current, state, learning=learning)
            updated = active.vault.data
        if updated["budgets"] is not data["budgets"]:
            state = overview(updated)
        tracked = forecasting.track(learning.attach(updated), state, current)
        if importing:
            updated = tracked
        elif tracked is not updated and active.csv is None and active.bank_preview is None:
            active.save(tracked)
            updated = tracked
        if not fints or image_product:
            state.pop("product", None)
        if not demo:
            state["vault"] = active.vault.spec.describe()
            state["calendarLinked"] = calendar_enabled and bool(updated.get("calendarWebhook"))
            if not state["budgetPeriod"]["offset"] and (report := budget_update.visible(updated, state)):
                state["budgetUpdate"] = report
        return updated, state

    @app.post("/api/<action>")
    def api(action):
        fields = {} if action == "csv-preview" else request.get_json()
        if not isinstance(fields, dict):
            abort(400)
        owner = request.headers.get("X-Remote-User-Id")
        with active.mutex:
            active.expire()
            try:
                if action == "unlock" and not demo:
                    if time.monotonic() < active.next_try:
                        return jsonify(error="Bitte kurz warten und erneut versuchen."), 429
                    active.next_try = time.monotonic() + 1
                    initial = dict(ledger.empty(), budgetUpdate={}) if fields.get("create") is True else None
                    active.vault.open(
                        fields.get("password"),
                        initial,
                        file=fields.get("keyfile"),
                        profile=fields.get("profile", "standard"),
                        cipher=fields.get("cipher", 1),
                        passkey=fields.get("passkey"),
                        owner=owner,
                    )
                    active.cancel()
                    active.csv = None
                    active.budget_day = None
                    active.owner = owner
                    active.token = secrets.token_hex(32)
                    active.expires = time.monotonic() + IDLE
                    return jsonify(token=active.token, passkeyScope=active.vault.spec.passkey_scope(owner))
                if not demo and (
                    not active.token
                    or active.owner != owner
                    or not secrets.compare_digest(
                        request.headers.get("X-Vault", "").encode(), active.token.encode()
                    )
                ):
                    return jsonify(error="Der Tresor ist gesperrt."), 401
                if action in ("sync", "select") and not fints:
                    return jsonify(error="Der FinTS-Abruf ist derzeit deaktiviert."), 403
                if action != "status" and not demo:
                    active.expires = time.monotonic() + IDLE
                current = sample.DAY if demo else ledger.today()
                if action in ("calendar-webhook", "calendar-test", "ha-calendar-export"):
                    if not calendar_enabled:
                        return jsonify(error="Kalenderzugriff ist nur in Home Assistant verfügbar."), 403
                    if action == "calendar-test":
                        ha_calendar.send(active.vault.data, {"version": 1, "kind": "test"})
                        return jsonify(sent=True)
                    updated = deepcopy(active.vault.data)
                    if action == "calendar-webhook":
                        ha_calendar.configure(updated, fields)
                    else:
                        ha_calendar.export(updated, fields, current)
                    active.save(updated)
                    return jsonify(sent=True) if action == "ha-calendar-export" else jsonify(ok=True)
                # Run under the session mutex on the first authenticated data
                # access. Backup and lock must still work if the update fails.
                if action not in ("lock", "vault-backup", "vault-rotate", "vault-passkey", "ping", "status"):
                    active.enable_virtual_savings(current)
                    active.update_budget(current)
                    if action != "state":
                        active.start_period(current)
                if action == "lock" and not demo:
                    active.lock()
                elif action == "vault-backup" and not demo:
                    return Response(
                        active.vault.backup(),
                        mimetype="application/octet-stream",
                        headers={"Content-Disposition": "attachment; filename=konto.vault"},
                    )
                elif action in ("vault-rotate", "vault-passkey") and not demo:
                    if active.process is not None:
                        return jsonify(error="Bitte den laufenden Bankabruf zuerst beenden."), 409
                    if time.monotonic() < active.next_try:
                        return jsonify(error="Bitte kurz warten und erneut versuchen."), 429
                    active.next_try = time.monotonic() + 1
                    if action == "vault-passkey":
                        wrapped = active.vault.wrap_for_passkey(
                            fields.get("password"), fields.get("keyfile"), fields.get("deviceKey"), owner
                        )
                        return jsonify(wrapped=wrapped)
                    active.vault.rotate(
                        fields.get("password"),
                        profile=fields["profile"],
                        cipher=fields["cipher"],
                        new_password=fields.get("newPassword"),
                        file=fields.get("keyfile"),
                        file_action=fields.get("fileAction", "keep"),
                        new_file=fields.get("newKeyfile"),
                    )
                    needs_file = active.vault.spec.keyfile
                    scope = active.vault.spec.passkey_scope(owner)
                    active.lock()
                    active.next_try = 0
                    return jsonify(keyfile=needs_file, passkeyScope=scope)
                elif action == "state":
                    _, state = state_for(active.vault.data, current, fields)
                    return jsonify(state)
                elif action == "budget-update":
                    updated = deepcopy(active.vault.data)
                    budget_update.finish(updated, fields, current)
                    active.save(updated)
                elif action == "preview":
                    return jsonify(matches=ledger.preview(active.vault.data, fields))
                elif action == "preview-assignment":
                    return jsonify(matches=ledger.preview_assignment(active.vault.data, fields))
                elif action in ("csv-preview", "csv-import", "csv-cancel"):
                    if demo:
                        return jsonify(error="CSV-Import ist nur im persönlichen Tresor verfügbar."), 403
                    if action == "csv-preview":
                        active.csv = None
                        staged = dkb_csv.Preview(
                            active.vault.data,
                            request.get_data(cache=False),
                            request.headers.get("X-Account", ""),
                            current,
                            request.headers.get("X-Bank", "dkb"),
                        )
                        active.csv = staged
                        return jsonify(staged.summary())
                    staged = active.csv
                    if not staged or staged.token != fields.get("token"):
                        return jsonify(
                            error="Die Vorschau ist abgelaufen. Bitte die CSV erneut prüfen."
                        ), 409
                    if action == "csv-cancel":
                        active.csv = None
                    else:
                        updated = staged.confirm(fields)
                        # Exercise the same read path as the next unlock before replacing the vault.
                        # Reuse the result unless the import started a new plan.
                        try:
                            updated, state = state_for(updated, current, fields, importing=True)
                            response = jsonify(
                                count=len(staged.added),
                                account=staged.account["id"],
                                state=state,
                            )
                        except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError):
                            return jsonify(
                                error="Die neuen Umsätze konnten nicht ausgewertet werden. "
                                "Der Import wurde nicht gespeichert."
                            ), 422
                        active.save(updated)
                        return response
                elif action == "sync":
                    active.start(fields, image_product)
                elif action == "select":
                    active.select(fields)
                elif action == "cancel":
                    active.cancel()
                elif action == "status":
                    return jsonify(active.status)
                elif action == "reset-demo" and demo:
                    active.save(sample.example())
                elif action == "ping":
                    return jsonify(ok=True)
                else:
                    updated = deepcopy(active.vault.data)
                    transfer = ledger.change(updated, action, fields, current)
                    if action in (
                        "booking", "delete-booking", "edit", "series-end", "payday", "income-decision",
                        "bonus-decision", "account", "rule", "delete-rule", "budget",
                    ):
                        updated = active.rolled_snapshot(updated, current)
                    active.save(updated)
                    if transfer:
                        return jsonify(ok=True, transfer=transfer)
                return jsonify(ok=True)
            except ha_calendar.CalendarError as error:
                return jsonify(error=str(error)), 502
            except (TypeError, KeyError, AttributeError, IndexError):
                if action == "state":
                    return jsonify(error="Die Übersicht konnte nicht berechnet werden."), 500
                return jsonify(error="Bitte die Eingaben prüfen."), 400
            except (VaultError, ValueError) as error:
                return jsonify(error=str(error)), 400
            except OSError:
                return jsonify(error="Tresor oder Bankverbindung nicht verfügbar."), 503

    return app


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--offline", action="store_true")
    parser.add_argument("--port", type=int, default=8099)
    args = parser.parse_args()
    local = args.demo or args.offline
    folder = Path(".local") if local else Path("/data")
    if local:
        folder.mkdir(exist_ok=True)
        options = {"demo": args.demo}
    else:
        options = json.loads((folder / "options.json").read_text())
    application = create_app(folder, demo=options.get("demo", True), local=local)

    def lock_timer():
        while True:
            time.sleep(2)
            application.extensions["active"].tick()

    threading.Thread(target=lock_timer, daemon=True).start()
    serve(
        application,
        host="127.0.0.1" if local else "0.0.0.0",
        port=args.port if local else 8099,
        # Keep even large state responses out of Waitress's disk-backed buffer.
        outbuf_overflow=sys.maxsize,
        # Never spool an uploaded statement to a temporary file.
        inbuf_overflow=dkb_csv.MAX_BYTES + 1,
        max_request_body_size=dkb_csv.MAX_BYTES + 1,
        expose_tracebacks=False,
    )
