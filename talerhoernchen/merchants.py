"""Local merchant aliases, matching on complete words only."""

import re
import unicodedata

# Slug, display name, debit category, aliases
BRANDS = [
    ("aldinord", "ALDI Nord", "Lebensmittel", []),
    ("aldisud", "ALDI Süd", "Lebensmittel", ["aldi sued"]),
    ("amazon", "Amazon", "Einkäufe", ["amzn", "amazon eu", "amznmktplace"]),
    ("apple", "Apple", "Digitales", ["apple.com/bill"]),
    ("aral", "Aral", "Mobilität", []),
    (
        "deutschebahn",
        "Deutsche Bahn",
        "Mobilität",
        ["db fernverkehr", "db vertrieb", "db regio"],
    ),
    ("deutschepost", "Deutsche Post", "Sonstiges", []),
    ("dhl", "DHL", "Sonstiges", []),
    ("dm", "dm", "Drogerie", ["dm-drogerie markt", "dm drogeriemarkt"]),
    ("ebay", "eBay", "Einkäufe", []),
    ("edeka", "EDEKA", "Lebensmittel", []),
    ("github", "GitHub", "Digitales", []),
    ("google", "Google", "Digitales", []),
    ("ikea", "IKEA", "Wohnen", []),
    ("kaufland", "Kaufland", "Lebensmittel", []),
    ("klarna", "Klarna", "", []),
    ("lidl", "Lidl", "Lebensmittel", []),
    ("mcdonalds", "McDonald’s", "Gastronomie", ["mcdonalds"]),
    ("mediamarkt", "MediaMarkt", "Einkäufe", ["media markt"]),
    ("netflix", "Netflix", "Freizeit", []),
    ("o2", "O₂", "Telefon & Internet", ["telefonica germany", "telefónica germany"]),
    ("openai", "OpenAI", "Digitales", []),
    ("paypal", "PayPal", "", []),
    ("penny", "PENNY", "Lebensmittel", []),
    ("rewe", "REWE", "Lebensmittel", []),
    ("rossmann", "ROSSMANN", "Drogerie", []),
    ("saturn", "SATURN", "Einkäufe", []),
    ("shell", "Shell", "Mobilität", []),
    ("spotify", "Spotify", "Freizeit", []),
    ("steam", "Steam", "Freizeit", []),
    ("tmobile", "Telekom", "Telefon & Internet", ["t mobile"]),
    ("uber", "Uber", "Mobilität", []),
    ("vodafone", "Vodafone", "Telefon & Internet", []),
    ("youtube", "YouTube", "Freizeit", []),
    ("zalando", "Zalando", "Einkäufe", []),
]
# These matches only supply artwork. Keep the original payee, grouping and category.
# Match specific companies before generic names such as "Stadtwerke" or "Parkhaus".
COMPANY_LOGOS = [
    ("action", "Action", r"^action(?: deutschland)?$"),
    ("deutschegiganetz", "Deutsche GigaNetz", r"deutsche giga ?netz"),
    ("dfv", "Deutsche Familienversicherung", r"deutsche familienversicherung"),
    ("dps", "Dinslakener Parkhaus", r"dinslakener parkhaus"),
    ("erenja", "Erenja", r"erenja"),
    ("ernsting", "Bäckerei Ernsting", r"b(?:ä|ae)ckerei (?:konditorei )?ernsting"),
    ("familienkasse", "Familienkasse", r"familien ?kasse"),
    (
        "arbeitsagentur",
        "Bundesagentur für Arbeit",
        r"bundesagentur f(?:ü|ue)r arbeit",
    ),
    ("nanunana", "Nanu-Nana", r"nanu ?nana"),
    ("netto", "Netto Marken-Discount", r"netto marken ?discount"),
    ("picnic", "Picnic", r"picnic"),
    ("stadtwerkevoerde", "Stadtwerke Voerde", r"stadtwerke voerde"),
    ("toom", "toom Baumarkt", r"toom"),
    ("toros", "Toros Döner Voerde", r"toros d(?:ö|oe)ner voerd?e"),
    ("trinkgut", "trinkgut", r"trink ?gut|^getr(?:ä|ae)nke ?super ?markt voerde$"),
    ("volksbank", "Volksbank", r"volksbank(?:en)?"),
]
GENERIC_ICONS = [
    ("bakery", "Bäckerei", r"\w*b(?:ä|ae)ckerei"),
    ("doener", "Döner", r"d(?:ö|oe)ner(?:imbiss|haus)?"),
    ("drinks", "Getränkemarkt", r"getr(?:ä|ae)nke ?(?:super ?)?markt"),
    ("hardware", "Baumarkt", r"baumarkt"),
    ("insurance", "Versicherung", r"\w*versicherung(?:en)?"),
    ("parking", "Parkhaus", r"parkhaus|parkplatz|tiefgarage"),
    ("stadtwerke", "Stadtwerke", r"stadtwerke"),
]
LOGOS = {
    slug: dict(name=name, file=slug + ".png")
    for slug, name, *_ in [*BRANDS, *COMPANY_LOGOS, *GENERIC_ICONS]
}
LOGOS["familienkasse"]["file"] = LOGOS["arbeitsagentur"]["file"]
ICON_PATTERNS = [
    (re.compile(rf"\b(?:{pattern})\b"), slug) for slug, _, pattern in [*COMPANY_LOGOS, *GENERIC_ICONS]
]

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
    for slug, name, category, aliases in BRANDS
    for term in (name, *aliases)
]


PROCESSORS = {"paypal", "klarna"}


def extra_icon(name):
    party = normalize(name)
    if party == "aldi":
        return "aldisud"
    return next((slug for pattern, slug in ICON_PATTERNS if pattern.search(party)), "")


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
        (
            r"miete|kaltmiete|warmmiete|wohnungsmiete|mietzahlung|hausverwaltung|hausgeld|"
            r"nebenkosten|nebenkostenabschlag|betriebskosten|wasserabschlag|wasserverband",
            "Wohnen",
        ),
        (
            r"strom|stromabschlag|stadtwerke|energie|gasabschlag|erdgas|fernwärme|heizkosten",
            "Energie",
        ),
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
    if slug:
        return LOGOS[slug]["name"], slug, category
    return name, extra_icon(name), category


def label(value, limit=80, *, optional=False):
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError(f"Bitte Text mit 1 bis {limit} Zeichen eingeben.")
    return value.strip()


def booking_note(value):
    return label(value, 1000, optional=True)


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
            value = label(value, 500 if field == "exact" else 200)
            if not normalize(value):
                raise ValueError("Bitte einen Suchbegriff eingeben.")
        clean.append(dict(field=field, value=value, join="and" if c.get("join") == "and" else "or"))
    return dict(
        name=label(fields.get("name")),
        category=label(fields.get("category", ""), 40, optional=True),
        note=booking_note(fields.get("note", "")),
        logo=validate_logo(fields.get("logo", "auto")),
        conditions=clean,
        active=fields.get("active", True) is True,
    )


def test_condition(row, condition):
    field, val = condition["field"], condition["value"]
    if field == "direction":
        return row["cents"] != 0 and val == ("in" if row["cents"] > 0 else "out")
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


def assignment_only(rule):
    # Existing vaults use categoryOnly for rules created from a booking.
    return rule.get("assignmentOnly") or rule.get("categoryOnly")


def decorate(row, rules, own_ibans):
    item = row.copy()
    shop, logo, category = automatic(item["name"], item["purpose"], item["cents"])
    if item.get("peer") in own_ibans:
        category = "Umbuchung"
    merchant_found = False
    for rule in rules:
        if merchant_found and not rule.get("note"):
            continue
        if not rule["active"] or not rule_matches(row, rule):
            continue
        # Notes have their own priority, independent of the category and merchant.
        if rule.get("note") and "noteRule" not in item:
            item["noteRule"] = rule["id"]
            item["autoNote" if "note" in row else "note"] = rule["note"]
        assignment = assignment_only(rule)
        if "rule" not in item and (rule["category"] or not assignment):
            item["rule"] = rule["id"]
            category = rule["category"] or category
        if not merchant_found and not assignment:
            shop = rule["name"]
            if rule["logo"] != "auto":
                logo = rule["logo"]
            elif not logo:
                logo = extra_icon(shop)
            merchant_found = True
        if merchant_found and "noteRule" in item:
            break
    item.update(shop=shop, logo=logo, manual="category" in row, category=row.get("category", category))
    item["manualNote"] = "note" in row
    item.setdefault("note", "")
    return item
