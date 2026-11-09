"""Kakara VHP Patient Management System — FastAPI app."""
from __future__ import annotations

import logging
import os
import re
import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, or_, select, text

from . import config
from .auth import (client_ip, create_session, current_user, current_user_optional, destroy_session,
                   dummy_verify, get_db, hash_password, login_limiter, require, verify_password)
from .db import (AdvicePreset, AuditLog, Drug, Patient, RxItem, SessionLocal, SessionRow, Setting, User, Visit,
                 init_engine)
from .drugs import INDEX, form_abbr, suggest
from .schemas import (AdviceList, CheckIn, DeskEdit, Login, NotesIn, PasswordChange, RxIn, SettingsIn,
                      UserCreate, UserUpdate, parse_signature)
from .seed import ensure_seed

log = logging.getLogger("kakara")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(title="Kakara VHP PMS", docs_url=None, redoc_url=None, openapi_url=None)

STAFF = ("assistant", "doctor")
EDITABLE = ("waiting", "with_doctor", "prescribed")


@app.on_event("startup")
def _startup():
    if not config.SECRET_KEY or len(config.SECRET_KEY) < 32:
        raise RuntimeError("SECRET_KEY missing or too short (set it in .env)")
    init_engine()
    ensure_seed()


# ---------- security headers ----------
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
       "base-uri 'self'; form-action 'self'")


@app.middleware("http")
async def headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    resp.headers.setdefault("Content-Security-Policy", CSP)
    if config.COOKIE_SECURE:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if request.url.path.startswith("/api/"):
        resp.headers.setdefault("Cache-Control", "no-store")
    return resp


# ---------- helpers ----------

def audit(db, user: User | None, action: str, entity: str = "", entity_id: int | None = None, **details):
    db.add(AuditLog(ts=config.iso_now(), user_id=user.id if user else None, action=action, entity=entity,
                    entity_id=entity_id, details=details or None))


def get_settings(db) -> dict:
    return {s.key: s.value for s in db.scalars(select(Setting))}


def set_setting(db, key, value):
    row = db.get(Setting, key)
    if row:
        row.value = value
    else:
        db.add(Setting(key=key, value=value))


def user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "role": u.role, "display_name": u.display_name,
            "qualification": u.qualification, "active": u.active, "created_at": u.created_at,
            "has_signature": bool(u.signature), "signature_updated": u.signature_updated}


def patient_out(p: Patient) -> dict:
    return {"id": p.id, "code": p.patient_code, "phone": p.phone, "name": p.name, "age": p.age, "sex": p.sex,
            "height_cm": p.height_cm, "weight_kg": p.weight_kg, "history": p.history or "", "guardian": p.guardian or ""}


def visit_brief(v: Visit) -> dict:
    p = v.patient
    return {"id": v.id, "pid": p.id, "date": v.visit_date, "serial": v.serial, "status": v.status,
            "complaint": v.complaint, "diagnosis": v.diagnosis or "", "has_rx": v.has_rx,
            "name": p.name, "phone": p.phone, "age": p.age, "sex": p.sex}


def rx_out(v: Visit) -> dict | None:
    if not v.has_rx:
        return None
    return {"diagnosis": v.diagnosis or "", "checks": v.checks or {}, "investigations": v.investigations or [],
            "adviceKeys": v.advice_keys or [], "advice": v.advice_text or "", "followUp": v.follow_up or "",
            "meds": [{"name": m.name, "dose": m.dose, "freq": m.freq, "timing": m.timing, "days": m.days,
                      "drug_id": m.drug_id} for m in v.rx_items]}


def prescriber_out(db, v: Visit) -> dict | None:
    if not v.prescribed_by:
        return None
    u = db.get(User, v.prescribed_by)
    if not u:
        return None
    return {"id": u.id, "name": u.display_name, "qualification": u.qualification, "has_signature": bool(u.signature),
            "sig_v": (u.signature_updated or "").replace(":", "")}


def visit_full(v: Visit, db=None) -> dict:
    return {**visit_brief(v), "bp": v.bp, "temp": v.temp_f, "pulse": v.pulse, "rbs": v.rbs, "muac": v.muac or "", "rx": rx_out(v),
            "printed_at": v.printed_at, "prescribed_at": v.prescribed_at, "forwarded_at": v.forwarded_at,
            "prescriber": prescriber_out(db, v) if db is not None else None}


def get_visit(db, vid: int) -> Visit:
    v = db.get(Visit, vid)
    if not v:
        raise HTTPException(404, "Visit not found")
    return v


def assert_editable(v: Visit):
    if v.status == "printed":
        raise HTTPException(409, "This visit has been printed and can no longer be edited.")


# ---------- auth ----------

@app.get("/api/health")
def health(db=Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"ok": True}


@app.post("/api/login")
def login(body: Login, request: Request, response: Response, db=Depends(get_db)):
    # key on IP + username: behind rootless Docker every client shares the gateway IP, so a pure per-IP limit
    # would let one attacker lock the whole clinic out; this still caps guessing at 5 failures/min per account.
    ip = f"{client_ip(request)}|{body.username.strip().lower()}"
    if login_limiter.blocked(ip):
        raise HTTPException(429, "Too many sign-in attempts. Wait a minute and try again.")
    u = db.scalar(select(User).where(User.username == body.username.strip().lower()))
    if not u:
        dummy_verify(body.password)
    if not u or not u.active or not verify_password(body.password, u.password_hash):
        login_limiter.hit(ip)
        audit(db, None, "sign-in-failed", "user", u.id if u else None)
        db.commit()
        raise HTTPException(401, "Wrong username or password.")
    create_session(db, u, response)
    audit(db, u, "sign-in", "user", u.id)
    return me_payload(db, u)


@app.post("/api/logout")
def logout(request: Request, response: Response, db=Depends(get_db), user=Depends(current_user_optional)):
    destroy_session(db, request, response)
    if user:
        audit(db, user, "sign-out", "user", user.id)
    return {"ok": True}


def me_payload(db, u: User) -> dict:
    s = get_settings(db)
    adv = db.scalars(select(AdvicePreset).order_by(AdvicePreset.sort, AdvicePreset.key)).all()
    drugs_total = db.scalar(select(func.count(Drug.id)))
    return {"user": user_out(u), "today": config.today(), "drugs_total": drugs_total,
            "settings": {"vhp_name": s.get("vhp_name", "Kakara"), "doctor_name": s.get("doctor_name", ""),
                         "doctor_qualification": s.get("doctor_qualification", "")},
            "advice": [{"k": a.key, "en": a.en, "bn": a.bn, "active": a.active} for a in adv]}


@app.get("/api/me")
def me(user=Depends(current_user), db=Depends(get_db)):
    return me_payload(db, user)


@app.post("/api/account/password")
def change_password(body: PasswordChange, user=Depends(current_user), db=Depends(get_db)):
    if not verify_password(body.current, user.password_hash):
        raise HTTPException(400, "Current password is wrong.")
    user.password_hash = hash_password(body.new)
    audit(db, user, "password-change", "user", user.id)
    return {"ok": True}


# ---------- front desk ----------

@app.get("/api/lookup")
def lookup(q: str = Query(..., max_length=120), user=Depends(require("assistant")), db=Depends(get_db)):
    q = q.strip()
    digits = re.sub(r"\D", "", q)
    is_phone = bool(digits) and not re.search(r"[^\d\s+\-()]", q)
    if is_phone:
        if len(digits) < 6:
            raise HTTPException(422, "Enter the patient's phone number (at least 6 digits).")
        pts = db.scalars(select(Patient).where(Patient.phone == digits).order_by(Patient.id)).all()
        return {"mode": "phone", "phone": digits, "patients": [_family_row(db, p) for p in pts]}
    if len(q) < 2:
        raise HTTPException(422, "Type at least 2 letters of the name.")
    like = "%" + q.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    pts = db.scalars(select(Patient).where(func.lower(Patient.name).like(like, escape="\\"))
                     .order_by(Patient.name).limit(30)).all()
    return {"mode": "name", "q": q, "results": [_family_row(db, p) for p in pts]}


def _family_row(db, p: Patient) -> dict:
    last = db.scalar(select(func.max(Visit.visit_date)).where(Visit.patient_id == p.id))
    in_q = db.scalar(select(Visit).where(Visit.patient_id == p.id, Visit.visit_date == config.today()))
    return {**patient_out(p), "last_visit": last, "inQueue": visit_brief(in_q) if in_q else None}


@app.get("/api/patients/{pid}")
def patient_detail(pid: int, user=Depends(require("assistant")), db=Depends(get_db)):
    p = db.get(Patient, pid)
    if not p:
        raise HTTPException(404, "Patient not found")
    return patient_context(db, p)


def patient_context(db, p: Patient, exclude_visit: int | None = None) -> dict:
    t = config.today()
    vs = db.scalars(select(Visit).where(Visit.patient_id == p.id).order_by(Visit.visit_date.desc(),
                                                                            Visit.serial.desc())).all()
    in_q = next((v for v in vs if v.visit_date == t), None)
    prev = [{"id": v.id, "date": v.visit_date, "rbs": v.rbs} for v in vs if v.id != exclude_visit]
    return {"phone": p.phone, "patient": patient_out(p), "prev": prev,
            "inQueue": visit_brief(in_q) if in_q else None}


@app.post("/api/checkin")
def checkin(body: CheckIn, user=Depends(require("assistant")), db=Depends(get_db)):
    t, now = config.today(), config.iso_now()
    if body.patient_id is not None:
        p = db.get(Patient, body.patient_id)
        if not p:
            raise HTTPException(404, "Patient not found")
    else:
        p = None
        same = body.phone and db.scalar(select(Patient).where(Patient.phone == body.phone,
                                               func.lower(Patient.name) == body.name.strip().lower()))
        if same:
            raise HTTPException(409, "A patient with this name is already registered on this phone number. "
                                     "Pick them from the list instead of registering again.")
    if p:
        p.phone = body.phone
        if db.scalar(select(Visit).where(Visit.patient_id == p.id, Visit.visit_date == t)):
            raise HTTPException(409, "This patient is already in today's queue.")
        _apply_patient(p, body)
        p.updated_at = now
    else:
        cfg = get_settings(db)
        n = int(cfg.get("next_patient_no", "1"))
        code = f"{cfg.get('patient_code_prefix') or 'KKR'}-{n:04d}"
        while db.scalar(select(Patient.id).where(Patient.patient_code == code)):  # never reuse a code
            n += 1
            code = f"{cfg.get('patient_code_prefix') or 'KKR'}-{n:04d}"
        p = Patient(patient_code=code, phone=body.phone, created_at=now, updated_at=now)
        _apply_patient(p, body)
        db.add(p)
        set_setting(db, "next_patient_no", str(n + 1))
        db.flush()
        audit(db, user, "register", "patient", p.id, code=p.patient_code)
    serial = (db.scalar(select(func.max(Visit.serial)).where(Visit.visit_date == t)) or 0) + 1
    v = Visit(patient_id=p.id, visit_date=t, serial=serial, status="waiting", created_at=now,
              complaint=body.complaint, bp=body.bp, temp_f=body.temp_f, pulse=body.pulse, rbs=body.rbs, muac=body.muac)
    db.add(v)
    db.flush()
    audit(db, user, "check-in", "visit", v.id, serial=serial, patient=p.patient_code)
    db.refresh(v)
    return visit_brief(v)


def _apply_patient(p: Patient, b):
    p.name, p.age, p.sex = b.name, b.age, b.sex
    p.height_cm, p.weight_kg, p.history = b.height_cm, b.weight_kg, (b.history or "").strip()
    p.guardian = b.guardian


@app.put("/api/visits/{vid}/desk")
def desk_edit(vid: int, body: DeskEdit, user=Depends(require("assistant")), db=Depends(get_db)):
    v = get_visit(db, vid)
    assert_editable(v)
    if v.status != "waiting":
        raise HTTPException(409, "This patient has been forwarded to the doctor; the front desk can no longer edit the visit.")
    _apply_patient(v.patient, body)
    v.patient.updated_at = config.iso_now()
    v.complaint, v.bp, v.temp_f, v.pulse, v.rbs = body.complaint, body.bp, body.temp_f, body.pulse, body.rbs
    v.muac = body.muac
    audit(db, user, "edit", "visit", v.id, serial=v.serial)
    return visit_brief(v)


@app.post("/api/visits/{vid}/forward")
def forward(vid: int, user=Depends(require("assistant")), db=Depends(get_db)):
    v = get_visit(db, vid)
    if v.status != "waiting":
        raise HTTPException(409, "Only a waiting visit can be forwarded.")
    v.status, v.forwarded_at = "with_doctor", config.iso_now()
    audit(db, user, "forward", "visit", v.id, serial=v.serial)
    return visit_brief(v)


@app.post("/api/visits/{vid}/printed")
def mark_printed(vid: int, user=Depends(require("assistant")), db=Depends(get_db)):
    v = get_visit(db, vid)
    if v.status != "prescribed":
        raise HTTPException(409, "Only a prescription that is ready to print can be marked as printed.")
    v.status, v.printed_at, v.printed_by = "printed", config.iso_now(), user.id
    audit(db, user, "printed", "visit", v.id, serial=v.serial)
    return visit_brief(v)


# ---------- shared ----------

@app.get("/api/today")
def today_queue(user=Depends(require(*STAFF)), db=Depends(get_db)):
    t = config.today()
    vs = db.scalars(select(Visit).where(Visit.visit_date == t).order_by(Visit.serial)).all()
    return {"today": t, "visits": [visit_brief(v) for v in vs]}


@app.get("/api/visits/{vid}")
def visit_detail(vid: int, user=Depends(require(*STAFF)), db=Depends(get_db)):
    v = get_visit(db, vid)
    p = v.patient
    others = db.scalars(select(Visit).where(Visit.patient_id == p.id, Visit.id != v.id)
                        .order_by(Visit.visit_date.desc(), Visit.serial.desc())).all()
    return {"visit": visit_full(v, db), "patient": patient_out(p), "others": [visit_full(x, db) for x in others]}


@app.get("/api/records")
def records(date: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"), q: str = Query("", max_length=120),
            user=Depends(require(*STAFF)), db=Depends(get_db)):
    st = select(Visit).join(Patient)
    if date:
        st = st.where(Visit.visit_date == date)
    q = q.strip().lower()
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        st = st.where(or_(func.lower(Patient.name).like(like, escape="\\"), Patient.phone.like(like, escape="\\"),
                          func.lower(Visit.complaint).like(like, escape="\\"),
                          func.lower(Visit.diagnosis).like(like, escape="\\")))
    st = st.order_by(Visit.visit_date.desc(), Visit.serial).limit(500)
    return {"visits": [visit_brief(v) for v in db.scalars(st)]}


# ---------- doctor ----------

def _doctor_visit(db, vid) -> Visit:
    v = get_visit(db, vid)
    assert_editable(v)
    if v.status not in ("with_doctor", "prescribed"):
        raise HTTPException(409, "This patient has not been forwarded to the doctor yet.")
    return v


@app.put("/api/visits/{vid}/rx")
def save_rx(vid: int, body: RxIn, user=Depends(require("doctor")), db=Depends(get_db)):
    v = _doctor_visit(db, vid)
    if body.send and not body.diagnosis.strip():
        raise HTTPException(422, "Enter a diagnosis before sending to the front desk.")
    was = v.status
    v.checks = body.checks
    v.diagnosis = body.diagnosis.strip()
    v.investigations = body.investigations
    v.advice_keys = [k for k in dict.fromkeys(body.advice_keys) if db.get(AdvicePreset, k)]
    v.advice_text = body.advice_text.strip()
    v.follow_up = body.follow_up.strip()
    v.has_rx = True
    v.rx_items.clear()
    db.flush()
    pos = 0
    for m in body.meds:
        if not m.name.strip():
            continue
        did = m.drug_id if m.drug_id and db.get(Drug, m.drug_id) else None
        v.rx_items.append(RxItem(position=pos, name=m.name.strip(), dose=m.dose.strip(), freq=m.freq.strip(),
                                 timing=m.timing.strip(), days=m.days.strip(), drug_id=did))
        pos += 1
    if body.send:
        v.status = "prescribed"
        v.prescribed_by = user.id
        if was != "prescribed":
            v.prescribed_at = config.iso_now()
        audit(db, user, "update-prescription" if was == "prescribed" else "prescribe", "visit", v.id,
              serial=v.serial)
    else:
        audit(db, user, "save-draft", "visit", v.id, serial=v.serial)
    db.flush()
    db.refresh(v)
    return visit_full(v, db)


@app.patch("/api/visits/{vid}/notes")
def save_notes(vid: int, body: NotesIn, user=Depends(require("doctor")), db=Depends(get_db)):
    v = _doctor_visit(db, vid)
    fields = []
    if body.complaint is not None:
        v.complaint = body.complaint.strip(); fields.append("complaint")
    if body.history is not None:
        v.patient.history = body.history.strip(); v.patient.updated_at = config.iso_now(); fields.append("history")
    if fields:
        audit(db, user, "edit", "visit", v.id, serial=v.serial, fields=fields)
    return {"ok": True}


@app.get("/api/visits/{vid}/previous-meds")
def previous_meds(vid: int, user=Depends(require("doctor")), db=Depends(get_db)):
    v = get_visit(db, vid)
    src = db.scalars(select(Visit).where(Visit.patient_id == v.patient_id, Visit.id != v.id,
                                         Visit.status.in_(("prescribed", "printed")),
                                         Visit.visit_date <= v.visit_date)
                     .order_by(Visit.visit_date.desc(), Visit.serial.desc())).all()
    for s in src:
        if s.rx_items:
            return {"date": s.visit_date, "meds": rx_out(s)["meds"]}
    return {"date": None, "meds": []}


@app.get("/api/drugs")
def drug_search(q: str = Query("", max_length=80), user=Depends(require("doctor")), db=Depends(get_db)):
    INDEX.ensure(db.connection())
    return {"items": INDEX.search(q), "total": len(INDEX.rows)}


@app.get("/api/drugs/{did}")
def drug_detail(did: int, user=Depends(require("doctor")), db=Depends(get_db)):
    d = db.get(Drug, did)
    if not d:
        raise HTTPException(404, "Drug not found")
    return {"id": d.id, "brand": d.brand, "strength": d.strength, "form": d.form, "generic": d.generic,
            "manufacturer": d.manufacturer, "unit_price": d.unit_price, "dosage_text": d.dosage_text,
            "indications_text": d.indications_text, "abbr": form_abbr(d.form),
            "suggest": suggest(db.connection(), d)}


@app.get("/api/users/{uid}/signature")
def user_signature(uid: int, user=Depends(require("admin", *STAFF)), db=Depends(get_db)):
    u = db.get(User, uid)
    if not u or not u.signature:
        raise HTTPException(404, "No signature")
    return Response(u.signature, media_type=u.signature_mime or "image/png",
                    headers={"Cache-Control": "private, max-age=86400"})


# ---------- admin ----------

@app.get("/api/admin/users")
def admin_users(user=Depends(require("admin")), db=Depends(get_db)):
    return {"users": [user_out(u) for u in db.scalars(select(User).order_by(User.role, User.username))]}


@app.post("/api/admin/users")
def admin_create_user(body: UserCreate, user=Depends(require("admin")), db=Depends(get_db)):
    if db.scalar(select(User).where(User.username == body.username)):
        raise HTTPException(409, "That username is taken.")
    u = User(username=body.username, password_hash=hash_password(body.password), role=body.role,
             display_name=body.display_name.strip(), qualification=body.qualification.strip(), active=True,
             created_at=config.iso_now())
    if body.signature:
        u.signature, u.signature_mime = parse_signature(body.signature)
        u.signature_updated = config.iso_now()
    db.add(u)
    db.flush()
    audit(db, user, "user-create", "user", u.id, username=u.username, role=u.role)
    return user_out(u)


@app.put("/api/admin/users/{uid}")
def admin_update_user(uid: int, body: UserUpdate, user=Depends(require("admin")), db=Depends(get_db)):
    u = db.get(User, uid)
    if not u or u.role == "admin":
        raise HTTPException(404, "User not found")
    changed = []
    for f in ("display_name", "qualification", "role", "active"):
        val = getattr(body, f)
        if val is not None and getattr(u, f) != val:
            setattr(u, f, val.strip() if isinstance(val, str) else val); changed.append(f)
    if body.password:
        u.password_hash = hash_password(body.password); changed.append("password")
    if body.signature is not None:
        if body.signature:
            u.signature, u.signature_mime = parse_signature(body.signature)
        else:
            u.signature, u.signature_mime = None, None
        u.signature_updated = config.iso_now(); changed.append("signature")
    if "active" in changed or "password" in changed or "role" in changed:
        db.query(SessionRow).filter(SessionRow.user_id == u.id).delete()  # force re-login
    audit(db, user, "user-update", "user", u.id, fields=changed)
    return user_out(u)


@app.get("/api/admin/settings")
def admin_get_settings(user=Depends(require("admin")), db=Depends(get_db)):
    s = get_settings(db)
    return {k: s.get(k, "") for k in ("vhp_name", "patient_code_prefix", "doctor_name", "doctor_qualification")}


@app.put("/api/admin/settings")
def admin_put_settings(body: SettingsIn, user=Depends(require("admin")), db=Depends(get_db)):
    for k, val in body.model_dump().items():
        set_setting(db, k, val.strip())
    audit(db, user, "settings-update", "settings", None, **{k: v for k, v in body.model_dump().items()})
    return body.model_dump()


@app.get("/api/admin/advice")
def admin_get_advice(user=Depends(require("admin")), db=Depends(get_db)):
    rows = db.scalars(select(AdvicePreset).order_by(AdvicePreset.sort, AdvicePreset.key)).all()
    return {"items": [{"key": a.key, "en": a.en, "bn": a.bn, "active": a.active} for a in rows]}


@app.put("/api/admin/advice")
def admin_put_advice(body: AdviceList, user=Depends(require("admin")), db=Depends(get_db)):
    keys = [i.key for i in body.items]
    if len(set(keys)) != len(keys):
        raise HTTPException(422, "Advice keys must be unique.")
    existing = {a.key: a for a in db.scalars(select(AdvicePreset))}
    for i, it in enumerate(body.items):
        a = existing.get(it.key)
        if a:
            a.en, a.bn, a.active, a.sort = it.en.strip(), it.bn.strip(), it.active, i
        else:
            db.add(AdvicePreset(key=it.key, en=it.en.strip(), bn=it.bn.strip(), active=it.active, sort=i))
    # presets removed from the list are deactivated, never deleted: old prescriptions still print them
    for k, a in existing.items():
        if k not in keys:
            a.active = False
    audit(db, user, "advice-update", "advice", None, count=len(keys))
    return admin_get_advice(user, db)


@app.get("/api/admin/audit")
def admin_audit(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0),
                user=Depends(require("admin")), db=Depends(get_db)):
    names = {u.id: u.username for u in db.scalars(select(User))}
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit).offset(offset)).all()
    total = db.scalar(select(func.count(AuditLog.id)))
    return {"total": total, "items": [{"id": r.id, "ts": r.ts, "user": names.get(r.user_id, ""), "action": r.action,
                                       "entity": r.entity, "entity_id": r.entity_id, "details": r.details}
                                      for r in rows]}


# ---------- pages ----------

@app.exception_handler(HTTPException)
async def http_exc(request: Request, exc: HTTPException):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


def _page(name: str) -> FileResponse:
    return FileResponse(config.STATIC_DIR / name, headers={"Cache-Control": "no-cache"})


@app.get("/", include_in_schema=False)
def index():
    return _page("index.html")


@app.get("/admin", include_in_schema=False)
def admin_page():
    return _page("admin.html")


app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")
