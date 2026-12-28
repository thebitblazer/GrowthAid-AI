"""Paired household bootstrap of BDHS transfer differences."""
import numpy as np
import pandas as pd
import json
from sklearn.metrics import roc_auc_score,average_precision_score
from .evaluate import external,bundle
from .train import predict
from .prepare import SEED,OUT,TARGETS


def main():
    hold,shared,old,schema = external()
    locked = json.loads((OUT/"selection.json").read_text())
    groups = list(hold.groupby("Household_ID").indices.values())
    rng = np.random.default_rng(SEED)
    draws = [np.concatenate([groups[i] for i in rng.integers(len(groups),size=len(groups))])
             for _ in range(1000)]
    results = []
    for target in TARGETS:
        name = target.capitalize()
        y = hold[name].to_numpy()
        a = predict(bundle(target,"portable",locked),shared)
        b = old[name][0].predict_proba(hold[list(schema)])[:,1]
        for metric,fn in [("auc",roc_auc_score),("ap",average_precision_score),
                          ("brier",lambda y,p:np.mean((y-p)**2))]:
            delta = [fn(y[i],a[i])-fn(y[i],b[i]) for i in draws]
            lo,hi = np.quantile(delta,[.025,.975])
            results.append(dict(target=target,metric=metric,difference=fn(y,a)-fn(y,b),lo=lo,hi=hi))
    pd.DataFrame(results).to_csv(OUT/"paired.csv",index=False)


if __name__=="__main__":
    main()
