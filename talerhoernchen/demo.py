"""Fictional, reproducible household. Never mixed with personal vaults."""

from datetime import date
from random import Random

from ledger import add_account, edit, empty, ingest, record_balance, save_rule, shift, uid
from planning import DAILY, FOOD, save_goal

DAY = date(2026, 12, 27)


def example():
    data = empty()
    main = add_account(data, "Girokonto ·· 4821", "budget", 91000)
    savings = add_account(data, "Tagesgeld ·· 3075", "reserve", 526500)
    kids = add_account(data, "Kinderkonten", "child", 230000)
    rows, transfers, deposits = [], [], []
    names = {}
    rng = Random(2026)

    def goal(name, kind, art, rate, target=0, opening=0, due="", period="year", account=savings):
        save_goal(
            data,
            dict(
                name=name,
                kind=kind,
                art=art,
                rate=rate * 100,
                target=target * 100,
                opening=opening * 100,
                due=due,
                period=period,
                account=account,
                match=name,
                day=29 if name == "Kinderkonto Leo" else 1,
            ),
            DAY,
        )
        names[name] = next(reversed(data["goals"]))

    goal("Familienurlaub", "goal", "beach", 250, 3000, 0, "2027-07-01")
    goal("Notgroschen", "goal", "umbrella", 150, 4000, 1500)
    goal("E-Bike", "goal", "bike", 100, 800, 0, "2027-05-01")
    goal("Kinderkonto Mia", "plan", "fox", 100, account=kids)
    goal("Kinderkonto Leo", "plan", "koala", 100, account=kids)
    goal("Kfz-Versicherung", "reserve", "car", 0, 720, 0, "2027-07-01")
    goal("Wasserabschlag", "reserve", "droplet", 0, 180, 0, "2027-02-01", "quarter")
    goal("Vereinsbeitrag", "reserve", "users", 0, 60, 55, "2027-01-01")
    goal("Hausinstandhaltung", "reserve", "house", 225, 2700, 0, "2027-12-01")

    fixed = [
        (1, "Nordlicht Studio", "Gehalt", 4982),
        (5, "Familienkasse", "Kindergeld", 518),
        (2, "Hausverwaltung Lindenhof", "Miete", -1350),
        (3, "Stadtwerke", "Energie", -215),
        (3, "Wasserverband", "Nebenkosten", -35),
        (4, "Telekom", "Telefon", -35),
        (7, "Autohaus Nord", "Leasing", -350),
        (9, "Familienversicherung", "Versicherung", -200),
        (10, "Spotify", "Premium", -13),
        (13, "Netflix", "Standard-Abo", -12),
        (28, "Vodafone", "Internet", -40),
    ]
    for back in range(12, -1, -1):
        m = shift(DAY.replace(day=1), "month", -back)

        def regular(day, name, purpose, value):
            when = m.replace(day=day)
            if when <= DAY:
                rows.append((when.isoformat(), name, purpose, value * 100, ""))

        for line in fixed:
            if line[2] == "Gehalt" and back < 4:
                regular(*line[:3], 5182 if back else 5932)
            else:
                regular(*line)
        if back == 12:
            regular(12, "Nordlicht Studio", "Weihnachtsgeld", 750)
        for actual, amount in (
            ("Kinderkonto Mia", 100),
            ("Kinderkonto Leo", 100),
            ("Familienurlaub", 250),
            ("Notgroschen", 150),
            ("E-Bike", 100),
            ("Kfz-Versicherung", 60),
            ("Vereinsbeitrag", 5),
            ("Wasserabschlag", 60),
            ("Hausinstandhaltung", 225),
        ):
            is_child = actual.startswith("Kinder")
            if back > 11 or (not is_child and back > 5) or (actual == "Kinderkonto Leo" and not back):
                continue
            when = m.replace(day=20 if actual.endswith("Leo") else 1)
            if actual in ("Wasserabschlag", "Vereinsbeitrag", "Hausinstandhaltung"):
                if not back or (back == 1 and actual == "Wasserabschlag"):
                    move_id = uid()
                    data["movements"][move_id] = dict(
                        id=move_id, goal=names[actual], date=when.isoformat(), cents=amount * 100
                    )
                continue
            regular(when.day, actual, "Sparrate", -amount)
            (deposits if is_child else transfers).append(
                (when.isoformat(), "Eigenübertrag", actual, amount * 100, "")
            )
        if back in (1, 4, 7, 10):
            regular(18, "Sportverein", "Mitgliedsbeitrag", -45)

        # Vary shopping dates and amounts, leaving exactly 210 EUR in the final week.
        food = [680, 862, 834, 791, 841, 810, 790, 886, 878, 823, 834, 790, 870][back]
        transport = 370 if not back else 438 + (back % 3 - 1) * 43
        fun = 380 if not back else 487 + (back % 3 - 1) * 61

        # Earlier shopping dates are deliberately irregular.
        def add(day, name, purpose, value):
            when = m.replace(day=rng.randint(1, 28) if back else day)
            rows.append((when.isoformat(), name, purpose, value * 100, ""))

        add(27, "REWE Markt Berlin", "Kartenzahlung", -60)
        add(25, "REWE City", "Kartenzahlung", -50)
        add(16, "REWE Markt Berlin", "Kartenzahlung", -104 - back % 4 * 17)
        add(12, "REWE City", "Kartenzahlung", -98 + back % 4 * 17)
        add(6, "REWE Markt Berlin", "Kartenzahlung", -70)
        add(19, "Bäckerei Kruse", "Kartenzahlung", -18 - back % 5 * 4)
        add(14, "dm", "Kartenzahlung", -77 + back % 5 * 4)
        add(7, "EDEKA", "Kartenzahlung", -127)
        add(11, "Lidl", "Kartenzahlung", -food + 604)
        add(23, "Aral", "Tankstelle", -80)
        add(14, "Deutsche Bahn", "Fahrkarten", -transport + 80)
        add(26, "Café Morgenrot", "Frühstück", -30)
        add(20, "Amazon", "Bestellung", -50)
        add(12, "Amazon", "Bestellung", -139)
        add(9, "PayPal", "Kartenzahlung", -fun + 219 + (45 if back in (1, 4, 7, 10) else 0))

    ingest(data, main, 91000, rows)
    ingest(data, savings, 526500, transfers)
    ingest(data, kids, 230000, deposits)
    data["updated"] = "2026-12-27T08:15:00+01:00"
    for key, stamp in (
        (main, data["updated"]),
        (savings, "2026-12-24T11:30:00+01:00"),
        (kids, "2026-12-17T17:45:00+01:00"),
    ):
        acc = data["accounts"][key]
        record_balance(acc, acc["balance"], "demo", stamp[:10], stamp)
    for row in data["entries"].values():
        if row["account"] != main:
            row["category"] = "Umbuchung"
    for _, name, _, _ in fixed:
        row = next(r for r in data["entries"].values() if r["name"] == name)
        edit(data, row["id"], {"period": "month"})
    for name, cat, aliases in [
        ("REWE", "Lebensmittel", ["REWE MARKT", "REWE CITY"]),
        ("Bäckerei Kruse", "Lebensmittel", ["Bäckerei Kruse"]),
        ("Wasserverband", "Wohnen", ["Wasserverband"]),
        ("Hausverwaltung Lindenhof", "Wohnen", ["Hausverwaltung Lindenhof"]),
        ("Stadtwerke", "Wohnen", ["Stadtwerke"]),
    ]:
        save_rule(
            data,
            dict(
                name=name,
                category=cat,
                retro=True,
                conditions=[dict(field="name", value=s) for s in aliases],
            ),
        )
    data["budgetSavings"] = {}
    for back in range(12, -1, -1):
        month = shift(DAY, "month", -back).isoformat()[:7]
        data["budgets"][month] = dict(
            income=550000,
            housing=160000,
            fixed=65000,
            limits={FOOD: 80000 if 5 < back < 12 else 85000, "Mobilität": 45000, DAILY: 50000},
        )
        data["budgetSavings"][month] = dict(
            reserve=35000 if not back else 12000 if back == 1 else 6000 if back <= 5 else 0,
            goal=50000 if back <= 5 else 0,
            plan=20000 if back < 12 else 0,
        )
    data["setup"] = True
    return data
