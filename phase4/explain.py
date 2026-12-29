"""Local, exact tree SHAP for the frozen registration models. No clinic access."""
import argparse
import json
import numpy as np
import pandas as pd
from scipy.special import expit
from .prepare import OUT,TARGETS,SEED
from .train import design,load_part,margin
from .evaluate import bundle


def contributions(obj,d):
    x = design(obj,d)
    names = obj["encoder"].get_feature_names_out()
    key,model = obj["key"],obj["model"]
    if key=="CatBoost":
        from catboost import Pool
        parts = model.get_feature_importance(Pool(x),type="ShapValues",thread_count=2)
    elif key=="XGBoost":
        from xgboost import DMatrix
        parts = model.get_booster().predict(DMatrix(x,nthread=2),pred_contribs=True,approx_contribs=False)
    elif key in ("LightGBM","state","wealth","portable"):
        parts = model.booster_.predict(x,pred_contrib=True,num_threads=2)
    else:
        raise ValueError("Expected a boosted-tree model")
    coef = obj["calibrator"].coef_[0,0]
    base = coef*parts[:,-1]+obj["calibrator"].intercept_[0]
    effects = {}
    for j,name in enumerate(names):
        field = name.removeprefix("missingindicator_")
        field = next(c for c in sorted(obj["cols"],key=len,reverse=True)
                     if field==c or field.startswith(c+"_"))
        field = {"first":"order","age_band":"age"}.get(field,field)
        effects[field] = effects.get(field,0)+coef*parts[:,j]
    out = pd.DataFrame(effects)
    raw = margin(obj,x)
    p = obj["calibrator"].predict_proba(raw.reshape(-1,1))[:,1]
    if not np.allclose(expit(base+out.sum(axis=1).to_numpy()),p,atol=2e-6,rtol=0):
        raise ValueError("SHAP reconstruction failed")
    return out,base,p


def individual(obj,row):
    effects,base,p = contributions(obj,row)
    values = effects.iloc[0].sort_values(key=abs,ascending=False)
    return dict(target=obj["outcome"],model=obj["key"],probability=float(p[0]),
                baseline_log_odds=float(base[0]),effects_log_odds=values.to_dict(),
                missing=[k for k in obj["cols"] if row[k].isna().any()],
                interpretation="Positive values raise model log odds. Negative values lower them. Associations only.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--row",type=int,help="Zero-based row of private/phase4/clean.csv (research only)")
    args = parser.parse_args()
    lock = json.loads((OUT/"selection.json").read_text())
    if args.row is not None:
        if args.row<0:
            parser.error("Index must be nonnegative")
        row = pd.read_csv(OUT/"clean.csv",skiprows=range(1,args.row+1),nrows=1)
        if row.empty:
            parser.error("Row outside cleaned cohort")
        results = [individual(bundle(t,r["winner"],lock),row) for t,r in lock.items()]
        (OUT/"individual.json").write_text(json.dumps(results,indent=2))
        return
    test = load_part("test")
    rows = []
    for target in TARGETS:
        obj = bundle(target,lock[target]["winner"],lock)
        sample = test.dropna(subset=[target]).sample(n=2048,random_state=SEED).reset_index(drop=True)
        effects,_,_ = contributions(obj,sample)
        for field,importance in effects.abs().mean().sort_values(ascending=False).items():
            known = sample[field].dropna()
            result = dict(target=target,field=field,mean_abs_log_odds=importance,n=len(sample))
            if field in ("birth_g","height_cm","bmi","education","household"):
                low,high = known.quantile([.25,.75])
                if low<high:
                    result.update(q1=low,q3=high,low_mean=effects.loc[sample[field]<=low,field].mean(),
                                  high_mean=effects.loc[sample[field]>=high,field].mean())
            if field=="toilet":
                result.update(code31_mean=effects.loc[sample[field]==31,field].mean(),
                              code12_mean=effects.loc[sample[field]==12,field].mean())
            rows.append(result)
        example = individual(obj,sample.iloc[:1])
        (OUT/target/"example.json").write_text(json.dumps(example,indent=2))
    pd.DataFrame(rows).to_csv(OUT/"importance.csv",index=False)


if __name__=="__main__":
    main()
