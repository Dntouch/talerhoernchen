"""Monthly savings rates and allocation of shared savings account growth."""

import calendar
from collections import Counter, defaultdict
from datetime import date

from ledger import classified, distance, shift


def due_date(goal, day):
    if not goal["due"]:
        return None
    due = date.fromisoformat(goal["due"])
    if goal["kind"] != "reserve" or due >= day:
        return due
    # Keep the original day of the month across shorter months and leap years.
    period = goal["period"]
    steps = distance(day, due, period)
    candidate = shift(due, period, steps)
    return candidate if candidate >= day else shift(due, period, steps + 1)


def bill_debits(goals, rows, asof):
    """Linked bills reduce the reserve, independently of transfers to its account."""
    bills = {g["bill"]: g for g in goals if g["bill"]}
    if not bills:
        return
    today = asof.isoformat()
    for row in rows:
        goal = bills.get(row.get("series"))
        if goal and goal["start"] < row["date"] <= today and row["cents"] < 0:
            yield goal["id"], row["date"], row["cents"]


def automatic_rate(remaining, due, month):
    # Have the money ready before the target month. A missed deadline doesn't roll over.
    months = max(1, distance(due, month, "month"))
    return (max(0, remaining) + months - 1) // months


def rate_day(goal, month):
    return month.replace(day=min(goal["day"], calendar.monthrange(month.year, month.month)[1]))


def monthly_rate(goal, funded_before_deposits, day):
    if goal["kind"] == "plan":
        return goal["rate"]
    remaining = max(0, goal["target"] - funded_before_deposits)
    rate = goal["rate"] or automatic_rate(remaining, due_date(goal, day), day)
    return min(rate, remaining)


def split_cents(amount, weights, limits):
    """Proportional shares with capped targets and deterministic largest remainders."""
    shares = Counter()
    active = {k: w for k, w in weights.items() if w > 0 and limits[k] > 0}
    while amount > 0 and active:
        total = sum(active.values())
        capped = [k for k, weight in active.items() if amount * weight >= limits[k] * total]
        if capped:
            for k in capped:
                shares[k] = limits[k]
                amount -= shares[k]
                del active[k]
            continue
        parts = {k: divmod(amount * weight, total) for k, weight in active.items()}
        shares.update({k: whole for k, (whole, _) in parts.items()})
        left = amount - sum(whole for whole, _ in parts.values())
        for k in sorted(parts, key=lambda k: (-parts[k][1], k))[:left]:
            shares[k] += 1
        break
    return shares


def cover_rates(amount, unpaid):
    """Cover savings first, then reserves, proportionally within each group."""
    if amount is None:
        return unpaid["goal"] | unpaid["reserve"]
    payment = Counter()
    for kind in ("goal", "reserve"):
        outstanding = unpaid[kind]
        part = split_cents(amount, outstanding, outstanding)
        payment.update(part)
        amount -= sum(part.values())
    return payment


def payments(data, rows, current):
    moves = list(data["movements"].values())
    for row in rows:
        if row.get("goal") and row["household"]:
            moves.append(
                dict(id=row["id"], goal=row["goal"], date=row["date"], cents=-row["cents"], booked=True)
            )
    moves.extend(shared_payments(data, rows, moves, current))
    return sorted(moves, key=lambda x: x["date"], reverse=True)


def keep_shares(data, current, old, new):
    """Keep money already attributed before changing allocation rules."""
    keys = ("shareFrom", "account", "kind", "target", "rate", "due", "period", "bill", "opening")
    if all(old.get(k) == new.get(k) for k in keys):
        return
    affected = {g["account"] for g in (old, new) if g.get("shareFrom")}
    starts = {}
    for goal in data["goals"].values():
        account = goal["account"]
        if goal.get("shareFrom") and account in affected:
            starts[account] = min(starts.get(account, goal["shareFrom"]), goal["shareFrom"])
    if not starts:
        return
    rows, _ = classified(data, current)
    for move in payments(data, rows, current):
        if not move.get("shared") or move["account"] not in starts:
            continue
        account = move["account"]
        history = data.setdefault("sharedHistory", {}).setdefault(account, dict(start=starts[account], months={}))
        history["months"].setdefault(move["date"][:7], {})[move["goal"]] = move["cents"]


def monthly_shares(amount, group, day, saved, paid, previous):
    # Keep earlier allocations up to the actual net increase, even after a correction.
    shares = split_cents(amount, previous, previous)
    amount -= sum(shares.values())
    if not amount:
        return shares
    rates, remaining = {}, {}
    unpaid = {"goal": {}, "reserve": {}}
    asof = date.fromisoformat(day)
    for k, g in group.items():
        if day < g["shareFrom"] or saved[k] + shares[k] >= g["target"]:
            continue
        remaining[k] = g["target"] - saved[k] - shares[k]
        credited = paid[k] + shares[k]
        rates[k] = monthly_rate(g, saved[k] - paid[k], asof)
        unpaid[g["kind"]][k] = max(0, rates[k] - credited)

    # Fund goal instalments before reserves. Only then share any surplus.
    payment = cover_rates(amount, unpaid)
    amount -= sum(payment.values())
    if amount:
        payment.update(split_cents(amount, rates, {k: remaining[k] - payment[k] for k in rates}))
    shares.update(payment)
    return shares


def shared_payments(data, rows, moves, asof):
    """Rebuild monthly shares from dated activity without changing bank entries."""
    accounts = defaultdict(dict)
    for key, goal in data["goals"].items():
        if goal.get("shareFrom"):
            accounts[goal["account"]][key] = goal
    history = data.get("sharedHistory", {})
    if not accounts and not history:
        return []

    today = asof.isoformat()
    starts = {a: min(g["shareFrom"] for g in group.values()) for a, group in accounts.items()}
    for a, past in history.items():
        starts[a] = min(starts.get(a, today), past["start"])
    growth = defaultdict(Counter)
    last = {}

    def record(account, day, cents):
        if account in starts and starts[account] <= day <= today:
            month = day[:7]
            growth[month][account] += cents
            last[account, month] = max(last.get((account, month), ""), day)

    for row in rows:
        record(row["account"], row["date"], row["cents"])
    for account in starts:
        for day, cents in data["accounts"][account].get("balanceChanges", {}).items():
            record(account, day, cents)

    assigned = defaultdict(Counter)
    deposits = defaultdict(Counter)
    allocated = Counter()
    for key, day, cents in bill_debits(data["goals"].values(), rows, asof):
        assigned[day[:7]][key] += cents
    for move in moves:
        key, day = move["goal"], move["date"]
        account = data["goals"][key]["account"]
        if day <= today:
            assigned[day[:7]][key] += move["cents"]
            if move["cents"] > 0:
                deposits[day[:7]][key] += move["cents"]
            if account in starts and day >= starts[account]:
                # The household debit or manual deposit and the account credit
                # can describe the same money, including payments for other plans.
                allocated[account, day[:7]] += move["cents"]

    result = []
    saved = Counter({k: g["opening"] for k, g in data["goals"].items()})
    for month in sorted(assigned.keys() | growth.keys()):
        saved.update(assigned[month])
        for account, increase in growth[month].items():
            amount = increase - max(0, allocated[account, month])
            if amount <= 0:
                continue
            day = last[account, month]
            previous = history.get(account, {}).get("months", {}).get(month, {})
            shares = monthly_shares(amount, accounts[account], day, saved, deposits[month], previous)
            saved.update(shares)
            deposits[month].update(shares)
            for key, cents in shares.items():
                if cents and key in data["goals"]:
                    result.append(dict(goal=key, date=day, cents=cents, shared=True, account=account))
    return result
