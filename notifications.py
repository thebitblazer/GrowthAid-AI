"""Persistent local inbox. No patient details in transport or event keys."""
from datetime import date, timedelta
from storage import connect, initialize

TITLES = {
    "monthly": "Monthly growth check due",
    "upcoming": "Follow-up within seven days",
    "overdue": "Follow-up overdue",
    "changed": "Growth assessment updated",
    "concern": "Growth concern recorded — review with the care team",
    "report": "A new family summary is available",
    "plan": "Follow-up plan updated",
    "correction": "Measurement correction requested",
    "resolved": "Correction request reviewed",
}
REMINDERS = {"monthly","upcoming","overdue"}


def emit(db, child, kind, event, audience="both"):
    column = "reminders" if kind in REMINDERS else "updates"
    db.execute(f"""INSERT OR IGNORE INTO notifications(recipient,child,kind,event)
        SELECT u.id,c.id,?,? FROM children c JOIN users u
        ON ((u.role IN ('doctor','nurse') AND ? IN ('both','staff',u.role))
         OR (u.role='caregiver' AND u.id=c.guardian AND ? IN ('both','family')))
        LEFT JOIN preferences p ON p.recipient=u.id
        WHERE c.id=? AND coalesce(p.{column},1)=1""",
        (kind,str(event),audience,audience,child))


def process(db, today=None):
    """Safe to run repeatedly. One reminder per 30-day period or plan stage."""
    today = today or date.today()
    before = db.total_changes
    for r in db.execute("""SELECT c.id,c.dob,coalesce(max(v.day),c.registered) AS last
        FROM children c LEFT JOIN visits v ON c.id=v.child AND v.replaced=0 GROUP BY c.id"""):
        elapsed = (today-date.fromisoformat(r["last"])).days
        born = date.fromisoformat(r["dob"])
        if elapsed>=30 and (today.year-born.year,today.month,today.day)<(5,born.month,born.day):
            emit(db,r["id"],"monthly",f"{r['last']}/{elapsed//30}")
    for r in db.execute("SELECT id,child,due FROM followups WHERE completed IS NULL AND due<=?",
                        (str(today+timedelta(days=7)),)):
        kind = "overdue" if r["due"]<str(today) else "upcoming"
        if kind=="overdue":
            retire(db,r["child"],"upcoming",r["id"])
        emit(db,r["child"],kind,r["id"])
    return db.total_changes-before


def retire(db,pid,kind,event=None):
    db.execute("""UPDATE notifications SET seen=CURRENT_TIMESTAMP WHERE child=? AND kind=?
        AND seen IS NULL AND (? IS NULL OR event=?)""",(pid,kind,event,str(event)))


if __name__=="__main__":
    db = connect()
    with db:
        initialize(db)
        print("Inbox changes",process(db))
    db.close()
