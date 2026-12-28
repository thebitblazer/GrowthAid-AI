"""Legacy NHANES research only. Separate from the BDHS staff demo."""

import json
import math
from pathlib import Path

artifact = Path(__file__).parent / "models/logistic.json"
bounds = {
    "mother": (14, 45),
    "birth": (3, 11),
    "household": (2, 7),
    "milk": (0, 1),
    "smoke": (0, 1),
}


def load_model(path=artifact):
    try:
        m = json.loads(path.read_text())
        if m["features"] == list(bounds) and all(
            len(m[k]) == 5 for k in ["median", "mean", "scale", "weights"]
        ):
            return m
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def notice(profile, path=artifact):
    if not load_model(path):
        return "Research model unavailable. No prediction."
    missing = [k for k in bounds if profile.get(k) is None]
    return (
        "Prediction disabled • weak retrospective evidence, no clinical validation."
        + (" Missing fields: " + ", ".join(missing) if missing else "")
    )


def research_only(inputs, months, path=artifact):
    m = load_model(path)
    if not m or not 0 <= months < 60:
        return None
    contributions = {}
    for i, (k, (a, b)) in enumerate(bounds.items()):
        x = inputs.get(k)
        if type(x) not in (int, float) or not a <= x <= b or int(x) != x:
            return None
        contributions[k] = (x - m["mean"][i]) / m["scale"][i] * m["weights"][i]
    return 1 / (
        1 + math.exp(-m["intercept"] - sum(contributions.values()))
    ), contributions


if __name__ == "__main__":
    # Fixed fictional one-child demonstration of the saved model, outside the clinic.
    sample = dict(mother=30, birth=7, household=4, milk=1, smoke=0)
    result = research_only(sample, 18)
    if result is None:
        raise SystemExit("Artifact or inputs unavailable")
    p, parts = result
    print("Fictional example for software testing only. No clinical use.")
    print("Current WHZ > 2, unvalidated estimate", round(p, 4))
    print("Contributions relative to training means in log-odds. Associations only.")
    for name, number in parts.items():
        print(name, format(number, "+.4f"))
