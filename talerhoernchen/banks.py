"""Local profiles. Only destinations in this table may receive credentials."""

import re
from dataclasses import dataclass

ATRUVIA = {str(n): f"https://fints{n}.atruvia.de/cgi-bin/hbciservlet" for n in (1, 2)}
SPARKASSEN = {
    "10050000": ("Berliner Sparkasse", "be3"),
    "50050201": ("Frankfurter Sparkasse", "hs6"),
    "66650085": ("Sparkasse Pforzheim Calw", "bw3"),
}


@dataclass(frozen=True)
class Profile:
    name: str
    endpoint: str = ""
    blz: str = ""
    hint: str = ""


BANKS = {
    "dkb": Profile("DKB", "https://fints.dkb.de/fints", "12030000"),
    "sparkasse": Profile(
        "Sparkasse", hint="CSV für Sparkassen. FinTS nur für die hier gelisteten Institute."
    ),
    "vr": Profile(
        "Volks- und Raiffeisenbank", hint="Wähle den von deiner Bank angegebenen Atruvia-Server."
    ),
    "ing": Profile("ING", "https://fints.ing.de/fints/", "50010517"),
    "commerzbank": Profile(
        "Commerzbank",
        "https://fints.commerzbank.de/fints",
        hint="HBCI mit PIN/TAN muss freigeschaltet sein.",
    ),
    "deutsche": Profile("Deutsche Bank", "https://fints.deutsche-bank.de/"),
    "postbank": Profile("Postbank", "https://hbci.postbank.de/banking/hbci.do"),
    "comdirect": Profile("comdirect", "https://fints.comdirect.de/fints"),
    "hvb": Profile("HypoVereinsbank", "https://hbci-01.hypovereinsbank.de/bank/hbci"),
    "consors": Profile("Consorsbank", "https://brokerage-hbci.consorsbank.de/hbci", "76030080"),
    "bbbank": Profile("BBBank", ATRUVIA["2"], "66090800"),
}


def routes(key):
    if key == "sparkasse":
        return {
            code: dict(
                label=f"{name} · {code}",
                blz=code,
                url=f"https://banking-{host}.s-fints-pt-{host[:2]}.de/fints30",
            )
            for code, (name, host) in SPARKASSEN.items()
        }
    if key == "vr":
        return {n: dict(label=f"Atruvia {n}", blz="", url=url) for n, url in ATRUVIA.items()}
    bank = BANKS[key]
    return {"default": dict(label=bank.name, blz=bank.blz, url=bank.endpoint)}


def public():
    return {key: dict(name=bank.name, routes=routes(key), hint=bank.hint) for key, bank in BANKS.items()}


@dataclass(frozen=True)
class Connection:
    bank: str
    blz: str
    url: str

    @property
    def key(self):
        return f"{self.bank}:{self.blz}"


def resolve(fields):
    bank = fields.get("bank", "dkb")
    if bank not in BANKS or "url" in fields or "endpoint" in fields:
        raise ValueError("Unbekanntes Bankprofil.")
    route = routes(bank).get(fields.get("route", "default"))
    if not route:
        raise ValueError("Bitte den FinTS-Zugang deiner Bank auswählen.")
    code = fields.get("blz", route["blz"])
    if (
        not isinstance(code, str)
        or not re.fullmatch("[0-9]{8}", code)
        or (route["blz"] and route["blz"] != code)
    ):
        raise ValueError("Bitte die achtstellige Bankleitzahl prüfen.")
    return Connection(bank, code, route["url"])
