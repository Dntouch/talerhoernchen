"""Rolling, local validation of variable spending. All amounts are in cents."""

import calendar
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import cached_property, lru_cache
from math import ceil, sqrt
from statistics import median

from forecast_cache import calendar_key
from ledger import shift

HORIZONS = (7, 30, 90)
DAY = timedelta(days=1)
MIN_TESTS = 3


@lru_cache(maxsize=120)
def month_days(first):
    # Only calendar dates are cached. Never retain household data after locking.
    return tuple(first + DAY * i for i in range(calendar.monthrange(first.year, first.month)[1]))


def pay_window(dates, origin, future):
    """Infer a typical pay day from preceding receipts only for historical folds."""
    known = sorted(day for day in dates if day < origin)
    if len(known) < 3:
        return set()
    guesses = list(known[-1:])
    if future is not None:
        guesses.extend(future)
    else:
        last = known[-6:]
        gap = median((b - a).days for a, b in zip(last, last[1:]))
        if 6 <= gap <= 8:
            guesses.extend(last[-1] + 7 * DAY * i for i in range(1, 16))
        elif 25 <= gap <= 35:
            number = round(median(d.day for d in last))
            for i in range(4):
                first = shift(origin.replace(day=1), "month", i)
                day = first.replace(day=min(number, len(month_days(first))))
                if day >= origin:
                    guesses.append(day)
    return {day + DAY * i for day in known + guesses for i in range(3)}


class Calendar:
    """A missing statement month contributes neither zero spending nor a test."""

    def __init__(self, rows, current, paydays):
        self.current = current
        stop = current.isoformat()
        start = shift(current, "month", -36)
        first = current
        months = set()
        salaries = defaultdict(set)
        for row in rows:
            if not row["household"] or not row["cents"] or row.get("card") or row["date"] >= stop:
                continue
            day = date.fromisoformat(row["date"])
            first = min(first, day)
            if day < start:
                continue
            months.add(day.replace(day=1))
            if row.get("incomeType") == "salary" and row["cents"] > 0:
                salaries[row["account"], row["shop"]].add(day)
        self.start = max(start, first)
        # Keep the rolling 36-month limit exact for today's spending. Once
        # the oldest statement starts expiring, use only its successors for
        # historical tests so their training window doesn't move every day.
        self.training_start = self.start
        if first <= start and start.day != 1:
            self.training_start = shift(start.replace(day=1), "month")
        self.days = [d for month in sorted(months) for d in month_days(month) if self.start <= d < current]
        self.complete = [m for m in sorted(months) if self.start <= m and month_days(m)[-1] < current]
        self.gaps = []
        month = self.start.replace(day=1)
        while month < current.replace(day=1):
            if month >= self.start and month not in months:
                self.gaps.append(month.isoformat()[:7])
            month = shift(month, "month")
        self.salaries = salaries
        self.future = paydays

    @cached_property
    def tests(self):
        """Only materialize historical windows on a miss, once per overview."""
        tests = []
        covered = set(self.days)
        for origin in self.complete:
            if (origin - self.training_start).days < 90:
                continue
            dates, paid = self.window(origin)
            if len(dates) < 90:
                continue
            horizons = [n for n in HORIZONS if all(origin + DAY * i in covered for i in range(n))]
            tests.append((origin, horizons, dates, paid, calendar_key(origin, dates, paid)))
        return tests

    def window(self, origin):
        start = self.start if origin == self.current else self.training_start
        dates = [d for d in self.days if start <= d < origin]
        receipts = [sorted(d for d in days if start <= d < origin) for days in self.salaries.values()]
        # A later employer must not determine an earlier fold's pay cycle.
        main = max(receipts, key=lambda a: (a[-1] if a else date.min, len(a)), default=[])
        if origin == self.current and self.future is not None:
            past, future = self.future
            return dates, pay_window(past, origin, future)
        return dates, pay_window(main, origin, None)


class Scores:
    """Compare each method with the same baseline on exactly the same months."""

    def __init__(self):
        self.errors = defaultdict(list)

    def add(self, name, error, reference):
        self.errors[name].append((error, reference))

    def summary(self):
        results = {}
        for name, pairs in self.errors.items():
            n = len(pairs)
            error = sum(a for a, _ in pairs) / n
            reference = sum(b for _, b in pairs) / n
            # Shrink early improvements towards zero. Avoid extreme ratios
            # when a method predicts a small number of tiny purchases exactly.
            skill = (reference - error) / max(reference, error, 100) * n / (n + 3)
            results[name] = dict(count=n, error=round(error), reference=round(reference), skill=skill)
        return results


def rates_by_month(totals, days, origin, base):
    """Window averages include observed non-shopping days and exclude gaps."""
    values = {"recent": base}
    for key, start, minimum in (
        ("week", origin - 7 * DAY, 7),
        ("quarter", shift(origin, "month", -3), 75),
        ("half", shift(origin, "month", -6), 150),
        ("year", shift(origin, "month", -12), 300),
        ("twoYears", shift(origin, "month", -24), 600),
        ("history", shift(origin, "month", -36), 750),
    ):
        count = len(days) - bisect_left(days, start)
        if count >= minimum:
            values[key] = sum(v for d, v in totals.items() if d >= start) / count
    former, latest = origin - 180 * DAY, origin - 90 * DAY
    split = bisect_left(days, latest)
    previous = days[bisect_left(days, former):split]
    change = None
    if len(previous) >= 75 and len(days) - split >= 75:
        recent = sum(totals.get(d, 0) for d in days[split:]) / (len(days) - split)
        before = sum(totals.get(d, 0) for d in previous) / len(previous)
        if before > 0:
            change = round(100 * (recent / before - 1))
            values["trend"] = recent * (1 + max(-.25, min(.25, change / 200)))
    return values, change


def candidates(values, seasonal):
    result = values.copy()
    # The proposed long-term mix is a candidate, not an unconditional rule.
    shares = {"twoYears": 25, "year": 25, "half": 20, "quarter": 15}
    if seasonal:
        result["season"] = sum(seasonal) / len(seasonal)
        shares["season"] = 15
    parts = [(result[k], w) for k, w in shares.items() if k in result]
    if len(parts) >= 2:
        result["mix"] = sum(r * w for r, w in parts) / sum(w for _, w in parts)
    return result


def combine(values, scores, years):
    """Downweight weak methods and pool close contenders to avoid jumps."""
    if scores.get("recent", {}).get("count", 0) < MIN_TESTS:
        return {"recent": 100}
    prior = dict(recent=2, week=.35, quarter=1, half=1, year=1, twoYears=1,
                 history=1, mix=3, season=min(2, years * .65), trend=1)
    strengths = {}
    for key in values:
        score = scores.get(key, {})
        skill = score.get("skill", 0)
        if key == "week" and skill <= 0:
            continue
        if key == "season" and years < 2:
            skill = min(skill, .15)
        strengths[key] = prior[key] * 2 ** (8 * skill)
    # Display the actual integer weights used, including rounding remainders.
    total = sum(strengths.values())
    shares = {k: 100 * v / total for k, v in strengths.items()}
    weights = {k: int(v) for k, v in shares.items()}
    for key in sorted(weights, key=lambda k: shares[k] - weights[k], reverse=True)[:100 - sum(weights.values())]:
        weights[key] += 1
    return {k: w for k, w in weights.items() if w}


def timing_options(totals, days, paid, fuel, origin):
    """Learn the distribution within a month independently of its total."""
    if len(totals) < 6:
        return {}
    recent = days[-180:]
    weekdays = Counter()
    counts = Counter()
    after = amount = 0
    for d in recent:
        value = totals.get(d, 0)
        counts[d.weekday()] += 1
        weekdays[d.weekday()] += value
        amount += value
        if d in paid:
            after += value
    if not amount:
        return {}
    average = amount / len(recent)
    # Four typical days per weekday smooth noisy small samples.
    factors = [(weekdays[i] / average + 4) / (counts[i] + 4) for i in range(7)]
    options = {"weekday": factors}
    n = sum(day in paid for day in recent)
    if 6 <= n <= len(recent) / 2:
        ratio = (after / average + 4) / (n + 4)
        other = ((amount - after) / average + 4) / (len(recent) - n + 4)
        options["payday"] = ratio / other
    if fuel:
        purchases = sorted(d for d in totals if d >= recent[0])
        if len(purchases) >= 4:
            gaps = [(b - a).days for a, b in zip(purchases, purchases[1:])]
            interval = round(median(gaps))
            if interval >= 3 and (origin - purchases[-1]).days <= 2 * interval:
                options["interval"] = (purchases[-1], interval)
    return options


def pattern(month, method, options, paid):
    days = month_days(month)
    if method == "weekday":
        return [options[method][d.weekday()] for d in days]
    if method == "payday":
        return [options[method] if d in paid else 1 for d in days]
    if method == "interval":
        last, gap = options[method]
        return [1 + (gap if (d - last).days % gap == 0 else 0) for d in days]
    return [1] * len(days)


def timing_error(weights, actual):
    total = sum(actual)
    unit = total / sum(weights)
    error = running = 0
    for factor, paid in zip(weights, actual):
        running += unit * factor - paid
        error += abs(running)
    return error / len(actual)


def allocate(total, weights):
    """Round cumulative sums so the last cent always lands in the same month."""
    unit = total / sum(weights)
    result = []
    running = previous = 0
    for w in weights:
        running += unit * w
        now = round(running)
        result.append(now - previous)
        previous = now
    return result


def band(errors):
    """Positive errors mean the balance would be lower than expected."""
    result = {}
    for horizon, observations in errors.items():
        n = len(observations)
        if n:
            magnitudes = sorted(abs(value) for value in observations)
            shortfalls = [e for e in observations if e > 0]
            result[horizon] = dict(count=n, error=round(sum(magnitudes) / n),
                                   width=magnitudes[ceil(.8 * n) - 1],
                                   shortfalls=len(shortfalls), largestShortfall=max(shortfalls, default=0))
    return result


def error_width(bands, elapsed):
    # Elapsed includes today. A recorded balance for today + n is day n + 1
    # of the projection, whereas a simulated n-day path includes its origin.
    anchors = sorted((n + int(r.get("measured", False)), r["width"])
                     for n, r in bands.items() if r["count"] >= 4)
    if not anchors:
        return None
    start, width = 0, 0
    for end, measured in anchors:
        measured = max(width, measured)
        if elapsed <= end:
            return width + (measured - width) * (sqrt(elapsed) - sqrt(start)) / (sqrt(end) - sqrt(start))
        start, width = end, measured
    return width * sqrt(elapsed / start)
