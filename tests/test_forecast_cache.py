"""Learning stays in one encrypted snapshot and agrees with a clean replay."""

from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_calibration import DAY, TODAY, estimate, history, sample
import app
import calibration
import forecast_cache
import forecasting
import ledger
import planning


def update(data, rows, today=TODAY):
    learning = forecast_cache.Learning(data)
    model = forecasting.sample(rows, today, planning.variable, learning=learning)
    return learning.attach(data), model


def restarted(data):
    return json.loads(json.dumps(data))


def purchases(months=24):
    return history(months, lambda d: 2000 if d.weekday() == 5 else 1100)


class CacheTests(unittest.TestCase):
    def test_direction_summary_upgrades_without_refitting(self):
        rows = purchases()
        data, model = update({}, rows)
        snapshot = restarted(data)["forecastLearning"]
        for band in snapshot["model"]["bands"].values():
            del band["shortfalls"], band["largestShortfall"]
        snapshot["digest"] = forecast_cache.fingerprint(snapshot["model"])
        with patch.object(forecasting, "fit", side_effect=AssertionError):
            upgraded, refreshed = update({"forecastLearning": snapshot}, rows)
        self.assertEqual(upgraded, data)
        self.assertEqual(refreshed, model)

    def assert_fresh(self, model, rows, today=TODAY):
        fresh = sample(rows, today)
        self.assertEqual(model, fresh)
        for offset in (0, 1, 6, 11):
            month = ledger.shift(today.replace(day=1), "month", offset)
            self.assertEqual(estimate(model, month), estimate(fresh, month))

    def test_persistent_hit_skips_all_learning_and_keeps_model_private(self):
        rows = purchases() + history(24, lambda d: 7800 if (TODAY - d).days % 10 == 0 else 0, "Tanken")
        data, model = update({}, rows)
        self.assertEqual(len(model["comparisons"]), 21)
        self.assertEqual(model["profiles"][-1]["shape"], "interval")
        self.assertNotIn("Markt ", json.dumps(data))
        data = restarted(data)
        with (patch.object(forecasting, "replay_month", side_effect=AssertionError),
              patch.object(forecasting, "fit", side_effect=AssertionError),
              patch.object(forecasting, "comparisons", side_effect=AssertionError),
              patch.object(forecasting, "outlier_limit", side_effect=AssertionError),
              patch.object(calibration, "combine", side_effect=AssertionError)):
            unchanged, loaded = update(data, rows)
            self.assertIs(unchanged, data)
            self.assertEqual(loaded, model)
            estimate(loaded)
        self.assert_fresh(loaded, rows)

    def test_only_new_month_is_fitted_and_older_90_day_tests_mature(self):
        rows = purchases()
        then = date(2026, 12, 1)
        data, before = update({}, rows, then)
        with patch.object(forecasting, "replay_month", wraps=forecasting.replay_month) as run:
            data, model = update(restarted(data), rows)
        self.assertEqual([x.args[2] for x in run.call_args_list], [then])
        self.assertEqual(before["comparisons"], model["comparisons"][:-1])
        self.assertGreater(model["bands"][90]["count"], before["bands"][90]["count"])
        self.assert_fresh(model, rows)

    def test_new_booking_only_updates_live_category_and_today_waits_for_tomorrow(self):
        rows = purchases() + history(24, lambda d: 900, "Freizeit")
        day = date(2026, 12, 18)
        data, before = update({}, rows, day)
        rows.append(dict(rows[-1], date=day.isoformat(), cents=-1234))
        untouched, after = update(data, rows, day)
        self.assertIs(untouched, data)
        self.assertEqual(before, after)
        rows.append(dict(rows[-1], date=(day - DAY).isoformat()))
        with (patch.object(forecasting, "replay_month", side_effect=AssertionError),
              patch.object(forecasting, "fit", wraps=forecasting.fit) as fit):
            data, model = update(data, rows, day)
            self.assertEqual([c.args[0][0] for c in fit.call_args_list], ["Freizeit"])
        self.assert_fresh(model, rows, day)
        with patch.object(forecasting, "replay_month", side_effect=AssertionError):
            _, tomorrow = update(data, rows, day + DAY)
        self.assert_fresh(tomorrow, rows, day + DAY)

    def test_correction_replays_only_dependent_category_and_months(self):
        rows = purchases() + history(24, lambda d: 1300, "Freizeit")
        data, old = update({}, rows)
        snapshot = deepcopy(data)
        changed = next(r for r in rows if r["date"] == "2026-10-12")
        changed["cents"] = -6200
        with patch.object(forecasting, "replay_month", wraps=forecasting.replay_month) as run:
            updated, model = update(data, rows)
        self.assertEqual([(x.args[0][0], x.args[2].month) for x in run.call_args_list],
                         [("Lebensmittel", m) for m in (10, 11, 12)])
        self.assertEqual(old["comparisons"][:-3], model["comparisons"][:-3])
        self.assertNotEqual(data, updated)
        self.assertEqual(data, snapshot)
        self.assert_fresh(model, rows)
        for change in (dict(category="Freizeit"), dict(oneOff=True), dict(oneOff=False, assignedBucket="Ausgehen"),
                       dict(date="2025-11-02"), dict(card=True)):
            changed.update(change)
            updated, model = update(restarted(updated), rows)
            self.assert_fresh(model, rows)
        rows.remove(changed)
        updated, model = update(updated, rows)
        self.assert_fresh(model, rows)
        self.assertEqual(update(updated, [])[0], {})

    def test_gap_backfill_and_earlier_salary_change_match_full_replay(self):
        rows = [r for r in purchases() if not r["date"].startswith("2026-08")]
        data, _ = update({}, rows)
        rows.extend(r for r in purchases() if r["date"].startswith("2026-08"))
        data, model = update(data, rows)
        self.assert_fresh(model, rows)
        for r in rows:
            if r.get("incomeType") and r["date"] >= "2026-07-01":
                r["date"] = r["date"][:-2] + "12"
        data, model = update(data, rows)
        self.assert_fresh(model, rows)
        rows = [r for r in rows if not r["date"].startswith("2026-09")]
        _, model = update(data, rows)
        self.assert_fresh(model, rows)

    def test_oldest_month_expires_without_daily_replay(self):
        rows = purchases(48)
        then = date(2026, 12, 10)
        data, _ = update({}, rows, then)
        with patch.object(forecasting, "replay_month", side_effect=AssertionError):
            data, model = update(data, rows, then + DAY)
        self.assert_fresh(model, rows, then + DAY)
        _, model = update(restarted(data), rows)
        self.assert_fresh(model, rows)

    def test_unknown_version_or_incomplete_state_rebuilds(self):
        rows = purchases(12)
        data, expected = update({}, rows)
        for broken in (None, {}, {"version": 1, "model": {}}, dict(data["forecastLearning"], version=0)):
            rebuilt, model = update({"forecastLearning": broken}, rows)
            self.assertEqual(model, expected)
            self.assertEqual(rebuilt, data)


class VaultTests(unittest.TestCase):
    def test_midnight_rollover_keeps_newly_closed_month_for_next_overview(self):
        data = ledger.empty()
        key = ledger.add_account(data, "Giro", "budget", 500000)
        ledger.ingest(data, key, 500000, [(r["date"], r["shop"], "", r["cents"], "")
                                         for r in purchases(12)])
        data["budgets"]["2026-12"] = dict(income=300000, housing=0, fixed=0, limits={"Lebensmittel": 60000})
        before = app.Session.rolled_snapshot(data, TODAY - DAY)
        with patch.object(forecasting, "replay_month", wraps=forecasting.replay_month) as run:
            rolled = app.Session.rolled_snapshot(before, TODAY)
            self.assertEqual([x.args[2] for x in run.call_args_list], [date(2026, 12, 1)])
        with patch.object(forecasting, "fit", side_effect=AssertionError):
            view = ledger.overview(restarted(rolled), TODAY)
        self.assertEqual(view["forecast"]["model"]["comparisons"][-1]["month"], "2026-12")

    def test_restart_and_failed_save_keep_learning_in_one_vault(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(ledger, "today", return_value=TODAY):
            headers = {"X-Talerhoernchen": "1"}
            password = "Verschlüsselter Test"

            def post(action, **fields):
                res = client.post("/api/" + action, json=fields, headers=headers)
                self.assertEqual(res.status_code, 200, res.json.get("error"))
                return res.json

            server = app.create_app(folder, False, True)
            client = server.test_client()
            headers["X-Vault"] = post("unlock", password=password, create=True)["token"]
            session = server.extensions["active"]
            data = deepcopy(session.vault.data)
            key = ledger.add_account(data, "Giro", "budget", 500000)
            ledger.ingest(data, key, 500000, [(r["date"], r["shop"], "", r["cents"], "")
                                             for r in purchases(12)])
            session.save(data)
            state = post("state")
            self.assertNotIn("forecastLearning", state)
            self.assertNotIn("monthWeights", state["forecast"]["model"]["profiles"][0])
            self.assertIn("forecastLearning", session.vault.data)
            path = Path(folder) / "konto.vault"
            snapshot = path.read_bytes()
            self.assertNotIn(b"forecastLearning", snapshot)
            post("lock")
            self.assertIsNone(session.vault.data)
            server = app.create_app(folder, False, True)
            session = server.extensions["active"]
            client = server.test_client()
            headers["X-Vault"] = post("unlock", password=password)["token"]
            with patch.object(forecasting, "fit", side_effect=AssertionError):
                self.assertEqual(post("state")["forecast"], state["forecast"])
                post("state", budgetOffset=1)
            self.assertEqual(path.read_bytes(), snapshot)
            entry = next(r for r in state["entries"] if r["cents"] < 0)
            post("edit", id=entry["id"], oneOff=True)
            after_edit = path.read_bytes()
            previous = deepcopy(session.vault.data)
            with patch.object(session.vault, "save", side_effect=OSError):
                self.assertEqual(client.post("/api/state", json={}, headers=headers).status_code, 503)
            self.assertEqual(path.read_bytes(), after_edit)
            self.assertEqual(session.vault.data, previous)
            self.assertIn(entry["id"], [r["id"] for r in post("state")["forecast"]["model"]["excluded"]])
            self.assertNotEqual(after_edit, path.read_bytes())
