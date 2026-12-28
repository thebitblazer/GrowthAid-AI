"""Backend safety, data separation and known-value regression checks."""
from datetime import date,timedelta
import json
import unittest
from unittest.mock import patch
from growth import assess,score,tables,value,percentile,status,track_curve
from support import estimate,monitor,review,load
from survey_model import MODEL,SCHEMA,OPTIONS,prepare
from train_bdhs import split

def visit(days,kg,cm,**kw):
    birth=date.today()-timedelta(days=1000)
    d=birth+timedelta(days=days)
    r=assess(str(birth),1,str(d),kg,cm,"L" if days<731 else "H",**kw)
    return dict(r,kg=kg,oedema=kw.get("oedema",False),premature=kw.get("preterm",False))


class Reference(unittest.TestCase):
    def test_official_example(self):
        self.assertAlmostEqual(score("len",1,44,50),(50/56.4833-1)/.03492)
        self.assertEqual([percentile(z) for z in [-2,0,2]],[2.28,50,97.72])

    def test_boundaries(self):
        for sex in (1,2):
            for kind,key in [("wei",90),("len",0),("bmi",731),("wfh",95),("wfl",65)]:
                for z in (-3,-2,2,3):
                    self.assertEqual(score(kind,sex,key,value(tables[kind][sex,key],z)),z)
        self.assertEqual(status("WFH",3.001),"Obesity")
        self.assertEqual(status("WAZ",-2.001),"underweight")
        self.assertEqual(status("HAZ",-3.001),"Severe stunting")
        self.assertEqual(status("BAZ",2.001),"Overweight")

    def test_input_and_age(self):
        today=str(date.today())
        for sex in [True,0,3,"2"]:
            with self.assertRaises(ValueError):
                assess(today,sex,today,3,50,"L")
        for kg in [None,False,float("inf")]:
            with self.assertRaises(ValueError):
                assess(today,1,today,kg,50,"L")
        self.assertIsNone(track_curve("len",1,730,80,30))
        self.assertIsNone(track_curve("wei",2,1820,15,30))
        self.assertEqual(visit(0,3.2,50)["months"],0)

    def test_constant_z(self):
        for z in [-3.5,-1,0,1,3.5]:
            start=track_curve("wei",1,100,5,30)
            self.assertIsNotNone(start)
            row=tables["wei"][1,100]
            k=1 if z>=0 else -1
            x=value(row,z) if abs(z)<=3 else 1.5*value(row,3*k)-.5*value(row,2*k)
            self.assertAlmostEqual(score("wei",1,130,track_curve("wei",1,100,x,30)),z)


class Guardrails(unittest.TestCase):
    def test_household_separation(self):
        dev,test=split(prepare(),.2)
        train,cal=split(dev,.25)
        self.assertEqual([len(d) for d in (train,cal,test)],[2442,808,837])
        for a,b in [(train,cal),(cal,test),(test,train)]:
            self.assertTrue(set(a.Household_ID).isdisjoint(b.Household_ID))
            self.assertTrue(set(a.woman_row).isdisjoint(b.woman_row))

    def test_model_schema_and_metrics(self):
        banned={"HW70","HW71","HW72","UNDERWT","STUNTED","WASTED","Household_ID","CASEID"}
        self.assertFalse(banned.intersection(SCHEMA))
        results=json.loads(MODEL.with_name("phase3.json").read_text())
        for name,(model,cuts) in load()[0].items():
            self.assertEqual(list(model.feature_names_in_),list(SCHEMA))
            self.assertTrue(0<cuts[0]<cuts[1]<1)
            original=next(r for r in load()[1][name] if r["selected"])
            self.assertAlmostEqual(original["auc"],results[name]["incumbent"]["auc"])
            for result in results[name].values():
                self.assertEqual(sum(map(sum,result["confusion"])),837)

    def test_imputation_sensitivity(self):
        f=dict(ml_consent=True,**{k:v[0] for k,v in OPTIONS.items()})
        del f["Mother_Education"],f["Wealth_Index"]
        r=estimate(f,2,32)
        self.assertIn("Across possible",r["message"])
        self.assertEqual(r,estimate(f,2,32))
        self.assertFalse(estimate(dict(f,Residence=None),2,32)["scores"])
        self.assertFalse(estimate(dict(f,ml_consent="no"),2,32)["scores"])

    def test_priority_and_preterm(self):
        rows=[visit(300,9,73),visit(330,9.1,74),visit(360,9.3,75,preterm=True)]
        self.assertFalse(monitor(rows,1)["ranges"])
        self.assertIn("specialist",review({},1,rows[-1])["message"])
        rows[-1]=visit(360,9.3,75,oedema=True)
        self.assertFalse(monitor(rows,1)["ranges"])
        with patch("support.load",side_effect=OSError),self.assertLogs(level="ERROR"):
            f=dict(ml_consent=True,**{k:v[0] for k,v in OPTIONS.items()})
            r=review(f,1,rows[-1])
        self.assertTrue(r["message"].startswith("Arrange urgent"))
        self.assertFalse(r["scores"])

    def test_trends(self):
        rows=[visit(300,10,73),visit(330,9.6,74),visit(360,9,75)]
        trend=monitor(rows,1)
        self.assertAlmostEqual(trend["velocity"]["kg"],-.6)
        self.assertTrue(any("faltering" in w for w in trend["flags"]))
        self.assertGreater(trend["tracking"]["size"],75)
        self.assertNotIn("tracking",monitor(rows[:1],1))
        self.assertFalse(monitor(rows[:2],1)["ranges"])
        self.assertIn("food access",review({"food":"No"},1,rows[-1])["message"])

