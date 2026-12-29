"""Private, replaceable learning state. Only the encrypted vault stores it."""

import hashlib
import json
from datetime import date

# Bump when a stored test, predictor or input contract changes.
VERSION = 1
FIELD = "forecastLearning"


def fingerprint(value):
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(encoded.encode()).hexdigest()


class Learning:
    """Copy on write. A failed import or save cannot modify the previous snapshot."""

    def __init__(self, data):
        saved = data.get(FIELD)
        self.groups = {}
        self.comparisons = []
        self.bands = {}
        self.previous = None
        if isinstance(saved, dict) and saved.get("version") == VERSION:
            model = saved.get("model")
            if (isinstance(model, dict) and {"groups", "comparisons", "bands"} <= model.keys()
                    and saved.get("digest") == fingerprint(model)):
                self.previous = saved
                self.groups = model["groups"]
                self.comparisons = model["comparisons"]
                self.bands = {int(n): row for n, row in model["bands"].items()}

    def attach(self, data):
        if not self.groups:
            if FIELD not in data:
                return data
            return {k: v for k, v in data.items() if k != FIELD}
        model = dict(groups=self.groups, comparisons=self.comparisons,
                     bands={str(n): r for n, r in self.bands.items()})
        if self.previous and data.get(FIELD) is self.previous and self.previous["model"] == model:
            return data
        snapshot = dict(version=VERSION, model=model, digest=fingerprint(model))
        return dict(data, forecastLearning=snapshot)


def dump_profile(profile):
    """Keep the small model, never a copy of the statement or merchant texts."""
    if not profile:
        return None
    saved = {k: v for k, v in profile.items() if k != "totals"}
    saved["seasons"] = {str(m): [list(pair) for pair in years] for m, years in profile["seasons"].items()}
    if "interval" in profile["options"]:
        day, gap = profile["options"]["interval"]
        saved["options"] = dict(profile["options"], interval=[day.isoformat(), gap])
    return saved


def load_profile(saved, totals):
    if not saved:
        return None
    seasons = {int(m): [tuple(pair) for pair in years] for m, years in saved["seasons"].items()}
    profile = dict(saved, totals=totals, seasons=seasons)
    if "interval" in saved["options"]:
        day, gap = saved["options"]["interval"]
        profile["options"] = dict(saved["options"], interval=(date.fromisoformat(day), gap))
    return profile


def calendar_key(origin, dates, paid):
    return fingerprint([origin.toordinal(), [d.toordinal() for d in dates], sorted(d.toordinal() for d in paid)])


def live_key(timeline, dates, paid):
    # Historical pay cycles can change without altering today's chosen source.
    salaries = [sorted(d.toordinal() for d in days) for days in timeline.salaries.values()]
    return fingerprint([calendar_key(timeline.current, dates, paid), timeline.training_start.toordinal(), salaries])
