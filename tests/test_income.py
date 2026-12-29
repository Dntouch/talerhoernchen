"""Synthetic income streams across booking sources. No bank or file access."""

import sys
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import dkb_csv
import ledger

NOW = date(2026, 12, 27)


class IncomeTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.key = ledger.add_account(self.data, "Giro", "budget", 123400, "TEST1")

    def book(self, month, value, text="Gehalt", name="Studio", day=4, peer="", account=None):
        row = (f"2026-{month:02}-{day:02}", name, text, value, "", peer)
        ledger.ingest(self.data, account or self.key, 123400, [row], source="fints")
        return next(reversed(self.data["entries"]))

    def salary(self, values):
        return [self.book(i, v) for i, v in enumerate(values, 13 - len(values))]

    def view(self, day=NOW):
        return ledger.overview(self.data, day)

    def test_payday_detects_salary_child_and_bills_without_confirmation(self):
        for m, day in [(9, 23), (10, 22), (11, 23)]:
            self.book(m, 300000, day=day)
            self.book(m, 50000, "Kindergeld", "Familienkasse", day=15)
            self.book(m, -90000, "Miete", "Hausverwaltung", day=12)
            self.book(m, -7400, "Telefon", "Anbieter", day=20)
            self.book(m, -20000, "Versicherung", "Versicherer", day=23)
            self.book(m, 100000, "Eingang", "Unbekannt", day=11)
        self.data["accounts"][self.key]["balance"] = 100000
        before = self.view(date(2026, 12, 10))
        p = before["payday"]
        self.assertEqual((p["date"], p["days"]), ("2026-12-23", 13))
        self.assertEqual([e["cents"] for e in p["events"]], [-90000, 50000, -7400])
        self.assertTrue(all(e["suggested"] for e in p["events"]))
        self.assertEqual(p["events"][1]["incomeType"], "child")
        # Until the 15th only 100 euros can be spent over five days.
        self.assertEqual((p["total"], p["available"], p["daily"]), (52600, 10000, 2000))
        self.data["budgets"]["2026-11"] = dict(income=300000, fixed=0, housing=0, limits={"Kino": 70000})
        self.assertEqual(
            self.view(date(2026, 12, 10))["allowance"],
            dict(left=70000, ceiling=52600, days=13, usable=52600, daily=2000),
        )
        self.assertFalse(before["forecast"]["events"])
        self.assertFalse(self.data["series"])

        self.book(12, -90000, "Miete", "Hausverwaltung", day=12)
        self.book(12, 50000, "Kindergeld", "Familienkasse", day=14)
        self.data["accounts"][self.key]["balance"] = 60000
        after = self.view(date(2026, 12, 14))["payday"]
        self.assertEqual([e["cents"] for e in after["events"]], [-7400])
        self.assertEqual((after["total"], after["available"], after["daily"]), (52600, 52600, 5844))

    def test_payday_early_salary_funds_next_cycle_across_new_year(self):
        for m, day in [(9, 28), (10, 28), (11, 27), (12, 22)]:
            self.book(m, 300000, day=day)
        bill = self.book(12, -80000, "Miete", "Hausverwaltung", day=2)
        child = self.book(12, 50000, "Kindergeld", "Familienkasse", day=15)
        for key in (bill, child):
            ledger.edit(self.data, key, dict(period="month"))
        ledger.change(self.data, "goal", dict(name="Urlaub", kind="plan", rate=1500), NOW)
        ledger.change(
            self.data,
            "goal",
            dict(name="Sparplan", kind="plan", rate=5000, account="external", day=30),
            NOW,
        )
        self.data["accounts"][self.key]["balance"] = 303000
        v = self.view()
        self.assertEqual(v["income"]["salaryHeld"], 300000)
        self.assertEqual(v["forecast"]["openingReserved"], 1500)
        self.assertEqual(v["forecast"]["points"][4]["reserved"], 1500)
        p = v["payday"]
        self.assertEqual(p["start"], "2026-12-22")
        self.assertEqual((p["date"], p["days"]), ("2027-01-28", 32))
        self.assertEqual([e["cents"] for e in p["events"]], [-5000, -80000, 50000])
        # Both December and January earmarks fall before the next salary.
        self.assertEqual(p["reserved"], 3000)
        self.assertEqual((p["total"], p["available"]), (265000, 215000))

    def test_payday_observed_weekend_pattern_and_early_booking(self):
        # The 20th fell on a Sunday in September and on a Saturday in June.
        for m, day in [(6, 19), (7, 20), (8, 20), (9, 18), (10, 20), (11, 20)]:
            salary = self.book(m, 250000, day=day)
        day = date(2026, 12, 17)
        self.assertEqual(self.view(day)["payday"]["date"], "2026-12-18")
        ledger.edit(self.data, salary, dict(period="month"))
        self.assertEqual(self.view(day)["forecast"]["events"][0]["date"], "2026-12-18")
        self.book(12, 250000, day=17)
        self.assertEqual(self.view(day)["payday"]["date"], "2027-01-20")

    def test_payday_does_not_spend_a_late_credit_or_hide_a_shortfall(self):
        pay = self.book(11, 300000, day=28)
        late = self.book(11, 50000, "Kindergeld", "Familienkasse", day=12)
        rent = self.book(11, -150000, "Miete", "Hausverwaltung", day=17)
        credit = self.book(11, 75000, "Unterhalt", "Familie", day=20)
        for key in (pay, late, rent, credit):
            ledger.edit(self.data, key, dict(period="month"))
        p = self.view(date(2026, 12, 16))["payday"]
        self.assertEqual([e["cents"] for e in p["events"]], [-150000, 75000])
        self.assertEqual((p["shortfall"], p["lowDate"]), (26600, "2026-12-17"))
        self.assertEqual((p["total"], p["available"], p["daily"]), (48400, 0, 0))
        self.assertEqual(self.view(date(2026, 12, 16))["allowance"]["usable"], 0)

    def test_payday_releases_virtual_reserve_when_linked_bill_is_paid(self):
        salary = self.book(12, 300000, day=3)
        ledger.edit(self.data, salary, dict(period="month"))
        bill = self.book(6, -30000, "Beitrag", "Verein", day=29)
        ledger.edit(self.data, bill, dict(period="half"))
        ledger.change(
            self.data,
            "goal",
            dict(name="Verein", kind="reserve", due="2026-12-29", target=30000, opening=30000, bill=bill),
            NOW,
        )
        view = self.view()
        p = view["payday"]
        self.assertEqual([e["cents"] for e in p["events"]], [-30000])
        self.assertEqual(view["forecast"]["points"][2]["reserved"], 0)
        # On January 1 the next instalment starts a new annual reserve.
        self.assertEqual((p["reserved"], p["available"], p["total"]), (2728, 90672, 90672))

    def test_payday_uses_highest_regular_salary_and_includes_other_credits_once(self):
        for m in (8, 9, 10, 11):
            main = self.book(m, 350000, day=28)
            self.book(m, 420000 if m == 11 else 120000, name="Werkstatt", day=10)
            self.book(m, 51800, "Kindergeld", "Familienkasse", day=15)
            self.book(m, -100000, "Miete", "Hausverwaltung", day=22)
        day = date(2026, 12, 5)
        before = self.view(day)
        self.assertEqual(before["paydayChoice"], "auto")
        p = before["payday"]
        self.assertEqual((p["source"], p["date"]), (main, "2026-12-28"))
        self.assertEqual([e["cents"] for e in p["events"]], [120000, 51800, -100000])
        self.assertTrue(all(e["suggested"] for e in p["events"]))
        self.assertEqual((p["total"], p["available"]), (195200, 123400))
        self.assertFalse(before["forecast"]["events"])
        self.book(12, 120000, name="Werkstatt", day=10)
        self.data["accounts"][self.key]["balance"] = 243400
        after = self.view(date(2026, 12, 10))["payday"]
        self.assertEqual(p["start"], "2026-11-28")
        self.assertEqual(after["start"], p["start"])
        self.assertEqual((after["date"], after["total"]), (p["date"], p["total"]))
        self.assertEqual([e["cents"] for e in after["events"]], [51800, -100000])

    def test_payday_fixed_salary_follows_new_imports_without_confirming_series(self):
        for m in (9, 10, 11):
            main = self.book(m, 350000, day=28)
            second = self.book(m, 120000, name="Werkstatt", day=10)
        day = date(2026, 12, 5)
        ledger.change(self.data, "payday", dict(choice=second), day)
        self.assertEqual(self.view(day)["payday"]["date"], "2026-12-10")
        latest = self.book(12, 120000, name="Werkstatt", day=9)
        day = date(2026, 12, 9)
        v = self.view(day)
        self.assertEqual(v["paydayChoice"], latest)
        self.assertEqual(v["payday"]["start"], "2026-12-09")
        self.assertEqual(v["payday"]["date"], "2027-01-10")
        self.assertEqual([e["cents"] for e in v["payday"]["events"]], [350000])
        self.assertFalse(self.data["series"])
        self.assertFalse(v["forecast"]["events"])
        ledger.edit(self.data, latest, dict(period="month", status="ignored"))
        self.assertEqual(self.view(day)["paydayChoice"], "missing")
        self.assertIsNone(self.view(day)["payday"])
        ledger.change(self.data, "payday", dict(choice="auto"), day)
        self.assertEqual(self.view(day)["payday"]["source"], main)

    def test_payday_calendar_includes_late_salary_and_stops_before_first(self):
        for m in (9, 10, 11):
            self.book(m, 350000, day=28)
            child = self.book(m, 51800, "Kindergeld", "Familienkasse", day=15)
            self.book(m, 12500, "Unterhalt", "Familie", day=29)
        bill = self.book(12, -90000, "Miete", "Hausverwaltung", day=1)
        ledger.edit(self.data, bill, dict(period="month"))
        for invalid in ("unknown", child, bill, None):
            with self.assertRaises(ValueError):
                ledger.change(self.data, "payday", dict(choice=invalid), NOW)
        ledger.change(self.data, "payday", dict(choice="month"), NOW)
        p = self.view()["payday"]
        self.assertEqual((p["date"], p["days"]), ("2027-01-01", 5))
        self.assertEqual([e["cents"] for e in p["events"]], [350000, 12500])
        self.assertEqual(p["total"], 485900)
        self.book(12, 350000, day=28)
        self.data["accounts"][self.key]["balance"] = 473400
        v = self.view(date(2026, 12, 28))
        self.assertEqual(v["income"]["salaryHeld"], 350000)
        self.assertEqual(v["forecast"]["openingReserved"], 0)
        self.assertEqual(v["forecast"]["points"][3]["salaryHeld"], 0)
        self.assertEqual(v["payday"]["total"], p["total"])
        self.assertEqual([e["cents"] for e in v["payday"]["events"]], [12500])
        january = self.view(date(2027, 1, 1))["payday"]
        self.assertEqual(january["start"], "2027-01-01")
        self.assertEqual((january["date"], january["days"]), ("2027-02-01", 31))
        self.assertEqual(january["events"][0]["cents"], -90000)

    def test_forecast_uses_active_plan_across_month_and_budget_navigation(self):
        for month, day in [(9, 27), (10, 27), (11, 27), (12, 22)]:
            self.book(month, 300000, day=day)
        december = dict(income=300000, fixed=0, housing=0, limits={"Kino": 31000})
        january = dict(december, limits={"Kino": 62000})
        self.data["budgets"].update({"2026-12": december, "2027-01": january})
        current = self.view()
        self.assertEqual(current["activePlan"], january)
        self.assertEqual(current["forecast"]["pace"], 2000)
        previous = ledger.overview(self.data, NOW, budget_offset=-1)
        self.assertEqual(previous["plan"], december)
        self.assertEqual(previous["activePlan"], january)
        self.assertEqual(previous["forecast"], current["forecast"])
        ledger.change(self.data, "payday", dict(choice="month"), NOW)
        calendar = self.view()
        self.assertEqual(calendar["activePlan"], december)
        self.assertEqual(calendar["forecast"]["pace"], 1000)

    def test_forecast_budget_only_counts_variable_spending_until_period_end(self):
        self.data["budgets"]["2026-12"] = dict(income=300000, fixed=0, housing=0, limits={"Kino": 31000})
        self.book(12, -29000, "Kino", "Kino", day=27)
        rent = self.book(11, -130000, "Miete", "Hausverwaltung", day=28)
        ledger.edit(self.data, rent, dict(period="month"))
        view = self.view()
        forecast = view["forecast"]
        self.assertEqual(forecast["budgetLeft"], view["allowance"]["left"])
        self.assertEqual(forecast["budgetLeft"], 2000)
        points = forecast["points"]
        self.assertLess(points[1]["balance"], 0)
        self.assertEqual([p["estimateLeft"] for p in points[:5]], [1000, 0, -1000, -2000, -3000])
        self.assertEqual([p["budgetLeft"] for p in points[:5]], [1600, 1200, 800, 400, 0])
        self.assertEqual(forecast["budgetEnds"][:2], ["2026-12-31", "2027-01-31"])
        self.assertEqual(points[5]["budgetLeft"], 30000)
        self.assertEqual(points[35]["budgetLeft"], 0)
        self.assertGreaterEqual(forecast["budgetEnds"][-1], points[-1]["date"])
        self.assertEqual(ledger.overview(self.data, NOW, budget_offset=-1)["forecast"], forecast)

    def test_forecast_includes_late_secondary_salary_until_selected_payday(self):
        main = self.book(11, 350000, day=30)
        other = self.book(11, 120000, name="Werkstatt", day=28)
        for key in (main, other):
            ledger.edit(self.data, key, dict(period="month"))
        self.data["budgets"]["2026-12"] = dict(income=470000, fixed=0, housing=0, limits={})
        for choice, end, balance, held_on_31st in (
            ("auto", "2026-12-29", 243400, 350000),
            (other, "2026-12-27", 123400, 470000),
            ("next", "2026-12-27", 123400, 470000),
            ("month", "2026-12-31", 593400, 0),
        ):
            with self.subTest(choice=choice):
                ledger.change(self.data, "payday", dict(choice=choice), NOW)
                v = self.view()
                points = v["forecast"]["points"]
                last = points[v["payday"]["days"] - 1]
                self.assertEqual(last["date"], end)
                self.assertEqual(last["date"], v["budgetPeriod"]["end"])
                self.assertEqual(last["balance"], balance)
                self.assertEqual(last["salaryHeld"], 0)
                self.assertEqual(points[4]["balance"], 593400)
                self.assertEqual(points[4]["salaryHeld"], held_on_31st)
                self.assertEqual(points[5]["salaryHeld"], 0)

    def test_payday_calendar_without_salary_in_leap_year(self):
        day = date(2028, 2, 29)
        ledger.change(self.data, "payday", dict(choice="month"), day)
        p = self.view(day)["payday"]
        self.assertEqual(p["start"], "2028-02-01")
        self.assertEqual((p["date"], p["days"], p["daily"]), ("2028-03-01", 1, 123400))

    def test_payday_needs_a_salary_and_stops_at_first_unbooked_payday(self):
        ledger.change(self.data, "payday", dict(choice="next"), NOW)
        for m in (9, 10, 11):
            self.book(m, 51800, "Kindergeld", "Familienkasse", day=28)
        self.assertIsNone(self.view()["payday"])
        for m in (9, 10, 11):
            self.book(m, 320000, day=30)
            second = self.book(m, 220000, name="Werkstatt", day=27)
        self.assertEqual(self.view(date(2026, 12, 26))["payday"]["days"], 1)
        self.assertEqual(self.view()["payday"]["days"], 0)
        self.assertEqual(self.view()["allowance"]["days"], 0)
        self.assertIsNone(self.view()["budgetPeriod"]["end"])
        self.assertEqual(self.view()["forecast"]["budgetEnds"], [])
        self.assertFalse(any("budgetLeft" in p for p in self.view()["forecast"]["points"]))
        self.assertNotIn("daily", self.view()["allowance"])
        late = self.view(date(2026, 12, 28))["payday"]
        # The previous payment came from Studio, the next is due from Werkstatt.
        self.assertEqual(late["start"], "2026-11-30")
        self.assertLess(late["days"], 0)
        self.assertNotIn("total", late)
        ledger.edit(self.data, second, dict(period="month", status="ignored"))
        self.assertEqual(self.view()["payday"]["date"], "2026-12-30")

    def test_budget_changes_with_selected_salary_and_calendar(self):
        for m in (9, 10, 11, 12):
            self.book(m, 300000, day=22 if m == 12 else 27)
            second = self.book(m, 120000, name="Werkstatt", day=10)
        self.data["budgets"]["2026-12"] = dict(
            income=420000, fixed=0, housing=0, limits={"Freizeit": 60000}
        )
        for day in (1, 10, 21, 22, 27):
            key = self.book(12, -day * 100, "Ausflug", f"Kino {day}", day=day)
            ledger.edit(self.data, key, dict(category="Freizeit"))
        original = deepcopy(self.data["budgets"])
        for mode, start, end, spent, days in (
            ("auto", "2026-12-22", "2027-01-26", 4900, 31),
            (second, "2026-12-10", "2027-01-09", 8000, 14),
            ("month", "2026-12-01", "2026-12-31", 8100, 5),
        ):
            ledger.change(self.data, "payday", dict(choice=mode), NOW)
            v = self.view()
            period = v["budgetPeriod"]
            self.assertEqual((period["start"], period["end"]), (start, end))
            self.assertEqual(v["payday"]["start"], start)
            self.assertEqual(v["spending"], {"Freizeit": spent})
            self.assertEqual(v["budgetLimits"], {"Freizeit": 60000})
            self.assertEqual(v["allowance"]["days"], days)
            self.assertEqual(v["allowance"]["daily"], (60000 - spent) // days)
        self.assertEqual(self.data["budgets"], original)

    def test_annual_bills_follow_salary_period_and_exclude_the_next_payday(self):
        for m in (9, 10, 11, 12):
            self.book(m, 300000, day=22 if m == 12 else 27)
        for day in (26, 27):
            bill = self.book(1, -9000, "Versicherung", f"Beitrag {day}", day=day)
            ledger.edit(self.data, bill, dict(category="Mobilität", period="year"))
        plan = dict(income=300000, fixed=0, housing=0, limits={"Mobilität": 30000})
        self.data["budgets"]["2026-12"] = plan
        view = self.view()
        self.assertEqual(view["budgetPeriod"]["end"], "2027-01-26")
        self.assertEqual(view["budgetLimits"], {"Mobilität": 39000})
        self.assertEqual(view["allowance"]["usable"], 30000)
        self.assertEqual([x["date"] for x in view["periodCosts"]], ["2027-01-26"])
        following = ledger.overview(self.data, NOW, budget_offset=1)
        self.assertEqual([x["date"] for x in following["periodCosts"]], ["2027-01-27"])
        self.assertEqual(following["forecast"], view["forecast"])
        self.assertEqual(following["budgetLimits"], {"Mobilität": 39000})
        on_payday = next(p for p in view["forecast"]["points"] if p["date"] == "2027-01-27")
        self.assertEqual(on_payday["budgetLeft"], 30000 + on_payday["variable"])
        self.data["paydayChoice"] = "month"
        self.assertFalse(self.view()["periodCosts"])
        january = ledger.overview(self.data, NOW, budget_offset=1)
        self.assertEqual(january["budgetLimits"], {"Mobilität": 48000})
        self.assertEqual(len(january["periodCosts"]), 2)

    def test_weekly_and_monthly_rates_use_the_full_salary_period_once(self):
        for m in (9, 10, 11, 12):
            self.book(m, 300000, day=22 if m == 12 else 27)
        self.data["budgets"]["2026-12"] = dict(income=300000, housing=0, fixed=0, limits={"Sport": 20000})
        for name, period, amount in (("Training", "week", -1000), ("Halle", "month", -3000)):
            key = self.book(12, amount, "Beitrag", name, day=25)
            ledger.edit(self.data, key, dict(period=period, category="Sport"))
        view = self.view()
        self.assertEqual(view["budgetPeriod"]["start"], "2026-12-22")
        self.assertEqual(view["budgetPeriod"]["end"], "2027-01-26")
        # Five Fridays and two monthly debits in this longer salary period.
        self.assertEqual(len(view["periodCosts"]), 7)
        self.assertEqual(view["budgetLimits"], {"Sport": 31000})
        self.assertEqual(view["spending"], {"Sport": 4000})
        self.assertEqual(view["allowance"]["pending"], 7000)
        self.assertEqual(view["allowance"]["usable"], 20000)

    def test_multiple_salaries_split_each_month_exactly_across_new_year(self):
        for m in (10, 11, 12):
            self.book(m, 300000, day=27)
            self.book(m, 120000, name="Werkstatt", day=10)
        for m, amount in (("2026-11", 60001), ("2027-01", 31003)):
            self.data["budgets"][m] = dict(income=420000, fixed=0, housing=0, limits={"Kino": amount})
        ledger.change(self.data, "payday", dict(choice="next"), NOW)
        before = deepcopy(self.data)
        for offset, start, end, amount in (
            (-1, "2026-12-10", "2026-12-26", 60001 * 26 // 31 - 60001 * 9 // 31),
            (0, "2026-12-27", "2027-01-09", 60001 - 60001 * 26 // 31 + 31003 * 9 // 31),
            (1, "2027-01-10", "2027-01-26", 31003 * 26 // 31 - 31003 * 9 // 31),
        ):
            v = ledger.overview(self.data, NOW, budget_offset=offset)
            period = v["budgetPeriod"]
            self.assertTrue(period["prorated"])
            self.assertEqual((period["start"], period["end"]), (start, end))
            self.assertEqual(v["budgetLimits"], {"Kino": amount})
            self.assertEqual(v["allowance"]["left"], amount)
            self.assertEqual(v["forecast"]["budgetLeft"], 60001 - 60001 * 26 // 31 + 31003 * 9 // 31)
            if offset == 1:
                first = next(p for p in v["forecast"]["points"] if p["date"] == start)
                self.assertEqual(first["budgetLeft"], amount + first["variable"])
                self.assertEqual(v["forecast"]["budgetEnds"][1], end)
        self.assertEqual(self.view()["budgetLimits"], self.view(date(2027, 1, 2))["budgetLimits"])
        self.assertEqual(self.data, before)

    def test_short_periods_conserve_every_cent_even_in_february(self):
        for month in (10, 11, 12):
            self.book(month, 300000, day=1)
            self.book(month, 120000, name="Werkstatt", day=13)
        ledger.change(self.data, "payday", dict(choice="next"), NOW)
        limits = {"Kino": 10001, "Garten": 1}
        self.data["budgets"]["2026-01"] = dict(income=420000, fixed=0, housing=0, limits=limits)
        for offset in (-1, 1, 3, 5, 27):
            a, b = [ledger.overview(self.data, NOW, budget_offset=n) for n in (offset, offset + 1)]
            self.assertEqual(a["budgetPeriod"]["month"], b["budgetPeriod"]["month"])
            self.assertEqual({k: a["budgetLimits"][k] + b["budgetLimits"][k] for k in limits}, limits)
        self.assertEqual(b["budgetPeriod"]["end"], "2028-02-29")

    def test_budget_proposal_uses_only_complete_salary_periods(self):
        for m in (10, 11, 12):
            self.book(m, 300000, day=22 if m == 12 else 27)
        self.book(10, -40000, "Kino", "Vorher", day=26)
        self.book(10, -3000, "Kino", "Erster Tag", day=27)
        self.book(11, -1000, "Kino", "Ausflug", day=26)
        self.book(12, -2000, "Kino", "Museum", day=21)
        self.book(12, -60000, "Kino", "Aktuell", day=22)
        v = self.view()
        self.assertEqual(v["suggested"]["samples"], 2)
        self.assertEqual(v["suggested"]["medians"]["Freizeit & Alltag"], 3000)
        self.assertEqual(sum(v["spending"].values()), 60000)

    def test_allowance_restarts_on_booked_payday_and_survives_new_year(self):
        self.data["budgets"]["2026-01"] = dict(
            income=300000, fixed=50000, housing=100000, limits={"Freizeit": 60000}
        )
        salary = self.book(11, 300000, day=27)
        ledger.edit(self.data, salary, dict(period="month"))
        self.book(12, -40000, "Kino", "Kino", day=3)
        account = self.data["accounts"][self.key]
        account["balance"] = 3000
        before = self.view(date(2026, 12, 26))
        self.assertEqual(
            before["allowance"], dict(left=20000, ceiling=3000, days=1, usable=3000, daily=3000)
        )
        self.assertEqual(before["income"]["salaryHeld"], 0)
        points = before["forecast"]["points"]
        self.assertEqual(points[0]["reserved"], 0)
        self.assertEqual(points[1]["income"], 300000)
        self.assertEqual(points[1]["reserved"], 300000)
        self.assertEqual(points[6]["reserved"], 0)

        self.book(12, 300000, day=27)
        self.book(12, -1234, "Freizeit", "Konzert", day=27)
        account["balance"] = 303000
        original = deepcopy(self.data)
        after = self.view()
        self.assertEqual(self.data, original)
        self.assertEqual(after["balance"], 303000)
        self.assertEqual(after["stats"][-1]["income"], 300000)
        self.assertEqual(after["income"]["salaryHeld"], 300000)
        self.assertEqual(
            after["budgetPeriod"],
            dict(
                month="2027-01", offset=0, start="2026-12-27", through="2026-12-27",
                end="2027-01-26", salary=True, prorated=False,
            ),
        )
        self.assertEqual(
            after["allowance"], dict(left=58766, ceiling=303000, days=31, usable=58766, daily=1895)
        )
        self.assertEqual(after["forecast"]["openingReserved"], 0)
        self.assertEqual(after["forecast"]["points"][4]["reserved"], 0)
        self.assertEqual(after["forecast"]["points"][5]["reserved"], 0)
        self.assertEqual(after["forecast"]["events"][0]["date"], "2027-01-27")
        january = self.view(date(2027, 1, 1))
        self.assertEqual(january["income"]["salaryHeld"], 0)
        self.assertEqual(january["stats"][-1]["income"], 0)
        self.assertEqual(january["balance"], 303000)
        self.assertEqual(
            january["allowance"], dict(left=58766, ceiling=303000, days=26, usable=58766, daily=2260)
        )
        december = ledger.overview(self.data, date(2027, 1, 1), "2026-12")
        self.assertEqual(december["allowance"], dict(left=20000))
        self.assertEqual(december["budgetPeriod"]["start"], "2026-11-27")
        self.assertEqual(december["budgetPeriod"]["end"], "2026-12-26")

    def test_only_bills_due_before_next_salary_reduce_this_allowance(self):
        self.data["budgets"]["2026-12"] = dict(
            income=300000, fixed=2500, housing=0, limits={"Freizeit": 60000}
        )
        salary = self.book(11, 300000, day=28)
        bill = self.book(11, -2500, "Telefon", "Anbieter", day=29)
        for key in (salary, bill):
            ledger.edit(self.data, key, dict(period="month"))
        ledger.change(self.data, "goal", dict(name="Urlaub", kind="plan", rate=1500), NOW)
        self.data["accounts"][self.key]["balance"] = 5000
        v = self.view()
        self.assertEqual(v["allowance"]["usable"], 3500)
        self.assertEqual(v["allowance"]["days"], 1)
        self.assertEqual(v["forecast"]["points"][1]["reserved"], 301500)
        self.assertEqual(v["forecast"]["points"][5]["reserved"], 3000)
        self.book(12, 300000, day=27)
        self.data["accounts"][self.key]["balance"] = 305000
        self.assertEqual(self.view()["allowance"]["usable"], 60000)
        # A salary arriving today starts the new plan. The new savings goal
        # has one instalment up to the next salary, including January 1.
        self.assertEqual(self.view()["allowance"]["ceiling"], 305000 - 2500 - 1500)

    def test_salary_month_uses_typical_payday_and_excludes_the_bonus(self):
        for m in (9, 10, 11):
            self.book(m, 300000, day=27)
        latest = self.book(12, 350000, day=22)
        self.book(12, 25000, "Kindergeld", "Familienkasse", day=27)
        early = self.book(12, 100000, name="Zweiter Arbeitgeber", day=24)
        ledger.edit(self.data, early, dict(period="month"))
        self.data["accounts"][self.key]["balance"] = 478000
        v = self.view()
        self.assertEqual(v["stats"][-1]["pending"], 50000)
        self.assertEqual(v["income"]["salaryHeld"], 300000)
        self.assertTrue(v["income"]["sources"][0]["forNextMonth"])
        self.assertFalse(v["income"]["sources"][1]["forNextMonth"])
        self.assertEqual(v["income"]["sources"][0]["status"], "suggested")
        self.assertFalse(any(e["cents"] == 300000 for e in v["forecast"]["events"]))
        ledger.edit(self.data, latest, dict(incomeKind="salary", incomeExtra=50000))
        self.assertEqual(self.view()["income"]["salaryHeld"], 300000)
        ledger.edit(self.data, early, dict(period="month", salaryMonth="next"))
        self.assertEqual(self.view()["income"]["salaryHeld"], 400000)
        ledger.edit(self.data, latest, dict(period="month", salaryMonth="current"))
        self.assertEqual(self.view()["income"]["salaryHeld"], 100000)
        ledger.edit(self.data, latest, dict(period="month", salaryMonth="auto", expected=250000))
        self.assertEqual(self.view()["income"]["salaryHeld"], 400000)
        # The second salary on January 24 still falls inside the active period.
        points = self.view()["forecast"]["points"]
        self.assertEqual(points[30]["salaryHeld"], 0)
        self.assertEqual(points[31]["salaryHeld"], 250000)
        ledger.edit(self.data, latest, dict(period="month", status="ignored"))
        self.assertEqual(self.view()["income"]["salaryHeld"], 100000)
        with self.assertRaises(ValueError):
            ledger.edit(self.data, early, dict(period="month", salaryMonth="invalid"))

    def test_retained_balance_from_before_payday(self):
        key = self.book(12, 300000, day=25)
        ledger.edit(self.data, key, dict(period="month"))
        account = self.data["accounts"][self.key]
        account["asof"] = "2026-12-24"
        self.assertEqual(self.view()["income"]["salaryHeld"], 0)
        account["asof"] = "2026-12-25"
        self.assertEqual(self.view()["income"]["salaryHeld"], 300000)

    def test_leap_day_shortfall_does_not_create_a_negative_daily_allowance(self):
        self.data["budgets"]["2028-02"] = dict(
            income=300000, fixed=0, housing=0, limits={"Freizeit": 10000}
        )
        ledger.ingest(self.data, self.key, -1, [("2028-02-29", "Studio", "Gehalt", 300000, "")])
        key = next(iter(self.data["entries"]))
        ledger.edit(self.data, key, dict(period="month"))
        v = self.view(date(2028, 2, 29))
        self.assertEqual(v["allowance"], dict(left=10000, ceiling=-1, days=29, usable=0, daily=0))
        self.assertEqual(v["forecast"]["points"][1]["reserved"], 0)
        self.data["accounts"][self.key]["balance"] = 299999
        self.assertEqual(self.view(date(2028, 3, 1))["allowance"]["usable"], 10000)

    def test_raise_uses_next_saved_plan_and_preserves_salary_preference(self):
        for m in range(7, 13):
            key = self.book(m, 300000 if m < 10 else 330000, day=22)
        ledger.edit(self.data, key, dict(period="month", salaryMonth="next"))
        december = dict(income=300000, fixed=40000, housing=90000, limits={"Freizeit": 25000})
        january = dict(december, income=350000, limits={"Freizeit": 26000})
        self.data["budgets"].update({"2026-12": december, "2027-01": january})
        (offer,) = self.view()["income"]["raises"]
        params = dict(id=offer["id"], decision="accept", previous=350000, amount=330000, income=380000)
        ledger.change(self.data, "income-decision", params, NOW)
        self.assertEqual(self.view()["plan"], dict(january, income=380000))
        self.assertEqual(ledger.overview(self.data, NOW, budget_offset=-1)["plan"], december)
        self.assertEqual(self.data["budgets"]["2027-01"], dict(january, income=380000))
        self.assertEqual(self.view()["income"]["salaryHeld"], 330000)

    def test_raise_stable_and_confirmed_forecast(self):
        ids = self.salary([498200] * 3 + [518200] * 3)
        ledger.edit(self.data, ids[0], dict(period="month"))
        for month in range(7, 13):
            self.book(month, 51800, "KG", "Familienkasse Nord", day=5 + month % 3)
        self.book(12, 75000, "Weihnachtsgeld")
        v = self.view()
        self.assertEqual(v["suggested"]["income"], 550000)
        self.assertEqual(len(v["income"]["sources"]), 2)
        (offer,) = v["income"]["raises"]
        self.assertEqual(
            (offer["since"], offer["old"], offer["new"], offer["delta"]),
            ("2026-10", 498200, 518200, 20000),
        )
        self.assertEqual(v["stats"][-1]["special"], 75000)
        self.assertEqual(v["stats"][-1]["regular"], 570000)
        self.assertEqual(v["stats"][-1]["income"], 645000)
        self.assertEqual(v["forecast"]["events"][0]["cents"], 498200)
        self.assertEqual(v["forecast"]["events"][0]["date"], "2027-01-04")
        self.assertEqual(len(v["forecast"]["events"]), 12)
        self.assertEqual(v["balance"], 123400)
        self.assertEqual(v["forecast"]["points"][0]["balance"], 123400)

    def test_accept_changes_only_current_plan_and_never_repeats(self):
        self.salary([300000] * 3 + [350000] * 3)
        for month in ["2026-01", "2027-02"]:
            ledger.change(
                self.data,
                "budget",
                dict(month=month, income=400000, fixed=50000, housing=90000, limits={"Kino": 2345}),
                NOW,
            )
        before = deepcopy(self.data["budgets"])
        v = self.view()
        (offer,) = v["income"]["raises"]
        self.assertEqual(v["plan"]["income"], 400000)
        self.assertFalse(v["forecast"]["events"])
        params = dict(id=offer["id"], decision="accept", previous=400000, amount=350000, income=450000)
        with self.assertRaises(ValueError):
            ledger.change(self.data, "income-decision", dict(params, previous=1), NOW)
        ledger.change(self.data, "income-decision", params, NOW)
        v = self.view()
        self.assertEqual(v["plan"], dict(before["2026-01"], income=450000))
        self.assertEqual(v["forecast"]["events"][0]["cents"], 350000)
        self.assertEqual(v["suggested"]["income"], 350000)
        self.assertFalse(v["income"]["raises"])
        for month in before:
            self.assertEqual(self.data["budgets"][month], before[month])
        with self.assertRaises(ValueError):
            ledger.change(self.data, "income-decision", params, NOW)
        ledger.ingest(self.data, self.key, 123400, [("2027-01-04", "Studio", "Gehalt", 350000, "")])
        self.assertFalse(self.view(date(2027, 1, 6))["income"]["raises"])

    def test_ignore_persists_but_later_raise_can_be_offered(self):
        self.salary([200000] * 3 + [210000] * 3)
        (offer,) = self.view()["income"]["raises"]
        ledger.change(self.data, "income-decision", dict(id=offer["id"], decision="ignore"), NOW)
        self.assertEqual(self.view()["suggested"]["income"], 200000)
        self.assertFalse(self.view()["income"]["raises"])
        self.assertFalse(self.data["budgets"])
        for m in range(1, 4):
            ledger.ingest(
                self.data, self.key, 123400, [(f"2027-0{m}-04", "Studio", "Gehalt", 230000, "")]
            )
        (offer,) = self.view(date(2027, 3, 7))["income"]["raises"]
        self.assertEqual(offer["delta"], 20000)

    def test_no_raise_for_spikes_gaps_drops_or_two_months(self):
        for amounts in [
            [300, 300, 300, 300, 300, 500],
            [300, 300, 300, 300, 500, 500],
            [300, 300, 300, 200, 200, 200],
            [300, 300, 300, 500, 570, 500],
            [300, 300, 300, 301, 301, 301],
        ]:
            with self.subTest(amounts=amounts):
                self.setUp()
                self.salary([a * 100 for a in amounts])
                self.assertFalse(self.view()["income"]["raises"])
        self.setUp()
        for m in (6, 7, 8, 10, 11, 12):
            self.book(m, 300000 if m < 9 else 350000)
        self.assertFalse(self.view()["income"]["raises"])

    def test_no_extra_or_refund_in_fixed_budget(self):
        for month in range(10, 13):
            self.book(month, 10000, "Jahresbonus")
            self.book(month, 20000, "Steuererstattung", "Finanzamt")
            self.book(month, 4500, "Retoure", "Shop")
            self.book(month, 6000, "Prämie")
        self.book(12, 5000, "Geschenk", "Beispiel")
        v = self.view()
        self.assertEqual(v["suggested"]["income"], 0)
        self.assertFalse(v["income"]["sources"])
        self.assertFalse(v["series"])
        self.assertEqual(v["stats"][-1]["excluded"], 24500)
        self.assertEqual(v["stats"][-1]["special"], 16000)
        self.assertEqual(v["stats"][-1]["other"], 5000)
        self.assertEqual(v["stats"][-1]["income"], 21000)

    def test_mixed_paycheck_and_manual_correction(self):
        for m in range(9, 12):
            self.book(m, 300000)
        key = self.book(12, 355000, "GEHALT inkl. Weihnachtsgeld")
        v = self.view()
        self.assertEqual(v["stats"][-1]["special"], 55000)
        self.assertEqual(v["stats"][-1]["regular"], 300000)
        self.assertEqual(v["stats"][-1]["income"], 355000)
        self.assertEqual(v["income"]["monthly"], 300000)
        self.assertNotIn("incomeExtra", self.data["entries"][key])
        ledger.edit(self.data, key, dict(incomeKind="salary", incomeExtra=50000))
        v = self.view()
        self.assertEqual(v["stats"][-1]["regular"], 305000)
        self.assertEqual(v["stats"][-1]["special"], 50000)
        self.assertEqual(self.data["entries"][key]["cents"], 355000)
        ledger.edit(self.data, key, dict(incomeKind=None))
        self.assertEqual(self.view()["stats"][-1]["special"], 55000)
        with self.assertRaises(ValueError):
            ledger.edit(self.data, key, dict(incomeKind="salary", incomeExtra=355000))

    def test_variation_lower_estimate_and_manual_override(self):
        self.salary([280000, 300000, 320000, 310000, 290000, 380000])
        v = self.view()
        (s,) = v["income"]["sources"]
        self.assertTrue(s["variable"])
        self.assertEqual(s["estimate"], 290000)
        self.assertEqual(s["status"], "suggested")
        self.assertFalse(v["forecast"]["events"])
        ledger.edit(self.data, s["id"], dict(period="month", expected=275000))
        v = self.view()
        self.assertEqual(v["suggested"]["income"], 275000)
        self.assertEqual(v["forecast"]["events"][0]["cents"], 275000)
        self.assertEqual(v["stats"][-1]["income"], 380000)
        ledger.edit(self.data, s["id"], dict(period="month", status="ignored"))
        self.assertEqual(self.view()["suggested"]["income"], 0)

    def test_own_accounts_and_manual_recurring_source(self):
        other = ledger.add_account(self.data, "Reserve", "reserve", 400000, "TEST2")
        for m in (10, 11, 12):
            self.book(m, 100000, account=other)
            self.book(m, 200000, peer="TEST2")
        key = self.book(12, 150000, "Sonstiges", "Zahler")
        self.assertEqual(self.view()["income"]["monthly"], 0)
        ledger.edit(self.data, key, dict(incomeKind="support", period="month"))
        v = self.view()
        self.assertEqual(v["income"]["sources"][0]["kind"], "support")
        self.assertEqual(v["stats"][-1]["income"], 150000)
        self.assertEqual(v["suggested"]["income"], 150000)
        ledger.edit(self.data, key, dict(incomeKind="bonus"))
        self.assertFalse(self.view()["forecast"]["events"])
        with self.assertRaises(ValueError):
            ledger.edit(self.data, key, dict(incomeKind="invalid"))

    def test_csv_uses_same_pipeline_without_double_counting(self):
        raw = "Buchungsdatum;Auftraggeber / Begünstigter;Verwendungszweck;Betrag (EUR)\n"
        for m in (10, 11, 12):
            raw += f"03.{m}.2026;Wohnung;Kaltmiete;600,00\n"
            raw += f"05.{m}.2026;Arbeitgeber;LOHN / GEHALT;3000,00\n"
        raw += "13.12.2026;Arbeitgeber;Bonuszahlung;400,00\n"
        p = dkb_csv.Preview(self.data, raw.encode(), self.key, NOW)
        self.data = p.confirm({"mode": "keep"})
        v = self.view()
        self.assertEqual({s["kind"] for s in v["income"]["sources"]}, {"rent", "salary"})
        self.assertEqual(v["income"]["monthly"], 360000)
        self.assertEqual(v["stats"][-1]["income"], 400000)
        self.assertEqual(dkb_csv.Preview(self.data, raw.encode(), self.key, NOW).summary()["added"], 0)
        self.assertEqual(self.view()["stats"][-1]["income"], 400000)

    def test_unmarked_salary_excess_review_and_annual_history(self):
        ledger.ingest(
            self.data, self.key, 123400, [("2025-12-10", "Studio", "Weihnachtsgeld", 240000, "")]
        )
        ids = self.salary([498200] * 5 + [748200])
        ledger.edit(self.data, ids[0], dict(period="month"))
        before = deepcopy(self.data)
        v = self.view()
        (offer,) = v["income"]["bonuses"]
        self.assertEqual(
            offer, dict(id=ids[-1], base=498200, extra=250000, kind="christmas", prior="2025-12-10")
        )
        self.assertEqual(self.data, before)
        self.assertNotIn("incomeExtra", v["entries"][0])
        self.assertEqual(v["stats"][-1]["pending"], 250000)
        self.assertEqual(v["stats"][-1]["special"], 0)
        self.assertEqual(v["stats"][-1]["income"], 748200)
        self.assertEqual(v["suggested"]["income"], 498200)
        self.assertFalse(v["income"]["seasonal"])
        self.assertFalse(v["income"]["raises"])
        self.assertTrue(all(e["cents"] == 498200 for e in v["forecast"]["events"]))
        ledger.change(self.data, "bonus-decision", offer, NOW)
        after = self.view()
        self.assertFalse(after["income"]["bonuses"])
        self.assertEqual(after["stats"][-1]["special"], 250000)
        self.assertEqual(after["stats"][-1]["regular"], 498200)
        self.assertEqual(after["stats"][-1]["pending"], 0)
        self.assertEqual(after["forecast"], v["forecast"])
        self.assertEqual(after["balance"], v["balance"])
        self.assertEqual(
            after["income"]["seasonal"],
            [dict(name="Studio", kind="christmas", month="2027-12", amount=250000)],
        )
        self.assertEqual(self.data["entries"][ids[-1]]["incomeExtraKind"], "christmas")
        self.assertEqual(self.data["entries"][ids[-1]]["cents"], 748200)
        self.assertEqual(len(after["entries"]), len(v["entries"]))
        with self.assertRaises(ValueError):
            ledger.change(self.data, "bonus-decision", offer, NOW)

    def test_no_hint_and_corrected_split_csv(self):
        raw = "Buchungsdatum;Auftraggeber / Begünstigter;Verwendungszweck;Betrag (EUR)\n"
        for m in (9, 10, 11):
            raw += f"05.{m}.2026;Studio;Gehalt;3000,00\n"
        raw += "06.12.2026;Studio;;4000,45\n"
        self.data = dkb_csv.Preview(self.data, raw.encode(), self.key, NOW).confirm(dict(mode="keep"))
        (offer,) = self.view()["income"]["bonuses"]
        self.assertEqual(offer["extra"], 100045)
        self.assertIsNone(offer["prior"])
        for bad in [dict(extra=0), dict(extra=400045), dict(kind="other"), dict(base=123)]:
            with self.assertRaises(ValueError):
                ledger.change(self.data, "bonus-decision", dict(offer, **bad), NOW)
        ledger.change(self.data, "bonus-decision", dict(offer, kind="bonus", extra=98045), NOW)
        self.data = dkb_csv.Preview(self.data, raw.encode(), self.key, NOW).confirm(dict(mode="keep"))
        v = self.view()
        self.assertEqual(v["entries"][0]["incomeExtraKind"], "bonus")
        self.assertEqual(v["stats"][-1]["regular"], 302000)
        self.assertEqual(v["stats"][-1]["special"], 98045)
        self.assertEqual(v["stats"][-1]["income"], 400045)
        self.assertEqual(v["income"]["monthly"], 300000)
        self.assertFalse(v["income"]["bonuses"])
        ledger.edit(self.data, offer["id"], dict(incomeKind=None))
        self.assertEqual(self.view()["income"]["bonuses"], [offer])

    def test_salary_increase_or_dismiss_one_time_spike(self):
        self.salary([300000] * 3 + [350000])
        (offer,) = self.view()["income"]["bonuses"]
        ledger.change(self.data, "bonus-decision", dict(offer, kind="salary"), NOW)
        self.assertFalse(self.view()["income"]["bonuses"])
        self.assertEqual(self.view()["stats"][-1]["regular"], 350000)
        self.assertFalse(self.data["budgets"])
        ledger.edit(self.data, offer["id"], dict(incomeKind=None))
        params = dict(offer, kind="raise", amount=350000, previous=300000, income=350000)
        ledger.change(self.data, "bonus-decision", params, NOW)
        v = self.view()
        self.assertFalse(v["income"]["bonuses"])
        self.assertEqual(v["forecast"]["events"][0]["cents"], 350000)
        self.assertEqual(v["plan"]["income"], 350000)
        self.assertEqual(v["stats"][-1]["pending"], 0)
        self.assertEqual(v["balance"], 123400)

    def test_no_proposals_for_ineligible_or_ambiguous_payments(self):
        for amounts in [
            [300000, 300000, 400000],
            [300000, 300000, 300000, 310000],
            [300000, 300000, 300000, 400000, 400000],
            [300000, 300000, 300000, 400000, 400000, 400000],
            [300000, 300000, 310000, 400000],
            [60000, 60000, 60000, 68000],
        ]:
            with self.subTest(amounts=amounts):
                self.setUp()
                self.salary(amounts)
                self.assertFalse(self.view()["income"]["bonuses"])
        for kw in [
            dict(name="Fremd"),
            dict(text="Kindergeld"),
            dict(text="Bonus"),
            dict(text="Erstattung"),
            dict(day=25),
            dict(peer="TEST1"),
        ]:
            with self.subTest(kw=kw):
                self.setUp()
                for m in [9, 10, 11]:
                    self.book(m, 300000)
                self.book(12, 400000, **kw)
                self.assertFalse(self.view()["income"]["bonuses"])
        self.setUp()
        self.salary([300000] * 3 + [400000])
        self.book(12, 100000)
        self.assertFalse(self.view()["income"]["bonuses"])

    def test_historical_bump_then_regular_months(self):
        self.salary([300000] * 3 + [400000] + [300000] * 3)
        (offer,) = self.view()["income"]["bonuses"]
        self.assertEqual(offer["kind"], "special")
        self.assertEqual(self.view()["stats"][-4]["pending"], 100000)
        self.assertEqual(self.view()["income"]["monthly"], 300000)
        with self.assertRaises(ValueError):
            ledger.change(self.data, "bonus-decision", dict(offer, kind="raise"), NOW)

    def test_compare_unlabelled_peak_at_start_of_export_without_splitting_history(self):
        ledger.ingest(self.data, self.key, 123400, [("2025-12-04", "Studio", "Gehalt", 390000, "")])
        self.salary([300000] * 11 + [395000])
        v = self.view()
        (offer,) = v["income"]["bonuses"]
        self.assertEqual(offer["prior"], "2025-12-04")
        self.assertEqual(v["stats"][-13]["pending"], 0)
        self.assertEqual(v["stats"][-13]["special"], 0)
        self.assertFalse(v["income"]["seasonal"])
        ledger.change(self.data, "bonus-decision", offer, NOW)
        self.assertFalse(self.view()["income"]["seasonal"])

    def test_manual_split_leaves_household_and_different_senders_are_ignored(self):
        for m in (9, 10, 11):
            self.book(m, 300000, peer="STUDIO")
        key = self.book(12, 400000, peer="ANOTHER")
        self.assertFalse(self.view()["income"]["bonuses"])
        ledger.edit(self.data, key, dict(incomeKind="salary", incomeExtra=100000))
        ledger.change(self.data, "account", dict(id=self.key, name="Giro", role="other"), NOW)
        self.assertEqual(self.view()["stats"][-1]["income"], 0)
        self.assertFalse(self.view()["income"]["seasonal"])

    def test_ignored_salary_and_nearly_equal_pay(self):
        ids = self.salary([301700, 299800, 300000, 330000])
        v = self.view()
        self.assertEqual(v["income"]["bonuses"][0]["extra"], 30000)
        ledger.edit(self.data, ids[0], dict(period="month", status="ignored"))
        self.assertFalse(self.view()["income"]["bonuses"])
        self.assertEqual(self.view()["stats"][-1]["pending"], 0)
