"""Single-process Ingress server. Every live operation needs an unlocked session."""

import argparse
import json
import multiprocessing
import os
import secrets
import sys
import threading
import time
from copy import deepcopy
from pathlib import Path

from flask import Flask, abort, jsonify, request
from waitress import serve

import bank
import dkb_csv
import demo as sample
import ledger
from vault import Vault, VaultError

IDLE = 15 * 60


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

    def lock(self):
        self.cancel()
        self.csv = None
        self.token = None
        self.expires = 0
        self.owner = None
        self.vault.lock()

    def expire(self):
        with self.mutex:
            if self.token and time.monotonic() >= self.expires:
                self.lock()

    def save(self, data):
        self.csv = None
        if self.demo:
            self.vault.data = data
        else:
            self.vault.save(data)

    def start(self, fields):
        if self.demo or self.process is not None:
            abort(409)
        data = self.vault.data
        login, pin, product = (fields.get(k, "") for k in ("login", "pin", "product"))
        if not all(isinstance(s, str) and 0 < len(s) <= 128 for s in (login, pin, product)):
            raise ValueError("Anmeldename, PIN und Produkt-ID sind erforderlich.")
        if data["login"] and not fields.get("remember"):
            self.save(dict(data, login=""))
        ctx = multiprocessing.get_context("spawn")
        reader, writer = ctx.Pipe()
        process = ctx.Process(
            target=bank.worker, args=(writer, login, pin, product, self.days), daemon=True
        )
        process.start()
        writer.close()
        self.process = process
        self.status = {"stage": "loading"}
        threading.Thread(
            target=self.monitor,
            daemon=True,
            args=(process, reader, login if fields.get("remember") is True else "", product),
        ).start()

    def select(self, fields):
        if self.status["stage"] != "selection":
            abort(409)
        selection = {}
        for account, role in fields["selected"].items():
            if account not in self.status["accounts"] or role not in ledger.ROLES:
                raise ValueError("Ungültige Kontoauswahl.")
            selection[account] = role
        if not selection:
            raise ValueError("Bitte mindestens ein Konto wählen.")
        self.pipe.send(selection)
        self.status = {"stage": "loading"}

    def monitor(self, process, reader, login, product):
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
                        if stage == "selection":
                            self.status = {"stage": "selection", "accounts": payload}
                            self.pipe = reader
                            continue
                        if stage == "result":
                            updated = deepcopy(self.vault.data)
                            count = 0
                            for iban, role, balance, rows in payload:
                                old = next(
                                    (a for a in updated["accounts"].values() if a["iban"] == iban), None
                                )
                                name = old["name"] if old else "DKB ·· " + iban[-4:]
                                key = ledger.add_account(updated, name, role, balance, iban)
                                count += ledger.ingest(updated, key, balance, rows, source="fints")
                            updated.update(login=login, product=product)
                            self.save(updated)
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
    fints = fints and not demo and not local
    app = Flask(__name__)
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"] = 196608
    active = Session(Path(folder) / "konto.vault", demo, days)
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
        return app.send_static_file("index.html")

    @app.get("/api/info")
    def info():
        return jsonify(
            demo=demo, exists=active.vault.path.exists() and not demo, idle=IDLE, days=days, fints=fints
        )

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
                    initial = ledger.empty() if fields.get("create") is True else None
                    active.vault.open(fields.get("password"), initial)
                    active.cancel()
                    active.csv = None
                    active.owner = owner
                    active.token = secrets.token_hex(32)
                    active.expires = time.monotonic() + IDLE
                    return jsonify(token=active.token)
                if not demo and (
                    not active.token
                    or active.owner != owner
                    or not secrets.compare_digest(
                        request.headers.get("X-Vault", "").encode(), active.token.encode()
                    )
                ):
                    return jsonify(error="Der Tresor ist gesperrt."), 401
                if action != "status" and not demo:
                    active.expires = time.monotonic() + IDLE
                current = sample.DAY if demo else ledger.today()
                if action == "lock" and not demo:
                    active.lock()
                elif action == "state":
                    return jsonify(ledger.overview(active.vault.data, current, fields.get("month")))
                elif action == "preview":
                    return jsonify(matches=ledger.preview(active.vault.data, fields))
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
                        active.save(updated)
                        return jsonify(count=len(staged.added), account=staged.account["id"])
                elif action in ("sync", "select"):
                    if not fints:
                        return jsonify(error="FinTS ist ausgeschaltet."), 403
                    if action == "sync":
                        active.start(fields)
                    else:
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
                    ledger.change(updated, action, fields, current)
                    active.save(updated)
                return jsonify(ok=True)
            except (TypeError, KeyError, AttributeError, IndexError):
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
    application = create_app(
        folder,
        options.get("demo", True),
        local,
        options.get("history_days", 90),
        options.get("fints", False),
    )

    def lock_timer():
        while True:
            time.sleep(2)
            application.extensions["active"].expire()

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
