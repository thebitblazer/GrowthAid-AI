import json
import os
import secrets
import sqlite3
import time
from collections import Counter
from datetime import date, timedelta

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_file,
    session,
)
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from growth import age, assess, curves
from report import report
from support import review, monitor
from survey_model import OPTIONS
from districts import districts, METRICS
from storage import connect, folder, initialize

app = Flask(__name__)
with connect() as db:
    initialize(db)
db.close()
app.config.update(
    SECRET_KEY=os.getenv("GROWTH_SECRET") or (folder / "secret").read_text().strip(),
    MAX_CONTENT_LENGTH=32768,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=25),
    TRUSTED_HOSTS=["localhost", "127.0.0.1"],
)
dummy = generate_password_hash(secrets.token_hex())
fields = {
    "mother": "Mother’s age at birth (14 or younger → 14, 45+ → 45)",
    "birth": "Birth weight • whole lb (≤3 → 3, ≥11 → 11)",
    "household": "Household size (7 or more → 7)",
    "milk": "Ever fed breast milk",
    "smoke": "Maternal smoking during pregnancy",
    "food": "Reliable access to nutritious food",
    "water": "Safe drinking water",
    "care": "Access to pediatric care",
    "diet": "Varied complementary foods (6+ months)",
}
labels = {
    "HAZ": "Length or height for age",
    "WAZ": "Weight for age",
    "BAZ": "BMI for age",
    "WFL": "Weight for length",
    "WFH": "Weight for height",
}


def sql(q, *args):
    return g.db.execute(q, args)


def one(q, *args):
    return sql(q, *args).fetchone()


def audit(action, child=None, item=None):
    sql(
        "insert into audit(actor,action,child,item) values(?,?,?,?)",
        g.user["id"],
        action,
        child,
        item,
    )


@app.before_request
def before():
    if request.endpoint == "static":
        return
    g.db = connect()
    g.today = date.today().isoformat()
    g.user = one(
        "select id,login,role from users where id=? and epoch=?",
        session.get("id"),
        session.get("epoch"),
    )
    g.role = g.user["role"] if g.user else None
    g.staff = g.role in ("doctor", "nurse")
    if request.method == "POST":
        if any(len(v) != 1 for k, v in request.form.lists()):
            abort(400)
        if not session.get("csrf") or request.form.get("csrf") != session["csrf"]:
            abort(400)
        sql("begin immediate")
    if request.endpoint != "login" and not g.user:
        return redirect("/login")
    session.setdefault("csrf", secrets.token_urlsafe(24))


@app.after_request
def finish(r):
    if "db" in g:
        if r.status_code < 400:
            g.db.commit()
        else:
            g.db.rollback()
    r.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; object-src 'none'",
        }
    )
    return r


@app.teardown_request
def close(exc):
    if "db" in g:
        g.db.close()


@app.errorhandler(HTTPException)
@app.errorhandler(ValueError)
@app.errorhandler(OverflowError)
@app.errorhandler(sqlite3.IntegrityError)
def problem(e):
    msg = "Check the fields, dates and units. A visit may already exist for that day."
    if isinstance(e, ValueError) and str(e).startswith(
        ("Use ", "Check ", "Enter ", "Choose ", "Visit ", "Profile ")
    ):
        msg = str(e)
    if isinstance(e, HTTPException):
        msg = e.description
    return render_template("error.html", message=msg), getattr(e, "code", 422)


def field(k, required=True, maxlen=800):
    v = request.form.get(k, "").strip()
    if len(v) > maxlen or (required and not v):
        raise ValueError(f"Check {k} (up to {maxlen} characters).")
    return v


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login = field("login", maxlen=60)
        now = int(time.time())
        sql("delete from attempts where stamp<?", now - 300)
        if (
            one("select count(*) from attempts where login=?", login)[0] >= 6
            or one("select count(*) from attempts")[0] >= 30
        ):
            abort(429)
        u = one("select * from users where login=?", login)
        ok = check_password_hash(
            u["password"] if u else dummy, request.form.get("password", "")
        )
        if ok and u:
            session.clear()
            session.permanent = True
            session.update(id=u["id"], epoch=u["epoch"], csrf=secrets.token_urlsafe(24))
            g.user = u
            audit("login")
            sql("delete from attempts where login=?", login)
            return redirect("/")
        sql("insert into attempts values(?,?)", now, login)
        flash("Sign-in failed. Check your username and password.")
    return render_template("login.html")


@app.post("/logout")
def logout():
    audit("logout")
    sql("update users set epoch=epoch+1 where id=?", g.user["id"])
    session.clear()
    return redirect("/login")


def staff():
    if not g.staff:
        abort(403)


def child(pid):
    p = one("select * from children where id=?", pid)
    if not p or not (
        g.staff or (g.role == "caregiver" and p["guardian"] == g.user["id"])
    ):
        abort(404)
    return dict(p)


def visits(pid):
    rows = []
    for v in sql("select * from visits where child=? and replaced=0 order by day", pid):
        r = dict(v)
        r.update(json.loads(r.pop("result")))
        if rows:
            prev = rows[-1]
            r["delta"] = round(r["kg"] - prev["kg"], 3)
            if r["delta"] < 0 and not (r["oedema"] or prev["oedema"]):
                if r["days"] > 4:
                    r["warnings"].append("Weight loss • verify measurement and review")
                elif prev["days"] == 0 and r["kg"] < 0.9 * prev["kg"]:
                    r["warnings"].append(
                        "Early weight loss above 10% • prompt assessment"
                    )
        rows.append(r)
    return rows


def plans(pid):
    return [
        dict(x)
        for x in sql(
            "select * from followups where child=? order by completed is not null,due",
            pid,
        )
    ]


@app.get("/")
@app.post("/")
def home():
    if g.role == "admin":
        return analytics()
    data = []
    q = request.form.get("q", "").strip().casefold()
    status = request.form.get("status", request.args.get("status", ""))
    for p in sql(
        "select id,name,dob,sex from children where ? or guardian=? order by id desc",
        int(g.staff),
        g.user["id"],
    ):
        v = visits(p["id"])
        f = [a for a in plans(p["id"]) if not a["completed"]]
        data.append(
            dict(
                **p,
                latest=v[-1] if v else None,
                review=any(x["warnings"] and not x["ack"] for x in v),
                due=f[0]["due"] if f else "",
                count=len(v),
            )
        )
    filtered = [
        p
        for p in data
        if (q in p["name"].casefold() or q in ("ga-%05d" % p["id"], str(p["id"])))
        and (
            not status
            or (status == "review" and p["review"])
            or (status == "due" and p["due"])
            or (status == "late" and p["due"] and p["due"] < g.today)
        )
    ]
    audit("roster")
    return render_template(
        "home.html",
        rows=filtered,
        allrows=data,
        q=q,
        status=status,
        late=sum(bool(p["due"] and p["due"] < g.today) for p in data),
        recent=sorted(
            [p for p in data if p["latest"]],
            key=lambda p: p["latest"]["day"],
            reverse=True,
        )[:4],
    )


@app.get("/community")
def community():
    if not (g.staff or g.role == "admin"):
        abort(403)
    data = districts()
    indices = [request.args.get(k,i,type=int) for i,k in enumerate(("a","b"))]
    if any(i<0 or i>=len(data) for i in indices):
        abort(400)
    audit("district comparison")
    return render_template("community.html", data=data, indices=indices, metrics=METRICS.values())


def analytics():
    period = request.args.get("period", "all")
    start = str(date.today() - timedelta(days={"30": 30, "90": 90}.get(period, 36500)))
    patients = list(sql("select id,registered,factors from children"))
    counts = {
        k: Counter()
        for k in [
            "Weight for stature",
            "Age at latest visit",
            "Assessment month",
            "Registration month",
            "Food access",
            "Follow-up status",
        ]
    }
    for p in patients:
        rows = [r for r in visits(p["id"]) if r["day"] >= start]
        if p["registered"] >= start:
            counts["Registration month"][p["registered"][:7]] += 1
        for month in set(r["day"][:7] for r in rows):
            counts["Assessment month"][month] += 1
        if rows:
            v = rows[-1]
            ind = v["indicators"]
            counts["Weight for stature"][
                ind.get("WFL", ind.get("WFH", {})).get("label", "Unavailable")
            ] += 1
            counts["Age at latest visit"][
                "Under 2" if v["months"] < 24 else "2–4 years"
            ] += 1
            counts["Food access"][
                json.loads(v["factors"]).get("food") or "Unknown"
            ] += 1
        due = [a for a in plans(p["id"]) if start <= a["due"] <= g.today]
        if due:
            counts["Follow-up status"][
                "Completed"
                if max(due, key=lambda a: (a["due"], a["id"]))["completed"]
                else "Open"
            ] += 1
    safe = {
        k: sorted((key, n, round(100 * n / sum(c.values()))) for key, n in c.items())
        if c and min(c.values()) >= 5
        else []
        for k, c in counts.items()
    }
    audit("analytics")
    return render_template("analytics.html", groups=safe, period=period)


@app.route("/new", methods=["GET", "POST"])
@app.route("/child/<int:pid>/edit", methods=["GET", "POST"])
def edit(pid=None):
    staff()
    p = child(pid) if pid else {}
    guardians = list(sql("select id,login from users where role='caregiver'"))
    if request.method == "POST":
        dob = field("dob")
        sex = int(field("sex"))
        if not pid or dob != p["dob"]:
            age(dob, g.today)
        if sex not in (1, 2):
            abort(400)
        if (
            pid
            and one("select 1 from visits where child=?", pid)
            and (dob != p["dob"] or sex != p["sex"])
        ):
            raise ValueError("Profile dates and sex are locked after first assessment.")
        guardian = int(field("guardian", False) or 0) or None
        if guardian and not any(u["id"] == guardian for u in guardians):
            abort(400)
        factors = {"ml_consent": field("ml_consent",False)=="yes"}
        if guardian and guardian != p.get("guardian") and field("authorized",False)!="yes":
            raise ValueError("Confirm guardian authorization before linking a caregiver.")
        for k, choices in OPTIONS.items():
            val = field(k,False)
            if val and val not in choices:
                raise ValueError("Invalid survey response")
            factors[k] = val or None
        for k in fields:
            x = field(k, False)
            if not x:
                factors[k] = None
            elif k in ("mother", "birth", "household"):
                a, b = {"mother": (14, 45), "birth": (3, 11), "household": (2, 7)}[k]
                if not a <= int(x) <= b:
                    raise ValueError("Check " + fields[k])
                factors[k] = int(x)
            else:
                if x not in ("Yes", "No"):
                    abort(400)
                factors[k] = int(x == "Yes") if k in ("milk", "smoke") else x
        args = (
            field("name", maxlen=80),
            dob,
            sex,
            guardian,
            field("history", False),
            json.dumps(factors),
        )
        if pid:
            if not sql(
                "update children set name=?,dob=?,sex=?,guardian=?,history=?,factors=?,version=version+1 where id=? and version=?",
                *args,
                pid,
                field("version"),
            ).rowcount:
                abort(409)
        else:
            pid = sql(
                "insert into children(name,dob,sex,guardian,history,factors,registered) values(?,?,?,?,?,?,?)",
                *args,
                g.today,
            ).lastrowid
        previous = json.loads(p.get("factors","{}"))
        if factors["ml_consent"] != bool(previous.get("ml_consent")):
            audit("model consent granted" if factors["ml_consent"] else "model consent withdrawn",pid)
        if guardian != p.get("guardian"):
            audit("caregiver link changed",pid,guardian)
        audit("save profile", pid)
        return redirect(f"/child/{pid}")
    if pid:
        audit("edit view", pid)
    return render_template(
        "edit.html",
        p=p,
        factors=json.loads(p.get("factors", "{}")),
        fields=fields,
        guardians=guardians, options=OPTIONS,
    )


@app.get("/child/<int:pid>")
def profile(pid):
    p = child(pid)
    rows = visits(pid)
    factors = json.loads(p["factors"])
    trend = monitor(rows,p["sex"]) if g.staff else {}
    chart = [
        {k: v[k] for k in ("day", "days", "size", "kg", "bmi", "indicators")}
        for v in rows
    ]
    if not g.staff:
        for point in chart:
            point.pop("indicators")
    reference = (
        curves(p["sex"], max(0, rows[0]["days"] - 45), min(1826, rows[-1]["days"] + 45))
        if rows
        else {}
    )
    audit("view", pid)
    revisions = (
        list(
            sql(
                "select * from visits where child=? and replaced=1 order by id desc",
                pid,
            )
        )
        if g.staff
        else []
    )
    return render_template(
        "profile.html",
        p=p,
        rows=rows[::-1],
        plans=plans(pid),
        labels=labels,
        chart=chart,
        reference=reference,
        ml=review(factors,p["sex"],rows[-1],trend) if g.staff and rows else None,
        trend=trend,
        options=OPTIONS,
        fields=fields,
        factors=factors,
        revisions=revisions,
        reviews=list(
            sql(
                "select r.* from reviews r join visits v on v.id=r.visit where v.child=? order by r.id desc",
                pid,
            )
        )
        if g.staff
        else [],
    )


@app.route("/child/<int:pid>/visit", methods=["GET", "POST"])
def visit(pid):
    staff()
    p = child(pid)
    oldid = request.args.get("correct", type=int)
    old = (
        one("select * from visits where id=? and child=? and replaced=0", oldid, pid)
        if oldid
        else None
    )
    if oldid and (not old or g.role != "doctor"):
        abort(403)
    if request.method == "GET":
        audit("assessment form", pid, oldid)
    if request.method == "POST":
        day = field("day")
        kg, cm = float(field("kg")), float(field("cm"))
        posture = field("posture")
        oedema = field("oedema") == "yes"
        if field("oedema") not in ("yes", "no"):
            abort(400)
        premature = "premature" in request.form
        result = assess(p["dob"], p["sex"], day, kg, cm, posture, oedema, premature)
        reason = field("reason", bool(old))
        note = field("note", False)
        if one(
            "select 1 from visits where child=? and day=? and replaced=0 and id!=?",
            pid,
            day,
            oldid or 0,
        ):
            raise ValueError(
                "Visit exists for this day. A doctor can correct it from history."
            )
        if request.form.get("save") != "yes":
            prev = one(
                "select * from visits where child=? and day<? and replaced=0 and id!=? order by day desc limit 1",
                pid,
                day,
                oldid or 0,
            )
            if (
                prev
                and not oedema
                and not prev["oedema"]
                and kg < prev["kg"]
                and result["days"] > 4
            ):
                result["warnings"].append("Weight loss • verify measurement and review")
            return render_template(
                "confirm.html",
                p=p,
                v=result,
                labels=labels,
                form=request.form,
                ml=review(json.loads(p["factors"]),p["sex"],result),
            )
        if int(field("version")) != p["version"]:
            abort(409)
        snapshot = review(json.loads(p["factors"]),p["sex"],result)
        if snapshot["scores"]:
            result["survey"] = snapshot
        if old:
            sql("update visits set replaced=1 where id=?", oldid)
        vid = sql(
            "insert into visits(child,day,kg,cm,posture,oedema,premature,note,result,factors,author,previous,reason) values(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            pid,
            day,
            kg,
            cm,
            posture,
            oedema,
            premature,
            note,
            json.dumps(result),
            p["factors"],
            g.user["id"],
            oldid,
            reason,
        ).lastrowid
        # A changed predecessor can change the subsequent weight-loss alert.
        for changed in {day, old["day"] if old else day}:
            sql(
                "update visits set ack=null,reviewer=null where id=(select id from visits where child=? and day>? and replaced=0 order by day limit 1) and ack is not null",
                pid,
                changed,
            )
        audit("correct" if old else "assess", pid, vid)
        return redirect(f"/child/{pid}")
    return render_template("visit.html", p=p, v=old or {})


@app.post("/child/<int:pid>/action")
def action(pid):
    staff()
    child(pid)
    kind = field("kind")
    if kind == "schedule":
        due = date.fromisoformat(field("due"))
        if due < date.today():
            raise ValueError("Choose today or a future date.")
        item = sql(
            "insert into followups(child,due,plan,author) values(?,?,?,?)",
            pid,
            str(due),
            field("plan"),
            g.user["id"],
        ).lastrowid
    else:
        item = int(field("item"))
        if kind == "ack":
            updated = sql(
                "update visits set ack=?, reviewer=? where id=? and child=? and replaced=0 and ack is null",
                field("note"),
                g.user["id"],
                item,
                pid,
            )
        elif kind == "complete":
            updated = sql(
                "update followups set completed=?, outcome=? where id=? and child=? and completed is null",
                g.today,
                field("note"),
                item,
                pid,
            )
        else:
            abort(400)
        if not updated.rowcount:
            abort(409)
        if kind == "ack":
            sql(
                "insert into reviews(visit,actor,note) values(?,?,?)",
                item,
                g.user["id"],
                field("note"),
            )
    audit(kind, pid, item)
    return redirect(f"/child/{pid}")


@app.get("/child/<int:pid>/report")
def download(pid):
    staff()
    p = child(pid)
    rows = visits(pid)
    if not rows:
        abort(404)
    audit("report", pid)
    trend = monitor(rows,p["sex"])
    return send_file(
        report(p, rows, plans(pid), labels, review(json.loads(p["factors"]),p["sex"],rows[-1],trend), trend),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"GA-{pid:05d}.pdf",
    )


if __name__ == "__main__":
    from waitress import serve

    print("GrowthAid AI   http://127.0.0.1:5055", flush=True)
    serve(app, host="127.0.0.1", port=5055, clear_untrusted_proxy_headers=True)
