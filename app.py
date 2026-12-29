import hashlib
import json
import os
import secrets
import sqlite3
import time
from collections import Counter, OrderedDict
from functools import lru_cache
from itertools import groupby
from threading import Lock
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
from support import review, monitor, estimate
from wasting import card as wasting_card
from survey_model import OPTIONS
from districts import districts, METRICS
from storage import connect, folder, initialize, production, mode
from notifications import emit, retire, process
from care import history, education, NUMBERS, CHOICES, SPECIAL
from portal import register, months_now

app = Flask(__name__)
app.jinja_env.globals.update(mode=mode)
with connect() as db:
    initialize(db)
db.close()
app.config.update(
    SECRET_KEY=os.getenv("GROWTH_SECRET") or (folder / "secret").read_text().strip(),
    MAX_CONTENT_LENGTH=32768,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=25),
    TRUSTED_HOSTS=[os.environ["GROWTH_HOST"]] if production else ["localhost","127.0.0.1"],
    SESSION_COOKIE_SECURE=production,
    SESSION_COOKIE_NAME="growthaid_"+mode,
    SESSION_REFRESH_EACH_REQUEST=False,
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
    if production and not request.is_secure:
        abort(400)
    if request.endpoint in ("static","worker","health") or request.endpoint is None:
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
    if request.endpoint not in ("login","activate") and not g.user:
        return redirect("/login")
    if g.user and (g.staff or g.role=="caregiver") and request.endpoint!="research":
        if request.endpoint!="count":
            session.modified=True
        g.unread = one("""SELECT count(*) FROM notifications n JOIN children c ON n.child=c.id
            WHERE recipient=? AND seen IS NULL AND (? OR c.guardian=?)""",
            g.user["id"],int(g.staff),g.user["id"])[0]
        g.browser = bool(one("SELECT 1 FROM preferences WHERE recipient=? AND browser=1",g.user["id"]))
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
    if production:
        r.headers["Strict-Transport-Security"]="max-age=31536000"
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
            if u["role"]!="admin":
                process(g.db)
            sql("delete from attempts where login=?", login)
            return redirect("/")
        sql("insert into attempts values(?,?)", now, login)
        flash("Sign-in failed. Check your username and password.")
    return render_template("login.html")


@app.post("/logout")
def logout():
    audit("logout")
    sql("DELETE FROM subscriptions WHERE recipient=?",g.user["id"])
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
    return unpack(sql("select * from visits where child=? and replaced=0 order by day",pid))


def weight_warning(prev,row):
    if not prev or row["oedema"] or prev["oedema"] or round(row["kg"]-prev["kg"],3)>=0:
        return None
    if row["days"] > 4:
        return "Weight loss • verify measurement and review"
    if prev["days"] == 0 and row["kg"] < 0.9 * prev["kg"]:
        return "Early weight loss above 10% • prompt assessment"


def unpack(source):
    rows = []
    for v in source:
        r = dict(v)
        r.update(json.loads(r.pop("result")))
        if rows:
            prev = rows[-1]
            r["delta"] = round(r["kg"] - prev["kg"], 3)
            warning = weight_warning(prev,r)
            if warning:
                r["warnings"].append(warning)
        rows.append(r)
    return rows


def plans(pid):
    return [
        dict(x)
        for x in sql(
            "select f.*,u.login as assigned from followups f left join assignments a on a.plan=f.id left join users u on u.id=a.nurse where f.child=? order by f.completed is not null,f.due",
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
    from collections import defaultdict
    history_rows = defaultdict(list)
    for row in sql("""SELECT v.child,v.day,v.kg,v.cm,v.oedema,v.premature,CASE WHEN instr(v.result,'"survey"') THEN json_remove(v.result,'$.survey') ELSE v.result END AS result,v.ack FROM visits v
            JOIN children c ON v.child=c.id WHERE v.replaced=0 AND (? OR c.guardian=?)
            ORDER BY v.child,v.day""",int(g.staff),g.user["id"]):
        history_rows[row["child"]].append(row)
    due = dict(sql("""SELECT f.child,min(f.due) FROM followups f JOIN children c ON f.child=c.id
                     WHERE f.completed IS NULL AND (? OR c.guardian=?) GROUP BY f.child""",
                   int(g.staff),g.user["id"]))
    assigned = {r[0] for r in sql("""SELECT f.child FROM assignments a JOIN followups f
        ON a.plan=f.id WHERE a.nurse=? AND f.completed IS NULL""",g.user["id"])} if g.role=="nurse" else set()
    pending = {r[0] for r in sql("""SELECT DISTINCT v.child FROM correction_requests cr
                  JOIN visits v ON cr.visit=v.id WHERE cr.resolved IS NULL""")} if g.staff else set()
    for p in sql(
        "select id,name,dob,sex from children where ? or guardian=? order by id desc",
        int(g.staff),
        g.user["id"],
    ):
        v = unpack(history_rows.pop(p["id"], ()))
        trend_alert = bool(monitor(v, flags_only=True).get("flags"))
        data.append(
            dict(
                **p,
                trend_alert=trend_alert,
                latest=v[-1] if v else None,
                pending=p["id"] in pending,
                review=p["id"] in pending or (trend_alert and not v[-1]["ack"]) or any(x["warnings"] and not x["ack"] for x in v),
                due=due.get(p["id"],""),
                count=len(v),
            )
        )
    filtered = [
        p
        for p in data
        if (q in p["name"].casefold() or q in ("ga-%05d" % p["id"], str(p["id"])))
        and (
            not status
            or (status == "mine" and p["id"] in assigned)
            or (status == "review" and p["review"])
            or (status == "due" and p["due"])
            or (status == "late" and p["due"] and p["due"] < g.today)
        )
    ]
    audit("roster")
    return render_template(
        "home.html" if g.staff else "family.html",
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
    scope = request.args.get("scope","district")
    try:
        data = districts()
    except (OSError,ValueError):
        return render_template("community.html",data=[],scope=scope)
    if scope=="state":
        from districts import states
        data = states()
    elif scope!="district":
        abort(400)
    indices = [request.args.get(k,i,type=int) for i,k in enumerate(("a","b"))]
    if any(i<0 or i>=len(data) for i in indices):
        abort(400)
    audit("district comparison")
    return render_template("community.html", data=data, scope=scope, indices=indices, metrics=METRICS.values())


@app.get("/analytics")
def analytics():
    if not (g.staff or g.role=="admin"):
        abort(403)
    period = request.args.get("period", "all")
    start = str(date.today() - timedelta(days={"30": 30, "90": 90}.get(period, 36500)))
    counts = {
        k: Counter()
        for k in [
            "Weight for stature",
            "Age at latest visit",
            "Assessment month",
            "Concern month",
            "Registration month",
            "Food access",
            "Follow-up status",
        ]
    }
    for month, n in sql("""SELECT substr(registered,1,7), count(*) FROM children
                           WHERE registered>=? GROUP BY 1""",start):
        counts["Registration month"][month] = n
    # Stream one timeline at a time. Keep the predecessor for weight-loss checks
    # even when the previous visit falls outside the reporting period.
    timeline = sql("""SELECT child,day,kg,oedema,json_extract(result,'$.days') AS days,
                     json_array_length(result,'$.warnings') AS flagged,
                     json_extract(result,'$.months') AS months,
                     coalesce(json_extract(result,'$.indicators.WFL.label'),
                              json_extract(result,'$.indicators.WFH.label'),'Unavailable') AS stature,
                     json_extract(factors,'$.food') AS food
                     FROM visits WHERE replaced=0 ORDER BY child,day""")
    for _, history_rows in groupby(timeline, key=lambda r:r["child"]):
        previous = latest = None
        assessed, flagged = set(), set()
        for row in history_rows:
            if row["day"] >= start:
                latest = row
                month = row["day"][:7]
                assessed.add(month)
                if row["flagged"] or weight_warning(previous,row):
                    flagged.add(month)
            previous = row
        if latest:
            counts["Assessment month"].update(assessed)
            counts["Concern month"].update(flagged)
            counts["Weight for stature"][latest["stature"]] += 1
            counts["Age at latest visit"]["Under 2" if latest["months"] < 24 else "2–4 years"] += 1
            counts["Food access"][latest["food"] or "Unknown"] += 1
    due = sql("""SELECT child,completed FROM followups WHERE due BETWEEN ? AND ?
                 ORDER BY child,due DESC,id DESC""",start,g.today)
    for _, items in groupby(due, key=lambda r:r["child"]):
        counts["Follow-up status"]["Completed" if next(items)["completed"] else "Open"] += 1
    safe = {
        k: sorted((key, n, round(100 * n / sum(c.values()))) for key, n in c.items())
        if c and min(c.values()) >= 5
        else []
        for k, c in counts.items()
    }
    completion = list(sql("""SELECT completed IS NOT NULL AS done, count(DISTINCT child) AS children,
                          count(*) AS total FROM followups WHERE due BETWEEN ? AND ? GROUP BY done""",start,g.today))
    if len(completion)==2 and all(r["children"]>=5 for r in completion):
        total = sum(r["total"] for r in completion)
        safe["All due plans"] = [("Completed" if r["done"] else "Open",r["total"],round(100*r["total"]/total))
                                 for r in completion]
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
        if pid and guardian != p.get("guardian"):
            # Reconfirm separately after changing the authorized household contact.
            factors["ml_consent"] = False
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
        factors.update(history(request.form,months_now({"dob":dob}),factors.get("Birth_Order")))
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
            sql("DELETE FROM invitations WHERE child=?",pid)
            sql("""DELETE FROM notifications WHERE child=? AND recipient IN
                   (SELECT id FROM users WHERE role='caregiver')""",pid)
            audit("caregiver link changed",pid,guardian)
        if guardian:
            emit(g.db,pid,"changed","profile-"+str(one("select version from children where id=?",pid)[0]),"family")
        audit("save profile", pid)
        return redirect(f"/child/{pid}")
    if pid:
        audit("edit view", pid)
    return render_template(
        "edit.html",
        p=p,
        factors=json.loads(p.get("factors", "{}")),
        fields=fields,
        guardians=guardians, options=OPTIONS,numbers=NUMBERS,choices=CHOICES,special=SPECIAL,
    )


# Only public WHO tables are cached across sessions.
reference_curves = lru_cache(maxsize=96)(curves)
_research_cache = OrderedDict()
_research_lock = Lock()


@app.post("/child/<int:pid>/research")
def research(pid):
    staff()
    if production:
        abort(403)
    version = int(field("version"))
    visit_id = int(field("visit", False) or 0)
    outcome = field("outcome",False)
    if outcome not in ("","Stunting","Underweight","Wasting"):
        abort(400)

    def context():
        p = child(pid)
        factors = json.loads(p["factors"])
        if factors.get("ml_consent") is not True:
            abort(403)
        if version != p["version"]:
            abort(409)
        if visit_id:
            latest = one("select id,day from visits where child=? and replaced=0 order by day desc limit 1",pid)
            if not latest or latest["id"] != visit_id:
                abort(409)
            day = latest["day"]
        else:
            day = field("day")  # Unsaved assessment preview
        months = age(p["dob"],day)[1]
        return factors, p["sex"], months

    inputs = context()
    session.modified = True
    # Session and record revisions isolate cached results. No names or notes in the key.
    key = hashlib.sha256(json.dumps([session["csrf"],pid,version,visit_id,outcome,inputs],
                                    sort_keys=True).encode()).digest()
    with _research_lock:
        now = time.monotonic()
        while _research_cache and next(iter(_research_cache.values()))[0] <= now:
            _research_cache.popitem(last=False)
        hit = _research_cache.get(key)
    if hit:
        _, ml, wasting = hit
    else:
        # Model imports and inference must not hold SQLite's writer lock.
        g.db.commit()
        ml = None if outcome=="Wasting" else estimate(
            *inputs, routine=True, explain_scores=bool(outcome), outcome=outcome)
        wasting = wasting_card(*inputs, explain=bool(outcome)) if outcome in ("","Wasting") else None
        sql("begin immediate")
        if not one("select 1 from users where id=? and epoch=? and role in ('doctor','nurse')",
                   session["id"], session["epoch"]):
            abort(403)
        if context() != inputs:
            abort(409)
        if (ml is None or ml["scores"]) and (wasting is None or "probability" in wasting):
            with _research_lock:
                _research_cache[key] = (time.monotonic()+120,ml,wasting)
                _research_cache.move_to_end(key)
                if len(_research_cache)>32:
                    _research_cache.popitem(last=False)
    audit("research factors" if outcome else "research estimates",pid,visit_id or None)
    if outcome:
        score = wasting if wasting else next(iter(ml["scores"]),None)
        if not score or "probability" not in score:
            abort(422)
        return render_template("factors.html",score=score,is_wasting=bool(wasting))
    return render_template("estimates.html",ml=ml,wasting=wasting)


@app.get("/child/<int:pid>")
def profile(pid):
    p = child(pid)
    rows = visits(pid)
    factors = json.loads(p["factors"])
    trend = monitor(rows,p["sex"]) if g.staff else monitor(rows,flags_only=True)
    chart = [
        {k: v[k] for k in ("day", "days", "size", "kg", "bmi", "indicators")}
        for v in rows
    ]
    if not g.staff:
        for point in chart:
            point.pop("indicators")
    projections = []
    if g.staff and trend.get("horizons"):
        last_day = date.fromisoformat(rows[-1]["day"])
        projections = [
            dict(point, day=(last_day + timedelta(days=point["days"])).isoformat())
            for point in trend["horizons"]
        ]
    span = max(45, projections[-1]["days"]) if projections else 45
    reference = (
        reference_curves(p["sex"], max(0, rows[0]["days"] - 45), min(1826, rows[-1]["days"] + span))
        if rows
        else {}
    )
    followups = plans(pid)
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
        plans=followups,
        nurses=list(sql("SELECT id,login FROM users WHERE role='nurse'")) if g.staff else [],
        education=education(factors,months_now(p),rows[-1] if rows else None,followups),
        requests=list(sql("""SELECT cr.*,v.day FROM correction_requests cr JOIN visits v ON cr.visit=v.id
                          WHERE v.child=? ORDER BY cr.id DESC""",pid)) if g.staff else [],
        labels=labels,
        chart=chart,
        projections=projections,
        reference=reference,

        trend=trend,
        options=OPTIONS,
        fields={**fields,**{k:v[0] for k,v in {**NUMBERS,**CHOICES}.items()},
                **{k:k.replace("_"," ") for k in OPTIONS}},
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
                "select kg,oedema from visits where child=? and day<? and replaced=0 and id!=? order by day desc limit 1",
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
                factors=json.loads(p["factors"]),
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
                "update visits set ack=null,reviewer=null where id in (select id from visits where child=? and day>? and replaced=0 order by day limit 2) and ack is not null",
                pid,
                changed,
            )
        if old:
            sql("""UPDATE correction_requests SET resolved=?,reviewer=? WHERE visit=? AND resolved IS NULL""",
                reason,g.user["id"],oldid)
            retire(g.db,pid,"correction",oldid)
        records = visits(pid)
        latest = records[-1]
        if latest["id"]==vid:
            retire(g.db,pid,"monthly")
        recorded = next(x for x in records if x["id"]==vid)
        concern = recorded["warnings"] or monitor(records,flags_only=True).get("flags")
        emit(g.db,pid,"concern" if concern else "changed",vid)
        audit("correct" if old else "assess", pid, vid)
        return redirect(f"/child/{pid}")
    return render_template("visit.html", p=p, v=old or {"premature":json.loads(p["factors"]).get("preterm")=="Yes","new":True})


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
    if kind=="schedule" and field("nurse",False):
        nurse = int(field("nurse"))
        if not one("SELECT id FROM users WHERE id=? AND role='nurse'",nurse):
            abort(400)
        sql("INSERT INTO assignments VALUES(?,?)",item,nurse)
    if kind in ("schedule","complete"):
        emit(g.db,pid,"plan",f"{kind}-{item}")
        if kind=="complete":
            for key in ("upcoming","overdue"):
                retire(g.db,pid,key,item)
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
    emit(g.db,pid,"report",f"{rows[-1]['id']}-{p['version']}","family")
    trend = monitor(rows,p["sex"])
    return send_file(
        report(p, rows, plans(pid), labels, review(json.loads(p["factors"]),p["sex"],rows[-1],trend), trend),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"GA-{pid:05d}.pdf",
    )


register(app,sql,one,child,staff,visits,plans,field,audit)


@app.get("/healthz")
def health():
    db = connect()
    try:
        ok = db.execute("PRAGMA user_version").fetchone()[0]==2
        return {"status":"ok" if ok else "unavailable"},200 if ok else 503
    finally:
        db.close()


@app.get("/sw.js")
def worker():
    return app.send_static_file("sw.js")


if __name__ == "__main__":
    from waitress import serve

    from threading import Thread
    def schedule():
        while True:
            try:
                db = connect()
                try:
                    with db:
                        process(db)
                finally:
                    db.close()
            except sqlite3.Error:
                app.logger.exception("Reminder processing failed")
            time.sleep(3600)

    Thread(target=schedule,daemon=True).start()
    port = int(os.getenv("GROWTH_PORT","5055"))
    print(f"GrowthAid AI   http://127.0.0.1:{port}",flush=True)
    options = dict(trusted_proxy="127.0.0.1",trusted_proxy_headers={"x-forwarded-proto"}) if production else {}
    serve(app,host="127.0.0.1",port=port,clear_untrusted_proxy_headers=True,**options)
