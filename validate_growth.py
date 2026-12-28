"""Reproduce external checks without reading the clinic database."""
import hashlib
import json
import math
import subprocess
from pathlib import Path
from statistics import median
from itertools import combinations

import numpy as np
import pandas as pd
import pyreadr
from scipy.special import ndtr
from growth import score, tables, track_curve, percentile

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "private/validation"
RAW = "https://raw.githubusercontent.com/"
SOURCES = {
    "berkeley.rda":RAW+"cran/sitar/master/data/berkeley.rda",
    "smocc_200.rda":RAW+"cran/brokenstick/master/data/smocc_200.rda",
    **{k+".json":f"https://api.worldbank.org/v2/country/IND/indicator/SH.STA.{k}.ZS?format=json&per_page=100"
       for k in ("STNT","WAST","MALN")},
    **{k+".txt":RAW+f"WorldHealthOrganization/anthro/master/data-raw/growthstandards/{k}anthro.txt"
       for k in tables}
}


def sources():
    CACHE.mkdir(parents=True,exist_ok=True)
    hashes = {}
    lock = ROOT/"models/validation_sources.json"
    expected = json.loads(lock.read_text()) if lock.exists() else {}
    for file,url in SOURCES.items():
        path = CACHE/file
        if not path.exists():
            subprocess.run(["curl","-fsSL",url,"-o",str(path)],check=True)
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if file in expected and sha != expected[file]["sha256"]:
            raise ValueError("Source changed, review before updating lock: "+file)
        hashes[file] = dict(url=url,sha256=sha)
    lock.write_text(json.dumps(hashes,indent=2))


def who():
    results = {}
    for name in tables:
        path = CACHE/(name+".txt")
        if path.read_bytes() != (ROOT/"reference"/(name+"anthro.txt")).read_bytes():
            raise ValueError("WHO source mismatch: "+name)
        df = pd.read_csv(path,sep="\t",float_precision="round_trip")
        error = 0
        for sex,key,l,m,s,*_ in df.itertuples(index=False,name=None):
            def at(z):
                return m*math.exp(math.log1p(z*l*s)/l)
            for z in (-4,-3,-2,0,2,3,4):
                sign = 1 if z>0 else -1
                x = at(z) if abs(z)<=3 else 2*at(sign*3)-at(sign*2)
                observed = score(name,sex,key,x)
                error = max(error,abs(observed-z))
                if abs(percentile(observed)-100*ndtr(z))>.005001:
                    raise ValueError("Percentile mismatch")
        if error>1e-8:
            raise ValueError("Z mismatch")
        results[name] = dict(rows=len(df),cases=7*len(df),max_error=error)
    return results


def longitudinal(e):
    """Cross-fit a correction to the curve. Children never cross train/test folds."""
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.model_selection import GroupKFold
    cols = ["sex","days","gap","last","slope","expected"]
    for tr,te in GroupKFold(5,shuffle=True,random_state=412).split(e,groups=e.child):
        fit = make_pipeline(StandardScaler(),Ridge(alpha=10))
        fit.fit(e.iloc[tr][cols],-e.iloc[tr].track)
        e.loc[te,"ridge"] = e.iloc[te].track + fit.predict(e.iloc[te][cols])
    # One absolute residual per child to avoid treating repeated windows as independent.
    first = e.groupby("child",sort=True).first()
    shuffled = first.track.abs().sample(frac=1,random_state=412).to_numpy()
    cal,test = np.array_split(shuffled,2)
    radius = np.sort(cal)[math.ceil(.9*(len(cal)+1))-1]
    return dict(calibration=len(cal),test=len(test),radius=float(radius),
                coverage=float(np.mean(test<=radius)))


def backtest(file,col,lower,upper):
    d = next(iter(pyreadr.read_r(str(CACHE/file)).values()))
    total = len(d)
    d = d[d.age.between(0,5,inclusive="left")].copy()
    missing = int(d[col].isna().sum())
    if "ga" in d:
        d = d[d.ga>=37]
    d["day"] = (d.age*365.25).round().astype(int)
    d = d.dropna(subset=[col,"id","sex"]).sort_values(["id","day"])
    d = d.drop_duplicates(["id","day"],keep=False)
    if not d[col].gt(0).all():
        raise ValueError("Unexpected longitudinal records")
    errors = []
    for child,group in d.groupby("id",observed=True):
        sex = 1 if str(group.sex.iloc[0]) in ("male","1") else 2
        kind = "wei" if col=="weight" else "len"
        points = []
        for day,y in zip(group.day,group[col]):
            z = score(kind,sex,day,y)
            if z is None or abs(z)>5:
                points = []
                continue
            if points and (not lower<=day-points[-1][0]<=upper or points[-1][0]<731<=day):
                points = []
            if len(points)>=3:
                days,last = points[-1]
                gap = day-days
                slopes = [(v-u)/(b-a) for (a,u),(b,v) in zip(points,points[1:])]
                all_slopes = [(v-u)/(b-a) for (a,u),(b,v) in combinations(points,2)]
                expected = track_curve(kind,sex,days,last,gap)
                errors.append(dict(child=child,sex=sex,days=days,gap=gap,last=last,
                    slope=median(slopes),expected=expected,hold=last-y,median=last+gap*median(slopes)-y,
                    robust=last+gap*median(all_slopes)-y,track=expected-y,
                    covered=last+gap*min(slopes)<=y<=last+gap*max(slopes)))
            points = (points+[(day,y)])[-5:]
    e = pd.DataFrame(errors)
    return dict(interval_experiment=longitudinal(e),rows=total,missing_under5=missing,children=int(e.child.nunique()),windows=len(e),
                coverage=float(e.covered.mean()),metrics={k:dict(mae=float(e[k].abs().mean()),
                rmse=float(np.sqrt((e[k]**2).mean()))) for k in ["hold","median","robust","track","ridge"]})


def india():
    out = {}
    for key in ["MALN","STNT","WAST"]:
        meta,rows = json.loads((CACHE/(key+".json")).read_text(encoding="utf-8-sig"))
        series = {}
        for r in rows:
            if r["countryiso3code"]!="IND" or r["indicator"]["id"]!="SH.STA."+key+".ZS":
                raise ValueError("Unexpected WDI source")
            if r["value"] is not None:
                if not 0<=r["value"]<=100 or r["date"] in series:
                    raise ValueError("Invalid prevalence")
                series[r["date"]] = r["value"]
        out[key] = series
    return out


if __name__=="__main__":
    sources()
    result = dict(india=india(),who=who(),monthly_length=backtest("smocc_200.rda","hgt",21,45),
                  quarterly_weight=backtest("berkeley.rda","weight",80,100),
                  quarterly_height=backtest("berkeley.rda","height",80,100))
    (ROOT/"models/growth_validation.json").write_text(json.dumps(result,indent=2))
    print(result)


