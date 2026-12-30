"""Budget, saving and cash flow views from one set of booked payments."""

import calendar
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from statistics import median

from calibration import allocate
from forecast_cache import Learning
import forecasting
import income as earnings
import remainders
from ledger import ART, checked_date, distance, label, number, shift, uid
from merchants import normalize
from savings import (
    automatic_rate, bill_debits, cover_rates, due_date, keep_shares, monthly_rate, payments, rate_day,
)

PERIOD_MONTHS = {"month": 1, "quarter": 3, "half": 6, "year": 12}
FOOD = "Lebensmittel & Drogerie"
DAILY = "Freizeit & Alltag"
DEFAULTS = [FOOD, "Mobilität", DAILY]
COST_KEYS = ("housing", "fixed")
HOUSING_CATEGORIES = {
    "wohnen",
    "wohnen nebenkosten",
    "wohnen und nebenkosten",
    "miete",
    "hausgeld",
    "nebenkosten",
    "energie",
    "strom",
    "gas",
    "heizung",
    "wasser",
}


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
        account not in data["accounts"] or data["accounts"][account]["role"] in ("budget", "loan")
    ):
        raise ValueError("Bitte ein Rücklagenkonto, Kinderkonto oder beobachtetes Konto wählen.")
    match = label(fields.get("match", ""), 120, optional=True)
    if match and not normalize(match):
        raise ValueError("Bitte einen Suchbegriff mit Buchstaben oder Zahlen eingeben.")
    period = fields.get("period", "year")
    due = fields.get("due", "")
    if due:
        due = checked_date(due)
    if period not in PERIOD_MONTHS or (kind == "reserve" and not due):
        raise ValueError("Bitte Fälligkeit und Intervall angeben.")
    rate = number(fields.get("rate", 0), 1 if kind == "plan" and account else 0)
    if kind == "goal" and not due and not rate:
        raise ValueError("Bitte eine Rate oder ein Zieldatum wählen.")
    share_from = ""
    if kind != "plan" and account in data["accounts"]:
        linked = old.get("account") == account and old.get("kind") in ("goal", "reserve")
        previous = old.get("shareFrom") if linked else None
        if fields.get("share", not linked or bool(previous)) is True:
            share_from = previous or current.isoformat()
    bill = fields.get("bill", "")
    if bill:
        if bill not in data["entries"] or kind != "reserve":
            raise ValueError("Unbekannte Rechnung.")
        if any(other["id"] != key and other["bill"] == bill for other in data["goals"].values()):
            raise ValueError("Für diese Rechnung gibt es schon eine Rücklage.")
    goal = dict(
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
        rate=rate,
        shareFrom=share_from,
        day=number(fields.get("day", 1), 1, 31),
    )
    keep_virtual(data, current)
    if old and not old["account"] and account:
        remainders.unlink_goal(data, key, current)
    if not account:
        goal["virtualFrom"] = old.get("virtualFrom", current.isoformat())
    keep_shares(data, current, old, goal)
    data["goals"][key] = goal


def household_expense(row):
    return (
        row["household"] and row["cents"] < 0 and not row.get("goal") and row["category"] != "Umbuchung"
    )


def expense_categories(data):
    return [k for k in data["categories"] if k not in ("Einkommen", "Umbuchung")]


def suggested_limits(assignments, costs=()):
    targets = (key for choice in assignments.values() for key in choice.values())
    return [k for k in dict.fromkeys([*DEFAULTS, *targets, *costs]) if k not in COST_KEYS]


def budget_targets(data):
    targets = set(COST_KEYS).union(suggested_limits(data.get("categoryAssignments", {})))
    for plan in data["budgets"].values():
        targets.update(plan["limits"])
    # A series assignment can outlive a removed custom limit.
    targets.update(row["costGroup"] for row in data["entries"].values() if row.get("costGroup"))
    return targets


def move_monthly_amount(data, view, source, target, monthly):
    """Move only the affected series, preserving custom amounts and plan boundaries."""
    if source == target or not monthly:
        return None
    month = view["budgetPeriod"]["month"]
    transfer = dict(month=month, source=source, target=target, monthly=monthly, amount=monthly)
    saved = working_plan(data, month, None)
    if saved is None:
        # The unsaved proposal already follows the series. Do not freeze it.
        return transfer

    plan = dict(saved, limits=saved["limits"].copy())
    debit = plan if source in COST_KEYS else plan["limits"]
    credit = plan if target in COST_KEYS else plan["limits"]
    amount = transfer["amount"] = min(monthly, debit.get(source, 0))
    if amount:
        debit[source] -= amount
        credit[target] = number(credit.get(target, 0) + amount)
        if len(plan["limits"]) > 60:
            raise ValueError("Für dieses Monatslimit ist kein Platz mehr. Bitte zuerst ein Limit entfernen.")
        data["budgets"][month] = plan
        data.setdefault("budgetSavings", {}).setdefault(month, saving_rates(view["goals"]))
    return transfer


def assign_category(data, fields, current):
    from ledger import overview

    category = fields["category"]
    if category not in expense_categories(data):
        raise ValueError("Bitte eine gültige Ausgabenkategorie wählen.")
    assignments = data.get("categoryAssignments", {})
    allowed = budget_targets(data)
    choice = {}
    for kind in ("single", "recurring"):
        target = fields[kind]
        if target == "":
            continue
        if not isinstance(target, str) or target not in allowed:
            raise ValueError("Bitte einen gültigen Budgetposten wählen.")
        choice[kind] = target
    default = default_cost(category)
    source = assignments.get(category, {}).get("recurring", default)
    target = choice.get("recurring", default)
    transfer = None
    if source != target:
        view = overview(data, current, budget_offset=fields.get("budgetOffset", 0))
        monthly = sum(
            group["monthly"]
            for group in view["series"]
            if group.get("monthlyKey") == source and group["costCategory"] == category and not group.get("costGroup")
        )
        transfer = move_monthly_amount(data, view, source, target, monthly)
    if choice:
        data.setdefault("categoryAssignments", {})[category] = choice
    else:
        assignments.pop(category, None)
    return transfer


def default_cost(category):
    return "housing" if normalize(category) in HOUSING_CATEGORIES else "fixed"


def default_bill(category, limits):
    if category in limits:
        return category
    if category in ("Lebensmittel", "Drogerie") and FOOD in limits:
        return FOOD
    if category in ("Freizeit", "Alltag") and DAILY in limits:
        return DAILY
    return default_cost(category)


def monthly_costs(rows, series, assignments):
    """Price each recurring expense once, using the same latest debit as the schedule."""
    recurring = {
        group["id"]: group
        for group in series
        if group["period"] in ("week", "month") and group["status"] in ("confirmed", "suggested")
    }
    latest = {}
    for row in rows:
        group = recurring.get(row.get("series"))
        if not group or not household_expense(row):
            continue
        # Price the series separately from the historical sample of individual purchases.
        row["monthlyCost"] = True
        # A matched debit can arrive without a category. Keep using the most
        # recent category in the series until a new one is assigned.
        if row["category"]:
            group.setdefault("costCategory", row["category"])
        # A proposal gets a new anchor after an import. Carry the choice with its
        # matching bookings without pinning the series or confirming it for forecasts.
        if row.get("costGroup"):
            group.setdefault("costGroup", row["costGroup"])
        if row["id"] == group["last"]:
            latest[group["id"]] = row
    totals = Counter()
    for series_id, row in latest.items():
        group = recurring[series_id]
        category = group.setdefault("costCategory", "")
        rule = assignments.get(category, {}).get("recurring")
        automatic = rule or default_cost(category)
        key = group.get("costGroup", automatic)
        amount = -row["cents"]
        monthly = round(amount * 52 / 12) if group["period"] == "week" else amount
        # Keep a monthly reference for saved plans and transfers. Period budgets
        # replace this share with the confirmed instalments due in that period.
        group.update(budgetKey=key, monthlyKey=key, automaticKey=automatic, monthly=monthly)
        if group["status"] == "confirmed" and not rule:
            group["automatic"] = True
        totals[key] += monthly
    for row in rows:
        if row.get("monthlyCost"):
            target = recurring[row["series"]]["budgetKey"]
        elif variable(row):
            target = assignments.get(row["category"], {}).get("single")
        else:
            continue
        if target in COST_KEYS:
            row["costKey"] = target
        elif target:
            row["assignedBucket"] = target
    return totals


def assign_cost(data, fields, current):
    from ledger import edit, overview

    choice = fields.get("assignment")
    # A custom limit named "variable" must never cancel the series.
    target = choice
    if choice not in ("auto", "variable", *COST_KEYS):
        target = choice.removeprefix("limit:") if isinstance(choice, str) else None
        if target == choice or target not in budget_targets(data):
            raise ValueError("Bitte einen gültigen Budgetposten wählen.")
    view = overview(data, current, budget_offset=fields.get("budgetOffset", 0))
    group = next((s for s in view["series"] if s["id"] == fields["id"] and "budgetKey" in s), None)
    if not group or group["last"] != fields.get("last"):
        raise ValueError("Die Zahlung hat sich geändert. Bitte die Aufschlüsselung neu öffnen.")
    transfer = None
    if choice != "variable":
        if choice == "auto":
            target = default_cost(group["costCategory"]) if group.get("automatic") else group["automaticKey"]
        transfer = move_monthly_amount(data, view, group["monthlyKey"], target, group["monthly"])
    for row in view["entries"]:
        if row.get("series") == group["id"]:
            data["entries"][row["id"]].pop("costGroup", None)
    if choice == "variable":
        edit(data, group["id"], dict(period=group["period"], status="ignored"))
    elif choice != "auto":
        data["entries"][group["id"]]["costGroup"] = target
    return transfer


def variable(row):
    """Unscheduled spending used for medians and the recent daily pace."""
    return (
        household_expense(row)
        and row.get("status") != "confirmed"
        and not row.get("monthlyCost")
        and not row.get("costKey")
    )


def bucket_choices(category):
    """First matching limit wins, including in an unsaved draft."""
    if category in ("Lebensmittel", "Drogerie"):
        return (category, FOOD, DAILY, "Sonstiges")
    return (category, DAILY, "Sonstiges")


def bucket(row, keys):
    if "assignedBucket" in row:
        return row["assignedBucket"]
    return next((k for k in bucket_choices(row["category"]) if k in keys), "Sonstiges")


def plan_source(data, month):
    return max((key for key in data["budgets"] if key <= month), default=None)


def working_plan(data, month, fallback):
    """Carry the previous working month's base amounts forward only as a draft.

    Across a gap, the last saved base is also the previous month's draft.
    Historical comparisons use only the explicit plan for the requested month.
    """
    source = plan_source(data, month)
    plan = data["budgets"].get(source, fallback)
    defaults = data.get("budgetDefaults", {}).get(source)
    if source == month or not defaults:
        return plan
    # Use current rates when available. Calendar-based savings calculations
    # without a proposal can use the regular amounts captured at submission.
    regular = fallback["regularLimits"] if fallback is not None else defaults
    limits = {key: regular.get(key, value) if key in defaults else value for key, value in plan["limits"].items()}
    return dict(plan, limits=limits)


@dataclass(frozen=True)
class SavingsWindow:
    start: date
    end: date
    room: int | None

    def payment_day(self, goal):
        # Even a long salary period has only one monthly savings instalment.
        day = rate_day(goal, self.start)
        if day < self.start:
            day = rate_day(goal, shift(self.start, "month"))
        return min(day, self.end)

    def rate(self, goal, saved):
        # Reserve deadlines are specific payment dates. For a savings target
        # count the remaining monthly cycles from the start of this one.
        day = self.payment_day(goal) if goal["kind"] == "reserve" else self.start
        return monthly_rate(goal, saved, day)


def virtual_payments(data, rows, moves, current, savings_window, extras=None):
    """Allocate virtual rates once per budget cycle, including missed cycles."""
    goals = data["goals"]
    starts = {k: g.get("virtualFrom", g["start"]) for k, g in goals.items() if not g["account"]}
    history = data.get("virtualHistory", {})
    if not starts and not history and not extras:
        return [], {}

    bonuses = [move for group in (extras or {}).values() for move in group]
    first = min([current.isoformat(), *starts.values(), *(m["date"] for m in bonuses)])
    windows = [savings_window(0)]
    while windows[-1].start.isoformat() > first:
        earlier = savings_window(-len(windows))
        if earlier.start >= windows[-1].start:
            break
        windows.append(earlier)
    windows.reverse()
    boundaries = [window.start.isoformat() for window in windows]

    def slot(day):
        index = bisect_right(boundaries, day) - 1
        return boundaries[index] if index >= 0 else day[:7] + "-01"

    extra_by_period = defaultdict(list)
    for move in bonuses:
        extra_by_period[slot(move["date"])].append(move)
    activity, deposits, later = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)

    def record(key, day, cents):
        month = slot(day)
        activity[month][key] += cents
        if cents > 0:
            deposits[month][key] += cents
        elif key in starts and day >= starts[key]:
            # A withdrawal after this month's allocation only affects the next rate.
            when = date.fromisoformat(day)
            window = windows[bisect_right(boundaries, day) - 1]
            if when >= window.payment_day(goals[key]):
                later[month][key] += cents

    today = current.isoformat()
    for move in moves:
        if move["date"] <= today:
            record(move["goal"], move["date"], move["cents"])
    for key, day, cents in bill_debits(goals.values(), rows, current):
        record(key, day, cents)

    result = []
    # Preserve closed months after a change of rate or account. A later matched
    # booking replaces that part of the virtual amount instead of adding to it.
    for key, past in history.items():
        for day, rate in past.items():
            if day <= today:
                amount = rate - deposits[slot(day)][key]
                if amount > 0:
                    result.append(dict(goal=key, date=day, cents=amount, virtual=True))
                    activity[slot(day)][key] += amount
    if not starts and not extras:
        return result, {}

    saved = Counter({k: g["opening"] for k, g in goals.items()})
    for key, amounts in activity.items():
        if key < boundaries[0]:
            saved.update(amounts)
    for window in windows:
        month = window.start.isoformat()
        saved.update(activity[month])
        paid = deposits[month]
        room = window.room
        unpaid = {"goal": {}, "reserve": {}}
        terms = {}
        for key, g in goals.items():
            if g["start"] > window.end.isoformat():
                continue
            day = window.payment_day(g)
            if key not in starts or starts[key] > window.end.isoformat():
                if room is not None:
                    rate = window.rate(g, saved[key] - paid[key])
                    room -= max(rate, paid[key])
                continue
            if room is not None:
                room -= paid[key]
            day = max(day, date.fromisoformat(starts[key]))
            rate = window.rate(g, saved[key] - paid[key] - later[month][key])
            terms[key] = dict(monthly=rate, virtualDate=day.isoformat(), virtualPending=0, rateStart=month)
            group = "reserve" if g["kind"] == "reserve" else "goal"
            unpaid[group][key] = max(0, rate - paid[key])
        # A later rate day must not give an earlier reserve priority over a goal.
        for key, amount in cover_rates(room, unpaid).items():
            day = terms[key]["virtualDate"]
            if day > today:
                terms[key]["virtualPending"] = amount
            elif amount:
                result.append(dict(goal=key, date=day, cents=amount, virtual=True))
                saved[key] += amount
        # A surplus is in addition to the monthly payment. Keep the two
        # separate so a bonus never funds an ordinary rate a second time.
        for move in extra_by_period[month]:
            key = move["goal"]
            goal = goals[key]
            amount = move["cents"]
            if goal["kind"] != "plan":
                pending = terms.get(key, {}).get("virtualPending", 0)
                amount = min(amount, goal["target"] - saved[key] - pending)
            if amount > 0:
                result.append(dict(move, cents=amount))
                saved[key] += amount
    return result, terms


def keep_virtual(data, current):
    """Freeze completed instalments before editing, leaving the active cycle live."""
    if not any(not g["account"] and g.get("virtualFrom", g["start"]) < current.isoformat()
               for g in data["goals"].values()):
        return
    from ledger import overview

    view = overview(data, current)
    first = view["savingsStart"]
    paid = Counter()
    for move in view["movements"]:
        if move["date"] < first and move["cents"] > 0 and not move.get("virtual"):
            paid[move["goal"], move["date"][:7]] += move["cents"]
    for move in view["movements"]:
        key, day = move["goal"], move["date"]
        if move.get("virtual") and not move.get("remainder") and day < first:
            past = data.setdefault("virtualHistory", {}).setdefault(key, {})
            past.setdefault(day, move["cents"] + paid[key, day[:7]])
    for goal in data["goals"].values():
        if not goal["account"] and goal.get("virtualFrom", goal["start"]) < first:
            goal["virtualFrom"] = first


def suggest(rows, series, current, monthly_income, assignments, paydays=()):
    costs = monthly_costs(rows, series, assignments)
    limits = suggested_limits(assignments, costs)
    start = current.replace(day=1)
    totals = defaultdict(Counter)
    first = start
    for row in rows:
        if not row["cents"] or not row["household"] or row.get("goal") or row["category"] == "Umbuchung":
            continue
        first = min(first, date.fromisoformat(row["date"]))
        if paydays:
            i = bisect_right(paydays, row["date"])
            if not i:
                continue
            part = totals[paydays[i - 1]]
        else:
            part = totals[row["date"][:7]]
        if variable(row):
            part[bucket(row, limits)] -= row["cents"]
    # A partial first month and the current month should not skew the estimate.
    if paydays:
        # A gap in imported salary history is not one long budget month.
        months = [
            a
            for a, b in zip(paydays, paydays[1:])
            if distance(date.fromisoformat(b), date.fromisoformat(a), "month") == 1
        ][-12:]
    else:
        months = [
            month_of(shift(start, "month", -n))
            for n in range(1, 13)
            if shift(start, "month", -n) >= first and month_of(shift(start, "month", -n)) in totals
        ]
    sample = months or sorted(totals, reverse=True)[:1]

    def typical(key):
        return round(median(totals[m][key] for m in sample)) if sample else 0

    values = {key: typical(key) for key in limits}
    return dict(
        income=monthly_income,
        housing=costs["housing"],
        fixed=costs["fixed"],
        limits={k: ((v + 4999) // 5000) * 5000 + costs[k] for k, v in values.items()},
        regularLimits={k: costs[k] for k in limits if costs[k]},
        medians=values,
        samples=len(months),
        salaryPeriods=bool(paydays),
    )


def goals_at(data, rows, moves, asof, terms):
    goals = []
    bills = Counter()
    for key, _, cents in bill_debits(data["goals"].values(), rows, asof):
        bills[key] += cents
    for stored in data["goals"].values():
        g = stored.copy()
        transactions = [x for x in moves if x["goal"] == g["id"] and x["date"] <= asof.isoformat()]
        funded = g["opening"] + bills[g["id"]] + sum(x["cents"] for x in transactions)
        first = terms.get(g["id"], {}).get("rateStart", asof.replace(day=1).isoformat())
        rate_start = date.fromisoformat(first)
        paid = sum(x["cents"] for x in transactions if x["date"] >= first and x["cents"] > 0)
        if g["account"]:
            rate = monthly_rate(g, funded - paid, asof)
        else:
            g.update(terms.get(g["id"], dict(monthly=0, virtualPending=0)))
            rate = g["monthly"]
        due = due_date(g, asof)
        if g["kind"] == "reserve":
            g["next"] = due.isoformat()
        if g["kind"] != "plan":
            # Only virtual instalments are automatic before the end of the month.
            remaining = max(0, g["target"] - funded - g.get("virtualPending", 0))
            g["nextRate"] = min(g["rate"], remaining)
            if due and not g["rate"] and distance(due, rate_start, "month") > 1:
                g["nextRate"] = automatic_rate(remaining, due, shift(rate_start, "month"))
        bonus = sum(x["cents"] for x in transactions if x.get("remainder") and x["date"] >= first)
        g.update(saved=funded, paid=paid, monthly=rate, open=max(0, rate - (paid - bonus)))
        goals.append(g)
    return goals


PAYDAY_MODES = ("auto", "next", "month")


def salary_series(row):
    if (
        row.get("incomeType") == "salary"
        and row.get("period") in ("month", "week")
        and row.get("status") in ("confirmed", "suggested")
    ):
        return row["series"]


def set_payday(data, choice, current):
    from ledger import classified

    if choice not in PAYDAY_MODES:
        rows, _ = classified(data, current)
        if not any(r["id"] == choice and salary_series(r) == choice for r in rows):
            raise ValueError("Bitte eine aktuelle Gehaltsserie auswählen.")
    data["paydayChoice"] = choice


def payday_choice(data, rows):
    choice = data.get("paydayChoice", "auto")
    if choice in PAYDAY_MODES:
        return choice
    # A suggested series gets a new ID with each import. Follow the selected
    # booking into its current series without confirming it for other forecasts.
    row = next((r for r in rows if r["id"] == choice), None)
    return (salary_series(row) if row else None) or "missing"


def schedule(rows, series, start, end, *, estimates=None):
    """Return cash date, payment and original due date for overdue payments."""
    by_id = {r["id"]: r for r in rows}
    out = []
    for group in series:
        row = by_id[group["last"]]
        if not row["household"] or group.get("ended"):
            continue
        if group["status"] != "confirmed":
            if not estimates or group["status"] != "suggested":
                continue
            # The calendar month includes all detected regular credits.
            if (
                estimates != "month"
                and row["cents"] > 0
                and row.get("incomeType") != "child"
                and not salary_series(row)
            ):
                continue
        anchor = date.fromisoformat(by_id[group["id"]]["date"])
        period = group["period"]
        due = date.fromisoformat(group["due"])
        last_day = min(end, date.fromisoformat(group["endDate"])) if group.get("endDate") else end
        if start > last_day or due > last_day:
            continue
        if "payDay" in group:
            # Use a month with 31 days so February never moves all later paydays.
            anchor = date(due.year, 1, group["payDay"])
        if "expected" in group:
            row = dict(row, cents=group["expected"])

        def occurrence(index):
            day = shift(anchor, period, index)
            return earnings.previous_friday(day) if group.get("earlyWeekend") else day

        n = distance(due, anchor, period)
        if due < start:
            # One overdue obligation stays visible until reconciled.
            out.append((start, row, due))
            n = max(n + 1, distance(start, anchor, period))
            due = occurrence(n)
        while due <= last_day:
            if due >= start:
                out.append((due, row, None))
            n += 1
            due = occurrence(n)
    return sorted(out, key=lambda x: x[0])


def automatic_rates(series, limits):
    """Map confirmed, unassigned series to limits that exist in this budget."""
    rates = {}
    for group in series:
        if not group.get("automatic") or group.get("costGroup"):
            continue
        key = default_bill(group["costCategory"], limits)
        if key not in COST_KEYS:
            rates[group["id"]] = key
    return rates


def included_rates(plan, series, rates):
    """Credit only the part already budgeted in the old fixed cost positions."""
    included, other = Counter(), Counter()
    for group in series:
        source = group.get("monthlyKey")
        if source in COST_KEYS:
            amounts = included if group["id"] in rates else other
            amounts[source] += group["monthly"]
    return {k: min(included[k], max(0, plan[k] - other[k])) for k in COST_KEYS}


def regular_rates(series, rates, end):
    """Monthly shares already in the base, excluding automatic additions to limits."""
    amounts = Counter()
    for group in series:
        if "firstBill" in group and group["firstBill"] <= end and group["id"] not in rates:
            amounts[group["monthlyKey"]] += group["monthly"]
    return amounts


def period_bills(data, rows, series, current, end):
    """Collect actual and open instalments by their budget due date."""
    linked = {g["bill"] for g in data["goals"].values() if g["bill"]}
    for group in series:
        if group["id"] in linked:
            group.pop("automatic", None)
    groups = {
        s["id"]: s
        for s in series
        if s["status"] == "confirmed"
        and (s["period"] in ("quarter", "half", "year") or "monthlyKey" in s)
        and s["id"] not in linked
    }
    bills = []
    if not groups:
        return bills
    anchors = {r["id"]: r for r in rows if r["id"] in groups}
    today = current.isoformat()
    for row in rows:
        if row.get("series") not in groups or not household_expense(row):
            continue
        anchor = anchors[row["series"]]
        # A newly imported debit can match the series before it has a category.
        group = groups[row["series"]]
        category = group.get("costCategory", row["category"] or anchor["category"])
        rule = data.get("categoryAssignments", {}).get(category, {})
        row["billCategory"] = category
        target = group.get("costGroup") or anchor.get("costGroup") or rule.get("recurring")
        if target:
            row["billTarget"] = target
        if row["date"] <= today:
            day = row["date"]
            if day > anchor["date"]:
                # Matching a late debit must not move its plan across a payday.
                base = date.fromisoformat(anchor["date"])
                index = distance(date.fromisoformat(day), base, group["period"])
                day = min(day, shift(base, group["period"], index).isoformat())
            if group.get("monthlyKey"):
                group["firstBill"] = min(day, group.get("firstBill", day))
            bills.append((day, row, True, False))
    for when, row, overdue_since in schedule(rows, groups.values(), current, end):
        if "billCategory" in row:
            bills.append(((overdue_since or when).isoformat(), row, False, bool(overdue_since)))
    return bills


def bill_assignment(row, limits, rates):
    target = row.get("billTarget") or default_bill(row["billCategory"], limits)
    return target, not row.get("monthlyCost") or row["series"] in rates


def assign_bills(rows, series, limits, rates):
    """Prefer a matching category limit. Unmatched series retain their fixed cost group."""
    for group in series:
        if group.get("automatic"):
            group["automaticKey"] = default_bill(group["costCategory"], limits)
            group["budgetKey"] = rates.get(group["id"], group["monthlyKey"])
            group["periodCost"] = group["id"] in rates
    for row in rows:
        if "billCategory" not in row:
            continue
        target, row["periodCost"] = bill_assignment(row, limits, rates)
        if target in COST_KEYS:
            row["costKey"] = target
            row.pop("assignedBucket", None)
        else:
            row["assignedBucket"] = target
            row.pop("costKey", None)


def period_costs(bills, period, limits, rates):
    end = period["end"] or period["through"]
    items = []
    for day, row, booked, late in bills:
        if period["start"] <= day <= end:
            target, extra = bill_assignment(row, limits, rates)
            shown = row["date"] if booked and row["date"] <= end else day
            item = dict(date=shown, entry=row["id"], key=target, amount=-row["cents"], booked=booked, overdue=late)
            if not extra:
                item["inBase"] = True
            items.append(item)
    items.sort(key=lambda item: item["date"])
    return items


def cap_costs(data, period, items, short):
    # Keep full amounts for the schedule and actual debits. A user can plan
    # less than the bills due, without carrying a negative base into next month.
    period_key = period["start"] if period["prorated"] else period["month"]
    remaining = data.get("budgetBillCaps", {}).get(period_key, {}).copy()
    for item in items:
        key = item["key"]
        amount = item["amount"]
        if item.get("inBase") and key in short:
            amount = min(short[key], amount)
            short[key] -= amount
        if key in remaining:
            amount = min(remaining[key], amount)
            remaining[key] -= amount
        if amount != item["amount"] or key in remaining:
            item["planned"] = amount


def planned_bill(item):
    return item.get("planned", item["amount"])


def fixed_base(plan, included):
    return {key: plan[key] - included[key] for key in COST_KEYS}


def virtual_reservations(goals, current, end, bills, events, savings_window):
    """Track changes to spendable cash separately from actual account flows."""
    virtual = {g["id"]: g for g in goals if not g["account"]}
    held = {k: max(0, g["saved"] + g["virtualPending"]) for k, g in virtual.items()}
    opening = sum(held.values())
    releases = Counter()
    allocations = []
    if not virtual:
        return opening, releases, allocations
    scheduled = [item for items in bills.values() for item in items]
    offset = 0
    while True:
        window = savings_window(offset)
        if window.start > end:
            break
        charges = [item for item in scheduled if window.start <= item[0] <= window.end]
        if offset:
            # The opening earmark already includes this period's allocation.
            unpaid = {"goal": {}, "reserve": {}}
            for key, g in virtual.items():
                day = window.payment_day(g)
                before = sum(amount for when, k, amount in charges if k == key and when < day)
                group = "reserve" if g["kind"] == "reserve" else "goal"
                unpaid[group][key] = window.rate(g, max(0, held[key] - before))
            room = window.room
            if room is not None:
                room += sum(e["cents"] for e in events if e["kind"] == "saving"
                            and window.start.isoformat() <= e["date"] <= window.end.isoformat())
            for key, amount in cover_rates(room, unpaid).items():
                day = window.payment_day(virtual[key])
                if amount and day <= end:
                    charges.append((day, key, -amount))
                    allocations.append(dict(date=day.isoformat(), goal=key, amount=amount))
        for day, key, amount in sorted(charges):
            release = min(held[key], amount)
            held[key] -= release
            releases[day] += release
        offset += 1
    return opening, releases, allocations


def planned_payments(data, rows, series, goals, current, end, savings_window, *, estimates=None):
    """Scheduled cash flows before any estimate of discretionary spending."""
    calendar_days = defaultdict(Counter)
    events = []
    linked = defaultdict(list)
    bills = defaultdict(list)
    salaries = Counter()

    def event(day, amount, kind, name, overdue=False, **details):
        if amount and day <= end:
            calendar_days[day][kind] += amount
            events.append(
                dict(date=day.isoformat(), cents=amount, kind=kind, name=name, overdue=overdue, **details)
            )

    if data.get("debts"):
        from wealth import summary
        for debt in summary(data, rows, current):
            if debt["kind"] == "card" and debt["remaining"] > 0:
                when = rate_day(debt, current)
                if when < current:
                    when = rate_day(debt, shift(current, "month"))
                event(when, -debt["remaining"], "fixed", debt["name"], account=debt["account"], card=debt["id"])

    for when, row, overdue_since in schedule(rows, series, current, end, estimates=estimates):
        if row["cents"] > 0 and overdue_since:
            continue
        details = {}
        if estimates:
            details = dict(suggested=row["status"] == "suggested", incomeType=row.get("incomeType"))
        if overdue_since:
            details["overdueSince"] = overdue_since.isoformat()
        kind = "income" if row["cents"] > 0 else "fixed"
        if "billCategory" in row:
            details["periodCost"] = True
        if row.get("assignedBucket") and (row.get("monthlyCost") or row.get("periodCost")):
            kind = "recurring"
            details["bucket"] = row["assignedBucket"]
        event(when, row["cents"], kind, row["shop"], bool(overdue_since),
              account=row["account"], series=row["series"], **details)
        if row.get("forNextMonth"):
            salaries[when] += row["cents"]
        linked[row["series"]].append((when, -row["cents"]))

    sources = {}
    for row in rows:
        if row["household"] and row["cents"] < 0:
            sources[row["id"]] = row["account"]
            if row.get("goal"):
                sources.setdefault(row["goal"], row["account"])
    for goal in goals:
        if goal["kind"] == "reserve":
            charges = linked.get(goal["bill"], [])
            # A reserve must not recreate payments of a stopped contract.
            if not charges and not data["series"].get(goal["bill"], {}).get("endDate"):
                first = date.fromisoformat(goal["next"])
                charges = [(shift(first, goal["period"], i), goal["target"]) for i in range(14)]
                for when, amount in charges:
                    event(when, -amount, "fixed", goal["name"], account=sources.get(goal["id"]))
            if not goal["account"]:
                for when, amount in charges:
                    if when <= end and amount > 0:
                        bills[month_of(when)].append((when, goal["id"], amount))
        if not goal["account"]:
            continue
        remaining = max(goal["target"] - goal["saved"], 0)
        due = due_date(goal, current)
        for i in range(13):
            m = shift(current.replace(day=1), "month", i)
            when = max(current, rate_day(goal, m))
            rate = goal["monthly"] if i else goal["open"]
            if goal["kind"] == "reserve" and i and when >= due:
                rate = round(goal["target"] / PERIOD_MONTHS[goal["period"]])
            elif goal["kind"] != "plan":
                if i and due and not goal["rate"]:
                    # The forecast assumes the current outstanding amount is paid.
                    rate = automatic_rate(remaining, due, m)
                rate = min(rate, remaining)
                remaining -= rate
            event(when, -rate, "saving", goal["name"], goal=goal["id"], account=sources.get(goal["id"]))

    reserved, releases, allocations = virtual_reservations(goals, current, end, bills, events, savings_window)
    events.sort(key=lambda x: x["date"])
    return calendar_days, events, reserved, releases, salaries, allocations


def forecast(data, rows, series, goals, current, balance, plan, salary_held, payday, savings_window, proposed,
             salary_sources, dates, learning):
    end = current + timedelta(days=365)
    # Include the whole last month when splitting a limit between scheduled
    # debits and daily estimates, even if the chart ends part-way through it.
    month_end = shift(end.replace(day=1), "month", 2) - timedelta(days=1)
    calendar_days, events, reserved, releases, salaries, allocations = planned_payments(
        data, rows, series, goals, current, month_end, savings_window
    )
    scheduled = Counter()
    # The estimate starts with monthly limits. Remove their monthly share,
    # independently of how many instalments the cash calendar contains.
    for group in series:
        key = group.get("monthlyKey")
        if key and key not in COST_KEYS and group["status"] == "confirmed":
            scheduled[key] += group["monthly"]

    paydays = None
    if dates:
        future = future_paydays(rows, salary_sources, current, month_end)
        paydays = ([date.fromisoformat(d) for d in dates if d < current.isoformat()],
                   [date.fromisoformat(d) for d in dates[-1:] + future if d >= current.isoformat()])
    history = forecasting.sample(rows, current, variable, paydays, learning=learning)
    forecasting.measured_bands(history, data, current)
    estimates = {}

    def discretionary(day):
        month = month_of(day)
        budget = plan if month == month_of(current) else working_plan(data, month, proposed)
        # A suggestion is itself based on raw bookings. Blending it back in
        # could reintroduce a one-off expense before the first plan is saved.
        limits = {} if budget is proposed else budget["limits"]
        estimates[month] = forecasting.estimate(history, limits, scheduled, day.replace(day=1), bucket)
        daily = estimates[month].pop("daily")
        return iter(daily[day.day - 1:])

    daily = discretionary(current)
    monthly = estimates[month_of(current)]["total"]
    pace = round(monthly / calendar.monthrange(current.year, current.month)[1])
    spent = width = 0
    points = []
    available = balance
    # A booked salary already funds the active spending period. Only later
    # horizons can include pay earmarked for a subsequent period. Calendar
    # mode includes every salary in the month it arrives.
    if payday:
        salary_held = 0
    opening_reserved = reserved + salary_held
    for i in range(366):
        day = current + timedelta(days=i)
        # Salary stays in the account. Only the earmark expires on the first.
        if i and day.day == 1:
            salary_held = 0
            daily = discretionary(day)
        if not payday or (payday["source"] and i >= payday["days"]):
            salary_held += salaries[day]
        flow = calendar_days[day]
        flow["variable"] = -next(daily)
        available += sum(flow.values())
        spent -= flow["variable"]
        width = forecasting.spread(history, i + 1, spent, width, -flow["variable"])
        reserved -= releases[day]
        points.append(
            dict(
                date=day.isoformat(),
                balance=available,
                frugal=available + width,
                highSpending=available - width,
                reserved=reserved + salary_held,
                salaryHeld=salary_held,
                **flow,
            )
        )
    return dict(
        points=points,
        events=events,
        pace=pace,
        model=forecasting.describe(history, estimates),
        openingReserved=opening_reserved,
        # Virtual savings change the earmark only. Keep them out of cash events.
        virtualRates=[item for item in allocations if item["date"] <= end.isoformat()],
    )


def salary_cycle(rows, sources, choice, current):
    """Use actual booking dates for the start, even when payday moves."""
    salaries = [s for s in sources if s["kind"] == "salary" and s["period"] in ("month", "week")]
    if choice == "auto":
        # A shifted payday must not break a tie between equal monthly amounts.
        salaries.sort(key=lambda s: (-s["monthly"], s["name"].casefold(), s["account"]))
        salaries = salaries[:1]
    elif choice == "next":
        salaries.sort(key=lambda s: s["due"])
    else:
        salaries = [s for s in salaries if s["id"] == choice]
    if not salaries:
        return [], []
    # In "next" mode the previous and upcoming pay can come from different employers.
    eligible = {s["id"] for s in salaries}
    today = current.isoformat()
    dates = sorted({r["date"] for r in rows if r.get("series") in eligible and r["date"] <= today})
    return salaries, dates


def payday_dates(current, salaries, dates, choice):
    if choice == "month":
        first = current.replace(day=1)
        start = first.isoformat()
        due = shift(first, "month")
        source = None
    elif dates:
        start = dates[-1]
        due = date.fromisoformat(salaries[0]["due"])
        source = salaries[0]["id"]
    else:
        return None
    return dict(source=source, start=start, date=due.isoformat(), days=(due - current).days)


def until_payday(data, rows, series, goals, current, balance, result, savings_window):
    """Spendable cash up to, but excluding, the next cycle's first day."""
    # Never assume a missing salary has arrived or roll straight into another cycle.
    if not result or result["days"] <= 0:
        return result
    days = result["days"]
    due = date.fromisoformat(result["date"])
    flows, events, reserved, releases, _, _ = planned_payments(
        data, rows, series, goals, current, due - timedelta(days=1), savings_window,
        estimates="salary" if result["source"] else "month",
    )
    # An already booked salary funds this cycle even before the calendar month changes.
    # Protect the same minimum at every point, including before later credits.
    # It is neither a bank debit nor a saving instalment.
    opening_cash = balance - reserved - data.get("safetyBuffer", 0)
    cash = opening_cash
    lowest = daily = cash
    low_day = current
    cash_days = []
    for n in range(1, days + 1):
        day = current + timedelta(days=n - 1)
        cash += sum(flows[day].values()) + releases[day]
        cash_days.append(cash)
        if cash < lowest:
            lowest, low_day = cash, day
        # A constant daily amount must fit every prefix, including before child benefit.
        daily = min(daily, cash // n)
    return dict(
        **result,
        events=events,
        reserved=reserved - sum(v for day, v in releases.items() if day < due),
        total=cash,
        cashDays=cash_days,
        openingCash=opening_cash,
        available=max(0, lowest),
        daily=max(0, daily),
        shortfall=max(0, -lowest),
        lowDate=low_day.isoformat(),
    )


def future_paydays(rows, salaries, current, until):
    events = schedule(rows, salaries, current, until, estimates="salary")
    return sorted({day.isoformat() for day, _, _ in events})


def budget_period(rows, current, month, offset, payday, salaries, dates, monthly, *, future=None):
    """Navigate actual pay periods independently of calendar reports."""
    start = end = None
    first = date.fromisoformat(dates[-1]).replace(day=1) if dates else current.replace(day=1)
    following = monthly and salaries[0]["forNextMonth"]
    active_month = shift(first, "month") if following else first
    if offset is None:
        offset = 0 if month_of(month) == month_of(current) else distance(month, active_month, "month")
    plan_month = shift(active_month, "month", offset)
    if dates:
        if not offset:
            start = payday["start"]
            end = payday["date"] if payday["days"] > 0 else None
        elif offset > 0 and payday["days"] > 0:
            # Use the same calendar, including weekend shifts, as the cash projection.
            if future is None:
                future = future_paydays(rows, salaries, current, shift(current, "month", offset + 2))
            if len(future) > offset:
                start, end = future[offset - 1], future[offset]
        elif offset < 0 and monthly:
            by_month = {day[:7]: day for day in dates}
            start = by_month.get(month_of(shift(first, "month", offset)))
            end = by_month.get(month_of(shift(first, "month", offset + 1)))
        elif -len(dates) < offset < 0:
            # There can be several pay periods in one calendar month.
            start, end = dates[offset - 1], dates[offset]
        elif offset < 0:
            earliest = date.fromisoformat(dates[0]).replace(day=1)
            plan_month = shift(earliest, "month", len(dates) + offset - 1)
    salary = bool(start and (end or not offset))
    if salary:
        plan_month = date.fromisoformat(start).replace(day=1)
        if following:
            plan_month = shift(plan_month, "month")
    else:
        start = plan_month.isoformat()
        end = shift(plan_month, "month").isoformat()
    last = (date.fromisoformat(end) - timedelta(days=1)).isoformat() if end else None
    return dict(
        month=month_of(plan_month),
        offset=offset,
        start=start,
        through=min(last or current.isoformat(), current.isoformat()),
        end=last,
        salary=salary,
        prorated=salary and not monthly,
    )


def month_parts(period):
    """Calendar month and inclusive day boundaries for a short pay period."""
    start = date.fromisoformat(period["start"])
    end = date.fromisoformat(period["end"] or period["through"])
    while start <= end:
        following = shift(start.replace(day=1), "month")
        last = min(end, following - timedelta(days=1))
        yield month_of(start), start.day - 1, last.day, (following - timedelta(days=1)).day
        start = following


def prorate(amounts, period):
    # Subtract cumulative cent amounts at each boundary. Adjacent periods
    # then add up to the exact monthly limit, even across a plan change.
    limits = Counter()
    for month, before, last, days in month_parts(period):
        for key, amount in amounts(month).items():
            limits[key] += amount * last // days - amount * before // days
    return dict(limits)


@dataclass
class PeriodBudget:
    limits: dict
    fixed: dict
    costs: list
    rates: dict
    included: dict
    regular: dict
    base: dict
    bill_total: int


def period_budget(data, plan, proposed, period, series, bills):
    """Split saved monthly amounts before prorating. Add each due payment in full."""
    months = {period["month"]: plan}
    if period["prorated"]:
        months = {m: working_plan(data, m, proposed) for m, *_ in month_parts(period)}
    keys = {key for budget in months.values() for key in budget["limits"]}
    rates = automatic_rates(series, keys)
    costs = period_costs(bills, period, keys, rates)
    regular = regular_rates(series, rates, period["end"] or period["through"])
    due = Counter()
    for item in costs:
        if item.get("inBase"):
            due[item["key"]] += item["amount"]

    def split(budget, included):
        base = fixed_base(budget, included) | budget["limits"]
        short = {}
        for key, monthly in regular.items():
            amount = base.get(key, 0)
            if amount < monthly:
                # Older plans may deliberately fund only part of a series,
                # including a saved zero. Preserve that limit on the payments.
                short[key] = amount
                monthly = min(amount, due[key])
            if key in base:
                base[key] -= monthly
        return base, short

    included = included_rates(plan, series, rates)
    base, short = split(plan, included)
    cap_costs(data, period, costs, short)
    monthly_total = sum(plan["limits"].values()) + sum(plan[key] for key in COST_KEYS)
    bill_total = sum(base.values()) + sum(map(planned_bill, costs)) - monthly_total
    amounts = base.copy()
    if period["prorated"]:
        def monthly_base(month):
            budget = months[month]
            return split(budget, included_rates(budget, series, rates))[0]

        amounts = prorate(monthly_base, period)
    for item in costs:
        key = item["key"]
        amounts[key] = amounts.get(key, 0) + planned_bill(item)
    fixed = {key: amounts.pop(key) for key in COST_KEYS}
    return PeriodBudget(amounts, fixed, costs, rates, included, regular, base, bill_total)


def saving_rates(goals):
    amounts = Counter()
    for goal in goals:
        amounts[goal["kind"]] += goal["monthly"]
    return dict(amounts)


def budget_opening(data, start, current):
    """Household balance before all bookings on the start date, including salary."""
    today = current.isoformat()
    if start > today:
        return None
    previous = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
    observed = data.get("forecastHistory", {}).get(previous, {}).get("balances", {})
    balances, through = {}, {}
    for key, account in data["accounts"].items():
        if account["role"] != "budget":
            continue
        day = account.get("asof")
        if day == previous:
            balances[key] = account["balance"]
        elif key in observed:
            balances[key] = observed[key]
        elif day and start <= day <= today:
            through[key] = day
            balances[key] = account["balance"] - sum(
                amount for when, amount in account.get("balanceChanges", {}).items() if start <= when <= day
            )
        else:
            # A partial household balance could hide an overdraft.
            return None
    if not balances:
        return None
    if through:
        # Use the original bank movements, including transfers and card settlements.
        # Purchase splits and separately tracked card purchases do not move cash.
        for row in data["entries"].values():
            key = row["account"]
            if not row.get("card") and start <= row["date"] <= through.get(key, ""):
                balances[key] -= row["cents"]
    return dict(balance=sum(balances.values()), estimated=bool(through), start=start)


def budget_history(data, periods, rows, series, bills, moves, goals, proposed, *, replay=False):
    """Rebuild each period using its own limits, without reassigning the open view."""
    history = []
    rates_by_month = data.get("budgetSavings", {})

    for period in periods:
        month = period["month"]
        base = working_plan(data, month, proposed)
        budget = period_budget(data, base, proposed, period, series, bills)
        limits = budget.limits
        months = [m for m, *_ in month_parts(period)] if period["prorated"] else [month]
        plan = savings = None
        estimated = False
        if all(m in data["budgets"] for m in months):
            def deposits(m):
                if m in rates_by_month:
                    return rates_by_month[m]
                return saving_rates(g for g in goals if not period["offset"] or g["start"][:7] <= m)

            plan = budget.fixed | limits
            savings = prorate(deposits, period) if period["prorated"] else deposits(month)
            estimated = bool(period["offset"] and goals and any(m not in rates_by_month for m in months))

        spent, saved = Counter(), Counter()
        bookings = defaultdict(list)
        has_data = False
        for row in rows:
            if not row["household"] or not period["start"] <= row["date"] <= period["through"]:
                continue
            has_data = True
            if "billCategory" in row:
                key, _ = bill_assignment(row, limits, budget.rates)
            elif row.get("costKey"):
                key = row["costKey"]
            elif row.get("assignedBucket") or variable(row):
                key = bucket(row, limits)
            else:
                continue
            spent[key] -= row["cents"]
            bookings[key].append(row["seq"])
        for move in moves:
            if period["start"] <= move["date"] <= period["through"] and move["cents"] > 0:
                saved[data["goals"][move["goal"]]["kind"]] += move["cents"]
        history.append(dict(
            **period, plan=plan, savingPlan=savings, estimatedSavings=estimated,
            automatic=bool(plan and any(m in data.get("automaticBudgets", {}) for m in months)),
            spent=spent, saved=saved, bookings=bookings, costs=budget.costs, hasData=has_data or bool(saved),
        ))
        if replay:
            history[-1]["paidBills"] = {r["id"] for r in rows if period["start"] <= r["date"] <= period["through"]}
    return history


def remainder_periods(data, rows, series, bills, current, payday, salaries, dates, monthly, proposed, active):
    since = min(data.get("remainderRules", {}), default=current.isoformat())
    for item in data.get("budgetShifts", {}).values():
        since = min(since, item["date"])
    periods = [active]
    offset = 0
    while periods[-1]["start"] > since:
        offset -= 1
        earlier = budget_period(rows, current, current, offset, payday, salaries, dates, monthly)
        if earlier["end"] < periods[-1]["start"]:
            periods.append(earlier)
    history = budget_history(data, reversed(periods), rows, series, bills, [], [], proposed, replay=True)
    # Confirmed instalments are already included in each period's costs.
    end = date.fromisoformat(active["end"] or active["through"])
    for when, row, overdue in schedule(rows, series, current, end, estimates="salary"):
        if row.get("monthlyCost") and row.get("assignedBucket") and "billCategory" not in row:
            day = (overdue or when).isoformat()
            for item in reversed(history):
                if item["start"] <= day:
                    item.setdefault("openRates", Counter())[row["assignedBucket"]] -= row["cents"]
                    break
    return remainders.calculate(data, history, current.isoformat())


def budget_debits(events, start):
    """Earlier bills still reduce cash, but are outside the current category limits."""
    for event in events:
        if event["kind"] != "recurring":
            continue
        if event.get("periodCost") and event.get("overdueSince", event["date"]) < start:
            continue
        yield event


def budget_flows(events, start):
    flows = Counter()
    for event in budget_debits(events, start):
        flows[event["date"]] += event["cents"]
    return flows


def remaining_plan(start, end, limits, spent, debits):
    """Reserve dated debits exactly once. Spend only the net household remainder."""
    pending = Counter()
    for e in debits:
        if start <= e["date"] <= end:
            pending[e["bucket"]] -= e["cents"]
    keys = sorted(set(limits) | set(spent) | set(pending))
    left = [limits.get(k, 0) - spent[k] - pending[k] for k in keys]
    # Overspending in one category reduces the household remainder. Show
    # the reduction in the projection without changing any saved limit.
    amount = max(0, sum(left))
    shares = allocate(amount, [max(0, n) for n in left]) if amount else [0] * len(keys)
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    groups = [dict(key=k, limit=limits.get(k, 0), spent=spent[k], pending=pending[k],
                   amount=share, daily=allocate(share, [1] * days)) for k, share in zip(keys, shares)]
    return dict(start=start, end=end, groups=groups, amount=amount)


def assign_future_bills(events, points, targets):
    """A later plan can move a debit between fixed costs and a category limit."""
    for event in events:
        key = targets.get((event["date"], event.get("series")))
        if not key:
            continue
        kind = "fixed" if key in COST_KEYS else "recurring"
        if kind == "fixed":
            event.pop("bucket", None)
        else:
            event["bucket"] = key
        previous = event["kind"]
        if previous != kind:
            event["kind"] = kind
            point = points.get(event["date"])
            if point:
                # Only the breakdown changes. The cash debit is already in both balances.
                point[previous] -= event["cents"]
                point[kind] = point.get(kind, 0) + event["cents"]


def budget_projection(projection, periods, spent):
    """Keep the original estimate and its uncertainty separate from the budget line."""
    points = projection["points"]
    events = projection["events"]
    plans = projection["budgetPlans"] = []
    projection["budgetEnds"] = []
    difference = index = 0
    for period, limits, saved in periods:
        start, end = points[index]["date"], period["end"]
        left = sum(limits.values()) - sum(spent.values())
        if not index:
            projection["budgetLeft"] = left
        estimate_left = left
        plan = None
        if end:
            projection["budgetEnds"].append(end)
            charges = budget_flows(events, period["start"])
            if saved:
                plan = remaining_plan(start, end, limits, spent, budget_debits(events, period["start"]))
                plans.append(plan)
        first = index
        while index < len(points) and (not end or points[index]["date"] <= end):
            point = points[index]
            point["estimateBalance"] = point["balance"]
            point["estimateVariable"] = point["variable"]
            if plan:
                point["variable"] = -sum(g["daily"][index - first] for g in plan["groups"])
                difference += point["variable"] - point["estimateVariable"]
                point["planned"] = True
            point["balance"] += difference
            if end:
                left += point["variable"] + charges[point["date"]]
                estimate_left += point["estimateVariable"] + charges[point["date"]]
                point["budgetLeft"] = left
                point["estimateLeft"] = estimate_left
            index += 1
        if index == len(points):
            break
        spent = Counter()
    projection["events"] = [e for e in events if e["date"] <= points[-1]["date"]]


def allowance(limits, spending, projection, balance, current, period, payday, safety_buffer=0):
    left = sum(limits.values()) - sum(spending.values())
    if period["offset"] < 0:
        return dict(left=left)
    if period["offset"] > 0:
        # A future limit is a plan, not cash already available for purchases.
        result = dict(left=left)
        if period["end"] in projection["budgetEnds"] and period["end"] <= projection["points"][-1]["date"]:
            payments = [e for e in projection["events"] if e["kind"] == "recurring"
                        and period["start"] <= e["date"] <= period["end"]]
            if payments:
                result.update(payments=payments, pending=-sum(e["cents"] for e in payments))
        return result
    if payday and payday["days"] <= 0:
        # No new budget until a salary is actually booked.
        return dict(left=left, days=0)
    events = payday["events"] if payday else projection["events"]
    payments = [e for e in budget_debits(events, period["start"]) if e["date"] <= period["end"]]
    pending = -sum(e["cents"] for e in payments)
    # Cash already accounts for scheduled debits. Reserve them only on the
    # budget side of the comparison until they are actually booked.
    if payday:
        days = payday["days"]
        ceiling = -payday["shortfall"] if payday["shortfall"] else payday["total"]
    else:
        # Without a known pay period retain the calendar's confirmed-only forecast.
        days = calendar.monthrange(current.year, current.month)[1] - current.day + 1
        # Future credits cannot fund an earlier shortfall. Ignore estimated everyday
        # spending here, since this is the amount we are calculating.
        cash = balance - safety_buffer
        ceiling = cash - projection["openingReserved"]
        for point in projection["points"][:days]:
            cash += sum(point.get(key, 0) for key in ("income", "fixed", "recurring", "saving"))
            ceiling = min(ceiling, cash - point["reserved"])
    usable = max(0, min(left - pending, ceiling))
    daily = min(usable // days, payday["daily"]) if payday else usable // days
    result = dict(left=left, ceiling=ceiling, days=days, usable=usable, daily=daily)
    if pending:
        result["pending"] = pending
        result["payments"] = [
            dict(name=e["name"], date=e["date"], bucket=e["bucket"], cents=e["cents"],
                 overdueSince=e.get("overdueSince"), suggested=e.get("suggested", False))
            for e in payments
        ]
    return result


def report(data, rows, series, current, month, budget_offset, *, learning=None):
    earnings_view = earnings.summarize(data, rows, series, current)
    choice = payday_choice(data, rows)
    assignments = data.get("categoryAssignments", {})
    salaries, dates = salary_cycle(rows, earnings_view["sources"], choice, current)
    if choice not in PAYDAY_MODES and not salaries:
        choice = "missing"
    monthly = len(salaries) == 1 and salaries[0]["period"] == "month"
    proposed = suggest(
        rows, series, current, earnings_view["monthly"], assignments, dates if monthly else ()
    )
    balance = sum(a["balance"] for a in data["accounts"].values() if a["role"] == "budget")
    payday = payday_dates(current, salaries, dates, choice)
    period = budget_period(rows, current, month, budget_offset, payday, salaries, dates, monthly)

    plan = working_plan(data, period["month"], proposed)
    # Forecasts always start today, even when opened from a different budget.
    active = period
    active_plan = plan
    if period["offset"]:
        active = budget_period(rows, current, current, 0, payday, salaries, dates, monthly)
        active_plan = working_plan(data, active["month"], proposed)
    horizon = max(shift(current, "month", 14), date.fromisoformat(period["end"] or period["through"]))
    bills = period_bills(data, rows, series, current, horizon)
    active_budget = period_budget(data, active_plan, proposed, active, series, bills)
    assign_bills(rows, series, active_budget.limits, active_budget.rates)
    states, extras = remainder_periods(
        data, rows, series, bills, current, payday, salaries, dates, monthly, proposed, active
    )
    active_limits = remainders.adjusted(active_budget.limits, states.get(active["start"]))
    active_opening = budget_opening(data, active["start"], current)
    safety_buffer = data.get("safetyBuffer", 0)
    # A positive opening balance can already cover the minimum. A negative
    # opening balance is accounted for separately in the plan's deficit.
    top_up = max(0, safety_buffer - max(0, active_opening["balance"])) if active_opening else 0
    future = future_paydays(rows, salaries, current, shift(current, "month", 14)) if dates else []

    @cache
    def period_plan(offset):
        if not offset:
            return active, active_plan, active_budget
        following = budget_period(rows, current, current, offset, payday, salaries, dates, monthly, future=future)
        next_plan = working_plan(data, following["month"], proposed)
        return following, next_plan, period_budget(data, next_plan, proposed, following, series, bills)

    @cache
    def savings_details(offset):
        # Use the same monthly base and dated instalments as the budget summary.
        # Only a negative opening balance consumes part of this period's income.
        window, base, amounts = period_plan(offset)
        opening = active_opening if not offset else budget_opening(data, window["start"], current)
        deficit = max(0, -opening["balance"]) if opening else 0
        expenses = base["housing"] + base["fixed"] + sum(base["limits"].values()) + amounts.bill_total
        available = base["income"] - expenses - deficit
        if base is proposed and not base["income"]:
            available = None
        return dict(start=window["start"], end=window["end"], income=base["income"],
                    expenses=expenses, deficit=deficit, available=available)

    # A saved monthly salary plan funds one instalment between paydays.
    # Multiple paydays per month must not multiply a monthly savings rate.
    by_salary = active["salary"] and monthly and active_plan is not proposed

    @cache
    def savings_window(offset):
        window, base, _ = period_plan(offset)
        room = None if base is proposed else savings_details(offset)["available"]
        if by_salary and window["salary"]:
            start = date.fromisoformat(window["start"])
            end = date.fromisoformat(window["end"] or window["through"])
        else:
            anchor = date.fromisoformat(active["start"]) if by_salary else current
            start = shift(anchor.replace(day=1), "month", offset)
            end = shift(start, "month") - timedelta(days=1)
            if by_salary and offset < 0:
                end = savings_window(offset + 1).start - timedelta(days=1)
            if by_salary and offset > 0:
                start = savings_window(offset - 1).end + timedelta(days=1)
                end = max(end, shift(start.replace(day=1), "month") - timedelta(days=1))
        return SavingsWindow(start, end, room)

    moves = payments(data, rows, current)
    virtual, terms = virtual_payments(data, rows, moves, current, savings_window, extras)
    if virtual:
        moves.extend(virtual)
        moves.sort(key=lambda x: x["date"], reverse=True)
    goals = goals_at(data, rows, moves, current, terms)
    payday = until_payday(data, rows, series, goals, current, balance, payday, savings_window)
    earnings_view["budget"] = working_plan(data, month_of(current), proposed)["income"]
    earnings_view["nextBudget"] = working_plan(data, month_of(shift(current, "month")), proposed)["income"]
    projection = forecast(
        data, rows, series, goals, current, balance, active_plan, earnings_view["salaryHeld"], payday, savings_window,
        proposed, salaries, dates, learning if learning is not None else Learning(data),
    )
    active_spent = Counter()
    for row in rows:
        if (row.get("assignedBucket") or variable(row)) and active["start"] <= row["date"] <= active["through"]:
            active_spent[bucket(row, active_limits)] -= row["cents"]

    def forecast_periods():
        yield active, active_limits, active_plan is not proposed
        by_date = {point["date"]: point for point in projection["points"]}
        series_by_entry = {r["id"]: r.get("series") for r in rows if "billCategory" in r}
        # A partial period at the chart's edge still uses its full plan and debits.
        offset = 1
        while True:
            following, next_plan, upcoming = period_plan(offset)
            targets = {(item["date"], series_by_entry[item["entry"]]): item["key"]
                       for item in upcoming.costs if not item["booked"]}
            if targets:
                assign_future_bills(projection["events"], by_date, targets)
            yield following, upcoming.limits, next_plan is not proposed
            offset += 1

    budget_projection(projection, forecast_periods(), active_spent)
    budget = active_budget
    limits = active_limits
    if period["offset"]:
        budget = period_budget(data, plan, proposed, period, series, bills)
        assign_bills(rows, series, budget.limits, budget.rates)
        limits = remainders.adjusted(budget.limits, states.get(period["start"]))
    spending = Counter()
    choices = {}
    for row in rows:
        if row.get("assignedBucket") or variable(row):
            row["bucket"] = bucket(row, limits)
            if period["start"] <= row["date"] <= period["through"]:
                choices[row["category"]] = bucket_choices(row["category"])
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

    periods = []
    last = min(0, period["offset"])
    offset = last
    while len(periods) < 12:
        earlier = budget_period(rows, current, current, offset, payday, salaries, dates, monthly)
        # A calendar fallback at the start of salary history can overlap
        # the first real salary period. Never show the same debit twice.
        if not periods or earlier["end"] < periods[-1]["start"]:
            periods.append(earlier)
        offset -= 1

    history = budget_history(data, reversed(periods), rows, series, bills, moves, goals, proposed)
    for item in history:
        if item["plan"]:
            item["plan"] = remainders.adjusted(item["plan"], states.get(item["start"]))
    opening = budget_opening(data, period["start"], current) if period["offset"] else active_opening
    savings_periods = dict(current=savings_details(0), next=savings_details(1))
    # Report competing commitments without changing existing virtual payments
    # or funding the same minimum again in future budget periods.
    if top_up and savings_periods["current"]["available"] is not None:
        savings_periods["current"] = dict(savings_periods["current"], topUp=top_up,
                                         available=savings_periods["current"]["available"] - top_up)
    return dict(
        safetyBuffer=safety_buffer,
        bufferTopUp=top_up,
        remainder=states.get(period["start"]),
        budgetOpening=opening,
        activeOpening=active_opening,
        plan=plan,
        planSaved=period["month"] in data["budgets"],
        automaticFrom=data.get("automaticBudgets", {}).get(period["month"]),
        zeroLimits=data.get("budgetZeroLimits", {}).get(period["month"], []),
        planSource=plan_source(data, period["month"]),
        budgetHistory=history,
        savingsBudget={key: item["available"] for key, item in savings_periods.items()},
        savingsPeriods=savings_periods,
        savingsStart=savings_window(0).start.isoformat(),
        savingsBySalary=by_salary,
        activePlan=active_plan,
        activePeriod=active,
        income=earnings_view,
        suggested=proposed,
        spending=spending,
        paydayChoice=choice,
        payday=payday,
        budgetPeriod=period,
        budgetLimits=limits,
        budgetFixed=budget.fixed,
        periodCosts=[item for item in budget.costs if not item.get("inBase")],
        regularCosts=[item for item in budget.costs if item.get("inBase")],
        regularRates=budget.regular,
        budgetBase=budget.base,
        includedRates=budget.included,
        suggestedRates=included_rates(proposed, series, budget.rates),
        billTotal=budget.bill_total,
        activeBillTotal=active_budget.bill_total,
        allowance=allowance(limits, spending, projection, balance, current, period, payday, safety_buffer),
        categoryAssignments=assignments,
        categoryDefaults={
            name: dict(single=bucket_choices(name), recurring=default_bill(name, limits), source=default_cost(name))
            for name in expense_categories(data)
        },
        bucketChoices=choices,
        goals=goals,
        movements=moves,
        stats=stats,
        balance=balance,
        forecast=projection,
    )
