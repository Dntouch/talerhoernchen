"""Local classification and cautious monthly estimates for incoming transactions."""

import re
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
# Match exceptions before regular income, including payments from the same employer.
PATTERNS = [
    (
        "tax",
        r"steuererstattung|steuerrückzahlung|einkommensteuer|einkommensteuererstattung|finanzamt|est erstattung",
    ),
    (
        "refund",
        r"rückerstattung|rueckerstattung|erstattung|kostenerstattung|rückzahlung|rueckzahlung|retoure|rückgabe|rückbuchung|rueckbuchung|storno|stornierung|refund|cashback|auslagenerstattung|reisekosten",
    ),
    ("christmas", r"weihnachtsgeld|weihnachtsgratifikation|13 (?:monats)?gehalt"),
    ("holiday", r"urlaubsgeld"),
    ("bonus", r"bonus|bonuszahlung|jahresbonus|prämie|praemie|erfolgsprämie|gewinnbeteiligung|tantieme"),
    ("special", r"einmalzahlung|sonderzahlung|jahressonderzahlung|nachzahlung|sonderprämie|abfindung"),
    ("child", r"kindergeld|familienkasse|kindergeldzahlung"),
    (
        "salary",
        r"sala|lohn|gehalt|monatsgehalt|gehaltszahlung|gehaltsabrechnung|arbeitslohn|lohnzahlung|lohnabrechnung|arbeitsentgelt|bezüge|besoldung|vergütung|salary|payroll",
    ),
    ("support", r"unterhalt|kindesunterhalt|unterhaltszahlung|unterhaltsvorschuss"),
    ("rent", r"miete|kaltmiete|warmmiete|mieteinnahmen|mietzahlung|wohnungsmiete"),
    ("pension", r"rente|rentenzahlung|rentenversicherung|rentenservice|pension"),
]
MATCHERS = [(kind, re.compile(r"\b(?:" + pattern + r")\b")) for kind, pattern in PATTERNS]
SALARY_PATTERN = dict(MATCHERS)["salary"]


def classify(row, own):
    if row["cents"] <= 0 or not row["household"]:
        return
    if row["category"] == "Umbuchung" or row.get("peer") in own:
        row["incomeGroup"] = "transfer"
        return
    text = normalize(" ".join((row["purpose"], row["name"], row["shop"], row["category"])))
    kind = row.get("incomeKind")
    if not kind:
        kind = next((k for k, pattern in MATCHERS if pattern.search(text)), "other")
        if kind in SPECIAL and SALARY_PATTERN.search(normalize(row["purpose"])):
            row["incomeMixed"] = True
    row["incomeType"] = kind
    row["incomeGroup"] = "special" if kind in SPECIAL else "excluded" if kind in EXCLUDED else "other"


def split_combined(rows):
    """Derive a provisional split only for explicitly mixed, unambiguous wage credits."""
    from ledger import shift

    by_month = defaultdict(list)
    for r in rows:
        if r.get("incomeType") == "salary" or r.get("incomeMixed"):
            by_month[r["account"], normalize(r["shop"]), r["date"][:7]].append(r)
    for r in reversed(rows):
        if not r.get("incomeMixed"):
            continue
        stamp = date.fromisoformat(r["date"])
        stream = (r["account"], normalize(r["shop"]))
        if len(by_month[(*stream, r["date"][:7])]) != 1:
            continue
        amounts = []
        for i in range(1, 4):
            entries = by_month[(*stream, shift(stamp, "month", -i).isoformat()[:7])]
            if len(entries) != 1 or entries[0]["incomeType"] != "salary":
                break
            amounts.append(base_amount(entries[0]))
        if len(amounts) == 3 and len(set(amounts)) == 1 and r["cents"] > amounts[0]:
            r.update(incomeType="salary", incomeGroup="other", incomeExtra=r["cents"] - amounts[0])


def base_amount(row):
    return row["cents"] - row.get("incomeExtra", 0)


def monthly_series(data, rows, current):
    """Match one payment per calendar month, independently of a change in salary."""
    from ledger import shift

    groups = defaultdict(list)
    for row in rows:
        if row.get("incomeGroup") == "other":
            groups[(row["account"], normalize(row["shop"]), row["incomeType"])].append(row)
    result = []
    for (_, _, kind), items in groups.items():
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
        pay_day = round(median(int(r["date"][-2:]) for r in selected[:6]))
        due = due.replace(day=min(pay_day, (shift(due, "month") - timedelta(days=1)).day))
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
                )
            )
    return result


def detect_raise(items, current):
    """Two distinct, sustained pay levels. No gaps or isolated high payments."""
    from ledger import shift

    if len(items) < 6 or date.fromisoformat(items[0]["date"]) < current - timedelta(days=45):
        return
    last = date.fromisoformat(items[0]["date"])
    run = []
    for i, r in enumerate(items):
        if shift(last, "month", -i).isoformat()[:7] != r["date"][:7]:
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


def summarize(data, rows, series, current):
    by_series = defaultdict(list)
    for row in rows:
        if row.get("incomeType") and row.get("series") and row["status"] != "ignored":
            by_series[row["series"]].append(row)
    sources = []
    offers = []
    for group in series:
        items = by_series.get(group["id"])
        if not items:
            continue
        latest = items[0]
        kind = latest["incomeType"]
        for row in items:
            row["incomeGroup"] = "regular"
        period = group["period"]
        amounts = [base_amount(r) for r in items[:6]]
        estimate = sorted(amounts)[(len(amounts) - 1) // 4]
        if period != "month":
            estimate = base_amount(latest)
        offer = detect_raise(items, current) if kind == "salary" and period == "month" else None
        settings = data["series"].get(group["id"], {})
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
    return dict(
        types=TYPES,
        sources=sources,
        candidates=list(candidates.values()),
        raises=offers,
        monthly=sum(s["monthly"] for s in sources),
    )


def decide(data, fields, current):
    from ledger import overview

    now = current.isoformat()[:7]
    view = overview(data, current)
    offer = next((o for o in view["income"]["raises"] if o["id"] == fields["id"]), None)
    action = fields.get("decision")
    if not offer or action not in ("accept", "ignore"):
        raise ValueError("Dieser Vorschlag ist nicht mehr verfügbar.")
    if action == "accept":
        plan = view["plan"]
        if fields.get("previous") != plan["income"] or fields.get("amount") != offer["new"]:
            raise ValueError("Die Beträge haben sich geändert. Bitte neu laden.")
        data["budgets"][now] = dict(
            income=number(fields["income"]),
            housing=plan["housing"],
            fixed=plan["fixed"],
            limits=plan["limits"].copy(),
        )
        data["series"][offer["series"]] = dict(period="month", status="confirmed")
    data.setdefault("incomeDecisions", {})[offer["id"]] = action
