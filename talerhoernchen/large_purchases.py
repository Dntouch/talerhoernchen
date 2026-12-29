"""Model large variable purchases separately from ordinary daily spending."""

from collections import defaultdict
from statistics import median

import calibration as cal


def month_index(day):
    return day.year * 12 + day.month


def classify(purchases, dates, limit, rare, origin):
    """Learn only from the provided prefix. A similar pair never raises the
    threshold for unrelated purchases between the normal and higher amounts.
    """
    days = {d for d, _ in purchases}
    covered = {month_index(d) for d in dates}
    sparse = len(days) <= max(3, len(covered))
    # Large purchases can themselves dominate the median in a sparse category.
    cutoff = min(limit, 20000) if sparse or rare else limit
    candidates = sorted((-r["cents"], d) for d, r in purchases if -r["cents"] > cutoff or rare)
    clusters = []
    for amount, day in candidates:
        # A category with at most one purchase per month can show a regular
        # cadence even when its monthly price moves by more than 20 percent.
        spread = 1.5 if sparse and amount > 20000 else 1.2
        if (not clusters or amount > clusters[-1][0][0] * spread
                or clusters[-1][0][0] <= 20000 < amount):
            clusters.append([])
        clusters[-1].append((amount, day))

    plans = []
    ordinary = []
    for cluster in clusters:
        # A regular supermarket basket or tank of fuel can be larger than
        # the median. Admit only its own price range, not every smaller spike.
        if cluster[-1][0] <= 20000 and (not rare or len(days) >= 3):
            if len({d for _, d in cluster}) >= 2:
                ordinary.append([cluster[0][0], cluster[-1][0]])
            continue
        by_month = defaultdict(list)
        for amount, d in cluster:
            by_month[month_index(d)].append((amount, d.day))
        months = sorted(by_month)
        if len(months) < 2:
            continue
        gaps = [b - a for a, b in zip(months, months[1:])]
        interval = gaps[0] if len(set(gaps)) == 1 and (len(gaps) >= 2 or gaps[0] == 12) else 0
        # A missing statement cannot establish a recurring payment interval.
        if interval and any(m not in covered for m in range(months[0], months[-1] + 1)):
            interval = 0
        age = month_index(origin) - months[-1]
        if interval and age > interval + 1:
            interval = 0
        monthly = [sum(a for a, _ in batch) for batch in by_month.values()]
        typical = round(median(monthly))
        if not interval:
            # Spread uncertain purchases across observed months. Allow at
            # least a quarter of exposure before extrapolating two purchases.
            typical = round(typical * len(months) / max(3, len(covered))) if age <= 12 else 0
        plans.append(dict(kind="regular" if interval else "irregular", every=interval, amount=typical,
                          last=months[-1], day=round(median(d.day for _, d in cluster)),
                          count=len(months), low=cluster[0][0], high=cluster[-1][0]))
    return dict(limit=cutoff, rare=rare and len(days) < 3, plans=plans, ordinary=ordinary)


def path(plans, month):
    """Project the known rhythm or a monthly allowance, never a repeated daily spike."""
    days = len(cal.month_days(month))
    result = [0] * days
    for plan in plans:
        if plan.get("booked") == month_index(month):
            continue
        age = month_index(month) - plan["last"]
        interval = plan["every"]
        if interval:
            if age > 0 and age % interval == 0:
                result[min(plan["day"], days) - 1] += plan["amount"]
        elif age > 0:
            for i, amount in enumerate(cal.allocate(plan["amount"], [1] * days)):
                result[i] += amount
    return result
