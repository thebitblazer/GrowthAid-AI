"""Initialize a dedicated synthetic demonstration store, once. No clinic import before isolation."""
import json
import os
from datetime import date,timedelta
from pathlib import Path
import secrets

ROOT = Path(__file__).resolve().parent


def main():
    if os.getenv("GROWTH_MODE")=="production":
        raise SystemExit("Demo cannot run in production mode.")
    target = ROOT/"private"/"demo"
    if target.resolve()!=target or (target/"clinic.db").is_symlink():
        raise SystemExit("Demo path must be a local directory.")
    os.environ.update(GROWTH_HOME=str(target),GROWTH_MODE="demo")
    os.environ.pop("GROWTH_SECRET",None)
    from storage import account,connect,initialize
    from growth import assess,tables,value
    from notifications import process,emit
    credentials = target/"credentials.txt"
    path = target/"clinic.db"
    if path.exists():
        if not credentials.is_file():
            raise SystemExit("Existing demo store has no credential sheet. Use storage.py reset in its own GROWTH_HOME.")
        print("Demo preserved. Credentials in private/demo/credentials.txt")
        return
    db = connect()
    initialize(db)
    today = date.today()
    labels = set()
    with db, credentials.open("x",encoding="utf8") as sheet:
        users = {}
        for login in ("doctor","nurse","admin","caregiver"):
            pwd = secrets.token_urlsafe(18)
            users[login] = account(db,login,login,pwd)
            print(login,pwd,file=sheet)
        names = ["Anya","Kiran","Meera","Ravi","Neha","Dev","Sara","Kabir","Ria","Aman",
                 "Noor","Isha","Veer","Asha","Tara","Arun","Maya","Jai","Leela","Uma","Zoya","Adi"]
        for i,name in enumerate(names):
            days = 480+i*4
            dob = today-timedelta(days=days)
            sex = 2-i%2
            info = dict(food="No" if i%4==1 else "Yes",diet="Yes",water="Yes",milk=1,
                        preterm="No",Birth_Order="First",Mother_Age="25-29",Mother_Education="Secondary",
                        Wealth_Index="Middle",Residence="Rural",Drinking_Water="Improved",
                        Toilet_Facility="Improved",Electricity="Yes",Floor_Material="Improved",
                        ml_consent=i==0)
            factors = json.dumps(info)
            pid = db.execute("""INSERT INTO children(name,dob,sex,guardian,history,factors,registered)
                VALUES(?,?,?,?,?,?,?)""",(name+" Demo",str(dob),sex,users["caregiver"] if i in (0,5) else None,
                "Fictional teaching record",factors,str(today-timedelta(days=150)))).lastrowid
            if i==6:
                continue
            for j in range(5):
                age = days-30*(4-j)-(32 if i==5 else 0)
                day = str(dob+timedelta(days=age))
                cm = round(value(tables["len"][sex,age],-2.55 if i%8==1 else -1.7 if i%8==3 else 0),1)
                z = {2:-2.6,3:-1.85,4:2.6,5:1-j*.5,7:3.1}.get(i%8,0)
                kg = round(value(tables["wfl"][sex,cm],z),2)
                result = assess(str(dob),sex,day,kg,cm,"L")
                labels.update(v["label"] for v in result["indicators"].values())
                vid = db.execute("""INSERT INTO visits(child,day,kg,cm,posture,oedema,premature,note,result,factors,author)
                    VALUES(?,?,?,?,'L',0,0,?,?,?,?)""",(pid,day,kg,cm,"Simulated clinic visit",
                    json.dumps(result),factors,users["nurse"])).lastrowid
            if result["warnings"] or i==5:
                emit(db,pid,"concern",vid)
            due = today+timedelta(days=3 if i==0 else -i)
            db.execute("""INSERT INTO followups(child,due,plan,completed,author) VALUES(?,?,?,?,?)""",
                       (pid,str(due),"Bring your growth card for a repeat check.",
                        str(today) if i>=12 else None,users["doctor"]))
        process(db)
    assert {'stunting','wasting','underweight','Overweight','Obesity','Within screening limits'} <= labels
    db.close()
    print("Fictional screening examples:",sorted(labels))
    print("Credentials saved locally in private/demo/credentials.txt")


if __name__=="__main__":
    main()
