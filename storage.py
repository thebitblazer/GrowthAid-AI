import json
import os
import secrets
import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from werkzeug.security import generate_password_hash

from growth import assess

base = Path(__file__).resolve().parent
mode = os.getenv("GROWTH_MODE","local")
if mode not in ("local","demo","production"):
    raise RuntimeError("Invalid GROWTH_MODE")
production = mode=="production"
folder = Path(os.getenv("GROWTH_HOME", base / "private")).resolve()
if production and (not os.getenv("GROWTH_HOME") or folder.is_relative_to(base)
                   or len(os.getenv("GROWTH_SECRET",""))<48
                   or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*",os.getenv("GROWTH_HOST",""))
                   or os.getenv("GROWTH_HTTPS")!="1"):
    raise RuntimeError("Production requires external storage, secret, explicit host and HTTPS configuration")
if mode=="demo" and folder != base/"private"/"demo":
    raise RuntimeError("Use the isolated demo store")
folder.mkdir(exist_ok=True, parents=True, mode=0o700)


def connect():
    db = sqlite3.connect(folder / "clinic.db", timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA secure_delete=ON")
    return db


def initialize(db):
    if db.execute("pragma user_version").fetchone()[0] > 2:
        raise RuntimeError("Database newer than application")
    db.executescript((base / "schema.sql").read_text(encoding="utf8"))
    if not production and not (folder / "secret").exists():
        with (folder / "secret").open("x") as f:
            f.write(secrets.token_hex(32))


def account(db, login, role, password):
    return db.execute(
        "insert into users(login,role,password) values(?,?,?)",
        (login, role, generate_password_hash(password)),
    ).lastrowid


def seed(db, password):
    doctor = account(db, "doctor", "doctor", password)
    account(db, "nurse", "nurse", password)
    account(db, "admin", "admin", password)
    guardian = account(db, "family", "caregiver", password)
    today = date.today()
    for i, name in enumerate(
        ["Mira Ray", "Eli Snow", "Ava Lake", "Kai Reed", "Leo Hill", "Nora Bell"]
    ):
        dob = today - timedelta(days=490 + i * 100)
        sex = [2, 1, 2, 1, 1, 2][i]
        factors = json.dumps(
            dict(
                mother=25 + i,
                birth=7,
                household=4,
                milk=1,
                smoke=0,
                water="Yes",
                food="Yes",
            )
        )
        child = db.execute(
            "insert into children(name,dob,sex,guardian,history,factors,registered) values(?,?,?,?,?,?,?)",
            (
                name,
                str(dob),
                sex,
                guardian if not i else None,
                "Fictional evaluation record",
                factors,
                str(today - timedelta(days=140 + i)),
            ),
        ).lastrowid
        for j in range(3):
            day = str(today - timedelta(days=120 - 60 * j + i))
            posture = "L" if (date.fromisoformat(day) - dob).days < 731 else "H"
            kg = round(
                9 + i * 0.8 + j * 0.5 - (3 if i == 1 else 0) + (3 if i == 3 else 0), 2
            )
            cm = 74 + i * 3 + j * 2
            result = assess(str(dob), sex, day, kg, cm, posture)
            db.execute(
                "insert into visits(child,day,kg,cm,posture,oedema,premature,note,result,factors,author) values(?,?,?,?,?,0,0,?,?,?,?)",
                (
                    child,
                    day,
                    kg,
                    cm,
                    posture,
                    "Demonstration visit",
                    json.dumps(result),
                    factors,
                    doctor,
                ),
            )
        if i < 3:
            db.execute(
                "insert into followups(child,due,plan,author) values(?,?,?,?)",
                (
                    child,
                    str(today + timedelta(days=7 - 9 * i)),
                    "Return for a growth check.",
                    doctor,
                ),
            )


if __name__ == "__main__":
    import getpass
    import sys

    db = connect()
    initialize(db)
    with db:
        command = sys.argv[1] if len(sys.argv) > 1 else "init"
        if command == "init" and production:
            print("Schema ready. Provision accounts with storage.py user.")
        elif command == "init" and not db.execute("select 1 from users").fetchone():
            if db.execute("select 1 from children").fetchone():
                raise SystemExit("Existing records detected. Provision accounts explicitly.")
            pwd = secrets.token_urlsafe(13)
            seed(db, pwd)
            print("Fictional clinic created. Accounts: doctor, nurse, admin, family")
            print("One shared DEMO password (save it now):", pwd)
        elif command == "init":
            print(
                "Existing accounts preserved. Use storage.py reset LOGIN if necessary."
            )
        elif command == "user":
            login, role = sys.argv[2:4]
            pwd = getpass.getpass("New password (12+ characters): ")
            if len(pwd) < 12:
                raise SystemExit("Too short")
            account(db, login, role, pwd)
        elif command == "reset":
            pwd = getpass.getpass("New password (12+ characters): ")
            if len(pwd) < 12:
                raise SystemExit("Too short")
            if not db.execute(
                "update users set password=?,epoch=epoch+1 where login=?",
                (generate_password_hash(pwd), sys.argv[2]),
            ).rowcount:
                raise SystemExit("Unknown user")
        elif command == "backup":
            path = Path(sys.argv[2])
            path.touch(exist_ok=False)
            dest = sqlite3.connect(path)
            db.backup(dest)
            if dest.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or dest.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Backup verification failed")
            dest.close()
            print("Verified SQLite backup.")
        elif command == "purge":
            pid = int(sys.argv[2])
            if (
                input(f"Type DELETE {pid} to permanently erase this record: ")
                == f"DELETE {pid}"
            ):
                db.execute("delete from children where id=?", (pid,))
                db.execute(
                    "insert into audit(action,child) values('operator purge',?)", (pid,)
                )
