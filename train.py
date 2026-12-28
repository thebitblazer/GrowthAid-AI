import json
import time

import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import LeaveOneGroupOut, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from risk import artifact, bounds

df = pd.read_csv("survey/prepared.csv")
tr = df[df.cycle < "I"]
va = df[df.cycle == "I"]
cols = list(bounds)
rows = []
for kind, options in [
    ("Logistic", [LogisticRegression(C=c) for c in (0.03, 1)]),
    (
        "Forest",
        [
            RandomForestClassifier(n_estimators=80, min_samples_leaf=n, random_state=42)
            for n in (25, 75)
        ],
    ),
    (
        "Boost",
        [
            GradientBoostingClassifier(
                n_estimators=50, max_depth=n, learning_rate=0.06, random_state=42
            )
            for n in (1, 2)
        ],
    ),
]:
    fits = []
    for est in options:
        model = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), est)
        cv = cross_validate(
            model,
            tr[cols],
            tr.target,
            groups=tr.cycle,
            cv=LeaveOneGroupOut(),
            scoring=["roc_auc", "average_precision", "neg_brier_score"],
        )
        fits.append((cv["test_average_precision"].mean(), cv, model))
    ap, cv, model = max(fits, key=lambda f: f[0])
    start = time.perf_counter()
    model.fit(tr[cols], tr.target)
    p = model.predict_proba(va[cols])[:, 1]
    elapsed = time.perf_counter() - start
    y = va.target
    rows.append(
        dict(
            model=kind,
            config=str(model[-1]),
            cv_ap=ap,
            cv_auc=cv["test_roc_auc"].mean(),
            valid_auc=roc_auc_score(y, p),
            valid_ap=average_precision_score(y, p),
            valid_brier=brier_score_loss(y, p),
            seconds=elapsed,
        )
    )
    if kind == "Logistic":
        fp, tp, thresholds = roc_curve(y, p)
        idx = (tp - fp).argmax()
        params = dict(
            features=cols,
            median=model[0].statistics_.tolist(),
            mean=model[1].mean_.tolist(),
            scale=model[1].scale_.tolist(),
            weights=model[2].coef_[0].tolist(),
            intercept=model[2].intercept_[0],
            threshold=thresholds[idx],
            validation_sensitivity=tp[idx],
            validation_specificity=1 - fp[idx],
            outcome="WHO WHZ > 2 at same exam",
            clinical_use=False,
        )
        artifact.write_text(json.dumps(params, indent=2))
pd.DataFrame(rows).to_csv("models/comparison.csv", index=False)
print(pd.DataFrame(rows).to_string())
