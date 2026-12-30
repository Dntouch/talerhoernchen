"""Integer cents, original booking texts, explicit edits and local merchant rules."""

import calendar
import hashlib
import json
import secrets
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import cost_changes
import income
import monthly_review
import reconciliation
import saving_tips
import watches
import wealth
from merchants import (
    CATEGORIES,
    LOGOS,
    assignment_only,
    booking_note,
    decorate,
    label,
    normalize,
    number,
    rule_matches,
    validate_rule,
)

BERLIN = ZoneInfo("Europe/Berlin")
PERIODS = ("week", "month", "quarter", "half", "year")
ROLES = ("budget", "reserve", "child", "other", "loan")
ART = (
    "beach",
    "umbrella",
    "bike",
    "car",
    "kids",
    "users",
    "fox",
    "koala",
    "house",
    "gift",
    "shield",
    "plane",
    "dog",
    "graduation-cap",
    "heart",
    "target",
    "piggy-bank",
    "droplet",
)


def today():
    return datetime.now(BERLIN).date()


def uid():
    return secrets.token_hex(10)


def empty():
    return dict(
        accounts={},
        entries={},
        categories=CATEGORIES.copy(),
        rules={},
        watches={},
        series={},
        login="",
        product="",
        budgets={},
        goals={},
        movements={},
        updated=None,
        sequence=0,
        setup=False,
    )


def bank_logins(data):
    logins = data.get("logins", {}).copy()
    if data.get("login"):
        logins.setdefault("dkb:12030000", data["login"])
    return logins


def checked_date(value):
    try:
        d = date.fromisoformat(value)
        if 1900 <= d.year <= 2200:
            return d.isoformat()
    except (TypeError, ValueError):
        pass
    raise ValueError("Bitte ein gültiges Datum eingeben.")


def account_by_iban(data, iban):
    if iban:
        return next((a for a in data["accounts"].values() if a["iban"] == iban), None)


def unbound_loan(data, key, iban):
    account = data["accounts"].get(key)
    if (not account or account["role"] != "loan" or account["iban"]
            or not iban or account_by_iban(data, iban)):
        raise ValueError("Die IBAN lässt sich diesem Kreditkonto nicht zuordnen.")
    return account


def add_account(data, name, role, balance, iban=""):
    if role not in ROLES:
        raise ValueError("Unbekannte Kontorolle.")
    # A loan first entered by hand keeps its original ID when linked to an IBAN.
    existing = account_by_iban(data, iban)
    if existing:
        key = existing["id"]
    else:
        key = hashlib.sha256(iban.encode()).hexdigest()[:20] if iban else uid()
    check_role(data, key, role)
    account = data["accounts"].setdefault(key, {})
    account.update(id=key, name=label(name), role=role, balance=number(balance, -(10**12)), iban=iban)
    return key


def record_balance(account, balance, source, asof, updated):
    """Keep the balance's effective day separate from the time it was recorded."""
    account.update(
        balance=number(balance, -(10**12)),
        asof=checked_date(asof) if asof else "",
        balanceSource=source,
        balanceUpdated=updated,
    )


def manual_balance(data, key, amount, current):
    reconciliation.remember(data, data["accounts"][key])
    data["updated"] = datetime.now(BERLIN).isoformat()
    record_balance(data["accounts"][key], amount, "manual", current.isoformat(), data["updated"])


def observe_balance(data, key, balance, source, asof, updated, pending=0, *, opening=False):
    """Only independent observations can be used to check the running balance."""
    account = data["accounts"][key]
    day = checked_date(asof) if asof else ""
    amount = number(balance, -(10**12))
    reconciliation.remember(data, account, day, amount, pending, opening=opening)
    record_balance(account, amount, source, day, updated)


def check_role(data, key, role):
    account = data["accounts"].get(key)
    if account and account["role"] == "loan" and role != "loan":
        if account.get("rule") or any(r.get("debt") == key for r in data["entries"].values()):
            raise ValueError("Bitte zuerst die automatische Zuordnung und die verknüpften Kreditraten lösen.")
    if role != "budget" and any(d.get("account") == key for d in data.get("debts", {}).values()):
        raise ValueError("Dieses Konto wird zur Kreditkartenabrechnung verwendet.")
    if role in ("budget", "loan") and any(g["account"] == key for g in data["goals"].values()):
        raise ValueError("Bitte zuerst unter Sparen ein anderes Zielkonto wählen.")


def ingest(data, account, balance, rows, *, source="", added=None, asof="", received=None):
    entries = data["entries"]
    before = len(entries)
    watchlist = watches.Watchlist(data)
    describe = merchant_lookup(data) if watchlist.index["shop"] else None
    occurrences = Counter()
    # CSV customer references and FinTS bank references are not interchangeable.
    # Match across sources by the original booking text, once per occurrence.
    other = Counter()
    if source:
        for r in entries.values():
            if r.get("card") or r["account"] != account or r.get("source", "fints") == source:
                continue
            other[(r["date"], r["cents"], normalize(r["name"]), normalize(r["purpose"]))] += 1
    for row in rows:
        day, name, purpose, cents, reference, *details = row
        # The ordinal keeps genuinely identical payments within a complete statement.
        signature = hashlib.sha256(
            json.dumps([account, day, cents, name, purpose, reference]).encode()
        ).hexdigest()
        occurrences[signature] += 1
        key = signature + "-" + str(occurrences[signature])
        if key in entries:
            continue
        if source:
            identity = (day, cents, normalize(name), normalize(purpose))
            if other[identity]:
                other[identity] -= 1
                continue
        data["sequence"] += 1
        entries[key] = dict(
            id=key,
            date=checked_date(day),
            name=name,
            purpose=purpose,
            account=account,
            cents=number(cents, -(10**12)),
            peer=details[0] if details else "",
            seq=data["sequence"],
        )
        if source:
            entries[key]["source"] = source
        if source == "csv" and len(details) > 1 and details[1]:
            entries[key]["salaryHint"] = True
        if source == "csv" and len(details) > 2 and details[2]:
            entries[key]["interestHint"] = True
        if watchlist.items and cents:
            watchlist.flag_new(entries[key], describe)
        if added is not None:
            added.append(entries[key])
    data["updated"] = datetime.now(BERLIN).isoformat()
    if source == "fints":
        # A late response can deliver older postings without a newer balance.
        if not asof or asof >= reconciliation.last_day(data, data["accounts"][account]):
            observe_balance(data, account, balance, source, asof, received or data["updated"])
    elif source != "csv":
        data["accounts"][account]["balance"] = number(balance, -(10**12))
    return len(entries) - before


def shift(day, period, steps=1):
    if period == "week":
        return day + timedelta(weeks=steps)
    months = {"month": 1, "quarter": 3, "half": 6, "year": 12}[period] * steps
    year, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, m + 1, min(day.day, calendar.monthrange(year, m + 1)[1]))


def distance(day, anchor, period):
    if period == "week":
        return round((day - anchor).days / 7)
    months = (day.year - anchor.year) * 12 + day.month - anchor.month
    return round(months / {"month": 1, "quarter": 3, "half": 6, "year": 12}[period])


def matches(row, anchor, period, rate=None):
    amount = anchor["cents"] if rate is None else rate
    return abs(row["cents"] - amount) <= max(50, abs(amount) // 20) and on_schedule(row, anchor, period)


def on_schedule(row, anchor, period):
    day, base = date.fromisoformat(row["date"]), date.fromisoformat(anchor["date"])
    expected = shift(base, period, distance(day, base, period))
    return abs((day - expected).days) <= (1 if period == "week" else 4)


def series_for(data, rows, current, *, price_changes=None):
    groups = defaultdict(list)
    result = income.monthly_series(data, rows, current)
    # A specific category rule can distinguish contracts even at the same
    # price and date. Use its text for grouping the whole series, including
    # the anchor of a future-only rule. Notes never change the budget.
    contracts = defaultdict(list)
    for rule in data["rules"].values():
        if not (rule["active"] and rule["category"] and assignment_only(rule)):
            continue
        if key := assignment_key(rule["conditions"]):
            partner, direction, text = key
            if direction == "out" and text:
                contracts[partner].append(text)
    for row in rows:
        if (
            not row["cents"]
            or row.get("loanAccount")
            or row.get("splits") or row.get("card")
            or "series" in row
            or row.get("incomeGroup") in ("transfer", "excluded", "special")
        ):
            continue
        if row["category"] != "Umbuchung" and not row.get("goal"):
            group = (row["account"], normalize(row["shop"]), row["cents"] > 0, row.get("incomeType"))
            if contracts and row["cents"] < 0 and (texts := contracts.get(normalize(row["name"]))):
                purpose = normalize(row["purpose"])
                group += tuple(text for text in texts if text in purpose)
            groups[group].append(row)

    def mark(anchor, period, state, candidates):
        base = date.fromisoformat(anchor["date"])
        settings = data["series"].get(anchor["id"], {})
        end = settings.get("endDate")
        rates = cost_changes.rate_schedule(settings, candidates, anchor)
        hits = {}
        # One payment per period, prefer the actual anchor and the closest date.
        for item in candidates:
            if "series" in item or (end and item["date"] > end):
                continue
            if not matches(item, anchor, period, rates(item["date"]) if rates else None):
                continue
            day = date.fromisoformat(item["date"])
            index = distance(day, base, period)
            delta = abs((day - shift(base, period, index)).days)
            priority = (item["id"] != anchor["id"], delta)
            if index not in hits or priority < hits[index][0]:
                hits[index] = (priority, item)
        if 0 not in hits or hits[0][1]["id"] != anchor["id"]:
            return False
        due = shift(base, period, max(hits) + 1)
        if state == "suggested":
            minimum = 2 if period == "year" else 3
            if any(-i not in hits for i in range(minimum)) or due < current - timedelta(days=7):
                return False
            # A merchant charging the same amount between expected dates is
            # more likely a frequent shop than a quarterly or annual bill.
            earliest = hits[1 - minimum][1]["date"]
            if any(
                earliest < r["date"] < anchor["date"]
                and abs(r["cents"] - anchor["cents"]) <= max(50, abs(anchor["cents"]) // 20)
                and not matches(r, anchor, period)
                for r in candidates
            ):
                return False
        for _, item in hits.values():
            item.update(series=anchor["id"], period=period, status=state)
        if state != "ignored":
            result.append(
                dict(
                    id=anchor["id"],
                    last=hits[max(hits)][1]["id"],
                    count=len(hits),
                    due=due.isoformat(),
                    period=period,
                    status=state,
                )
            )
        return True

    for candidates in groups.values():
        # Claim the old contract's bookings before a new contract with the
        # same merchant and amount can match them.
        anchors = [r for r in candidates if r["id"] in data["series"]]
        anchors.sort(key=lambda r: data["series"][r["id"]].get("endDate", "9999"))
        for anchor in anchors:
            setting = data["series"][anchor["id"]]
            mark(anchor, setting["period"], setting["status"], candidates)
        # A long statement can contain thousands of payments to one merchant.
        # Skip the full series search if even the previous due date has no match.
        amounts = defaultdict(list)
        for item in candidates:
            amounts[date.fromisoformat(item["date"]).toordinal()].append(item["cents"])
        for values in amounts.values():
            values.sort()

        def nearby(day, tolerance, value):
            margin = max(50, abs(value) // 20)
            for ordinal in range(day - tolerance, day + tolerance + 1):
                values = amounts.get(ordinal, ())
                idx = bisect_left(values, value - margin)
                if idx < len(values) and values[idx] <= value + margin:
                    return True
            return False

        for i, anchor in enumerate(candidates):
            if "series" in anchor or i + 1 >= len(candidates):
                continue
            # Only try plausible dates, even for frequently used shops.
            base = date.fromisoformat(anchor["date"])
            for period in PERIODS:
                if shift(base, period) < current - timedelta(days=7):
                    continue
                if not nearby(
                    shift(base, period, -1).toordinal(), 1 if period == "week" else 4, anchor["cents"]
                ):
                    continue
                if mark(anchor, period, "suggested", candidates[i:]):
                    break
        if price_changes is not None and (change := cost_changes.detect(data, candidates, current)):
            price_changes.append(change)
    for group in result:
        settings = data["series"].get(group["id"], {})
        if end := settings.get("endDate"):
            immediate = settings.get("stopNow", False)
            group.update(endDate=end, stopNow=immediate, ended=immediate or end < current.isoformat())
    return sorted(result, key=lambda group: group["due"])


def set_series_end(data, fields, current):
    """Keep the original anchor and assignments for history and future imports."""
    key = fields["id"]
    settings = data["series"].get(key)
    if not settings or settings["status"] != "confirmed":
        raise ValueError("Bitte eine bestätigte Serie wählen.")
    rows, series = classified(data, current)
    group = next((s for s in series if s["id"] == key), None)
    if not group or group["last"] != fields.get("last"):
        raise ValueError("Die Serie hat sich geändert. Bitte öffne sie erneut.")
    last = next(r for r in rows if r["id"] == group["last"])
    if not last["household"]:
        raise ValueError("Bitte eine Serie eines Haushaltskontos wählen.")
    mode = fields.get("mode")
    if mode == "resume":
        settings.pop("endDate", None)
        settings.pop("stopNow", None)
        return
    if mode not in ("now", "date"):
        raise ValueError("Bitte wähle, wann die Serie endet.")
    end = current.isoformat() if mode == "now" else checked_date(fields.get("endDate"))
    if end < last["date"]:
        raise ValueError("Das Ende darf nicht vor der letzten Buchung liegen.")
    settings.update(endDate=end, stopNow=mode == "now")
    settings.pop("cancellation", None)
    settings.pop("calendarCopy", None)


def can_remind(group, row):
    return (group["status"] == "confirmed" and not group.get("ended")
            and not row.get("settlement") and cost_changes.eligible(row))


def reminder_target(data, fields, current):
    key = fields["id"]
    rows, series = classified(data, current)
    group = next((s for s in series if s["id"] == key), None)
    if not group or group["last"] != fields.get("last"):
        raise ValueError("Die Serie hat sich geändert. Bitte öffne sie erneut.")
    row = next(r for r in rows if r["id"] == group["last"])
    if not can_remind(group, row):
        raise ValueError("Bitte eine bestätigte, laufende Ausgabe wählen.")
    settings = data["series"][key]
    if fields.get("previous") != settings.get("cancellation"):
        raise ValueError("Die Erinnerung hat sich geändert. Bitte öffne sie erneut.")
    return settings, row


def set_cancellation(data, fields, current):
    """Keep the user's actual notice deadline independent of the payment schedule."""
    settings, _ = reminder_target(data, fields, current)
    if fields.get("remove") is True:
        settings.pop("cancellation", None)
        settings.pop("calendarCopy", None)
        return
    deadline = checked_date(fields.get("deadline"))
    if deadline < current.isoformat() or deadline > settings.get("endDate", "9999"):
        raise ValueError("Bitte wähle eine Kündigungsfrist ab heute bis spätestens zum Serienende.")
    lead = number(fields["leadDays"], 0, 365)
    settings["cancellation"] = dict(deadline=deadline, leadDays=lead)


def merchant_lookup(data, own=None):
    if own is None:
        own = {a["iban"] for a in data["accounts"].values() if a["iban"]}
    # A payment to the lender remains a household expense even when both
    # statements have been imported. A loan payout is still not income.
    transfers = own - {a["iban"] for a in data["accounts"].values() if a["role"] == "loan"}
    rules = sorted(data["rules"].values(), key=lambda r: r["priority"], reverse=True)

    def describe(entry):
        eligible = [r for r in rules if entry["seq"] > r["after"]]
        if entry.get("prior"):
            eligible.extend(data["versions"][v] for v in entry["prior"].values())
            eligible.sort(key=lambda r: r["priority"], reverse=True)
        return decorate(entry, eligible, transfers if entry["cents"] < 0 else own,
                        loan_account=data["accounts"][entry["account"]]["role"] == "loan")

    return describe


def classified(data, current, *, price_changes=None):
    own = {a["iban"] for a in data["accounts"].values() if a["iban"]}
    describe = merchant_lookup(data, own)
    targets = wealth.payment_targets(data)
    rows = []
    for entry in data["entries"].values():
        row = describe(entry)
        row.pop("prior", None)
        row["household"] = data["accounts"][entry["account"]]["role"] == "budget"
        wealth.annotate(targets, row)
        income.classify(row, own)
        # Only count the outgoing side of a transfer towards a goal.
        if row["household"] and row["cents"] < 0 and "goal" not in row and not row.get("splits") and not row.get("card") and not row.get("debt"):
            for goal in data["goals"].values():
                if (
                    goal["match"]
                    and normalize(goal["match"]) in normalize(row["name"] + " " + row["purpose"])
                    and not (
                        goal.get("bill")
                        and row["name"] == data["entries"].get(goal["bill"], {}).get("name")
                    )
                ):
                    row["goal"] = goal["id"]
                    break
        rows.append(row)
    rows.sort(key=lambda t: (t["date"], t["seq"]), reverse=True)
    income.split_combined(rows)
    return rows, series_for(data, rows, current, price_changes=price_changes)


def overview(data, current=None, month=None, budget_offset=None, *, learning=None):
    from planning import report

    current = current or today()
    month = date.fromisoformat(checked_date(month + "-01")) if month else current.replace(day=1)
    if budget_offset is not None:
        budget_offset = number(budget_offset, -3600, 3600)
    price_changes = []
    rows, series = classified(data, current, price_changes=price_changes)
    watchlist = watches.Watchlist(data)
    if watchlist.items:
        for row in rows:
            if hits := watchlist.matches(row):
                row["watchIds"] = hits
    # Keep one original statement row. Only the budget works on individual parts.
    expenses = []
    for row in rows:
        if not row.get("splits"):
            expenses.append(row)
            continue
        row["parts"] = [dict(row, **part, seq=f'{row["seq"]}:{i}') for i, part in enumerate(row["splits"])]
        expenses.extend(row["parts"])
    result = report(data, expenses, series, current, month, budget_offset, learning=learning)
    for row in rows:
        if row.get("parts"):
            row["parts"] = [{k: v for k, v in part.items() if k in (
                "seq", "cents", "category", "bucket", "assignedBucket", "costKey",
            )} for part in row["parts"]]
    debts = wealth.summary(data, rows, current)
    checks = reconciliation.summaries(data)
    by_id = {row["id"]: row for row in rows}
    for group in series:
        if can_remind(group, by_id[group["last"]]):
            reminder = data["series"][group["id"]].get("cancellation")
            group["cancellation"] = None
            if reminder:
                if saved := data["series"][group["id"]].get("calendarCopy"):
                    group["calendarCopy"] = saved
                deadline = date.fromisoformat(reminder["deadline"])
                group["cancellation"] = dict(
                    **reminder, daysLeft=(deadline - current).days,
                    remindOn=(deadline - timedelta(days=reminder["leadDays"])).isoformat(),
                )
    reviews = monthly_review.summaries(data, rows, result["budgetHistory"], checks)
    pauses = saving_tips.active_pauses(data, current.isoformat())
    return dict(
        wealth=wealth.timeline(data, current, debts),
        debts=debts,
        reports=list(data.get("reports", {}).values()),
        entries=rows,
        watches=list(watchlist.items.values()),
        sequence=data["sequence"],
        series=series,
        categories=data["categories"],
        logos=LOGOS,
        art=ART,
        updated=data["updated"],
        accounts=list(data["accounts"].values()),
        reconciliations=checks,
        monthlyReviews=reviews,
        savingTips=saving_tips.suggest(result, reviews, expenses, series, by_id, price_changes, current.isoformat(), pauses),
        tipPauses=pauses,
        tipPauseOptions=saving_tips.pause_options(current),
        tipsHidden=data.get("hiddenTipsPeriod") == result["activePeriod"]["start"],
        costChanges=sorted(price_changes, key=lambda a: abs(a["annual"]), reverse=True),
        rules=list(data["rules"].values()),
        setup=data["setup"],
        logins=bank_logins(data),
        product=data["product"],
        today=current.isoformat(),
        month=month.isoformat()[:7],
        **result,
    )


def category(data, text):
    name = label(text, 40, optional=True)
    if name and name not in data["categories"]:
        data["categories"].append(name)
    return name


def edit(data, key, change):
    if key not in data["entries"]:
        raise ValueError("Buchung nicht gefunden.")
    row = data["entries"][key]
    if "period" in change and data["accounts"][row["account"]]["role"] == "loan":
        raise ValueError("Bitte die Wiederholung der Rate auf dem Haushaltskonto einrichten.")
    if "oneOff" in change:
        if type(change["oneOff"]) is not bool:
            raise ValueError("Bitte die Kennzeichnung als Sonderausgabe prüfen.")
        if change["oneOff"]:
            if (row["cents"] >= 0 or data["accounts"][row["account"]]["role"] != "budget"
                    or row.get("card") or change.get("goal", row.get("goal"))
                    or change.get("category", row.get("category")) == "Umbuchung"
                    or ("period" in change and change.get("status", "confirmed") == "confirmed")):
                raise ValueError("Nur einzelne Haushaltsausgaben lassen sich als Sonderausgabe markieren.")
            row["oneOff"] = True
        else:
            row.pop("oneOff", None)
    if (row.get("card") or row.get("debt")) and change.get("goal"):
        raise ValueError("Bitte zuerst die Kreditzuordnung aufheben.")
    if row.get("card") and ("period" in change or change.get("category") in ("Umbuchung", "Einkommen")):
        raise ValueError("Kartenkäufe sind einzelne Ausgaben.")
    if row.get("splits") and (change.get("goal") or "period" in change):
        raise ValueError("Bitte zuerst die Aufteilung entfernen.")
    if "incomeKind" in change:
        kind = change["incomeKind"]
        if row["cents"] <= 0 or (kind is not None and kind not in income.TYPES):
            raise ValueError("Bitte eine gültige Einnahmeart wählen.")
        extra, extra_kind = None, None
        if kind == "salary" and change.get("incomeExtra") is not None:
            extra = number(change["incomeExtra"], 0, row["cents"] - 1)
            if extra:
                extra_kind = change.get("incomeExtraKind", "special")
                if extra_kind not in income.SPECIAL:
                    raise ValueError("Bitte eine gültige Art der Sonderzahlung auswählen.")
        row.pop("incomeExtra", None)
        row.pop("incomeExtraKind", None)
        if extra is not None:
            row["incomeExtra"] = extra
        if extra_kind:
            row["incomeExtraKind"] = extra_kind
        if kind is None:
            row.pop("incomeKind", None)
        else:
            row["incomeKind"] = kind
    if "category" in change:
        if change["category"] is None:
            row.pop("category", None)
        else:
            row["category"] = category(data, change["category"])
    if "note" in change:
        if change["note"] is None:
            row.pop("note", None)
        else:
            # An explicitly empty note suppresses an automatic note for this entry.
            row["note"] = booking_note(change["note"])
    if "goal" in change:
        goal = change["goal"]
        if goal is None:
            row.pop("goal", None)
        elif not goal or (
            goal in data["goals"]
            and row["cents"] < 0
            and data["accounts"][row["account"]]["role"] == "budget"
        ):
            row["goal"] = goal
        else:
            raise ValueError("Nur Ausgänge eines Haushaltskontos können Sparraten sein.")
    if "period" in change:
        period = change["period"]
        status = change.get("status", "confirmed")
        if period not in PERIODS or status not in ("confirmed", "ignored"):
            raise ValueError("Ungültiges Intervall.")
        anchor = change.get("anchor") or key
        if anchor != key:
            if anchor not in data["entries"] or data["entries"][anchor]["account"] != row["account"]:
                raise ValueError("Unbekannte Serie.")
            # The old series may span two contracts until this edit separates them.
            if change.get("assignmentPurpose") and change.get("categoryScope") in ("future", "all"):
                rule = dict(conditions=assignment_conditions(row, change))
                if not rule_matches(data["entries"][anchor], rule):
                    anchor = key
        settings = dict(period=period, status=status)
        previous = data["series"].get(anchor, {})
        if previous.get("period") == period and "priceChanges" in previous:
            settings["priceChanges"] = previous["priceChanges"]
        if status == "confirmed" and "endDate" in previous:
            settings.update(endDate=previous["endDate"], stopNow=previous.get("stopNow", False))
        if status == "confirmed" and "cancellation" in previous:
            settings["cancellation"] = previous["cancellation"]
            if "calendarCopy" in previous:
                settings["calendarCopy"] = previous["calendarCopy"]
        if "expected" in change and change["expected"] is not None:
            if row["cents"] <= 0 or status != "confirmed":
                raise ValueError("Nur bestätigte Einnahmen haben einen Planwert.")
            settings["expected"] = number(change["expected"], 1)
        if "salaryMonth" in change:
            mode = change["salaryMonth"]
            if (
                row["cents"] <= 0
                or period != "month"
                or status != "confirmed"
                or mode not in ("auto", "current", "next")
            ):
                raise ValueError("Bitte einen gültigen Budgetmonat für das Monatsgehalt wählen.")
            if mode != "auto":
                settings["salaryMonth"] = mode
        data["series"][anchor] = settings


def preview(data, fields):
    rule = validate_rule(fields)
    return [row["id"] for row in data["entries"].values() if rule_matches(row, rule)]


def assignment_conditions(row, fields):
    conditions = [
        dict(field="exact", value=row["name"]),
        dict(field="direction", value="out" if row["cents"] < 0 else "in", join="and"),
    ]
    text = fields.get("assignmentPurpose", "")
    if text != "":
        text = label(text, 200)
        term = normalize(text)
        if not term or term not in normalize(row["purpose"]):
            raise ValueError("Bitte einen passenden Text aus dem Verwendungszweck eingeben.")
        conditions.append(dict(field="purpose", value=text, join="and"))
    return conditions


def assignment_key(conditions):
    # Only reuse a quick assignment with exactly the same restrictions.
    fields = [c["field"] for c in conditions]
    if fields not in (["exact", "direction"], ["exact", "direction", "purpose"]):
        return None
    if any(c["join"] != "and" for c in conditions[1:]):
        return None
    partner, direction, *purpose = conditions
    text = normalize(purpose[0]["value"]) if purpose else ""
    return normalize(partner["value"]), direction["value"], text


def preview_assignment(data, fields):
    if fields.get("id"):
        row = data["entries"][fields["id"]]
    else:
        row = dict(
            name=label(fields["name"], 200),
            purpose=label(fields["purpose"], 500, optional=True),
            cents=1 if fields["direction"] == "in" else -1,
        )
    return preview(data, dict(name=row["name"][:80], conditions=assignment_conditions(row, fields)))


def save_rule(data, fields, *, assignment=False):
    item = validate_rule(fields)
    key = fields.get("id") or uid()
    if fields.get("id") and key not in data["rules"]:
        raise ValueError("Regel nicht gefunden.")
    data["sequence"] += 1
    old = data["rules"].get(key)
    if assignment or (
        old and assignment_only(old) and item["name"] == old["name"] and item["logo"] == "auto"
    ):
        if not (item["category"] or item["note"]):
            raise ValueError("Bitte eine Kategorie oder Notiz angeben oder die Regel löschen.")
        item["assignmentOnly"] = True
    if old and not fields.get("retro"):
        # Preserve historical assignments for edits that should affect only future imports.
        for row in data["entries"].values():
            if row["seq"] > old["after"] and old["active"] and rule_matches(row, old):
                row.setdefault("prior", {})[key] = old["version"]
        data.setdefault("versions", {})[old["version"]] = old
    elif old:
        for row in data["entries"].values():
            row.get("prior", {}).pop(key, None)
    item.update(
        id=key,
        priority=data["sequence"],
        version=uid(),
        after=0 if fields.get("retro") else data["sequence"],
    )
    category(data, item["category"])
    data["rules"][key] = item
    if "versions" in data:
        used = {v for row in data["entries"].values() for v in row.get("prior", {}).values()}
        data["versions"] = {k: v for k, v in data["versions"].items() if k in used}


def save_choice(data, row, fields, field):
    # Older clients sent a display name and "remember" for a future merchant rule.
    legacy = field == "category" and "categoryScope" not in fields and fields.get("remember") is True
    scope = fields.get(field + "Scope", "future" if legacy else "single")
    if scope == "single":
        return
    if scope not in ("future", "all") or not row["cents"] or not row.get(field):
        title = "Kategorie" if field == "category" else "Notiz"
        raise ValueError(f"Bitte eine {title} und einen gültigen Geltungsbereich wählen.")
    choice = dict(
        name=fields["shop"] if legacy else row["name"][:80],
        retro=scope == "all",
        conditions=assignment_conditions(row, fields),
    )
    choice[field] = row[field]
    if not legacy:
        # Keep independent histories for the two scopes. Never replace a combined rule.
        other = "category" if field == "note" else "note"
        key = assignment_key(choice["conditions"])
        for rule in data["rules"].values():
            if not assignment_only(rule) or not rule["active"] or rule.get(other):
                continue
            if assignment_key(rule["conditions"]) == key:
                choice["id"] = rule["id"]
                break
    save_rule(data, choice, assignment=not legacy)


def save_choices(data, row, fields):
    for field in ("category", "note"):
        save_choice(data, row, fields, field)


def split_expense(data, key, parts, current):
    row = data["entries"][key]
    if parts == []:
        row.pop("splits", None)
        return
    item = next(r for r in classified(data, current)[0] if r["id"] == key)
    if (item["cents"] >= 0 or item.get("goal") or item.get("debt") or item.get("status") == "confirmed"
            or not item["household"] or (not item.get("splits") and item["category"] == "Umbuchung")):
        raise ValueError("Nur einzelne Ausgaben aus dem Haushaltsbudget lassen sich aufteilen.")
    if not isinstance(parts, list) or not 2 <= len(parts) <= 30:
        raise ValueError("Bitte zwei bis 30 Teilbeträge angeben.")
    values = []
    for part in parts:
        name = label(part["category"], 40)
        if name not in data["categories"] or name in ("Einkommen", "Umbuchung"):
            raise ValueError("Bitte eine Ausgabenkategorie auswählen.")
        values.append(dict(category=name, cents=-number(part["amount"], 1)))
    if sum(part["cents"] for part in values) != row["cents"]:
        raise ValueError("Die Summe muss dem Betrag der Buchung entsprechen.")
    row["splits"] = values


def change(data, action, fields, current):
    from planning import assign_category, assign_cost, save_goal, saving_rates, set_payday

    key = fields.get("id", "")
    if not isinstance(key, str):
        raise ValueError("Ungültige Auswahl.")
    if action in ("debt", "delete-debt", "debt-link", "card-purchase", "stop-debt-rule"):
        wealth.change(data, action, fields, current)
    elif action == "report":
        start, end = checked_date(fields["from"]), checked_date(fields["to"])
        mode = fields["mode"]
        cat = fields.get("category", "")
        if start > end or end > current.isoformat() or mode not in ("category", "month", "line"):
            raise ValueError("Bitte Ansicht und Zeitraum prüfen.")
        if cat and cat not in data["categories"]:
            raise ValueError("Unbekannte Kategorie.")
        key = uid()
        data.setdefault("reports", {})[key] = {
            "id": key, "name": label(fields["name"], 60), "from": start, "to": end,
            "mode": mode, "category": cat if mode != "category" else "",
        }
    elif action == "delete-report":
        del data["reports"][key]
    elif action == "split":
        split_expense(data, key, fields["parts"], current)
    elif action == "series-end":
        set_series_end(data, fields, current)
    elif action == "cancellation":
        set_cancellation(data, fields, current)
    elif action == "tip-pause":
        saving_tips.change_pause(data, fields, current)
    elif action == "saving-tips":
        if fields["hide"] is True:
            data["hiddenTipsPeriod"] = checked_date(fields["start"])
        elif fields["hide"] is False:
            data.pop("hiddenTipsPeriod", None)
        else:
            raise ValueError("Bitte wähle, ob die Sparvorschläge angezeigt werden sollen.")
    elif action == "cost-change":
        cost_changes.decide(data, fields, current)
    elif action == "edit":
        edit(data, key, fields)
        if "watch" in fields:
            watches.update(data, merchant_lookup(data)(data["entries"][key]), fields["watch"])
        if fields.get("reviewAlert") is True:
            data["entries"][key].pop("watchAlert", None)
        save_choices(data, data["entries"][key], fields)
    elif action == "delete-watch":
        del data["watches"][key]
    elif action == "review-alerts":
        # A concurrent import may have added more hits since the user opened the list.
        through = number(fields["through"], 1, data["sequence"])
        for row in data["entries"].values():
            if row["seq"] <= through:
                row.pop("watchAlert", None)
    elif action == "assign-cost":
        return assign_cost(data, fields, current)
    elif action == "assign-category":
        return assign_category(data, fields, current)
    elif action == "payday":
        set_payday(data, fields["choice"], current)
    elif action == "safety-buffer":
        data["safetyBuffer"] = number(fields["amount"])
    elif action == "income-decision":
        income.decide(data, fields, current)
    elif action == "bonus-decision":
        income.decide_bonus(data, fields, current)
    elif action == "rule":
        save_rule(data, fields)
    elif action == "delete-rule":
        del data["rules"][key]
        for row in data["entries"].values():
            row.get("prior", {}).pop(key, None)
        data["versions"] = {k: v for k, v in data.get("versions", {}).items() if v["id"] != key}
    elif action == "account":
        name = label(fields["name"])
        role = fields["role"]
        if key:
            acc = data["accounts"][key]
            if role not in ROLES:
                raise ValueError("Unbekannte Kontorolle.")
            check_role(data, key, role)
            if not acc["iban"]:
                balance = number(fields["balance"], -(10**12))
                if balance != acc["balance"]:
                    # Direct balance edits have no booking to contribute to the monthly net change.
                    changes = acc.setdefault("balanceChanges", {})
                    day = current.isoformat()
                    changes[day] = changes.get(day, 0) + balance - acc["balance"]
                if balance != acc["balance"] or fields.get("verified") is True:
                    data["updated"] = datetime.now(BERLIN).isoformat()
                    observe_balance(data, key, balance, "manual", current.isoformat(), data["updated"])
            acc.update(name=name, role=role)
        else:
            key = add_account(data, name, role, fields["balance"])
            data["updated"] = datetime.now(BERLIN).isoformat()
            observe_balance(data, key, fields["balance"], "manual", current.isoformat(), data["updated"],
                            opening=True)
    elif action == "booking":
        account = fields["account"]
        acc = data["accounts"][account]
        if acc["iban"]:
            raise ValueError(
                "Bankkonten werden über CSV-Import oder einen manuellen Abruf aktualisiert."
            )
        amount = number(fields["cents"], -(10**12))
        note = booking_note(fields.get("note", ""))
        day = checked_date(fields["date"])
        if day > current.isoformat() or not amount:
            raise ValueError("Bitte eine gebuchte Zahlung mit gültigem Betrag wählen.")
        ingest(
            data,
            account,
            acc["balance"],
            [
                (
                    day,
                    label(fields["name"], 200),
                    label(fields["purpose"], 500, optional=True),
                    amount,
                    uid(),
                )
            ],
        )
        new_id = next(reversed(data["entries"]))
        manual_balance(data, account, acc["balance"] + amount, current)
        data["entries"][new_id]["local"] = True
        if note:
            data["entries"][new_id]["note"] = note
        if fields.get("category"):
            edit(data, new_id, {"category": fields["category"]})
        if "oneOff" in fields:
            edit(data, new_id, {"oneOff": fields["oneOff"]})
        save_choices(data, data["entries"][new_id], fields)
    elif action == "delete-booking":
        row = data["entries"][key]
        if not row.get("local"):
            raise ValueError("Nur manuell erfasste Buchungen können gelöscht werden.")
        account = row["account"]
        if not row.get("card"):
            manual_balance(data, account, data["accounts"][account]["balance"] - row["cents"], current)
        del data["entries"][key]
        data["series"].pop(key, None)
        for goal in data["goals"].values():
            if goal["bill"] == key:
                goal["bill"] = ""
    elif action in ("remainder", "shift-budget", "undo-shift"):
        import remainders
        remainders.change(data, action, fields, current)
    elif action == "budget":
        month = checked_date(fields["month"] + "-01")[:7]
        limits = {label(k, 40): number(v) for k, v in fields["limits"].items()}
        if any(k in ("income", "fixed", "housing", "__proto__", "constructor") for k in limits):
            raise ValueError("Bitte einen anderen Kategorienamen verwenden.")
        if len(limits) > 60:
            raise ValueError("Zu viele Kategorien.")
        # A total below the scheduled bills limits only the planned share.
        # Short pay periods can have several sets of bills in the same month.
        period = checked_date(fields["periodStart"]) if "periodStart" in fields else month
        caps = fields.get("billCaps", {})
        if period[:7] != month or not isinstance(caps, dict) or caps.keys() - limits.keys() - {"fixed", "housing"}:
            raise ValueError("Ungültige Zuordnung für fällige Zahlungen.")
        caps = {key: number(value) for key, value in caps.items()}
        # A manual top-up to a recurring category belongs to this month only.
        defaults = fields.get("regularLimits", {})
        if not isinstance(defaults, dict) or defaults.keys() - limits.keys():
            raise ValueError("Unbekanntes Monatslimit für regelmäßige Zahlungen.")
        defaults = {key: number(value, 1) for key, value in defaults.items()}
        data["budgets"][month] = dict(
            income=number(fields["income"]),
            fixed=number(fields["fixed"]),
            housing=number(fields["housing"]),
            limits=limits,
        )
        data.get("automaticBudgets", {}).pop(month, None)
        # A zero submitted by the user overrides the recurring default for this
        # month. Older plans and automatic transfers can also leave empty limits.
        zeros = [key for key, amount in limits.items() if not amount]
        for name, key, values in (
            ("budgetBillCaps", period, caps),
            ("budgetDefaults", month, defaults),
            ("budgetZeroLimits", month, zeros),
        ):
            if values:
                data.setdefault(name, {})[key] = values
            else:
                data.get(name, {}).pop(key, None)
        goals = overview(data, current)["goals"] if data["goals"] else []
        data.setdefault("budgetSavings", {})[month] = saving_rates(goals)
        data["setup"] = True
    elif action == "goal":
        save_goal(data, fields, current)
    elif action == "movement":
        goal = data["goals"][fields["goal"]]
        day = checked_date(fields["date"])
        if day > current.isoformat():
            raise ValueError("Bitte eine bereits erfolgte Bewegung erfassen.")
        mid = uid()
        data["movements"][mid] = dict(
            id=mid, goal=goal["id"], date=day, cents=number(fields["cents"], -(10**12))
        )
    elif action == "delete-movement":
        del data["movements"][key]
    elif action == "delete-goal":
        from planning import keep_virtual
        from savings import keep_shares

        keep_virtual(data, current)
        keep_shares(data, current, data["goals"][key], {})
        del data["goals"][key]
        data.get("virtualHistory", {}).pop(key, None)
        data["movements"] = {k: v for k, v in data["movements"].items() if v["goal"] != key}
        for row in data["entries"].values():
            if row.get("goal") == key:
                row.pop("goal")
    elif action == "forget":
        data["login"] = ""
        data["logins"] = {}
    elif action == "setup":
        data["setup"] = True
    else:
        raise ValueError("Aktion nicht verfügbar.")
    if action in ("goal", "delete-goal") and data["budgets"]:
        view = overview(data, current)
        if view["planSaved"]:
            data.setdefault("budgetSavings", {})[view["budgetPeriod"]["month"]] = saving_rates(view["goals"])
