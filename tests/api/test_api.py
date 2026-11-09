import pytest

from app import config
from conftest import PATIENT, as_desk, as_doc, checkin, login, recheckin


def test_health(client):
    assert client.get("/api/health").json() == {"ok": True}


def test_auth_and_roles(users):
    c = users
    assert c.get("/api/today").status_code == 401
    assert c.post("/api/login", json={"username": "desk", "password": "nope"}).status_code == 401
    as_desk(c)
    assert c.get("/api/today").status_code == 200
    assert c.put("/api/visits/1/rx", json={}).status_code == 403
    assert c.get("/api/drugs?q=na").status_code == 403
    assert c.get("/api/admin/users").status_code == 403
    as_doc(c)
    assert checkin(c).status_code == 403
    assert c.get("/api/lookup?q=0171").status_code == 403
    login(c, "admin", "admin-pass-123")
    assert c.get("/api/today").status_code == 403          # admin cannot see patient screens
    assert c.get("/api/records").status_code == 403
    assert c.get("/api/admin/audit").status_code == 200


def test_logout_and_deactivate(users):
    c = users
    as_desk(c)
    assert c.post("/api/logout").status_code == 200
    assert c.get("/api/me").status_code == 401
    login(c, "admin", "admin-pass-123")
    uid = [u for u in c.get("/api/admin/users").json()["users"] if u["username"] == "desk"][0]["id"]
    assert c.put(f"/api/admin/users/{uid}", json={"active": False}).status_code == 200
    c.cookies.clear()
    assert c.post("/api/login", json={"username": "desk", "password": "password-123"}).status_code == 401


def test_cookie_flags(users):
    r = users.post("/api/login", json={"username": "desk", "password": "password-123"})
    sc = r.headers["set-cookie"].lower()
    assert "httponly" in sc and "samesite=lax" in sc and "max-age=43200" in sc


def test_login_rate_limit(users):
    c = users
    codes = [c.post("/api/login", json={"username": "x", "password": "y"}).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_serial_numbering_across_days(users, monkeypatch):
    c = users
    as_desk(c)
    assert checkin(c, "01700000001").json()["serial"] == 1
    assert checkin(c, "01700000002").json()["serial"] == 2
    monkeypatch.setattr(config, "today", lambda: "2026-11-05")
    assert recheckin(c, "01700000001").json()["serial"] == 1  # restarts next day; same patient allowed again
    assert checkin(c, "01700000003").json()["serial"] == 2


def test_patient_code_sequential(users):
    c = users
    as_desk(c)
    checkin(c, "01700000001"); checkin(c, "01700000002")
    codes = [c.get(f"/api/lookup?q=0170000000{i}").json()["patients"][0]["code"] for i in (1, 2)]
    assert codes == ["KKR-0001", "KKR-0002"]


def test_one_visit_per_day(users):
    c = users
    as_desk(c)
    assert checkin(c).status_code == 200
    assert checkin(c).status_code == 409
    j = c.get("/api/lookup?q=017-1122 3344").json()
    assert j["mode"] == "phone" and j["patients"][0]["inQueue"]["serial"] == 1


def test_family_shares_phone(users):
    c = users
    as_desk(c)
    mum = checkin(c, name="Rahima Begum").json()
    kid = checkin(c, name="Sumaiya Akter", age=8).json()            # same phone, different name -> new patient
    assert kid["serial"] == 2 and kid["pid"] != mum["pid"]
    r = checkin(c, name="sumaiya akter")                              # same name again on that phone -> refused
    assert r.status_code == 409 and "already registered" in r.json()["detail"]
    j = c.get("/api/lookup?q=01711223344").json()
    assert [p["name"] for p in j["patients"]] == ["Rahima Begum", "Sumaiya Akter"]
    assert [p["code"] for p in j["patients"]] == ["KKR-0001", "KKR-0002"]
    assert all(p["inQueue"] for p in j["patients"])
    ctx = c.get(f"/api/patients/{kid['pid']}").json()
    assert ctx["patient"]["name"] == "Sumaiya Akter" and ctx["inQueue"]["serial"] == 2
    # picked patient: checking in again the same day is refused, even with a changed name
    assert checkin(c, name="Sumaiya", patient_id=kid["pid"]).status_code == 409
    assert checkin(c, patient_id=99999).status_code == 404
    as_doc(c)
    assert c.get(f"/api/patients/{kid['pid']}").status_code == 403


def test_muac_front_desk(users):
    c = users
    as_desk(c)
    v = checkin(c, muac=" 12.5 ").json()
    assert c.get(f"/api/visits/{v['id']}").json()["visit"]["muac"] == "12.5"
    assert c.put(f"/api/visits/{v['id']}/desk", json={**PATIENT, "complaint": "c", "muac": "11"}).status_code == 200
    assert c.get(f"/api/visits/{v['id']}").json()["visit"]["muac"] == "11"
    assert checkin(c, "01800000000", name="X", muac="abc").status_code == 422
    assert checkin(c, "01800000000", name="X", muac="200").status_code == 422


def test_phone_unique_migration(tmp_path, monkeypatch):
    """An old database with UNIQUE(phone) is rebuilt on start; ids and visits survive."""
    import sqlite3
    from app import config, db as dbm
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript('''
      CREATE TABLE patients (id INTEGER PRIMARY KEY, patient_code VARCHAR(16) UNIQUE, phone VARCHAR(20) UNIQUE,
        name VARCHAR(120), age FLOAT, sex VARCHAR(1), height_cm FLOAT, weight_kg FLOAT, history TEXT,
        created_at VARCHAR(32), updated_at VARCHAR(32));
      INSERT INTO patients VALUES (7,'VHP-0007','01711223344','Mum',40,'F',NULL,NULL,'','x','x');
      CREATE TABLE visits (id INTEGER PRIMARY KEY, patient_id INTEGER REFERENCES patients(id), visit_date VARCHAR(10),
        serial INTEGER, status VARCHAR(16));
      INSERT INTO visits VALUES (1,7,'2026-11-04',6,'printed');''')
    con.close()
    monkeypatch.setattr(config, "DB_PATH", path)
    dbm.init_engine()
    dbm.init_engine()                                                  # idempotent
    con = sqlite3.connect(path)
    con.execute("INSERT INTO patients (id, patient_code, phone, name, sex, history, created_at, updated_at) "
                "VALUES (8,'VHP-0008','01711223344','Kid','F','','x','x')")   # no longer violates UNIQUE
    assert con.execute("SELECT patient_id FROM visits WHERE id=1").fetchone() == (7,)
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    assert any(r[1] == "ix_patients_phone" for r in con.execute("PRAGMA index_list('patients')"))


def test_name_lookup(users):
    c = users
    as_desk(c)
    checkin(c, "01711223344")
    checkin(c, "01800000000", name="Abdul Karim")
    j = c.get("/api/lookup?q=rahi").json()
    assert j["mode"] == "name" and [r["name"] for r in j["results"]] == ["Rahima Begum"]
    assert j["results"][0]["last_visit"] == "2026-11-04"
    assert c.get("/api/lookup?q=zzz").json()["results"] == []
    assert c.get("/api/lookup?q=%25%25").json()["results"] == []          # LIKE wildcards are escaped
    assert c.get("/api/lookup?q=0171").status_code == 422               # phone needs 6 digits
    assert c.post("/api/checkin", json={**PATIENT, "phone": "0171"}).status_code == 422   # too short


def test_no_phone_registration(users):
    c = users
    as_desk(c)
    a = c.post("/api/checkin", json={**PATIENT, "name": "Rahim Uddin"})          # no phone at all
    b = c.post("/api/checkin", json={**PATIENT, "name": "Rahim Uddin", "phone": ""})  # another man, same name
    assert a.status_code == 200 and b.status_code == 200 and a.json()["pid"] != b.json()["pid"]
    assert a.json()["phone"] == ""
    j = c.get("/api/lookup?q=rahim uddin").json()
    assert len(j["results"]) == 2 and all(r["phone"] == "" for r in j["results"])
    # the next visit: picked by name, the desk can add a number now
    monkey_day = "2026-11-06"
    config_today = config.today
    config.today = lambda: monkey_day
    try:
        r = checkin(c, "01799887766", name="Rahim Uddin", patient_id=a.json()["pid"])
        assert r.status_code == 200 and r.json()["phone"] == "01799887766"
    finally:
        config.today = config_today


def _flow_to(c, status, phone="01711223344"):
    as_desk(c)
    vid = recheckin(c, phone).json()["id"]
    if status == "waiting":
        return vid
    c.post(f"/api/visits/{vid}/forward")
    if status == "with_doctor":
        return vid
    as_doc(c)
    assert c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "DM", "send": True}).status_code == 200
    if status == "prescribed":
        return vid
    as_desk(c)
    assert c.post(f"/api/visits/{vid}/printed").status_code == 200
    return vid


DESK_EDIT = {**{k: v for k, v in PATIENT.items()}, "complaint": "changed"}


def test_desk_edit_only_while_waiting(users):
    c = users
    vid = _flow_to(c, "waiting")
    assert c.put(f"/api/visits/{vid}/desk", json=DESK_EDIT).status_code == 200
    c.post(f"/api/visits/{vid}/forward")
    for st in ("with_doctor", "prescribed", "printed"):
        assert c.put(f"/api/visits/{vid}/desk", json=DESK_EDIT).status_code == 409, st
        if st == "with_doctor":
            as_doc(c); c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "x", "send": True}); as_desk(c)
        elif st == "prescribed":
            c.post(f"/api/visits/{vid}/printed")


def test_printed_is_read_only_for_doctor(users):
    c = users
    vid = _flow_to(c, "printed")
    as_doc(c)
    assert c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "y", "send": True}).status_code == 409
    assert c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "y"}).status_code == 409
    assert c.patch(f"/api/visits/{vid}/notes", json={"complaint": "z"}).status_code == 409


def test_status_transitions(users):
    c = users
    vid = _flow_to(c, "waiting")
    assert c.post(f"/api/visits/{vid}/printed").status_code == 409       # not prescribed yet
    as_doc(c)
    assert c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "x"}).status_code == 409  # not forwarded
    as_desk(c)
    assert c.post(f"/api/visits/{vid}/forward").json()["status"] == "with_doctor"
    assert c.post(f"/api/visits/{vid}/forward").status_code == 409
    as_doc(c)
    r = c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "", "send": True})
    assert r.status_code == 422                                          # diagnosis required to send
    r = c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "draft dx", "meds": [{"name": "Tab. Napa", "dose": "500 mg"}]})
    assert r.json()["status"] == "with_doctor" and r.json()["rx"]["diagnosis"] == "draft dx"  # draft keeps status
    r = c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "Fever", "send": True})
    assert r.json()["status"] == "prescribed"
    r = c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "Fever, viral", "send": True})
    assert r.json()["status"] == "prescribed" and r.json()["rx"]["diagnosis"] == "Fever, viral"
    assert c.patch(f"/api/visits/{vid}/notes", json={"complaint": "new", "history": "h"}).status_code == 200
    as_desk(c)
    assert c.post(f"/api/visits/{vid}/printed").json()["status"] == "printed"
    assert c.post(f"/api/visits/{vid}/printed").status_code == 409
    v = c.get(f"/api/visits/{vid}").json()["visit"]
    assert v["printed_at"] and v["complaint"] == "new"


def test_continue_previous_meds_and_clinic_suggestion(users, monkeypatch):
    c = users
    seclo = None
    for day, ph in (("2026-11-01", "01700000001"), ("2026-11-02", "01700000002"), ("2026-11-03", "01700000003")):
        monkeypatch.setattr(config, "today", lambda d=day: d)
        vid = _flow_to(c, "with_doctor", ph)
        as_doc(c)
        seclo = seclo or c.get("/api/drugs?q=seclo").json()["items"][0]["id"]
        c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "GERD", "send": True, "meds": [
            {"name": "Cap. Seclo", "dose": "20 mg", "freq": "0+0+1", "timing": "Before meal", "days": "14", "drug_id": seclo}]})
    monkeypatch.setattr(config, "today", lambda: "2026-11-04")
    vid = _flow_to(c, "with_doctor", "01700000001")
    as_doc(c)
    j = c.get(f"/api/visits/{vid}/previous-meds").json()
    assert j["date"] == "2026-11-01" and j["meds"][0]["name"] == "Cap. Seclo"
    s = c.get(f"/api/drugs/{seclo}").json()["suggest"]
    assert s == {"freq": "0+0+1", "timing": "Before meal", "days": "14", "source": "clinic", "n": 3}
    comet = c.get("/api/drugs?q=comet").json()["items"][0]["id"]
    s = c.get(f"/api/drugs/{comet}").json()["suggest"]
    assert s["source"] == "medex" and s["freq"] == "1+0+1" and s["timing"] == "After meal"


def test_drug_search_ranking(users):
    c = users
    as_doc(c)
    items = c.get("/api/drugs?q=napa").json()["items"]
    names = [(i["b"], i["f"]) for i in items]
    # brand starts-with first (shorter names first, tablets before liquids), then brand contains, then generic
    assert names[:4] == [("Napa", "Tablet"), ("Napa", "Syrup"), ("Napadol", "Injection"), ("Napa Extra", "Tablet")]
    assert names[4] == ("Xnapax", "Tablet")
    assert [i["b"] for i in c.get("/api/drugs?q=Tab. paracet").json()["items"]] == ["Ace", "Napa", "Napa", "Napa Extra"]
    assert c.get("/api/drugs?q=n").json()["items"] == []


def test_records_search_and_security_headers(users):
    c = users
    _flow_to(c, "prescribed")
    for q in ("rahima", "01711", "thirst", "dm"):
        assert len(c.get(f"/api/records?q={q}").json()["visits"]) == 1, q
    assert c.get("/api/records?date=2026-11-03").json()["visits"] == []
    r = c.get("/api/records")
    assert r.headers["x-frame-options"] == "DENY" and "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"


def test_input_validation(users):
    c = users
    as_desk(c)
    assert checkin(c, bp="high").status_code == 422
    assert checkin(c, age=200).status_code == 422
    assert checkin(c, sex="X").status_code == 422
    assert checkin(c, rbs="FBS - 10, 2HABF - 9.1", age=4.6).status_code == 200  # free-text RBS, decimal age


def test_admin_settings_advice_audit(users):
    c = users
    login(c, "admin", "admin-pass-123")
    assert c.put("/api/admin/settings", json={"vhp_name": "Kakara", "patient_code_prefix": "VHP",
                                               "doctor_name": "Dr. A", "doctor_qualification": "MBBS"}).status_code == 200
    items = c.get("/api/admin/advice").json()["items"]
    r = c.put("/api/admin/advice", json={"items": [*items[1:], {"key": "new1", "en": "E", "bn": "বা", "active": True}]})
    by = {a["key"]: a for a in r.json()["items"]}
    assert by["new1"]["active"] and not by[items[0]["key"]]["active"]   # removed -> deactivated, kept
    acts = [a["action"] for a in c.get("/api/admin/audit").json()["items"]]
    assert "advice-update" in acts and "settings-update" in acts and "user-create" in acts and "sign-in" in acts
    as_desk(c)
    checkin(c)
    assert c.get("/api/lookup?q=01711223344").json()["patients"][0]["code"] == "VHP-0001"
    assert c.get("/api/me").json()["settings"]["doctor_name"] == "Dr. A"


def test_password_change(users):
    c = users
    as_desk(c)
    assert c.post("/api/account/password", json={"current": "bad", "new": "newpassword1"}).status_code == 400
    assert c.post("/api/account/password", json={"current": "password-123", "new": "newpassword1"}).status_code == 200
    login(c, "desk", "newpassword1")


PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")


def test_doctor_signature(users):
    import base64
    c = users
    login(c, "admin", "admin-pass-123")
    url = "data:image/png;base64," + base64.b64encode(PNG).decode()
    r = c.post("/api/admin/users", json={"username": "doc2", "password": "password-123", "role": "doctor",
                                          "display_name": "Dr. Two", "qualification": "MBBS", "signature": url})
    assert r.status_code == 200 and r.json()["has_signature"]
    bad = "data:image/png;base64," + base64.b64encode(b"<svg onload=alert(1)>").decode()
    assert c.post("/api/admin/users", json={"username": "doc3", "password": "password-123", "role": "doctor",
                                             "display_name": "x", "signature": bad}).status_code == 422
    uid = r.json()["id"]
    vid = _flow_to(c, "with_doctor")
    login(c, "doc2", "password-123")
    c.put(f"/api/visits/{vid}/rx", json={"diagnosis": "x", "send": True})
    as_desk(c)
    pr = c.get(f"/api/visits/{vid}").json()["visit"]["prescriber"]
    assert pr["id"] == uid and pr["name"] == "Dr. Two" and pr["qualification"] == "MBBS" and pr["has_signature"]
    img = c.get(f"/api/users/{uid}/signature")
    assert img.status_code == 200 and img.content == PNG and img.headers["content-type"] == "image/png"
    login(c, "admin", "admin-pass-123")
    assert c.put(f"/api/admin/users/{uid}", json={"signature": ""}).json()["has_signature"] is False
    c.cookies.clear()
    assert c.get(f"/api/users/{uid}/signature").status_code == 401


def test_rate_limit_is_per_account(users):
    c = users
    for _ in range(5):
        c.post("/api/login", json={"username": "doc", "password": "wrong"})
    assert c.post("/api/login", json={"username": "doc", "password": "password-123"}).status_code == 429
    as_desk(c)  # other accounts from the same IP are not locked out


def test_guardian(users):
    c = users
    as_desk(c)
    kid = checkin(c, name="Sumaiya Akter", age=8, guardian="  Mother: Rahima Begum ").json()
    p = c.get(f"/api/patients/{kid['pid']}").json()["patient"]
    assert p["guardian"] == "Mother: Rahima Begum"
    assert checkin(c, name="Adult", guardian="x" * 121).status_code == 422
    vid = kid["id"]
    assert c.put(f"/api/visits/{vid}/desk", json={**PATIENT, "name": "Sumaiya Akter", "guardian": "",
                                                    "complaint": "c"}).status_code == 200
    assert c.get(f"/api/patients/{kid['pid']}").json()["patient"]["guardian"] == ""
