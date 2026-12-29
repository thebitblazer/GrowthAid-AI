"""Staff-only survey estimates and descriptive monitoring."""
import json
import logging
from functools import lru_cache
from random import Random
from itertools import product
from growth import track_curve
from statistics import median

from survey_model import MODEL, OPTIONS, SCHEMA, VERSION


@lru_cache(maxsize=1)
def load():
    import joblib
    # Only load trusted, locally built artifacts. No user-supplied paths.
    import hashlib
    import os
    trusted = os.getenv("GROWTH_MODEL_SHA256","5734af305d317556bc1302eefe0500cee81a18f4a95a3f9ee21560dcc046c032")
    with MODEL.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=trusted.lower():
            raise ValueError("Unapproved survey bundle digest")
        stream.seek(0)
        version, schema, models = joblib.load(stream)
    if version != VERSION or schema != SCHEMA:
        raise ValueError("Model schema mismatch")
    return models, json.loads(MODEL.with_suffix(".json").read_text())["outcomes"]


def explain(model, values):
    """Permutation Shapley estimates in probability points against a modal profile."""
    import pandas as pd
    imputer = model.estimator.estimator[0]
    base = dict(zip(SCHEMA, imputer.statistics_))
    changed = [key for key in values if values[key] != base[key]]
    rng = Random(102)
    paths, steps = [base], []
    for _ in range(32):
        row = base
        for key in rng.sample(changed, len(changed)):
            row = dict(row, **{key: values[key]})
            paths.append(row)
            steps.append(key)
        paths.append(base)
        steps.append(None)
    # Repeated permutation paths share endpoints and intermediate profiles.
    unique = {}
    indexes = [unique.setdefault(tuple(row.values()),len(unique)) for row in paths]
    predictions = model.predict_proba(pd.DataFrame(list(unique),columns=list(base)))[:,1]
    p = predictions[indexes]
    effects = dict.fromkeys(changed, 0.)
    for key, a, b in zip(steps,p,p[1:]):
        if key:
            effects[key] += float(b-a)*100/32
    ordered = sorted(effects,key=lambda k: -abs(effects[k]))
    factors = [(k.replace("_"," "), values[k], base[k], round(effects[k],2))
               for k in ordered if abs(effects[k]) >= .005]
    return float(p[-2]), float(p[0]), factors


def estimate(profile, sex, months, *, routine=False, explain_scores=True, outcome=None):
    missing = [k for k in OPTIONS if profile.get(k) not in OPTIONS[k]]
    result = dict(version=VERSION, missing=[k.replace("_"," ") for k in missing], scores=[])
    if profile.get("ml_consent") is not True:
        return dict(result,message="Optional model off. Record guardian consent in Edit profile to enable.")
    if type(months) is not int or not 0 <= months < 60 or type(sex) is not int or sex not in (1,2):
        return dict(result,message="Outside supported ages or sex categories.")
    if any(profile.get(k) is not None and profile[k] not in OPTIONS[k] for k in missing):
        return dict(result,message="Unrecognized survey response. Verify the recorded information.")
    if len(missing)>2:
        return dict(result,message="Too little information. Complete at least seven survey fields in Edit profile.")
    values = dict(Child_Age=SCHEMA["Child_Age"][months//12],Child_Sex=SCHEMA["Child_Sex"][sex-1])
    values.update({k:profile[k] for k in OPTIONS if k not in missing})
    if not MODEL.is_file():
        return dict(result,message="Optional research bundle unavailable. WHO screening remains available.")
    try:
        models, report = load()
        sensitivity = []
        if missing and not outcome:
            import pandas as pd
            variants = pd.DataFrame([
                {**values,**dict(zip(missing,choice))}
                for choice in product(*(OPTIONS[k] for k in missing))
            ],columns=list(SCHEMA))
        scores = []
        for name,(model,(low,high)) in models.items():
            if (routine and name=="Wasting") or (outcome and name!=outcome):
                continue
            if explain_scores:
                p, baseline, factors = explain(model, values)
            else:
                # Reports and visit snapshots need the calibrated score only.
                import pandas as pd
                base = dict(zip(SCHEMA,model.estimator.estimator[0].statistics_))
                batch = pd.DataFrame([base,{**base,**values}])
                baseline,p = map(float,model.predict_proba(batch)[:,1])
                factors = []
            if missing and not outcome:
                alt = model.predict_proba(variants)[:,1]*100
                sensitivity.append(f"{name} {alt.min():.1f}–{alt.max():.1f}%")
            auc = next(r["auc"] for r in report[name] if r["selected"])
            scores.append(dict(name=name, probability=round(p*100,2), baseline=round(baseline*100,2),
                               auc=round(auc,3), low=round(low*100,2), high=round(high*100,2),
                               band="High" if p>=high else "Moderate" if p>=low else "Low",
                               up=[f for f in factors if f[-1]>0][:3],
                               down=[f for f in factors if f[-1]<0][:3]))
        result["scores"] = scores
        if sensitivity:
            result["message"] = ("Across possible missing answers, " + ", ".join(sensitivity)
                                 + ". This range reflects input choices only.")
    except Exception:
        logging.exception("Survey scoring unavailable")
        result["message"] = "Model unavailable. Check the local installation. WHO screening remains available."
    return result


def review(profile, sex, visit, trend=None):
    """WHO and history determine follow-up prompts independently of survey scores."""
    from storage import production
    if production:
        result = dict(version=VERSION,missing=[],scores=[],message="Research estimates disabled in production.")
    else:
        result = estimate(profile,sex,visit["months"],routine=True,explain_scores=False)
    guidance = []
    alerts = visit["warnings"]
    if any("Urgent" in warning or "Severe wasting" in warning for warning in alerts):
        guidance.append("Arrange urgent clinical assessment now. Do not wait for a repeat visit.")
    elif alerts or (trend and trend.get("flags")):
        guidance.append("Review flagged measurements, recent illness and feeding with the clinician before scheduling routine follow-up.")
    if visit.get("premature") or any("Preterm" in warning for warning in alerts):
        guidance.append("Confirm gestational age and request specialist interpretation of chronological-age scores.")
    if visit["months"]<6:
        guidance.append("Review milk feeding and offer breastfeeding support when appropriate.")
    elif visit["months"]<24 or profile.get("diet")=="No":
        guidance.append("Review age-appropriate meal frequency, food variety and safe preparation.")
    if profile.get("food")=="No" or profile.get("Wealth_Index")=="Poor":
        guidance.append("Ask about food access and offer local nutrition support if needed.")
    if (profile.get("water")=="No" or profile.get("Drinking_Water")=="Unimproved"
            or profile.get("Toilet_Facility")=="Unimproved"):
        guidance.append("Discuss safe water storage, handwashing and access to sanitation.")
    if profile.get("care")=="No":
        guidance.append("Check barriers to attending follow-up and discuss community care options.")
    if profile.get("Mother_Education")=="No education":
        guidance.append("Offer a feeding demonstration and check understanding in the caregiver’s preferred language.")
    if trend and trend.get("velocity"):
        v = trend["velocity"]
        guidance.append(f"Recent change per 30 days · {v['kg']:+.2f} kg and {v['size']:+.2f} cm.")
    if trend and trend.get("tracking"):
        t = trend["tracking"]
        guidance.append(f"If WHO Z-scores stayed constant over 30 days · {t['kg']} kg and {t['size']} cm. "
                        "Illustration only. The recent-rate range is not a prediction interval.")
    result["message"] = " ".join(guidance+[result.get("message","")]).strip()
    return result


def monitor(rows, sex=None, *, flags_only=False):
    """Illustrative next-month scenarios from recent monthly rates."""
    recent = rows[-5:]
    pairs = list(zip(recent,recent[1:]))
    if not pairs:
        return {}
    a,b = pairs[-1]
    flags = []
    def usable(r):
        return not r["oedema"] and not r["premature"] and all(
            v["z"] is not None and "Extreme" not in v["label"] for v in r["indicators"].values())
    if not (usable(a) and usable(b)):
        return dict(flags=["Review measurements and clinical history before interpreting trends."],ranges=[])
    gap = b["days"]-a["days"]
    if gap<=0:
        return dict(flags=["Verify visit dates"],ranges=[])
    velocity = {}
    if not flags_only and gap>=7 and (a["days"]<731)==(b["days"]<731):
        velocity = {k:30*(b[k]-a[k])/gap for k in ("kg","size")}
    if b["kg"]<a["kg"] and b["days"]>4 and gap<21:
        flags.append("Weight fell between close visits — check measurement and illness")
    if gap >= 21:
        if b["kg"] <= a["kg"]:
            flags.append("Weight stalled or fell")
        if b["size"] <= a["size"] and (a["days"]<731)==(b["days"]<731):
            flags.append("Length or height stalled — check technique")
        for k in ("WAZ","HAZ"):
            change = b["indicators"][k]["z"] - a["indicators"][k]["z"]
            if change <= -.5:
                flags.append(f"Declining {k} trajectory ({change:+.2f} SD)")
            if abs(change)>=1:
                flags.append(f"Large change in {k} — remeasure")
            if k=="WAZ" and change<=-.5 and b["kg"]>a["kg"]:
                flags.append("Possible poor weight gain relative to age")
    three_usable = len(recent)>=3 and usable(recent[-3])
    for k in ("WAZ","HAZ"):
        now,then = b["indicators"][k],a["indicators"][k]
        delta = now["pct"]-then["pct"]
        if abs(delta)>=25:
            flags.append(f"{k} percentile changed by {delta:+.1f} points")
        if three_usable:
            z = [r["indicators"][k]["z"] for r in recent[-3:]]
            if z[0]>z[1]>z[2] and z[0]-z[2]>=.5 and b["days"]-recent[-3]["days"]>=42:
                flags.append(f"Possible growth faltering · repeated decline in {k}")
    if flags_only:
        return {"flags": flags}
    tracking = {}
    ranges = []
    unsafe = any("Severe" in w or "Urgent" in w for w in b["warnings"])
    if (not unsafe and three_usable and all(usable(r) for r in recent[:-3])
        and all(21<=y["days"]-x["days"]<=45 for x,y in pairs)
        and b["days"]+30<1826 and not (recent[0]["days"]<731<=b["days"]+30)):
        for k,unit in (("kg","kg"),("size","cm")):
            rates = [30*(y[k]-x[k])/(y["days"]-x["days"]) for x,y in pairs]
            scenarios = [b[k]+v for v in (median(rates),min(rates),max(rates))]
            if min(scenarios)>0:
                ranges.append((unit,*[round(x,2) for x in scenarios]))
        if sex in (1,2):
            tracking = {k:round(track_curve(name,sex,b["days"],b[k],30),2)
                        for k,name in (("kg","wei"),("size","len"))}
    horizons = []
    if tracking:
        for horizon,minimum in ((30,3),(60,4),(90,5)):
            if (len(recent)<minimum or b["days"]+horizon>=1826
                    or b["days"]<731<=b["days"]+horizon):
                break
            horizons.append(dict(days=horizon,**(tracking if horizon==30 else {
                k:round(track_curve(name,sex,b["days"],b[k],horizon),2)
                for k,name in (("kg","wei"),("size","len"))})))
    return dict(flags=flags,ranges=ranges,velocity=velocity,tracking=tracking,horizons=horizons)
