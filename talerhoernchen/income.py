"""Local classification and cautious monthly estimates for incoming transactions."""

import calendar
import re
from bisect import bisect_left
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from merchants import normalize, number

TYPES = {
    "salary": "Gehalt",
    "child": "Kindergeld",
    "support": "Unterhalt",
    "rent": "Mieteinnahmen",
    "pension": "Rente",
    "regular": "Weitere regelmäßige Einnahme",
    "bonus": "Bonus / Prämie",
    "christmas": "Weihnachtsgeld",
    "holiday": "Urlaubsgeld",
    "special": "Sonstige Sonderzahlung",
    "tax": "Steuererstattung",
    "refund": "Rückerstattung",
    "other": "Sonstiger Eingang",
}
SPECIAL = {"bonus", "christmas", "holiday", "special"}
EXCLUDED = {"tax", "refund"}
NEXT_MONTH_PAYDAY = 25
# Match exceptions before regular income, including payments from the same employer.
PATTERNS = [
    (
        "tax",
        r"steuererstattung|steuerrückzahlung|einkommensteuer|einkommensteuererstattung|finanzamt|est erstattung",
    ),
    (
        "refund",
        r"rückerstattung|rueckerstattung|erstattung|kostenerstattung|rückzahlung|rueckzahlung|retoure|rückgabe|rückbuchung|rueckbuchung|storno|stornierung|refund|cashback|auslagenerstattung|reisekosten(?:erstattung)?",
    ),
    ("christmas", r"weihnachtsgeld|weihnachtsgratifikation|13 (?:monats)?gehalt"),
    ("holiday", r"urlaubsgeld"),
    ("bonus", r"bonus|bonuszahlung|jahresbonus|prämie|praemie|erfolgsprämie|gewinnbeteiligung|tantieme"),
    ("special", r"einmalzahlung|sonderzahlung|jahressonderzahlung|nachzahlung|sonderprämie|abfindung"),
    ("child", r"kindergeld|familienkasse|kindergeldzahlung"),
    (
        "salary",
        r"sala|lohn|gehalt|monatsgehalt|nettogehalt|nettolohn|monatslohn|arbeitslohn|"
        r"(?:gehalts?|lohn)(?:zahlung|abrechnung|gutschrift|eingang|überweisung|ueberweisung)|"
        r"arbeitsentgelt|dienstbezüge|dienstbezuege|bezüge|bezuege|besoldung|vergütung|verguetung|salary|payroll",
    ),
    ("support", r"unterhalt|kindesunterhalt|unterhaltszahlung|unterhaltsvorschuss"),
    ("rent", r"miete|kaltmiete|warmmiete|mieteinnahmen|mietzahlung|wohnungsmiete"),
    ("pension", r"rente|rentenzahlung|rentenversicherung|rentenservice|pension"),
]
MATCHERS = [(kind, re.compile(r"\b(?:" + pattern + r")\b")) for kind, pattern in PATTERNS]
SALARY_PATTERN = dict(MATCHERS)["salary"]


def salary_label(value):
    """Only use unambiguous bank labels as a fallback for an unmarked credit."""
    label = normalize(value)
    return bool(SALARY_PATTERN.search(label)) and not any(
        pattern.search(label) for kind, pattern in MATCHERS if kind != "salary"
    )


def classify(row, own):
    if row["cents"] <= 0 or not row["household"]:
        return
    if row["category"] == "Umbuchung" or row.get("peer") in own:
        row["incomeGroup"] = "transfer"
        return
    kind = row.get("incomeKind")
    if not kind:
        text = normalize(" ".join((row["purpose"], row["name"], row["shop"], row["category"])))
        kind = next((k for k, pattern in MATCHERS if pattern.search(text)), "other")
        if kind == "other" and row.get("salaryHint"):
            kind = "salary"
        if kind in SPECIAL and SALARY_PATTERN.search(normalize(row["purpose"])):
            row["incomeMixed"] = True
    row["incomeType"] = kind
    row["incomeGroup"] = "special" if kind in SPECIAL else "excluded" if kind in EXCLUDED else "other"


def same_payer(items):
    return len({p["peer"] for p in items if p.get("peer")}) <= 1


def adjacent_salaries(by_month, stream, stamp, step):
    from ledger import shift

    payments = []
    for i in range(1, 4):
        key = (*stream, shift(stamp, "month", i * step).isoformat()[:7])
        entries = by_month.get(key, ())
        if len(entries) != 1 or entries[0]["incomeType"] != "salary":
            return []
        payments.append(entries[0])
    return payments


def previous_peak(by_month, stream, stamp, row, extra):
    """Compare a peak at the start of a 13-month export to the following three salaries."""
    from ledger import shift

    last_year = shift(stamp, "year", -1)
    old = by_month.get((*stream, last_year.isoformat()[:7]), ())
    if len(old) != 1 or old[0]["incomeType"] != "salary" or "incomeExtra" in old[0]:
        return
    subsequent = adjacent_salaries(by_month, stream, last_year, 1)
    if not subsequent or not same_payer([row, old[0], *subsequent]):
        return
    normal = median(base_amount(p) for p in subsequent)
    difference = old[0]["cents"] - normal
    if (
        all(abs(base_amount(p) - normal) * 50 <= normal for p in subsequent)
        and abs(difference - extra) * 4 <= difference
    ):
        return old[0]["date"]


def split_combined(rows):
    """Keep ambiguous excess amounts separate from actual, classified bonuses."""
    from ledger import shift

    by_month = defaultdict(list)
    for r in rows:
        if r.get("incomeType") in ("salary", "other") or r.get("incomeMixed"):
            by_month[r["account"], normalize(r["shop"]), r["date"][:7]].append(r)
    for r in reversed(rows):
        if "incomeExtra" in r or not (
            r.get("incomeMixed")
            or r.get("incomeType") == "salary"
            or (r.get("incomeType") == "other" and not r.get("incomeKind"))
        ):
            continue
        stamp = date.fromisoformat(r["date"])
        stream = (r["account"], normalize(r["shop"]))
        if stream[1] in ("", "unbekannt") or len(by_month[(*stream, r["date"][:7])]) != 1:
            continue
        prior = adjacent_salaries(by_month, stream, stamp, -1)
        if not prior or not same_payer([r, *prior]):
            continue
        amounts = [base_amount(p) for p in prior]
        base = median(amounts)
        extra = r["cents"] - base
        if r.get("incomeMixed"):
            if len(set(amounts)) == 1 and extra > 0:
                r.update(
                    incomeExtraKind=r["incomeType"],
                    incomeType="salary",
                    incomeGroup="other",
                    incomeExtra=extra,
                )
            continue
        if extra < 10000 or extra * 10 < base:
            continue
        if any(abs(v - base) * 50 > base for v in amounts):
            continue
        if any(abs(int(p["date"][-2:]) - stamp.day) > 7 for p in prior):
            continue
        # A second elevated month suggests a level change, not an isolated payment.
        following = by_month.get((*stream, shift(stamp, "month").isoformat()[:7]), ())
        if any(base_amount(p) - base >= extra // 2 for p in following):
            continue
        r.update(incomeType="salary", incomeProposal=extra)
        r["priorPeak"] = previous_peak(by_month, stream, stamp, r, extra)


def base_amount(row):
    return row["cents"] - row.get("incomeExtra", 0) - row.get("incomeProposal", 0)


def bonus_suggestions(rows, current):
    """Compare like months locally. Seasonal amounts never enter forecast cash flows."""
    from ledger import shift

    history = defaultdict(list)
    for r in rows:
        if r.get("incomeType") in SPECIAL or (
            r.get("incomeType") == "salary" and (r.get("incomeExtra") or r.get("incomeProposal"))
        ):
            history[r["account"], normalize(r["shop"]), r["date"][:7]].append(r)
    offers, seasonal = [], []
    for (account, payer, month), items in history.items():
        stamp = date.fromisoformat(month + "-01")
        previous = history.get((account, payer, shift(stamp, "year", -1).isoformat()[:7]), ())
        for r in items:
            if r.get("status") == "ignored":
                continue
            extra = r.get("incomeProposal") or r.get("incomeExtra") or r["cents"]
            kind = r.get("incomeExtraKind") or ("special" if r.get("incomeExtra") else r["incomeType"])
            # Only compare to a single, similarly sized payment from the same source.
            prior = previous[0] if len(previous) == 1 else None
            if prior:
                amount = prior.get("incomeProposal") or prior.get("incomeExtra") or prior["cents"]
                if (
                    abs(amount - extra) * 4 > amount
                    or prior.get("status") == "ignored"
                    or not same_payer([r, prior])
                ):
                    prior = None
            if r.get("incomeProposal"):
                hint = (prior.get("incomeExtraKind") or prior["incomeType"]) if prior else None
                if hint not in SPECIAL:
                    hint = "christmas" if stamp.month in (11, 12) else "special"
                offers.append(
                    dict(
                        id=r["id"],
                        base=base_amount(r),
                        extra=extra,
                        kind=hint,
                        prior=prior["date"] if prior else r.get("priorPeak") if not previous else None,
                    )
                )
            elif prior and len(items) == 1 and not prior.get("incomeProposal"):
                future = shift(date.fromisoformat(r["date"]), "year")
                if (
                    current < future <= current + timedelta(days=365)
                    and (account, payer, future.isoformat()[:7]) not in history
                ):
                    seasonal.append(
                        dict(name=r["shop"], month=future.isoformat()[:7], kind=kind, amount=extra)
                    )
    return offers, sorted(seasonal, key=lambda x: x["month"])


def previous_friday(day):
    """Keep the payment in its calendar month, as required by monthly_series."""
    earlier = day - timedelta(days=max(0, day.weekday() - 4))
    return earlier if earlier.month == day.month else day


def salary_pattern(dates, typical):
    """Only assume early weekend payments if they explain the history better."""
    if len(dates) < 3:
        return typical, False
    # A Friday can stand for Saturday or Sunday. Prefer the median on ties.
    def error(day, early):
        total = 0
        for actual in dates:
            last = calendar.monthrange(actual.year, actual.month)[1]
            expected = actual.replace(day=min(day, last))
            if early:
                expected = previous_friday(expected)
            total += abs((actual - expected).days)
        return total

    candidates = range(typical, min(31, typical + 2) + 1)
    best = min(candidates, key=lambda day: error(day, True))
    return (best, True) if error(best, True) < error(typical, False) else (typical, False)


def monthly_series(data, rows, current):
    """Match one payment per calendar month, independently of a change in salary."""
    from ledger import shift

    def stream_key(row):
        return row["account"], normalize(row["shop"]), row["incomeType"]

    # A new income stream from the same payer may start after the last contract.
    ends = defaultdict(list)
    for row in rows:
        if row.get("incomeGroup") == "other" and (end := data["series"].get(row["id"], {}).get("endDate")):
            ends[stream_key(row)].append(end)
    for dates in ends.values():
        dates.sort()
    groups = defaultdict(list)
    for row in rows:
        if row.get("incomeGroup") == "other":
            key = stream_key(row)
            groups[key, bisect_left(ends.get(key, ()), row["date"])].append(row)
    result = []
    for items in groups.values():
        kind = items[0]["incomeType"]
        anchors = [r for r in items if r["id"] in data["series"]]
        if any(data["series"][r["id"]]["period"] != "month" for r in anchors):
            continue  # Let the general scheduler handle non-monthly instructions.
        anchor = anchors[0] if anchors else items[0]
        state = data["series"].get(anchor["id"], {}).get("status", "suggested")
        anchor_date = date.fromisoformat(anchor["date"])
        by_month = defaultdict(list)
        for r in items:
            by_month[r["date"][:7]].append(r)
        # Multiple payments each month may be separate streams or weekly wages.
        if sum(len(group) > 1 for group in by_month.values()) >= 2 and not anchors:
            continue
        selected = []
        for group in by_month.values():
            selected.append(
                min(
                    group,
                    key=lambda r: (
                        r is not anchor,
                        abs(int(r["date"][-2:]) - anchor_date.day),
                        abs(r["cents"] - anchor["cents"]),
                    ),
                )
            )
        recent = selected[:3]
        last = date.fromisoformat(recent[0]["date"])
        due = shift(last.replace(day=1), "month")
        dates = [date.fromisoformat(r["date"]) for r in selected[:6]]
        pay_day = round(median(d.day for d in dates))
        early = False
        if kind == "salary":
            pay_day, early = salary_pattern(dates, pay_day)
        due = due.replace(day=min(pay_day, (shift(due, "month") - timedelta(days=1)).day))
        if early:
            due = previous_friday(due)
        if state == "suggested":
            if len(recent) < 3 or due < current - timedelta(days=7):
                continue
            if any(
                shift(last, "month", -i).isoformat()[:7] != r["date"][:7]
                or abs(int(r["date"][-2:]) - pay_day) > 7
                for i, r in enumerate(recent)
            ):
                continue
            if kind == "other" and any(
                abs(r["cents"] - recent[0]["cents"]) > max(50, recent[0]["cents"] // 20) for r in recent
            ):
                continue
        for row in selected:
            row.update(series=anchor["id"], period="month", status=state)
        if state != "ignored":
            result.append(
                dict(
                    id=anchor["id"],
                    last=selected[0]["id"],
                    count=len(selected),
                    due=due.isoformat(),
                    period="month",
                    status=state,
                    payDay=pay_day,
                    earlyWeekend=early,
                )
            )
    return result


def detect_raise(items, current):
    """Two distinct, sustained pay levels. No gaps or isolated high payments."""
    from ledger import shift

    if len(items) < 6 or date.fromisoformat(items[0]["date"]) < current - timedelta(days=45):
        return
    # Do not let a conjectured split supply the third payment for a raise.
    if items[0].get("incomeProposal"):
        items = items[1:]
    last = date.fromisoformat(items[0]["date"])
    run = []
    for i, r in enumerate(items):
        if r.get("incomeProposal") or shift(last, "month", -i).isoformat()[:7] != r["date"][:7]:
            break
        run.append(r)
    if len(run) < 6:
        return

    def steady(value, base):
        return abs(value - base) <= max(100, base // 200)

    new = round(median(base_amount(r) for r in run[:3]))
    split = next((i for i, r in enumerate(run) if not steady(base_amount(r), new)), len(run))
    if split < 3 or len(run) < split + 3:
        return
    previous = [base_amount(r) for r in run[split : split + 3]]
    old = round(median(previous))
    if new - old < max(1000, old // 100) or not all(steady(v, old) for v in previous):
        return
    first = run[split - 1]
    return dict(id=first["id"], since=first["date"][:7], months=split, old=old, new=new, delta=new - old)


def allocate_salary(group, settings, items, account, current):
    """Keep the regular share of a late paycheck for the following calendar month."""
    from ledger import shift

    mode = settings.get("salaryMonth", "auto")
    # A single early payment (e.g. Christmas) should follow the usual payday.
    payday = group.get("payDay", int(items[0]["date"][-2:]))
    following = mode == "next" or (mode == "auto" and payday >= NEXT_MONTH_PAYDAY)
    group.update(salaryMonth=mode, forNextMonth=following)
    if not following:
        return 0

    today = current.isoformat()
    start = current.replace(day=1).isoformat()
    # A retained CSV balance may predate this credit.
    cutoff = min(account.get("asof") or today, today)
    held = 0
    for row in items:
        row["forNextMonth"] = True
        if start <= row["date"] <= cutoff:
            held += base_amount(row)
    if start <= items[0]["date"] <= today:
        group["budgetFrom"] = shift(current, "month").isoformat()[:7]
    return held


def summarize(data, rows, series, current):
    by_series = defaultdict(list)
    for row in rows:
        if row.get("status") == "ignored" or row.get("period", "month") != "month":
            row.pop("incomeProposal", None)
        if row.get("incomeType") and row.get("series") and row["status"] != "ignored":
            by_series[row["series"]].append(row)
    sources = []
    offers = []
    salary_held = 0
    for group in series:
        items = by_series.get(group["id"])
        if not items:
            continue
        latest = items[0]
        kind = latest["incomeType"]
        for row in items:
            row["incomeGroup"] = "regular"
        if group.get("ended") or (group.get("endDate") and group["due"] > group["endDate"]):
            continue
        period = group["period"]
        amounts = [base_amount(r) for r in items[:6]]
        estimate = sorted(amounts)[(len(amounts) - 1) // 4]
        if period != "month":
            estimate = base_amount(latest)
        offer = detect_raise(items, current) if kind == "salary" and period == "month" else None
        settings = data["series"].get(group["id"], {})
        if kind == "salary" and period == "month":
            account = data["accounts"][latest["account"]]
            salary_held += allocate_salary(group, settings, items, account, current)
        if offer:
            decision = data.get("incomeDecisions", {}).get(offer["id"])
            estimate = offer["new"] if decision == "accept" else offer["old"]
            if not decision:
                offers.append(dict(**offer, series=group["id"], name=latest["shop"]))
        elif len(amounts) >= 3 and len(set(amounts[:3])) == 1:
            estimate = amounts[0]
        expected = settings.get("expected", estimate)
        group["expected"] = expected
        monthly = expected if period == "month" else round(expected * 52 / 12) if period == "week" else 0
        sources.append(
            dict(
                **group,
                name=latest["shop"],
                kind=kind,
                monthly=monthly,
                account=latest["account"],
                estimate=estimate,
                manual="expected" in settings,
                variable=len(set(amounts)) > 1,
                minimum=min(amounts),
                maximum=max(amounts),
            )
        )
    sources.sort(key=lambda s: -s["monthly"])
    # Offer manual confirmation for short histories during setup, without projecting them yet.
    candidates = {}
    for row in rows:
        if (
            row.get("incomeGroup") == "other"
            and row["incomeType"] != "other"
            and "series" not in row
            and date.fromisoformat(row["date"]) >= current - timedelta(days=45)
        ):
            candidates.setdefault((row["account"], row["shop"], row["incomeType"]), row["id"])
    bonuses, seasonal = bonus_suggestions(rows, current)
    return dict(
        types=TYPES,
        nextMonthPayday=NEXT_MONTH_PAYDAY,
        salaryHeld=salary_held,
        bonuses=bonuses,
        seasonal=seasonal,
        sources=sources,
        candidates=list(candidates.values()),
        raises=offers,
        monthly=sum(s["monthly"] for s in sources),
    )


def decide_bonus(data, fields, current):
    from ledger import edit, overview

    view = overview(data, current)
    offer = next((o for o in view["income"]["bonuses"] if o["id"] == fields["id"]), None)
    if not offer or fields.get("base") != offer["base"]:
        raise ValueError("Die Aufteilung hat sich geändert. Bitte neu laden.")
    key = offer["id"]
    kind = fields["kind"]
    if kind == "raise":
        source = next(
            (s for s in view["income"]["sources"] if s["last"] == key and s["period"] == "month"), None
        )
        if not source:
            raise ValueError("Nur das letzte Monatsgehalt kann als neue Gehaltshöhe übernommen werden.")
        expected = data["entries"][key]["cents"]
        apply_raise(data, fields, current, view, expected, source["id"])
        data["series"][source["id"]]["expected"] = expected
        data.setdefault("incomeDecisions", {})[key] = "accept"
    elif kind != "salary" and kind not in SPECIAL:
        raise ValueError("Bitte eine gültige Art der Sonderzahlung auswählen.")
    extra = number(fields["extra"], 1) if kind in SPECIAL else 0
    edit(data, key, dict(incomeKind="salary", incomeExtra=extra, incomeExtraKind=kind))


def apply_raise(data, fields, current, view, amount, series):
    from planning import saving_rates, working_plan

    source = next(s for s in view["income"]["sources"] if s["id"] == series)
    month = source.get("budgetFrom", current.isoformat()[:7])
    plan = working_plan(data, month, view["suggested"])
    if fields.get("previous") != plan["income"] or fields.get("amount") != amount:
        raise ValueError("Die Beträge haben sich geändert. Bitte neu laden.")
    data["budgets"][month] = dict(
        income=number(fields["income"]),
        housing=plan["housing"],
        fixed=plan["fixed"],
        limits=plan["limits"].copy(),
    )
    data.setdefault("budgetSavings", {}).setdefault(month, saving_rates(view["goals"]))
    settings = data["series"].setdefault(series, {})
    settings.update(period="month", status="confirmed")
    settings.pop("expected", None)


def decide(data, fields, current):
    from ledger import overview

    view = overview(data, current)
    offer = next((o for o in view["income"]["raises"] if o["id"] == fields["id"]), None)
    action = fields.get("decision")
    if not offer or action not in ("accept", "ignore"):
        raise ValueError("Dieser Vorschlag ist nicht mehr verfügbar.")
    if action == "accept":
        apply_raise(data, fields, current, view, offer["new"], offer["series"])
    data.setdefault("incomeDecisions", {})[offer["id"]] = action
