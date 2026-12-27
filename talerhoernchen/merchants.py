"""Local merchant aliases, matching on complete words only."""

import re
import unicodedata

# Simple Icons slug, display name, tile colour, default debit category, extra aliases
BRANDS = [
    ("aldinord", "ALDI Nord", "17539b", "Lebensmittel", []),
    ("aldisud", "ALDI Süd", "00549e", "Lebensmittel", ["aldi sued"]),
    ("amazon", "Amazon", "192435", "Einkäufe", ["amzn", "amazon eu", "amznmktplace"]),
    ("apple", "Apple", "242833", "Digitales", ["apple.com/bill"]),
    ("aral", "Aral", "0063ad", "Mobilität", []),
    (
        "deutschebahn",
        "Deutsche Bahn",
        "ec0016",
        "Mobilität",
        ["db fernverkehr", "db vertrieb", "db regio"],
    ),
    ("deutschepost", "Deutsche Post", "ffcc00", "Sonstiges", []),
    ("dhl", "DHL", "ffcc00", "Sonstiges", []),
    ("dm", "dm", "002878", "Drogerie", ["dm-drogerie markt", "dm drogeriemarkt"]),
    ("ebay", "eBay", "1364dc", "Einkäufe", []),
    ("edeka", "EDEKA", "13569e", "Lebensmittel", []),
    ("github", "GitHub", "252936", "Digitales", []),
    ("google", "Google", "4285f4", "Digitales", []),
    ("ikea", "IKEA", "0058a3", "Wohnen", []),
    ("kaufland", "Kaufland", "df051a", "Lebensmittel", []),
    ("klarna", "Klarna", "ffa7c2", "", []),
    ("lidl", "Lidl", "0050aa", "Lebensmittel", []),
    ("mcdonalds", "McDonald’s", "d41622", "Gastronomie", ["mcdonalds"]),
    ("mediamarkt", "MediaMarkt", "df001a", "Einkäufe", ["media markt"]),
    ("netflix", "Netflix", "101113", "Freizeit", []),
    ("o2", "O₂", "152d85", "Telefon & Internet", ["telefonica germany", "telefónica germany"]),
    ("openai", "OpenAI", "0e8b71", "Digitales", []),
    ("paypal", "PayPal", "003087", "", []),
    ("penny", "PENNY", "cd141f", "Lebensmittel", []),
    ("rewe", "REWE", "cc071e", "Lebensmittel", []),
    ("rossmann", "ROSSMANN", "b6172b", "Drogerie", []),
    ("saturn", "SATURN", "df5409", "Einkäufe", []),
    ("shell", "Shell", "d6291e", "Mobilität", []),
    ("spotify", "Spotify", "1ed760", "Freizeit", []),
    ("steam", "Steam", "172d47", "Freizeit", []),
    ("tmobile", "Telekom", "e20074", "Telefon & Internet", ["t mobile"]),
    ("uber", "Uber", "121212", "Mobilität", []),
    ("vodafone", "Vodafone", "e60000", "Telefon & Internet", []),
    ("youtube", "YouTube", "ff0000", "Freizeit", []),
    ("zalando", "Zalando", "f36116", "Einkäufe", []),
]
LOGOS = {slug: [name, "#" + color] for slug, name, color, *_ in BRANDS}
CATEGORIES = [
    "Wohnen",
    "Lebensmittel",
    "Mobilität",
    "Freizeit",
    "Drogerie",
    "Gastronomie",
    "Telefon & Internet",
    "Energie",
    "Versicherungen",
    "Gesundheit",
    "Einkäufe",
    "Digitales",
    "Sonstiges",
    "Einkommen",
    "Umbuchung",
]


def normalize(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


ALIASES = [
    (" " + normalize(term) + " ", slug, category)
    for slug, name, _, category, aliases in BRANDS
    for term in (name, *aliases)
]


PROCESSORS = {"paypal", "klarna"}


def identify(name, purpose, cents, *, skip_processors=False):
    party = normalize(name)
    details = normalize(purpose)
    for source in (party, details):
        for term, slug, category in ALIASES:
            if skip_processors and slug in PROCESSORS:
                continue
            if term in f" {source} ":
                return slug, category if cents < 0 else "Einkommen"
    if cents > 0:
        return "", "Einkommen"
    for pattern, category in (
        (r"miete|kaltmiete|warmmiete|hausverwaltung", "Wohnen"),
        (r"strom|stadtwerke|energie|gasabschlag", "Energie"),
        (r"versicherung|versicherungen|haftpflicht", "Versicherungen"),
        (r"aldi|supermarkt|bäckerei", "Lebensmittel"),
        (r"apotheke|medizin", "Gesundheit"),
        (r"tankstelle|deutschlandticket", "Mobilität"),
        (r"restaurant|café|pizzeria", "Gastronomie"),
    ):
        if re.search(r"\b(" + pattern + r")\b", party + " " + details):
            return "", category
    return "", ""


# A payment service may be the named counterparty for several different shops.
def automatic(name, purpose, cents):
    slug, category = identify(name, purpose, cents)
    if slug in PROCESSORS:
        shop, suggested = identify(name, purpose, cents, skip_processors=True)
        if shop:
            slug, category = shop, suggested
    return (LOGOS[slug][0] if slug else name), slug, category


def label(value, limit=80, *, optional=False):
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError(f"Bitte Text mit 1 bis {limit} Zeichen eingeben.")
    return value.strip()


def number(value, lower=0, upper=10**12):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("Ungültiger Betrag oder Zahlenwert.")
    return value


def validate_logo(value):
    if not isinstance(value, str):
        raise ValueError("Ungültiges Logo.")
    if value in ("", "auto") or value in LOGOS:
        return value
    # Custom images are re-rendered into a small PNG by the browser.
    import base64
    import struct

    if value.startswith("data:image/png;base64,") and len(value) < 110000:
        raw = base64.b64decode(value.split(",", 1)[1], validate=True)
        if (
            len(raw) > 24
            and raw.startswith(b"\x89PNG\r\n\x1a\n")
            and max(struct.unpack(">II", raw[16:24])) <= 160
        ):
            return value
    raise ValueError("Bitte ein kleines PNG-Logo wählen.")


def validate_rule(fields):
    conditions = fields.get("conditions")
    if not isinstance(conditions, list) or not 1 <= len(conditions) <= 16:
        raise ValueError("Bitte 1 bis 16 Bedingungen angeben.")
    clean = []
    for c in conditions:
        if not isinstance(c, dict) or c.get("field") not in (
            "name",
            "exact",
            "purpose",
            "iban",
            "direction",
            "account",
            "min",
            "max",
        ):
            raise ValueError("Bedingung nicht erkannt.")
        field = c["field"]
        value = c.get("value")
        if field in ("min", "max"):
            value = number(value)
        else:
            value = label(value, 200)
            if not normalize(value):
                raise ValueError("Bitte einen Suchbegriff eingeben.")
        clean.append(dict(field=field, value=value, join="and" if c.get("join") == "and" else "or"))
    return dict(
        name=label(fields.get("name")),
        category=label(fields.get("category", ""), 40, optional=True),
        logo=validate_logo(fields.get("logo", "auto")),
        conditions=clean,
        active=fields.get("active", True) is True,
    )


def test_condition(row, condition):
    field, val = condition["field"], condition["value"]
    if field == "direction":
        return val == ("in" if row["cents"] > 0 else "out")
    if field == "account":
        return row["account"] == val
    if field == "min":
        return abs(row["cents"]) >= val
    if field == "max":
        return abs(row["cents"]) <= val
    if field == "iban":
        return row.get("peer", "") == val.replace(" ", "").upper()
    if field == "exact":
        return normalize(row["name"]) == normalize(val)
    return normalize(val) in normalize(row[field])


def rule_matches(row, rule):
    # AND binds more tightly than OR, as in a sum of independent groups.
    result = True
    for i, condition in enumerate(rule["conditions"]):
        if not i or condition["join"] == "and":
            result = result and test_condition(row, condition)
        elif result:
            return True
        else:
            result = test_condition(row, condition)
    return result


def decorate(row, rules, own_ibans):
    item = row.copy()
    shop, logo, category = automatic(item["name"], item["purpose"], item["cents"])
    if item.get("peer") in own_ibans:
        category = "Umbuchung"
    for rule in rules:
        if rule["active"] and rule_matches(item, rule):
            shop = rule["name"]
            item["rule"] = rule["id"]
            if rule["logo"] != "auto":
                logo = rule["logo"]
            category = rule["category"] or category
            break
    item.update(shop=shop, logo=logo, manual="category" in row, category=row.get("category", category))
    return item
