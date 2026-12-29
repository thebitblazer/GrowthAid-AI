"""Run only as a script. Creates a disposable synthetic server on an ephemeral loopback port."""
from datetime import date,timedelta
import os
from pathlib import Path
import secrets
import tempfile
import threading


def day(n):
    return str(date.today()-timedelta(days=n))


def walkthrough(browser,base,width,folder,password):
    context = browser.new_context(viewport={"width":width,"height":900})
    page = context.new_page()
    page.set_default_timeout(25000)
    errors = []
    page.on("pageerror",lambda exc:errors.append(str(exc)))
    page.on("response",lambda r:errors.append(r.status) if r.status>=500 else None)

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),page.url

    def click(text):
        page.get_by_text(text,exact=True).first.click()

    def fill(name,text):
        page.locator(f'[name="{name}"]').first.fill(str(text))

    def login(role):
        page.goto(base+"/login")
        fill("login",role)
        fill("password",password)
        click("Sign in →")
        page.wait_for_url(base+"/")
        fit()

    def logout():
        click("Sign out")
        page.wait_for_url(base+"/login")

    login("nurse")
    click("＋ Register child")
    name=f"Fictional Example {width}"
    fill("name",name)
    fill("dob",day(480))
    page.select_option('[name="sex"]',"2")
    page.select_option('[name="guardian"]',"4")
    page.check('[name="authorized"]')
    page.select_option('[name="diarrhoea"]',"Yes")
    fill("maternal_cm","155")
    fill("maternal_years","26")
    fill("members","4")
    fill("birth_rank","1")
    page.select_option('[name="Mother_Education"]',"Secondary")
    page.select_option('[name="Residence"]',"Rural")
    for key, value in {"Mother_Age":"25-29", "Birth_Order":"First", "Wealth_Index":"Middle",
                       "Drinking_Water":"Improved", "Toilet_Facility":"Improved",
                       "Electricity":"Yes", "Floor_Material":"Improved"}.items():
        page.select_option(f'[name="{key}"]', value)
    page.check('[name="ml_consent"]')
    fit()
    click("Save record")
    page.wait_for_url("**/child/*")
    url=page.url
    for n,w,h in [(120,9,74),(90,9.3,75),(60,9.5,76),(30,9.6,77),(0,9.2,78)]:
        click("＋ Assessment")
        fill("day",day(n))
        fill("kg",w)
        fill("cm",h)
        fill("note","Internal review only")
        page.select_option('[name="posture"]',"L")
        page.select_option('[name="oedema"]',"no")
        fit()
        click("Review screening →")
        click("Save assessment")
        page.wait_for_url(url)
        expected = max(0, (120-n)//30-1)
        assert page.locator(".projection-point").count()==expected
        assert page.locator(".history-end").count()==int(expected>0)
        assert page.locator("#projection-panel").is_visible()==bool(expected)
    if (Path(__file__).resolve().parent/"private/phase4/wasting/XGBoost.joblib").is_file():
        assert not page.locator("#wasting-card").count()
        page.locator("details.survey > summary").click()
        page.locator("#wasting-card progress").wait_for()
        card = page.locator("#wasting-card")
        if (Path(__file__).resolve().parent/"models/bdhs.joblib").is_file():
            assert page.locator(".scoregrid article progress").count()==3
        assert "Tree SHAP" in card.inner_text()
        assert "calibrated log odds" not in card.inner_text()
        card.locator("summary").click()
        card.get_by_text("calibrated log odds",exact=False).wait_for()
        for details in page.locator(".scoregrid details:not([data-outcome=Wasting])").all():
            details.locator("summary").click()
            details.get_by_text("percentage points vs",exact=False).wait_for()
        assert "Test ROC-AUC 0.6021" in card.inner_text()
        assert 0 <= float(card.locator("progress").get_attribute("value")) <= 100
        fit()
    page.locator("#projection-panel").get_by_text("+90 days",exact=True).wait_for()
    for key,unit in (("kg","kg"),("size","cm"),("bmi",None),("WAZ-z",None),("kg","kg")):
        page.select_option("#metric",key)
        assert page.locator(".projection-point").count()==(3 if unit else 0)
        assert page.locator("#projection-panel").is_visible()==bool(unit)
        assert page.locator("#chart polyline:not(.projection-line)").count()==3
        assert page.locator("#chart").evaluate("c=>c.scrollWidth<=c.clientWidth+1")
        if unit:
            assert page.locator(".projection-line").evaluate("""line=>{
                const point=line.points[0], last=document.querySelector('#chart circle:last-of-type');
                return point.x===last.cx.baseVal.value && point.y===last.cy.baseVal.value;
            }""")
            for i,n in enumerate((30,60,90)):
                card=page.locator(".projection-dates>div").nth(i)
                assert card.locator("time").inner_text()==day(-n)
                value=card.locator("b:visible").inner_text()
                assert value.endswith(" "+unit)
                page.locator(".projection-point").nth(i).hover()
                assert value in page.locator("#readout").inner_text()
                assert day(-n) in page.locator("#readout").inner_text()
            fit()
    assert page.locator("#chart circle").count()==5
    fit()
    click("Request correction")
    fill("reason","Confirm the last reading")
    click("Send for doctor review")
    logout()
    login("doctor")
    page.goto(url)
    click("Correct measurement")
    fill("reason","Scale rechecked")
    fill("kg",9.1)
    click("Review screening →")
    click("Save assessment")
    page.wait_for_url(url)
    assert "Superseded" in page.locator("body").inner_text()
    page.locator("summary").filter(has_text="Schedule follow-up").click()
    fill("due",day(-3))
    fill("plan","Bring your growth card")
    page.select_option('[name=nurse]',"2")
    click("Schedule")
    page.get_by_text("Bring your growth card").first.wait_for()
    with page.expect_download() as download:
        click("PDF report ↓")
    assert download.value.path().read_bytes().startswith(b"%PDF")
    page.goto(base+"/analytics")
    fit()
    page.goto(base+"/community?scope=state")
    fit()
    assert page.locator(".district progress").count()>=12
    logout()
    login("family")
    assert "78.0 cm" in page.locator(".readings").first.inner_text()
    assert name in page.locator("body").inner_text()
    page.goto(url)
    fit()
    assert page.locator(".projection-point").count()==0
    assert "Internal review only" not in page.content()
    assert "Bring your growth card" in page.content()
    assert page.locator("#chart circle").count()==5
    page.screenshot(path=folder/f"family-{width}.png")
    with page.expect_download() as download:
        click("Family PDF ↓")
    assert download.value.path().read_bytes().startswith(b"%PDF")
    assert page.goto(base+"/child/2").status==404
    assert page.goto(url+"/visit").status==403
    page.goto(base+"/inbox")
    fit()
    assert name in page.locator("body").inner_text()
    assert "within seven days" in page.content()
    click("Mark all read")
    page.wait_for_url(base+"/inbox")
    assert page.locator("#unread").inner_text()=="0"
    logout()
    login("nurse")
    click("Assigned to me")
    assert name in page.locator("body").inner_text()
    page.goto(url)
    fill("note","Completed by nurse")
    click("Complete")
    page.get_by_text("Completed by nurse").first.wait_for()
    page.goto(base+"/")
    fit()
    page.screenshot(path=folder/f"dashboard-{width}.png")
    page.evaluate("navigator.serviceWorker.ready")
    page.wait_for_function("navigator.serviceWorker.controller !== null")
    paths=page.evaluate("""async()=>{
        const names=await caches.keys();
        const requests=await Promise.all(names.map(async name=>(await caches.open(name)).keys()));
        return requests.flat().map(r=>new URL(r.url).pathname);
    }""")
    assert set(paths)=={"/static/"+x for x in ["style.css","ui.js","offline.html","icon-192.png","icon-512.png"]},paths
    context.set_offline(True)
    page.goto(url)
    assert "Connection needed" in page.content() and name not in page.content()
    context.set_offline(False)
    assert not errors,errors
    context.close()
    print(f"Workflow passed at {width}px",flush=True)


def main():
    root = Path(__file__).resolve().parent
    tmp = root/"private"/"tmp"
    tmp.mkdir(parents=True,exist_ok=True)
    if (root/"private/browser").is_dir():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH",str(root/"private/browser"))
    os.environ["GROWTH_MODE"]="local"
    os.environ["GROWTH_HOME"]=tempfile.mkdtemp(dir=tmp)
    from app import app
    from storage import connect,seed
    from werkzeug.serving import make_server
    from playwright.sync_api import sync_playwright
    password=secrets.token_urlsafe(20)
    with connect() as db:
        seed(db,password)
    db.close()
    server=make_server("127.0.0.1",0,app)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("CHROME_PATH") or None)
            for width in [1366,390,768]:
                walkthrough(browser,"http://127.0.0.1:"+str(server.server_port),width,Path(os.environ["GROWTH_HOME"]),password)
            browser.close()
    finally:
        server.shutdown()


if __name__=="__main__":
    main()
