"""Estimate unscheduled household spending independently of the payment calendar."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from math import sqrt
from statistics import median, stdev

from merchants import normalize

WINDOWS = (90, 30, 7)
WEIGHTS = (0.50, 0.30, 0.20)
HORIZONS = (7, 30, 90)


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
    # A second similar purchase on a different day supports a higher ceiling.
    # Only examine neighbours, even with large statement imports.
    large = sorted((-r["cents"], r["date"]) for r in purchases if -r["cents"] > limit / 1.2)
    for (a, first), (b, second) in zip(large, large[1:]):
        if first != second and b <= 1.2 * a:
            limit = max(limit, b)
    return limit


def sample(rows, current, variable):
    """Use complete days only. Keep the original rows intact for Plan & Ist."""
    today = current.isoformat()
    first = min((r["date"] for r in rows if r["household"] and r["date"] < today
                 and r["cents"] and not r.get("card")), default=today)
    days = min(90, (current - date.fromisoformat(first)).days)
    start = (current - timedelta(days=days)).isoformat()
    groups = defaultdict(list)
    excluded = []

    def exclude(row, reason, limit=None):
        excluded.append(dict(id=row["id"], date=row["date"], name=row["shop"],
                             category=row["category"], amount=-row["cents"], reason=reason, limit=limit))

    for row in rows:
        if not (start <= row["date"] < today and variable(row)) or row.get("card"):
            continue
        if row.get("oneOff"):
            exclude(row, "manual")
        else:
            groups[row["category"], row.get("assignedBucket"), fuel(row), occasional(row)].append(row)

    profiles = []
    weekly = [0] * (days // 7)
    for (category, assigned, is_fuel, rare), purchases in groups.items():
        limit = outlier_limit(purchases)
        name = normalize(category)
        infrequent = rare and len({r["date"] for r in purchases if -r["cents"] <= limit}) < 3
        by_day = Counter()
        for row in purchases:
            if -row["cents"] > limit:
                exclude(row, "outlier", int(limit))
            elif infrequent:
                exclude(row, "rare")
            else:
                age = (current - date.fromisoformat(row["date"])).days
                by_day[age] -= row["cents"]
                if age <= len(weekly) * 7:
                    weekly[(age - 1) // 7] -= row["cents"]
        if not by_day:
            continue
        rates = [sum(v for age, v in by_day.items() if age <= window) / max(7, min(days, window))
                 for window in WINDOWS]
        method = "weighted"
        details = {}
        if is_fuel and len(by_day) >= 3:
            ages = sorted(by_day)
            interval = max(ages[0], median(b - a for a, b in zip(ages, ages[1:])))
            amount = median(by_day.values())
            rate = amount / interval
            method = "fuel"
            details = dict(interval=interval, amount=round(amount))
        elif len(by_day) < 3 or rare or name in ("drogerie", "kleidung", "bekleidung", "mode"):
            # Don't extrapolate infrequent purchases from a busy last week.
            rate = rates[0]
            method = "long"
        else:
            rate = sum(weight * value for weight, value in zip(WEIGHTS, rates))
        profiles.append(dict(category=category, assignedBucket=assigned, method=method,
                             rates=list(map(round, rates)), daily=round(rate), **details,
                             ages=set(by_day), rate=rate))
    excluded.sort(key=lambda r: r["date"], reverse=True)
    return dict(days=days, profiles=profiles, excluded=excluded, weeks=len(weekly),
                deviation=round(stdev(weekly)) if len(weekly) >= 2 and any(weekly) else None)


def estimate(history, limits, scheduled, days, bucket):
    """Pool categories only after modelling, so a shared limit is counted once."""
    groups = {key: [] for key in limits}
    for i, profile in enumerate(history["profiles"]):
        key = profile["assignedBucket"] or bucket({"category": profile["category"]}, limits)
        if key not in limits and not profile["assignedBucket"]:
            key = profile["category"] or "Ohne Kategorie"
        groups.setdefault(key, []).append(i)
    result = []
    for key, indices in groups.items():
        profiles = [history["profiles"][i] for i in indices]
        observed = round(sum(p["rate"] for p in profiles) * days)
        purchase_days = len(set().union(*(p["ages"] for p in profiles)))
        planned = max(0, limits.get(key, 0) - scheduled[key])
        if key in limits:
            weight = round(70 * history["days"] / 90 * min(1, purchase_days / 3))
        else:
            weight = 100
        expected = round((observed * weight + planned * (100 - weight)) / 100)
        if profiles or planned or scheduled[key]:
            result.append(dict(key=key, indices=indices, observed=observed, planned=planned, purchaseDays=purchase_days,
                               scheduled=scheduled[key], weight=weight, expected=expected))
    return dict(total=sum(r["expected"] for r in result), groups=result)


def describe(history, estimates):
    profiles = [{k: v for k, v in p.items() if k not in ("rate", "ages", "assignedBucket")}
                for p in history["profiles"]]
    return dict(history, profiles=profiles, estimates=estimates, windows=WINDOWS,
                weights=[round(100 * w) for w in WEIGHTS])


def spread(history, elapsed, spent, previous, daily):
    # Independent weekly variation grows with sqrt(time). A lower future plan
    # must not turn a widening band into an imaginary credit on a quiet day.
    deviation = history["deviation"]
    width = spent * 0.20 if deviation is None else deviation * sqrt(elapsed / 7)
    return min(previous + daily, round(width))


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
        history[today].update(accounts=keys, predictions={str(n): points[n]["balance"] for n in HORIZONS})

    results = []
    for horizon in HORIZONS:
        errors = []
        last = None
        for day in sorted(history):
            record = history[day]
            if record.get("accounts") != keys:
                continue
            target = (date.fromisoformat(day) + timedelta(days=horizon)).isoformat()
            actual = history.get(target, {}).get("balances", {})
            if target > today or not all(key in actual for key in keys):
                continue
            predicted = record["predictions"][str(horizon)]
            balance = sum(actual[key] for key in keys)
            errors.append(abs(balance - predicted))
            last = dict(start=day, date=target, predicted=predicted, actual=balance)
        results.append(dict(days=horizon, count=len(errors), last=last,
                            error=round(sum(errors) / len(errors)) if errors else None))
    state["forecast"]["accuracy"] = dict(fresh=fresh, results=results)
    return data if history == previous else dict(data, forecastHistory=history)
