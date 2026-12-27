"""Local merchant aliases, matching on complete words only."""

import re
import unicodedata

# Slug, display name, debit category, aliases
BRANDS = [
    ("adobe", "Adobe", "Digitales", ["adobecc"]),
    ("aldinord", "ALDI Nord", "Lebensmittel", []),
    ("aldisud", "ALDI Süd", "Lebensmittel", ["aldi sued"]),
    ("amazon", "Amazon", "Einkäufe", ["amzn", "amazon eu", "amznmktplace"]),
    ("apple", "Apple", "Digitales", ["apple.com/bill"]),
    ("aral", "Aral", "Mobilität", []),
    ("audible", "Audible", "Digitales", []),
    ("buhl", "Buhl Data Service", "Digitales", ["buhl data", "buhldata", "buhldataservice"]),
    ("congstar", "congstar", "Telefon & Internet", []),
    ("dazn", "DAZN", "Freizeit", []),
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
    ("fraenk", "fraenk", "Telefon & Internet", []),
    ("github", "GitHub", "Digitales", []),
    ("google", "Google", "Digitales", []),
    ("ikea", "IKEA", "Wohnen", []),
    ("kaufland", "Kaufland", "Lebensmittel", []),
    ("klarna", "Klarna", "", []),
    ("lidl", "Lidl", "Lebensmittel", []),
    ("mcdonalds", "McDonald’s", "Gastronomie", ["mcdonalds"]),
    ("mediamarkt", "MediaMarkt", "Einkäufe", ["media markt"]),
    ("microsoft", "Microsoft", "Digitales", ["msft", "microsoftpayments"]),
    ("netflix", "Netflix", "Freizeit", []),
    ("o2", "O₂", "Telefon & Internet", ["telefonica germany", "telefónica germany"]),
    ("openai", "OpenAI", "Digitales", []),
    ("paypal", "PayPal", "", ["pay pal"]),
    ("penny", "PENNY", "Lebensmittel", []),
    ("rewe", "REWE", "Lebensmittel", []),
    ("rossmann", "ROSSMANN", "Drogerie", []),
    ("saturn", "SATURN", "Einkäufe", []),
    ("shell", "Shell", "Mobilität", []),
    ("simonmobile", "SIMon mobile", "Telefon & Internet", ["simonmobile"]),
    ("spotify", "Spotify", "Freizeit", []),
    ("steam", "Steam", "Freizeit", []),
    ("tmobile", "Telekom", "Telefon & Internet", ["t mobile"]),
    ("uber", "Uber", "Mobilität", []),
    ("vodafone", "Vodafone", "Telefon & Internet", []),
    ("youtube", "YouTube", "Freizeit", []),
    ("zalando", "Zalando", "Einkäufe", []),
]
# For direct payments these matches only supply artwork. Keep the original payee and category.
# Match specific companies before generic names such as "Stadtwerke" or "Parkhaus".
COMPANY_LOGOS = [
    ("1und1", "1&1", r"1und1|1 und 1|eins und eins"),
    ("aboutyou", "ABOUT YOU", r"about ?you"),
    ("action", "Action", r"^action(?: deutschland)?$"),
    ("afra", "AFRA Fahrzeugtechnik", r"afra fahrzeugtechnik"),
    ("aliexpress", "AliExpress", r"ali ?express"),
    ("allianz", "Allianz", r"^allianz(?! f(?:ü|ue)r\b)"),
    ("arag", "ARAG", r"arag"),
    ("avia", "AVIA", r"avia"),
    ("axa", "AXA", r"axa"),
    ("bauhaus", "BAUHAUS", r"bauhaus"),
    ("burgerking", "Burger King", r"burger ?king"),
    ("ca", "C&A", r"c und a|^c a"),
    ("cinemaxx", "CinemaxX", r"cinemaxx"),
    ("commerzbank", "Commerzbank", r"commerzbank"),
    ("deichmann", "Deichmann", r"^deichmann"),
    ("deutschegiganetz", "Deutsche GigaNetz", r"deutsche giga ?netz"),
    ("dfv", "Deutsche Familienversicherung", r"deutsche familienversicherung"),
    ("disneyplus", "Disney+", r"disney ?plus|disneypluscom"),
    ("dkb", "DKB", r"dkb|deutsche kreditbank"),
    ("dominos", "Domino’s", r"domino ?s"),
    ("douglas", "Douglas", r"^douglas|parf(?:ü|ue)merie douglas"),
    ("dpd", "DPD", r"dpd"),
    ("dps", "Dinslakener Parkhaus", r"dinslakener parkhaus"),
    ("easypark", "EasyPark", r"easy ?park"),
    ("enbw", "EnBW", r"enbw"),
    ("eon", "E.ON", r"e ?on"),
    ("erenja", "Erenja", r"erenja"),
    ("ernsting", "Bäckerei Ernsting", r"b(?:ä|ae)ckerei (?:konditorei )?ernsting"),
    ("ernstingsfamily", "Ernsting’s family", r"ernsting ?s fam(?:ily)?"),
    ("esso", "Esso", r"esso"),
    ("familienkasse", "Familienkasse", r"familien ?kasse"),
    (
        "arbeitsagentur",
        "Bundesagentur für Arbeit",
        r"bundesagentur f(?:ü|ue)r arbeit",
    ),
    ("fressnapf", "Fressnapf", r"fressnapf"),
    ("globus", "Globus", r"globus"),
    ("gls", "GLS", r"^gls(?! (?:bank|gemeinschaftsbank)\b)|general logistics systems"),
    ("hagebau", "hagebau", r"hagebau(?:markt)?"),
    ("hermes", "Hermes", r"^hermes(?:$| germany| paket\w*| logistik\w*| versand\w*| de)"),
    ("hit", "HIT", r"^hit(?:$| markt| supermarkt| handelsgruppe| verbrauchermarkt| \d+)"),
    ("hm", "H&M", r"h und m|^h m|hennes (?:und )?mauritz"),
    ("hornbach", "HORNBACH", r"hornbach"),
    ("hosteurope", "Host Europe", r"host ?europe"),
    ("hotwash", "HotWash", r"hot ?wash"),
    ("huk24", "HUK24", r"huk ?24"),
    ("hukcoburg", "HUK-COBURG", r"huk ?coburg"),
    ("hyland", "Hyland Software", r"hyland software"),
    ("jet", "JET", r"^jet(?:$| tank\w*| station| deutschland| energy| \d+)"),
    ("kartarena", "Kartarena Dinslaken", r"kart ?arena dinslaken"),
    ("kfc", "KFC", r"kfc|kentucky fried chicken"),
    ("kik", "KiK", r"^kik"),
    ("kraemer", "Krämer Pferdesport", r"kr(?:ä|ae)mer pferdesport|mega ?store schermbeck"),
    ("kreiswesel", "Kreis Wesel", r"kreis wesel"),
    (
        "landeshauptkassenrw",
        "Landeshauptkasse NRW",
        r"landeshauptkasse (?:des landes )?(?:nordrhein ?westfalen|nrw)",
    ),
    ("lesezeit", "Lesezeit Voerde", r"lesezeit voerde"),
    ("lichtblick", "LichtBlick", r"^lichtblick(?:$| se| energie\w*| strom)"),
    ("lieferando", "Lieferando", r"lieferando"),
    ("marktkauf", "Marktkauf", r"marktkauf"),
    ("michelbrink", "Michelbrink", r"michelbrink gmbh"),
    ("momox", "momox", r"momox"),
    (
        "mueller",
        "Müller",
        r"^m(?:ü|ue)ller(?:$| drogerie\w*| handels\w*| holding| ltd| filiale| \d+)"
        r"|drogerie(?:markt)? m(?:ü|ue)ller",
    ),
    ("nanunana", "Nanu-Nana", r"nanu ?nana"),
    ("netto", "Netto Marken-Discount", r"netto marken ?discount"),
    ("norma", "NORMA", r"^norma(?:$| lebensmittel\w*| filial\w*| markt| \d+)"),
    ("obi", "OBI", r"obi"),
    ("otto", "OTTO", r"^otto(?:$| de| gmbh| payments| versand| group| marketplace)|^ottoversand"),
    ("pferdefreunde", "Pferdefreunde Emmelsum", r"pferdefreunde emmelsum"),
    ("picnic", "Picnic", r"picnic"),
    ("primark", "Primark", r"primark"),
    ("rituals", "Rituals", r"rituals"),
    ("ruehl", "Fleischerei Rühl", r"r(?:ü|ue)hl fleisch|fleischerei (?:arnd )?r(?:ü|ue)hl"),
    ("schuelerhilfe", "Schülerhilfe", r"sch(?:ü|ue)lerhilfe"),
    (
        "sdk",
        "Süddeutsche Krankenversicherung",
        r"s(?:ü|ue|u)ddeutsche krankenversicherung|^sdk(?:$| krankenversicherung)",
    ),
    ("siemes", "Siemes Schuhcenter", r"schuhhaus siemes|siemes schuhcenter"),
    ("smythstoys", "Smyths Toys", r"smyths toys"),
    ("sparkasse", "Sparkasse", r"(?:kreis|stadt)?sparkasse"),
    ("stadtoberhausen", "Stadt Oberhausen", r"stadt oberhausen"),
    ("stadtvoerde", "Stadt Voerde", r"stadt voerde"),
    ("stadtwerkevoerde", "Stadtwerke Voerde", r"stadtwerke voerde"),
    ("stevenshuelsdonk", "Stevens & Hülsdonk", r"stevens (?:und )?h(?:ü|ue)lsdonk"),
    ("subway", "Subway", r"subway"),
    ("takko", "Takko", r"takko"),
    ("tegut", "tegut", r"tegut"),
    ("temu", "Temu", r"temu"),
    ("tesla", "Tesla", r"tesla"),
    ("thalia", "Thalia", r"thalia"),
    ("toom", "toom Baumarkt", r"toom"),
    ("toros", "Toros Döner Voerde", r"toros d(?:ö|oe)ner voerd?e"),
    ("totalenergies", "TotalEnergies", r"total ?energies|total tankstelle"),
    ("trinkgut", "trinkgut", r"trink ?gut|^getr(?:ä|ae)nke ?super ?markt voerde$"),
    ("ups", "UPS", r"ups|united parcel service"),
    ("vattenfall", "Vattenfall", r"vattenfall"),
    ("volksbank", "Volksbank", r"volksbank(?:en)?"),
    ("volkswohlbund", "VOLKSWOHL BUND", r"volkswohl ?bund"),
    ("wdr", "WDR", r"westdeutscher rundfunk|wdr"),
    ("weselmed", "WeselMED", r"wesel ?med"),
    ("westfalen", "Westfalen", r"^westfalen(?:$| ag| tank\w*| station| gas)"),
    ("woolworth", "Woolworth", r"woolworth"),
    ("wow", "WOW", r"^wow(?:$| tv| sky| streaming)|wowtv"),
]
GENERIC_ICONS = [
    ("atm", "Geldautomat", r"geldautomat|^sb voerde voerde de$"),
    ("bakery", "Bäckerei", r"\w*b(?:ä|ae)ckerei"),
    ("doener", "Döner", r"d(?:ö|oe)ner(?:imbiss|haus)?"),
    ("drinks", "Getränkemarkt", r"getr(?:ä|ae)nke ?(?:super ?)?markt"),
    ("hardware", "Baumarkt", r"baumarkt"),
    ("imbiss", "Imbiss", r"imbiss"),
    ("insurance", "Versicherung", r"\w*versicherung(?:en)?"),
    ("parking", "Parkhaus", r"parkhaus|parkplatz|tiefgarage"),
    ("pharmacy", "Apotheke", r"\w*apotheke"),
    ("pool", "Schwimmbad", r"hallenbad|freibad|schwimmbad"),
    ("print", "Druckerei", r"powerprint|druckerei|copyshop"),
    ("spa", "Wellness", r"salzvital voerde|salzgrotte"),
    ("stadtwerke", "Stadtwerke", r"stadtwerke"),
    ("tobacconist", "Tabakgeschäft", r"tabakstube|tabakwaren"),
    ("vet", "Tierarzt", r"tierarzt(?:praxis)?|tierklinik"),
    ("water", "Wasserversorgung", r"wasserversorgung|wasserwerk(?:e)?"),
    ("cityhall", "Rathaus", r"^rathaus"),
]
# Only use the transaction type when the payee has no logo of its own.
PURPOSE_ICONS = [
    ("pocketmoney", "Taschengeld", r"^taschengeld\b"),
    ("loan", "Darlehen", r"^(?:teilzahlung darlehen|darlehensrate)\b"),
    ("card", "Kartenzahlung", r"^(?:(?:visa )?debitkartenumsatz|girokartenumsatz)\b"),
]
LOGOS = {
    slug: dict(name=name, file=slug + ".png")
    for slug, name, *_ in [*BRANDS, *COMPANY_LOGOS, *GENERIC_ICONS, *PURPOSE_ICONS]
}
LOGOS["familienkasse"]["file"] = LOGOS["arbeitsagentur"]["file"]
# Reuse existing logos for local stores without applying the brand's category or name.
STORE_ALIASES = [
    ("aldisud", r"^aldi$|^aldi se (?:u |und )?co kg kurierweg 28 voerde"),
    ("edeka", r"^(?:1039|1083) stepper andr[eé] e ?k"),
]
COMPANY_PATTERNS = [
    (re.compile(rf"\b(?:{pattern})\b"), slug) for slug, *_, pattern in [*STORE_ALIASES, *COMPANY_LOGOS]
]
ICON_PATTERNS = COMPANY_PATTERNS + [
    (re.compile(rf"\b(?:{pattern})\b"), slug) for slug, _, pattern in GENERIC_ICONS
]
PURPOSE_PATTERNS = {slug: re.compile(pattern) for slug, _, pattern in PURPOSE_ICONS}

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


def extra_icon(name, patterns=ICON_PATTERNS):
    # Keep meaningful punctuation distinct from initials, dates and reference numbers.
    if "+" in name:
        name = re.sub(r"\bdisney\s*\+", "disneyplus ", name, flags=re.I)
    party = normalize(name.replace("&", " und "))
    return next((slug for pattern, slug in patterns if pattern.search(party)), "")


def purpose_icon(purpose):
    details = normalize(purpose)
    return next((slug for slug, pattern in PURPOSE_PATTERNS.items() if pattern.match(details)), "")


def identify(name, purpose, cents, *, skip_processors=False):
    party = normalize(name)
    details = normalize(purpose)
    for source in (party, details):
        # Some bank exports drop the umlaut in "Zahlung über Lastschrift".
        if "uber" in source:
            source = re.sub(r"\buber (?=lastschrift\w*\b)", "ueber ", source)
        padded = f" {source} "
        for term, slug, category in ALIASES:
            if skip_processors and slug in PROCESSORS:
                continue
            if term in padded:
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


PAYPAL_SELLER = re.compile(
    r"\b(?:ihr(?:e)? (?:einkauf|zahlung) bei\b|(?:pay\s?pal|pp)\s*\*+|"
    r"zahlung (?:(?:über|uber|ueber) lastschrift )?an\b)\s*([^,;/\n]+)",
    re.I,
)


def paypal_merchant(name, purpose, cents):
    # Prefer an explicit merchant over a brand mentioned elsewhere on the statement.
    for text in (purpose, name):
        match = PAYPAL_SELLER.search(text)
        if not match:
            continue
        seller = match[1].strip(" .-*")
        key = normalize(seller)
        if (
            not 1 <= len(seller) <= 80
            or not any(c.isalpha() for c in key)
            or re.match(r"(?:pay ?pal|abbuchung|lastschrift|[üu]e?ber lastschrift|zahlung)\b", key)
        ):
            continue
        slug, category = identify(seller, "", cents, skip_processors=True)
        company = slug or extra_icon(seller, COMPANY_PATTERNS)
        if company:
            return LOGOS[company]["name"], company, category
        return seller, extra_icon(seller) or "paypal", category

    # Other PayPal exports have only a reference and a description. Never use
    # the whole free-form description as a display name.
    slug, category = identify(name, purpose, cents, skip_processors=True)
    if not slug:
        description = re.sub(r"^(?:\d+/)?(?:PP\.\d+\.PP/)?\.\s*", "", purpose, flags=re.I)
        slug = extra_icon(description, COMPANY_PATTERNS)
    if slug:
        return LOGOS[slug]["name"], slug, category
    return None


# A payment service may be the named counterparty for several different shops.
def automatic(name, purpose, cents):
    slug, category = identify(name, purpose, cents)
    if slug == "paypal":
        merchant = paypal_merchant(name, purpose, cents)
        if merchant:
            return merchant
    elif slug in PROCESSORS:
        shop, suggested = identify(name, purpose, cents, skip_processors=True)
        if shop:
            slug, category = shop, suggested
    if slug:
        return LOGOS[slug]["name"], slug, category
    return name, extra_icon(name) or purpose_icon(purpose), category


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
            # A blanket PayPal rule with an automatic logo may still carry a
            # category or note. Keep the resolved seller for the booking row.
            if not (
                rule["logo"] == "auto"
                and normalize(rule["name"]) == "paypal"
                and re.search(r"\bpay ?pal\b", normalize(row["name"]))
            ):
                shop = rule["name"]
            if rule["logo"] != "auto":
                logo = rule["logo"]
            elif not logo or logo in PURPOSE_PATTERNS:
                logo = extra_icon(shop) or logo
            merchant_found = True
        if merchant_found and "noteRule" in item:
            break
    item.update(shop=shop, logo=logo, manual="category" in row, category=row.get("category", category))
    item["manualNote"] = "note" in row
    item.setdefault("note", "")
    return item
