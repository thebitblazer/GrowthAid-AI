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
    if latest:
        flags = latest["warnings"]
        if any("Urgent" in w or "Severe wasting" in w for w in flags):
            advice.append("Seek urgent clinical assessment now.")
        elif flags:
            advice.append("Confirm flagged measurements with the care team.")
        if latest.get("premature"):
            advice.append("Ask a specialist to review gestational age and growth.")
        indicators = latest["indicators"]
        low = []
        for key, text in (("HAZ","height for age"),("WAZ","weight for age"),
                          ("WFL","weight for length"),("WFH","weight for height")):
            label = indicators.get(key,{}).get("label","")
            if any(term in label for term in ("stunting","underweight","wasting")):
                low.append(text)
            if label in ("Overweight","Obesity"):
                advice.append("Review high weight for size with the care team.")
        if low:
            advice.append("Discuss low " + " and ".join(low) + " with the clinician.")
    if f.get("illness")=="Yes" or f.get("diarrhoea")=="Yes":
        advice.append("Review fluids and feeding after illness. Seek urgent care for inability to drink or unusual drowsiness.")
    if months>=60:
        advice.append("Ask the clinic to switch to an older-child growth chart.")
    elif months<6:
        advice.append("Discuss the current feeding pattern with the clinic." if f.get("complementary")=="Yes" or f.get("breastfeeding")=="No"
                      else "Ask for support with exclusive breastfeeding through six months.")
    elif months<24:
        advice.append("Review meal frequency, texture and variety with a health worker."
                      if f.get("complementary")=="No" or f.get("meals")==0 or f.get("diet")=="No"
                      else "Offer varied complementary foods and continue breastfeeding where possible.")
    else:
        advice.append("Offer regular meals with grains, vegetables, fruit and protein foods.")
    if f.get("food")=="No" or f.get("Wealth_Index")=="Poor":
        advice.append("Ask the clinic about local food support.")
    if f.get("water")=="No" or "Unimproved" in (f.get("Drinking_Water"),f.get("Toilet_Facility")):
        advice.append("Use safe water and wash hands with soap before preparing food.")
    if f.get("care")=="No":
        advice.append("Ask about community follow-up options.")
    if f.get("Mother_Education")=="No education":
        advice.append("Request a feeding demonstration in your preferred language.")
    if f.get("vaccines") in ("No record","Review needed"):
        advice.append("Bring the vaccination record for review.")
    due = next((p["due"] for p in plans if not p["completed"]),None)
    if due:
        advice.append(f"Follow up on {due}. Contact the clinic if overdue.")
    return advice
