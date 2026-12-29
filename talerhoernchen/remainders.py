"""One-off category shifts and rules for positive balances at a period boundary."""

from collections import Counter, defaultdict

from ledger import number, uid


def change(data, action, fields, current):
    from ledger import overview

    view = overview(data, current, budget_offset=0)
    period = view["budgetPeriod"]
    if fields["start"] != period["start"] or not view["planSaved"] or not view["remainder"]:
        raise ValueError("Bitte den aktuellen Monatsplan speichern und das Restbudget erneut öffnen.")
    today = current.isoformat()
    if action == "undo-shift":
        if not any(item["id"] == fields["id"] for item in view["remainder"]["shifts"]):
            raise ValueError("Diese Verschiebung gehört nicht zum aktuellen Zeitraum.")
        del data["budgetShifts"][fields["id"]]
        return
    source = fields["source"]
    target = fields.get("target", "")
    keys = view["plan"]["limits"]
    if source not in keys:
        raise ValueError("Bitte ein vorhandenes Kategorienlimit auswählen.")
    if action == "shift-budget" or fields["mode"] == "other":
        if target not in keys or source == target:
            raise ValueError("Bitte eine andere Kategorie wählen.")
    if action == "shift-budget":
        amount = number(fields["amount"], 1)
        if amount > view["remainder"]["available"][source]:
            raise ValueError("Dafür ist nach offenen Zahlungen zu wenig Budget übrig.")
        key = uid()
        data.setdefault("budgetShifts", {})[key] = dict(
            id=key, date=today, source=source, target=target, amount=amount,
        )
        return
    mode = fields["mode"]
    if mode == "save":
        if fields.get("newPlan"):
            from planning import save_goal
            target = uid()
            save_goal(data, dict(id=target, kind="plan", name=fields["newPlan"], rate=0, art="piggy-bank"), current)
        if target not in data["goals"] or data["goals"][target]["account"]:
            raise ValueError("Bitte ein virtuelles Sparziel wählen.")
    elif mode not in ("free", "carry", "other"):
        raise ValueError("Unbekannte Auswahl für das Restbudget.")
    rule = dict(mode=mode, target=target if mode in ("save", "other") else "")
    data.setdefault("remainderRules", {}).setdefault(today, {})[source] = rule


def unlink_goal(data, key, current):
    """Keep closed-period savings when a pot changes to a separate account."""
    updates = data.get("remainderRules", {})
    today = current.isoformat()
    rules = {}
    for day in sorted(updates):
        if day <= today:
            rules.update(updates[day])
    for source, rule in rules.items():
        if rule["mode"] == "save" and rule["target"] == key:
            updates.setdefault(today, {})[source] = dict(mode="free", target="")


def calculate(data, periods, today):
    """Replay saved periods in order so late imports correct carry and savings exactly once."""
    rules = {}
    updates = iter(sorted(data.get("remainderRules", {}).items()))
    update = next(updates, None)
    shifts = list(data.get("budgetShifts", {}).values())
    extras = defaultdict(list)
    states = {}
    incoming = Counter()
    for period in periods:
        start, through = period["start"], period["through"]
        while update and update[0] <= through:
            rules.update(update[1])
            update = next(updates, None)
        if not period["plan"]:
            incoming.clear()
            continue
        limits = data["budgets"][period["month"]]["limits"]
        carry = {key: incoming[key] for key in limits if incoming[key]}
        delta = Counter(carry)
        applied = []
        for item in shifts:
            if (start <= item["date"] <= through and item["source"] in limits and item["target"] in limits):
                amount = min(item["amount"], max(0, period["plan"][item["source"]] + delta[item["source"]]))
                delta[item["source"]] -= amount
                delta[item["target"]] += amount
                applied.append(dict(item, amount=amount))
        pending = Counter()
        for bill in period["costs"]:
            if not bill["booked"] or bill["entry"] not in period["paidBills"]:
                pending[bill["key"]] += bill["amount"]
        for key, amount in period.get("openRates", {}).items():
            pending[key] += amount
        available = {}
        selected = {}
        incoming = Counter()
        for key in limits:
            rest = period["plan"][key] + delta[key] - period["spent"][key] - pending[key]
            available[key] = max(0, rest)
            rule = rules.get(key, {})
            mode, target = rule.get("mode"), rule.get("target")
            if mode == "other" and target not in limits:
                continue
            if mode == "save" and target not in data["goals"]:
                continue
            if not mode or mode == "free":
                continue
            selected[key] = rule
            if through >= today or rest <= 0:
                continue
            if mode == "save":
                extras[through[:7]].append(dict(goal=target, date=through, cents=rest, virtual=True, remainder=key))
            else:
                incoming[key if mode == "carry" else target] += rest
        states[start] = dict(
            rules=selected, available=available, carry=carry, delta=dict(delta), shifts=applied,
        )
    return states, extras


def adjusted(limits, state):
    if not state:
        return limits
    return {key: amount + state["delta"].get(key, 0) for key, amount in limits.items()}
