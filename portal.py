"""Caregiver identity, family exports and care-team inbox."""
import hashlib
import json
import re
import secrets
import time
from flask import abort, g, redirect, render_template, request, send_file, session
from storage import account
from notifications import process, TITLES, emit
from report import family_report
from push import public_key, validate
from care import education


def months_now(p):
    from datetime import date
    b,d = date.fromisoformat(p["dob"]),date.fromisoformat(g.today)
    return (d.year-b.year)*12+d.month-b.month-(d.day<b.day)


def register(app,sql,one,child,staff,visits,plans,field,audit):
    @app.post("/child/<int:pid>/invite")
    def invite(pid):
        staff()
        p = child(pid)
        if p["guardian"] or field("verified")!="yes":
            abort(409)
        code = secrets.token_urlsafe(24)
        sql("INSERT OR REPLACE INTO invitations VALUES(?,?,?,?)",
            hashlib.sha256(code.encode()).hexdigest(),pid,g.user["id"],int(time.time())+86400)
        audit("caregiver invitation issued",pid)
        return render_template("activate.html",code=code,p=p)

    @app.route("/activate",methods=["GET","POST"])
    def activate():
        if g.user:
            abort(403)
        if request.method=="GET":
            return render_template("activate.html")
        login = field("login",maxlen=60)
        password = request.form.get("password","")
        if not re.fullmatch(r"[A-Za-z0-9._-]{3,60}",login) or not 12<=len(password)<=128:
            raise ValueError("Use 3–60 letters, digits, dots, hyphens or underscores and a 12–128 character password.")
        if field("agree")!="yes":
            abort(400)
        digest = hashlib.sha256(field("code",maxlen=100).encode()).hexdigest()
        invitation = one("SELECT * FROM invitations WHERE digest=? AND expires>?",digest,int(time.time()))
        if not invitation or one("SELECT 1 FROM users WHERE lower(login)=lower(?)",login):
            raise ValueError("Check your invitation and choose an unused username.")
        pid = invitation["child"]
        uid = account(g.db,login,"caregiver",password)
        if not sql("UPDATE children SET guardian=?,version=version+1 WHERE id=? AND guardian IS NULL",uid,pid).rowcount:
            abort(409)
        sql("DELETE FROM invitations WHERE child=?",pid)
        sql("INSERT INTO audit(actor,action,child) VALUES(?,?,?)",uid,"accepted caregiver invitation",pid)
        session.clear()
        return redirect("/login")

    @app.post("/child/<int:pid>/consent")
    def consent(pid):
        if g.role!="caregiver":
            abort(403)
        p = child(pid)
        kind = field("choice")
        if kind not in ("withdraw","unlink"):
            abort(400)
        f = json.loads(p["factors"])
        f["ml_consent"] = False
        sql("UPDATE children SET factors=?,guardian=?,version=version+1 WHERE id=?",
            json.dumps(f),None if kind=="unlink" else g.user["id"],pid)
        if kind=="unlink":
            sql("DELETE FROM notifications WHERE child=? AND recipient=?",pid,g.user["id"])
        audit("caregiver "+kind,pid)
        return redirect("/" if kind=="unlink" else f"/child/{pid}")

    @app.get("/child/<int:pid>/summary")
    def summary(pid):
        if g.role!="caregiver":
            abort(403)
        p = child(pid)
        rows,follow = visits(pid),plans(pid)
        if not rows:
            abort(404)
        audit("family summary",pid)
        guidance = education(json.loads(p["factors"]),months_now(p),rows[-1],follow)
        return send_file(family_report(p,rows,follow,guidance),mimetype="application/pdf",
                         as_attachment=True,download_name=f"Growth-summary-{pid}.pdf")

    @app.post("/child/<int:pid>/request")
    def correction_request(pid):
        staff()
        child(pid)
        item = int(field("item"))
        if not one("SELECT 1 FROM visits WHERE child=? AND id=? AND replaced=0",pid,item):
            abort(404)
        reason = field("reason")
        sql("INSERT INTO correction_requests(visit,requester,reason) VALUES(?,?,?)",item,g.user["id"],reason)
        emit(g.db,pid,"correction",item,"doctor")
        audit("requested correction",pid,item)
        return redirect(f"/child/{pid}")

    @app.post("/child/<int:pid>/dismiss")
    def dismiss(pid):
        if g.role!="doctor":
            abort(403)
        child(pid)
        item = int(field("item"))
        if not sql("""UPDATE correction_requests SET resolved=?,reviewer=? WHERE id=?
            AND resolved IS NULL AND visit IN (SELECT id FROM visits WHERE child=?)""",
            field("reason"),g.user["id"],item,pid).rowcount:
            abort(409)
        emit(g.db,pid,"resolved",item,"staff")
        audit("closed correction request",pid,item)
        return redirect(f"/child/{pid}")

    def allowed():
        if not g.staff and g.role!="caregiver":
            abort(403)

    @app.post("/inbox/device")
    def device():
        allowed()
        if not public_key() or not g.browser:
            abort(403)
        sub = validate(json.loads(field("subscription",maxlen=4096)))
        sql("""INSERT OR REPLACE INTO subscriptions(endpoint,recipient,payload,cursor)
            VALUES(?,?,?,(SELECT coalesce(max(id),0) FROM notifications))""",
            sub["endpoint"],g.user["id"],json.dumps(sub))
        audit("registered device")
        return "",204

    @app.get("/inbox/count")
    def count():
        allowed()
        return {"unread":g.unread,"browser":bool(g.browser)}

    @app.route("/inbox",methods=["GET","POST"])
    def inbox():
        allowed()
        uid = g.user["id"]
        if request.method=="POST":
            kind = field("action")
            if kind=="preferences":
                if "browser" not in request.form:
                    sql("DELETE FROM subscriptions WHERE recipient=?",uid)
                sql("INSERT OR REPLACE INTO preferences VALUES(?,?,?,?)",uid,
                    int("reminders" in request.form),int("updates" in request.form),int("browser" in request.form))
            elif kind=="all":
                sql("UPDATE notifications SET seen=CURRENT_TIMESTAMP WHERE recipient=? AND seen IS NULL",uid)
            elif kind=="read":
                if not sql("UPDATE notifications SET seen=CURRENT_TIMESTAMP WHERE recipient=? AND id=?",uid,int(field("item"))).rowcount:
                    abort(404)
            else:
                abort(400)
            audit("inbox "+kind)
            return redirect("/inbox")
        process(g.db)
        g.unread = one("SELECT count(*) FROM notifications WHERE recipient=? AND seen IS NULL",uid)[0]
        prefs = one("SELECT * FROM preferences WHERE recipient=?",uid) or dict(reminders=1,updates=1,browser=0)
        items = list(sql("""SELECT n.*,c.name FROM notifications n JOIN children c ON n.child=c.id
            WHERE n.recipient=? AND (? OR c.guardian=?) ORDER BY n.seen IS NULL DESC,n.id DESC LIMIT 100""",
            uid,int(g.staff),uid))
        audit("view inbox")
        return render_template("inbox.html",prefs=prefs,items=items,titles=TITLES,pushkey=public_key())
