"""Run separately from the original NHANES experiment."""
import hashlib
import json
import joblib
import numpy as np
import sklearn.metrics as metrics
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedGroupKFold, ParameterGrid, GroupShuffleSplit
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier
from survey_model import DATA, MODEL, VERSION, SCHEMA, TARGETS, prepare

SEED = 412


def candidates():
    return [
        (LogisticRegression(max_iter=500), {"C":[0.05,0.5]}),
        (RandomForestClassifier(n_estimators=120,random_state=SEED,n_jobs=2),
         {"min_samples_leaf":[12,45]}),
        (XGBClassifier(n_estimators=70,learning_rate=.06,n_jobs=2,random_state=SEED),
         {"max_depth":[1,3]})
    ]


def split(d, fraction):
    splitter = GroupShuffleSplit(n_splits=1,test_size=fraction,random_state=SEED)
    return [d.iloc[i] for i in next(splitter.split(d,groups=d.Household_ID))]


def evaluate(y,p,threshold):
    q = p >= threshold
    return dict(accuracy=metrics.accuracy_score(y,q),
                precision=metrics.precision_score(y,q,zero_division=0),
                recall=metrics.recall_score(y,q), f1=metrics.f1_score(y,q),
                auc=metrics.roc_auc_score(y,p), brier=metrics.brier_score_loss(y,p),
                log_loss=metrics.log_loss(y,p), prevalence=float(y.mean()),
                confusion=metrics.confusion_matrix(y,q).tolist())


def main():
    dev,test = split(prepare(),.2)
    train,cal = split(dev,.25)
    cols = list(SCHEMA)
    report = dict(version=VERSION,sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
                  sizes=[len(x) for x in (train,cal,test)], outcomes={})
    bundle = {}
    for outcome in TARGETS:
        results = []
        cv = StratifiedGroupKFold(4,shuffle=True,random_state=SEED)
        for estimator,grid in candidates():
            pipe = make_pipeline(SimpleImputer(strategy="most_frequent"),
                                 OneHotEncoder(handle_unknown="ignore",sparse_output=False),
                                 estimator)
            key = pipe.steps[-1][0] + "__"
            def fit(data, params):
                y = data[outcome]
                return pipe.set_params(**params).fit(data[cols],y,
                    **{key+"sample_weight":compute_sample_weight("balanced",y)})

            def cross_validate(params):
                scores = []
                for tr,va in cv.split(train,train[outcome],train.Household_ID):
                    val = train.iloc[va]
                    probs = fit(train.iloc[tr],params).predict_proba(val[cols])[:,1]
                    scores.append(metrics.roc_auc_score(val[outcome],probs))
                return float(np.mean(scores))

            trials = [(cross_validate(params),params)
                      for params in ParameterGrid({key+k:v for k,v in grid.items()})]
            score,params = max(trials,key=lambda trial:trial[0])
            model = CalibratedClassifierCV(FrozenEstimator(fit(train,params)),method="sigmoid")
            model.fit(cal[cols],cal[outcome])
            results.append((score,model,params))
        winner = max(results,key=lambda r:r[0])
        rows = []
        for item in results:
            score,model,params = item
            # Relative risk bands from calibrated development scores.
            cuts = np.quantile(model.predict_proba(cal[cols])[:,1],[.33,.67]).tolist()
            p = model.predict_proba(test[cols])[:,1]
            rows.append(dict(selected=item is winner,params=params,cv_auc=score,cuts=cuts,
                             **evaluate(test[outcome],p,cuts[1])))
            if item is winner:
                bundle[outcome] = (model,cuts)
                print(outcome,rows[-1],flush=True)
        report["outcomes"][outcome] = rows
    joblib.dump((VERSION,SCHEMA,bundle),MODEL,compress=3)
    MODEL.with_suffix(".json").write_text(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()

