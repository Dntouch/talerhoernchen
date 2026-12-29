"""Purely offline tests. No bank credentials or network connections."""

import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
import app
import bank
import demo
import ledger
import merchants
import planning
from vault import Vault, VaultError


class MerchantIconTests(unittest.TestCase):
    def test_company_names_directly_and_through_paypal(self):
        examples = {
            "Globus Markthalle": "globus",
            "HIT Handelsgruppe": "hit",
            "tegut... gute Lebensmittel": "tegut",
            "NORMA Lebensmittelfilialbetrieb": "norma",
            "MUELLER HANDELS GMBH": "mueller",
            "Parfümerie Douglas": "douglas",
            "Rituals Cosmetics": "rituals",
            "OBI Markt": "obi",
            "BAUHAUS": "bauhaus",
            "Hornbach Baumarkt AG": "hornbach",
            "hagebaumarkt": "hagebau",
            "Esso Station": "esso",
            "JET Tankstelle": "jet",
            "TotalEnergies": "totalenergies",
            "Westfalen AG": "westfalen",
            "AVIA Tankstelle": "avia",
            "C&A Mode GmbH": "ca",
            "H & M": "hm",
            "Deichmann SE": "deichmann",
            "Takko Fashion": "takko",
            "Primark": "primark",
            "Burger King": "burgerking",
            "KFC": "kfc",
            "Subway": "subway",
            "Domino's Pizza": "dominos",
            "Microsoft Payments": "microsoft",
            "Adobe Systems": "adobe",
            "Disney+": "disneyplus",
            "DAZN": "dazn",
            "WOW TV": "wow",
            "Audible GmbH": "audible",
            "fraenk - eine Marke der Telekom Deutschland": "fraenk",
            "congstar GmbH": "congstar",
            "1&1 Telecom GmbH": "1und1",
            "SIMon mobile": "simonmobile",
            "Allianz Versicherungs-AG": "allianz",
            "AXA Versicherung": "axa",
            "ARAG Krankenversicherung-AG": "arag",
            "HUK-COBURG": "hukcoburg",
            "VOLKSWOHL BUND Lebensversicherung a.G.": "volkswohlbund",
            "Suddeutsche Krankenversicherung a.G.": "sdk",
            "Hermes Germany": "hermes",
            "DPD Deutschland": "dpd",
            "GLS Germany": "gls",
            "United Parcel Service": "ups",
            "OTTO Payments": "otto",
            "Temu": "temu",
            "AliExpress": "aliexpress",
            "ABOUT YOU": "aboutyou",
            "E.ON Energie": "eon",
            "EnBW": "enbw",
            "Vattenfall": "vattenfall",
            "LichtBlick SE": "lichtblick",
            "Buhl Data Service": "buhl",
        }
        for name, slug in examples.items():
            with self.subTest(name=name):
                self.assertEqual(merchants.automatic(name, "", -100)[1], slug)
                self.assertEqual(
                    merchants.automatic("PayPal", "PAYPAL *" + name, -100)[:2],
                    (merchants.LOGOS[slug]["name"], slug),
                )

    def test_catalog_names_and_payment_variants(self):
        for slug, name, *_ in [*merchants.BRANDS, *merchants.COMPANY_LOGOS]:
            if slug in merchants.PROCESSORS:
                continue
            with self.subTest(name=name):
                self.assertEqual(merchants.automatic(name, "", -100)[1], slug)
                self.assertEqual(merchants.automatic("PayPal", "PP*" + name, -100)[1], slug)
        for name, slug in {
            "ING-DiBa AG": "ing",
            "R+V Allgemeine Versicherung AG": "rv",
            "ARD ZDF Deutschlandradio Beitragsservice": "rundfunk",
            "Hauptzollamt Duisburg": "zoll",
            "NETTO ApS & Co. KG": "nettohund",
            "Volks- und Raiffeisenbank": "volksbank",
            "Baeckerei Buesch": "buesch",
            "Sostrene Grene": "sostrene",
            "1&1 IONOS SE": "ionos",
            "NISPA": "nispa",
            "AMZNPrime DE": "amazonprime",
            "ALDITALK": "alditalk",
            "LIDL CONNECT": "lidlconnect",
            "AdobeStock": "adobestock",
            "TK": "tk",
            "DAK": "dak",
            "Electronic Arts": "ea",
        }.items():
            with self.subTest(name=name):
                self.assertEqual(merchants.automatic(name, "", -100)[1], slug)
        for name in (
            "Blau und Grün", "TK Maxx", "Miles & More", "Visa Debitkartenumsatz",
            "Mastercard Abrechnung", "Netto", "Roller Reparatur", "Klaus Kamps",
        ):
            with self.subTest(name=name):
                self.assertEqual(merchants.automatic(name, "VISA Debitkartenumsatz", -100)[1], "card")

    def test_product_artwork_in_the_description_keeps_the_direct_payee(self):
        for name, purpose, logo in (
            ("Amazon", "D01-123 AMZNPrime DE", "amazonprime"),
            ("Apple", "Apple TV+", "appletv"),
            ("Adobe", "Adobe Stock", "adobestock"),
            ("Microsoft", "Xbox", "xbox"),
        ):
            with self.subTest(name=name):
                category = merchants.identify(name, "", -100)[1]
                self.assertEqual(merchants.automatic(name, purpose, -100), (name, logo, category))
        self.assertEqual(merchants.automatic("PayPal", "PP*Microsoft Xbox", -100)[:2], ("Xbox", "xbox"))
        self.assertEqual(merchants.automatic("PayPal", "PP*Amazon Prime", -100)[1], "amazonprime")
        self.assertEqual(merchants.automatic("Amazon", "AMZN Mktp DE", -100)[1], "amazon")

    def test_logo_coverage_uses_the_effective_icon(self):
        row = dict(name="Laden am Markt", purpose="Girokartenumsatz", cents=-100)
        self.assertEqual(merchants.decorate(row, [], set())["missingLogo"], "laden am markt")
        for choice, missing in [
            ("auto", True), ("", True), ("bakery", True), ("adac", False),
            ("data:image/png;base64,abc", False),
        ]:
            rule = dict(
                id="1", active=True, name="Laden", logo=choice, category="",
                conditions=[dict(field="exact", value=row["name"])],
            )
            with self.subTest(choice=choice):
                self.assertEqual("missingLogo" in merchants.decorate(row, [rule], set()), missing)
        paypal = dict(row, name="PayPal Europe")
        self.assertNotIn("missingLogo", merchants.decorate(paypal, [], set()))
        item = merchants.decorate(dict(paypal, purpose="PP*LADEN.AM MARKT"), [], set())
        self.assertEqual(item["missingLogo"], "laden am markt")

    def test_paypal_descriptions(self):
        for text, expected in (
            ("123/PP.7385.PP/. Microsoft Payments", ("Microsoft", "microsoft", "Digitales")),
            (
                "123/. fraenk - eine Marke der Telekom Deutschland",
                ("fraenk", "fraenk", "Telefon & Internet"),
            ),
            (
                "123/PP.7385.PP/. Buhl Data Service, Ihr Einkauf bei Buhl Data Service",
                ("Buhl Data Service", "buhl", "Digitales"),
            ),
            ("123/PP.7385.PP/. OTTO Payments", ("OTTO", "otto", "")),
            ("Ihr Einkauf bei Kleiner Laden, Bestellnummer 123", ("Kleiner Laden", "paypal", "")),
            ("PAYPAL *UBER BV", ("Uber", "uber", "Mobilität")),
            ("PAYPAL-ZAHLUNG UBER LASTSCHRIFT an NETFLIX /ABB.", ("Netflix", "netflix", "Freizeit")),
            ("PAYPAL-ZAHLUNG UBER LASTSCHRIFT an /ABBUCHUNG VOM PAYPAL-KONTO", ("PayPal", "paypal", "")),
            ("Zahlung über Lastschrift", ("PayPal", "paypal", "")),
            ("Zahlung ueber Lastschrift", ("PayPal", "paypal", "")),
            ("PP.1234.PP/. PayPal (Europe) S.à r.l. et Cie, S.C.A.", ("PayPal", "paypal", "")),
        ):
            with self.subTest(text=text):
                self.assertEqual(merchants.automatic("PayPal Europe", text, -100), expected)
        self.assertEqual(merchants.automatic("UBER B.V.", "", -100), ("Uber", "uber", "Mobilität"))
        self.assertEqual(merchants.automatic("PayPal", "PP*ADOBE", 100), ("Adobe", "adobe", "Einkommen"))

    def test_company_logos_replace_paypal_fallbacks_in_missing_list(self):
        for purpose, logo in (
            ("Ihr Einkauf bei Nabu Casa, Bestellnummer 123", "nabucasa"),
            ("PAYPAL *BITWARDEN INC", "bitwarden"),
            ("PP*JD Sports Fashion Germany B.V. und Co. KG", "jdsports"),
            ("123/PP.7385.PP/. ETSY IRELAND UNLIMITED COMPANY", "etsy"),
            ("PP*Backerei Schollin GmbH . Co.KG", "schollin"),
            ("PP*Campingplatz Auf dem Simpel", "simpel"),
            ("PP*Lehrerkolleg LK GmbH", "eduki"),
            ("PP*Valve Corporation", "valve"),
        ):
            with self.subTest(purpose=purpose):
                row = dict(name="PayPal Europe", purpose=purpose, cents=-100)
                item = merchants.decorate(row, [], set())
                self.assertEqual(item["logo"], logo)
                self.assertNotIn("missingLogo", item)

    def test_short_payee_names_in_missing_list(self):
        for name, logo, missing in (
            ("Getraenkesupermarkt", "drinks", True),
            ("Getr.nkesupermarkt/Voerde", "trinkgut", False),
            ("Landeshauptkasse des Landes", "landeshauptkassenrw", False),
            ("Landeshauptkasse des Landes Bayern", "card", True),
        ):
            with self.subTest(name=name):
                row = dict(name=name, purpose="Girokartenumsatz", cents=-100)
                item = merchants.decorate(row, [], set())
                self.assertEqual(item["logo"], logo)
                self.assertEqual("missingLogo" in item, missing)

    def test_paypal_automatic_rule_keeps_seller_and_respects_manual_values(self):
        row = dict(name="PayPal Europe", purpose="PAYPAL *Microsoft", cents=-100, category="Abo")
        rule = dict(
            id="1",
            active=True,
            name="PayPal",
            category="Sonstiges",
            note="Online",
            logo="auto",
            conditions=[dict(field="name", value="paypal")],
        )
        item = merchants.decorate(row, [rule], set())
        self.assertEqual((item["shop"], item["logo"]), ("Microsoft", "microsoft"))
        self.assertEqual(
            (item["category"], item["note"], item["name"]), ("Abo", "Online", "PayPal Europe")
        )
        custom = merchants.decorate(row, [dict(rule, name="Eigener Shop", logo="steam")], set())
        self.assertEqual((custom["shop"], custom["logo"]), ("Eigener Shop", "steam"))

    def test_icon_matches_preserve_names_and_categories(self):
        examples = {
            "Aldi": "aldisud",
            "ALBERT HEIJN 2275/WOGNUM": "albertheijn",
            "ALDI SE & Co. KG/Bahnhofstraße 145a/Voerde": "aldisud",
            "ALDI SE U. CO. KG": "aldisud",
            "ALDI SE U. CO. KG/BAHNHOFSTR. 145 A": "aldisud",
            "ALDI SE U. CO. KG/BAHNHOFSTR. 145 A/VOERDE/DE": "aldisud",
            "Allego.Holding.B.V./Arnhem": "allego",
            "APOTH.AM BERL.TOR/Wallstr. 4": "apowesel",
            "SP.ARDUINO.PROJEKTE/COTTBUS": "arduinoprojekte",
            "backWerk": "backwerk",
            "Bäder-Service Niederrhein GmbH": "baederservice",
            "BOCHOLTER BAEDER GMBH": "bahia",
            "BOCHOLTER.BAEDER.GMBH/BOCHOLT": "bahia",
            "Berensen, Dinslaken": "berensen",
            "SP.BERLYN.MODE/ETTEN.LEUR": "berlyn",
            "Bestseller": "bestseller",
            "Bestseller.AS/Amsterdam": "bestseller",
            "BFS Health Finance GmbH": "bfs",
            "BIG direkt gesund": "bigdirekt",
            "BIOTOPWILDPARK/ISSELBURG": "biotopwildpark",
            "Bistum Munster": "bistummuenster",
            "BITWARDEN INC": "bitwarden",
            "Bodymed GmbH": "bodymed",
            "Tierarztpraxis.Botzenha/Dinslaken": "botzenhardt",
            "BP": "bp",
            "BRAUHAUS.BERNKASTEL.KU/BERNKASTEL.KU": "brauhaus",
            "CCV.BUFKES.HORST/HORST": "bufkes",
            "Bundeskasse DO Halle": "bundeskasse",
            "Bundeskasse DO Trier": "bundeskasse",
            "CARDPOINT GA//Duisburg/DE": "cardpoint",
            "CARDPOINT GA//Ferschweiler/DE": "cardpoint",
            "CEWE Stiftung . Co. KGaA": "cewe",
            "CHRIST": "christ",
            "coeo Inkasso GmbH": "coeo",
            "COMET CINECENTER WESEL/In der Dudelpassage": "comet",
            "Comet.Cinecenter.Wesel/Wesel": "comet",
            "Contipark": "contipark",
            "CRUSE DINSLAKEN": "cruse",
            "Daytona.Kartbahn/Essen": "daytona",
            "Debeka Allgemeine Versicherung AG": "debeka",
            "De.Fretpot/HOLLUM": "defretpot",
            "Hotel.Rest..De.Jong/NES.AMELAND": "dejong",
            "DINamare/Am stadtbad": "dinamare",
            "Din Sport Shop/Dinslaken": "dinarena",
            "Dinos Diner/Bollendorf": "dinos",
            "Deutsche Pfadfinderschaft Sankt Georg - Stamm Spellen": "dpsg",
            "Easynews Holdings": "easynews",
            "Lehrerkolleg LK GmbH": "eduki",
            "MoI.eisprinzessin.at./123456": "eisprinzessin",
            "E-Plus Service GmbH E-Plus-Strasse 1": "eplus",
            "K11 Ersatzteilshop GmbH": "ersatzteilshop",
            "ETSY IRELAND UNLIMITED COMPANY": "etsy",
            "Die.FETTE.KUH/Koeln": "fettekuh",
            "LS.Cafe.Franck/Koeln": "franck",
            "GALERIA": "galeria",
            "GAR MBH/LISE-MEITNER-STR. 1": "gar",
            "Getränke Hoffmann": "getraenkehoffmann",
            "Global Village GmbH": "globalvillage",
            "Die Haftpflichtkasse VVaG": "haftpflichtkasse",
            "HALLESCHE Loeffelstrasse 34-38": "hallesche",
            "HanseMerkur Speziale Krankenversicherung AG": "hansemerkur",
            "AUTOMAT HEIDEPARK SOLTAU": "heidepark",
            "Heide Park Resort": "heidepark",
            "Helvetia Schweizerische Versicherungsgesellschaft AG": "helvetia",
            "House of U B.V": "houseofu",
            "Rheinische Elektrizitäts- und Gasversorgungsgesellschaft mbH": "immergruen",
            "IRRLAND GMBH CO KG GIR 12345678": "irrland",
            "Janitos Versicherung AG": "janitos",
            "JD OBERHAUSEN/OBERHAUSEN": "jdsports",
            "JD Sports Fashion Germany B.V. und Co. KG": "jdsports",
            "JEANS FRITZ": "jeansfritz",
            "Jumbo Supermarket": "jumbo",
            "Jumbo": "jumbo",
            "EisTheaterSchule Anjas Kids On Ice": "kids",
            "KLR Therapie Gesundheit": "klr",
            "KLR-Therapie und Gesundheit": "klr",
            "KNAUS Campingpark Bernkastel-Kues": "knaus",
            "KNAUS.Camping.Bernkaste/Bernkastel.Ku": "knaus",
            "Kraftfahrer-Schutz e.V.": "ks",
            "KUNST EN KITCHEN DEN HELD/DEN HELDER": "kunstkitchen",
            "Landal Callassande/CALLANTSOOG": "landal",
            "Landeshauptkasse des Landes": "landeshauptkassenrw",
            "LANDESKASSE DUESSELDORF": "landeshauptkassenrw",
            "Sanitaetshaus LANG Voerde": "lang",
            "De.Leistert.La.Selva/ROGGEL": "laselva",
            "Lauschke Caravan und Freizeit OHG": "lauschke",
            "LAVITA/KUMHAUSEN": "lavita",
            "LICHTBURG DINSLAKEN": "lichtburg",
            "MAINGAU.Energie.GmbH/Obertshausen": "maingau",
            "Mandalika Outdoor und Living Products GmbH": "mandalika",
            "mars kinotickets.online GmbH . Co. KG": "mars",
            "Der Maseizik": "maseizik",
            "Autohaus Matten GmbH": "matten",
            "MODO.KG/MOGENDORF": "mcdonalds",
            "MEDIAFIX GmbH": "mediafix",
            "Stadt Mülheim an der Ruhr": "muelheim",
            "Nabu Casa": "nabucasa",
            "OBELINK.VRIJETIJDSMARKT/WINTERSWIJK": "obelink",
            "ONLY": "only",
            "OrderYOYO A": "orderyoyo",
            "PPS Perfunctio Payment Services GmbH": "perfunctio",
            "Parkplatz.Mystery/Bruehl": "phantasialand",
            "Plus.Phicoop.Helden/HELDEN": "plusnl",
            "Zahnmedizinische Praxis Am Rathaus S.Terai": "praxisterai",
            "CCV.DE.PRINCEN.KEET/CALLANTSOOG": "princenkeet",
            "PUZZLES/Alte H.nxer Str. 114": "puzzles",
            "PVS Bayern GmbH": "pvsbayern",
            "RCI BANQUE S.A. NL Deutschland": "rcibanque",
            "Residenz.Koeln.eine.Ast/Hamburg": "residenz",
            "AUTOHOF.RHEINBOELLEN/Rheinboellen": "rheinboellen",
            "riverty": "riverty",
            "CCV.ROADHOUSE SNACKS AND/WOGNUM": "roadhouse",
            "Roompot Boomhiemke/Hollum": "roompot",
            "Roompot Service B.V.": "roompot",
            "ROOMPOT.NL.000123456/GOES": "roompot",
            "Backerei Schollin GmbH . Co.KG": "schollin",
            "Bäcker Schüren": "schueren",
            "SCHUFA Holding AG Kormoranweg 5": "schufa",
            "Senec GmbH": "senec",
            "CAMPING.SEVINK.MOLLE.B./WINTERSWYK.M": "sevink",
            "CAMPINGPLATZ AUF DEM SIMPE": "simpel",
            "De Snuusterij/HOLLUM": "snuusterij",
            "Blumen Spangenberg GmbH": "spangenberg",
            "SPAR.ENJOY.LEISTERT/ROGGEL": "spar",
            "SPRD.NET.AG/LEIPZIG": "spreadshirt",
            "Weingut.Stettler/Lieser": "stettler",
            "BAUCENTRUM STEWES DINSLAKEN": "stewes",
            "Bauzentrum.Stewes/Wesel": "stewes",
            "MODEPARTNER.TEN.HAVE/VOERDE": "tenhave",
            "SP.TESLABS/DETTELBACH": "teslabs",
            "Naturparkzent..Teufelss/Ernzen": "teufelsschlucht",
            "Parken.Teufelsschlucht/Ernzen": "teufelsschlucht",
            "TIBBER DEUTSCHLAND GMBH": "tibber",
            "TicketPAY Europe GmbH": "ticketpay",
            "Tiger.Jump.GmbH/Duesseldorf": "tigerjump",
            "Toros Doener": "toros",
            "Toros Doener/Bahnhofstr 74": "toros",
            "Getr.nkesupermarkt/Voerde": "trinkgut",
            "TUEV NORD MOBILITAET": "tuevnord",
            "TV Voerde": "tvvoerde",
            "Union Krankenversicherung AG": "ukv",
            "Valve Corporation": "valve",
            "vertbaudet": "vertbaudet",
            "2-RAD VORSTIUS, VOERDE": "vorstius",
            "Sport Voswinkel GmbH": "voswinkel",
            "Camping.Vreehorst.B.V./12345678": "vreehorst",
            "ONDER.DE.VUURTOREN/HOLLUM": "vuurtoren",
            "Vuurtoren/HOLLUM": "vuurtorenmuseum",
            "Wagenborg Passagiersdiensten B.V": "wagenborg",
            "waterdrop": "waterdrop",
            "WESTNETZ GmbH Dortmund": "westnetz",
            "Wheelheels GmbH . Co. KG": "wheelheels",
            "UZR.Hotel.Winzerverein/Zeltingen.Rac": "winzerverein",
            "Workhuman": "workhuman",
            "WUESTENROT BAUSPARKASSE AG": "wuestenrot",
            "ZARA - OBERHAUSEN/CENTROALLEE 247-248": "zara",
            "Zara": "zara",
            "RESTAURANT.ZUR.FA.HRE/KOELN": "zurfaehre",
            "Anjas Zwergkaninchen": "zwergkaninchen",
            "Baeckerei Ernsting/Markt": "ernsting",
            "Bäckerei Ernsting": "ernsting",
            "Netto Marken-Discount": "netto",
            "Dinslakener Parkhaus- Und": "dps",
            "Nanu-Nana": "nanunana",
            "Getraenkesupermarkt/Voerde": "trinkgut",
            "trinkgut": "trinkgut",
            "Deutsche Giganetz GmbH": "deutschegiganetz",
            "PICNIC BY BUCKAROO": "picnic",
            "toom Baumarkt": "toom",
            "Deutsche Familienversicherung": "dfv",
            "Action": "action",
            "Erenja AG Co. KG": "erenja",
            "Stadtwerke Voerde GmbH": "stadtwerkevoerde",
            "Toros.Doener/Voere": "toros",
            "Toros Döner Voerde": "toros",
            "Volksbank eG": "volksbank",
            "Bundesagentur für Arbeit - Familienkasse": "familienkasse",
            "Bundesagentur fuer Arbeit": "arbeitsagentur",
            "Schuelerhilfe GmbH Co. KG": "schuelerhilfe",
            "Schülerhilfe GmbH & Co. KG": "schuelerhilfe",
            "Marktkauf": "marktkauf",
            "HOTWASH HUENXE GIR 12345678": "hotwash",
            "Hot Wash Hünxe": "hotwash",
            "Landeshauptkasse des Landes Nordrhein - Westfalen": "landeshauptkassenrw",
            "Landeshauptkasse NRW": "landeshauptkassenrw",
            "DKB AG": "dkb",
            "KIK": "kik",
            "WESTDEUTSCHER RUNDFUNK WDR": "wdr",
            "Commerzbank AG": "commerzbank",
            "WeselMED GmbH": "weselmed",
            "Stadt Oberhausen": "stadtoberhausen",
            "FRESSNAPF 827 VOERDE": "fressnapf",
            "Fressnapf": "fressnapf",
            "HYLAND SOFTWARE, INC": "hyland",
            "Tesla?DE?Subscription": "tesla",
            "LESEZEIT VOERDE": "lesezeit",
            "Ruehl-Fleisch/Bahnhofstr. 58": "ruehl",
            "1039 STEPPER ANDRE E.K.": "edeka",
            "1083 STEPPER ANDRE E.K": "edeka",
            "EasyPark": "easypark",
            "Stadt Voerde, Kernverwal.": "stadtvoerde",
            "CinemaxX": "cinemaxx",
            "AFRA FAHRZEUGTECHNIK/Grenzstr. 209": "afra",
            "Smyths Toys - DE80/Berliner Str. 90/Duisburg-Meiderich/DE": "smythstoys",
            "Host Europe GmbH": "hosteurope",
            "Schuhhaus Siemes": "siemes",
            "Pferdefreunde Emmelsum e.V.": "pferdefreunde",
            "MICHELBRINK GMBH": "michelbrink",
            "ALDI SE U. CO. KG/KURIERWEG 28/VOERDE/DE": "aldisud",
            "BAHNHOFSTR//Niederrheinische Sparkasse RheinLippe/DE": "sparkasse",
            "RATHAUS//Niederrheinische Sparkasse RheinLippe/DE": "sparkasse",
            "KARTARENA/Dinslaken": "kartarena",
            "MEGA STORE SCHERMBECK / MUENSTE/Hufenkampweg 8": "kraemer",
            "Lieferando": "lieferando",
            "262 ERNSTINGS FAM.VOERDE": "ernstingsfamily",
            "Ernsting’s family": "ernstingsfamily",
            "STEVENS + HUELSDONK GMBH/Grenzstr. 222": "stevenshuelsdonk",
            "HUK24 AG": "huk24",
            "momox SE": "momox",
            "Thalia": "thalia",
            "Woolworth": "woolworth",
            "Kreis Wesel": "kreiswesel",
            "Bäckerei Schollin": "schollin",
            "GETRAENKESUPERMARKT ARICI": "trinkgutarici",
            "Imbiss.Minter/Dinslaken": "minter",
            "Imbiss Minter/Alexanderstr. 58 A": "minter",
            "Rochus-Apotheke": "rochus",
            "Wasserversorgung Voerde GmbH": "wasservoerde",
            "TIERARZTPRAXIS BOTZENHARDT/Rotbachstr. 7": "botzenhardt",
            "POWERPRINT": "powerprint",
            "HALLENBAD VOERDE/Am Hallenbad 11": "hallenbad",
            "Tabakstube in der Altstadt/Friedrichstr. 39 null": "tabakstube",
            "SALZVITAL VOERDE/Friedrich-Wilhelm-Str. 1-3": "salzvital",
        }
        for name, icon in examples.items():
            with self.subTest(name=name):
                cents = 25000 if icon in ("familienkasse", "hyland") else -100
                _, category = merchants.identify(name, "", cents)
                self.assertEqual(merchants.automatic(name, "", cents), (name, icon, category))
                self.assertIn("file", merchants.LOGOS[icon])

    def test_branch_names_and_short_statements_resolve_missing_logos(self):
        examples = {
            "ZAHNMEDIZINISCHE PRAXIS AM": "praxisterai",
            "Shafiq Terai": "praxisterai",
            "SCHREIBWAREN GROOS VOERDE": "groos",
            "Christoph Schulte-Ortbeck": "schulteortbeck",
            "Der Pflanzgarten": "pflanzgarten",
            "Deutsche Pfadfinder": "dpsg",
            "Erich Kästner Schule": "eksvoerde",
            "Hirsch Apotheke": "hirschvoerde",
            "Hirsch Apotheke Voerde": "hirschvoerde",
            "liveself.co/123456": "liveself",
            "PLUS Hollum": "plushollum",
            "CAMPINGPLATZ/SOLTAU": "simpel",
            "Hifima GmbH/Weierstrae 96": "tobebox",
            "HIFIMA GmbH/Weierstraße 96": "tobebox",
            "UZR.PREMIUM.Entertainme/Hamburg": "premiumkino",
            "CHINA.RESTAURANT.MING/DINSLAKEN": "ming",
            "Egbers.Food.Service/WINTERSWIJK": "restaurantobelink",
            "EISSPORTHALLE DINSLAKEN": "dinarena",
            "Enovos": "enovos",
            "FAIR PARKEN GMBH": "fairparken",
            "GAR MBH": "gar",
            "Genusswelten/Bocholt": "bahia",
            "Glueckauf-Apotheke Innenst": "glueckauf",
            "Haarwerkstatt Tanja Ar/Hunxe": "haarwerkstatt",
            "Helios Klinikum St. Johannes/Nordliche Munch": "helios",
            "Hollmann Presse": "hollmann",
            "Hubertus Apotheke Voerde": "hubertusvoerde",
            "HUELSERMANN VOERDE": "huelsermann",
            "MVZ EVKLN Duisburg": "evkln",
            "MVZ.EVKLN.DUISBURG/DUISBURG": "evkln",
            "NADEL-SPIEL, INH. GERD FEY": "nadelspiel",
            "Norma/Echternacherb": "norma",
            "RESTAURANT TAVERNA MYKONOS,": "mykonos",
            "Rheinische Elektrizitats- und Gasversorgungsgesellschaft mbH": "immergruen",
            "STEWES DINSLAKEN": "stewes",
            "STIFTUNG.ZOLLVEREIN/ESSEN": "zollverein",
            "STRAUSS.DEUTSCHLAND/OBERHAUSEN": "strauss",
            "Süddeutsche Versicherungen a. G.": "diesued",
            "SUZIES.FARM.B.V./AALTEN": "suziesfarm",
            "TIERAeRZTL.KLINIK, DUISBURG": "kaiserberg",
            "Zettle-.Haus des Kindes B/Dinslaken": "bartz",
        }
        for name, icon in examples.items():
            with self.subTest(name=name):
                row = dict(name=name, purpose="Girokartenumsatz", cents=-100)
                item = merchants.decorate(row, [], set())
                self.assertEqual((item["shop"], item["logo"]), (name, icon))
                self.assertNotIn("missingLogo", item)

    def test_new_paypal_sellers_replace_the_processor_logo(self):
        for seller, icon in (
            ("E Scooter Center Kassel e.K", "escooterkassel"),
            ("Fit For Me B.V", "fitforme"),
            ("Gelato ASA", "gelato"),
            ("My Mini Factory Ltd", "myminifactory"),
            ("Ruhls Bestes GmbH", "ruehlsbestes"),
            ("PLUS Hollum", "plushollum"),
        ):
            with self.subTest(seller=seller):
                row = dict(name="PayPal", purpose="Ihr Einkauf bei " + seller, cents=-100)
                item = merchants.decorate(row, [], set())
                self.assertEqual((item["shop"], item["logo"]), (merchants.LOGOS[icon]["name"], icon))
                self.assertNotIn("missingLogo", item)

    def test_generic_payees_do_not_get_local_company_logos(self):
        examples = {
            "Bäckerei Kruse": "bakery",
            "Neustädter Parkhaus": "parking",
            "Getraenkesupermarkt/Ort": "drinks",
            "Getraenkesupermarkt": "drinks",
            "Getränkemarkt": "drinks",
            "Stadtwerke Neustadt GmbH": "stadtwerke",
            "Imbiss.Doener/Ort": "doener",
            "Toros Döner Oelde": "doener",
            "Baumarkt Nord": "hardware",
            "Beispielversicherung": "insurance",
            "Imbiss am Markt": "imbiss",
            "SB-Voerde//Voerde/DE": "atm",
            "RATHAUS//Niederrheinisch": "cityhall",
            "Markt-Apotheke": "pharmacy",
            "Center Apotheke": "pharmacy",
            "B.RGERB.RO": "cityhall",
            "Hirsch Apotheke Hamburg": "pharmacy",
            "Hubertus Apotheke": "pharmacy",
            "Glückauf-Apotheke Essen": "pharmacy",
            "TIERAeRZTL.KLINIK, ESSEN": "vet",
            "Tierärztl. Klinik Duisburg Nord": "vet",
            "PARKEN FRANKFURT HBF": "parking",
            "WINKELMANN TABAK LOTT WESEL": "tobacconist",
            "Wasserversorgung Neustadt GmbH": "water",
            "Tierarztpraxis am Markt": "vet",
            "Druckerei Neustadt": "print",
            "Hallenbad Neustadt": "pool",
            "Tabakstube am Bahnhof": "tobacconist",
            "Salzgrotte am See": "spa",
        }
        for name, icon in examples.items():
            with self.subTest(name=name):
                self.assertEqual(merchants.automatic(name, "", -100)[1], icon)

    def test_purpose_icons_are_fallbacks_without_personal_name_rules(self):
        for purpose, icon in (
            ("Taschengeld", "pocketmoney"),
            ("Teilzahlung Darlehen", "loan"),
            ("VISA Debitkartenumsatz vom 01.01.2026", "card"),
            ("Girokartenumsatz", "card"),
            ("Kein Taschengeld", ""),
        ):
            with self.subTest(purpose=purpose):
                row = dict(name="Beispiel", purpose=purpose, cents=-100)
                self.assertEqual(merchants.automatic(**row), ("Beispiel", icon, ""))
                self.assertEqual(merchants.automatic("Marktkauf", purpose, -100)[1], "marktkauf")
                rule = dict(
                    id="1",
                    active=True,
                    name="Marktkauf",
                    category="",
                    conditions=[dict(field="name", value="Beispiel")],
                )
                for choice in ("auto", "", "dkb"):
                    item = merchants.decorate(row, [dict(rule, logo=choice)], set())
                    self.assertEqual(item["logo"], "marktkauf" if choice == "auto" else choice)

    def test_local_aliases_do_not_match_unrelated_payees(self):
        for name in (
            "Landeshauptkasse Bayern",
            "Landeshauptkasse des Landes Hessen",
            "Landeskasse Hamburg",
            "ALDI SE U. CO. KG/Andere Filiale",
            "ALDI SE U. CO. KG/BAHNHOFSTR. 145 A/Anderstadt",
            "Bistum Essen",
            "Jumbo Transport",
            "Nur ein Bestseller",
            "Zara Beispiel",
            "Christ Max",
            "KLR Praxis",
            "Hallesche Straße 1",
            "Ein Spar Konto",
            "MODO KG/Anderstadt",
            "GAR MBH/Andere Straße 1",
            "Deutsche Pfadfinder Berlin",
            "Zahnmedizinische Praxis am Markt",
            "Campingplatz/Soltau Nord",
            "Restaurant Taverna Mykonos Berlin",
            "Maxisanistop - NYX",
            "Erich Kästner Schule Hamburg",
            "China Restaurant Ming Essen",
            "Klinikum St. Johannes",
            "Strauss Max",
            "Gelato Venezia",
            "Haarwerkstatt",
            "Voerde Friedrichsfeld//Voerde/DE",
            "Voerde Bahnhofstr.//Voerde/DE",
            "Lichtburg Essen",
            "Prüfstelle Wesel",
            "Spellen//Voerde/DE",
            "1234 STEPPER ANDRE E.K.",
            "KIKERIKI",
            "Bausparkasse",
            "Lesezeit Berlin",
            "Kartarena Berlin",
            "Mega Store Berlin",
            "SB Tankstelle",
            "Schülerhilfeverein",
            "Maria Müller",
            "Müller Max",
            "Otto Beispiel",
            "Land Nordrhein-Westfalen",
            "GLS Gemeinschaftsbank",
            "Hitzefrei",
            "Hausnummer 1.1",
            "Familie Hermes",
            "Allianz für Bildung",
        ):
            with self.subTest(name=name):
                self.assertFalse(merchants.automatic(name, "", -100)[1])

    def test_specific_brands_and_explicit_rules_take_priority(self):
        for name, expected in (("ALDI Nord", "aldinord"), ("ALDI SUED", "aldisud")):
            self.assertEqual(merchants.automatic(name, "", -100)[1], expected)
        for name in ("Netto Gehalt", "Action Sport", "Vivaldi", "Musterbank"):
            self.assertFalse(merchants.automatic(name, "Kartenzahlung", -100)[1])
        row = dict(name="Netto Marken-Discount", purpose="", cents=-100)
        for choice in ("", "picnic", "bakery"):
            rule = dict(
                id="1",
                active=True,
                name="Markt",
                category="",
                logo=choice,
                conditions=[dict(field="name", value="Netto")],
            )
            self.assertEqual(merchants.decorate(row, [rule], set())["logo"], choice)

    def test_all_selectable_logos_are_square_local_pngs(self):
        directory = Path(merchants.__file__).parent / "static" / "logos"
        files = {item["file"] for item in merchants.LOGOS.values()}
        self.assertEqual(files, {p.name for p in directory.iterdir() if p.suffix != ".md"})
        for filename in files:
            with self.subTest(filename=filename):
                self.assertTrue(filename.endswith(".png"))
                header = (directory / filename).read_bytes()[:24]
                self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(header[12:16], b"IHDR")
                self.assertEqual(int.from_bytes(header[16:20], "big"), 128)
                self.assertEqual(int.from_bytes(header[20:24], "big"), 128)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.data = ledger.empty()
        self.a = ledger.add_account(self.data, "Giro", "budget", 50000, "DE111")
        self.b = ledger.add_account(self.data, "Tagesgeld", "reserve", 10000, "DE222")

    def book(self, day, cents=-1200, name="Test Shop", text="Kino", peer=""):
        ledger.ingest(self.data, self.a, 50000, [(day, name, text, cents, "", peer)])
        return next(reversed(self.data["entries"]))

    def view(self):
        return ledger.overview(self.data, demo.DAY)

    def test_demo_matches_plan(self):
        d = ledger.overview(demo.example(), demo.DAY)
        plan = d["plan"]
        self.assertEqual(d["suggested"]["housing"], 160000)
        self.assertEqual(d["suggested"]["fixed"], 65000)
        self.assertEqual(d["suggested"]["samples"], 12)
        self.assertEqual(plan["limits"], d["suggested"]["limits"])
        self.assertEqual(plan["income"], 550000)
        self.assertEqual(
            plan["income"]
            - plan["fixed"]
            - plan["housing"]
            - sum(plan["limits"].values())
            - sum(g["monthly"] for g in d["goals"]),
            40000,
        )
        self.assertEqual(d["budgetFixed"]["fixed"], 62500)
        self.assertEqual(d["budgetLimits"][planning.DAILY], 52500)
        self.assertEqual(sum(d["budgetLimits"].values()) - sum(d["spending"].values()), 37000)
        self.assertEqual(d["forecast"]["pace"], 4806)
        self.assertEqual(d["forecast"]["points"][4]["estimateBalance"], 91000 - 4000 - 10000 - 23215)
        self.assertEqual(d["forecast"]["points"][4]["balance"], 91000 - 4000 - 10000 - 37000)
        self.assertEqual(d["stats"][-1]["total"], 60000)
        self.assertEqual(d["stats"][-1]["reserve"], 35000)
        self.assertEqual([x["period"] for x in d["series"] if x["status"] == "suggested"], ["quarter"])

    def test_idempotent_overlapping_import_keeps_twins_and_edits(self):
        item = ("2026-12-01", "Bäcker", "Brot", -345, "")
        self.assertEqual(ledger.ingest(self.data, self.a, 1000, [item, item]), 2)
        key = next(iter(self.data["entries"]))
        ledger.edit(self.data, key, {"category": "Frühstück"})
        self.assertEqual(ledger.ingest(self.data, self.a, 2000, [item, item]), 0)
        self.assertEqual(self.data["entries"][key]["category"], "Frühstück")
        self.assertEqual(len(self.data["entries"]), 2)
        self.assertEqual(self.view()["balance"], 2000)
        self.assertEqual(ledger.ingest(self.data, self.b, 0, [item]), 1)

    def test_rule_priority_and_exceptions(self):
        key = self.book("2026-12-15")
        self.book("2026-12-16", text="Treffer")
        self.book("2026-12-17", name="Alternative")
        self.book("2026-12-18", name="Andere")
        self.book("2026-12-19", text="Treffer", cents=1500)
        rule = dict(
            name="Kinohaus",
            category="Freizeit",
            retro=True,
            conditions=[
                dict(field="name", value="Test"),
                dict(field="purpose", value="Treffer", join="and"),
                dict(field="direction", value="out", join="and"),
                dict(field="name", value="Alternative"),
            ],
        )
        self.assertEqual(len(ledger.preview(self.data, rule)), 2)
        ledger.save_rule(self.data, rule)
        ledger.edit(self.data, key, dict(category="Persönlich"))
        ledger.save_rule(
            self.data,
            dict(
                name="Laden",
                category="Mobilität",
                retro=True,
                conditions=[dict(field="exact", value="Test Shop")],
            ),
        )
        v = self.view()["entries"]
        self.assertEqual(v[-1]["category"], "Persönlich")
        self.assertEqual(v[-2]["category"], "Mobilität")
        self.assertEqual(v[-3]["shop"], "Kinohaus")

    def test_shop_logo_preserves_previous_categories_and_paypal_sellers(self):
        first = self.book("2026-10-12", name="PayPal", text="PP*Kleiner Laden")
        self.book("2026-11-12", name="PayPal", text="PP*Netflix")
        ledger.save_rule(self.data, dict(
            name="PayPal", category="Freizeit", note="Online", retro=True,
            conditions=[dict(field="exact", value="PayPal")],
        ))
        logo_rule = dict(
            name="Kleiner Laden", logo="tchibo", retro=True,
            conditions=[dict(field="shop", value="KLEINER.LADEN")],
        )
        self.assertEqual(ledger.preview(self.data, logo_rule), [first])
        ledger.save_rule(self.data, logo_rule)
        netflix, shop = self.view()["entries"]
        self.assertEqual((shop["shop"], shop["logo"]), ("Kleiner Laden", "tchibo"))
        self.assertEqual((shop["category"], shop["note"]), ("Freizeit", "Online"))
        self.assertNotIn("missingLogo", shop)
        self.assertEqual((netflix["shop"], netflix["logo"]), ("Netflix", "netflix"))

    def test_no_retroactive_changes(self):
        self.book("2026-12-01")
        rule = dict(name="Laden", category="Baumarkt", conditions=[dict(field="name", value="Test")])
        ledger.save_rule(self.data, rule)
        self.book("2026-12-02")
        rule.update(id=next(iter(self.data["rules"])), category="Freizeit")
        ledger.save_rule(self.data, rule)
        self.book("2026-12-03")
        self.assertEqual([r["category"] for r in self.view()["entries"]], ["Freizeit", "Baumarkt", ""])

    def test_own_transfer_only_counts_savings_once(self):
        self.book("2026-12-01", name="Mia", peer="DE222")
        ledger.ingest(self.data, self.b, 1200, [("2026-12-01", "Giro", "", 1200, "", "DE111")])
        self.assertEqual([x["category"] for x in self.view()["entries"]], ["Umbuchung"] * 2)
        planning.save_goal(
            self.data, dict(name="Mia", kind="plan", rate=1200, account=self.b, match="Mia"), demo.DAY
        )
        v = self.view()
        self.assertFalse(v["spending"])
        self.assertEqual(v["stats"][-1]["total"], 1200)
        self.assertEqual(v["stats"][-1]["income"], 0)
        self.assertEqual(v["goals"][0]["open"], 0)

    def test_recurrence_and_rejection(self):
        for day in ("2026-10-31", "2026-11-30", "2026-12-27"):
            self.book(day)
        g = self.view()["series"][0]
        self.assertEqual(g["period"], "month")
        self.assertEqual(g["status"], "suggested")
        self.assertFalse(self.view()["forecast"]["events"])
        ledger.edit(self.data, g["id"], dict(period=g["period"], status="ignored"))
        self.assertFalse(self.view()["series"])

    def test_budget_counts_recent_recurring_costs_once_before_confirmation(self):
        self.book("2025-12-01", cents=200000, name="Firma", text="Gehalt")
        for month in range(1, 13):
            self.book(f"2026-{month:02}-01", cents=200000, name="Firma", text="Gehalt")
            if month >= 10:
                self.book(f"2026-{month:02}-02", -95000, "Vermieter", "Miete")
                self.book(f"2026-{month:02}-03", -8100, "Stadtwerke", "Abschlag")
                self.book(f"2026-{month:02}-04", -2000 if month == 12 else -1950, "Verlag", "Abo")
        self.book("2026-12-15", -4130, "IKEA", "Lampe")
        view = self.view()
        self.assertEqual(view["suggested"]["samples"], 12)
        self.assertEqual(view["plan"]["housing"], 103100)
        self.assertEqual(view["plan"]["fixed"], 2000)
        self.assertEqual(view["plan"]["medians"][planning.DAILY], 0)
        self.assertEqual(view["spending"], {planning.DAILY: 4130})
        self.assertFalse(view["forecast"]["events"])
        items = [s for s in view["series"] if "budgetKey" in s]
        self.assertEqual(len(items), 3)
        for key in ("housing", "fixed"):
            total = sum(s["monthly"] for s in items if s["budgetKey"] == key)
            self.assertEqual(total, view["suggested"][key])
        subscription = next(s for s in items if s["budgetKey"] == "fixed")
        ledger.edit(self.data, subscription["id"], dict(period="month"))
        confirmed = self.view()
        self.assertEqual(confirmed["plan"], view["plan"])
        self.assertEqual(confirmed["forecast"]["events"][0]["cents"], -2000)
        ledger.edit(self.data, subscription["id"], dict(period="month", status="ignored"))
        rejected = self.view()
        self.assertEqual(rejected["plan"]["fixed"], 0)
        self.assertEqual(rejected["spending"], {planning.DAILY: 6130})

    def test_budget_handles_weekly_costs_and_excludes_transfers_savings_and_bills(self):
        for day in (10, 17, 24):
            self.book(f"2026-12-{day}", -1000, "Kurs", "Beitrag")
        for month in (10, 11, 12):
            day = f"2026-{month}-10"
            self.book(day, -5000, "Übertrag", peer="DE222")
            self.book(day, -2000, "Sparrate")
            ledger.ingest(self.data, self.b, 10000, [(day, "Verlag", "Abo", -995, "")])
        planning.save_goal(
            self.data, dict(name="Plan", kind="plan", rate=2000, match="Sparrate"), demo.DAY
        )
        bill = self.book("2026-12-01", -7500, "Versicherung")
        ledger.edit(self.data, bill, dict(period="quarter"))
        utility = self.book("2026-12-03", -3800, "Verwaltung", "Nebenkosten")
        ledger.edit(self.data, utility, dict(period="month"))
        view = self.view()
        self.assertEqual(view["suggested"]["fixed"], 4333)
        self.assertEqual(view["suggested"]["housing"], 3800)
        self.assertEqual(sum(view["suggested"]["limits"].values()), 0)
        self.assertFalse(view["spending"])
        self.assertEqual(sum("budgetKey" in s for s in view["series"]), 2)
        ledger.edit(self.data, utility, dict(category="Versicherungen"))
        self.assertEqual(self.view()["suggested"]["fixed"], 8133)

    def test_cost_assignment_follows_matching_payments_without_confirming_them(self):
        for month in (10, 11, 12):
            self.book(f"2026-{month}-04", -2000, "Versorger", "Abschlag")
            anchor = self.book(f"2026-{month}-04", -7800, "Versorger", "Abschlag")
        ledger.change(
            self.data,
            "assign-cost",
            dict(id=anchor, last=anchor, assignment="housing"),
            demo.DAY,
        )
        self.assertEqual(self.view()["suggested"]["housing"], 7800)
        self.assertEqual(self.view()["suggested"]["fixed"], 2000)
        self.assertFalse(self.data["series"])
        fresh = self.book("2027-01-04", -7800, "Versorger", "Abschlag")
        day = date(2027, 1, 5)
        view = ledger.overview(self.data, day)
        item = next(s for s in view["series"] if s["last"] == fresh)
        self.assertEqual((item["budgetKey"], item["automaticKey"]), ("housing", "fixed"))
        self.assertEqual(item["status"], "suggested")
        self.assertFalse(view["forecast"]["events"])
        self.assertFalse(view["spending"])
        ledger.edit(self.data, fresh, dict(period="month"))
        self.assertEqual(ledger.overview(self.data, day)["plan"]["housing"], 7800)
        ledger.change(self.data, "assign-cost", dict(id=fresh, last=fresh, assignment="auto"), day)
        view = ledger.overview(self.data, day)
        self.assertEqual(view["plan"]["housing"], 0)
        self.assertFalse(any("costGroup" in row for row in self.data["entries"].values()))
        self.assertTrue(view["forecast"]["events"])

    def test_move_confirmed_cost_then_mark_variable(self):
        first = self.book("2026-11-03", -3500, "Stadtwerke")
        last = self.book("2026-12-03", -3500, "Stadtwerke")
        ledger.edit(self.data, first, dict(period="month"))
        before = self.view()
        fields = dict(id=first, last=last, assignment="fixed")
        ledger.change(self.data, "assign-cost", fields, demo.DAY)
        view = self.view()
        self.assertEqual(view["plan"]["fixed"], 3500)
        self.assertEqual(view["plan"]["housing"], 0)
        self.assertEqual(view["forecast"], before["forecast"])
        self.assertTrue(all(r["category"] == "Energie" for r in view["entries"]))
        self.assertFalse(self.data["rules"])
        self.assertFalse(self.data["budgets"])
        ledger.change(self.data, "assign-cost", dict(fields, assignment="variable"), demo.DAY)
        view = self.view()
        self.assertEqual(view["plan"]["fixed"], 0)
        self.assertEqual(view["spending"], {planning.DAILY: 3500})
        self.assertFalse(view["forecast"]["events"])
        with self.assertRaises(ValueError):
            ledger.change(self.data, "assign-cost", fields, demo.DAY)

    def test_cost_assignment_rejects_stale_and_unrelated_entries(self):
        debit = self.book("2026-12-02")
        credit = self.book("2026-12-01", 100000, "Firma", "Gehalt")
        annual = self.book("2026-12-03", -4500, "Verein")
        for key in (debit, credit, annual):
            ledger.edit(self.data, key, dict(period="year" if key == annual else "month"))
        for key, last, choice in (
            (debit, credit, "housing"),
            (credit, credit, "housing"),
            (annual, annual, "fixed"),
            (debit, debit, "other"),
            (debit, debit, "limit:Fehlt"),
        ):
            with self.subTest(key=key, choice=choice), self.assertRaises(ValueError):
                ledger.change(
                    self.data, "assign-cost", dict(id=key, last=last, assignment=choice), demo.DAY
                )
        self.assertFalse(any("costGroup" in row for row in self.data["entries"].values()))

    def test_new_costs_do_not_overwrite_a_saved_budget(self):
        plan = dict(income=100000, housing=0, fixed=5000, limits={"Kino": 3000})
        ledger.change(self.data, "budget", dict(month="2026-11", **plan), demo.DAY)
        key = self.book("2026-12-02", -10200, "Anbieter", "Stromabschlag")
        ledger.edit(self.data, key, dict(period="month"))
        view = self.view()
        self.assertEqual(view["suggested"]["housing"], 10200)
        self.assertEqual(view["plan"], plan)
        self.assertEqual(self.data["budgets"], {"2026-11": plan})

    def test_category_assignment_separates_single_debits_and_recurring_costs(self):
        plan = dict(income=100000, housing=10000, fixed=5000, limits={planning.DAILY: 5000})
        ledger.change(self.data, "budget", dict(month="2026-11", **plan), demo.DAY)
        purchase = self.book("2026-12-23", -4130, "IKEA", "Lampe")
        rent = self.book("2026-12-02", -9500, "Vermieter", "Miete")
        ledger.edit(self.data, rent, dict(period="month"))
        self.assertEqual(self.view()["spending"], {planning.DAILY: 4130})
        config = dict(category="Wohnen", single="housing", recurring="fixed")
        ledger.change(self.data, "assign-category", config, demo.DAY)
        view = self.view()
        self.assertEqual(view["plan"], dict(plan, housing=500, fixed=14500))
        self.assertEqual(self.data["budgets"]["2026-11"], plan)
        self.assertFalse(view["spending"])
        self.assertEqual(view["allowance"]["left"], 5000)
        self.assertEqual(view["suggested"]["housing"], 0)
        self.assertEqual(view["suggested"]["fixed"], 9500)
        self.assertEqual(view["suggested"]["medians"][planning.DAILY], 0)
        self.assertEqual(
            [(r["id"], r["costKey"]) for r in view["entries"]], [(purchase, "housing"), (rent, "fixed")]
        )
        self.assertTrue(all(e["name"] == "Vermieter" for e in view["forecast"]["events"]))
        ledger.change(self.data, "assign-cost", dict(id=rent, last=rent, assignment="housing"), demo.DAY)
        self.assertEqual(self.view()["suggested"]["housing"], 9500)
        self.assertEqual(self.view()["plan"], plan)
        ledger.change(self.data, "assign-category", dict(config, single="", recurring=""), demo.DAY)
        self.assertFalse(self.view()["categoryAssignments"])
        self.assertEqual(self.view()["spending"], {planning.DAILY: 4130})

    def test_move_only_affected_series_once_preserving_custom_plan_and_boundaries(self):
        plan = dict(income=451234, housing=132011, fixed=42102, limits={"Mobilität": 30123, "Kino": 1703})
        future = dict(plan, income=500000, limits={"Mobilität": 35000})
        self.data["budgets"].update({"2026-11": plan, "2027-02": future})
        for month in (10, 11, 12):
            self.book(f"2026-{month}-10", -5800, "ÖPNV", "Deutschlandticket")
        weekly = self.book("2026-12-25", -1000, "Bus")
        ledger.edit(self.data, weekly, dict(category="Mobilität", period="week"))
        car = self.book("2026-12-03", -12000, "Leasing")
        ledger.edit(self.data, car, dict(category="Mobilität", period="month"))
        # A manual assignment takes precedence even if its key matches the old default.
        manual = dict(id=car, last=car, assignment="fixed")
        self.assertIsNone(ledger.change(self.data, "assign-cost", manual, demo.DAY))
        self.assertNotIn("2026-12", self.data["budgets"])
        config = dict(category="Mobilität", single="", recurring="Mobilität")
        result = ledger.change(self.data, "assign-category", config, demo.DAY)
        self.assertEqual(result["amount"], 5800 + 4333)
        moved = dict(plan, fixed=31969, limits={"Mobilität": 40256, "Kino": 1703})
        self.assertEqual(self.data["budgets"], {"2026-11": plan, "2026-12": moved, "2027-02": future})
        self.assertEqual(ledger.overview(self.data, demo.DAY, budget_offset=1)["plan"], moved)
        self.assertIsNone(ledger.change(self.data, "assign-category", config, demo.DAY))
        self.assertEqual(self.view()["plan"], moved)
        ledger.change(self.data, "assign-cost", dict(manual, assignment="auto"), demo.DAY)
        self.assertEqual(self.view()["plan"], dict(plan, fixed=19969, limits={"Mobilität": 52256, "Kino": 1703}))
        ledger.change(self.data, "assign-category", dict(config, recurring=""), demo.DAY)
        self.assertEqual(self.view()["plan"], plan)

    def test_series_moves_between_limits_creating_missing_target_and_capping_at_source(self):
        plan = dict(income=100000, housing=12000, fixed=2000, limits={"Fahrten": 7000})
        ledger.change(self.data, "budget", dict(month="2026-12", **plan), demo.DAY)
        key = self.book("2026-12-08", -3100, "Ladesäule")
        ledger.edit(self.data, key, dict(period="month", category="Mobilität"))
        fields = dict(id=key, last=key, assignment="limit:Mobilität")
        change = ledger.change(self.data, "assign-cost", fields, demo.DAY)
        self.assertEqual((change["monthly"], change["amount"]), (3100, 2000))
        self.assertEqual(self.view()["plan"], dict(plan, fixed=0, limits={"Fahrten": 7000, "Mobilität": 2000}))
        ledger.change(self.data, "assign-cost", dict(fields, assignment="limit:Fahrten"), demo.DAY)
        self.assertEqual(self.view()["plan"], dict(plan, fixed=0, limits={"Fahrten": 9000, "Mobilität": 0}))
        ledger.change(self.data, "assign-cost", dict(fields, assignment="housing"), demo.DAY)
        self.assertEqual(self.view()["plan"], dict(plan, housing=15100, fixed=0, limits={"Fahrten": 5900, "Mobilität": 0}))

    def test_category_transfer_uses_salary_budget_month_and_preserves_future_plan(self):
        for month, day in [(9, 28), (10, 28), (11, 27), (12, 22)]:
            self.book(f"2026-{month:02}-{day}", 300000, "Studio", "Gehalt")
        plan = dict(income=300000, housing=93255, fixed=13000, limits={"Mobilität": 21500})
        ledger.change(self.data, "budget", dict(month="2026-12", **plan), demo.DAY)
        key = self.book("2026-12-10", -4500, "Bus")
        ledger.edit(self.data, key, dict(category="Mobilität", period="month"))
        config = dict(category="Mobilität", single="", recurring="Mobilität")
        change = ledger.change(self.data, "assign-category", config, demo.DAY)
        self.assertEqual(change["month"], "2027-01")
        self.assertEqual(self.data["budgets"]["2026-12"], plan)
        self.assertEqual(self.view()["plan"], dict(plan, fixed=8500, limits={"Mobilität": 26000}))

    def test_category_assignment_uses_custom_limits_and_excludes_other_flows(self):
        plan = dict(income=100000, housing=0, fixed=0, limits={"Garten": 5000, "Baumarkt": 6000})
        ledger.change(self.data, "budget", dict(month="2026-11", **plan), demo.DAY)
        key = self.book("2026-12-10")
        ledger.edit(self.data, key, dict(category="Baumarkt"))
        config = dict(category="Baumarkt", single="Garten", recurring="")
        ledger.change(self.data, "assign-category", config, demo.DAY)
        for cents, account in ((1500, self.a), (-2200, self.b), (-3000, self.a)):
            ledger.ingest(self.data, account, 5000, [("2026-12-11", "Laden", "", cents, "")])
            ledger.edit(self.data, next(reversed(self.data["entries"])), dict(category="Baumarkt"))
        view = self.view()
        self.assertEqual(view["spending"], {"Garten": 4200})
        self.assertEqual(view["suggested"]["medians"]["Garten"], 4200)
        self.assertEqual(view["plan"], plan)
        for invalid in (dict(category="Umbuchung"), dict(single="Fehlt"), dict(recurring="Fehlt")):
            with self.assertRaises(ValueError):
                ledger.change(self.data, "assign-category", {**config, **invalid}, demo.DAY)
        self.assertEqual(self.view()["spending"], {"Garten": 4200})

    def test_recurring_mobility_uses_limit_without_changing_confirmation_or_single_purchases(self):
        for month in (10, 11, 12):
            ticket = self.book(f"2026-{month}-23", -5800, "Verkehrsverbund", "Deutschlandticket")
        self.book("2026-12-27", -1500, "Aral", "Tankstelle")
        config = dict(category="Mobilität", single=planning.DAILY, recurring="Mobilität")
        ledger.change(self.data, "assign-category", config, demo.DAY)
        view = self.view()
        self.assertEqual(view["series"][0]["status"], "suggested")
        self.assertFalse(view["forecast"]["events"])
        self.assertEqual(view["spending"], {"Mobilität": 5800, planning.DAILY: 1500})
        self.assertEqual(view["suggested"]["fixed"], 0)
        self.assertEqual(view["suggested"]["medians"]["Mobilität"], 0)
        self.assertEqual(view["suggested"]["limits"]["Mobilität"], 5800)
        for row in view["entries"][1:]:
            self.assertEqual(row["bucket"], "Mobilität")
            self.assertNotIn("costKey", row)
        ledger.edit(self.data, ticket, dict(period="month"))
        confirmed = self.view()
        self.assertEqual(confirmed["spending"], view["spending"])
        self.assertEqual(confirmed["forecast"]["pace"], 0)
        self.assertEqual(confirmed["forecast"]["events"][0]["bucket"], "Mobilität")
        self.assertEqual(confirmed["forecast"]["events"][0]["date"], "2027-01-23")
        ledger.change(self.data, "assign-category", dict(config, recurring=""), demo.DAY)
        reset = self.view()
        self.assertEqual(reset["spending"], {"Mobilität": 5800, planning.DAILY: 1500})
        self.assertEqual(reset["budgetFixed"]["fixed"], 0)
        self.assertEqual(reset["budgetLimits"]["Mobilität"], 5800)
        self.assertEqual(reset["series"][0]["status"], "confirmed")
        self.assertEqual(reset["forecast"]["events"][0]["kind"], "recurring")

    def test_auto_monthly_rate_on_top_of_limit_before_and_after_booking(self):
        plan = dict(income=100000, housing=0, fixed=0, limits={"Mobilität": 20000})
        ledger.change(self.data, "budget", dict(month="2026-11", **plan), demo.DAY)
        bill = self.book("2026-11-29", -35000, "Autohaus Nord")
        ledger.edit(self.data, bill, dict(period="month", category="Mobilität"))
        self.data["accounts"][self.a]["balance"] = 100000
        view = self.view()
        self.assertEqual(view["budgetLimits"], {"Mobilität": 55000})
        self.assertEqual(view["allowance"]["usable"], 20000)
        self.assertEqual(view["allowance"]["pending"], 35000)
        self.assertEqual(view["savingsBudget"]["current"], 45000)
        self.assertEqual(view["forecast"]["pace"], round(20000 / 31))
        self.assertEqual(view["forecast"]["points"][2]["estimateBalance"], 65000 - 3 * round(20000 / 31))
        self.assertEqual(view["forecast"]["points"][2]["balance"], 65000 - 3 * 4000)
        self.assertEqual(view["series"][0]["budgetKey"], "Mobilität")
        self.assertEqual(view["series"][0]["automaticKey"], "Mobilität")
        self.assertEqual(view["categoryDefaults"]["Mobilität"]["recurring"], "Mobilität")
        self.assertFalse(view["spending"])
        self.book("2026-12-29", -35000, "Autohaus Nord")
        paid = ledger.overview(self.data, date(2026, 12, 30))
        self.assertEqual(paid["budgetLimits"], {"Mobilität": 55000})
        self.assertEqual(paid["spending"], {"Mobilität": 35000})
        self.assertEqual(paid["allowance"]["usable"], 20000)
        self.assertNotIn("pending", paid["allowance"])
        self.assertEqual(paid["forecast"]["pace"], round(20000 / 31))
        self.assertEqual(self.data["budgets"], {"2026-11": plan})

    def test_auto_weekly_uses_actual_dates_and_keeps_unrelated_fixed_costs(self):
        plan = dict(income=100000, housing=0, fixed=6000, limits={"Sport": 20000})
        self.data["budgets"]["2026-11"] = plan
        bill = self.book("2026-12-25", -1000, "Training")
        ledger.edit(self.data, bill, dict(period="week", category="Sport"))
        fixed = self.book("2026-12-05", -6000, "Versicherung")
        ledger.edit(self.data, fixed, dict(period="month", category="Versicherungen"))
        current = self.view()
        self.assertEqual(current["budgetLimits"], {"Sport": 21000})
        self.assertEqual(current["budgetFixed"]["fixed"], 6000)
        self.assertEqual(current["savingsBudget"]["current"], 73000)
        self.assertEqual(current["savingsBudget"]["next"], 69000)
        for offset, count in [(1, 5), (2, 4)]:
            view = ledger.overview(self.data, demo.DAY, budget_offset=offset)
            self.assertEqual(view["forecast"], current["forecast"])
            self.assertEqual(view["budgetLimits"], {"Sport": 20000 + count * 1000})
            self.assertEqual(len(view["periodCosts"]), count)
            month = view["budgetPeriod"]["month"]
            points = [p for p in view["forecast"]["points"] if p["date"].startswith(month)]
            self.assertEqual(sum(p["variable"] for p in points), -20000)
            self.assertEqual(sum(p.get("recurring", 0) for p in points), -1000 * count)
            self.assertEqual(points[-1]["budgetLeft"], 0)

    def test_auto_consolidated_limits_override_and_reset(self):
        limits = {planning.FOOD: 20000, "Wohnen": 50000, "Verein": 1000}
        self.data["budgets"]["2026-11"] = dict(income=200000, housing=5000, fixed=3100, limits=limits)
        for category, amount in (("Drogerie", 3100), ("Wohnen", 5000)):
            key = self.book("2026-12-14", -amount, category)
            ledger.edit(self.data, key, dict(period="month", category=category))
        auto = self.view()
        self.assertEqual(auto["budgetFixed"], dict(housing=0, fixed=0))
        self.assertEqual(auto["budgetLimits"], {planning.FOOD: 23100, "Wohnen": 55000, "Verein": 1000})
        params = dict(id=key, last=key, assignment="housing")
        ledger.change(self.data, "assign-cost", params, demo.DAY)
        moved = self.view()
        self.assertEqual(moved["budgetFixed"]["housing"], 5000)
        self.assertEqual(moved["budgetLimits"]["Wohnen"], 50000)
        ledger.change(self.data, "assign-cost", dict(params, assignment="auto"), demo.DAY)
        self.assertEqual(self.view()["budgetLimits"], auto["budgetLimits"])

    def test_annual_payment_adds_to_limit_only_when_due_and_reconciles_to_booking(self):
        plan = dict(income=100000, housing=0, fixed=0, limits={"Mobilität": 20000})
        ledger.change(self.data, "budget", dict(month="2026-11", **plan), demo.DAY)
        bill = self.book("2025-12-29", -30000, "Kfz-Beitrag")
        ledger.edit(self.data, bill, dict(period="year", category="Mobilität"))
        view = self.view()
        self.assertEqual(view["budgetLimits"], {"Mobilität": 50000})
        self.assertEqual(view["plan"], plan)
        self.assertEqual(view["suggested"]["limits"]["Mobilität"], 0)
        self.assertFalse(view["spending"])
        self.assertEqual(view["allowance"]["pending"], 30000)
        self.assertEqual(view["allowance"]["usable"], 20000)
        cost, = view["periodCosts"]
        self.assertEqual((cost["key"], cost["date"], cost["booked"]), ("Mobilität", "2026-12-29", False))
        forecast = view["forecast"]
        event, = forecast["events"]
        self.assertEqual((event["bucket"], event["cents"]), ("Mobilität", -30000))
        self.assertEqual(forecast["pace"], round(20000 / 31))
        self.assertEqual(forecast["points"][2]["estimateBalance"], 20000 - 3 * forecast["pace"])
        self.assertEqual(forecast["points"][2]["estimateLeft"], 20000 - 3 * forecast["pace"])
        self.assertEqual(forecast["points"][2]["balance"], 8000)
        self.assertEqual(forecast["points"][2]["budgetLeft"], 8000)
        self.assertEqual(view["savingsBudget"]["current"], 50000)
        for offset in (-1, 1):
            other = ledger.overview(self.data, demo.DAY, budget_offset=offset)
            self.assertFalse(other["periodCosts"])
            self.assertEqual(other["budgetLimits"], plan["limits"])
            self.assertEqual(other["forecast"], forecast)
        self.book("2026-12-30", -30100, "Kfz-Beitrag")
        paid = ledger.overview(self.data, date(2026, 12, 31))
        self.assertEqual(paid["budgetLimits"], {"Mobilität": 50100})
        self.assertEqual(paid["spending"], {"Mobilität": 30100})
        self.assertEqual(paid["allowance"]["usable"], 20000)
        self.assertNotIn("pending", paid["allowance"])
        cost, = paid["periodCosts"]
        self.assertTrue(cost["booked"])
        self.assertEqual(cost["date"], "2026-12-30")
        self.assertEqual(self.data["budgets"], {"2026-11": plan})

    def test_period_costs_follow_category_assignment_custom_limits_and_fixed_costs(self):
        plan = dict(income=100000, housing=20000, fixed=5000, limits={"Tiere": 10000, "Sport": 3000})
        ledger.change(self.data, "budget", dict(month="2026-11", **plan), demo.DAY)
        for day, period, category, amount in (
            ("2026-09-28", "quarter", "Tiere", 4500),
            ("2026-06-29", "half", "Verein", 6600),
            ("2025-12-30", "year", "Versicherungen", 7000),
            ("2026-12-07", "year", "Wohnen", 8900),
        ):
            key = self.book(day, -amount, category)
            ledger.edit(self.data, key, dict(period=period, category=category))
        ledger.change(self.data, "assign-category", dict(category="Verein", single="", recurring="Sport"), demo.DAY)
        view = self.view()
        self.assertEqual(view["budgetLimits"], {"Tiere": 14500, "Sport": 9600})
        self.assertEqual(view["budgetFixed"], dict(housing=28900, fixed=12000))
        self.assertEqual(view["allowance"]["pending"], 11100)
        self.assertEqual(len(view["periodCosts"]), 4)
        self.assertEqual(view["plan"], plan)
        self.assertEqual(view["entries"][0]["costKey"], "housing")
        self.assertFalse(view["suggested"]["fixed"])
        self.assertFalse(view["suggested"]["housing"])

    def test_limit_payment_reserved_once_and_deducted_on_due_date(self):
        plan = dict(income=100000, housing=0, fixed=0, limits={"Fahrten": 6200})
        ledger.change(self.data, "budget", dict(month="2026-11", **plan), demo.DAY)
        key = self.book("2026-11-28", -3100, "Ladesäule")
        ledger.edit(self.data, key, dict(period="month", category="Mobilität"))
        config = dict(category="Mobilität", single="", recurring="Fahrten")
        ledger.change(self.data, "assign-category", config, demo.DAY)
        view = self.view()
        self.assertEqual(view["plan"], plan)
        self.assertEqual(view["suggested"]["limits"]["Fahrten"], 3100)
        self.assertFalse(view["spending"])
        self.assertEqual(view["allowance"]["left"], 6200)
        self.assertEqual(view["allowance"]["usable"], 3100)
        self.assertEqual(view["allowance"]["ceiling"], 46900)
        forecast = view["forecast"]
        self.assertEqual(forecast["pace"], 100)
        self.assertEqual(forecast["points"][1]["estimateBalance"], 46700)
        self.assertEqual(forecast["points"][1]["estimateLeft"], 2900)
        self.assertEqual(forecast["points"][1]["balance"], 45660)
        self.assertEqual(forecast["points"][1]["budgetLeft"], 1860)
        january = forecast["points"][5:36]
        self.assertEqual(sum(p["variable"] for p in january), -3100)
        self.assertEqual(sum(p.get("recurring", 0) for p in january), -3100)
        self.assertEqual(january[-1]["budgetLeft"], 0)
        self.assertEqual(ledger.overview(self.data, demo.DAY, budget_offset=-1)["forecast"], forecast)
        self.data["paydayChoice"] = "month"
        self.assertEqual(self.view()["allowance"], view["allowance"])
        next_payment = self.book("2026-12-28", -3100, "Ladesäule")
        ledger.edit(self.data, next_payment, dict(category="Mobilität"))
        paid = ledger.overview(self.data, date(2026, 12, 28))
        self.assertEqual(paid["spending"], {"Fahrten": 3100})
        self.assertEqual(paid["allowance"]["usable"], 3100)
        self.assertFalse(paid["payday"]["events"])

    def test_weekly_series_can_override_category_and_return_to_auto(self):
        plan = dict(income=100000, housing=0, fixed=0, limits={"Ticket": 4500, "Mobilität": 3100})
        ledger.change(self.data, "budget", dict(month="2026-11", **plan), demo.DAY)
        key = self.book("2026-12-25", -1000, "Bus")
        ledger.edit(self.data, key, dict(period="week", category="Mobilität"))
        fields = dict(id=key, last=key, assignment="limit:Ticket")
        ledger.change(self.data, "assign-cost", fields, demo.DAY)
        config = dict(category="Mobilität", single="", recurring="Mobilität")
        ledger.change(self.data, "assign-category", config, demo.DAY)
        view = self.view()
        self.assertEqual(view["spending"], {"Ticket": 1000})
        self.assertEqual(view["suggested"]["limits"]["Ticket"], 4333)
        self.assertEqual(view["series"][0]["automaticKey"], "Mobilität")
        january = view["forecast"]["points"][5:36]
        february = view["forecast"]["points"][36:64]
        # The 43.33 monthly share is replaced with five or four real Fridays.
        # Both periods keep the 1.67 top-up and the other 31.00 limit.
        self.assertEqual(sum(p["estimateVariable"] for p in january), -3267)
        self.assertEqual(sum(p["variable"] for p in january), -3267)
        self.assertEqual(sum(p.get("recurring", 0) for p in january), -5000)
        self.assertEqual(sum(p["variable"] for p in february), -3267)
        self.assertEqual(sum(p.get("recurring", 0) for p in february), -4000)
        ledger.change(self.data, "assign-cost", dict(fields, assignment="auto"), demo.DAY)
        after = self.view()
        self.assertEqual(after["spending"], {"Mobilität": 1000})
        self.assertEqual(after["series"][0]["status"], "confirmed")
        self.assertEqual(after["forecast"]["events"][0]["bucket"], "Mobilität")

    def test_limit_with_action_name_does_not_cancel_series(self):
        self.data["budgets"]["2026-12"] = dict(income=100000, housing=0, fixed=0, limits={"variable": 5000})
        key = self.book("2026-12-10")
        ledger.edit(self.data, key, dict(period="month"))
        fields = dict(id=key, last=key, assignment="limit:variable")
        ledger.change(self.data, "assign-cost", fields, demo.DAY)
        view = self.view()
        self.assertEqual(view["spending"], {"variable": 1200})
        self.assertEqual(view["series"][0]["status"], "confirmed")

    def test_month_end_and_leap_year(self):
        self.assertEqual(ledger.shift(date(2024, 2, 29), "year"), date(2025, 2, 28))
        self.assertEqual(ledger.shift(date(2026, 1, 31), "month", 2), date(2026, 3, 31))

    def test_reserve_catchup_virtual_and_separate(self):
        g = dict(name="Auto", kind="reserve", due="2027-03-01", target=60000, day=28)
        planning.save_goal(self.data, g, demo.DAY)
        goal = self.view()["goals"][0]
        self.assertEqual(goal["monthly"], 20000)
        self.assertFalse(any(x["kind"] == "saving" for x in self.view()["forecast"]["events"]))
        planning.save_goal(self.data, dict(g, id=goal["id"], account=self.b), demo.DAY)
        self.assertEqual(self.view()["forecast"]["events"][0]["cents"], -20000)
        ledger.change(
            self.data, "movement", dict(goal=goal["id"], date="2026-12-15", cents=20000), demo.DAY
        )
        self.assertEqual(self.view()["goals"][0]["open"], 0)

    def test_linked_bill_not_counted_twice(self):
        anchor = self.book("2026-01-02", cents=-60000)
        ledger.edit(self.data, anchor, dict(period="year"))
        planning.save_goal(
            self.data,
            dict(name="Auto", kind="reserve", due="2027-01-02", target=60000, bill=anchor),
            demo.DAY,
        )
        result = self.view()["forecast"]["events"]
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["cents"], -60000)

    def test_end_series_now_clears_overdue_but_keeps_historical_costs(self):
        anchor = self.book("2026-10-24")
        last = self.book("2026-11-24")
        ledger.edit(self.data, anchor, dict(period="month"))
        self.data["budgets"]["2026-12"] = dict(income=300000, housing=0, fixed=5000, limits={})
        self.assertTrue(self.view()["forecast"]["events"][0]["overdue"])
        fields = dict(id=anchor, last=last, mode="now")
        ledger.change(self.data, "series-end", fields, demo.DAY)
        view = self.view()
        self.assertTrue(view["series"][0]["ended"])
        self.assertEqual(view["forecast"]["events"], [])
        self.assertEqual(view["budgetFixed"]["fixed"], 3800)
        self.assertEqual(view["regularCosts"], [])

        # A late import from before the end still belongs to the old series.
        actual = self.book("2026-12-24")
        view = self.view()
        self.assertEqual(view["series"][0]["count"], 3)
        self.assertEqual(view["regularCosts"][0]["entry"], actual)
        self.assertTrue(view["regularCosts"][0]["booked"])
        self.assertEqual(view["budgetFixed"]["fixed"], 5000)
        self.assertEqual(ledger.overview(self.data, demo.DAY, budget_offset=1)["budgetFixed"]["fixed"], 3800)
        self.assertEqual(view["forecast"]["events"], [])

    def test_end_date_includes_last_day_and_allows_resume(self):
        anchor = self.book("2026-11-29")
        ledger.edit(self.data, anchor, dict(period="month"))
        fields = dict(id=anchor, last=anchor, mode="date", endDate="2027-01-29")
        ledger.change(self.data, "series-end", fields, demo.DAY)
        ledger.edit(self.data, anchor, dict(period="month", note="Vertragsende"))
        self.assertEqual([e["date"] for e in self.view()["forecast"]["events"]], ["2026-12-29", "2027-01-29"])
        last = self.book("2026-12-29")
        final = ledger.overview(self.data, date(2027, 1, 29))
        self.assertFalse(final["series"][0]["ended"])
        self.assertEqual([e["date"] for e in final["forecast"]["events"]], ["2027-01-29"])
        following = date(2027, 1, 30)
        view = ledger.overview(self.data, following)
        self.assertTrue(view["series"][0]["ended"])
        self.assertEqual(view["forecast"]["events"], [])
        ledger.change(self.data, "series-end", dict(fields, mode="resume", last=last), following)
        view = ledger.overview(self.data, following)
        self.assertNotIn("endDate", view["series"][0])
        self.assertEqual(view["forecast"]["events"][1]["date"], "2027-02-28")

    def test_same_payee_after_cutoff_can_start_new_series(self):
        anchor = self.book("2026-10-05")
        self.book("2026-11-05")
        last = self.book("2026-12-05")
        ledger.edit(self.data, anchor, dict(period="month"))
        ledger.change(self.data, "series-end", dict(id=anchor, last=last, mode="now"), demo.DAY)
        new = self.book("2027-01-05")
        current = date(2027, 1, 6)
        rows, series = ledger.classified(self.data, current)
        self.assertNotIn("series", rows[0])
        self.assertEqual(len(series), 1)
        ledger.edit(self.data, new, dict(period="month"))
        rows, series = ledger.classified(self.data, current)
        self.assertEqual([r["series"] for r in rows], [new, anchor, anchor, anchor])
        self.assertEqual([s["id"] for s in series if not s.get("ended")], [new])

    def test_end_series_removes_due_today_from_monthly_limit(self):
        anchor = self.book("2026-11-27")
        ledger.edit(self.data, anchor, dict(period="month", category="Mobilität"))
        self.data["budgets"]["2026-12"] = dict(income=300000, housing=0, fixed=0, limits={"Mobilität": 20000})
        self.assertEqual(self.view()["budgetLimits"]["Mobilität"], 21200)
        fields = dict(id=anchor, last=anchor, mode="date", endDate=demo.DAY.isoformat())
        ledger.change(self.data, "series-end", fields, demo.DAY)
        self.assertEqual(len(self.view()["allowance"]["payments"]), 1)
        ledger.change(self.data, "series-end", dict(fields, mode="now"), demo.DAY)
        view = self.view()
        self.assertFalse(view["allowance"].get("payments"))
        self.assertEqual(view["periodCosts"], [])
        self.assertEqual(view["budgetLimits"]["Mobilität"], 20000)

    def test_end_series_validates_last_booking_and_date(self):
        anchor = self.book("2026-11-05")
        last = self.book("2026-12-05")
        ledger.edit(self.data, anchor, dict(period="month"))
        fields = dict(id=anchor, last=last, mode="date", endDate="2027-02-01")
        for invalid in (dict(id=last), dict(mode="unknown"), dict(last=anchor),
                        dict(endDate="2026-12-04"), dict(endDate="2027-02-29")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                ledger.change(self.data, "series-end", dict(fields, **invalid), demo.DAY)
        self.assertNotIn("endDate", self.data["series"][anchor])

    def test_ended_annual_bill_is_not_recreated_by_reserve(self):
        anchor = self.book("2026-01-02", cents=-60000)
        ledger.edit(self.data, anchor, dict(period="year"))
        planning.save_goal(
            self.data,
            dict(name="Auto", kind="reserve", due="2027-01-02", target=60000, bill=anchor),
            demo.DAY,
        )
        ledger.change(self.data, "series-end", dict(id=anchor, last=anchor, mode="now"), demo.DAY)
        view = self.view()
        self.assertEqual(view["forecast"]["events"], [])
        self.assertEqual(view["goals"][0]["bill"], anchor)

    def test_stopped_salary_no_longer_supplies_a_payday(self):
        anchor = self.book("2026-12-01", 200000, "Firma", "Gehalt")
        ledger.edit(self.data, anchor, dict(period="month"))
        planning.set_payday(self.data, anchor, demo.DAY)
        ledger.change(self.data, "series-end", dict(id=anchor, last=anchor, mode="now"), demo.DAY)
        view = self.view()
        self.assertEqual(view["income"]["sources"], [])
        self.assertEqual(view["paydayChoice"], "missing")
        self.assertEqual(view["forecast"]["events"], [])
        self.book("2027-01-01", 200000, "Firma", "Gehalt")
        rows, series = ledger.classified(self.data, date(2027, 1, 2))
        self.assertNotIn("series", rows[0])
        self.assertEqual(series[0]["last"], anchor)

    def test_virtual_reserve_released_when_due(self):
        planning.save_goal(
            self.data,
            dict(name="Verein", kind="reserve", due="2026-12-29", target=30000, opening=30000),
            demo.DAY,
        )
        points = self.view()["forecast"]["points"]
        self.assertEqual(points[0]["balance"] - points[0]["reserved"], 20000)
        self.assertEqual(points[2]["balance"], 20000)
        self.assertEqual(points[2]["reserved"], 0)

    def test_reject_unsafe_logo(self):
        with self.assertRaises(ValueError):
            ledger.save_rule(
                self.data,
                dict(
                    name="a",
                    conditions=[dict(field="name", value="x")],
                    logo="https://invalid.example/pixel",
                ),
            )

    def test_external_child_plan(self):
        fields = dict(
            name="Sparen Leo",
            kind="plan",
            rate=10000,
            account="external",
            day=29,
            match="Kinderkonto Leo",
        )
        for invalid in [dict(match="---"), dict(account=self.a)]:
            with self.assertRaises(ValueError):
                planning.save_goal(self.data, {**fields, **invalid}, demo.DAY)
        planning.save_goal(self.data, fields, demo.DAY)
        self.assertEqual(self.view()["forecast"]["events"][0]["cents"], -10000)
        self.book("2026-12-24", -9000, "Musterbank", "Dauerauftrag Kinderkonto Leo")
        v = self.view()
        self.assertEqual(v["forecast"]["events"][0]["cents"], -1000)
        self.assertEqual(v["stats"][-1]["plan"], 9000)
        self.assertFalse(v["spending"])
        self.assertEqual(len(v["stats"]), 36)

    def test_delete_manual_bill_keeps_reserve(self):
        account = ledger.add_account(self.data, "Bargeld", "budget", 13000)
        ledger.change(
            self.data,
            "booking",
            dict(account=account, name="Verein", purpose="Jahr", date="2026-02-01", cents=-7500),
            demo.DAY,
        )
        key = next(iter(self.data["entries"]))
        ledger.edit(self.data, key, dict(period="year"))
        planning.save_goal(
            self.data,
            dict(name="Verein", kind="reserve", bill=key, target=7500, due="2027-02-01"),
            demo.DAY,
        )
        ledger.change(self.data, "delete-booking", dict(id=key), demo.DAY)
        v = self.view()
        self.assertEqual(v["balance"], 63000)
        self.assertEqual(v["goals"][0]["bill"], "")
        self.assertFalse(self.data["series"])
        self.assertEqual(len(v["forecast"]["events"]), 1)

    def test_paypal_uses_merchant_in_description(self):
        self.book("2026-12-01", name="PayPal Europe", text="PAYPAL *SPOTIFY")
        item = self.view()["entries"][0]
        self.assertEqual(
            (item["shop"], item["category"], item["logo"]), ("Spotify", "Freizeit", "spotify")
        )

    def test_future_assignments_keep_exceptions(self):
        key = self.book("2026-10-01", name="Brot & Co.")
        ledger.change(
            self.data,
            "edit",
            dict(id=key, shop="Bäckerei", category="Lebensmittel", remember=True),
            demo.DAY,
        )
        self.book("2026-11-02", name="Brot & Co.")
        self.book("2026-12-01", name="Brot & Co.", cents=2000)
        rows = self.view()["entries"]
        self.assertEqual(rows[1]["shop"], "Bäckerei")
        self.assertEqual(rows[0]["category"], "Einkommen")
        self.assertEqual(rows[2]["category"], "Lebensmittel")

    def test_independent_note_and_category_rules_preserve_history_and_exceptions(self):
        old = self.book("2026-03-01", name="PayPal", text="PAYPAL *SPOTIFY")
        manual = self.book("2026-04-02", name="PayPal")
        ledger.edit(self.data, manual, dict(note="Mein Einkauf"))
        refund = self.book("2026-04-03", name="PayPal", cents=2000)
        account = ledger.add_account(self.data, "Bargeld", "budget", 5000)
        fields = dict(
            account=account,
            name="PayPal",
            purpose="Rechnung",
            date="2026-05-01",
            cents=-500,
            category="Abo",
            categoryScope="future",
            note=" Musik\n& Filme ",
            noteScope="all",
        )
        ledger.change(self.data, "booking", fields, demo.DAY)
        key = next(reversed(self.data["entries"]))
        later = self.book("2026-06-02", name="PAYPAL")
        rows = {r["id"]: r for r in self.view()["entries"]}
        self.assertEqual(
            (rows[old]["shop"], rows[old]["logo"], rows[old]["category"]),
            ("Spotify", "spotify", "Freizeit"),
        )
        self.assertEqual(rows[old]["note"], "Musik\n& Filme")
        self.assertEqual(rows[manual]["note"], "Mein Einkauf")
        self.assertFalse(rows[refund]["note"])
        self.assertEqual(rows[later]["category"], "Abo")
        self.assertFalse(rows[later]["manualNote"])
        self.assertNotEqual(rows[later]["rule"], rows[later]["noteRule"])
        ledger.change(self.data, "edit", dict(id=key, note="Familie", noteScope="future"), demo.DAY)
        fresh = self.book("2026-07-02", name="PayPal")
        rows = {r["id"]: r for r in self.view()["entries"]}
        self.assertEqual(len(self.data["rules"]), 2)
        self.assertEqual(rows[later]["note"], "Musik\n& Filme")
        self.assertEqual(rows[fresh]["note"], "Familie")
        self.assertEqual(rows[fresh]["category"], "Abo")
        ledger.edit(self.data, later, dict(note=""))
        ledger.change(self.data, "edit", dict(id=key, note="Neu", noteScope="all"), demo.DAY)
        rows = {r["id"]: r for r in self.view()["entries"]}
        self.assertEqual(rows[later]["note"], "")
        self.assertEqual(rows[manual]["note"], "Mein Einkauf")
        self.assertEqual(rows[old]["note"], "Neu")
        ledger.edit(self.data, later, dict(note=None))
        ledger.edit(self.data, later, dict(category="Kino"))
        self.assertEqual(self.view()["entries"][1]["note"], "Neu")
        ledger.change(self.data, "delete-rule", dict(id=rows[old]["noteRule"]), demo.DAY)
        self.assertEqual(self.view()["entries"][0]["note"], "")
        self.assertEqual(self.view()["entries"][0]["category"], "Abo")

    def test_assignment_by_purpose_separates_contracts_and_monthly_costs(self):
        # Same day and almost the same amount, with the bank changing the order.
        house, car = [], []
        for month in (10, 11, 12):
            contracts = [(house, -8300, "VK 100"), (car, -8200, "VK 200")]
            if month == 11:
                contracts.reverse()
            for keys, amount, ref in contracts:
                keys.append(self.book(
                    f"2026-{month}-14", amount, "Stadtwerke", f"{ref} Abschlag {month}"
                ))
        ledger.edit(self.data, house[0], dict(period="month"))
        ledger.edit(self.data, car[0], dict(note="Behalten"))
        fields = dict(
            id=car[-1], category="Mobilität", categoryScope="all", note="Ladesäule",
            noteScope="all", assignmentPurpose=" vk-200 ",
        )
        self.assertEqual(ledger.preview_assignment(self.data, fields), car)
        ledger.change(self.data, "edit", fields, demo.DAY)
        view = self.view()
        rows = {r["id"]: r for r in view["entries"]}
        for key in house:
            row = rows[key]
            self.assertEqual((row["category"], row["note"]), ("Energie", ""))
            self.assertEqual((row["series"], row["costKey"]), (house[0], "housing"))
        for key in car:
            row = rows[key]
            self.assertEqual(row["category"], "Mobilität")
            self.assertEqual(row["note"], "Behalten" if key == car[0] else "Ladesäule")
            self.assertEqual((row["series"], row["costKey"]), (car[-1], "fixed"))
        self.assertEqual(view["suggested"]["housing"], 8300)
        self.assertEqual(view["suggested"]["fixed"], 8200)
        self.assertEqual({e["cents"] for e in view["forecast"]["events"]}, {-8300})

    def test_purpose_rules_keep_other_rules_and_independent_scopes(self):
        broad = self.book("2026-03-01", text="Online")
        one = self.book("2026-04-01", text="Abo Film")
        two = self.book("2026-05-01", text="Abo Musik")
        old = self.book("2026-06-01", text="Abo Film Alt")
        refund = self.book("2026-07-01", 100, text="Abo Film")
        other = self.book("2026-08-01", name="Anderer Shop", text="Abo Film")
        for key, text, category in (
            (broad, "", "Online"), (two, "Musik", "Musik"), (one, "Film", "Kino")
        ):
            ledger.change(self.data, "edit", dict(
                id=key, category=category, categoryScope="all", assignmentPurpose=text
            ), demo.DAY)
        ledger.change(self.data, "edit", dict(
            id=one, category="Streaming", categoryScope="future", note="Familie",
            noteScope="all", assignmentPurpose="FILM"
        ), demo.DAY)
        self.assertEqual(len(self.data["rules"]), 4)
        ledger.ingest(self.data, self.b, 5000, [
            ("2026-09-01", "TEST SHOP", "Abo Film Neu", -2500, "")
        ])
        fresh = next(reversed(self.data["entries"]))
        rows = {r["id"]: (r["category"], r["note"]) for r in self.view()["entries"]}
        self.assertEqual(rows[old], ("Kino", "Familie"))
        self.assertEqual(rows[fresh], ("Streaming", "Familie"))
        self.assertEqual(rows[two], ("Musik", ""))
        self.assertEqual(rows[broad], ("Online", ""))
        self.assertEqual(rows[other], ("", ""))
        self.assertEqual(rows[refund], ("Einkommen", ""))

    def test_change_recurrence_only_for_selected_contract(self):
        first = self.book("2026-10-10", -8200, "Versorger", "Haus")
        ledger.edit(self.data, first, dict(period="month"))
        car = self.book("2026-11-10", -8200, "Versorger", "Auto")
        self.assertEqual(self.view()["entries"][0]["series"], first)
        ledger.change(
            self.data,
            "edit",
            dict(id=car, assignmentPurpose="Auto", note="Laden", noteScope="all"),
            demo.DAY,
        )
        self.assertEqual(self.view()["entries"][0]["series"], first)
        ledger.change(
            self.data,
            "edit",
            dict(
                id=car, assignmentPurpose="Auto", category="Mobilität", categoryScope="future",
                period="month", anchor=first, status="ignored",
            ),
            demo.DAY,
        )
        self.book("2026-12-10", -8200, "Versorger", "Auto")
        rows = self.view()["entries"]
        self.assertEqual(rows[0]["category"], "Mobilität")
        self.assertEqual([r["series"] for r in rows], [car, car, first])
        self.assertEqual([r["status"] for r in rows], ["ignored", "ignored", "confirmed"])

    def test_reject_invalid_or_unrelated_assignment_text(self):
        key = self.book("2026-12-01", text="Vertrag ABC")
        for value in ("---", " ", "Vertrag XYZ", "a" * 201, 12, []):
            fields = dict(id=key, note="Abo", noteScope="all", assignmentPurpose=value)
            with self.subTest(value=value), self.assertRaises(ValueError):
                ledger.change(self.data, "edit", fields, demo.DAY)
            with self.assertRaises(ValueError):
                ledger.preview_assignment(self.data, fields)
        self.assertFalse(self.data["rules"])

    def test_note_validation_and_legacy_category_rule(self):
        key = self.book("2026-12-01")
        ledger.change(self.data, "edit", dict(id=key, category="Kino", categoryScope="all"), demo.DAY)
        rule = next(iter(self.data["rules"].values()))
        rule["categoryOnly"] = rule.pop("assignmentOnly")
        rule.pop("note")
        later = self.book("2026-12-05")
        ledger.change(self.data, "edit", dict(id=key, note="Gehalt", noteScope="all"), demo.DAY)
        self.assertEqual(self.view()["entries"][0]["category"], "Kino")
        self.assertNotIn("note", self.data["entries"][later])
        for note in (123, [], "x" * 1001):
            with self.assertRaises(ValueError):
                ledger.edit(self.data, key, dict(note=note))
        with self.assertRaises(ValueError):
            ledger.change(self.data, "edit", dict(id=key, noteScope="other"), demo.DAY)

    def test_category_for_all_matches_partner_and_direction_across_accounts(self):
        old = self.book("2026-03-01", name="PAYPAL Europe", text="PAYPAL *SPOTIFY")
        manual = self.book("2026-04-01", name="PayPal Europe")
        ledger.edit(self.data, manual, dict(category="Gesundheit"))
        other = self.book("2026-04-02", name="PayPal Europe Extra")
        refund = self.book("2026-04-03", name="PayPal Europe", cents=2000)
        key = self.book("2026-10-01", name="PayPal Europe", text="PAYPAL *NETFLIX")
        ledger.change(
            self.data,
            "edit",
            dict(id=key, category="Streaming", categoryScope="all"),
            demo.DAY,
        )
        ledger.ingest(self.data, self.b, 5000, [("2026-11-02", "PayPal Europe", "Abo", -500, "")])
        added = next(reversed(self.data["entries"]))
        rows = {r["id"]: r for r in self.view()["entries"]}
        for match in (old, key, added):
            self.assertEqual(rows[match]["category"], "Streaming")
        self.assertEqual((rows[old]["shop"], rows[old]["logo"]), ("Spotify", "spotify"))
        self.assertEqual(rows[key]["shop"], "Netflix")
        self.assertEqual(rows[manual]["category"], "Gesundheit")
        self.assertEqual(rows[other]["category"], "")
        self.assertEqual(rows[refund]["category"], "Einkommen")
        self.assertFalse(rows[old]["manual"])
        self.assertFalse(rows[added]["manual"])

    def test_category_scope_on_new_booking_and_rule_changes(self):
        account = ledger.add_account(self.data, "Bargeld", "budget", 5000)
        self.book("2026-06-01")
        ledger.change(
            self.data,
            "booking",
            dict(
                account=account,
                name="Test Shop",
                date="2026-07-01",
                purpose="",
                cents=-500,
                category="Freizeit",
                categoryScope="future",
            ),
            demo.DAY,
        )
        key = next(reversed(self.data["entries"]))
        self.book("2026-08-01")
        self.assertEqual([r["category"] for r in self.view()["entries"]], ["Freizeit", "Freizeit", ""])
        ledger.change(self.data, "edit", dict(id=key, category="Kino", categoryScope="all"), demo.DAY)
        self.assertEqual([r["category"] for r in self.view()["entries"]], ["Kino"] * 3)
        ledger.change(
            self.data, "edit", dict(id=key, category="Kultur", categoryScope="future"), demo.DAY
        )
        self.book("2026-09-01")
        self.assertEqual(
            [r["category"] for r in self.view()["entries"]], ["Kultur", "Kino", "Kultur", "Kino"]
        )
        self.assertEqual(len(self.data["rules"]), 1)

    def test_quick_category_preserves_custom_merchant_and_logo(self):
        ledger.save_rule(
            self.data,
            dict(
                name="Mein Kino",
                category="Freizeit",
                logo="steam",
                retro=True,
                conditions=[dict(field="purpose", value="Kino")],
            ),
        )
        self.book("2026-10-01")
        key = self.book("2026-11-01")
        ledger.change(self.data, "edit", dict(id=key, category="Kultur", categoryScope="all"), demo.DAY)
        self.assertEqual(len(self.data["rules"]), 2)
        row = self.view()["entries"][-1]
        self.assertEqual((row["shop"], row["logo"], row["category"]), ("Mein Kino", "steam", "Kultur"))
        ledger.change(self.data, "delete-rule", dict(id=row["rule"]), demo.DAY)
        self.assertEqual([r["category"] for r in self.view()["entries"]], ["Kultur", "Freizeit"])

    def test_category_rules_distinguish_incoming_payments_and_use_the_full_name(self):
        prefix = "Beispiel GmbH " * 16
        self.book("2026-02-01", name=prefix + "Berlin", cents=200)
        self.book("2026-03-01", name=prefix + "Bremen", cents=200)
        self.book("2026-04-01", name=prefix + "Berlin", cents=-200)
        key = self.book("2026-05-01", name=prefix + "Berlin", cents=200)
        ledger.change(self.data, "edit", dict(id=key, category="Bonus", categoryScope="all"), demo.DAY)
        key = self.book("2026-06-01", name=prefix + "BERLIN", cents=300)
        ledger.change(self.data, "edit", dict(id=key, category="Prämie", categoryScope="all"), demo.DAY)
        self.assertEqual(len(self.data["rules"]), 1)
        self.assertEqual(
            [r["category"] for r in self.view()["entries"]],
            ["Prämie", "Bonus", "", "Einkommen", "Prämie"],
        )


class VaultTests(unittest.TestCase):
    def test_encrypted_authenticated_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "a.vault"
            v = Vault(path)
            secret = "Nur ein Testpasswort!"
            initial = {"login": "Private Login", "category": "Testwert"}
            v.open(secret, initial)
            first = path.read_bytes()
            v.save(initial)
            blob = path.read_bytes()
            self.assertNotEqual(first, blob)
            for value in [secret, *initial.values()]:
                self.assertNotIn(value.encode(), blob)
            self.assertEqual([path], list(path.parent.iterdir()))
            v.lock()
            with self.assertRaises(VaultError):
                v.open(secret, {})
            with self.assertRaises(VaultError):
                v.open("Passwort falsch")
            self.assertIsNone(v.data)
            v.open(secret)
            self.assertEqual(v.data, initial)
            v.lock()
            path.write_bytes(blob[:-1] + bytes([blob[-1] ^ 1]))
            with self.assertRaises(VaultError):
                v.open(secret)

    def test_ingress_idle_and_no_finance_access(self):
        with tempfile.TemporaryDirectory() as root:
            server = app.create_app(root, demo=False)
            client = server.test_client()
            self.assertEqual(client.get("/").status_code, 403)
            client.environ_base["REMOTE_ADDR"] = "172.30.32.2"
            self.assertEqual(client.post("/api/state", json={}).status_code, 403)
            headers = {"X-Talerhoernchen": "1", "X-Remote-User-Id": "user"}

            def post(path, **values):
                return client.post("/api/" + path, json=values, headers=headers)

            self.assertEqual(post("state").status_code, 401)
            headers["X-Vault"] = post("unlock", password="Langer Testwert", create=True).json["token"]
            self.assertEqual(post("sync").status_code, 403)
            self.assertEqual(post("state").status_code, 200)
            headers["X-Remote-User-Id"] = "other"
            self.assertEqual(post("state").status_code, 401)
            headers["X-Remote-User-Id"] = "user"
            server.extensions["active"].expires = 0
            self.assertEqual(post("state").status_code, 401)
            self.assertIsNone(server.extensions["active"].vault.key)

    def test_separate_demo(self):
        with tempfile.TemporaryDirectory() as root:
            server = app.create_app(root, demo=True, local=True, fints=True)
            client = server.test_client()
            self.assertFalse(client.get("/api/info").json["fints"])
            for route in ["sync", "select"]:
                self.assertEqual(
                    client.post("/api/" + route, json={}, headers={"X-Talerhoernchen": "1"}).status_code,
                    403,
                )
            self.assertEqual(list(Path(root).iterdir()), [])


class AdapterTests(unittest.TestCase):
    def test_fictional_statement(self):
        amount = SimpleNamespace(amount=Decimal("-1.37"), currency="EUR")
        row = {
            "amount": amount,
            "entry_date": date(2026, 10, 1),
            "applicant_name": "Laden",
            "purpose": "Kauf",
        }
        with patch.object(bank, "FinTS3PinTanClient") as factory:
            client = factory.return_value
            client.get_tan_mechanisms.return_value = {"940": None}
            client.init_tan_response = None
            client.get_sepa_accounts.return_value = [SimpleNamespace(iban="DEMO")]
            client.get_balance.return_value = SimpleNamespace(amount=amount)
            client.get_transactions.return_value = [SimpleNamespace(data=row)]
            result = bank.read_dkb(
                "test", "fake", "test", 90, lambda _: None, lambda _: {"DEMO": "budget"}
            )
            self.assertEqual(
                result[0][:-1],
                ("DEMO", "budget", -137, [("2026-10-01", "Laden", "Kauf", -137, "", "")], ""),
            )
            self.assertFalse(client.get_transactions.call_args.kwargs["include_pending"])

    def test_foreign_currency(self):
        with self.assertRaises(bank.BankError):
            bank.cents(SimpleNamespace(amount=1, currency="USD"))
