"""Simulate a complete bank round trip with and without a built-in ID."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import product
from vault import Vault

BUNDLED = "IMAGE-ONLY-TEST-123"
PASSWORD = "Ein Test ohne echte Kontodaten"


class Product(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.secret = self.root / "build-secret"
        self.target = self.root / ".fints-product-id"
        self.enterContext(patch.object(product, "PRODUCT_FILE", self.target))

    def test_build_secret_is_optional_and_invalid_input_fails_without_echo(self):
        product.install(self.secret)
        self.assertFalse(self.target.exists())
        self.assertEqual(product.bundled_id(), "")
        for value in (b"", b"x" * 26, b"one\ntwo", b"with spaces", b"bad\xff"):
            self.secret.write_bytes(value)
            with self.assertRaises(SystemExit) as caught:
                product.install(self.secret)
            self.assertEqual(str(caught.exception), "Ungültiges FINTS_PRODUCT_ID-Secret.")
            self.assertFalse(self.target.exists())
        self.secret.write_bytes(BUNDLED.encode() + b"\r\n")
        product.install(self.secret)
        self.assertEqual(product.bundled_id(), BUNDLED)
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o400)

    def test_disabled_modes_ignore_the_image_id(self):
        with patch.object(app, "bundled_id") as read:
            for demo, local, enabled in ((True, False, True), (False, True, True), (False, False, False)):
                server = app.create_app(self.root, demo=demo, local=local, fints=enabled)
                client = server.test_client()
                client.environ_base["REMOTE_ADDR"] = "127.0.0.1" if local else "172.30.32.2"
                info = client.get("/api/info").json
                self.assertFalse(info["fints"])
                self.assertFalse(info["bundledProduct"])
            read.assert_not_called()

    def test_image_has_priority_and_keeps_manual_id_private(self):
        self.target.write_text(BUNDLED)
        self.round_trip(BUNDLED, {"product": "override"}, "previous")
        self.target.unlink()
        self.round_trip("", {"product": "manually-set"}, "manually-set")

    def test_image_needs_no_form_field(self):
        self.target.write_text(BUNDLED)
        self.round_trip(BUNDLED, {}, "")

    def round_trip(self, image_id, fields, saved):
        server = app.create_app(self.root, demo=False, fints=True)
        client = server.test_client()
        client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        headers = {"X-Talerhoernchen": "1"}

        def post(action, **data):
            response = client.post("/api/" + action, json=data, headers=headers)
            self.assertNotIn(BUNDLED.encode(), response.data)
            return response

        info = client.get("/api/info")
        self.assertTrue(info.json["fints"])
        self.assertEqual(info.json["bundledProduct"], bool(image_id))
        self.assertNotIn(BUNDLED.encode(), info.data)
        self.assertEqual(client.get("/static/.fints-product-id").status_code, 404)
        session = server.extensions["active"]
        create = not session.vault.path.exists()
        headers["X-Vault"] = post("unlock", password=PASSWORD, create=create).json["token"]
        if create and saved:
            session.save(dict(session.vault.data, product="previous"))
        with patch.object(app.multiprocessing, "get_context") as context, patch.object(app.threading, "Thread") as thread:
            if not image_id:
                self.assertEqual(post("state").json["product"], "previous")
                self.assertEqual(post("sync", login="user", pin="test").status_code, 400)
                context.assert_not_called()
            ctx = context.return_value
            reader = MagicMock()
            reader.recv.return_value = ("result", [])
            ctx.Pipe.return_value = (reader, MagicMock())
            ctx.Process.return_value.is_alive.return_value = False
            self.assertEqual(post("sync", login="user", pin="test", **fields).status_code, 200)
            self.assertEqual(ctx.Process.call_args.kwargs["args"][4], image_id or saved)
            session.monitor(*thread.call_args.kwargs["args"])
        self.assertEqual(post("status").json["stage"], "done")
        state = post("state").json
        if image_id:
            self.assertNotIn("product", state)
        else:
            self.assertEqual(state["product"], saved)
        backup = self.root / "saved.vault"
        backup.write_bytes(post("vault-backup").data)
        restored = Vault(backup)
        restored.open(PASSWORD)
        self.assertEqual(restored.data["product"], saved)
        self.assertNotIn(BUNDLED, str(restored.data))
