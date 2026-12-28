"""Read-only source audit, cleaning and PSU allocation."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT/"private/datasets/india_kr.csv"
OUT = ROOT/"private/phase4"
DIGEST = "8892fe8075cbe172dd7643b28d3bab569fcaf7b7734fd8799cbc89069a53df1e"
SEED = 4701
GEO = (3, 12, 21, 29)
NAMES = """child_age_months child_sex birth_order preceding_birth_interval_months
size_at_birth birth_weight_grams mother_age_years mother_education mother_height_mm
mother_bmi_x100 wealth_quintile residence_type state_code drinking_water_source
toilet_type household_size psu strata sample_weight_x1000000 height_for_age_zscore_x100
weight_for_age_zscore_x100 weight_for_height_zscore_x100""".split()
SHORT = """age sex order interval size birth_g maternal_age education height_cm bmi
wealth residence state water toilet household psu strata weight haz waz whz""".split()
TARGETS = {"stunting":("haz",-600,600),"wasting":("whz",-500,500),"underweight":("waz",-600,500)}
NUM = ["age","order","interval","birth_g","maternal_age","height_cm","bmi","household"]
CAT = ["sex","size","education","residence","water","toilet","first","age_band"]
FEATURES = NUM+CAT
SETS = {"registration":FEATURES,"age_sex":["age_band","sex"],
        "geography":FEATURES+["state"],"wealth":FEATURES+["wealth"],
        "portable":["age_band","sex","order_band","maternal_band","education","wealth_band","residence"]}


def hash_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def label(x,lo,hi):
    return (x < -200).astype("float32").where(x.between(lo,hi))


def group_check(d):
    if d[["psu","state","strata","residence"]].isna().any().any() or not d.psu.gt(0).all():
        raise ValueError("Missing grouping keys")
    if d.groupby("psu")[["state","strata","residence","weight"]].nunique().gt(1).any().any():
        raise ValueError("PSU is not nested consistently. Verify globally unique sampling keys.")


def assign(d):
    ids = np.sort(d.loc[~d.state.isin(GEO),"psu"].unique())
    np.random.default_rng(SEED).shuffle(ids)
    chunks = np.split(ids,[int(len(ids)*.65),int(len(ids)*.8)])
    lookup = {v:k for k,chunk in zip(["fit","cal","test"],chunks) for v in chunk}
    return d.psu.map(lookup).fillna("region")


def clean(d):
    d = d.loc[d.age.between(0,59)].copy()
    for k,lo,hi in [("sex",1,2),("order",1,30),("size",1,5),("birth_g",500,6000),
                    ("maternal_age",15,49),("education",0,3),("height_cm",1200,2000),
                    ("bmi",1200,6000),("wealth",1,5),("residence",1,2),("household",1,95)]:
        d[k] = d[k].where(d[k].between(lo,hi))
    d["first"] = d.order.eq(1).astype("float32")
    elapsed = d.age+d.interval
    possible = (d.maternal_age+1-10)*12
    d["interval"] = d.interval.where(d.order.gt(1)&d.interval.ge(5)&elapsed.lt(possible))
    d.loc[d.order.eq(1),"interval"] = 0
    d["height_cm"] /= 10
    d["bmi"] /= 100
    d["weight"] /= 1e6
    for k in ["water","toilet"]:
        d[k] = d[k].where(d[k].between(10,96))
    d["age_band"] = d.age//6
    d["order_band"] = np.select([d.order.eq(1),d.order.between(2,3),d.order.ge(4)],[1,2,3],default=np.nan)
    d["maternal_band"] = ((d.maternal_age-15)//5).clip(upper=5)
    d["wealth_band"] = d.wealth.replace({1:1,2:1,3:2,4:3,5:3})
    for target,(k,lo,hi) in TARGETS.items():
        d[target] = label(d[k],lo,hi)
    return d.drop(columns=["haz","waz","whz"])


def main():
    if hash_file(RAW)!=DIGEST:
        raise ValueError("Unreviewed dataset revision")
    OUT.mkdir(parents=True,exist_ok=True)
    d = pd.read_csv(RAW)
    if list(d)!=NAMES or not all(pd.api.types.is_numeric_dtype(x) for x in d.dtypes):
        raise ValueError("Unexpected columns")
    audit = []
    for k,x in d.items():
        if (x.dropna()%1!=0).any():
            raise ValueError("Non-integer raw codes "+k)
        counts = x.value_counts().sort_index()
        counts.to_csv(OUT/(k+".csv"),header=["frequency"])
        audit.append([k,str(x.dtype),x.isna().sum(),len(counts),*map(lambda v:f"{v:g}",x.quantile([0,.25,.5,.75,1])),
                      ", ".join(f"{int(v)} ({n})" for v,n in counts.nlargest(3).items())])
    pd.DataFrame(audit,columns="field dtype blank distinct min Q1 median Q3 max modes".split()).to_csv(OUT/"audit.csv",index=False)
    duplicates = int(d.duplicated().sum())
    d.columns = SHORT
    group_check(d)
    raw = d.loc[d.age.between(0,59)]
    data = clean(d)
    data["part"] = assign(data)
    assert data.groupby("psu").part.nunique().max()==1
    data.to_csv(OUT/"clean.csv",index=False)
    schema = {"source_sha256":DIGEST,"sets":SETS,"numeric":NUM,"split_seed":SEED,"held_out_states":GEO,
              "levels":{k:sorted(data[k].dropna().unique().tolist()) for k in set(sum(SETS.values(),[]))-set(NUM)}}
    (OUT/"schema.json").write_text(json.dumps(schema,indent=2))
    print("rows, duplicates, PSUs, eligible",len(d),duplicates,d.psu.nunique(),len(data))
    print("blanks after",data.isna().loc[:,lambda x:x.any()].sum().to_dict())
    for k in ["size","birth_g","height_cm","bmi","water","toilet","haz","waz","whz","interval"]:
        threshold = 9990 if k not in ("water","toilet","size") else (8 if k=="size" else 97)
        print(k,"blanks",raw[k].isna().sum(),"codes",raw.loc[raw[k]>=threshold,k].value_counts().to_dict())
    print("first",int(data["first"].sum()),"nonfirst blanks",int((raw.order.gt(1)&raw.interval.isna()).sum()))
    print(data.groupby("part").agg({"psu":"nunique","state":"size",**dict.fromkeys(TARGETS,"count")}))
    print("test outcomes sealed for selection")
    if hash_file(RAW)!=DIGEST:
        raise ValueError("Source changed during read")


if __name__=="__main__":
    main()
