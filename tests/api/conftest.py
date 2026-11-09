import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "t" * 64)
os.environ.setdefault("INITIAL_ADMIN_PASSWORD", "admin-pass-123")
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("BACKUP_KEY", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import config, db as dbm  # noqa: E402
from app.auth import login_limiter  # noqa: E402
from app.drugs import INDEX  # noqa: E402
from app.main import app  # noqa: E402

DRUGS = [  # brand, strength, form, generic, manufacturer, dosage_text
    ("Napa", "500 mg", "Tablet", "Paracetamol", "Beximco", "Adult: 1-2 tablets every 4 to 6 hours. Children: ..."),
    ("Napa", "120 mg/5 ml", "Syrup", "Paracetamol", "Beximco", ""),
    ("Napa Extra", "500 mg+65 mg", "Tablet", "Paracetamol + Caffeine", "Beximco", ""),
    ("Napadol", "10 mg", "Injection", "Ketorolac", "X", ""),
    ("Ace", "500 mg", "Tablet", "Paracetamol", "Square", ""),
    ("Seclo", "20 mg", "Capsule", "Omeprazole", "Square", "20 mg once daily before meals for 4 weeks."),
    ("Comet", "500 mg", "Tablet", "Metformin Hydrochloride", "Square", "500 mg twice daily with meals."),
    ("Xnapax", "1 mg", "Tablet", "Something", "Y", ""),
]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "ADMIN_PASSWORD_FILE", tmp_path / "ADMIN_PASSWORD.txt")
    monkeypatch.setattr(config, "today", lambda: "2026-11-04")
    login_limiter.reset()
    INDEX.sig = None
    INDEX.rows = []
    with TestClient(app) as c:
        with dbm.engine().begin() as conn:
            for b, s, f, g, m, d in DRUGS:
                conn.execute(text("INSERT INTO drugs (brand, brand_lc, strength, form, generic, manufacturer, "
                                  "unit_price, dosage_text, indications_text) VALUES (:b,:bl,:s,:f,:g,:m,'1',:d,'')"),
                             dict(b=b, bl=b.lower(), s=s, f=f, g=g, m=m, d=d))
        INDEX.checked = 0
        yield c


def login(c, u, p):
    c.cookies.clear()
    r = c.post("/api/login", json={"username": u, "password": p})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture()
def users(client):
    login(client, "admin", "admin-pass-123")
    for u, role in (("desk", "assistant"), ("doc", "doctor")):
        r = client.post("/api/admin/users", json={"username": u, "password": "password-123", "role": role,
                                                    "display_name": u.title()})
        assert r.status_code == 200, r.text
    client.cookies.clear()
    return client


def as_desk(c):
    login(c, "desk", "password-123")


def as_doc(c):
    login(c, "doc", "password-123")


PATIENT = {"name": "Rahima Begum", "age": 46, "sex": "F", "height_cm": 155, "weight_kg": 68,
           "history": "T2DM", "complaint": "Thirst", "bp": "130/85", "temp_f": "98.4", "pulse": "82", "rbs": "14.2"}


def checkin(c, phone="01711223344", **kw):
    return c.post("/api/checkin", json={**PATIENT, "phone": phone, **kw})


def recheckin(c, phone="01711223344", **kw):
    """Check in an already registered patient (picked from the list, as the front desk does)."""
    pts = c.get(f"/api/lookup?q={phone}").json()["patients"]
    return checkin(c, phone, patient_id=pts[0]["id"] if pts else None, **kw)
