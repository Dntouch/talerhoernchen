"""Chronological validation with synthetic histories, no access to personal data."""

from collections import Counter
from datetime import date, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import calibration
import forecasting
import ledger
import planning

TODAY = date(2027, 1, 1)
DAY = timedelta(days=1)


def history(months, value, category="Lebensmittel"):
    rows = []
    day = ledger.shift(TODAY, "month", -months)
    while day < TODAY:
        if day.day == 1:
            rows.append(dict(date=day.isoformat(), cents=300000, shop="Studio", account="giro",
                             category="Einkommen", household=True, incomeType="salary"))
        amount = value(day)
        if amount:
            rows.append(dict(date=day.isoformat(), cents=-amount, shop=f"Markt {day}",
                             category=category, account="giro", purpose="", id=str(day), household=True))
        day += DAY
    return rows


def sample(rows, today=TODAY):
    return forecasting.sample(rows, today, planning.variable)


def estimate(model, month=TODAY):
    return forecasting.estimate(model, {}, Counter(), month, planning.bucket)


class CalibrationTests(unittest.TestCase):
    def test_progressive_start_and_new_category_in_old_household(self):
        empty = sample([])
        self.assertEqual((empty["days"], empty["comparisons"]), (0, []))
        self.assertEqual(estimate(empty)["total"], 0)
        plan = dict(Lebensmittel=31000)
        for months in (0, 1, 3, 5, 6, 12, 24):
            with self.subTest(months=months):
                rows = history(months, lambda d: 1500)
                m = sample(rows)
                group, = forecasting.estimate(m, plan, Counter(), TODAY, planning.bucket)["groups"]
                if months == 0:
                    self.assertEqual(group["expected"], 31000)
                    continue
                self.assertEqual(m["complete"], months)
                self.assertEqual(estimate(m)["total"], 46500)
                self.assertEqual(len(estimate(m)["details"][0]["weights"]) > 1, months >= 6)
                if months == 1:
                    self.assertTrue(0 < group["weight"] < 70)
        rows.extend(history(1, lambda d: 500, "Gastronomie"))
        m = sample(rows)
        old, new = estimate(m)["details"]
        self.assertIn("twoYears", old["methods"])
        self.assertEqual(new["weights"], {"recent": 100})
        plan["Gastronomie"] = 31000
        old, new = forecasting.estimate(m, plan, Counter(), TODAY, planning.bucket)["groups"]
        self.assertEqual((old["weight"], new["days"], new["weight"]), (70, 31, 24))

    def test_same_month_of_previous_years_and_full_history_cap(self):
        rows = history(48, lambda d: 4000 if d.month == 12 else 1000)
        m = sample(rows)
        self.assertEqual(m["start"], "2024-01-01")
        self.assertEqual((m["days"], m["complete"]), (1096, 36))
        january = estimate(m)
        december = estimate(m, date(2027, 12, 1))
        self.assertIn("history", january["details"][0]["methods"])
        self.assertEqual(december["details"][0]["years"], [2024, 2025, 2026])
        self.assertGreater(december["total"], 2 * january["total"])
        for r in rows:
            if r["date"] < "2024-01-01":
                r["cents"] *= 50
        self.assertEqual(estimate(sample(rows)), january)

    def test_monthly_origin_excludes_test_and_future_values_even_from_outlier_filter(self):
        rows = history(24, lambda d: 1200 if d.weekday() < 5 else 800)
        baseline = sample(rows)
        for row in rows:
            if row["date"] >= "2026-07-01":
                row["cents"] = -80000
                row.pop("incomeType", None)
        altered = sample(rows)
        original = {x["month"]: x for x in baseline["comparisons"]}
        replay = {x["month"]: x for x in altered["comparisons"]}
        for month in original:
            if month < "2026-07":
                self.assertEqual(replay[month], original[month])
        self.assertEqual(replay["2026-07"]["predicted"], original["2026-07"]["predicted"])
        self.assertNotEqual(replay["2026-07"]["actual"], original["2026-07"]["actual"])

    def test_missing_month_is_neither_a_zero_month_nor_a_validation_target(self):
        rows = [r for r in history(24, lambda d: 1000) if not r["date"].startswith("2026-06")]
        m = sample(rows)
        self.assertEqual(m["gaps"], ["2026-06"])
        self.assertNotIn("2026-06", m["monthlyActuals"])
        self.assertEqual(m["days"], 700)
        self.assertNotIn("2026-06", [r["month"] for r in m["comparisons"]])
        self.assertEqual(estimate(m)["total"], 31000)
        self.assertEqual(m["bands"][90]["count"], 16)

    def test_missing_weeks_do_not_inflate_scenario_spread_on_short_import(self):
        rows = [r for r in history(3, lambda d: 1000) if not r["date"].startswith("2026-11")]
        m = sample(rows)
        self.assertEqual(m["weeks"], 7)
        self.assertEqual(m["deviation"], 0)

    def test_category_method_selection_reacts_to_persistent_change(self):
        rows = history(24, lambda d: 1800 if d >= date(2026, 10, 1) else 1000)
        rows += history(24, lambda d: 4000 if d.month == 12 else 1000, "Freizeit")
        m = sample(rows)
        food, leisure = estimate(m)["details"]
        self.assertGreater(food["daily"], 1500)
        self.assertGreater(m["profiles"][0]["change"], 50)
        self.assertGreater(leisure["weights"]["season"], food["weights"].get("season", 0))
        for item in (food, leisure):
            self.assertEqual(sum(item["weights"].values()), 100)

    def test_isolated_large_repeat_is_not_extrapolated_across_the_whole_year(self):
        rows = history(24, lambda d: 70000 if (d.month, d.day) == (12, 5) else 0, "Möbel")
        m = sample(rows)
        self.assertTrue(m["profiles"][0]["annual"])
        self.assertLess(estimate(m)["total"], 7000)
        self.assertGreater(estimate(m, date(2027, 12, 1))["total"], 35000)
        rows[-1]["oneOff"] = True
        self.assertFalse(sample(rows)["profiles"])

    def test_large_purchase_affects_the_test_month_but_not_ongoing_spending(self):
        for months in (1, 6, 24, 36):
            with self.subTest(months=months):
                rows = history(months, lambda d: 1250)
                rows.append(dict(rows[-1], id="large", cents=-175000))
                model = sample(rows)
                self.assertEqual(estimate(model)["total"], 38750)
                self.assertEqual(model["excluded"][0]["reason"], "outlier")
                if months >= 6:
                    self.assertEqual(model["comparisons"][-1]["actual"], 38750 + 175000)
                    rows[-1]["oneOff"] = True
                    self.assertEqual(sample(rows)["comparisons"][-1]["actual"], 38750)

    def test_timing_validation_keeps_monthly_sum_and_finds_weekends_payday_and_fuel(self):
        for category, method, value, peak, low in [
            ("Einkäufe", "weekday", lambda d: 7000 if d.weekday() == 5 else 0, 1, 0),
            ("Freizeit", "payday", lambda d: 6000 if d.day <= 3 else 500, 0, 3),
            ("Tanken", "interval", lambda d: 8000 if (TODAY - d).days % 10 == 0 else 0, 0, 1),
        ]:
            with self.subTest(method=method):
                m = sample(history(24, value, category))
                profile, = m["profiles"]
                self.assertEqual(profile["shape"], method)
                expected = estimate(m)
                self.assertEqual(sum(expected["daily"]), expected["total"])
                self.assertGreater(expected["daily"][peak], expected["daily"][low])
                self.assertGreater(profile["timingScores"][method]["skill"], 0)

    def test_empirical_spread_then_real_balance_errors_take_priority(self):
        self.assertEqual(calibration.band({7: [-600, 0, 10, 100, -90]})[7],
                         dict(count=5, error=160, width=100, shortfalls=2, largestShortfall=100))
        m = sample(history(24, lambda d: 1000 if d.month % 2 else 1400))
        self.assertEqual(len(m["comparisons"]), 21)
        self.assertEqual(m["bands"][7]["count"], 21)
        self.assertEqual(forecasting.spread(m, 7, 100000, 0, 100000), m["bands"][7]["width"])
        data = dict(accounts={"giro": dict(id="giro", role="budget")}, forecastHistory={})
        for i in range(5):
            origin = TODAY - DAY * (7 + i)
            data["forecastHistory"][origin.isoformat()] = dict(
                accounts=["giro"], predictions={"7": 10000, "30": 10000, "90": 10000})
            data["forecastHistory"][(origin + 7 * DAY).isoformat()] = dict(balances={"giro": 10000 + 100 * i})
        forecasting.measured_bands(m, data, TODAY)
        self.assertEqual(m["bands"][7], dict(count=4, error=250, width=400, measured=True,
                                             shortfalls=0, largestShortfall=0))
        self.assertNotIn("measured", m["bands"][30])
        self.assertEqual(forecasting.spread(m, 8, 9000, 0, 1000), 400)
        self.assertIsNone(calibration.error_width({7: {"count": 3, "width": 550}}, 7))

    def test_full_ledger_keeps_scheduled_cash_and_uses_daily_profile_at_month_boundary(self):
        data = ledger.empty()
        key = ledger.add_account(data, "Giro", "budget", 500000)
        rows = history(24, lambda d: 7000 if d.weekday() == 5 else 0)
        ledger.ingest(data, key, 500000, [(r["date"], r["shop"], r.get("incomeType", ""), r["cents"], "")
                                        for r in rows])
        rent = dict(account=key, date="2026-12-03", name="Haus", category="Wohnen", cents=-60000, purpose="")
        ledger.change(data, "booking", rent, TODAY)
        ledger.edit(data, next(reversed(data["entries"])), dict(period="month"))
        f = ledger.overview(data, TODAY)["forecast"]
        self.assertGreater(-f["points"][1]["variable"], -f["points"][0]["variable"])
        self.assertEqual(f["points"][2]["fixed"], -60000)
        for month in ("2027-01", "2027-02", "2027-03"):
            monthly = [r for r in f["points"] if r["date"].startswith(month)]
            self.assertEqual(-sum(r["variable"] for r in monthly), f["model"]["estimates"][month]["total"])
            self.assertEqual(sum(r.get("fixed", 0) for r in monthly), -60000)
        for point in f["points"]:
            self.assertLessEqual(point["highSpending"], point["balance"])
            self.assertLessEqual(point["balance"], point["frugal"])

    def test_plan_only_rounding_across_a_partial_month_and_leap_february(self):
        data = ledger.empty()
        ledger.add_account(data, "Giro", "budget", 500000)
        data["budgets"]["2027-12"] = dict(income=300000, housing=0, fixed=0, limits={"Freizeit": 60000})
        f = ledger.overview(data, date(2027, 12, 27))["forecast"]
        self.assertEqual(f["points"][30]["estimateBalance"], 500000 - 60000)
        self.assertEqual(f["points"][30]["balance"], 500000 - 60000 - round(60000 * 26 / 31))
        february = [p for p in f["points"] if p["date"].startswith("2028-02")]
        self.assertEqual(len(february), 29)
        self.assertEqual(sum(p["variable"] for p in february), -60000)
