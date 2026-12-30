"""Contract deadlines and optional savings ideas in a synthetic household."""

import sys
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import ledger

NOW = date(2026, 12, 27)


def household():
    data = ledger.empty()
    data["setup"] = True
    account = ledger.add_account(data, "Girokonto", "budget", 220000)
    for m, amount in enumerate((6000, 8000, 9500, 10500, 3000), 8):
        month = f"2026-{m:02}"
        data["budgets"][month] = dict(income=300000, fixed=2500, housing=78000,
                                       limits={"Gastronomie": 10500, "Lebensmittel": 30000})
        ledger.ingest(data, account, 220000, [
            (month + "-04", "Netflix", "Standard-Abo", -1299, ""),
            (month + "-12", "Spotify", "Premium", -1199, ""),
            (month + "-16", f"Bistro {m}", "Abendessen", -amount, ""),
            (month + ("-07" if m % 2 else "-19"), "REWE", "Einkauf", -(26000 + (m % 3) * 500), ""),
        ])
        for row in list(data["entries"].values())[-4:]:
            if row["name"].startswith("Bistro"):
                row["category"] = "Gastronomie"
    for row in list(data["entries"].values())[:2]:
        ledger.edit(data, row["id"], dict(period="month"))
    return data


class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.data = household()
        self.key = next(iter(self.data["series"]))
        self.last = self.group()["last"]

    def group(self, day=NOW):
        return next(s for s in ledger.overview(self.data, day)["series"] if s["id"] == self.key)

    def update(self, **fields):
        values = dict(id=self.key, last=self.last, deadline="2027-01-11", leadDays=14)
        ledger.change(self.data, "cancellation", {**values, **fields}, NOW)

    def test_deadline_before_on_and_after_without_changing_forecast(self):
        before = ledger.overview(self.data, NOW)
        self.update()
        self.assertEqual(self.group()["cancellation"], dict(deadline="2027-01-11", leadDays=14,
                                                          remindOn="2026-12-28", daysLeft=15))
        self.assertEqual(self.group(date(2026, 12, 28))["cancellation"]["daysLeft"], 14)
        self.assertEqual(self.group(date(2027, 1, 11))["cancellation"]["daysLeft"], 0)
        self.assertEqual(self.group(date(2027, 1, 12))["cancellation"]["daysLeft"], -1)
        after = ledger.overview(self.data, NOW)
        for key in ("forecast", "balance", "allowance", "budgetHistory"):
            self.assertEqual(before[key], after[key])
        self.assertNotIn(self.key, [i["id"] for i in after["savingTips"][1]["items"]])

    def test_edit_update_stale_request_and_remove(self):
        self.update()
        ledger.edit(self.data, self.last, dict(period="month", anchor=self.key, note="Bestätigt"))
        old = self.data["series"][self.key]["cancellation"]
        self.update(previous=old, deadline=NOW.isoformat(), leadDays=0)
        self.assertEqual(self.group()["cancellation"]["remindOn"], NOW.isoformat())
        with self.assertRaises(ValueError):
            self.update(previous=old, remove=True)
        self.update(previous=self.data["series"][self.key]["cancellation"], remove=True)
        self.assertIsNone(self.group()["cancellation"])

    def test_end_removes_reminder_no_automatic_resume(self):
        self.update()
        end = dict(id=self.key, last=self.last, mode="date", endDate="2027-01-08")
        ledger.change(self.data, "series-end", end, NOW)
        self.assertIsNone(self.group()["cancellation"])
        with self.assertRaises(ValueError):
            self.update()
        self.update(deadline=end["endDate"])
        ledger.change(self.data, "series-end", dict(end, mode="now"), NOW)
        self.assertNotIn("cancellation", self.group())
        with self.assertRaises(ValueError):
            self.update()
        ledger.change(self.data, "series-end", dict(end, mode="resume"), NOW)
        self.assertIsNone(self.group()["cancellation"])

    def test_invalid_calendar_and_ineligible_series(self):
        original = deepcopy(self.data)
        for values in (dict(deadline="2026-12-26"), dict(deadline="2027-02-29"), dict(leadDays=-1),
                       dict(leadDays=366), dict(leadDays=True), dict(leadDays="14"), dict(last="stale")):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.update(**values)
        self.assertEqual(self.data, original)
        account = next(iter(self.data["accounts"]))
        ledger.ingest(self.data, account, 220000, [("2026-12-04", "Gutschrift", "", 100000, "")])
        credit = next(reversed(self.data["entries"]))
        ledger.edit(self.data, credit, dict(period="month"))
        with self.assertRaises(ValueError):
            self.update(id=credit, last=credit)
        self.data["accounts"][account]["role"] = "other"
        with self.assertRaises(ValueError):
            self.update()


class SuggestionTests(unittest.TestCase):
    def setUp(self):
        self.data = household()

    def tips(self):
        return {t["kind"]: t for t in ledger.overview(self.data, NOW)["savingTips"]}

    def test_personal_evidence_and_no_automatic_changes(self):
        before = deepcopy(self.data)
        tips = self.tips()
        self.assertEqual(self.data, before)
        self.assertEqual(set(tips), {"trend", "recurring", "leftover"})
        trend = tips["trend"]
        self.assertEqual((trend["category"], trend["before"], trend["after"], trend["difference"]),
                         ("Gastronomie", 7000, 10000, 3000))
        self.assertEqual(trend["totals"], [6000, 8000, 9500, 10500])
        self.assertEqual(len(trend["bookings"]), 4)
        self.assertEqual([x["annual"] for x in tips["recurring"]["items"]], [15588, 14388])
        self.assertEqual(tips["leftover"]["category"], "Lebensmittel")
        self.assertEqual(tips["leftover"]["minimum"], 3000)

    def test_no_rise_from_exceptional_month_or_missing_data(self):
        row = next(r for r in self.data["entries"].values() if r["name"] == "Bistro 10")
        row["oneOff"] = True
        self.assertNotIn("trend", self.tips())
        row["oneOff"] = False
        row["cents"] = -7000
        self.assertNotIn("trend", self.tips())
        self.data["entries"] = {k: v for k, v in self.data["entries"].items() if v["date"][:7] != "2026-10"}
        self.assertNotIn("trend", self.tips())
        self.assertNotIn("leftover", self.tips())

    def test_no_reallocation_when_buffer_or_existing_rule_needs_the_money(self):
        self.data["safetyBuffer"] = 250000
        self.assertNotIn("leftover", self.tips())
        self.data["safetyBuffer"] = 0
        self.data["remainderRules"] = {"2026-12-20": {"Lebensmittel": {"mode": "carry", "target": ""}}}
        self.assertNotIn("leftover", self.tips())

    def test_incomplete_reconciliation_excludes_affected_months(self):
        account = next(iter(self.data["accounts"]))
        for day in ("2026-11-15", "2026-11-16"):
            ledger.observe_balance(self.data, account, 220000, "csv", day, day + "T12:00:00")
        self.assertEqual(set(self.tips()), {"recurring"})

    def test_hide_only_during_current_period(self):
        ledger.change(self.data, "saving-tips", dict(hide=True, start="2026-12-01"), NOW)
        current = ledger.overview(self.data, NOW)
        self.assertTrue(current["tipsHidden"])
        self.assertTrue(current["savingTips"])
        self.assertFalse(ledger.overview(self.data, date(2027, 1, 2))["tipsHidden"])
        self.assertFalse(ledger.overview(self.data, NOW, budget_offset=-1)["savingTips"])
        ledger.change(self.data, "saving-tips", dict(hide=False), NOW)
        self.assertFalse(ledger.overview(self.data, NOW)["tipsHidden"])

    def test_pause_follows_only_one_series_and_ends_on_the_shown_date(self):
        account = next(iter(self.data["accounts"]))
        for month in (11, 12):
            ledger.ingest(self.data, account, 220000, [
                (f"2026-{month}-07", "WESTDEUTSCHER RUNDFUNK WDR", "", -1837, ""),
            ])
            anchor = next(reversed(self.data["entries"]))
            self.data["entries"][anchor]["category"] = "Freizeit"
        ledger.edit(self.data, anchor, dict(period="month"))
        start = ledger.overview(self.data, NOW)
        first, *others = self.tips()["recurring"]["items"]
        self.assertEqual((first["id"], first["annual"]), (anchor, 22044))
        end = "2027-01-27"
        ledger.change(self.data, "tip-pause", dict(id=first["key"], until=end), NOW)
        paused = ledger.overview(self.data, NOW)
        self.assertEqual(self.tips()["recurring"]["items"], others)
        for name in ("balance", "forecast", "allowance", "budgetHistory", "series", "costChanges"):
            self.assertEqual(paused[name], start[name])

        ledger.ingest(self.data, account, 220000, [
            ("2027-01-07", "WESTDEUTSCHER RUNDFUNK WDR", "", -1837, ""),
        ])
        self.data["entries"][next(reversed(self.data["entries"]))]["category"] = "Freizeit"
        before = ledger.overview(self.data, date(2027, 1, 26))
        self.assertEqual(before["tipPauses"], {first["key"]: end})
        self.assertFalse(any(t["kind"] == "recurring" for t in before["savingTips"]))
        active = ledger.overview(self.data, date.fromisoformat(end))
        self.assertEqual(active["tipPauses"], {})
        self.assertEqual(next(t["items"] for t in active["savingTips"] if t["kind"] == "recurring"), [first])

    def test_independent_pauses_and_early_resume_keep_the_global_setting(self):
        tips = self.tips()
        trend = tips["trend"]["key"]
        rest = tips["leftover"]["key"]
        ledger.change(self.data, "saving-tips", dict(hide=True, start="2026-12-01"), NOW)
        ledger.change(self.data, "tip-pause", dict(id=trend, until="2027-03-27"), NOW)
        ledger.change(self.data, "tip-pause", dict(id=rest, until="2027-06-27"), NOW)
        self.assertEqual(set(self.tips()), {"recurring"})
        ledger.change(self.data, "tip-pause", dict(id=trend, resume=True, previous="2027-03-27"), NOW)
        self.assertEqual(self.tips()["trend"], tips["trend"])
        state = ledger.overview(self.data, NOW)
        self.assertTrue(state["tipsHidden"])
        self.assertEqual(state["tipPauses"], {rest: "2027-06-27"})

    def test_only_current_suggestions_and_finite_dates_are_accepted(self):
        key = self.tips()["trend"]["key"]
        for fields in (dict(id=key, until="9999-12-31"), dict(id=key, until=NOW.isoformat()),
                       dict(id=key, until=None), dict(id="trend:Unbekannt", until="2027-01-27")):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                ledger.change(self.data, "tip-pause", fields, NOW)
        self.assertNotIn("tipPauses", self.data)
        ledger.change(self.data, "tip-pause", dict(id=key, until="2027-01-27"), NOW)
        for fields in (dict(id=key, until="2027-06-27"), dict(id=key, resume=True, previous="2027-03-27")):
            with self.assertRaises(ValueError):
                ledger.change(self.data, "tip-pause", fields, NOW)
        self.assertEqual(self.data["tipPauses"], {key: "2027-01-27"})
        state = ledger.overview(self.data, date(2027, 1, 31))
        self.assertEqual([opt["until"] for opt in state["tipPauseOptions"]],
                         ["2027-02-28", "2027-04-30", "2027-07-31"])
        self.assertFalse(state["tipPauses"])
        self.assertNotIn("trend", [t["kind"] for t in state["savingTips"]])
