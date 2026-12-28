"""Tests against the actual local run. Integration cases require private results."""
import unittest
import json
import numpy as np
import pandas as pd
from .prepare import RAW,OUT,FEATURES,TARGETS,DIGEST,SETS,hash_file,label,group_check,GEO
from .train import load_part,predict
from .evaluate import metrics,bundle,cluster_ci
from .explain import contributions


class Methods(unittest.TestCase):
    def test_strict_boundaries(self):
        for _,lo,hi in TARGETS.values():
            labels = label(pd.Series([lo-1,lo,-201,-200,hi,hi+1,9996,9997,9998,np.nan]),lo,hi)
            np.testing.assert_equal(labels.to_numpy(),[np.nan,1,1,0,0,np.nan,np.nan,np.nan,np.nan,np.nan])

    def test_inputs(self):
        forbidden = {"haz","waz","whz","psu","strata","weight","part",*TARGETS}
        for cols in SETS.values():
            self.assertFalse(set(cols)&forbidden)
        self.assertFalse({"state","wealth"}&set(FEATURES))

    def test_bootstrap_ties(self):
        # Two equal clusters have the same full metric values in every resample.
        y = np.array([0,0,1,1]*2)
        p = np.array([.2,.5,.5,.7]*2)
        result = metrics(y,p,.5)
        ci = cluster_ci(y,p,.5,[0]*4+[1]*4,20)
        for k in ("pr_auc","auc","ap","brier","f1","precision","sensitivity","specificity","accuracy"):
            self.assertAlmostEqual(result[k],ci[k+"_lo"])
            self.assertAlmostEqual(result[k],ci[k+"_hi"])


@unittest.skipUnless((OUT/"selection.json").exists(),"Run the private study first")
class Run(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.locked = json.loads((OUT/"selection.json").read_text())

    def test_unchanged_and_disjoint(self):
        self.assertEqual(hash_file(RAW),DIGEST)
        d = pd.read_csv(OUT/"clean.csv",usecols=["psu","part","state","strata","residence","weight"])
        group_check(d)
        self.assertEqual(d.groupby("psu").part.nunique().max(),1)
        self.assertTrue(d.state.isin(GEO).eq(d.part.eq("region")).all())
        self.assertEqual(len(d),221263)
        d.loc[d.index[0],"state"] = -1
        d = pd.concat([d,d.iloc[:1].assign(state=-2)])
        with self.assertRaises(ValueError):
            group_check(d)

    def test_separate_cohorts(self):
        d = pd.read_csv(OUT/"clean.csv")
        self.assertEqual([d[t].count() for t in TARGETS],[206025,201687,210524])
        self.assertTrue(d.age.between(0,59).all())
        self.assertTrue(d.loc[d.order==1,"interval"].eq(0).all())
        self.assertEqual(d.interval.isna().sum(),611)
        self.assertTrue(d.birth_g.dropna().between(500,6000).all())
        self.assertTrue(d.height_cm.dropna().between(120,200).all())
        self.assertTrue(d.bmi.dropna().between(12,60).all())
        self.assertFalse(d.water.eq(97).any() or d.toilet.eq(97).any())
        self.assertFalse(set(["haz","waz","whz"])&set(d))

    def test_saved_probabilities(self):
        d = load_part("test")
        table = pd.read_csv(OUT/"comparison.csv")
        for target,r in self.locked.items():
            valid = d.dropna(subset=[target])
            obj = bundle(target,r["winner"],self.locked)
            self.assertEqual(set(obj["cols"]),set(FEATURES))
            p = predict(obj,valid)
            row = table[(table.part=="test")&(table.target==target)&(table.model==r["winner"])].iloc[0]
            for k,v in metrics(valid[target],p,obj["threshold"]).items():
                self.assertAlmostEqual(v,row[k],places=7)
            sample = valid.iloc[:16].copy()
            sample.loc[:,["interval","bmi","birth_g","height_cm","water"]] = np.nan
            _,_,pred = contributions(obj,sample)
            np.testing.assert_allclose(pred,predict(obj,sample),atol=1e-6)

    def test_artifacts(self):
        for target,r in self.locked.items():
            self.assertEqual(len(r["trials"]),9)
            for key,trial in r["trials"].items():
                self.assertEqual(hash_file(OUT/target/(key+".joblib")),trial["sha256"])
                self.assertEqual(len(trial["folds"]),2)
