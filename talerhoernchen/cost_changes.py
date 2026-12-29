"""Possible rate changes on consecutive due dates of a household contract."""

from bisect import bisect_right
from datetime import date, timedelta
import re

from merchants import normalize

PER_YEAR = {"week": 52, "month": 12, "quarter": 4, "half": 2, "year": 1}
# Keep distinct identifiers apart even before the household sets up purpose rules.
CONTRACT = re.compile(
    r"\b(?:vertrag|vertragsnr|vertragsnummer|police|versicherungsschein|vk|mandat|kundennummer)"
    r" (?:nr )?(\w+)"
)


def rate_schedule(settings, candidates, anchor):
    """Apply approved rates from their first actual booking, keeping the original calendar."""
    changes = settings.get("priceChanges")
    if not changes:
        return None
    by_id = {r["id"]: r for r in candidates}
    steps = sorted((by_id[key]["date"], by_id[key]["cents"], by_id[old]["cents"])
                   for key, old in changes.items() if key in by_id and old in by_id)
    if not steps:
        return None
    days = [s[0] for s in steps]
    original = anchor["cents"] if anchor["date"] < days[0] else steps[0][2]
    rates = [original, *(s[1] for s in steps)]
    return lambda day: rates[bisect_right(days, day)]


def eligible(row):
    return (row["household"] and row["cents"] < 0 and row.get("status") != "ignored"
            and not any(row.get(k) for k in ("oneOff", "debt", "debtConflict", "card", "goal", "splits"))
            and row["category"] != "Umbuchung")


def adjacent(earlier, later, period):
    from ledger import shift

    due = shift(date.fromisoformat(earlier["date"]), period)
    return abs((date.fromisoformat(later["date"]) - due).days) <= (1 if period == "week" else 4)


def detect(data, candidates, current):
    """Candidates are newest first, already separated by account, merchant and purpose rules."""
    from ledger import on_schedule

    if len(candidates) < 2 or not eligible(candidates[0]):
        return None
    latest = candidates[0]
    change = next((i for i, row in enumerate(candidates) if row["cents"] != latest["cents"]), None)
    if change is None:
        return None
    first, previous = candidates[change - 1], candidates[change]
    # Both bookings are debits. A negative cost difference means a saving.
    delta = previous["cents"] - first["cents"]
    if (abs(delta) < 50 or latest["date"] > current.isoformat()
            or first["date"] < (current - timedelta(days=90)).isoformat()
            or data.get("dismissedCostChanges", {}).get(first["id"]) == previous["id"]
            or data.get("dismissedIncreases", {}).get(first["id"]) == previous["id"]):
        return None

    # A large jump can sit outside the usual amount tolerance and leave the
    # original series overdue. Use the actual cadence, not just series IDs.
    confirmed = previous.get("status") == "confirmed"
    anchor = previous["series"] if confirmed else previous["id"]
    settings = data["series"].get(anchor, {})
    if (settings.get("stopNow") or settings.get("endDate", "9999") < current.isoformat()
            or first["id"] in settings.get("priceChanges", {})):
        return None
    period = previous.get("period") or next((p for p in PER_YEAR if adjacent(previous, first, p)), None)
    if not period:
        return None
    # Two yearly insurance debits can be the only history available. Require
    # matching contract evidence before using a single unconfirmed baseline.
    annual = (period == "year" and previous["category"] == first["category"] == "Versicherungen"
              and (previous.get("peer") and previous.get("peer") == first.get("peer")
                   or previous["purpose"] and normalize(previous["purpose"]) == normalize(first["purpose"])))
    required = 1 if confirmed or annual else 3 if period == "week" else 2
    sample = candidates[:change + required]
    if len(sample) < change + required or any(r["cents"] != previous["cents"] for r in sample[change:]):
        return None
    if not confirmed and latest["category"] in ("Lebensmittel", "Drogerie", "Gastronomie", "Einkäufe"):
        return None
    if any(not eligible(r) or (r.get("status") == "confirmed" and r["series"] != anchor) for r in sample):
        return None
    if any(not adjacent(old, new, period) for new, old in zip(sample, sample[1:])):
        return None
    # Multiple debits in the same slot are ambiguous, even if the amounts fit.
    if len(candidates) > len(sample) and candidates[len(sample)]["date"] == sample[-1]["date"]:
        return None
    if len({r["peer"] for r in sample if r.get("peer")}) > 1:
        return None
    if len({tuple(CONTRACT.findall(normalize(r["purpose"]))) for r in sample}) > 1:
        return None
    if not confirmed and len({normalize(r["name"]) for r in sample}) > 1:
        return None
    if period == "week" and latest["date"] < (current - timedelta(days=14)).isoformat():
        return None
    if period == "month" and latest["date"] < (current - timedelta(days=45)).isoformat():
        return None

    # Month ends and bank holidays can move successive debits in opposite
    # directions. A proposed calendar must work for the whole sample. Never
    # move an explicitly confirmed contract to make a new charge fit.
    calendars = [data["entries"][anchor]] if confirmed else [previous, first]
    anchor = next((base["id"] for base in calendars
                   if all(on_schedule(row, base, period) for row in sample)), None)
    if not anchor:
        return None

    return dict(id=first["id"], previous=previous["id"], last=latest["id"], anchor=anchor,
                period=period, confirmed=confirmed, count=change,
                linked=confirmed and latest.get("series") == anchor,
                delta=delta, annual=delta * PER_YEAR[period])


def decide(data, fields, current):
    from ledger import classified

    alerts = []
    classified(data, current, price_changes=alerts)
    item = next((a for a in alerts if a["id"] == fields["id"]), None)
    if not item or any(fields.get(k) != item[k] for k in ("previous", "last", "anchor", "period", "confirmed")):
        raise ValueError("Die Zahlungen haben sich geändert. Bitte öffne die Übersicht erneut.")
    if fields["decision"] == "dismiss":
        data.setdefault("dismissedCostChanges", {})[item["id"]] = item["previous"]
        return
    if fields["decision"] != "confirm":
        raise ValueError("Bitte wähle, wie du mit der Preisänderung umgehen möchtest.")

    key = item["anchor"]
    settings = dict(data["series"].get(key, {}), status="confirmed", period=item["period"])
    settings["priceChanges"] = {**settings.get("priceChanges", {}), item["id"]: item["previous"]}
    updated = {**data["series"], key: settings}
    # Validate that the accepted bookings actually form one series before
    # replacing any settings. Leave transactions and saved limits untouched.
    rows, series = classified(dict(data, series=updated), current)
    matched = {r["id"] for r in rows if r.get("series") == key}
    if (not {item["id"], item["previous"], item["last"]} <= matched
            or not any(g["id"] == key and g["last"] == item["last"] for g in series)):
        raise ValueError("Die Buchungen passen nicht eindeutig zur Serie. Bitte prüfe die Zuordnung unter Fixkosten.")
    data["series"] = updated
