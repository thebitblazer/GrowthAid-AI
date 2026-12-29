"""Browser test. Use a fresh, isolated demo database, server on loopback."""

import os
from datetime import date, timedelta

from playwright.sync_api import sync_playwright


def day(n):
    return str(date.today() - timedelta(days=n))


base = "http://127.0.0.1:" + str(int(os.getenv("SMOKE_PORT","5055"))) + "/"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH") or None)
    page = browser.new_page(viewport={"width": 1250, "height": 940})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(25000)

    def fill(name, value):
        page.locator("[name=" + name + "]").first.fill(value)

    def click(t):
        page.get_by_text(t, exact=True).first.click()

    page.goto(base)
    fill("login", "doctor")
    fill("password", os.environ["DEMO_PASSWORD"])
    page.locator("form button").click()
    page.wait_for_url(base)
    page.screenshot(path="dashboard.png")
    page.locator('a[href="/new"]').click()
    fill("name", "Sky Example")
    fill("dob", day(500))
    for k, v in [
        ("sex", "2"),
        ("guardian", "4"),
        ("water", "Yes"),
        ("milk", "Yes"),
        ("smoke", "No"),
        ("food", "No"),
    ]:
        page.locator("[name=" + k + "]").select_option(v)
    for k, v in [("birth_grams", "3200"), ("mother", "30"), ("members", "4")]:
        fill(k, v)
    page.check('[name=authorized]')
    page.check('[name=ml_consent]')
    from survey_model import OPTIONS
    for k,choices in OPTIONS.items():
        page.select_option(f'[name={k}]',choices[0])
    click("Save record")
    for days, kg, cm in [(30, "9.2", "78"), (0, "8.1", "79")]:
        page.locator('a[href$="/visit"]').click()
        fill("day", day(days))
        fill("kg", kg)
        fill("cm", cm)
        fill("note", "Fictional note")
        page.locator("[name=posture]").select_option("L")
        page.locator("[name=oedema]").select_option("no")
        click("Review screening →")
        page.wait_for_selector("text=Weight for length")
        click("Save assessment")
        page.wait_for_selector("#chart circle")
    assert page.locator("#chart circle").count() == 2
    page.locator("#metric").select_option("WAZ-z")
    page.locator("summary").filter(has_text="Schedule follow-up").click()
    fill("due", day(-7))
    fill("plan", "Repeat measurement")
    click("Schedule")
    page.wait_for_selector("text=Repeat measurement")
    page.screenshot(path="record.png", full_page=True)
    with page.expect_download() as download:
        click("PDF report ↓")
    download.value.save_as("sample.pdf")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth<=390")
    assert page.locator(".scoregrid article").count()==0
    page.locator("details.survey > summary").click()
    page.locator("#wasting-card").wait_for()
    assert page.locator(".scoregrid article").count()==3
    assert page.evaluate("document.documentElement.scrollWidth<=390")
    page.screenshot(path="phone.png")
    page.click('a[href="/community"]')
    page.select_option('[name=b]',"45")
    click("Compare districts")
    page.wait_for_selector(".district progress")
    assert page.evaluate("document.documentElement.scrollWidth<=390")
    assert not errors, errors
    print("Browser flow passed", page.url)
    browser.close()
