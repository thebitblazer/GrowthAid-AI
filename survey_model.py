"""Shared BDHS schema. Only these columns can enter the model."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "references/child-undernutrition/data/BDHS_2022_child_undernutrition_final.csv"
MODEL = ROOT / "models/bdhs.joblib"
VERSION = "BDHS22-v1"
TARGETS = {"Stunting": ("STUNTED", "HW70"), "Wasting": ("WASTED", "HW72"),
           "Underweight": ("UNDERWT", "HW71")}
IMPROVED = ["Improved", "Unimproved"]
OPTIONS = {
    "Birth_Order": ["First", "Second/third", "Fourth or more"],
    "Mother_Age": ["15-19","20-24","25-29","30-34","35-39","40-49"],
    "Mother_Education": ["No education","Primary","Secondary","Higher"],
    "Wealth_Index": ["Poor","Middle","Rich"],
    "Residence": ["Urban","Rural"],
    "Drinking_Water": IMPROVED,
    "Toilet_Facility": IMPROVED,
    "Electricity": ["Yes","No"],
    "Floor_Material": IMPROVED,
}
SCHEMA = {
    "Child_Age": [f"{i}-{i+11} months" for i in range(0,60,12)],
    "Child_Sex": ["Male","Female"], **OPTIONS,
}


def prepare():
    import pandas as pd
    d = pd.read_csv(DATA)
    if (d.empty or d.duplicated(["woman_row","child_idx"]).any()
        or d.Household_ID.isna().any() or not d.HW1.between(0,59).all()
        or not d.Child_Age.eq(d.HW1.map(lambda m: SCHEMA["Child_Age"][int(m)//12])).all()):
        raise ValueError("Check identifiers and ages")
    for k, choices in SCHEMA.items():
        if set(d[k].dropna()) != set(choices):
            raise ValueError("Unexpected levels for " + k)
    for outcome, (flag,z) in TARGETS.items():
        if not d[z].between(-600,600).all() or not d[flag].eq(d[z] <= -200).all():
            raise ValueError("Verify source labels for " + outcome)
        d[outcome] = (d[z] < -200).astype(int)
    return d

