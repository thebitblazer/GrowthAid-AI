"""Staff research card for the frozen Phase 4 registration pipeline."""
from functools import lru_cache
import hashlib
import logging
import math
from pathlib import Path

from survey_model import OPTIONS

MODEL = Path(__file__).resolve().parent / "private/phase4/wasting/XGBoost.joblib"
SHA256 = "6a94345f624862fc8a9de31f720c9eec5122eea584508b37c78099e8f85989ef"
# Frozen PSU test result in PHASE4_MODEL_REPORT.md, not the geographic holdout.
AUC = 0.6021
SIZES = ("Very large", "Larger than average", "Average", "Smaller than average", "Very small")
WATER = "11 12 13 14 21 31 32 41 42 43 51 61 62 71 92 96".split()
TOILET = "11 12 13 14 15 21 22 23 31 41 44 96".split()
LABELS = {
    "age": "Age (months)", "sex": "Reference sex", "order": "Exact birth order",
    "interval": "Birth interval (months)", "birth_g": "Birth weight (g)",
    "maternal_age": "Mother’s current age (years)", "education": "Mother’s education",
    "height_cm": "Maternal height (cm)", "bmi": "Maternal BMI",
    "household": "People in household", "residence": "Residence", "size": "Size at birth",
    "water": "Water source code", "toilet": "Toilet facility code",
}


@lru_cache(maxsize=1)
def load():
    import joblib
    from phase4.prepare import DIGEST, FEATURES

    with MODEL.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
            raise ValueError("Unapproved Phase 4 artifact")
        stream.seek(0)
        obj = joblib.load(stream)
    if (obj["source"] != DIGEST or obj["outcome"] != "wasting"
            or obj["key"] != "XGBoost" or obj["cols"] != FEATURES):
        raise ValueError("Incompatible Phase 4 artifact")
    return obj


def inputs(profile, sex, months):
    """Map exact observations only. Never turn survey bands into midpoints."""
    if type(sex) is not int or sex not in (1, 2) or type(months) is not int or not 0 <= months < 60:
        raise ValueError("Invalid age or sex")
    row = {"age": months, "sex": sex, "age_band": months // 6}
    display = {"age": months, "sex": "Male" if sex == 1 else "Female"}
    for key, field, low, high in (
        ("order", "birth_rank", 1, 30), ("interval", "prior_months", 5, 480),
        ("birth_g", "birth_grams", 500, 6000), ("maternal_age", "maternal_years", 15, 49),
        ("height_cm", "maternal_cm", 120, 200), ("bmi", "maternal_bmi", 12, 60),
        ("household", "members", 1, 95),
    ):
        value = profile.get(field)
        if value in (None, "Unavailable", "Not applicable"):
            continue
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError(LABELS[key])
        if key not in ("height_cm", "bmi") and not float(value).is_integer():
            raise ValueError(LABELS[key])
        row[key] = display[key] = value
    for key, field, levels, offset in (
        ("education", "Mother_Education", OPTIONS["Mother_Education"], 0),
        ("residence", "Residence", OPTIONS["Residence"], 1),
        ("size", "birth_size", SIZES, 1),
        ("water", "source_code", WATER, None),
        ("toilet", "facility_code", TOILET, None),
    ):
        value = profile.get(field)
        if value in (None, "Unavailable", "Not applicable"):
            continue
        if value not in levels:
            raise ValueError(LABELS[key])
        display[key] = value
        row[key] = int(value) if offset is None else levels.index(value) + offset

    if profile.get("Birth_Order") == "First" and "order" not in row:
        row["order"] = display["order"] = 1
    if "order" in row:
        order = row["order"]
        band = "First" if order == 1 else "Second/third" if order <= 3 else "Fourth or more"
        if profile.get("Birth_Order") not in (None, band):
            raise ValueError("Conflicting birth order")
        row["first"] = int(order == 1)
        if order == 1:
            if "interval" in row:
                raise ValueError("Unexpected birth interval")
            row["interval"] = 0  # Structural code used by phase4.prepare
            display["interval"] = "First birth"
    if "maternal_age" in row:
        age = row["maternal_age"]
        band = OPTIONS["Mother_Age"][min(5, int(age - 15) // 5)]
        if profile.get("Mother_Age") not in (None, band):
            raise ValueError("Conflicting maternal age")
        if months + row.get("interval", 0) >= (age - 9) * 12:
            raise ValueError("Check birth interval and maternal age")
    return row, display


def card(profile, sex, months, *, explain=True):
    from storage import production
    if production or profile.get("ml_consent") is not True:
        return None
    result = {"auc": AUC, "version": "Phase 4 · XGBoost"}
    try:
        row, display = inputs(profile, sex, months)
    except ValueError as exc:
        return dict(result, message=f"Check research inputs in Edit profile. {exc}.")
    required = [LABELS[k] for k in ("order", "maternal_age", "household", "education", "residence")
                if k not in row]
    if required:
        return dict(result, message="Needed in Edit profile · " + ", ".join(required))
    try:
        import pandas as pd

        obj = load()
        frame = pd.DataFrame([row], columns=obj["cols"], dtype="float32")
        if not explain:
            from phase4.train import predict
            probability = float(predict(obj,frame)[0])
            if not 0 <= probability <= 1:
                raise ValueError("Invalid probability")
            return dict(result, probability=round(100*probability,2),
                        missing=[LABELS[k] for k in obj["cols"] if k not in row])
        from phase4.explain import individual
        from scipy.special import expit
        explanation = individual(obj, frame)
        effects = explanation["effects_log_odds"]
        if not all(math.isfinite(x) for x in effects.values()):
            raise ValueError("Invalid SHAP values")
        factors = [(LABELS[k], display.get(k, "Missing"), v) for k, v in effects.items()]
        return dict(result, probability=round(100 * explanation["probability"], 2),
                    baseline=round(float(100 * expit(explanation["baseline_log_odds"])), 2),
                    missing=[LABELS[k] for k in explanation["missing"]],
                    up=[f for f in factors if f[2] >= .0005][:3],
                    down=[f for f in factors if f[2] <= -.0005][:3])
    except Exception:
        logging.warning("Phase 4 wasting bundle or explanation unavailable")
        return dict(result, message="Verified model or explanation unavailable. Check the local research installation.")
