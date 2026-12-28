"""One-time reconciliation of recurring assignments saved without a transfer history."""

from collections import Counter, defaultdict

import ledger
from planning import COST_KEYS, default_cost


def candidates(view):
    rows = {r["id"]: r for r in view["entries"]}
    items = []
    for group in view["series"]:
        if "budgetKey" not in group or group.get("periodCost"):
            continue
        last = rows[group["last"]]
        source = default_cost(group["costCategory"])
        target = group["budgetKey"]
        if source != target:
            # budgetKey already resolves category rules and per-series overrides.
            items.append(
                dict(id=group["id"], name=last["shop"], source=source, target=target, monthly=group["monthly"])
            )
    return items


def batches(items):
    # Treat moves sharing a position as a unit, including moves in both directions.
    by_key = defaultdict(list)
    for item in items:
        by_key[item["source"]].append(item)
        by_key[item["target"]].append(item)
    while by_key:
        keys = [next(iter(by_key))]
        batch = {}
        while keys:
            for item in by_key.pop(keys.pop(), ()):
                if item["id"] not in batch:
                    batch[item["id"]] = item
                    keys.extend((item["source"], item["target"]))
        yield list(batch.values())


def changes(items):
    delta = Counter()
    for item in items:
        delta[item["source"]] -= item["monthly"]
        delta[item["target"]] += item["monthly"]
    return delta


def amounts(plan, keys):
    return {k: plan[k] if k in COST_KEYS else plan["limits"].get(k, 0) for k in keys}


def adjusted(plan, delta):
    result = dict(plan, limits=plan["limits"].copy())
    for key, difference in delta.items():
        if not difference:
            continue
        values = result if key in COST_KEYS else result["limits"]
        value = values.get(key, 0) + difference
        if value < 0:
            raise ValueError("Der bisherige Planbetrag reicht für diese Auswahl nicht aus.")
        values[key] = ledger.number(value)
    if len(result["limits"]) > 60:
        raise ValueError("Für ein weiteres Monatslimit ist kein Platz mehr.")
    return result


def outstanding(items, plan, previous, suggested):
    """Only rule out a partial transfer when its debits and credits agree."""
    for batch in batches(items):
        delta = changes(batch)
        actual = amounts(plan, delta)
        expected = amounts(suggested, delta)
        if not any(delta.values()) or actual == expected:
            continue
        # A previous version may already have transferred some or all of the
        # series, even if neither plan follows the suggested amounts.
        if previous:
            earlier = amounts(previous, delta)
            if all(actual[k] == earlier[k] + delta[k] for k in delta):
                continue
            funded = {k for k in delta if k not in COST_KEYS and actual[k] == earlier[k] + delta[k]}
            paid = changes(item for item in batch if item["target"] in funded)
            if funded and all(actual[k] == earlier[k] + paid[k] for k in paid):
                batch = [item for item in batch if item["target"] not in funded]
        for group in batches(batch):
            # A partial transfer to the same target can coincidentally leave
            # a custom plan at the old suggested amounts. Never repeat it.
            if previous and any(
                earlier[item["source"]] > actual[item["source"]]
                and earlier[item["target"]] < actual[item["target"]]
                for item in group
            ):
                yield group, False
                continue
            # A limit already at its suggested amount may share the same
            # source with a different limit that still needs a transfer.
            remaining = [
                item
                for item in group
                if item["target"] in COST_KEYS or actual[item["target"]] != expected[item["target"]]
            ]
            missing = changes(remaining)
            if all(actual[k] + missing[k] == expected[k] for k in changes(group)):
                if not remaining:
                    continue
                yield remaining, True
            elif all(item["target"] not in COST_KEYS and actual[item["target"]] == 0 for item in group):
                yield group, True
            else:
                yield group, False


def prepare(data, current):
    """Return a new snapshot so the amounts and the completion marker are saved together."""
    if "budgetUpdate" in data or not data["budgets"]:
        return None
    if not any(a.get("recurring") for a in data.get("categoryAssignments", {}).values()) and not any(
        row.get("costGroup") for row in data["entries"].values()
    ):
        return None
    view = ledger.overview(data, current, budget_offset=0)
    month = view["budgetPeriod"]["month"]
    updated = dict(data, budgets=data["budgets"].copy(), budgetUpdate={})
    history = sorted(m for m in data["budgets"] if m <= month)
    if not history:
        return updated
    plan = view["plan"]
    previous = data["budgets"][history[-2]] if len(history) > 1 else None
    report = []
    for batch, automatic in outstanding(candidates(view), plan, previous, view["suggested"]):
        if automatic:
            try:
                plan = adjusted(plan, changes(batch))
            except ValueError:
                automatic = False
            else:
                updated["budgets"][month] = plan
        report.extend(dict(item, applied=automatic) for item in batch)
    if report:
        updated["budgetUpdate"] = dict(
            month=month,
            items=report,
            amounts=amounts(plan, changes(report)),
            createdLimits=sorted(plan["limits"].keys() - view["plan"]["limits"].keys()),
            inherited=history[-1] != month,
        )
    return updated


def visible(data, view):
    report = data.get("budgetUpdate")
    if not report or view["budgetPeriod"]["month"] != report["month"]:
        return None
    if amounts(view["plan"], report["amounts"]) != report["amounts"]:
        return None
    live = {item["id"]: item for item in candidates(view)}
    for item in report["items"]:
        current = live.get(item["id"])
        if not current or any(current[k] != item[k] for k in ("monthly", "source", "target")):
            return None
    return report


def finish(data, fields, current):
    """Apply just the difference from the automatic selection, once."""
    view = ledger.overview(data, current, budget_offset=0)
    report = visible(data, view)
    if not report or fields.get("month") != report["month"]:
        raise ValueError("Der Monatsplan hat sich geändert. Bitte die Übersicht neu laden.")
    chosen = fields["selected"]
    items = report["items"]
    if not isinstance(chosen, list) or not all(isinstance(key, str) for key in chosen):
        raise ValueError("Bitte die ausgewählten Zahlungen prüfen.")
    chosen = set(chosen)
    if not chosen <= {item["id"] for item in items}:
        raise ValueError("Bitte die ausgewählten Zahlungen prüfen.")
    delta = changes(item for item in items if item["id"] in chosen)
    delta.subtract(changes(item for item in items if item["applied"]))
    if any(delta.values()):
        plan = adjusted(view["plan"], delta)
        for key in report["createdLimits"]:
            if plan["limits"][key] == 0:
                del plan["limits"][key]
        # Undoing the last move must not leave a new monthly boundary
        # that prevents later edits to the inherited plan from taking effect.
        month = report["month"]
        budgets = data["budgets"]
        prior = max((key for key in budgets if key < month), default=None)
        if not chosen and report["inherited"] and plan == budgets.get(prior):
            budgets.pop(month, None)
        else:
            budgets[month] = plan
    data["budgetUpdate"] = {}
