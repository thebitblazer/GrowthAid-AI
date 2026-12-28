"""Research-only challengers. Never overwrite the served bundle."""
import json
import hashlib
import warnings
import numpy as np
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.base import clone
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier
from survey_model import DATA, MODEL, prepare, TARGETS, SCHEMA
from train_bdhs import split, evaluate, SEED
from support import load

BASE = ["Age6", "Child_Sex"]
FULL = BASE + list(SCHEMA)[2:] + ["Age3"]
CORE = BASE + ["Birth_Order","Mother_Education","Wealth_Index","Residence","Mother_Age"]


def families(deep):
    params = dict(random_state=SEED, n_jobs=2)
    return {
        "Logistic": LogisticRegression(C=.2 if deep else .025,max_iter=500),
        "Forest": RandomForestClassifier(n_estimators=90,min_samples_leaf=15 if deep else 50,**params),
        "XGBoost": XGBClassifier(n_estimators=90,max_depth=3 if deep else 1,learning_rate=.05,**params),
        "LightGBM": LGBMClassifier(n_estimators=80,num_leaves=7 if deep else 3,min_child_samples=70,
                                   learning_rate=.04,verbosity=-1,deterministic=True,force_col_wise=True,**params),
        "CatBoost": CatBoostClassifier(iterations=90,depth=4 if deep else 2,learning_rate=.06,
                                        random_seed=SEED,thread_count=2,verbose=False,allow_writing_files=False)
    }


def fit(d, target, cols, estimator, balanced):
    pipe = make_pipeline(SimpleImputer(strategy="most_frequent"),
                         OneHotEncoder(handle_unknown="ignore",sparse_output=False),clone(estimator))
    weights = compute_sample_weight("balanced",d[target]) if balanced else None
    pipe.fit(d[cols],d[target],**{pipe.steps[-1][0]+"__sample_weight":weights})
    return pipe


def predict(pipe, d):
    return pipe[-1].predict_proba(pipe[:-1].transform(d))[:,1]


def logit(pipe, d):
    p = np.clip(predict(pipe,d),1e-6,1-1e-6)
    return np.log(p/(1-p)).reshape(-1,1)


def calibrated(train,cal,test,target,config):
    cols,est,balanced = config
    pipe = fit(train,target,cols,est,balanced)
    x = logit(pipe,cal[cols])
    calibrator = LogisticRegression(C=1).fit(x,cal[target])
    cuts = np.quantile(calibrator.predict_proba(x)[:,1],[.33,.67])
    return calibrator.predict_proba(logit(pipe,test[cols]))[:,1],cuts.tolist()


def paired_interval(test,y,old,new):
    # Resample whole households. Descriptive interval on an already reviewed holdout.
    rng = np.random.default_rng(SEED)
    groups = list(test.groupby("Household_ID").indices.values())
    deltas = []
    for _ in range(500):
        idx = np.concatenate([groups[i] for i in rng.integers(len(groups),size=len(groups))])
        deltas.append(roc_auc_score(y[idx],new[idx])-roc_auc_score(y[idx],old[idx]))
    return np.quantile(deltas,[.025,.975]).tolist()


def main():
    warnings.filterwarnings("ignore",message="X does not have valid feature names.*LGBM")
    d = prepare()
    for n in (3,6):
        d[f"Age{n}"] = (d.HW1//n).astype(str)
    dev,test = split(d,.2)
    train,cal = split(dev,.25)
    digest = hashlib.sha256(DATA.read_bytes()).hexdigest()
    if digest != json.loads(MODEL.with_suffix(".json").read_text())["sha256"]:
        raise ValueError("Different source data")
    if sum(part.Household_ID.nunique() for part in (train,cal,test)) != d.Household_ID.nunique():
        raise ValueError("Household leakage")
    report = {}
    for target in TARGETS:
        y = test[target].to_numpy()
        incumbent,cuts = load()[0][target]
        old = incumbent.predict_proba(test[list(SCHEMA)])[:,1]
        prior = np.full(len(y),train[target].mean())
        p,c = calibrated(train,cal,test,target,(BASE,LogisticRegression(C=.1),False))
        scores = report[target] = dict(incumbent=evaluate(y,old,cuts[1]),
            prevalence=evaluate(y,prior,.5),age_sex=evaluate(y,p,c[1]))
        folds = list(StratifiedGroupKFold(4,shuffle=True,random_state=SEED).split(train,train[target],train.Household_ID))
        trials = {}
        for deep in [False,True]:
            for name,est in families(deep).items():
                for cols,balanced in [(CORE,False),(FULL,True),(FULL,False)]:
                    auc = []
                    for tr,va in folds:
                        val = train.iloc[va]
                        model = fit(train.iloc[tr],target,cols,est,balanced)
                        auc.append(roc_auc_score(val[target],predict(model,val[cols])))
                    trials.setdefault(name,[]).append((float(np.mean(auc)),deep,(cols,est,balanced)))
        winner = max(trials,key=lambda name:max(r[0] for r in trials[name]))
        for name,items in trials.items():
            cv,deep,config = max(items,key=lambda r:r[0])
            p,c = calibrated(train,cal,test,target,config)
            scores[name] = dict(cv_auc=cv,deep=deep,columns=config[0],balanced=config[2],
                                cuts=c,**evaluate(y,p,c[1]))
            if name == winner:
                scores[name].update(challenger=True,auc_delta_ci=paired_interval(test,y,old,p))
                print(target,name,scores[name],flush=True)
        MODEL.with_name("phase3.json").write_text(json.dumps(report,indent=2))


if __name__=="__main__":
    main()


