"""Estimate unscheduled household spending independently of the payment calendar."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from math import sqrt
from statistics import median, stdev

import calibration as cal
import forecast_adjustments as adjust
import forecast_cache as cache
import large_purchases
from merchants import normalize

WINDOWS = (90, 30, 7)
WEIGHTS = (0.50, 0.30, 0.20)
HORIZONS = cal.HORIZONS


def fuel(row):
    category = normalize(row["category"])
    if category in ("tanken", "kraftstoff", "benzin", "diesel"):
        return True
    if category != "mobilität":
        return False
    words = normalize(row["shop"] + " " + row["purpose"]).split()
    return bool({"tankstelle", "tanken", "aral", "shell", "jet", "esso", "totalenergies"}.intersection(words))


def occasional(row):
    category = normalize(row["category"])
    if category in ("elektronik", "möbel", "elektronik und möbel", "elektronik möbel",
                    "elektrogeräte", "haushaltsgeräte"):
        return True
    return category in ("einkäufe", "wohnen", "") and normalize(row["shop"]) in (
        "mediamarkt", "media markt", "saturn", "ikea",
    )


def outlier_limit(purchases):
    # A rare big purchase should not set its own threshold in a new category.
    amounts = [-r["cents"] for r in purchases]
    if len(amounts) < 3:
        limit = 20000
    else:
        typical = median(amounts)
        deviation = median(abs(value - typical) for value in amounts)
        limit = max(2000, 3 * typical, typical + 4.5 * deviation)
    return limit


def base_rate(totals, days, origin, category, is_fuel, rare):
    """Retain the short-history estimator, including its sparse-data safeguards."""
    recent = [(origin - day).days for day in days[-90:] if (origin - day).days <= 90]
    amounts = {(origin - d).days: v for d, v in totals.items() if (origin - d).days <= 90}
    rates = [sum(v for age, v in amounts.items() if age <= window)
             / max(7, sum(age <= window for age in recent)) for window in WINDOWS]
    details = dict(rates=list(map(round, rates)))
    if is_fuel and len(amounts) >= 3:
        ages = sorted(amounts)
        interval = max(ages[0], median(b - a for a, b in zip(ages, ages[1:])))
        amount = median(amounts.values())
        return amount / interval, dict(details, method="fuel", interval=interval, amount=round(amount))
    if len(amounts) < 3 or rare or normalize(category) in ("drogerie", "kleidung", "bekleidung", "mode"):
        return rates[0], dict(details, method="long")
    return sum(w * v for w, v in zip(WEIGHTS, rates)), dict(details, method="weighted")


def purchase_totals(key, purchases, dates, origin, excluded=None, rule=None):
    """Keep normal purchases, predictable extras and one-off exclusions separate."""
    if rule is None:
        limit = outlier_limit([row for _, row in purchases])
        rule = large_purchases.classify(purchases, dates, limit, key[3], origin)
    totals = Counter()
    activity = set()
    for day, row in purchases:
        amount = -row["cents"]
        if any(plan["low"] <= amount <= plan["high"] for plan in rule["plans"]):
            activity.add(day)
        elif rule["rare"] or (amount > rule["limit"] and
                             not any(low <= amount <= high for low, high in rule["ordinary"])):
            if excluded is not None:
                excluded.append(exception(row, "outlier", int(rule["limit"])) if amount > rule["limit"]
                                else exception(row, "rare"))
        else:
            totals[day] += amount
            activity.add(day)
    return totals, activity, rule


def fit(key, totals, origin, dates, paid, scores, timing, complete, activity, plans):
    """Fit exclusively to the prefix available at this origin."""
    if not activity:
        return None

    category, assigned, is_fuel, rare = key
    base, details = base_rate(totals, dates, origin, category, is_fuel, rare)
    first = min(totals or activity).replace(day=1)
    # A new category in an established household still starts in short mode.
    history = [d for d in dates if d >= first]
    values, change = cal.rates_by_month(totals, history, origin, base)
    annual = any(p["every"] == 12 for p in plans)
    by_month = Counter()
    for d, amount in totals.items():
        by_month[d.replace(day=1)] += amount
    seasons = defaultdict(list)
    for m in complete:
        if first <= m < origin:
            seasons[m.month].append((m.year, by_month[m] / len(cal.month_days(m))))
    options = cal.timing_options(totals, history, paid, is_fuel, origin)
    timing_scores = timing.summary()
    eligible = [k for k in options if k in timing_scores and timing_scores[k]["count"] >= cal.MIN_TESTS
                and timing_scores[k]["skill"] > .03]
    shape = max(eligible, key=lambda k: timing_scores[k]["skill"], default="flat")
    return dict(category=category, assignedBucket=assigned, totals=totals, plans=plans, **details, values=values,
                seasons=seasons, annual=annual, scores=scores.summary(), change=change, shape=shape, options=options,
                timingScores=timing_scores)


def method_weights(profile, methods, seasonal):
    return cal.combine(methods, profile["scores"], len(seasonal))


def prediction(profile, month, paid):
    seasonal = profile["seasons"].get(month.month, [])
    methods = cal.candidates(profile["values"], [rate for _, rate in seasonal])
    weights = profile.get("monthWeights", {}).get(str(month.month))
    if weights is None:
        weights = method_weights(profile, methods, seasonal)
    rate = methods["recent"] if weights == {"recent": 100} else sum(methods[k] * w for k, w in weights.items()) / 100
    shape = cal.pattern(month, profile["shape"], profile["options"], paid)
    return rate, weights, methods, shape


def exception(row, reason, limit=None):
    return dict(id=row["id"], date=row["date"], name=row["shop"], category=row["category"],
                amount=-row["cents"], reason=reason, limit=limit)


def replay_month(key, purchases, origin, dates, paid, scores, timing, complete, actual):
    """Fit on the prefix, then score only the newly closed month."""
    previous = [(d, row) for d, row in purchases if dates[0] <= d < origin]
    if not previous:
        return None
    totals, activity, rule = purchase_totals(key, previous, dates, origin)
    profile = fit(key, totals, origin, dates, paid, scores, timing, complete, activity, rule["plans"])
    if not profile:
        return None
    # Store all three predictions now. A 90-day comparison can become
    # observable much later, without fitting this origin again.
    forecast, short, extras = [], [], []
    while len(forecast) < max(HORIZONS):
        month = origin + len(forecast) * cal.DAY
        rate, _, methods, pattern = prediction(profile, month, paid)
        if not forecast:
            month_rates = methods
        forecast.extend(cal.allocate(round(rate * len(pattern)), pattern))
        short.extend(cal.allocate(round(methods["recent"] * len(pattern)), pattern))
        extras.extend(large_purchases.path(profile["plans"], month))

    target = cal.month_days(origin)
    special = sum(extras[:len(target)])
    outcomes = [actual[d] for d in target]
    total = sum(outcomes)
    reference = round(month_rates["recent"] * len(target)) + special
    errors = {name: [abs(round(value * len(target)) + special - total), abs(reference - total)]
              for name, value in month_rates.items()}
    daily_errors = {}
    if total:
        flat = cal.timing_error([1] * len(target), outcomes)
        for name in profile["options"]:
            weights = cal.pattern(origin, name, profile["options"], paid)
            daily_errors[name] = [cal.timing_error(weights, outcomes), flat]
    return dict(predicted=sum(forecast[:len(target)]) + special, baseline=reference, special=special,
                horizons=[[sum(path[:n]) for path in (forecast, short, extras)] for n in HORIZONS],
                errors=errors, timing=daily_errors)


def learn_group(key, purchases, timeline, live, previous, excluded):
    actual = Counter()
    months = defaultdict(list)
    for day, row in purchases:
        actual[day] -= row["cents"]
        months[row["date"][:7]].append((day.day, row["cents"]))
    stamps = {m: cache.fingerprint(sorted(values)) for m, values in months.items()}
    dates, paid, clock = live
    inputs = cache.fingerprint([stamps, timeline.current.isoformat()[:7], sorted({(d.year, d.month) for d in dates})])
    source = cache.fingerprint([clock, inputs])
    rule = previous.get("rule") if previous.get("inputs") == inputs else None
    totals, activity, rule = purchase_totals(key, purchases, dates, timeline.current, excluded, rule)
    if previous.get("source") == source:
        profile = cache.load_profile(previous["profile"], totals)
        if profile:
            profile["activity"] = activity
        return profile, actual, previous

    scores, timing = cal.Scores(), cal.Scores()
    tests = {}
    prefix = None
    for origin, _, past, paydays, cutoff in timeline.tests:
        month = origin.isoformat()[:7]
        # An earlier correction invalidates subsequent weights even if the
        # later month's own purchases did not change.
        if prefix is None:
            first = past[0].isoformat()[:7]
            prefix = cache.fingerprint({m: v for m, v in stamps.items() if first <= m < month})
        prefix = cache.fingerprint([prefix, cutoff, stamps.get(month)])
        saved = previous.get("tests", {}).get(month)
        if saved and saved["source"] == prefix:
            result = saved["result"]
        else:
            result = replay_month(key, purchases, origin, past, paydays, scores, timing, timeline.complete, actual)
        tests[month] = dict(source=prefix, result=result)
        if result:
            for name, pair in result["errors"].items():
                scores.add(name, *pair)
            for name, pair in result["timing"].items():
                timing.add(name, *pair)

    # Daily windows can move independently of the completed monthly tests.
    profile = fit(key, totals, timeline.current, dates, paid, scores, timing, timeline.complete,
                  activity, rule["plans"])
    if profile:
        first = min(activity)
        profile["days"] = sum(d >= first for d in dates)
        profile["monthWeights"] = {}
        for number in range(1, 13):
            seasonal = profile["seasons"].get(number, [])
            methods = cal.candidates(profile["values"], [rate for _, rate in seasonal])
            profile["monthWeights"][str(number)] = method_weights(profile, methods, seasonal)
    saved = cache.dump_profile(profile)
    if profile:
        profile["activity"] = activity
    return profile, actual, dict(category=key[0], inputs=inputs, rule=rule, source=source, tests=tests, profile=saved)


def comparisons(trials, groups, actual):
    """Apply the same household decision as in the live forecast, then observe outcomes."""
    errors = defaultdict(list)
    rows = []
    for origin, horizons, *_ in trials:
        month = origin.isoformat()[:7]
        categories = defaultdict(Counter)
        inputs = []
        for name, group in groups.items():
            r = group["tests"][month]["result"]
            observed = sum(actual[name][d] for d in cal.month_days(origin))
            if r or observed:
                detail = categories[group["category"]]
                detail["actual"] += observed
                if r:
                    inputs.append(r)
                    detail.update(categoryTotal=r["predicted"], baseline=r["baseline"], special=r["special"])
        if not inputs:
            continue
        settings = adjust.calibration(rows, month)
        details = []
        for category, item in sorted(categories.items()):
            details.append(dict(category=category, actual=item["actual"], special=item["special"],
                                categoryTotal=item["categoryTotal"], baseline=item["baseline"]))
        pairs = [(r["categoryTotal"] - r["special"], r["baseline"] - r["special"]) for r in details]
        for item, amount in zip(details, adjust.allocate(settings, pairs)):
            item["predicted"] = amount + item["special"]
            item["difference"] = item["predicted"] - item["actual"]
        details.sort(key=lambda r: -abs(r["difference"]))
        for i, n in enumerate(HORIZONS):
            if n in horizons:
                category, short, extras = map(sum, zip(*(r["horizons"][i] for r in inputs)))
                forecast = adjust.corrected(settings, category, short) + extras
                observed = sum(values[origin + j * cal.DAY] for values in actual.values() for j in range(n))
                # More spending than expected has the same sign as a balance shortfall.
                errors[n].append(observed - forecast)
        summary = {k: sum(r[k] for r in details) for k in ("categoryTotal", "baseline", "actual", "predicted", "special")}
        rows.append(dict(month=month, **summary, categories=details, weight=settings["weight"], bias=settings["bias"]))
    return rows, cal.band(errors)


def sample(rows, current, variable, paydays=None, *, learning=None):
    timeline = cal.Calendar(rows, current, paydays)
    groups = defaultdict(list)
    booked_today = defaultdict(list)
    excluded = []
    for row in rows:
        if not variable(row) or row.get("card"):
            continue
        day = date.fromisoformat(row["date"])
        if not timeline.start <= day <= current:
            continue
        key = row["category"], row.get("assignedBucket"), fuel(row), occasional(row)
        if day == current:
            if not row.get("oneOff"):
                booked_today[key].append(-row["cents"])
            continue
        if row.get("oneOff"):
            excluded.append(exception(row, "manual"))
        else:
            groups[key].append((day, row))

    stored = learning.groups if learning else {}
    learned = {}
    actual = {}
    dates, paid = timeline.window(current)
    live = dates, paid, cache.live_key(timeline, dates, paid)
    profiles = []
    recent = [day for day in dates[-90:] if (current - day).days <= 90]
    ages = {(current - day).days for day in recent}
    recent_months = Counter(day.isoformat()[:7] for day in recent)
    divisors = [max(7, sum(age <= window for age in ages)) for window in WINDOWS]
    # Keep whole calendar blocks only. A gap must not turn a missing week
    # into seven days of unusually low spending.
    weekly = {i: 0 for i in range(90 // 7) if all(i * 7 + j in ages for j in range(1, 8))}
    for key, purchases in groups.items():
        name = cache.fingerprint(key)
        profile, outcomes, learned[name] = learn_group(
            key, purchases, timeline, live, stored.get(name, {}), excluded)
        actual[name] = outcomes
        if not profile:
            continue
        # A purchase already in the balance must not be charged again on
        # its expected date. Never let today's match change the saved model.
        if profile["plans"] and key in booked_today:
            profile["plans"] = [
                dict(plan, booked=large_purchases.month_index(current))
                if any(plan["low"] <= amount <= plan["high"] for amount in booked_today[key]) else plan
                for plan in profile["plans"]
            ]
        profiles.append(profile)
        profile["recentTotals"] = Counter()
        for day, amount in profile["totals"].items():
            age = (current - day).days
            if age in ages:
                profile["recentTotals"][day.isoformat()[:7]] += amount
            if (age - 1) // 7 in weekly:
                weekly[(age - 1) // 7] += amount
    # Older snapshots can reuse all fitted months. Only refresh their error summary.
    if stored and learned == stored and all("shortfalls" in b for b in learning.bands.values()):
        tests, bands = learning.comparisons, learning.bands
    else:
        tests, bands = comparisons(timeline.tests, learned, actual) if learned else ([], {})
        if learning is not None:
            learning.groups = learned
            learning.comparisons = tests
            learning.bands = bands
    excluded.sort(key=lambda r: r["date"], reverse=True)
    # Compare like calendar months, including the early months before the
    # first test. Months without a statement remain absent, not zero.
    monthly_actuals = {m.isoformat()[:7]: 0 for m in timeline.complete}
    for outcomes in actual.values():
        for day, amount in outcomes.items():
            month = day.isoformat()[:7]
            if month in monthly_actuals:
                monthly_actuals[month] += amount
    return dict(asOf=current.isoformat(), calibration=adjust.calibration(tests, current.isoformat()[:7]),
                days=len(dates), recentDays=len(ages), recentMonths=recent_months,
                monthlyActuals=monthly_actuals,
                divisors=divisors, complete=len(timeline.complete),
                start=timeline.start.isoformat(), gaps=timeline.gaps, profiles=profiles, paid=paid,
                excluded=excluded, weeks=len(weekly), comparisons=tests, bands=bands.copy(),
                deviation=round(stdev(weekly.values())) if len(weekly) >= 2 and any(weekly.values()) else None)


def estimate(history, limits, scheduled, month, bucket):
    """Pool categories only after modelling, so a shared limit is counted once."""
    days = len(cal.month_days(month))
    groups = {key: [] for key in limits}
    current = date.fromisoformat(history["asOf"])
    elapsed = current.day - 1 if current.replace(day=1) == month else 0
    pairs, patterns, extra_paths, details = [], [], [], []
    for i, profile in enumerate(history["profiles"]):
        key = profile["assignedBucket"] or bucket({"category": profile["category"]}, limits)
        if key not in limits and not profile["assignedBucket"]:
            key = profile["category"] or "Ohne Kategorie"
        groups.setdefault(key, []).append(i)
        rate, weights, methods, factors = prediction(profile, month, history["paid"])
        raw, short = round(rate * days), round(methods["recent"] * days)
        pairs.append((raw, short))
        patterns.append(factors)
        extra = large_purchases.path(profile["plans"], month)
        extra_paths.append(extra)
        seasonal = profile["seasons"].get(month.month, [])
        details.append(dict(month=month.isoformat()[5:7], categoryTotal=raw, special=sum(extra), weights=weights,
                            methods={k: round(v * days) for k, v in methods.items()},
                            years=[year for year, _ in seasonal]))
    ordinary = adjust.allocate(history["calibration"], pairs)
    paths = []
    for i, amount in enumerate(ordinary):
        path = cal.allocate(amount, patterns[i])
        paths.append(path)
        progress = adjust.progress(history["profiles"][i], month, elapsed, path)
        details[i].update(daily=round((amount + details[i]["special"]) / days),
                          ordinary=amount, progress=progress)
    result = []
    for key, indices in groups.items():
        profiles = [history["profiles"][i] for i in indices]
        observed = sum(ordinary[i] + details[i]["special"] for i in indices)
        purchase_days = len(set().union(*(p["activity"] for p in profiles)))
        planned = max(0, limits.get(key, 0) - scheduled[key])
        covered = max((p["days"] for p in profiles), default=0)
        weight = (round(70 * min(1, covered / 90) * min(1, purchase_days / 3))
                  if key in limits else 100)
        base = adjust.blend(observed, planned, weight)
        if profiles or planned or scheduled[key]:
            # Apply the budget once per shared limit. Keep dated large
            # purchases separate so a plan cannot turn into a single spike.
            extras = [sum(extra_paths[i][j] for i in indices) for j in range(days)]
            reserved = round(sum(extras) * weight / 100)
            fixed_path = cal.allocate(reserved, extras) if reserved else [0] * days
            factors = [sum(paths[i][j] for i in indices) for j in range(days)]
            path = cal.allocate(base - reserved, factors if any(factors) else [1] * days)
            delta = round(sum(details[i]["progress"]["delta"] for i in indices
                              if details[i]["progress"]) * weight / 100)
            group = dict(key=key, indices=indices, observed=observed, planned=planned, purchaseDays=purchase_days,
                         days=covered, scheduled=scheduled[key], weight=weight)
            if reserved:
                group["largeDaily"] = fixed_path
            if delta:
                remaining = sum(path[elapsed:])
                delta = max(-remaining, delta) if remaining else 0
                if delta:
                    updated = cal.allocate(remaining + delta, path[elapsed:])
                    group["adjustmentDaily"] = [0] * elapsed + [a - b for a, b in zip(updated, path[elapsed:])]
                    path[elapsed:] = updated
            group.update(adjustment=delta, expected=base + delta, daily=[a + b for a, b in zip(path, fixed_path)])
            result.append(group)

    # Uniform projections start their rounding sequence today. Align those cents
    # with calendar dates once so partial periods and the chart use identical days.
    shaped = any(p["shape"] != "flat" or p["plans"] for p in history["profiles"])
    if elapsed and not shaped and not any(g["adjustment"] for g in result):
        for group in result:
            path = group["daily"]
            group["daily"] = path[-elapsed:] + path[:-elapsed]
    daily = [sum(group["daily"][i] for group in result) for i in range(days)]
    return dict(total=sum(r["expected"] for r in result), groups=result, details=details, daily=daily)


def describe(history, estimates):
    profiles = []
    for p in history["profiles"]:
        visible = {k: v for k, v in p.items() if k not in (
            "totals", "activity", "assignedBucket", "values", "seasons", "options", "monthWeights",
        )}
        shape = p["shape"]
        if shape == "weekday":
            visible["weekday"] = p["options"][shape].index(max(p["options"][shape]))
        elif shape == "payday":
            visible["factor"] = round(p["options"][shape], 2)
        elif shape == "interval":
            visible["gap"] = p["options"][shape][1]
        visible["previousMonths"] = {
            f"{year:04d}-{month:02d}": round(rate * len(cal.month_days(date(year, month, 1))))
            for month, years in p["seasons"].items() for year, rate in years
        }
        visible["daily"] = next(iter(estimates.values()))["details"][len(profiles)]["daily"]
        visible["calibrated"] = p["scores"].get("recent", {}).get("count", 0) >= cal.MIN_TESTS
        profiles.append(visible)
    result = {k: v for k, v in history.items() if k != "paid"}
    return dict(result, profiles=profiles, estimates=estimates, windows=WINDOWS,
                weights=[round(100 * w) for w in WEIGHTS])


def spread(history, elapsed, spent, previous, daily):
    width = cal.error_width(history["bands"], elapsed)
    if width is None:
        deviation = history["deviation"]
        width = spent * 0.20 if deviation is None else deviation * sqrt(elapsed / 7)
    return min(previous + daily, round(width))


def balance_matches(history, keys, through, horizon, field="predictions"):
    for day in sorted(history):
        record = history[day]
        if record.get("accounts") != keys or str(horizon) not in record.get(field, {}):
            continue
        target = (date.fromisoformat(day) + timedelta(days=horizon)).isoformat()
        actual = history.get(target, {}).get("balances", {})
        if target <= through and all(k in actual for k in keys):
            yield dict(start=day, date=target, predicted=record[field][str(horizon)],
                       actual=sum(actual[k] for k in keys))


def measured_bands(model, data, current):
    """Prefer completed real balance checks. Today's open observation cannot tune today's forecast."""
    keys = sorted(a["id"] for a in data["accounts"].values() if a["role"] == "budget")
    through = (current - cal.DAY).isoformat()
    oldest = (current - timedelta(days=365 + max(HORIZONS))).isoformat()
    history = {d: v for d, v in data.get("forecastHistory", {}).items() if d >= oldest}
    actual = cal.band({n: [r["predicted"] - r["actual"] for r in balance_matches(history, keys, through, n)]
                       for n in HORIZONS})
    for n, result in actual.items():
        if result["count"] >= 4:
            model["bands"][n] = dict(result, measured=True)


def track(data, state, current):
    """Keep dated observations and the latest genuine forecasts in the vault.

    A CSV can report a past closing balance. It can complete an observation,
    but must never generate a prediction in hindsight.
    """
    accounts = [a for a in state["accounts"] if a["role"] == "budget"]
    keys = sorted(a["id"] for a in accounts)
    today = current.isoformat()
    oldest = (current - timedelta(days=365 + max(HORIZONS))).isoformat()
    previous = data.get("forecastHistory", {})
    history = {day: item for day, item in previous.items() if day >= oldest}
    for account in accounts:
        day = account.get("asof")
        if day and oldest <= day <= today:
            item = history.get(day, {})
            balances = {**item.get("balances", {}), account["id"]: account["balance"]}
            history[day] = dict(item, balances=balances)
    fresh = bool(keys) and all(a.get("asof") == today for a in accounts)
    if fresh:
        points = state["forecast"]["points"]
        # Older observations only cover the spending estimate. Start tracking
        # the budget line separately on the day a real plan is first available.
        history[today].update(accounts=keys, predictions={str(n): points[n]["estimateBalance"] for n in HORIZONS},
                              planPredictions={str(n): points[n]["balance"] for n in HORIZONS
                                               if all(p.get("planned") for p in points[:n + 1])})

    results = []
    for horizon in HORIZONS:
        matches = list(balance_matches(history, keys, today, horizon))
        errors = [abs(m["actual"] - m["predicted"]) for m in matches]
        plan = list(balance_matches(history, keys, today, horizon, "planPredictions"))
        plan_errors = [abs(m["actual"] - m["predicted"]) for m in plan]
        results.append(dict(days=horizon, count=len(errors), last=matches[-1] if matches else None,
                            planCount=len(plan), planError=round(sum(plan_errors) / len(plan_errors)) if plan else None,
                            error=round(sum(errors) / len(errors)) if errors else None))
    state["forecast"]["accuracy"] = dict(fresh=fresh, results=results)
    return data if history == previous else dict(data, forecastHistory=history)
