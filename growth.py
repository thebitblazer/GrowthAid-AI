"""WHO 2006 LMS screening. kg, cm (one decimal), calendar dates."""

import csv
from datetime import date
from pathlib import Path
from statistics import NormalDist

tables = {}
for name in ("len", "wei", "bmi", "wfl", "wfh"):
    with (Path(__file__).parent / "reference" / f"{name}anthro.txt").open() as f:
        rows = csv.reader(f, delimiter="\t")
        next(rows)
        tables[name] = {
            (int(s), float(k)): tuple(map(float, [l, m, v]))
            for s, k, l, m, v, *_ in rows
        }


def value(row, z):
    l, m, s = row
    return m * (1 + l * s * z) ** (1 / l)


def score(name, sex, key, x):
    row = tables[name].get((sex, key))
    if row is None:
        return None
    l, m, s = row
    z = ((x / m) ** l - 1) / (l * s)
    if abs(z) > 3:
        sign = 1 if z > 0 else -1
        end = value(row, 3 * sign)
        z = 3 * sign + (x - end) / abs(end - value(row, 2 * sign))
    # Floating-point roundoff at a strict WHO boundary must not create an alert.
    return round(z) if abs(z-round(z)) < 1e-10 else z


def track_curve(name, sex, days, measurement, horizon):
    '''Illustration only. Carry the same age-standardized position forward.'''
    target = tables[name].get((sex,days+horizon))
    z = score(name,sex,days,measurement)
    if target is None or z is None or horizon<=0 or days<731<=days+horizon:
        return None
    if abs(z)<=3:
        return value(target,z)
    sign = 1 if z>0 else -1
    edge = value(target,3*sign)
    return edge + (z-3*sign)*abs(edge-value(target,2*sign))


def age(dob, day):
    b, d = map(date.fromisoformat, (dob, day))
    if b.isoformat() != dob or d.isoformat() != day:
        raise ValueError("Use YYYY-MM-DD dates.")
    months = (d.year - b.year) * 12 + d.month - b.month - (d.day < b.day)
    if not 0 <= months < 60 or d > date.today():
        raise ValueError(
            "Use an assessment from birth through 59 completed months, no later than today."
        )
    return (d - b).days, months


def percentile(z):
    return round(100 * NormalDist().cdf(z), 2)


def status(k, z):
    lo, hi = {"HAZ": (-6, 6), "WAZ": (-6, 5)}.get(k, (-5, 5))
    if z is None:
        return "Outside reference"
    if not lo <= z <= hi:
        return "Extreme • remeasure promptly"
    if z < -2:
        return ("Severe " if z < -3 else "") + {
            "HAZ": "stunting",
            "WAZ": "underweight",
        }.get(k, "wasting")
    if k == "WAZ" and z > 1:
        return "Check weight for stature or BMI"
    if k == "HAZ" and z > 3:
        return "Very tall • review"
    if k not in ("HAZ", "WAZ"):
        if z > 3:
            return "Obesity"
        if z > 2:
            return "Overweight"
        if z > 1:
            return "Possible risk of overweight"
    return "Within screening limits"


def assess(dob, sex, day, kg, cm, posture, oedema=False, preterm=False):
    days, months = age(dob, day)
    if (
        type(sex) is not int or sex not in (1, 2)
        or type(kg) not in (int,float) or type(cm) not in (int,float)
        or posture not in ("L", "H")
        or not (0.2 <= kg <= 80 and 25 <= cm <= 150 and round(cm, 1) == cm)
    ):
        raise ValueError(
            "Check kg (0.2–80), cm (25–150, one decimal), sex and posture."
        )
    infant = days < 731
    size = round(
        cm
        + (
            0.7
            if infant and posture == "H"
            else -0.7
            if not infant and posture == "L"
            else 0
        ),
        1,
    )
    bmi = kg / (size / 100) ** 2
    scores = {"HAZ": score("len", sex, days, size)}
    warnings = []
    if preterm:
        warnings.append(
            "Preterm history • chronological age only, specialist interpretation needed"
        )
    if oedema:
        warnings.append(
            "Urgent clinical evaluation • bilateral oedema, weight indicators withheld"
        )
    else:
        scores.update(WAZ=score("wei", sex, days, kg), BAZ=score("bmi", sex, days, bmi))
        key = "WFL" if infant else "WFH"
        scores[key] = score(key.lower(), sex, size, kg)
    indicators = {}
    for k, z in scores.items():
        label = status(k, z)
        if label not in ("Within screening limits", "Check weight for stature or BMI"):
            warnings.append(k + " • " + label)
        indicators[k] = dict(
            z=round(z, 3) if z is not None else None,
            pct=percentile(z) if z is not None else None,
            label=label,
        )
    if any("Severe wasting" in w for w in warnings):
        warnings.insert(0, "Urgent clinical assessment indicated")
    return dict(
        days=days,
        months=months,
        size=size,
        bmi=None if oedema else round(bmi, 2),
        indicators=indicators,
        warnings=warnings,
    )


def curves(sex, start, end):
    xs = sorted(
        set(range(start, end + 1, 14))
        | {end}
        | ({730, 731} if start <= 730 < end else set())
    )
    return {
        k: [
            [x, *[round(value(tables[t][sex, x], z), 3) for z in (-2, 0, 2)]]
            for x in xs
        ]
        for k, t in [("kg", "wei"), ("size", "len"), ("bmi", "bmi")]
    }
