"""Local watches for payment partners and distinctive booking texts."""

import secrets

from merchants import label, normalize


def canonical(kind, value):
    if kind == "peer":
        return "".join(value.split()).upper()
    return normalize(value)


class Watchlist:
    def __init__(self, data):
        self.items = data.get("watches", {})
        self.index = {kind: {} for kind in ("peer", "name", "shop", "purpose")}
        for key, item in self.items.items():
            kind = item["kind"]
            self.index[kind][canonical(kind, item["value"])] = key

    def matches(self, row):
        hits = []
        for kind, choices in self.index.items():
            if not choices:
                continue
            value = canonical(kind, row.get(kind, ""))
            if kind == "purpose":
                hits.extend(key for text, key in choices.items() if text in value)
            elif value in choices:
                hits.append(choices[value])
        return hits

    def flag_new(self, entry, describe):
        # A single pending alert per new booking, even for overlapping watches.
        # Keep the reason if a watch is removed or a merchant is renamed later.
        hits = self.matches(describe(entry) if describe else entry)
        if hits:
            item = self.items[hits[0]]
            entry["watchAlert"] = dict(kind=item["kind"], value=item["value"])


def update(data, row, changes):
    watchlist = Watchlist(data)
    add, remove = changes.get("add", []), changes.get("remove", [])
    if not isinstance(add, list) or not isinstance(remove, list):
        raise ValueError("Bitte die Markierungen prüfen.")
    matches = watchlist.matches(row)
    items = watchlist.items.copy()
    for key in remove:
        if key not in matches:
            raise ValueError("Diese Markierung gehört nicht zur Buchung.")
        del items[key]
    for kind in add:
        if kind not in watchlist.index:
            raise ValueError("Unbekannte Markierung.")
        value = label(changes.get("purpose"), 200) if kind == "purpose" else row.get(kind, "")
        text = canonical(kind, value)
        if not text or (kind == "purpose" and text not in normalize(row["purpose"])):
            raise ValueError("Bitte einen passenden Begriff aus der Buchung wählen.")
        if watchlist.index[kind].get(text) in items:
            continue
        key = secrets.token_hex(10)
        items[key] = dict(id=key, kind=kind, value=value)
        watchlist.index[kind][text] = key
    data["watches"] = items
