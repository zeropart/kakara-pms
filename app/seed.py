"""First-start seeding: admin user, advice presets (from the mockup), default settings."""
from __future__ import annotations

import os
import secrets

from sqlalchemy import func, select

from . import config
from .auth import hash_password
from .db import AdvicePreset, SessionLocal, Setting, User

ADVICE = [
    ("regular", "Take medicines regularly as prescribed", "নিয়ম মেনে নিয়মিত ওষুধ খান"),
    ("fluids", "Plenty of fluids and rest", "প্রচুর পানি ও তরল খাবার খান, বিশ্রাম নিন"),
    ("lowsugar", "Low-sugar diet", "চিনি ও মিষ্টি জাতীয় খাবার কম খান"),
    ("salt", "Reduce salt", "লবণ কম খান"),
    ("oily", "Avoid oily and spicy food", "তেল ও ঝাল খাবার এড়িয়ে চলুন"),
    ("walk", "Walk 30 minutes daily", "প্রতিদিন ৩০ মিনিট হাঁটুন"),
    ("sugarweekly", "Check blood sugar weekly", "সপ্তাহে একবার রক্তের সুগার মাপুন"),
    ("bpmorning", "Record BP every morning", "প্রতিদিন সকালে রক্তচাপ মেপে লিখে রাখুন"),
    ("hba1c", "Repeat HbA1c in 3 months", "৩ মাস পর আবার HbA1c পরীক্ষা করুন"),
    ("emptystomach", "Take on an empty stomach, 30 min before breakfast", "খালি পেটে, সকালের নাস্তার ৩০ মিনিট আগে খান"),
    ("dust", "Avoid dust and smoke", "ধুলা ও ধোঁয়া এড়িয়ে চলুন"),
    ("nosmoke", "No smoking", "ধূমপান করবেন না"),
    ("spacer", "Use the inhaler with a spacer", "স্পেসার দিয়ে ইনহেলার ব্যবহার করুন"),
    ("cold", "Avoid cold drinks", "ঠান্ডা পানীয় এড়িয়ে চলুন"),
    ("gargle", "Gargle with warm salt water", "কুসুম গরম লবণ-পানি দিয়ে গড়গড়া করুন"),
    ("safewater", "Drink boiled or safe water", "ফুটানো বা নিরাপদ পানি পান করুন"),
    ("wound", "Keep the wound clean and dry", "ক্ষত পরিষ্কার ও শুকনো রাখুন"),
    ("sleep", "Sleep 7–8 hours", "দিনে ৭–৮ ঘণ্টা ঘুমান"),
    ("feverreturn", "Return if fever persists beyond 3 days", "৩ দিনের বেশি জ্বর থাকলে আবার আসুন"),
    ("emergency", "Come immediately if breathing difficulty or chest pain", "শ্বাসকষ্ট বা বুকে ব্যথা হলে সাথে সাথে আসুন"),
]

DEFAULT_SETTINGS = {"vhp_name": "Kakara", "patient_code_prefix": "KKR", "doctor_name": "", "doctor_qualification": "", "next_patient_no": "1"}


def ensure_seed() -> None:
    with SessionLocal() as db:
        for k, v in DEFAULT_SETTINGS.items():
            if not db.get(Setting, k):
                db.add(Setting(key=k, value=v))
        if not db.scalar(select(func.count()).select_from(AdvicePreset)):
            for i, (k, en, bn) in enumerate(ADVICE):
                db.add(AdvicePreset(key=k, en=en, bn=bn, active=True, sort=i))
        if not db.scalar(select(User).where(User.role == "admin")):
            pw = os.environ.get("INITIAL_ADMIN_PASSWORD") or secrets.token_urlsafe(14)
            db.add(User(username="admin", password_hash=hash_password(pw), role="admin", display_name="Administrator",
                        qualification="", active=True, created_at=config.iso_now()))
            if not os.environ.get("INITIAL_ADMIN_PASSWORD"):
                try:
                    f = config.ADMIN_PASSWORD_FILE
                    f.parent.mkdir(parents=True, exist_ok=True)
                    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                    with os.fdopen(fd, "w") as fh:
                        fh.write(f"username: admin\npassword: {pw}\nChange it after the first sign-in (Admin > Account).\n")
                    os.chmod(f, 0o600)
                except OSError as e:  # still print it once below
                    print(f"[kakara] could not write {config.ADMIN_PASSWORD_FILE}: {e}", flush=True)
                print("=" * 60 + f"\n[kakara] FIRST START: admin user created.\n  username: admin\n  password: {pw}\n"
                      f"  (also written to {config.ADMIN_PASSWORD_FILE}, mode 600) — change it after signing in.\n"
                      + "=" * 60, flush=True)
        db.commit()
