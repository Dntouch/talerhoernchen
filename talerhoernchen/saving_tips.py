"""Small, explainable suggestions. Never move money or change a budget here."""

from collections import Counter, defaultdict
from datetime import date, timedelta

from cost_changes import PER_YEAR

# Optional purchases only. Do not treat rent, health or debt payments as cuts.
DISCRETIONARY = {"Freizeit", "Digitales", "Gastronomie", "Einkäufe"}


def recurring(series, by_id, changes, today):
    """Show the actual annual cost, without assuming any subscription is unused."""
    pending = {c["anchor"] for c in changes}
    items = []
    for group in series:
        row = by_id[group["last"]]
        if ("cancellation" not in group or group["cancellation"] or group.get("endDate")
                or group["id"] in pending or group["count"] < 2 or group["due"] < today
                or row["category"] not in ("Freizeit", "Digitales")):
            continue
        items.append(dict(id=group["id"], annual=-row["cents"] * PER_YEAR[group["period"]]))
    return sorted(items, key=lambda a: a["annual"], reverse=True)[:3]


def recent_months(view, reviews):
    """Take up to four adjacent completed monthly periods with comparable coverage."""
    months = []
    history = view["budgetHistory"]
    following = history[-1]
    for period, review in zip(history[-2:-6:-1], reviews[-2:-6:-1]):
        if (period["prorated"] or period["salary"] != following["salary"]
                or not review["count"] or review["unchecked"]
                or date.fromisoformat(period["through"]) + timedelta(days=1) != date.fromisoformat(following["start"])):
            break
        months.append(period)
        following = period
    return months[::-1]


def spending_trend(expenses, months):
    """Require a repeated rise across both recent months, not one exceptional bill."""
    if len(months) < 4:
        return None
    from planning import variable

    amounts = defaultdict(Counter)
    examples = defaultdict(list)
    for row in expenses:
        key = row["category"]
        if (key not in DISCRETIONARY or not variable(row) or row.get("series")
                or any(row.get(k) for k in ("oneOff", "debt", "debtConflict", "settlement"))):
            continue
        for i, month in enumerate(months):
            if month["start"] <= row["date"] <= month["through"]:
                amounts[key][i] -= row["cents"]
                examples[key].append(row["seq"])
                break
    best = None
    for key, values in amounts.items():
        if len(values) != 4:
            continue
        before = (values[0] + values[1] + 1) // 2
        after = (values[2] + values[3] + 1) // 2
        change = min(values[2], values[3]) - before
        if change < 500 or change * 10 < before:
            continue
        if not best or after - before > best["difference"]:
            best = dict(category=key, before=before, after=after, difference=after - before,
                        bookings=examples[key], totals=[values[i] for i in range(4)])
    return best


def leftover(view, months):
    """Unused category limits are historical headroom, not additional cash."""
    state = view["remainder"]
    period = view["activePeriod"]
    if len(months) < 3 or not state or not period["end"] or not view["allowance"].get("usable"):
        return None
    forecast = view["forecast"]
    floor = view["safetyBuffer"]
    if (view["balance"] - forecast["openingReserved"] < floor
            or any(p["balance"] - p["reserved"] < floor for p in forecast["points"] if p["date"] <= period["end"])):
        return None

    best = None
    for key, available in state["available"].items():
        if key in state["rules"] or not available:
            continue
        rests = []
        for p in months[-3:]:
            spent = p["spent"].get(key, 0)
            if not spent or not p["plan"] or any(b["key"] == key and not b["booked"] for b in p["costs"]):
                break
            rests.append(p["plan"].get(key, 0) - spent)
        if len(rests) == 3 and min(rests) >= 500 and (not best or min(rests) > best["minimum"]):
            best = dict(category=key, minimum=min(rests), rests=rests)
    return best


def suggest(view, reviews, expenses, series, by_id, changes, today):
    if view["budgetPeriod"]["offset"]:
        return []
    months = recent_months(view, reviews)
    result = []
    if trend := spending_trend(expenses, months):
        result.append(dict(kind="trend", **trend))
    if items := recurring(series, by_id, changes, today):
        result.append(dict(kind="recurring", items=items))
    if not reviews[-1]["unchecked"] and (rest := leftover(view, months)):
        result.append(dict(kind="leftover", **rest))
    return result
