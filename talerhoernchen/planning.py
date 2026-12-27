"""Budget, saving and cash flow views from one set of booked payments."""

import calendar
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import median

import income as earnings
from ledger import ART, checked_date, distance, label, number, shift, uid
from merchants import normalize

PERIOD_MONTHS = {"month": 1, "quarter": 3, "half": 6, "year": 12}
FOOD = "Lebensmittel & Drogerie"
DAILY = "Freizeit & Alltag"
DEFAULTS = [FOOD, "Mobilität", DAILY]


def month_of(day):
    return day.isoformat()[:7]


def save_goal(data, fields, current):
    kind = fields["kind"]
    if kind not in ("goal", "plan", "reserve"):
        raise ValueError("Unbekannte Sparform.")
    key = fields.get("id") or uid()
    old = data["goals"].get(key, {})
    target = number(fields.get("target", 0), 0 if kind == "plan" else 1)
    account = fields.get("account", "")
    if account not in ("", "external") and (
        account not in data["accounts"] or data["accounts"][account]["role"] == "budget"
    ):
        raise ValueError("Bitte ein Zielkonto außerhalb des Haushaltsbudgets wählen.")
    match = label(fields.get("match", ""), 120, optional=True)
    if match and not normalize(match):
        raise ValueError("Bitte einen Suchbegriff mit Buchstaben oder Zahlen eingeben.")
    period = fields.get("period", "year")
    due = fields.get("due", "")
    if due:
        due = checked_date(due)
    if period not in PERIOD_MONTHS or (kind == "reserve" and not due):
        raise ValueError("Bitte Fälligkeit und Intervall angeben.")
    bill = fields.get("bill", "")
    if bill:
        if bill not in data["entries"] or kind != "reserve":
            raise ValueError("Unbekannte Rechnung.")
        if any(other["id"] != key and other["bill"] == bill for other in data["goals"].values()):
            raise ValueError("Für diese Rechnung gibt es schon eine Rücklage.")
    data["goals"][key] = dict(
        id=key,
        name=label(fields["name"]),
        kind=kind,
        period=period,
        target=target,
        art=fields.get("art") if fields.get("art") in ART else "target",
        account=account,
        opening=number(fields.get("opening", 0)),
        due=due,
        start=old.get("start", current.isoformat()),
        bill=bill,
        match=match,
        rate=number(fields.get("rate", 0), 1 if kind == "plan" else 0),
        day=number(fields.get("day", 1), 1, 31),
    )


def variable(row):
    return (
        row["household"]
        and row["cents"] < 0
        and not row.get("goal")
        and row["category"] != "Umbuchung"
        and row.get("status") != "confirmed"
    )


def bucket(row, keys):
    cat = row["category"]
    if cat in keys:
        return cat
    if cat in ("Lebensmittel", "Drogerie") and FOOD in keys:
        return FOOD
    return DAILY if DAILY in keys else "Sonstiges"


def suggest(rows, current, monthly_income=0):
    start = current.replace(day=1)
    totals = defaultdict(Counter)
    first = start
    for row in rows:
        if not row["cents"] or not row["household"] or row.get("goal") or row["category"] == "Umbuchung":
            continue
        first = min(first, date.fromisoformat(row["date"]))
        part = totals[row["date"][:7]]
        if row["cents"] > 0:
            continue
        if variable(row):
            part[bucket(row, DEFAULTS)] -= row["cents"]
        elif row["period"] in ("week", "month"):
            part["housing" if row["category"] == "Wohnen" else "fixed"] -= row["cents"]
    # A partial first month and the current month should not skew the estimate.
    months = [
        month_of(shift(start, "month", -n))
        for n in range(1, 13)
        if shift(start, "month", -n) >= first and month_of(shift(start, "month", -n)) in totals
    ]
    sample = months or sorted(totals, reverse=True)[:1]

    def typical(key):
        return round(median(totals[m][key] for m in sample)) if sample else 0

    values = {key: typical(key) for key in DEFAULTS}
    return dict(
        income=monthly_income,
        housing=typical("housing"),
        fixed=typical("fixed"),
        limits={k: ((v + 4999) // 5000) * 5000 for k, v in values.items()},
        medians=values,
        samples=len(months),
    )


def payments(data, rows):
    moves = list(data["movements"].values())
    for row in rows:
        if row.get("goal") and row["household"]:
            moves.append(
                dict(id=row["id"], goal=row["goal"], date=row["date"], cents=-row["cents"], booked=True)
            )
    return sorted(moves, key=lambda x: x["date"], reverse=True)


def goals_at(data, rows, moves, asof):
    goals = []
    m = month_of(asof)
    for stored in data["goals"].values():
        g = stored.copy()
        transactions = [x for x in moves if x["goal"] == g["id"] and x["date"] <= asof.isoformat()]
        funded = g["opening"] + sum(x["cents"] for x in transactions)
        paid = sum(x["cents"] for x in transactions if x["date"][:7] == m and x["cents"] > 0)
        if g["bill"]:
            for row in rows:
                if (
                    row.get("series") == g["bill"]
                    and g["start"] < row["date"] <= asof.isoformat()
                    and row["cents"] < 0
                ):
                    funded += row["cents"]
        rate = g["rate"]
        due = date.fromisoformat(g["due"]) if g["due"] else None
        if g["kind"] == "reserve":
            base = due
            n = 0
            while due < asof:
                n += 1
                due = shift(base, g["period"], n)
            g["next"] = due.isoformat()
        if due and not rate and g["kind"] != "plan":
            # Never include the due month as an available funding month.
            periods = max(1, distance(due, asof, "month"))
            rate = max(0, (g["target"] - funded + paid + periods - 1) // periods)
        if g["kind"] != "plan":
            rate = min(rate, max(0, g["target"] - funded + paid))
        g.update(saved=funded, paid=paid, monthly=rate, open=max(0, rate - paid))
        goals.append(g)
    return goals


def schedule(rows, series, start, end):
    by_id = {r["id"]: r for r in rows}
    out = []
    for group in series:
        if group["status"] != "confirmed":
            continue
        row = by_id[group["last"]]
        if not row["household"]:
            continue
        anchor = date.fromisoformat(by_id[group["id"]]["date"])
        period = group["period"]
        due = date.fromisoformat(group["due"])
        if "payDay" in group:
            # Use a month with 31 days so February never moves all later paydays.
            anchor = date(due.year, 1, group["payDay"])
        if "expected" in group:
            row = dict(row, cents=group["expected"])
        n = distance(due, anchor, period)
        if due < start:
            # One overdue obligation stays visible until reconciled.
            out.append((start, row, True))
            n = max(n + 1, distance(start, anchor, period))
            due = shift(anchor, period, n)
        while due <= end:
            if due >= start:
                out.append((due, row, False))
            n += 1
            due = shift(anchor, period, n)
    return sorted(out, key=lambda x: x[0])


def forecast(rows, series, goals, current, balance, plan):
    end = current + timedelta(days=365)
    calendar_days = defaultdict(Counter)
    events = []
    linked = {}
    releases = Counter()
    reserved = 0

    def event(day, amount, kind, name, overdue=False):
        if amount and day <= end:
            calendar_days[day][kind] += amount
            events.append(
                dict(date=day.isoformat(), cents=amount, kind=kind, name=name, overdue=overdue)
            )

    for when, row, late in schedule(rows, series, current, end):
        if row["cents"] > 0 and late:
            continue
        event(when, row["cents"], "income" if row["cents"] > 0 else "fixed", row["shop"], late)
        linked.setdefault(row["series"], when)

    for goal in goals:
        if goal["kind"] == "reserve" and goal["bill"] not in linked:
            first = date.fromisoformat(goal["next"])
            for i in range(14):
                event(shift(first, goal["period"], i), -goal["target"], "fixed", goal["name"])
        # Virtual allocations do not move cash off the current account.
        if not goal["account"]:
            held = max(0, goal["saved"] + goal["open"])
            reserved += held
            if goal["kind"] == "reserve":
                # When the bill is paid the corresponding cash is no longer earmarked.
                due = linked.get(goal["bill"], date.fromisoformat(goal["next"]))
                releases[due] += min(held, goal["target"])
            continue
        remaining = max(goal["target"] - goal["saved"], 0)
        for i in range(13):
            m = shift(current.replace(day=1), "month", i)
            when = max(current, m.replace(day=min(goal["day"], calendar.monthrange(m.year, m.month)[1])))
            rate = goal["monthly"] if i else goal["open"]
            if goal["kind"] == "reserve" and i and when >= date.fromisoformat(goal["next"]):
                rate = round(goal["target"] / PERIOD_MONTHS[goal["period"]])
            if goal["kind"] == "goal":
                rate = min(rate, remaining)
                remaining -= rate
            event(when, -rate, "saving", goal["name"])

    # Recent spending sets the near-term pace. Later months use the planned limits.
    last_week = current - timedelta(days=7)
    recent = [
        -r["cents"]
        for r in rows
        if variable(r) and last_week.isoformat() <= r["date"] < current.isoformat()
    ]
    monthly = sum(plan["limits"].values())
    pace = (
        round(sum(recent) / 7)
        if recent
        else round(monthly / calendar.monthrange(current.year, current.month)[1])
    )
    points = []
    available = balance
    for i in range(366):
        day = current + timedelta(days=i)
        flow = calendar_days[day]
        days = calendar.monthrange(day.year, day.month)[1]
        flow["variable"] = (
            -pace
            if month_of(day) == month_of(current)
            else (monthly * (day.day - 1) // days - monthly * day.day // days)
        )
        available += sum(flow.values())
        reserved -= releases[day]
        points.append(dict(date=day.isoformat(), balance=available, reserved=reserved, **flow))
    return dict(points=points, events=sorted(events, key=lambda x: x["date"]), pace=pace)


def report(data, rows, series, current, month):
    moves = payments(data, rows)
    goals = goals_at(data, rows, moves, current)
    earnings_view = earnings.summarize(data, rows, series, current)
    proposed = suggest(rows, current, earnings_view["monthly"])

    def plan_for(m):
        prior = max((key for key in data["budgets"] if key <= month_of(m)), default=None)
        return data["budgets"][prior] if prior else proposed

    plan = plan_for(month)
    actual = plan_for(current)
    earnings_view["budget"] = actual["income"]
    balance = sum(a["balance"] for a in data["accounts"].values() if a["role"] == "budget")
    projection = forecast(rows, series, goals, current, balance, actual)
    selected = month_of(month)
    spending = Counter()
    for row in rows:
        if variable(row):
            row["bucket"] = bucket(row, plan["limits"])
            if row["date"][:7] == selected:
                spending[row["bucket"]] -= row["cents"]
    stats = []
    for back in range(35, -1, -1):
        m = month_of(shift(month, "month", -back))
        incoming = Counter()
        for r in rows:
            if r["date"][:7] == m and r.get("incomeType"):
                incoming[r["incomeGroup"]] += earnings.base_amount(r)
                incoming["special"] += r.get("incomeExtra", 0)
                incoming["pending"] += r.get("incomeProposal", 0)
        income = incoming["regular"] + incoming["special"] + incoming["other"] + incoming["pending"]
        totals = Counter()
        for movement in moves:
            if movement["date"][:7] == m:
                totals[data["goals"][movement["goal"]]["kind"]] += movement["cents"]
        stats.append(
            dict(
                month=m,
                income=income,
                regular=incoming["regular"],
                special=incoming["special"],
                pending=incoming["pending"],
                other=incoming["other"],
                excluded=incoming["excluded"],
                total=totals["plan"] + totals["goal"],
                **totals,
            )
        )
    return dict(
        plan=plan,
        income=earnings_view,
        suggested=proposed,
        spending=spending,
        goals=goals,
        movements=moves,
        stats=stats,
        balance=balance,
        forecast=projection,
    )
