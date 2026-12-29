"""Vault upgrades exclusively on temporary, synthetic snapshots."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import ledger
import vault

OLD = "Beispieltresor 2025!"
NEW = "Eine andere Testphrase für 2026"
FILE = "THK1:" + os.urandom(32).hex()


def legacy(path):
    data = ledger.empty()
    ledger.add_account(data, "Testkonto", "budget", 12345)
    salt = os.urandom(16)
    header = b"Talerhoernchen\x01" + salt
    key = Argon2id(salt=salt, length=32, iterations=3, lanes=4, memory_cost=65536).derive(OLD.encode())
    nonce = os.urandom(12)
    path.write_bytes(header + nonce + AESGCM(key).encrypt(nonce, json.dumps(data).encode(), header))
    return data


class Startup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "konto.vault"

    def info(self, *, demo=True, local=False):
        server = app.create_app(self.path.parent, demo=demo, local=local, fints=True)
        client = server.test_client()
        client.environ_base["REMOTE_ADDR"] = "127.0.0.1" if local else "172.30.32.2"
        return client.get("/api/info").json

    def test_existing_vault_takes_priority_without_enabling_bank_access(self):
        vault.Vault(self.path).open(NEW, ledger.empty(), file=FILE)
        original = self.path.read_bytes()
        info = self.info()
        self.assertFalse(info["demo"])
        self.assertTrue(info["exists"])
        self.assertTrue(info["keyfile"])
        self.assertFalse(info["fints"])
        self.assertFalse(self.info(demo=False)["fints"])
        self.assertEqual(self.path.read_bytes(), original)

    def test_invalid_vault_is_not_hidden_by_demo_or_setup(self):
        self.path.write_bytes(b"invalid")
        info = self.info()
        self.assertFalse(info["demo"])
        self.assertTrue(info["exists"])
        self.assertEqual(self.path.read_bytes(), b"invalid")

    def test_initial_login_form_only_for_an_existing_vault(self):
        client = app.create_app(self.path.parent, demo=False, local=True).test_client()

        def initial_page():
            response = client.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertIn("form-action 'none'", response.headers["Content-Security-Policy"])
            # The template for later locks is inert.
            return response.get_data(as_text=True).split("<template")[0]

        self.assertNotIn("<form", initial_page())
        legacy(self.path)
        html = initial_page()
        self.assertEqual(html.count("<form"), 1)
        self.assertNotIn("username", html)
        self.assertEqual(html.count('autocomplete="current-password"'), 1)
        self.assertEqual(client.post("/api/unlock", data={"password": OLD}).status_code, 403)
        client = app.create_app(self.path.parent, demo=True, local=True).test_client()
        self.assertNotIn("<form", initial_page())

    def test_new_install_and_explicit_local_demo(self):
        self.assertTrue(self.info()["demo"])
        setup = self.info(demo=False)
        self.assertFalse(setup["demo"])
        self.assertFalse(setup["exists"])
        self.assertFalse(self.path.exists())
        legacy(self.path)
        original = self.path.read_bytes()
        local = self.info(local=True)
        self.assertTrue(local["demo"])
        self.assertFalse(local["exists"])
        self.assertFalse(local["fints"])
        self.assertEqual(self.path.read_bytes(), original)


class Migration(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "konto.vault"
        self.data = legacy(self.path)
        self.v = vault.Vault(self.path)
        self.original = self.path.read_bytes()
        self.v.open(OLD)

    def test_explicit_migration_and_credential_rotation(self):
        self.assertEqual(self.original, self.v.backup())
        self.assertTrue(self.v.spec.describe()["upgrade"])
        self.v.save(self.data)
        self.assertTrue(self.path.read_bytes().startswith(vault.MAGIC))
        self.v.rotate(
            OLD, profile="plus", cipher=2, new_password=NEW, file_action="replace", new_file=FILE
        )
        self.assertTrue(self.v.needs_file())
        self.assertEqual(self.v.spec.describe()["memory"], 128)
        self.assertNotIn(FILE.encode(), self.v.backup())
        self.v.lock()
        for pw, keyfile in [(NEW, None), (OLD, FILE), (NEW, "THK1:" + "0" * 64)]:
            with self.assertRaises(vault.VaultError):
                self.v.open(pw, file=keyfile)
        self.v.open(NEW, file=FILE)
        self.assertEqual(self.v.data, self.data)
        self.v.rotate(NEW, file=FILE, profile="standard", cipher=1, file_action="keep")
        self.v.lock()
        self.v.open(NEW, file=FILE)
        self.v.rotate(NEW, file=FILE, profile="standard", cipher=1, file_action="remove")
        self.assertFalse(self.v.needs_file())
        self.v.lock()
        self.v.open(NEW)
        self.assertEqual(self.v.data, self.data)
        self.assertFalse(self.v.spec.describe()["upgrade"])
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_interrupted_upgrade(self):
        for target in ["os.replace", "os.fsync"]:
            with patch(target, side_effect=OSError), self.assertRaises(OSError):
                self.v.rotate(OLD, profile="standard", cipher=1)
            self.assertEqual(self.v.backup(), self.original)
            self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        with patch.object(vault, "_seal", return_value=b"defect"), self.assertRaises(vault.VaultError):
            self.v.rotate(OLD, profile="standard", cipher=1)
        self.assertEqual(self.original, self.v.backup())
        self.v.lock()
        self.v.open(OLD)
        self.assertEqual(self.v.data, self.data)

    def test_wrong_old_password_and_unsupported_profiles(self):
        for kwargs in [
            dict(password=NEW),
            dict(password=OLD, profile="unknown"),
            dict(password=OLD, cipher=42),
            dict(password=OLD, new_password="short"),
            dict(password=OLD, file_action="replace"),
            dict(password=OLD, file_action="remove"),
        ]:
            with self.assertRaises(vault.VaultError):
                self.v.rotate(**{"profile": "standard", "cipher": 1, **kwargs})
            self.assertEqual(self.v.backup(), self.original)

    def test_stale_writer_rejected(self):
        concurrent = vault.Vault(self.path)
        concurrent.open(OLD)
        self.v.rotate(OLD, new_password=NEW, profile="standard", cipher=1)
        with self.assertRaises(vault.VaultError):
            concurrent.save(concurrent.data)
        concurrent.open(NEW)
        self.assertEqual(concurrent.data, self.data)

    def test_unknown_format_and_header_integrity(self):
        self.v.rotate(OLD, profile="standard", cipher=1)
        b = self.v.backup()
        self.v.lock()
        for index in (
            len(vault.PREFIX),
            len(vault.PREFIX) + 1,
            len(vault.PREFIX) + 2,
            len(vault.PREFIX) + 7,
            -1,
        ):
            blob = bytearray(b)
            blob[index] ^= 0x40
            self.path.write_bytes(blob)
            with self.assertRaises(vault.VaultError):
                self.v.open(OLD)
            self.assertIsNone(self.v.key)
            self.assertEqual(self.path.read_bytes(), blob)

    def test_api_backup_and_invalidated_token(self):
        server = app.create_app(self.path.parent, demo=False)
        client = server.test_client()
        client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        headers = {"X-Talerhoernchen": "1"}

        def post(url, **kwargs):
            return client.post("/api/" + url, json=kwargs, headers=headers)

        self.assertEqual(post("vault-backup").status_code, 401)
        self.assertEqual(post("vault-rotate").status_code, 401)
        headers["X-Vault"] = post("unlock", password=OLD).json["token"]
        self.assertTrue(post("state").json["vault"]["upgrade"])
        self.assertEqual(post("vault-backup").data, self.original)
        server.extensions["active"].next_try = 0
        result = post(
            "vault-rotate",
            password=OLD,
            cipher=1,
            profile="standard",
            fileAction="replace",
            newKeyfile=FILE,
        )
        self.assertEqual(result.status_code, 200)
        self.assertTrue(client.get("/api/info").json["keyfile"])
        self.assertEqual(post("state").status_code, 401)
        headers["X-Vault"] = post("unlock", password=OLD, keyfile=FILE).json["token"]
        self.assertEqual(post("state").json["balance"], 12345)


class Passkey(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "konto.vault"
        legacy(self.path)
        self.app = app.create_app(self.path.parent, demo=False)
        self.client = self.app.test_client()
        self.client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        self.headers = {"X-Talerhoernchen": "1", "X-Remote-User-Id": "user-1"}
        self.secret = os.urandom(32).hex()

    def post(self, url, **fields):
        self.app.extensions["active"].next_try = 0
        return self.client.post("/api/" + url, json=fields, headers=self.headers)

    def scope(self):
        return self.client.get("/api/info", headers=self.headers).json["passkeyScope"]

    def test_password_required_for_setup_and_rotation(self):
        setup = dict(deviceKey=self.secret, password=OLD)
        self.assertEqual(self.post("vault-passkey", **setup).status_code, 401)
        scope = self.scope()
        self.headers["X-Vault"] = self.post("unlock", password=OLD).json["token"]
        before = self.path.read_bytes()
        for invalid in ({"password": "wrong"}, {"password": None}, {"deviceKey": ""}, {"deviceKey": 1}):
            self.assertEqual(self.post("vault-passkey", **(setup | invalid)).status_code, 400)
        result = self.post("vault-passkey", **setup).json
        self.assertEqual(set(result), {"wrapped"})
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.scope(), scope)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.post("lock")
        credential = dict(deviceKey=self.secret, wrapped=result["wrapped"])
        self.headers["X-Remote-User-Id"] = "user-2"
        self.assertNotEqual(self.scope(), scope)
        self.assertEqual(self.post("unlock", passkey=credential).status_code, 400)
        self.headers["X-Remote-User-Id"] = "user-1"
        for invalid in (True, {}, credential | {"wrapped": "00" * 40}, credential | {"deviceKey": "ff" * 32}):
            self.assertEqual(self.post("unlock", passkey=invalid).status_code, 400)
        self.assertEqual(self.post("unlock", passkey=credential, password=OLD).status_code, 400)
        self.assertEqual(self.post("unlock", passkey=credential, create=True).status_code, 400)
        self.assertEqual(self.post("state").status_code, 401)
        self.headers["X-Vault"] = self.post("unlock", passkey=credential).json["token"]
        self.assertEqual(self.post("state").json["balance"], 12345)
        self.assertEqual(self.post("vault-rotate", profile="standard", cipher=2).status_code, 400)
        self.post("vault-rotate", profile="standard", cipher=2, password=OLD, newPassword=NEW)
        self.assertNotEqual(self.scope(), scope)
        self.assertEqual(self.post("unlock", passkey=credential).status_code, 400)
        self.assertEqual(self.post("unlock", password=NEW).status_code, 200)

    def test_keyfile_remains_required_and_passkey_survives_saves(self):
        v = vault.Vault(self.path)
        v.open(OLD)
        v.rotate(OLD, profile="standard", cipher=2, file_action="replace", new_file=FILE)
        with self.assertRaises(vault.VaultError):
            v.wrap_for_passkey(OLD, None, self.secret, None)
        wrapped = v.wrap_for_passkey(OLD, FILE, self.secret, None)
        credential = dict(deviceKey=self.secret, wrapped=wrapped)
        v.save({"changed": True})
        v.lock()
        for file in (None, "THK1:" + "00" * 32):
            with self.assertRaises(vault.VaultError):
                v.open(None, passkey=credential, file=file)
            self.assertIsNone(v.key)
        v.open(None, passkey=credential, file=FILE)
        self.assertEqual(v.data, {"changed": True})
