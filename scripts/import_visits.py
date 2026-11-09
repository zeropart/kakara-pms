#!/usr/bin/env python3
"""Import already-written prescriptions (e.g. from paper / an earlier system) from a JSON file. Idempotent:
a patient is matched on code (or phone + name), a visit on (patient, date). Keeps the original patient codes and bumps the
patient counter past them so codes are never reused.

  python -m scripts.import_visits /data/import/file.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import select  # noqa: E402

from app import config  # noqa: E402
from app.db import AuditLog, Patient, RxItem, SessionLocal, Setting, Visit, init_engine  # noqa: E402
from app.schemas import CHECK_KEYS  # noqa: E402
from app.seed import ensure_seed  # noqa: E402


def main(path: str) -> None:
    init_engine()
    ensure_seed()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    now = config.iso_now()
    res = {"patients_new": 0, "patients_existing": 0, "visits_new": 0, "visits_skipped": 0}
    with SessionLocal() as db:
        for pd in data["patients"]:
            phone = re.sub(r"\D", "", pd["phone"])
            p = db.scalar(select(Patient).where(Patient.patient_code == pd["code"])) or db.scalar(
                select(Patient).where(Patient.phone == phone, Patient.name == pd["name"]))
            if p:
                res["patients_existing"] += 1
            else:
                p = Patient(patient_code=pd["code"], phone=phone, name=pd["name"], age=pd.get("age"), sex=pd["sex"],
                            height_cm=pd.get("height_cm"), weight_kg=pd.get("weight_kg"),
                            history=pd.get("history", ""), guardian=pd.get("guardian", ""), created_at=now, updated_at=now)
                db.add(p); db.flush()
                res["patients_new"] += 1
            for vd in pd["visits"]:
                if db.scalar(select(Visit).where(Visit.patient_id == p.id, Visit.visit_date == vd["date"])):
                    res["visits_skipped"] += 1
                    continue
                if db.scalar(select(Visit).where(Visit.visit_date == vd["date"], Visit.serial == vd["serial"])):
                    raise SystemExit(f"serial {vd['serial']} on {vd['date']} is already taken")
                checks = {k: str(v) for k, v in (vd.get("checks") or {}).items() if k in CHECK_KEYS}
                v = Visit(patient_id=p.id, visit_date=vd["date"], serial=vd["serial"], status=vd.get("status", "printed"),
                          complaint=vd.get("complaint", ""), bp=vd.get("bp", ""), temp_f=vd.get("temp_f", ""),
                          pulse=vd.get("pulse", ""), rbs=vd.get("rbs", ""), checks=checks,
                          diagnosis=vd.get("diagnosis", ""), investigations=vd.get("investigations", []),
                          advice_keys=vd.get("advice_keys", []), advice_text=vd.get("advice_text", ""),
                          follow_up=vd.get("follow_up", ""), has_rx=True, created_at=now,
                          forwarded_at=now, prescribed_at=now,
                          printed_at=now if vd.get("status", "printed") == "printed" else None)
                for i, m in enumerate(vd.get("meds", [])):
                    v.rx_items.append(RxItem(position=i, name=m["name"], dose=m.get("dose", ""), freq=m.get("freq", ""),
                                             timing=m.get("timing", ""), days=m.get("days", "")))
                db.add(v); db.flush()
                db.add(AuditLog(ts=now, user_id=None, action="import", entity="visit", entity_id=v.id,
                                details={"serial": v.serial, "patient": p.patient_code, "source": Path(path).name}))
                res["visits_new"] += 1
        # never reuse an imported code number
        nums = [int(m.group(1)) for c in db.scalars(select(Patient.patient_code)) if (m := re.search(r"(\d+)$", c))]
        row = db.get(Setting, "next_patient_no")
        if nums and int(row.value) <= max(nums):
            row.value = str(max(nums) + 1)
        db.commit()
        res["next_patient_no"] = row.value
    print(json.dumps(res))


if __name__ == "__main__":
    main(sys.argv[1])
