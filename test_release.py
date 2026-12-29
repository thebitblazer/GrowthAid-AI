"""Isolated release controls. No patient DB or external providers."""
import json
import os
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from test_app import app
import storage
from care import history,education
from growth import assess
from notifications import process,emit
from push import validate,deliver
from support import monitor,review


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.home = Path(cls.tmp.name)
        switch = patch.object(storage,"folder",cls.home)
        switch.start()
        cls.addClassCleanup(switch.stop)
        cls.pwd = secrets.token_urlsafe(18)
        db = storage.connect()
        storage.initialize(db)
        storage.seed(db,cls.pwd)
        db.commit()
        db.close()

    def setUp(self):
        self.c = app.test_client()
        self.db = storage.connect()
        self.addCleanup(self.db.close)

    def post(self,path,**kw):
        with self.c.session_transaction() as s:
            kw["csrf"] = s["csrf"]
        return self.c.post(path,data=kw)

    def login(self,name,password=None):
        self.c = app.test_client()
        self.c.get("/login")
        self.assertEqual(self.post("/login",login=name,password=password or self.pwd).status_code,302)

    def test_guardian_change_resets_consent(self):
        self.login("doctor")
        fields = dict(name="Link Reset",dob=str(date.today()-timedelta(days=430)),sex=1,ml_consent="yes")
        loc = self.post("/new",**fields).location
        self.assertEqual(self.post(loc+"/edit",**fields,guardian=4,authorized="yes",version=1).status_code,302)
        row = self.db.execute("SELECT factors FROM children WHERE name='Link Reset'").fetchone()
        self.assertFalse(json.loads(row[0])["ml_consent"])

    def test_activated_family_isolation(self):
        self.login("nurse")
        loc = self.post("/new",name="Link Example",dob=str(date.today()-timedelta(days=365)),sex=2,
                        ml_consent="yes").location
        self.assertEqual(self.post(loc+"/invite",verified="no").status_code,409)
        r = self.post(loc+"/invite",verified="yes")
        code = r.data.split(b'value="')[-1].split(b'"')[0].decode()
        self.assertGreater(len(code),25)
        self.c = app.test_client()
        self.c.get("/activate")
        pwd = secrets.token_urlsafe(16)
        data = dict(login="newfamily",code=code,password=pwd,agree="yes")
        self.assertEqual(self.post("/activate",**data).status_code,302)
        self.c.get("/activate")
        self.assertEqual(self.post("/activate",**dict(data,login="second")).status_code,422)
        self.login("newfamily",pwd)
        self.assertIn(b"Link Example",self.c.get("/").data)
        self.assertEqual(self.c.get("/child/1/summary").status_code,404)
        for path in (loc+"/visit",loc+"/edit",loc+"/action",loc+"/request",loc+"/dismiss",loc+"/invite"):
            self.assertEqual(self.post(path).status_code,403)
        self.assertEqual(self.post(loc+"/consent",choice="withdraw").status_code,302)
        row = self.db.execute("select factors from children where name='Link Example'").fetchone()
        self.assertFalse(json.loads(row[0])["ml_consent"])
        self.assertEqual(self.post(loc+"/consent",choice="unlink").status_code,302)
        self.assertEqual(self.c.get(loc).status_code,404)

    def test_role_and_summary(self):
        self.login("family")
        for path in ["/analytics","/community","/child/1/report","/child/1/edit"]:
            self.assertEqual(self.c.get(path).status_code,403)
        self.assertTrue(self.c.get("/child/1/summary").data.startswith(b"%PDF"))
        self.assertEqual(self.c.get("/child/3/summary").status_code,404)
        self.assertNotIn(b"Demonstration visit",self.c.get("/child/1").data)
        self.login("admin")
        self.assertEqual(self.c.get("/inbox").status_code,403)
        self.assertNotIn(b"Mira Ray",self.c.get("/analytics").data)
        self.assertIn(b"Unweighted",self.c.get("/community?scope=state").data)

    def test_request(self):
        self.login("nurse")
        self.assertEqual(self.post("/child/2/request",item=1,reason="Check").status_code,404)
        self.assertEqual(self.post("/child/1/request",item=1,reason="Check scale").status_code,302)
        rid=self.db.execute("select id from correction_requests where visit=1").fetchone()[0]
        self.assertEqual(self.post("/child/1/dismiss",item=rid,reason="retain").status_code,403)
        self.login("doctor")
        self.assertIn(b"Check scale",self.c.get("/child/1").data)
        self.assertEqual(self.post("/child/1/dismiss",item=rid,reason="Verified").status_code,302)

    def test_inbox(self):
        with self.db:
            process(self.db)
            self.assertEqual(process(self.db),0)
            emit(self.db,1,"concern","check")
            emit(self.db,1,"concern","check")
        self.login("family")
        self.assertIn(b"Growth concern",self.c.get("/inbox").data)
        other=self.db.execute("select id from notifications where recipient=1 limit 1").fetchone()[0]
        self.assertEqual(self.post("/inbox",action="read",item=other).status_code,404)
        self.post("/inbox",action="all")
        self.assertEqual(self.c.get("/inbox/count").json["unread"],0)
        self.post("/inbox",action="preferences")
        with self.db:
            emit(self.db,1,"changed","quiet")
        self.assertEqual(self.c.get("/inbox/count").json["unread"],0)

    def test_push_mock(self):
        payload = dict(endpoint="https://fcm.googleapis.com/test-only",keys=dict(auth="a"*22,p256dh="b"*87))
        for url in ["http://127.0.0.1/", "https://fcm.googleapis.com@localhost/test"]:
            with self.assertRaises(ValueError):
                validate(dict(payload,endpoint=url))
        data = validate(payload)
        with self.db:
            self.db.execute("insert or replace into preferences values(1,1,1,1)")
            self.db.execute("insert into subscriptions values(?,1,?,0)",(data["endpoint"],json.dumps(data)))
            emit(self.db,1,"changed","push")
        sent = []
        deliver(self.db,sent.append)
        deliver(self.db,sent.append)
        self.assertEqual(len(sent),1)

    def test_security(self):
        self.assertEqual(self.c.get("/healthz").json,{"status":"ok"})
        with self.c.get("/sw.js") as response:
            self.assertEqual(response.status_code,200)
        self.assertEqual(self.c.get("/private/clinic.db").status_code,404)
        self.assertEqual(self.c.get("/login",headers={"Host":"untrusted.invalid"}).status_code,400)
        self.assertEqual(self.c.post("/login").status_code,400)
        self.c.get("/login")
        for _ in range(6):
            self.assertEqual(self.post("/login",login="blocked",password="bad").status_code,200)
        self.assertEqual(self.post("/login",login="blocked",password="bad").status_code,429)
        self.login("doctor")
        self.assertEqual(self.c.get("/").headers["Cache-Control"],"no-store")
        self.assertIn("frame-ancestors",self.c.get("/").headers["Content-Security-Policy"])

    def test_production_gate(self):
        env={k:v for k,v in os.environ.items() if not k.startswith("GROWTH_")}
        env.update(GROWTH_MODE="production")
        run=subprocess.run([sys.executable,"-c","import storage"],env=env,capture_output=True)
        self.assertNotEqual(run.returncode,0)
        self.assertIn(b"Production requires",run.stderr)

    def test_migration_restore(self):
        old = sqlite3.connect(self.home/"legacy.db")
        self.addCleanup(old.close)
        old.executescript((storage.base/"schema.sql").read_text().split("BEGIN IMMEDIATE")[0])
        old.execute("pragma user_version=1")
        storage.seed(old,self.pwd)
        old.commit()
        previous = old.execute("select * from visits").fetchall()
        storage.initialize(old)
        storage.initialize(old)
        self.assertEqual(previous,old.execute("select * from visits").fetchall())
        restored = sqlite3.connect(self.home/"restored.db")
        self.addCleanup(restored.close)
        old.backup(restored)
        self.assertEqual(restored.execute("pragma integrity_check").fetchone()[0],"ok")
        self.assertEqual(restored.execute("pragma foreign_key_check").fetchall(),[])
        self.assertEqual(previous,restored.execute("select * from visits").fetchall())

    def test_education(self):
        with self.assertRaises(ValueError):
            history({"meals":"3"},4,"First")
        with self.assertRaises(ValueError):
            history({"maternal_bmi":"nan"},15,"First")
        f = history({"diarrhoea":"Yes","vaccines":"No record"},8,"First")
        self.assertEqual(f["prior_months"],"Not applicable")
        tips = " ".join(education(f,8,None,[]))
        self.assertIn("vaccination",tips)
        self.assertIn("illness",tips)

    def test_score_only_matches_explanations(self):
        from survey_model import OPTIONS, MODEL
        from support import estimate
        from wasting import card, MODEL as phase4
        if not MODEL.is_file() or not phase4.is_file():
            self.skipTest("Local research models required")
        profile = dict(ml_consent=True, maternal_years=26, members=4,
                       **{k: v[0] for k,v in OPTIONS.items()})
        profile.update(Mother_Age="25-29",Electricity=None,Wealth_Index=None)
        full = estimate(profile,2,16,routine=True)
        with patch("support.explain",side_effect=AssertionError):
            quick = estimate(profile,2,16,routine=True,explain_scores=False)
        self.assertEqual(len(quick["scores"]),2)
        self.assertEqual(quick["message"],full["message"])
        for score, original in zip(quick["scores"],full["scores"]):
            self.assertEqual(score,dict(original,up=[],down=[]))
        full = card(profile,2,16)
        quick = card(profile,2,16,explain=False)
        self.assertEqual(quick["probability"],full["probability"])
        self.assertEqual(quick["missing"],full["missing"])

    def test_wasting_research_card(self):
        from wasting import card, inputs, load, MODEL
        from survey_model import OPTIONS
        profile = dict(ml_consent=True, maternal_years=26, members=4,
                       **{k: v[0] for k,v in OPTIONS.items()})
        profile["Mother_Age"] = "25-29"
        row,_ = inputs(profile,1,14)
        self.assertEqual((row["order"],row["interval"],row["age_band"]),(1,0,2))
        self.assertFalse({"water","toilet","birth_g","height_cm","bmi"} & row.keys())
        self.assertIsNone(card(dict(profile,ml_consent=False),1,14))
        with patch.object(storage,"production",True):
            self.assertIsNone(card(profile,1,14))
        for invalid in (dict(members=None),dict(maternal_years=None),dict(maternal_years=36),
                        dict(Birth_Order="Second/third"),dict(birth_grams=9998),dict(prior_months=18)):
            self.assertNotIn("probability",card(dict(profile,**invalid),1,14))
        self.assertNotIn("probability",card(profile,1,60))
        with patch("wasting.load",side_effect=ValueError("Rejected")):
            with self.assertLogs(level="WARNING"):
                self.assertNotIn("probability",card(profile,1,14))
        if not MODEL.is_file():
            self.skipTest("Private Phase 4 bundle unavailable")
        import pandas as pd
        from phase4.train import predict
        obj = load()
        frame = pd.DataFrame([row],columns=obj["cols"],dtype="float32")
        result = card(profile,1,14)
        self.assertEqual(result["probability"],round(float(predict(obj,frame)[0])*100,2))
        self.assertEqual(result["auc"],.6021)
        self.assertTrue(result["up"] and result["down"])
        self.assertIn("Birth weight (g)",result["missing"])
        self.assertEqual(result,card(dict(profile,kg=13,cm=91,whz=-3,bmi=19),1,14))

        self.login("doctor")
        form = dict(profile,name="Research Example",dob=str(date.today()-timedelta(days=430)),
                    sex=1,ml_consent="yes",guardian=4,authorized="yes")
        loc = self.post("/new",**form).location
        data = dict(day=str(date.today()),kg=9,cm=75,posture="L",oedema="no",version=1)
        preview = self.post(loc+"/visit",**data).data
        self.assertIn(b"/research",preview)
        self.assertIn(b"Tree SHAP contributions", self.post(loc+"/research",version=1,day=data["day"]).data)
        self.assertEqual(self.post(loc+"/visit",save="yes",**data).status_code,302)
        with patch("app.estimate") as scoring, patch("app.wasting_card") as wasting:
            page = self.c.get(loc).data
            scoring.assert_not_called()
            wasting.assert_not_called()
        self.assertNotIn(b"wasting-card",page)
        key = dict(version=1,visit=page.split(b'name="visit" value="')[1].split(b'"')[0].decode())
        with patch("phase4.explain.individual",side_effect=AssertionError), patch("support.explain",side_effect=AssertionError):
            page = self.post(loc+"/research",**key).data
        self.assertIn(b"Test ROC-AUC 0.6021",page)
        self.assertIn(b"Tree SHAP contributions",page)
        self.assertIn(b"calibrated log odds",self.post(loc+"/research",outcome="Wasting",**key).data)
        with patch("app.wasting_card",side_effect=AssertionError):
            self.assertEqual(self.post(loc+"/research",**key).data,page)
            self.assertIn(b"calibrated log odds",self.post(loc+"/research",outcome="Wasting",**key).data)
        self.assertEqual(self.c.post(loc+"/research",data=key).status_code,400)
        self.assertEqual(self.post(loc+"/research",**dict(key,visit=0,day="bad")).status_code,422)
        self.assertEqual(self.post(loc+"/research",**dict(key,visit=999999)).status_code,409)
        self.assertEqual(self.post(loc+"/research",outcome="unknown",**key).status_code,400)
        with patch("app.production",True):
            self.assertEqual(self.post(loc+"/research",**key).status_code,400)
            with self.c.session_transaction() as session:
                payload = dict(key,csrf=session["csrf"])
            secure = self.c.post(loc+"/research",base_url="https://localhost",data=payload)
            self.assertEqual(secure.status_code,403)
        change = dict(form,version=1,members=7)
        self.assertEqual(self.post(loc+"/edit",**change).status_code,302)
        self.assertEqual(self.post(loc+"/research",**key).status_code,409)
        key["version"]=2
        with patch("app.wasting_card",wraps=card) as spy:
            self.assertEqual(self.post(loc+"/research",**key).status_code,200)
            self.assertEqual(spy.call_args.args[0]["members"],7)
        self.login("family")
        self.assertEqual(self.post(loc+"/research",**key).status_code,403)
        self.assertNotIn(b"wasting-card",self.c.get(loc).data)
        self.assertEqual(self.post(loc+"/consent",choice="withdraw").status_code,302)
        self.login("doctor")
        self.assertEqual(self.post(loc+"/research",**key).status_code,403)
        self.assertNotIn(b"/research",self.c.get(loc).data)
        self.assertNotIn(b"wasting-card",self.c.get(loc).data)

    def test_horizons_and_wasting(self):
        today = date.today()
        rows = []
        for i in range(5):
            v = assess(str(today-timedelta(days=500)),2,str(today-timedelta(days=120-30*i)),9+.2*i,74+i,"L")
            rows.append(dict(v,kg=9+.2*i,premature=False,oedema=False))
        for n in (3,4,5):
            self.assertEqual(len(monitor(rows[:n],2)["horizons"]),n-2)
        rows[-1]["oedema"]=True
        self.assertFalse(monitor(rows,2).get("horizons"))
        from survey_model import OPTIONS
        ml = review(dict(ml_consent=True,**{k:v[0] for k,v in OPTIONS.items()}),2,v)
        self.assertNotIn("Wasting",[s["name"] for s in ml["scores"]])
        self.assertNotIn("Wasting",ml["message"])
