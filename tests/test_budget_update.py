"""Reconcile synthetic pre-update budgets, including encrypted restarts."""

import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import budget_update
import demo
import ledger
from vault import Vault


def legacy_demo():
    data = demo.example()
    # This version of the demo had one inherited plan and no saved monthly rates.
    data["budgets"] = {"2025-12": data["budgets"]["2025-12"]}
    del data["budgetSavings"]
    return data


def old_household():
    data = legacy_demo()
    data["categoryAssignments"] = {"Telefon & Internet": {"recurring": "Mobilität"}}
    return data


class BudgetUpdateTests(unittest.TestCase):
    def test_auto_move_once_with_overrides_and_unchanged_neighbour_plans(self):
        data = old_household()
        # A manual exception stays fixed, other explicit assignments count once.
        for row in data["entries"].values():
            if row["name"] == "Vodafone":
                row["costGroup"] = "fixed"
            if row["name"] in ("Telekom", "Stadtwerke"):
                row["costGroup"] = "Mobilität"
        data["budgets"]["2027-01"] = dict(data["budgets"]["2025-12"], income=600000)
        original = deepcopy(data)
        updated = budget_update.prepare(data, demo.DAY)
        self.assertEqual(data, original)
        before = original["budgets"]["2025-12"]
        expected = dict(before, fixed=61500, housing=138500, limits={**before["limits"], "Mobilität": 70000})
        self.assertEqual(updated["budgets"], {**original["budgets"], "2026-12": expected})
        self.assertEqual(updated["entries"], original["entries"])
        self.assertEqual(updated["series"], original["series"])
        self.assertEqual(updated["categoryAssignments"], original["categoryAssignments"])
        self.assertIsNone(budget_update.prepare(updated, demo.DAY))
        self.assertIsNone(budget_update.prepare(updated, date(2027, 1, 1)))
        self.assertEqual(ledger.overview(updated, demo.DAY)["plan"], expected)

    def test_automatic_move_can_be_undone_without_changing_assignments(self):
        updated = budget_update.prepare(old_household(), demo.DAY)
        items = updated["budgetUpdate"]["items"]
        self.assertEqual({i["name"] for i in items}, {"Telekom", "Vodafone"})
        self.assertTrue(all(i["applied"] for i in items))
        budget_update.finish(updated, dict(month="2026-12", selected=[]), demo.DAY)
        self.assertEqual(updated["budgets"], old_household()["budgets"])
        self.assertIsNone(budget_update.prepare(updated, demo.DAY))
        self.assertEqual(updated["categoryAssignments"], old_household()["categoryAssignments"])

    def test_existing_transfers_and_custom_history_are_not_repeated(self):
        for custom in (False, True):
            with self.subTest(custom=custom):
                data = legacy_demo()
                if custom:
                    data["budgets"]["2025-12"]["fixed"] = 87321
                    data["budgets"]["2025-12"]["limits"]["Mobilität"] = 42100
                ledger.change(data, "assign-category", dict(
                    category="Telefon & Internet", single="", recurring="Mobilität"
                ), demo.DAY)
                expected = deepcopy(data["budgets"])
                updated = budget_update.prepare(data, demo.DAY)
                self.assertEqual(updated["budgets"], expected)
                self.assertFalse(updated["budgetUpdate"])

    def test_partial_transfer_from_same_source_only_moves_outstanding_series(self):
        for custom, history in ((False, False), (False, True), (True, True)):
            with self.subTest(custom=custom, history=history):
                data = old_household()
                data["categoryAssignments"]["Freizeit"] = {"recurring": "Freizeit & Alltag"}
                base = data["budgets"]["2025-12"]
                if custom:
                    base["limits"]["Freizeit & Alltag"] = 38900
                plan = dict(base, fixed=62500, limits=base["limits"].copy())
                plan["limits"]["Freizeit & Alltag"] += 2500
                data["budgets"]["2026-12"] = plan
                if not history:
                    del data["budgets"]["2025-12"]
                updated = budget_update.prepare(data, demo.DAY)
                self.assertEqual(
                    updated["budgets"]["2026-12"],
                    dict(plan, fixed=55000, limits={**plan["limits"], "Mobilität": 52500}),
                )
                self.assertEqual({i["name"] for i in updated["budgetUpdate"]["items"]}, {"Telekom", "Vodafone"})

    def test_missing_limit_and_custom_source_keep_other_values(self):
        data = old_household()
        plan = data["budgets"]["2025-12"]
        plan["fixed"] = 81943
        del plan["limits"]["Mobilität"]
        updated = budget_update.prepare(data, demo.DAY)
        self.assertEqual(
            updated["budgets"]["2026-12"],
            dict(plan, fixed=74443, limits={**plan["limits"], "Mobilität": 7500}),
        )
        budget_update.finish(updated, dict(month="2026-12", selected=[]), demo.DAY)
        self.assertEqual(updated["budgets"], data["budgets"])

    def test_partial_transfer_to_same_limit_prevents_duplicate_despite_proposal_match(self):
        data = old_household()
        prior = data["budgets"]["2025-12"]
        data["budgets"]["2026-12"] = deepcopy(prior)
        # A previous 35 € move happened to leave both positions at the old proposal.
        prior["fixed"] += 3500
        prior["limits"]["Mobilität"] -= 3500
        updated = budget_update.prepare(data, demo.DAY)
        self.assertEqual(updated["budgets"], data["budgets"])
        self.assertFalse(any(i["applied"] for i in updated["budgetUpdate"]["items"]))

    def test_partial_undo_preserves_other_edits_and_an_explicit_plan(self):
        data = old_household()
        data["budgets"]["2026-12"] = deepcopy(data["budgets"]["2025-12"])
        updated = budget_update.prepare(data, demo.DAY)
        plan = updated["budgets"]["2026-12"]
        plan["income"] = 450000
        plan["limits"]["Garten"] = 5000
        [chosen] = [i["id"] for i in updated["budgetUpdate"]["items"] if i["name"] == "Vodafone"]
        budget_update.finish(updated, dict(month="2026-12", selected=[chosen]), demo.DAY)
        expected = dict(plan, fixed=61000, limits={**plan["limits"], "Mobilität": 49000})
        self.assertEqual(updated["budgets"]["2026-12"], expected)

    def test_single_payments_and_default_assignment_need_no_transfer(self):
        data = legacy_demo()
        data["categoryAssignments"] = {"Telefon & Internet": {"single": "Mobilität"}}
        self.assertIsNone(budget_update.prepare(data, demo.DAY))
        data["categoryAssignments"]["Telefon & Internet"]["recurring"] = "fixed"
        updated = budget_update.prepare(data, demo.DAY)
        self.assertEqual(updated["budgets"], data["budgets"])
        self.assertFalse(updated["budgetUpdate"])

    def test_custom_transfer_without_history_is_never_automatically_repeated(self):
        data = legacy_demo()
        plan = data["budgets"].pop("2025-12")
        data["budgets"]["2026-12"] = dict(plan, fixed=96234, limits={"Mobilität": 21633})
        ledger.change(data, "assign-category", dict(
            category="Telefon & Internet", single="", recurring="Mobilität"
        ), demo.DAY)
        updated = budget_update.prepare(data, demo.DAY)
        self.assertEqual(updated["budgets"], data["budgets"])
        self.assertFalse(any(i["applied"] for i in updated["budgetUpdate"]["items"]))
        budget_update.finish(updated, dict(month="2026-12", selected=[]), demo.DAY)
        self.assertEqual(updated["budgets"], data["budgets"])
        self.assertIsNone(budget_update.prepare(updated, demo.DAY))

    def test_custom_values_need_review_and_cannot_be_applied_twice(self):
        data = old_household()
        data["budgets"]["2025-12"]["fixed"] = 88001
        updated = budget_update.prepare(data, demo.DAY)
        self.assertEqual(updated["budgets"], data["budgets"])
        report = updated["budgetUpdate"]
        self.assertFalse(any(i["applied"] for i in report["items"]))
        key = next(i["id"] for i in report["items"] if i["name"] == "Telekom")
        choice = dict(month=report["month"], selected=[key, key])
        budget_update.finish(updated, choice, demo.DAY)
        self.assertEqual(updated["budgets"]["2026-12"]["fixed"], 84501)
        self.assertEqual(updated["budgets"]["2026-12"]["limits"]["Mobilität"], 48500)
        with self.assertRaises(ValueError):
            budget_update.finish(updated, choice, demo.DAY)
        self.assertIsNone(budget_update.prepare(updated, demo.DAY))

    def test_stale_review_and_insufficient_funds_do_not_change_budget(self):
        data = old_household()
        data["budgets"]["2025-12"]["fixed"] = 100
        updated = budget_update.prepare(data, demo.DAY)
        report = updated["budgetUpdate"]
        choice = dict(month=report["month"], selected=[report["items"][0]["id"]])
        with self.assertRaises(ValueError):
            budget_update.finish(updated, choice, demo.DAY)
        self.assertEqual(updated["budgets"], data["budgets"])
        updated["budgets"]["2025-12"]["fixed"] = 50000
        with self.assertRaises(ValueError):
            budget_update.finish(updated, choice, demo.DAY)
        self.assertNotIn("2026-12", updated["budgets"])

    def test_weekly_series_salary_month_and_no_plan(self):
        data = ledger.empty()
        account = ledger.add_account(data, "Giro", "budget", 500000)
        for month, day in [(9, 28), (10, 28), (11, 27), (12, 22)]:
            ledger.ingest(data, account, 500000, [(f"2026-{month:02}-{day}", "Studio", "Gehalt", 300000, "")])
        for day in (11, 18, 25):
            ledger.ingest(data, account, 500000, [(f"2026-12-{day}", "Bus", "Deutschlandticket", -1000, "")])
        data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
        self.assertIsNone(budget_update.prepare(data, demo.DAY))
        plan = dict(income=300000, fixed=4333, housing=100000, limits={"Kino": 9000})
        data["budgets"]["2026-12"] = plan
        updated = budget_update.prepare(data, demo.DAY)
        self.assertEqual(updated["budgets"]["2026-12"], plan)
        self.assertEqual(updated["budgets"]["2027-01"], dict(plan, fixed=0, limits={"Kino": 9000, "Mobilität": 4333}))
        self.assertFalse(updated["series"])

    def test_encrypted_restart_and_interrupted_save(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(ledger, "today", return_value=demo.DAY):
            path = Path(folder) / "konto.vault"
            password = "Beispiel für einen alten Haushalt"
            Vault(path).open(password, old_household())

            def open_session():
                client = app.create_app(folder, demo=False, local=True).test_client()
                headers = {"X-Talerhoernchen": "1"}
                response = client.post("/api/unlock", json={"password": password}, headers=headers)
                headers["X-Vault"] = response.json["token"]
                return lambda action, **args: client.post("/api/" + action, json=args, headers=headers)

            original = path.read_bytes()
            post = open_session()
            with patch("os.replace", side_effect=OSError):
                self.assertEqual(post("state").status_code, 503)
            self.assertEqual(post("vault-backup").data, original)
            state = post("state").json
            self.assertEqual(state["plan"]["fixed"], 57500)
            self.assertEqual(state["plan"]["limits"]["Mobilität"], 52500)
            snapshot = path.read_bytes()
            self.assertNotEqual(snapshot, original)
            self.assertEqual(post("state").json, state)
            post("lock")
            post = open_session()
            self.assertEqual(post("state").json, state)
            self.assertEqual(path.read_bytes(), snapshot)
            choices = [item["id"] for item in state["budgetUpdate"]["items"]]
            self.assertEqual(post("budget-update", month="2026-12", selected=choices).status_code, 200)
            self.assertEqual(post("budget-update", month="2026-12", selected=choices).status_code, 400)
            post("lock")
            post = open_session()
            reopened = post("state").json
            self.assertNotIn("budgetUpdate", reopened)
            self.assertEqual(reopened["plan"], state["plan"])
