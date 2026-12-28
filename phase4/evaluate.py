"""Held-out diagnostics. Run only with a completed development lock."""
import json
import joblib
import numpy as np
import pandas as pd
from sklearn import metrics as m
from threadpoolctl import threadpool_limits
from .prepare import OUT,ROOT,TARGETS,SEED,DIGEST,hash_file
from .train import load_part,predict

REPS = 400


def bundle(target,key,locked):
    path = OUT/target/(key+".joblib")
    if hash_file(path)!=locked[target]["trials"][key]["sha256"]:
        raise ValueError("Model digest mismatch")
    obj = joblib.load(path)
    if obj["source"]!=DIGEST or obj["outcome"]!=target or obj["key"]!=key:
        raise ValueError("Wrong model")
    return obj


def metrics(y,p,t,weight=None):
    y,p = np.asarray(y,dtype=int),np.asarray(p,dtype=float)
    if len(y)!=len(p) or not np.isfinite(p).all() or not ((0<=p)&(p<=1)).all():
        raise ValueError("Invalid probabilities")
    w = np.ones(len(y)) if weight is None else np.asarray(weight,dtype=float)
    tn,fp,fn,tp = m.confusion_matrix(y,p>=t,labels=[0,1],sample_weight=w).ravel()
    def div(a,b):
        return a/b if b else 0.
    bin_id = np.minimum((10*p).astype(int),9)
    ece = np.sum(np.abs(np.bincount(bin_id,weights=w*(y-p))))/w.sum()
    precision,recall,_ = m.precision_recall_curve(y,p,sample_weight=w)
    return dict(pr_auc=m.auc(recall,precision),n=len(y),events=int(y.sum()),prevalence=np.average(y,weights=w),threshold=t,
                auc=m.roc_auc_score(y,p,sample_weight=w) if len(np.unique(y))>1 else np.nan,
                ap=m.average_precision_score(y,p,sample_weight=w),accuracy=(tn+tp)/w.sum(),
                precision=div(tp,tp+fp),recall=div(tp,tp+fn),sensitivity=div(tp,tp+fn),
                specificity=div(tn,tn+fp),f1=div(2*tp,2*tp+fp+fn),tn=tn,fp=fp,fn=fn,tp=tp,
                brier=np.average((p-y)**2,weights=w),mean_prediction=np.average(p,weights=w),
                logloss=m.log_loss(y,p,sample_weight=w,labels=[0,1]),ece=ece)


def cluster_ci(y,p,t,groups,reps=REPS):
    """Percentile bootstrap with fixed scores. Aggregate ties before rank statistics."""
    y,p = np.asarray(y,dtype=int),np.asarray(p,dtype=float)
    _,g = np.unique(groups,return_inverse=True)
    n = g.max()+1
    vals,idx = np.unique(-p,return_inverse=True)
    boundary = np.sum(-vals>=t)
    rng = np.random.default_rng(SEED)
    out = []
    for _ in range(reps):
        w = np.bincount(rng.integers(0,n,n),minlength=n)[g]
        pos = np.bincount(idx,weights=w*y)
        neg = np.bincount(idx,weights=w*(1-y))
        a,b = pos.sum(),neg.sum()
        if a==0 or b==0:
            continue
        tp,fp = pos[:boundary].sum(),neg[:boundary].sum()
        cum = pos.cumsum()
        prec = cum / np.maximum(cum+neg.cumsum(),1)
        active = (neg+pos)>0
        pr_area = np.trapezoid(np.r_[1.,prec[active]],np.r_[0.,cum[active]/a])
        out.append([pr_area,((cum-.5*pos)*neg).sum()/(a*b),(pos*prec).sum()/a,
                    (w*(p-y)**2).sum()/w.sum(),tp/a,1-fp/b,2*tp/(tp+fp+a),
                    (tp+b-fp)/(a+b),tp/max(tp+fp,1)])
    stats = ["pr_auc","auc","ap","brier","sensitivity","specificity","f1","accuracy","precision"]
    return {k+"_"+side:v for side,arr in zip(["lo","hi"],np.quantile(out,[.025,.975],axis=0))
            for k,v in zip(stats,arr)}


def external():
    from survey_model import prepare,MODEL,DATA,SCHEMA
    from train_bdhs import split
    if hash_file(DATA)!=json.loads(MODEL.with_suffix(".json").read_text())["sha256"]:
        raise ValueError("Unexpected external extract")
    hold = split(prepare(),.2)[1].reset_index(drop=True)
    portable = pd.DataFrame(dict(age_band=hold.HW1//6,sex=hold.B4,
        order_band=np.select([hold.BORD==1,hold.BORD<=3],[1,2],default=3),
        maternal_band=(hold.V013-1).clip(upper=5),education=hold.V106,
        wealth_band=hold.V190.replace({1:1,2:1,3:2,4:3,5:3}),residence=hold.V025))
    if len(hold)!=837 or portable.isna().any().any():
        raise ValueError("Check BDHS mapping")
    models = joblib.load(MODEL)[2]
    return hold,portable,models,SCHEMA


def slices(d,part):
    for name,values in [("age",pd.cut(d.age,[-1,5,11,23,35,47,59],
                            labels=["0-5","6-11","12-23","24-35","36-47","48-59"])),
                        ("sex",d.sex),("residence",d.residence),("wealth",d.wealth),("state",d.state)]:
        for level in sorted(values.unique()):
            mask = np.asarray(values==level)
            if mask.sum()>=100:
                yield name,str(level),mask


def main():
    locked = json.loads((OUT/"selection.json").read_text())
    if set(locked)!=set(TARGETS):
        raise ValueError("Missing selections")
    results,sub,cal,intervals,weighted = [],[],[],[],[]
    for part in ["test","region"]:
        data = load_part(part)
        for target,cfg in locked.items():
            d = data.dropna(subset=[target])
            y = d[target].to_numpy(dtype=int)
            for key in ["prevalence",*cfg["trials"]]:
                if key=="prevalence":
                    p,t = np.full(len(d),cfg["prevalence"]),.5
                else:
                    obj = bundle(target,key,locked)
                    p,t = predict(obj,d),obj["threshold"]
                    del obj
                label = dict(part=part,target=target,model=key)
                results.append(dict(**label,**metrics(y,p,t)))
                if key!=cfg["winner"]:
                    continue
                print(label,flush=True)
                intervals.append(dict(**label,**cluster_ci(y,p,t,d.psu)))
                weighted.append(dict(**label,**metrics(y,p,t,d.weight)))
                for k,v,mask in slices(d,part):
                    sub.append(dict(**label,group=k,level=v,**metrics(y[mask],p[mask],t)))
                for j in range(10):
                    mask = np.minimum((p*10).astype(int),9)==j
                    if mask.any():
                        cal.append(dict(**label,lower=j/10,n=mask.sum(),predicted=p[mask].mean(),observed=y[mask].mean()))
    hold,shared,old,schema = external()
    for target in TARGETS:
        name = target.capitalize()
        y = hold[name].to_numpy()
        model,cuts = old[name]
        obj = bundle(target,"portable",locked)
        for key,p,t in [("phase3",model.predict_proba(hold[list(schema)])[:,1],cuts[1]),
                        ("portable",predict(obj,shared),obj["threshold"])]:
            label = dict(part="BDHS",target=target,model=key)
            results.append(dict(**label,**metrics(y,p,t)))
            intervals.append(dict(**label,**cluster_ci(y,p,t,hold.Household_ID)))
    for name,rows in [("comparison",results),("subgroups",sub),("reliability",cal),
                      ("intervals",intervals),("weight_sensitivity",weighted)]:
        pd.DataFrame(rows).to_csv(OUT/(name+".csv"),index=False)


if __name__=="__main__":
    with threadpool_limits(2):
        main()
