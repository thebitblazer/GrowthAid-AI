"""Structured history and caregiver education, separate from model features."""
from math import isfinite
from wasting import SIZES, WATER, TOILET

NUMBERS = {
    "birth_rank": ("Exact birth order", 1, 30, 1),
    "maternal_years": ("Mother's current age (years)", 15, 49, 1),
    "birth_grams": ("Birth weight (g)", 200, 10000, 1),
    "prior_months": ("Previous birth interval (months)", 1, 480, 1),
    "maternal_cm": ("Mother’s current height (cm)", 80, 250, .1),
    "maternal_bmi": ("Mother’s current BMI (kg/m²)", 10, 80, .1),
    "meals": ("Solid or soft meals yesterday (6+ months)", 0, 24, 1),
    "members": ("People in household", 1, 100, 1),
}
YES_NO = ("Yes","No")
SPECIAL = ("Unavailable","Not applicable")
CHOICES = {
    "birth_size": ("Reported size at birth", SIZES),
    "source_code": ("Water source code (verified survey code only)", tuple(WATER)),
    "facility_code": ("Toilet facility code (verified survey code only)", tuple(TOILET)),
    "preterm": ("Born prematurely",YES_NO),
    "breastfeeding": ("Currently breastfeeding",YES_NO),
    "complementary": ("Complementary foods started",YES_NO),
    "illness": ("Illness in the past two weeks",YES_NO),
    "diarrhoea": ("Diarrhoea in the past two weeks",YES_NO),
    "vaccines": ("Vaccination history",("Up to date","Review needed","No record")),
}


def history(form, months, order):
    result = {}
    for k,(_,low,high,step) in NUMBERS.items():
        text = form.get(k,"").strip()
        state = form.get(k+"_state","")
        if state and (state not in SPECIAL or text):
            raise ValueError("Check optional measurement and availability.")
        if text:
            x = float(text)
            if not isfinite(x) or not low<=x<=high or round(x,0 if step==1 else 1)!=x:
                raise ValueError("Check "+NUMBERS[k][0])
            result[k] = int(x) if step==1 else x
        else:
            result[k] = state or None
    for k,(_,options) in CHOICES.items():
        x = form.get(k,"")
        if x and x not in options+SPECIAL:
            raise ValueError("Check "+CHOICES[k][0])
        result[k] = x or None
    if order=="First":
        if isinstance(result["prior_months"],int):
            raise ValueError("Check birth interval for a first birth.")
        result["prior_months"] = "Not applicable"
    if months<6:
        if isinstance(result["meals"],int):
            raise ValueError("Use meal frequency only from six months.")
        result["meals"] = "Not applicable"
    return result


def education(f,months,latest,plans):
    advice = []
    if latest and latest["warnings"]:
        urgent = any("Urgent" in w or "Severe wasting" in w for w in latest["warnings"])
        advice.append("Seek urgent clinical assessment now." if urgent else
                      "A measurement needs review. Contact the care team about the latest growth check.")
    if latest:
        descriptions = {"HAZ":"Length or height is low for age.",
                        "WAZ":"Weight is low for age.",
                        "WFL":"Weight is low for length.","WFH":"Weight is low for height."}
        for key,text in descriptions.items():
            label = latest["indicators"].get(key,{}).get("label","")
            if any(x in label for x in ("stunting","underweight","wasting")):
                advice.append(text+" Ask the care team to confirm this measurement.")
            if label in ("Overweight","Obesity"):
                advice.append("Weight is high for measured size. Discuss the growth pattern with the care team.")
    if f.get("illness")=="Yes" or f.get("diarrhoea")=="Yes":
        advice.append("Recent illness was recorded. Review feeding, fluids and recovery with a clinician. Seek urgent care for inability to drink or unusual drowsiness.")
    if months>=60:
        advice.append("Ask the clinic to transfer monitoring to the appropriate older-child chart.")
    elif months<6:
        advice.append("For the first six months WHO recommends exclusive breastfeeding where possible. Ask for feeding support if needed.")
        if f.get("complementary")=="Yes" or f.get("breastfeeding")=="No":
            advice.append("The recorded feeding pattern merits an individual discussion with the care team.")
    elif months<24:
        advice.append("From six months, offer safe, varied complementary foods and continue breastfeeding where possible through age two or longer.")
        if f.get("complementary")=="No" or f.get("meals")==0 or f.get("diet")=="No":
            advice.append("The recorded feeding history suggests reviewing meal frequency, texture and variety with a health worker.")
    else:
        advice.append("Offer regular meals with varied grains, vegetables, fruit and protein foods. Review portions and growth at the next check.")
    if f.get("food")=="No":
        advice.append("Food access is a concern. Ask the clinic about local nutrition support.")
    if f.get("water")=="No" or "Unimproved" in (f.get("Drinking_Water"),f.get("Toilet_Facility")):
        advice.append("Water or sanitation was flagged. Discuss safe drinking water and wash hands with soap before preparing food.")
    if f.get("vaccines") in ("No record","Review needed"):
        advice.append("Bring any vaccination record to the clinic for review.")
    due = next((p["due"] for p in plans if not p["completed"]),None)
    if due:
        advice.append("Next recorded follow-up date · "+due+". Contact the clinic if this has passed.")
    return advice
