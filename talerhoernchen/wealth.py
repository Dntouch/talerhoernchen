"""Historical balances, loan instalments and separately tracked credit cards."""

from collections import Counter

from merchants import label, normalize, number


def timeline(data, current, debts):
    """Reconstruct month ends backwards from the last known booked balances."""
    from ledger import shift

    accounts = data["accounts"]
    balances = Counter()
    changes = Counter()
    today = current.isoformat()
    first = today
    # Loan statements carry signed bank balances. Debt totals show amounts owed.
    groups = {"reserve": ("reserves", 1), "loan": ("debt", -1)}
    for account in accounts.values():
        group, sign = groups.get(account["role"], ("accounts", 1))
        balances[group] += sign * account["balance"]
        first = min(first, account.get("asof") or today)
        for day, amount in account.get("balanceChanges", {}).items():
            changes[day[:7], group] += sign * amount
    for row in data["entries"].values():
        account = accounts[row["account"]]
        if row.get("card") or row["date"] > min(today, account.get("asof") or today):
            continue
        first = min(first, row["date"])
        group, sign = groups.get(account["role"], ("accounts", 1))
        changes[row["date"][:7], group] += sign * row["cents"]
    for debt in debts:
        first = min(first, debt["start"])
        balances["debt"] += debt["remaining"]
        changes[debt["start"][:7], "debt"] += debt["opening"]
        for item in debt["activity"]:
            changes[item["date"][:7], "debt"] += item["delta"]
    results = []
    for back in range(36):
        month = shift(current, "month", -back).isoformat()[:7]
        if month < first[:7]:
            break
        assets = balances["accounts"] + balances["reserves"]
        results.append(dict(month=month, accounts=balances["accounts"], reserves=balances["reserves"],
                            debt=balances["debt"], net=assets - balances["debt"]))
        for key in ("accounts", "reserves", "debt"):
            balances[key] -= changes[month, key]
    return results[::-1]


def payment_targets(data):
    """A loan account can receive payment references but has its own statement."""
    accounts = {key: a for key, a in data["accounts"].items() if a["role"] == "loan"}
    return data.get("debts", {}) | accounts


def keep_matches(data, key):
    """A rule change must never undo payments that were already matched."""
    targets = payment_targets(data)
    if "rule" not in targets[key]:
        return
    for row in data["entries"].values():
        if "debt" in row:
            continue
        probe = dict(row, household=data["accounts"][row["account"]]["role"] == "budget", category="")
        annotate(targets, probe)
        if probe.get("debt") == key:
            row["debt"] = key


def change(data, action, fields, current):
    from ledger import checked_date, ingest, uid

    debts = data.setdefault("debts", {})
    key = fields.get("id")
    today = current.isoformat()
    if action == "debt":
        old = debts[key] if key else {}
        kind = fields["kind"]
        start = checked_date(fields["start"])
        if kind not in ("loan", "card") or (old and kind != old["kind"]) or start > today:
            raise ValueError("Bitte Art und Startdatum prüfen.")
        key = key or uid()
        if old and start != old["start"]:
            keep_matches(data, key)
        if old and any(r["date"] < start and (r.get("debt") == key or r.get("card") == key)
                       for r in data["entries"].values()):
            raise ValueError("Vor diesem Datum gibt es bereits zugeordnete Buchungen.")
        debt = dict(old, id=key, kind=kind, name=label(fields["name"]), start=start,
                    opening=number(fields["opening"], 0 if kind == "card" else 1))
        if kind == "loan":
            # Thousandths of a percentage point, e.g. 3.125 % is stored as 3125.
            rate = fields.get("rateMilli")
            debt["rateMilli"] = number(rate, 0, 100000) if rate is not None else None
            if "Kreditrate" not in data["categories"]:
                data["categories"].append("Kreditrate")
        else:
            account = fields["account"]
            if data["accounts"][account]["role"] != "budget" or old and old["account"] != account:
                raise ValueError("Bitte ein festes Haushaltskonto für die Abrechnung wählen.")
            debt.update(account=account, day=number(fields["day"], 1, 31))
        debts[key] = debt
        if fields.get("booking"):
            link(data, fields["booking"], key, fields)
    elif action == "delete-debt":
        if any(row.get("card") == key for row in data["entries"].values()):
            raise ValueError("Bitte zuerst die erfassten Kartenkäufe entfernen.")
        keep_matches(data, key)
        del debts[key]
        for row in data["entries"].values():
            if row.get("debt") == key:
                row["debt"] = ""
                row.pop("interest", None)
    elif action == "debt-link":
        link(data, fields["booking"], key, fields)
    elif action == "stop-debt-rule":
        keep_matches(data, key)
        payment_targets(data)[key].pop("rule", None)
    elif action == "card-purchase":
        debt = debts[key]
        account = debt["account"]
        day = checked_date(fields["date"])
        cat = fields["category"]
        if debt["kind"] != "card" or not debt["start"] <= day <= today:
            raise ValueError("Bitte das Datum des Kartenkaufs prüfen.")
        if cat not in data["categories"] or cat in ("Einkommen", "Umbuchung"):
            raise ValueError("Bitte eine Ausgabenkategorie wählen.")
        # One budget expense, no movement on the bank account until settlement.
        ingest(data, account, data["accounts"][account]["balance"], [
            (day, label(fields["name"], 200), debt["name"], -number(fields["amount"], 1), uid()),
        ])
        row = next(reversed(data["entries"].values()))
        row.update(category=cat, card=key, local=True)


def link(data, booking, key, fields):
    row = data["entries"][booking]
    if not key:
        row.update(debt="")
        row.pop("interest", None)
        return
    debt = payment_targets(data).get(key)
    if not debt:
        raise ValueError("Bitte einen Kredit, ein Kreditkonto oder eine Kreditkarte auswählen.")
    if (row["cents"] >= 0 or row.get("card") or row.get("splits") or row.get("goal")
            or row["date"] < debt.get("start", "") or data["accounts"][row["account"]]["role"] != "budget"):
        raise ValueError("Bitte eine einzelne Abbuchung ab dem Startdatum auswählen.")
    if debt.get("kind") == "card" and debt["account"] != row["account"]:
        raise ValueError("Die Abbuchung gehört zu einem anderen Abrechnungskonto.")
    interest = fields.get("interest") if debt.get("kind") == "loan" else None
    if interest is not None:
        interest = number(interest, 0, -row["cents"])
    if fields.get("automatic") is True:
        text = label(fields.get("contains", ""), 160, optional=True)
        if not normalize(row["name"]) or text and (not normalize(text) or normalize(text) not in normalize(row["purpose"])):
            raise ValueError("Bitte den Empfänger und den Text im Verwendungszweck prüfen.")
        keep_matches(data, key)
        debt["rule"] = dict(account=row["account"], payee=row["name"], contains=text,
                            after=data["sequence"], since=row["date"])
    if debt.get("role") == "loan" and "Kreditrate" not in data["categories"]:
        data["categories"].append("Kreditrate")
    row["debt"] = key
    if interest is None:
        row.pop("interest", None)
    else:
        row["interest"] = interest


def annotate(targets, row):
    """Manual choices, including exclusions, win. Never guess between two contracts."""
    if row["cents"] >= 0 or not row["household"] or row.get("splits") or row.get("goal") or row.get("card"):
        return
    if not targets:
        return
    if "debt" not in row:
        hits = []
        for key, debt in targets.items():
            rule = debt.get("rule")
            if (rule and row["seq"] > rule["after"] and row["date"] >= max(debt.get("start", ""), rule["since"])
                    and row["account"] == rule["account"] and normalize(rule["payee"]) == normalize(row["name"])
                    and normalize(rule["contains"]) in normalize(row["purpose"])):
                hits.append(key)
        if len(hits) == 1:
            key = hits[0]
            row.update(debt=key, autoDebt=True)
        elif hits:
            row["debtConflict"] = True
    if row.get("debt"):
        if targets[row["debt"]].get("kind") == "card":
            row["category"] = "Umbuchung"
            row["settlement"] = True
        elif row["category"] in ("", "Umbuchung"):
            row["manual"] = False
            row["category"] = "Kreditrate"


def monthly_interest(balance, rate_milli):
    """Fixed nominal annual rate, one full month, rounded half up to cents."""
    return (balance * rate_milli + 600000) // 1200000


def summary(data, rows, current):
    debts = {key: dict(item, remaining=item["opening"], interest=0, activity=[], repaid=0)
             for key, item in data.get("debts", {}).items()}
    charged = set()
    for row in reversed(rows):
        key = row.get("debt") or row.get("card")
        # A linked Giro debit never pays down a statement balance a second time.
        if key not in debts or row["date"] > current.isoformat():
            continue
        debt = debts[key]
        interest = row.get("interest", 0)
        amount = -row["cents"]
        extra = 0
        estimated = pending = False
        if debt["kind"] == "loan":
            month = key, row["date"][:7]
            if "interest" not in row:
                # A second debit could be a special repayment. Never charge
                # another full month's interest until the user classifies it.
                rate = debt["rateMilli"]
                if rate is None or month in charged:
                    pending = True
                else:
                    interest = monthly_interest(debt["remaining"], rate)
                    pending = interest > amount
                    estimated = not pending
            if (estimated or interest > 0) and not pending:
                charged.add(month)
        if pending:
            delta = 0
            interest = 0
            debt["pending"] = debt.get("pending", 0) + 1
        elif row.get("card"):
            delta = amount
        else:
            principal = amount - interest
            if debt["kind"] == "loan":
                extra = max(0, principal - debt["remaining"])
                principal -= extra
            delta = -principal
            debt["interest"] += interest
            debt["repaid"] += principal
        debt["remaining"] += delta
        debt["activity"].append(dict(id=row["id"], date=row["date"], amount=amount, delta=delta,
                                     interest=interest, remaining=debt["remaining"], extra=extra,
                                     estimated=estimated, pending=pending))
    return list(debts.values())
