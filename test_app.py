import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sandbox = tempfile.TemporaryDirectory()
os.environ["GROWTH_HOME"] = sandbox.name
from app import app
from growth import assess, score, status
from risk import notice, research_only
from storage import connect, seed


def day(n):
    return str(date.today() - timedelta(days=n))


class Standards(unittest.TestCase):
    def test_who_published_examples(self):
        # WHO anthro README, four rows, four scores per row
        for sex, d, kg, cm, expected in [
            (1, 1001, 18, 120, [7.31, 2.20, -2.39, -3.01]),
            (2, 1000, 15, 80, [-3.50, 0.95, 4.13, 4.66]),
            (1, 1010, 10, 100, [1.62, -2.76, -5.19, -5.61]),
            (1, 1000, 15, 100, [1.70, 0.69, -0.29, -0.58]),
        ]:
            r = assess(day(d), sex, day(0), kg, cm, "H")["indicators"]
            for k, y in zip(["HAZ", "WAZ", "WFH", "BAZ"], expected):
                self.assertAlmostEqual(r[k]["z"], y, delta=0.0051)
        self.assertEqual(round(score("wei", 2, 1522, 17), 2), 0.24)
        self.assertEqual(round(score("len", 1, 987, 72.16), 2), -6.09)

    def test_posture(self):
        for n, size, key in [(730, 80.7, "WFL"), (731, 80, "WFH")]:
            r = assess(day(n), 1, day(0), 10, 80, "H")
            self.assertEqual(r["size"], size)
            self.assertIn(key, r["indicators"])
        self.assertEqual(assess(day(731), 2, day(0), 10, 80, "L")["size"], 79.3)
        self.assertAlmostEqual(score("wfl", 1, 45, 2.441), 0)

    def test_bad_measures_and_dates(self):
        for age, visit, w, h in [
            (40, 41, 5, 50),
            (1828, 0, 14, 90),
            (40, -1, 5, 55),
            (40, 0, -2, 55),
            (40, 0, float("nan"), 55),
            (40, 0, 3, 50.45),
            (40, 0, 5, 0),
        ]:
            with self.assertRaises(ValueError):
                assess(day(age), 1, day(visit), w, h, "H")

    def test_flags(self):
        self.assertIn("Extreme", status("WAZ", 5.1))
        self.assertEqual(status("WFL", -3), "wasting")
        self.assertEqual(status("WFL", 3), "Overweight")
        self.assertEqual(status("HAZ", -2), "Within screening limits")
        self.assertIsNone(
            assess(day(50), 2, day(0), 3, 40, "L")["indicators"]["WFL"]["z"]
        )
        r = assess(day(50), 2, day(0), 3, 52, "L", True, True)
        self.assertEqual(list(r["indicators"]), ["HAZ"])
        self.assertIsNone(r["bmi"])
        self.assertEqual(len(r["warnings"]) >= 2, True)

    def test_explanations(self):
        from support import estimate
        from survey_model import OPTIONS
        f = dict(ml_consent=True,**{k:v[0] for k,v in OPTIONS.items()})
        self.assertFalse(estimate(f,1,60)["scores"])
        self.assertFalse(estimate({"ml_consent":True},1,12)["scores"])
        del f["Electricity"]
        result = estimate(f,1,12)
        self.assertIn("Electricity",result["missing"])
        self.assertEqual(len(result["scores"]),3)
        for s in result["scores"]:
            self.assertTrue(0<s["probability"]<100)
            self.assertTrue(all(x[-1]>0 for x in s["up"]))
            self.assertTrue(all(x[-1]<0 for x in s["down"]))

    def test_model(self):
        d = dict(mother=27, birth=8, household=3, milk=1, smoke=0)
        p, contrib = research_only(d, 30)
        self.assertTrue(0 < p < 1)
        self.assertGreater(contrib["birth"], 0)
        self.assertIn("disabled", notice(d))
        self.assertIsNone(research_only(d, 60))
        self.assertIsNone(research_only({}, 30))
        self.assertIsNone(research_only(dict(d, birth=50), 30))
        self.assertIsNone(research_only(d, 30, Path("missing.json")))
        self.assertIn("unavailable", notice({}, Path("missing.json")))


class Clinic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.testing = True
        with connect() as db:
            seed(db, "only-for-tests")
        db.close()

    def setUp(self):
        self.c = app.test_client()

    def post(self, url, **data):
        with self.c.session_transaction() as session:
            data["csrf"] = session["csrf"]
        return self.c.post(url, data=data)

    def login(self, role):
        self.c.get("/login")
        self.assertEqual(
            self.post("/login", login=role, password="only-for-tests").status_code, 302
        )

    def test_auth(self):
        self.assertEqual(self.c.get("/").status_code, 302)
        self.assertEqual(self.c.post("/login").status_code, 400)
        self.c.get("/login")
        self.assertIn(
            b"failed", self.post("/login", login="doctor", password="wrong").data
        )
        self.login("doctor")
        self.assertIn(b"Patient overview", self.c.get("/").data)
        self.post("/logout")
        self.assertEqual(self.c.get("/child/1").status_code, 302)

    def test_family(self):
        self.login("family")
        self.assertEqual(self.c.get("/community").status_code,403)
        self.assertNotIn(b"Eli Snow", self.c.get("/").data)
        self.assertNotIn(b"Demonstration visit", self.c.get("/child/1").data)
        self.assertEqual(self.c.get("/child/2").status_code, 404)
        for path in ("/child/1/report", "/child/1/edit", "/child/1/visit", "/new"):
            self.assertEqual(self.c.get(path).status_code, 403)
        self.assertEqual(self.post("/child/1/action", kind="schedule").status_code, 403)

    def test_admin(self):
        self.login("admin")
        r = self.c.get("/?period=30")
        self.assertIn(b"Insufficient", r.data)
        self.assertNotIn(b"Mira Ray", r.data)
        self.assertEqual(self.c.get("/child/1").status_code, 404)

    def test_nurse(self):
        self.login("nurse")
        self.assertEqual(self.c.get("/child/1/visit?correct=1").status_code, 403)
        self.assertEqual(self.c.get("/child/1/visit").status_code, 200)

    def test_survey_workflow(self):
        from survey_model import OPTIONS
        self.login("doctor")
        profile = dict(name="Survey Demo", dob=day(480), sex=1, ml_consent="yes",
                       **{k:v[0] for k,v in OPTIONS.items()})
        self.assertEqual(self.post("/new", **dict(profile, Residence="bad")).status_code,422)
        self.assertEqual(self.post("/new", **dict(profile, guardian=4)).status_code,422)
        loc = self.post("/new", **profile).location
        for n,w,h in [(60,10,77),(30,10.1,78),(0,10.1,79)]:
            data = dict(day=day(n),kg=w,cm=h,posture="L",oedema="no",version=1)
            preview = self.post(loc+"/visit",**data)
            self.assertIn(b"/research",preview.data)
            self.assertIn(b"Test ROC-AUC",self.post(loc+"/research",day=data["day"],version=1).data)
            self.assertEqual(self.post(loc+"/visit",save="yes",**data).status_code,302)
        page = self.c.get(loc).data
        self.assertNotIn(b"Test ROC-AUC",page)
        visit = page.split(b'name="visit" value="')[1].split(b'"')[0].decode()
        panel = self.post(loc+"/research",visit=visit,version=1)
        self.assertEqual(panel.data.count(b"Test ROC-AUC"),3)
        self.assertEqual(page.count(b"Saved at visit"),3)
        self.assertIn(b"30 days after",page)
        self.assertIn(b"Weight stalled",page)
        self.assertTrue(self.c.get(loc+"/report").data.startswith(b"%PDF"))
        profile.update(version=1,ml_consent="")
        self.assertEqual(self.post(loc+"/edit",**profile).status_code,302)
        self.assertNotIn(b"BDHS22-v1",self.c.get(loc).data.split(b"Visit history")[-1])
        self.assertNotIn(b"Test ROC-AUC",self.c.get(loc).data)

    def test_districts(self):
        self.login("admin")
        page=self.c.get("/community?a=1&b=5")
        self.assertEqual(page.status_code,200)
        self.assertIn(b"706 survey districts",page.data)
        self.assertEqual(self.c.get("/community?a=-1").status_code,400)

    def test_flow(self):
        self.login("doctor")
        profile = dict(
            name="New Child",
            dob=day(360),
            sex=2,
            guardian=4, authorized="yes",
            history="<script>bad()</script>",
            mother=24,
            birth=7,
            milk="Yes",
            smoke="No",
            water="No",
            household=3,
        )
        loc = self.post("/new", **profile).location
        self.assertTrue(loc.startswith("/child/"))
        self.assertIn(b"New Child", self.post("/", q="new").data)
        self.assertNotIn(b"<script>bad()", self.c.get(loc).data)
        data = dict(day=day(10), kg=9, cm=73, posture="L", oedema="no", version=1)
        self.assertEqual(
            self.post(loc + "/visit", **dict(data, kg="")).status_code, 422
        )
        self.assertIn(b"Review before saving", self.post(loc + "/visit", **data).data)
        self.assertEqual(self.post(loc + "/visit", save="yes", **data).status_code, 302)
        self.assertEqual(self.post(loc + "/visit", save="yes", **data).status_code, 422)
        data.update(day=day(0), kg=8)
        self.post(loc + "/visit", save="yes", **data)
        self.assertIn(b"Weight loss", self.c.get(loc).data)
        with connect() as db:
            vid = db.execute("select max(id) from visits").fetchone()[0]
        action = loc + "/action"
        self.assertEqual(
            self.post(action, kind="ack", item=vid, note="Verified").status_code, 302
        )
        self.assertIn(b"Verified", self.c.get(loc).data)
        self.assertEqual(
            self.post(
                loc + "/visit?correct=" + str(vid),
                **dict(data, kg=8.2),
                reason="Scale checked",
                save="yes",
            ).status_code,
            302,
        )
        self.assertIn(b"Superseded", self.c.get(loc).data)
        self.assertEqual(
            self.post(
                action, kind="schedule", due=day(-3), plan="Check again"
            ).status_code,
            302,
        )
        item = db.execute("select max(id) from followups").fetchone()[0]
        self.assertEqual(
            self.post(
                "/child/1/action", kind="complete", item=item, note="Wrong child"
            ).status_code,
            409,
        )
        self.assertEqual(
            self.post(action, kind="complete", item=item, note="Called").status_code,
            302,
        )
        self.assertIn(b"Called", self.c.get(loc).data)
        self.assertTrue(self.c.get(loc + "/report").data.startswith(b"%PDF"))
        db.close()
        code = """from app import app
from storage import connect
db=connect()
pid=db.execute("select id from children where name='New Child'").fetchone()[0]
assert db.execute('select count(*) from visits where child=? and replaced=0',(pid,)).fetchone()[0]==2
assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
"""
        subprocess.run([sys.executable, "-c", code], check=True)


if __name__ == "__main__":
    unittest.main()
