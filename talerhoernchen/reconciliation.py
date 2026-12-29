"""Compare dated, independently supplied balances with original account postings."""

from bisect import bisect_left
from collections import defaultdict
from datetime import date, timedelta

from merchants import normalize


def history(data, account):
    saved = data.get("balanceChecks", {}).get(account["id"])
    if saved is not None:
        return saved
    # A vault from before the first check may already have a dated bank balance.
    # A running balance updated by adding a local booking is not independent.
    day = account.get("asof")
    from_csv = account.get("balanceUpdated") and account.get("csv", {}).get("imported") == account["balanceUpdated"]
    if day and (account.get("balanceSource") in ("csv", "fints") or from_csv):
        return {day: dict(balance=account["balance"])}
    return {}


def last_day(data, account):
    return max(account.get("asof", ""), max(history(data, account), default=""))


def with_balance(points, day, balance, pending=0, *, opening=False):
    """One closing balance per calendar day. Never compare a day with itself."""
    if not day:
        return points
    item = dict(balance=balance)
    if pending:
        item["pending"] = pending
    if opening:
        item["opening"] = True
    return {**points, day: item}


def remember(data, account, day="", balance=None, pending=0, *, opening=False):
    """Keep legacy observations before overwriting account or CSV metadata."""
    saved = data.get("balanceChecks", {})
    points = history(data, account)
    if not day and (account["id"] in saved or not points):
        return
    # The CSV preview shares unchanged objects with the vault until confirmation.
    points = with_balance(points, day, balance, pending, opening=opening)
    data["balanceChecks"] = {**saved, account["id"]: points}


def postings(data, key):
    return [r for r in data["entries"].values() if r["account"] == key and not r.get("card")]


def clues(rows, first, end):
    """Suggest checks, never infer that similar purchases or quiet days are errors."""
    groups = defaultdict(list)
    days = set()
    for row in rows:
        days.add(row["date"])
        if row["cents"]:
            groups[row["date"], row["cents"]].append(row)
    similar = []
    for (day, amount), items in groups.items():
        if len(items) < 2:
            continue
        seen = {}
        for row in items:
            keys = [("name", normalize(row["name"])), ("peer", row.get("peer", ""))]
            # Compare original bank text, not a possibly edited shop or category.
            match = next((seen[k] for k in keys if k[1] and k in seen), None)
            if match:
                similar.append(dict(
                    date=day, cents=amount, name=row["name"][:80],
                    manual=bool(match.get("local") or row.get("local")),
                    changed=match["purpose"] != row["purpose"] or match["name"] != row["name"],
                ))
                break
            for key in keys:
                if key[1]:
                    seen[key] = row
        if len(similar) == 5:
            break

    # A CSV generally contains no reliable statement start date. A gap between
    # actual booking days is a clue only, not evidence that the file is partial.
    edges = [date.fromisoformat(first) - timedelta(days=1)]
    edges.extend(date.fromisoformat(day) for day in sorted(days))
    edges.append(date.fromisoformat(end) + timedelta(days=1))
    start, stop = max(zip(edges, edges[1:]), key=lambda pair: pair[1] - pair[0])
    gap = None
    if (stop - start).days > 1:
        gap = dict(first=(start + timedelta(days=1)).isoformat(), last=(stop - timedelta(days=1)).isoformat())
    return dict(similar=similar, gap=gap, manual=sum(bool(r.get("local")) for r in rows))


def assess(points, rows, asof, current_balance=None):
    """Rebuild intervals so a late import can resolve an earlier discrepancy."""
    dates = sorted(points)
    result = dict(status="initial" if asof else "undated", latest=None, earlier=[])
    if len(dates) < 2:
        return result

    # Only bank movements count. Each original row is counted once even if its
    # budget representation has parts, a savings goal or a loan allocation.
    periods = defaultdict(list)
    opening = points[dates[0]].get("opening")
    newer = False
    for row in rows:
        day = row["date"]
        if day > dates[-1]:
            newer = True
            continue
        index = bisect_left(dates, day, 1)
        if day > dates[0] or (day == dates[0] and opening):
            periods[index].append(row)
    for i in range(1, len(dates)):
        start, end = dates[i - 1], dates[i]
        items = periods[i]
        original = points[start]["balance"]
        incoming = sum(r["cents"] for r in items if r["cents"] > 0)
        outgoing = -sum(r["cents"] for r in items if r["cents"] < 0)
        expected = original + incoming - outgoing
        balance = points[end]["balance"]
        # The manual input in a preview does not have a final value yet.
        difference = balance - expected if balance is not None else None
        if i < len(dates) - 1 and not difference:
            continue
        first = start if i == 1 and opening else (date.fromisoformat(start) + timedelta(days=1)).isoformat()
        check = dict(start=start, first=first, end=end, opening=original, incoming=incoming,
                     outgoing=outgoing, count=len(items), expected=expected, balance=balance,
                     difference=difference, pending=points[end].get("pending", 0))
        if difference != 0:
            check.update(clues(items, first, end))
        if i == len(dates) - 1:
            result["latest"] = check
        else:
            result["earlier"].append(check)
    result["earlier"].reverse()
    # A running balance can change even on the day of a manual confirmation.
    changed = current_balance is not None and current_balance != points[dates[-1]]["balance"]
    if result["earlier"] or result["latest"]["difference"]:
        result["status"] = "difference"
    elif result["latest"]["difference"] is None:
        result["status"] = "pending"
    elif not asof:
        result["status"] = "undated"
    elif newer or changed or asof != dates[-1]:
        result["status"] = "outdated"
    else:
        result["status"] = "matched"
    return result


def summaries(data):
    grouped = defaultdict(list)
    for row in data["entries"].values():
        if not row.get("card"):
            grouped[row["account"]].append(row)
    return {key: assess(history(data, account), grouped[key], account.get("asof"), account["balance"])
            for key, account in data["accounts"].items() if account.get("balanceSource") != "demo"}
