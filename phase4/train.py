"""Development and calibration only. Locked choices precede evaluation."""
import gc
import json
import time
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import GroupKFold
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score,average_precision_score,precision_recall_curve
from sklearn.utils.class_weight import compute_sample_weight
from threadpoolctl import threadpool_limits
from .prepare import OUT,SEED,TARGETS,SETS,NUM,DIGEST,hash_file

FAMILIES = ["Logistic","Forest","XGBoost","LightGBM","CatBoost"]
TRIALS = {k:"registration" for k in FAMILIES}
TRIALS.update(age_sex="age_sex",state="geography",wealth="wealth",portable="portable")


def estimator(key):
    common = dict(random_state=SEED,n_jobs=2)
    if key in ("Logistic","age_sex"):
        return LogisticRegression(max_iter=200,C=.5)
    if key=="Forest":
        return RandomForestClassifier(n_estimators=72,min_samples_leaf=40,max_depth=14,max_samples=.75,**common)
    if key=="XGBoost":
        from xgboost import XGBClassifier
        return XGBClassifier(tree_method="hist",n_estimators=140,learning_rate=.06,max_depth=4,
                             min_child_weight=20,subsample=.9,**common)
    if key=="CatBoost":
        from catboost import CatBoostClassifier
        return CatBoostClassifier(iterations=160,depth=6,learning_rate=.07,l2_leaf_reg=5,
                                  thread_count=2,verbose=False,allow_writing_files=False,random_seed=SEED)
    from lightgbm import LGBMClassifier
    return LGBMClassifier(n_estimators=125,num_leaves=15,learning_rate=.06,min_child_samples=100,
                          force_col_wise=True,verbosity=-1,deterministic=True,**common)


def transform(cols):
    num = [k for k in cols if k in NUM]
    cat = [k for k in cols if k not in NUM]
    return ColumnTransformer([
        ("numeric",make_pipeline(SimpleImputer(strategy="median",add_indicator=True),StandardScaler()),num),
        ("levels",OneHotEncoder(handle_unknown="ignore",sparse_output=False,dtype=np.float32),cat)],
        sparse_threshold=0,verbose_feature_names_out=False)


def fit(key,d,y):
    cols = SETS[TRIALS[key]]
    enc = transform(cols)
    x = enc.fit_transform(d[cols])
    model = estimator(key)
    weights = compute_sample_weight("balanced",y)
    model.fit(x,y,sample_weight=weights)
    return dict(key=key,cols=cols,encoder=enc,model=model)


def design(bundle,d):
    return bundle["encoder"].transform(d[bundle["cols"]])


def margin(bundle,x):
    model,key = bundle["model"],bundle["key"]
    if key in ["Logistic","age_sex"]:
        return model.decision_function(x)
    if key=="Forest":
        return model.predict_proba(x)[:,1]
    if key=="XGBoost":
        return model.predict(x,output_margin=True)
    if key=="CatBoost":
        return model.predict(x,prediction_type="RawFormulaVal")
    return model.booster_.predict(x,raw_score=True,num_threads=2)


def predict(bundle,d):
    raw = margin(bundle,design(bundle,d))
    return bundle["calibrator"].predict_proba(raw.reshape(-1,1))[:,1]


def calibrate(bundle,d,y):
    x = margin(bundle,design(bundle,d)).reshape(-1,1)
    c = LogisticRegression(C=10).fit(x,y)
    p = c.predict_proba(x)[:,1]
    precision,recall,threshold = precision_recall_curve(y,p)
    f1 = 2*precision*recall/(precision+recall+1e-15)
    bundle.update(calibrator=c,threshold=float(threshold[np.argmax(f1[:-1])]))


def load_part(part):
    chunks = pd.read_csv(OUT/"clean.csv",chunksize=30000,
                         dtype={k:"float32" for k in pd.read_csv(OUT/"clean.csv",nrows=0) if k!="part"})
    return pd.concat((d.loc[d.part==part].drop(columns="part") for d in chunks),ignore_index=True)


def development(target,train,cal):
    tr = train.dropna(subset=[target]).reset_index(drop=True)
    ca = cal.dropna(subset=[target])
    assert set(tr.psu).isdisjoint(ca.psu)
    y = tr[target].to_numpy().astype(int)
    folds = list(GroupKFold(2,shuffle=True,random_state=SEED).split(tr,y,tr.psu))
    folder = OUT/target
    folder.mkdir(exist_ok=True)
    results = {}
    for key in TRIALS:
        start = time.monotonic()
        scores = []
        for a,b in folds:
            assert set(tr.psu.iloc[a]).isdisjoint(tr.psu.iloc[b])
            obj = fit(key,tr.iloc[a],y[a])
            pred = margin(obj,design(obj,tr.iloc[b]))
            scores.append([roc_auc_score(y[b],pred),average_precision_score(y[b],pred)])
            del obj
        auc,ap = np.mean(scores,axis=0)
        obj = fit(key,tr,y)
        calibrate(obj,ca,ca[target].astype(int))
        obj.update(outcome=target,source=DIGEST)
        path = folder/(key+".joblib")
        joblib.dump(obj,path,compress=2)
        results[key] = dict(auc=auc,ap=ap,folds=scores,threshold=obj["threshold"],sha256=hash_file(path))
        print(target,key,round(auc,4),round(ap,4),round(time.monotonic()-start,1),flush=True)
        del obj
        gc.collect()
    return dict(winner=max(FAMILIES,key=lambda k:results[k]["auc"]),trials=results,
                prevalence=float(y.mean()),train=len(tr),cal=len(ca))


def main():
    if (OUT/"selection.json").exists():
        raise FileExistsError("Selection already locked. Preserve this experiment and use a fresh study directory.")
    train,cal = load_part("fit"),load_part("cal")
    decisions = {}
    with threadpool_limits(2):
        for target in TARGETS:
            decisions[target] = development(target,train,cal)
            (OUT/target/"development.json").write_text(json.dumps(decisions[target],indent=2))
    (OUT/"selection.json").write_text(json.dumps(decisions,indent=2))


if __name__=="__main__":
    main()
