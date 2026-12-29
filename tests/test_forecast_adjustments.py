"""Synthetic spending paths. No personal statements are included in these tests."""

from collections import Counter
from datetime import date
import unittest

from test_calibration import DAY, TODAY, history, estimate, sample
from test_forecast_cache import update, restarted
import forecasting
import forecast_adjustments as adjust
import ledger
import planning


def trials(category, baseline, actual, months=12):
    return [dict(month=ledger.shift(TODAY, "month", i).isoformat()[:7],
                 categoryTotal=category, baseline=baseline, actual=actual)
            for i in range(-months, 0)]


class HouseholdTests(unittest.TestCase):
    def test_calendar_comparison_favors_either_method_and_has_no_lookahead(self):
        for raw, short in ((60000, 30000), (30000, 60000)):
            rows = trials(raw, short, 30000)
            policy = adjust.calibration(rows, "2027-01")
            self.assertEqual([x["months"] for x in policy["windows"] if x["used"]], [3, 6, 12])
            self.assertEqual(policy["weight"], 90 if raw == 30000 else 10)
            rows.extend([dict(month=month, categoryTotal=100, baseline=900, actual=100)
                         for month in ("2027-01", "2028-04", "2025-12")])
            self.assertEqual(adjust.calibration(rows, "2027-01"), policy)
            self.assertLess(adjust.corrected(policy, raw, short), 40000)
        changed = trials(30000, 60000, 30000)
        for row in changed[-3:]:
            row["actual"] = 60000
        p = adjust.calibration(changed, "2027-01")
        self.assertEqual(p["weight"], 50)
        self.assertEqual(p["windows"][0]["baseline"], 0)
        self.assertEqual(p["windows"][2]["category"], 7500)

    def test_bias_requires_repeated_agreement_is_bounded_and_protects_large_payments(self):
        for actual, expected in ((80000, -8), (120000, 8), (106000, 3)):
            policy = adjust.calibration(trials(100000, 100000, actual), "2027-01")
            self.assertEqual(policy["bias"], expected)
            self.assertEqual(adjust.corrected(policy, 200000, 200000, 100000), 200000 + expected * 1000)
        for rows in (trials(100, 100, 1000, 5), trials(90, 110, 100), trials(100, 100, 100)):
            rows[-1]["actual"] = 10000000
            self.assertEqual(adjust.calibration(rows, "2027-01")["bias"], 0)

    def test_monthly_errors_include_previously_unseen_categories_and_reconcile(self):
        rows = history(24, lambda d: 2200 if d.weekday() == 5 else 1000)
        rows += history(24, lambda d: 950 if d.day % 3 else 0, "Freizeit")
        rows += history(1, lambda d: 88888 if d.day == 17 else 0, "Neue Kategorie")
        data, model = update({}, rows)
        last = model["comparisons"][-1]
        new = next(x for x in last["categories"] if x["category"] == "Neue Kategorie")
        self.assertEqual((new["predicted"], new["actual"], new["difference"]), (0, 88888, -88888))
        for i, row in enumerate(model["comparisons"]):
            before = model["comparisons"][:i]
            settings = adjust.calibration(before, row["month"])
            self.assertEqual(row["predicted"], adjust.corrected(settings, row["categoryTotal"],
                                                                row["baseline"], row["special"]))
            self.assertEqual(sum(r["difference"] for r in row["categories"]), row["predicted"] - row["actual"])
            magnitudes = [abs(r["difference"]) for r in row["categories"]]
            self.assertEqual(magnitudes, sorted(magnitudes, reverse=True))
        restored, same = update(restarted(data), rows)
        self.assertEqual(data, restored)
        self.assertEqual(model, same)

    def test_live_and_historical_month_start_use_identical_decision(self):
        rows = history(24, lambda d: 2000 if d.month % 3 else 800)
        rows += history(24, lambda d: 35000 if d.day == 8 and d.month % 2 == 0 else 0, "Geräte")
        rows += history(24, lambda d: 2400 if d.day in (3, 12, 21) else 0, "Kino")
        model = sample(rows)
        for row in model["comparisons"][-8:]:
            start = date.fromisoformat(row["month"] + "-01")
            live = sample(rows, start)
            self.assertEqual(estimate(live, start)["total"], row["predicted"], row["month"])
            self.assertEqual(live["calibration"]["weight"], row["weight"])
            self.assertEqual(live["calibration"]["bias"], row["bias"])


class SpendingTypeTests(unittest.TestCase):
    def test_regular_large_cost_is_due_once_even_alongside_daily_purchases(self):
        regular = history(24, lambda d: 1000)
        extra = history(24, lambda d: 70000 if d.month % 3 == 1 and d.day == 12 else 0)
        model = sample(regular + extra)
        plan, = model["profiles"][0]["plans"]
        self.assertEqual((plan["kind"], plan["every"]), ("regular", 3))
        january = estimate(model)
        self.assertEqual(january["details"][0]["special"], 70000)
        self.assertGreaterEqual(january["daily"][11], 70000)
        self.assertEqual(estimate(model, date(2027, 2, 1))["details"][0]["special"], 0)
        today = date(2027, 1, 11)
        data, _ = update({}, regular + extra, today)
        extra.append(dict(regular[-1], date="2027-01-11", cents=-70000))
        unchanged, booked = update(data, regular + extra, today)
        self.assertIs(unchanged, data)
        self.assertEqual(estimate(booked)["details"][0]["special"], 0)
        self.assertEqual(estimate(booked, date(2027, 4, 1))["details"][0]["special"], 70000)
        after = sample(regular + extra, date(2027, 1, 13))
        self.assertEqual(estimate(after)["details"][0]["special"], 0)

    def test_irregular_allowance_is_smoothed_and_an_unrelated_spike_stays_excluded(self):
        rows = history(24, lambda d: 1000)
        for month in (1, 5, 11):
            rows.append(dict(rows[-1], date=f"2026-{month:02}-10", cents=-60000))
        rows.append(dict(rows[-1], date="2026-12-29", cents=-40000))
        model = sample(rows)
        p, = model["profiles"]
        plan, = p["plans"]
        self.assertEqual((plan["kind"], plan["amount"]), ("irregular", 7500))
        self.assertEqual(model["excluded"][0]["amount"], 40000)
        self.assertEqual(estimate(model)["details"][0]["special"], 7500)
        rows[-1]["oneOff"] = True
        marked = sample(rows)
        self.assertEqual(marked["excluded"][0]["reason"], "manual")
        self.assertEqual(estimate(marked)["details"][0]["special"], 7500)


class WithinMonthTests(unittest.TestCase):
    def test_only_remaining_days_change_with_cap_and_no_changes_to_next_month(self):
        for amount, sign in ((200, -1), (2500, 1)):
            rows = history(12, lambda d: 1000)
            for d in range(1, 16):
                rows.append(dict(rows[-1], date=f"2027-01-{d:02}", cents=-amount))
            model = sample(rows, date(2027, 1, 16))
            jan = estimate(model)
            feb = estimate(model, date(2027, 2, 1))
            self.assertIsNone(feb["details"][0]["progress"])
            self.assertEqual(feb["groups"][0]["adjustment"], 0)
            delta = jan["groups"][0]["adjustment"]
            self.assertGreater(delta * sign, 0)
            self.assertLessEqual(abs(delta), round(.15 * (sum(jan["daily"][15:]) - delta)))
            self.assertEqual(sum(jan["daily"]), jan["total"])
            start = estimate(dict(model, asOf=TODAY.isoformat()))
            self.assertEqual(jan["daily"][:15], start["daily"][:15])
            self.assertEqual(jan["total"] - start["total"], delta)
            planned = forecasting.estimate(model, {"Lebensmittel": 60000}, Counter(Lebensmittel=5000),
                                           TODAY, planning.bucket)
            self.assertEqual(planned["groups"][0]["adjustment"], round(delta * .7))
            self.assertEqual(planned["groups"][0]["planned"], 55000)

    def test_timing_and_sparse_data_prevent_premature_adjustment(self):
        p = dict(days=365, scores={"recent": {"count": 9}}, totals={TODAY: 800, TODAY + DAY: 800})
        # The large pay-day expense is still ahead, not overdue.
        path = [100] * 16 + [1200] * 15
        self.assertEqual(adjust.progress(p, TODAY, 16, path)["delta"], 0)
        self.assertIsNone(adjust.progress(p, TODAY, 6, path))
        self.assertIsNone(adjust.progress(dict(p, totals={TODAY: 100}), TODAY, 16, path))
        self.assertIsNone(adjust.progress(dict(p, days=8), TODAY, 16, path))
