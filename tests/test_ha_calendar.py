"""Outbound local webhook only. No live calendars or credentials are used."""

import json
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_saving_tips import NOW, household
import app
import ha_calendar
import ledger
from vault import Vault

PASSWORD = "Kalendertest mit lokalem Tresor"


def installed(folder):
    data = household()
    data["budgetUpdate"] = {}
    groups = ledger.overview(data, NOW)["series"]
    contracts = [s for s in groups if s.get("cancellation", False) is None]
    for s, deadline in zip(contracts, ("2027-01-11", "2026-12-27")):
        ledger.change(data, "cancellation", dict(id=s["id"], last=s["last"], deadline=deadline, leadDays=30), NOW)
    Vault(Path(folder) / "konto.vault").open(PASSWORD, data)
    return app.create_app(folder, demo=False)


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.server = installed(self.folder.name)
        self.client = self.server.test_client()
        self.client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
        self.headers = {"X-Talerhoernchen": "1"}
        self.secret = "talerhoernchen_" + secrets.token_hex(24)
        self.start = patch("ledger.today", return_value=NOW)
        self.start.start()
        self.addCleanup(self.start.stop)
        connection = patch("ha_calendar.http.client.HTTPConnection")
        self.connect = connection.start()
        self.addCleanup(connection.stop)
        self.http = self.connect.return_value
        self.response = self.http.getresponse.return_value.__enter__.return_value
        self.response.status = 200

    def post(self, path, **fields):
        return self.client.post("/api/" + path, json=fields, headers=self.headers)

    def unlock(self):
        self.headers["X-Vault"] = self.post("unlock", password=PASSWORD).json["token"]
        groups = self.post("state").json["series"]
        s = next(s for s in groups if s.get("cancellation") and s["cancellation"]["daysLeft"] == 15)
        self.fields = dict(id=s["id"], last=s["last"], previous=dict(deadline="2027-01-11", leadDays=30))
        return s

    def link(self):
        self.assertEqual(self.post("calendar-webhook", webhook=self.secret).status_code, 200)
        self.connect.assert_not_called()

    def test_vault_keeps_secret_and_never_returns_it_in_state(self):
        for route in ("calendar-webhook", "calendar-test", "ha-calendar-export"):
            self.assertEqual(self.post(route).status_code, 401)
        self.unlock()
        self.assertTrue(self.client.get("/api/info").json["haCalendar"])
        self.assertFalse(self.post("state").json["calendarLinked"])
        self.link()
        self.assertNotIn(self.secret.encode(), (Path(self.folder.name) / "konto.vault").read_bytes())
        self.post("lock")
        self.server.extensions["active"].next_try = 0
        self.unlock()
        result = self.post("state")
        self.assertTrue(result.json["calendarLinked"])
        self.assertNotIn(self.secret.encode(), result.data)
        self.assertNotIn(self.secret.encode(), self.client.get("/api/info").data)
        self.assertEqual(self.post("calendar-webhook", remove=True).status_code, 200)
        self.assertFalse(self.post("state").json["calendarLinked"])
        self.assertEqual(self.post("calendar-test").status_code, 400)
        self.connect.assert_not_called()

    def test_only_internal_host_and_fixed_minimal_test_message(self):
        self.unlock()
        self.link()
        result = self.post("calendar-test", url="https://example.invalid", provider="Händler")
        self.assertEqual(result.json, {"sent": True})
        self.connect.assert_called_once_with("homeassistant", 8123, timeout=5)
        self.http.request.assert_called_once_with(
            "POST", "/api/webhook/" + self.secret, body=json.dumps({"version": 1, "kind": "test"}).encode(),
            headers={"Content-Type": "application/json"})
        self.http.close.assert_called_once()

    def test_only_saved_deadline_no_target_selection_or_unverified_success(self):
        self.unlock()
        self.link()
        result = self.post("ha-calendar-export", **self.fields, provider="Anderer Name", calendar="calendar.privat",
                           deadline="2027-04-30", amount=666)
        self.assertEqual(result.json, {"sent": True})
        payload = json.loads(self.http.request.call_args.kwargs["body"])
        self.assertRegex(payload.pop("reference"), "^[a-f0-9]{12}$")
        self.assertEqual(payload, dict(kind="deadline", version=1, provider="Netflix", deadline="2027-01-11", reminder=""))
        self.assertNotIn(self.secret.encode(), result.data)
        self.assertEqual(self.post("cancellation", **self.fields, deadline="2027-01-02", leadDays=4).status_code, 200)
        self.fields.update(previous=dict(deadline="2027-01-02", leadDays=4), early=True)
        self.assertEqual(self.post("ha-calendar-export", **self.fields).json, {"sent": True})
        self.assertEqual(json.loads(self.http.request.call_args.kwargs["body"])["reminder"], "2026-12-29")
        groups = self.post("state").json["series"]
        self.assertEqual(next(s for s in groups if s["id"] == self.fields["id"])["calendarCopy"],
                         dict(via="webhook", dates=["2027-01-02", "2026-12-29"]))

    def test_reject_invalid_settings_and_stale_requests(self):
        self.unlock()
        for value in (None, {}, "short", "https://example.invalid/api/webhook/" + self.secret,
                      "/api/webhook/" + self.secret, self.secret + "/other", self.secret + "?q=1"):
            self.assertEqual(self.post("calendar-webhook", webhook=value).status_code, 400)
        self.assertEqual(self.post("ha-calendar-export", **self.fields).status_code, 400)
        self.link()
        self.assertEqual(self.post("calendar-webhook", webhook=self.secret).status_code, 400)
        self.assertEqual(self.post("ha-calendar-export", **dict(self.fields, previous=None)).status_code, 400)
        self.assertEqual(self.post("ha-calendar-export", **self.fields, early=True).status_code, 400)
        self.connect.assert_not_called()

    def test_redirect_timeout_and_server_errors_do_not_record_delivery_or_leak_data(self):
        self.unlock()
        self.link()
        for status in (301, 307, 400, 503):
            self.response.status = status
            result = self.post("ha-calendar-export", **self.fields)
            self.assertEqual(result.status_code, 502)
            self.assertNotIn(self.secret.encode(), result.data)
        self.assertEqual(self.connect.call_count, 4)
        self.http.getresponse.side_effect = TimeoutError(self.secret)
        result = self.post("ha-calendar-export", **self.fields)
        self.assertEqual(result.status_code, 502)
        self.assertNotIn(self.secret.encode(), result.data)
        self.assertFalse(any("calendarCopy" in s for s in self.post("state").json["series"]))

    def test_demo_and_local_vault_have_no_access(self):
        with tempfile.TemporaryDirectory() as root:
            for demo, local in ((True, False), (False, True)):
                client = app.create_app(root, demo=demo, local=local).test_client()
                if not local:
                    client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
                self.assertFalse(client.get("/api/info").json["haCalendar"])
                if not demo:
                    result = client.post("/api/unlock", json=dict(password=PASSWORD, create=True), headers=self.headers)
                    self.headers["X-Vault"] = result.json["token"]
                for route in ("calendar-webhook", "calendar-test", "ha-calendar-export"):
                    self.assertEqual(client.post("/api/" + route, json={}, headers=self.headers).status_code, 403)
        self.connect.assert_not_called()


class BlueprintTests(unittest.TestCase):
    def test_packaged_blueprint_has_local_post_only_trigger_and_fixed_calendar(self):
        text = (Path(ha_calendar.__file__).parent / "static/blueprints/kuendigung.yaml").read_text()
        self.assertIn("local_only: true", text)
        self.assertIn("allowed_methods:\n      - POST", text)
        self.assertNotIn("local_only: false", text)
        self.assertIn("mode: queued", text)
        self.assertIn("action: calendar.get_events", text)
        self.assertIn("action: calendar.create_event", text)
        self.assertIn("action: persistent_notification.create", text)
        self.assertTrue(all(line.strip() == "entity_id: !input calendar" for line in text.splitlines()
                            if "entity_id:" in line))
