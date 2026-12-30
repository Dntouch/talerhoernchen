"""Booked cash flow of the household for the periods in Plan & Ist."""

from bisect import bisect_right
from collections import Counter
from datetime import date, timedelta


def summaries(data, rows, periods, checks):
    """Use statement rows for cash and the historical budget for category comparisons."""
    accounts = data["accounts"]
    own = {a["iban"]: a["role"] for a in accounts.values() if a["iban"]}
    starts = [p["start"] for p in periods]
    grouped = [[] for _ in periods]
    for row in rows:
        if not row["household"] or row.get("card") or not row["cents"]:
            continue
        index = bisect_right(starts, row["date"]) - 1
        if index >= 0 and row["date"] <= periods[index]["through"]:
            grouped[index].append(row)

    differences = [
        issue for key, check in checks.items() if accounts[key]["role"] == "budget"
        for issue in [check["latest"], *check["earlier"]] if issue and issue["difference"]
    ]
    results = []
    previous_costs = Counter()
    for period, bookings in zip(periods, grouped):
        fixed_parts = {seq for key in ("housing", "fixed") for seq in period["bookings"].get(key, [])}
        costs = Counter()
        amounts = Counter()
        for row in bookings:
            amount = row["cents"]
            peer = own.get(row.get("peer"))
            # Only the household side of a savings transfer counts. The credit
            # at the destination and virtual allocations are never additional income.
            if row.get("settlement"):
                amounts["cards"] -= amount
            elif peer == "budget":
                amounts["transfers"] += amount
            elif row.get("goal") or peer in ("reserve", "child"):
                amounts["saving"] -= amount
            elif (peer and peer != "loan") or row["category"] == "Umbuchung":
                amounts["transfers"] += amount
            elif amount > 0:
                amounts["refunds" if row.get("incomeGroup") == "excluded" else "income"] += amount
            else:
                for part in row.get("parts") or [row]:
                    if part["seq"] in fixed_parts:
                        amounts["fixed"] -= part["cents"]
                        costs[part["category"] or row["shop"]] -= part["cents"]
                    else:
                        amounts["everyday"] -= part["cents"]

        # A transfer without a known destination affects the checking account,
        # but is not proof of an expense or newly earned money.
        change = sum(row["cents"] for row in bookings)
        surplus = change + amounts["saving"] - amounts["transfers"]
        start, through = period["start"], period["through"]
        result = dict(
            month=period["month"], start=start, through=through, offset=period["offset"],
            prorated=period["prorated"], count=len(bookings), change=change, surplus=surplus,
            income=amounts["income"], refunds=amounts["refunds"], fixed=amounts["fixed"],
            everyday=amounts["everyday"], cards=amounts["cards"], saving=amounts["saving"],
            transfers=amounts["transfers"],
            unchecked=any(issue["first"] <= through and issue["end"] >= start for issue in differences),
        )
        if bookings and period["offset"] < 0 and not result["unchecked"]:
            below = {key: limit - period["spent"][key] for key, limit in (period["plan"] or {}).items()
                     if key not in ("housing", "fixed") and 0 < period["spent"].get(key, 0) < limit}
            if below:
                key = max(below, key=below.get)
                result["underPlan"] = dict(name=key, amount=below[key])
            previous = results[-1] if results else None
            if (previous and previous["count"] and not previous["unchecked"]
                    and date.fromisoformat(previous["through"]) + timedelta(days=1) == date.fromisoformat(start)):
                result["delta"] = surplus - previous["surplus"]
                increases = {k: v - previous_costs[k] for k, v in costs.items() if 0 < previous_costs[k] < v}
                if increases:
                    key = max(increases, key=increases.get)
                    result["increase"] = dict(name=key, amount=increases[key])
        previous_costs = costs
        results.append(result)
    return results
