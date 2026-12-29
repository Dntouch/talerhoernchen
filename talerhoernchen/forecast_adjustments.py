"""Household-level weighting, signed error correction and within-month updates."""

from statistics import median


def calibration(rows, month):
    """Only earlier calendar months can influence this forecast.

    Compare the two original candidates, never a previously corrected result
    against itself. Equal windows have equal votes. The more complex model
    must first accumulate evidence against the short-term default.
    """
    def number(key):
        year, m = key.split("-")
        return int(year) * 12 + int(m)

    now = number(month)
    recent = [(now - number(r["month"]), r) for r in rows if 0 < now - number(r["month"]) <= 12]
    windows = []
    votes = []
    for span in (3, 6, 12):
        sample = [r for age, r in recent if age <= span]
        n = len(sample)
        if not n:
            continue
        category = sum(abs(r["categoryTotal"] - r["actual"]) for r in sample) / n
        baseline = sum(abs(r["baseline"] - r["actual"]) for r in sample) / n
        usable = n == span and any(r["categoryTotal"] != r["baseline"] for r in sample)
        if usable:
            # Inverse squared mean absolute error, bounded to 10–90 %.
            share = baseline ** 2 / (category ** 2 + baseline ** 2)
            votes.append(max(.1, min(.9, share)))
        windows.append(dict(months=span, count=n, category=round(category), baseline=round(baseline), used=usable))
    differing = sum(r["categoryTotal"] != r["baseline"] for _, r in recent)
    weight = round(100 * sum(votes) / len(votes) * min(1, differing / 3)) if votes else 0

    # Compare the raw errors so the adjustment never compounds.
    residuals = []
    for _, row in sorted(recent, key=lambda pair: pair[0]):
        # Correct only the part both candidates missed in the same direction.
        low, high = sorted((row["categoryTotal"], row["baseline"]))
        nearest = min(high, max(low, row["actual"]))
        normal = nearest - row.get("special", 0)
        if normal > 0:
            residuals.append((row["actual"] - nearest) / normal)
    bias = 0
    if len(residuals) >= 6:
        typical = median(residuals)
        same = sum(value * typical > 0 for value in residuals)
        if 3 * same >= 2 * len(residuals) and sum(x * typical > 0 for x in residuals[:6]) >= 4:
            bias = round(100 * max(-.08, min(.08, typical / 2)))
    return dict(weight=weight, bias=bias, windows=windows)


def blend(category, baseline, weight):
    return round((category * weight + baseline * (100 - weight)) / 100)


def corrected(settings, category, baseline, special=0):
    """The correction only affects ordinary spending, never anticipated purchases."""
    mixed = blend(category - special, baseline - special, settings["weight"])
    return special + mixed + round(mixed * settings["bias"] / 100)


def progress(profile, month, elapsed, daily):
    """Use completed days only. Compare against the expected timing, not a flat pace."""
    if elapsed < 7 or profile["days"] < 90 or not profile["scores"].get("recent"):
        return None
    observed = [value for d, value in profile["totals"].items() if month <= d and d.day <= elapsed]
    expected = sum(daily[:elapsed])
    remaining = sum(daily[elapsed:])
    # Require evidence of activity, including in this month. A sparse import
    # or the absence of a single monthly purchase is not a spending trend.
    if len(observed) < 2 or not expected or not remaining:
        return None
    actual = sum(observed)
    factor = max(-.15, min(.15, (actual / expected - 1) * .5 * elapsed / len(daily)))
    return dict(expected=round(expected), actual=actual, delta=round(remaining * factor))


def allocate(settings, pairs):
    """Match the household prediction to the cent, preserving each category's share.

    Inputs are ordinary spending only. Large purchases stay on their own path.
    """
    category = baseline = previous = 0
    amounts = []
    for raw, short in pairs:
        category += raw
        baseline += short
        total = corrected(settings, category, baseline)
        amounts.append(total - previous)
        previous = total
    return amounts
