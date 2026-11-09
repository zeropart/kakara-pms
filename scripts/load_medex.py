#!/usr/bin/env python3
"""Load the Medex drug list (BDDrugBank v1.0.0) into the drugs table. Safe to re-run.

  python -m scripts.load_medex                 # download from Zenodo (76 MB) into $DATA_DIR/medex/
  python -m scripts.load_medex --zip PATH      # use an already-downloaded zip
  python -m scripts.load_medex --fallback      # use mockup/drugs.json (no dosage/indication text)

Existing drug ids are kept stable (matched on brand+strength+form+manufacturer) so prescriptions that
reference a drug_id stay linked after a re-run.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import text  # noqa: E402

from app import config  # noqa: E402
from app.db import init_engine  # noqa: E402

URL = "https://zenodo.org/records/20749707/files/BDDrugBank_v1.0.0_zenodo.zip?download=1"
FALLBACK = Path(__file__).resolve().parent.parent / "mockup" / "drugs.json"

_DROP = re.compile(r"\b(pharmaceuticals?|pharma|plc|ltd|limited|laboratories|laboratory|company|co|bangladesh|"
                   r"industries)\b\.?", re.I)


def short_mfr(m: str) -> str:
    m = (m or "").strip()
    m = re.sub(r"^the\s+", "", m, flags=re.I)
    m = _DROP.sub("", m)
    m = re.sub(r"[\s.,&()-]+$", "", re.sub(r"\s{2,}", " ", m)).strip(" .,")
    return m


def _price(v: str) -> str:
    v = (v or "").strip()
    if not v:
        return ""
    try:
        f = float(v)
        return str(int(f)) if f == int(f) else f"{f:g}"
    except ValueError:
        return v


def rows_from_zip(zpath: Path):
    csv.field_size_limit(1 << 30)
    with zipfile.ZipFile(zpath) as z:
        name = next(n for n in z.namelist() if n.endswith("medex_merged.csv"))
        with z.open(name) as fh:
            for r in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", newline="")):
                brand = (r.get("name") or "").strip()
                if not brand:
                    continue
                yield {"brand": brand, "strength": (r.get("strength") or "").strip(),
                       "form": (r.get("dosage_form") or "").strip(), "generic": (r.get("generic_name") or "").strip(),
                       "manufacturer": short_mfr(r.get("manufacturer") or ""), "unit_price": _price(r.get("unit_price")),
                       "dosage_text": (r.get("dosage") or "").strip(),
                       "indications_text": (r.get("indications") or "").strip()}


def rows_from_fallback(path: Path):
    for x in json.loads(path.read_text(encoding="utf-8")):
        yield {"brand": x[0], "strength": x[1], "form": x[2], "generic": x[3], "manufacturer": x[4],
               "unit_price": x[5] if len(x) > 5 else "", "dosage_text": "", "indications_text": ""}


def download(dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / "BDDrugBank_v1.0.0_zenodo.zip"
    if out.exists() and out.stat().st_size > 50_000_000:
        print(f"using cached {out}")
        return out
    tmp = out.with_suffix(".part")
    print(f"downloading {URL} …", flush=True)
    req = urllib.request.Request(URL, headers={"User-Agent": "kakara-pms/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    tmp.rename(out)
    return out


def load(rows, conn) -> dict:
    existing = {(r[1], r[2], r[3], r[4]): r[0] for r in
                conn.execute(text("SELECT id, brand, strength, form, manufacturer FROM drugs"))}
    seen, n_new, n_upd, n_dup = set(), 0, 0, 0
    for d in rows:
        key = (d["brand"], d["strength"], d["form"], d["manufacturer"])
        if key in seen:
            n_dup += 1
            continue
        seen.add(key)
        params = {**d, "brand_lc": d["brand"].lower()}
        if key in existing:
            conn.execute(text("UPDATE drugs SET generic=:generic, unit_price=:unit_price, dosage_text=:dosage_text, "
                              "indications_text=:indications_text, brand_lc=:brand_lc WHERE id=:id"),
                         {**params, "id": existing[key]})
            n_upd += 1
        else:
            conn.execute(text("INSERT INTO drugs (brand, brand_lc, strength, form, generic, manufacturer, unit_price, "
                              "dosage_text, indications_text) VALUES (:brand, :brand_lc, :strength, :form, :generic, "
                              ":manufacturer, :unit_price, :dosage_text, :indications_text)"), params)
            n_new += 1
    return {"inserted": n_new, "updated": n_upd, "duplicates_skipped": n_dup, "total": len(seen)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", type=Path)
    ap.add_argument("--fallback", action="store_true")
    a = ap.parse_args()
    eng = init_engine()
    src = "BDDrugBank v1.0.0 (medex_merged.csv)"
    if a.fallback:
        rows, src = rows_from_fallback(FALLBACK), "mockup/drugs.json (FALLBACK: no dosage/indication text)"
    else:
        try:
            rows = list(rows_from_zip(a.zip or download(config.DATA_DIR / "medex")))
        except Exception as e:  # network / corrupt zip
            print(f"!! Medex download/extract failed ({e}); falling back to {FALLBACK} — no dosage text, "
                  f"so dose suggestions will rely on clinic history only.", flush=True)
            rows, src = rows_from_fallback(FALLBACK), "mockup/drugs.json (FALLBACK)"
    with eng.begin() as conn:
        res = load(rows, conn)
    print(json.dumps({"source": src, **res}))


if __name__ == "__main__":
    main()
