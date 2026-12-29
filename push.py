"""Optional opt-in, generic Web Push. Sender runs separately from the web app."""
import json
import os
import re
from urllib.parse import urlsplit

from storage import connect, production

HOSTS = {"fcm.googleapis.com","updates.push.services.mozilla.com","web.push.apple.com"}


def public_key():
    if production and all(os.environ.get("GROWTH_VAPID_"+key) for key in ("PUBLIC","PRIVATE","CONTACT")):
        return os.environ["GROWTH_VAPID_PUBLIC"]
    return ""


def validate(value):
    try:
        endpoint = value["endpoint"]
        parts = urlsplit(endpoint)
        keys = value["keys"]
        if (parts.scheme=="https" and parts.netloc in HOSTS and parts.path.startswith("/")
                and len(endpoint)<=2048 and not parts.fragment and endpoint.isascii()
                and re.fullmatch(r"[A-Za-z0-9_-]{87}=?",keys["p256dh"])
                and re.fullmatch(r"[A-Za-z0-9_-]{22}={0,2}",keys["auth"])):
            return {"endpoint":endpoint,"keys":{k:keys[k] for k in ("auth","p256dh")}}
    except (TypeError,KeyError,AttributeError,ValueError):
        pass
    raise ValueError("Check the browser subscription.")


def deliver(db,sender):
    rows = list(db.execute("""SELECT s.*,max(n.id) AS newest FROM subscriptions s
        JOIN preferences p ON s.recipient=p.recipient AND p.browser=1
        JOIN notifications n ON s.recipient=n.recipient AND n.seen IS NULL AND n.id>s.cursor
        JOIN users u ON u.id=s.recipient JOIN children c ON c.id=n.child
        WHERE u.role IN ('doctor','nurse') OR c.guardian=s.recipient GROUP BY s.endpoint"""))
    for row in rows:
        subscription = validate(json.loads(row["payload"]))
        with db:
            if not db.execute("""UPDATE subscriptions SET cursor=? WHERE endpoint=? AND cursor=?
                AND recipient=?""",(row["newest"],row["endpoint"],row["cursor"],row["recipient"])).rowcount:
                continue
        try:
            sender(subscription)
        except Exception as error:
            status = getattr(getattr(error,"response",None),"status_code",None)
            with db:
                if status in (404,410):
                    db.execute("DELETE FROM subscriptions WHERE endpoint=?",(row["endpoint"],))
                else:
                    db.execute("UPDATE subscriptions SET cursor=? WHERE endpoint=? AND cursor=?",
                               (row["cursor"],row["endpoint"],row["newest"]))
            print("Push failed. Inbox retained.")


if __name__=="__main__":
    if not public_key():
        raise SystemExit("Web Push is disabled")
    from pywebpush import webpush

    def send(sub):
        webpush(subscription_info=sub,data="New inbox item",ttl=300,timeout=8,
                vapid_private_key=os.environ["GROWTH_VAPID_PRIVATE"],
                vapid_claims={"sub":os.environ["GROWTH_VAPID_CONTACT"]})

    db = connect()
    deliver(db,send)
    db.close()
