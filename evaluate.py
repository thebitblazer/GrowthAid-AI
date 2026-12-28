import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn import metrics as m
from sklearn.calibration import calibration_curve

from risk import load_model, research_only

model = load_model()
data = pd.read_csv("survey/prepared.csv")
test = data[data.cycle == "J"].copy()
X = test[model["features"]].fillna(dict(zip(model["features"], model["median"])))
test["p"] = [
    research_only(row, row_month)[0]
    for row, row_month in zip(X.to_dict("records"), test.months)
]


def metrics(d):
    y, p = d.target, d.p
    q = p >= model["threshold"]
    tn, fp, fn, tp = m.confusion_matrix(y, q).ravel()
    return dict(
        n=len(d),
        accuracy=m.accuracy_score(y, q),
        precision=m.precision_score(y, q),
        sensitivity=m.recall_score(y, q),
        specificity=tn / (tn + fp),
        F1=m.f1_score(y, q),
        ROC_AUC=m.roc_auc_score(y, p),
        AP=m.average_precision_score(y, p),
        Brier=m.brier_score_loss(y, p),
        mean_p=p.mean(),
        observed=y.mean(),
        TN=tn,
        FP=fp,
        FN=fn,
        TP=tp,
    )


groups = {
    "all": test,
    "boys": test[test.sex == 1],
    "girls": test[test.sex == 2],
    "under2": test[test.months < 24],
    "2plus": test[test.months >= 24],
    "small_household": test[test.household <= 4],
    "large_household": test[test.household > 4],
}
results = pd.DataFrame({k: metrics(v) for k, v in groups.items()}).T
results.to_csv("models/test.csv")
print(results.round(4).to_string())
fig, axes = plt.subplots(1, 3, figsize=(12, 4), layout="constrained")
y, p = test.target, test.p
m.RocCurveDisplay.from_predictions(y, p, ax=axes[0], plot_chance_level=True)
m.PrecisionRecallDisplay.from_predictions(y, p, ax=axes[1], plot_chance_level=True)
obs, pred = calibration_curve(y, p, n_bins=5, strategy="quantile")
axes[2].plot([0, 0.2], [0, 0.2], "--", color="gray")
axes[2].plot(pred, obs, "o-")
axes[2].set(
    xlabel="Mean estimate", ylabel="Observed fraction", title="Calibration by quintile"
)
fig.suptitle("NHANES 2017–18   /   WHZ > 2   /   Research only")
fig.savefig("models/evaluation.png", dpi=130)
