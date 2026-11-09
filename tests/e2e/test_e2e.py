"""End-to-end: assistant and doctor working the same day, in English and in Bangla."""
import os
import re

import pytest
from playwright.sync_api import Page, expect

BASE = os.environ.get("BASE_URL", "http://app:8000")
PW = "password-123"


@pytest.fixture(scope="session", autouse=True)
def accounts(playwright):
    r = playwright.request.new_context(base_url=BASE)
    assert r.post("/api/login", data={"username": "admin", "password": "e2e-admin-pass"}).ok
    for u, role, name in (("desk", "assistant", "Nusrat Jahan"), ("doctor", "doctor", "Dr. Test Doctor")):
        r.post("/api/admin/users", data={"username": u, "password": PW, "role": role, "display_name": name,
                                          "qualification": "MBBS"})
    r.put("/api/admin/settings", data={"vhp_name": "Kakara", "patient_code_prefix": "KKR",
                                        "doctor_name": "Dr. Test Doctor", "doctor_qualification": "MBBS"})
    r.dispose()


def open_as(browser, user, lang):
    ctx = browser.new_context(base_url=BASE, viewport={"width": 1280, "height": 900})
    ctx.add_init_script(f"try{{localStorage.setItem('pdms-lang','{lang}')}}catch(e){{}}")
    page = ctx.new_page()
    page.goto("/")
    page.fill("#l-user", user)
    page.fill("#l-pass", PW)
    page.click("#loginForm button[type=submit]")
    expect(page.locator("#app")).to_be_visible()
    return page


def queue_row(page: Page, name: str):
    return page.locator("#deskQueue li.qrow", has_text=name)


@pytest.mark.parametrize("lang,phone,name", [("en", "01900000101", "Alpha Newpatient"),
                                             ("bn", "01900000202", "Beta Newpatient")])
def test_full_day(browser, lang, phone, name):
    desk = open_as(browser, "desk", lang)
    assert desk.evaluate("document.documentElement.lang") == lang
    # 1. new patient by phone -> registration
    desk.fill("#phoneIn", phone)
    desk.press("#phoneIn", "Enter")
    expect(desk.locator("#checkinForm")).to_be_visible()
    desk.fill("#f-name", name)
    desk.fill("#f-age", "33")
    desk.fill("#f-complaint", "Fever for two days")
    desk.fill("#f-bp", "120/80")
    desk.fill("#f-muac", "12.5")
    desk.locator("#checkinForm").screenshot(path=f"/out/desk-form-{lang}.png")
    desk.click("#checkinForm button[type=submit]")
    expect(queue_row(desk, name)).to_be_visible()
    # 1b. family member on the same phone: the number lists who is registered, then add a new patient
    child = "Child " + name.split()[0]
    desk.fill("#phoneIn", phone)
    desk.press("#phoneIn", "Enter")
    expect(desk.locator("#plist li")).to_have_count(1)
    expect(desk.locator("#plist li")).to_contain_text(name)
    desk.click('[data-act="newOnPhone"]')
    expect(desk.locator("#f-name")).to_have_value("")
    expect(desk.locator("#f-phone")).to_have_value(phone)
    desk.fill("#f-name", child)
    desk.fill("#f-age", "6")
    desk.fill("#f-guardian", "Mother: " + name)
    desk.fill("#f-complaint", "Cough")
    desk.click("#checkinForm button[type=submit]")
    expect(queue_row(desk, child)).to_be_visible()
    desk.fill("#phoneIn", phone)
    desk.press("#phoneIn", "Enter")
    expect(desk.locator("#plist li")).to_have_count(2)
    desk.locator("#plist li", has_text=child).click()                      # picking one opens that record
    expect(desk.locator(".note.warn")).to_contain_text(child)              # already in today's queue
    vid_child = queue_row(desk, child).locator('[data-act="editVisit"]').get_attribute("data-id")
    assert desk.request.get(f"/api/visits/{vid_child}").json()["patient"]["guardian"] == "Mother: " + name
    # 1c. no phone: search the name, register without a number
    nophone = "Nophone " + name.split()[0]
    desk.fill("#phoneIn", nophone)
    desk.press("#phoneIn", "Enter")
    desk.click('[data-act="newNoPhone"]')
    expect(desk.locator("#f-name")).to_have_value(nophone)
    expect(desk.locator("#f-phone")).to_have_value("")
    desk.fill("#f-age", "70")
    desk.fill("#f-complaint", "Knee pain")
    desk.click("#checkinForm button[type=submit]")
    expect(queue_row(desk, nophone)).to_be_visible()
    # 2. returning patient by partial name -> pick from list -> same check-in form
    seed = "Testa Seedwala"
    if not queue_row(desk, seed).count():
        desk.fill("#phoneIn", "seedwa")
        desk.press("#phoneIn", "Enter")
        expect(desk.locator("#plist li")).to_have_count(1)
        desk.click("#plist li")
        expect(desk.locator("#f-name")).to_have_value(seed)
        desk.fill("#f-complaint", "Follow-up")
        desk.click("#checkinForm button[type=submit]")
        expect(queue_row(desk, seed)).to_be_visible()

    # doctor opens the consultation screen before the desk forwards: polling must bring the patient in
    doc = open_as(browser, "doctor", lang)
    for n in (name, seed):
        row = queue_row(desk, n)
        if row.locator('[data-act="forward"]').count():
            row.locator('[data-act="forward"]').click()
            expect(row.locator(".chip.with_doctor")).to_be_visible()
    # 3. no desk edit once forwarded
    expect(queue_row(desk, name).locator('[data-act="editVisit"]')).to_have_count(0)
    expect(doc.locator("#docQueue li", has_text=name)).to_be_visible(timeout=15000)   # 10 s poll

    # 4. doctor: medicine autocomplete + suggestion, continue previous meds, send
    for patient in (seed, name):
        row = doc.locator("#docQueue li", has_text=patient)
        if not row.count():
            continue
        row.click()
        expect(doc.locator("#rx-diag")).to_be_visible()
        if patient == name:
            expect(doc.locator(".vitals")).to_contain_text("12.5")                       # MUAC from the desk
        if patient == name:
            inp = doc.locator('#medsBody input[data-mf="name"]').first
            inp.fill("napa")
            expect(doc.locator(".ac div").first).to_be_visible()
            expect(doc.locator(".ac div").first).to_contain_text("Napa")
            inp.press("Enter")
            expect(inp).to_have_value(re.compile(r"^Tab\. Napa"))
            expect(doc.locator('#medsBody input[data-mf="dose"]').first).not_to_have_value("")
            expect(doc.locator("#medsBody .sugg").first).to_be_visible()                 # suggestion tag
            expect(doc.locator("#medsBody .info-btn").first).to_be_visible()
            doc.locator("#medsBody .info-btn").first.click()
            expect(doc.locator("#drawer")).to_be_visible()
            doc.click("#drawerClose")
            doc.locator('#medsBody select[data-mf="days"]').first.select_option("5")
            expect(doc.locator("#medsBody .sugg")).to_have_count(0)                      # tag goes on change
        else:
            doc.click('[data-act="prevMeds"]')
            expect(doc.locator('#medsBody input[data-mf="name"]').first).to_have_value("Tab. Seedmed")
        doc.fill("#rx-diag", "Viral fever" if patient == name else "Follow-up, stable")
        doc.click('#docBody [data-act="complete"]')
        expect(doc.locator("#docQueue .qsep")).to_be_visible()

    # 5. desk: print preview, mark printed
    desk.reload()
    expect(desk.locator("#app")).to_be_visible()
    row = queue_row(desk, name)
    row.locator('[data-act="pad"]').click()
    expect(desk.locator("#overlay")).to_be_visible()
    expect(desk.locator("#pad")).to_contain_text("Viral fever")
    expect(desk.locator("#pad")).to_contain_text("Tab. Napa")
    expect(desk.locator("#pad")).to_contain_text("৫ দিন")                                    # Bangla Rx line
    expect(desk.locator("#pad")).to_contain_text("Dr. Test Doctor")
    expect(desk.locator("#pad")).to_contain_text("MUAC")
    expect(desk.locator("#pad")).to_contain_text("12.5 cm")
    expect(desk.locator('#padActions [data-act="print"]')).to_be_visible()
    desk.pdf(path=f"/out/prescription-{lang}.pdf", format="A4", prefer_css_page_size=True)  # print CSS, A4
    assert desk.evaluate("document.title").startswith("Kakara")
    desk.click('#padActions [data-act="printed"]')
    expect(row.locator(".chip.printed")).to_be_visible()
    expect(row.locator('[data-act="editVisit"]')).to_have_count(0)
    # printed visit refuses edits on the API too
    vid = row.locator('[data-act="pad"]').get_attribute("data-id")
    r = desk.request.put(f"/api/visits/{vid}/desk", data={"name": name, "age": 33, "sex": "F", "complaint": "x"})
    assert r.status == 409
    r = doc.request.put(f"/api/visits/{vid}/rx", data={"diagnosis": "changed", "send": True})
    assert r.status == 409

    # 6. both roles find it in Records; doctor cannot edit a printed prescription
    for page, nav in ((desk, "records"), (doc, "records")):
        page.click(f'#nav [data-view="{nav}"]')
        page.fill("#recQ", name.split()[0])
        tr = page.locator("#recBody tr[data-id]", has_text=name)
        expect(tr).to_be_visible()
        tr.click()
        expect(page.locator("#overlay")).to_be_visible()
        expect(page.locator('#padActions [data-act="edit"]')).to_have_count(0)
        expect(page.locator('#padActions [data-act="printed"]')).to_have_count(0)
        page.click('#padActions [data-act="close"]')
    desk.context.close()
    doc.context.close()
