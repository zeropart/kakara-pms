#!/usr/bin/env python3
"""Download (or read), decrypt and restore a Kakara backup.

  python -m scripts.restore_backup --list                         # backups stored in Convex
  python -m scripts.restore_backup --latest  --out /data/restored.db
  python -m scripts.restore_backup --name kakara-2026-11-04T200000Z.db.gz.kkb --out /data/restored.db
  python -m scripts.restore_backup --file /backups/kakara-….kkb   --out /data/restored.db

Writes a verified SQLite file to --out (never overwrites the live database by itself). To put it live,
stop the app, move the old kakara.db (+ -wal/-shm) aside, move the restored file to kakara.db, start the app.
See README "Restore procedure".
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.backup import load_key, restore_bytes, sha256  # noqa: E402


def _req(path: str):
    url, secret = os.environ["CONVEX_URL"].rstrip("/"), os.environ["CONVEX_BACKUP_SECRET"]
    return urllib.request.urlopen(urllib.request.Request(url + path, headers={"X-Backup-Secret": secret}), timeout=300)


def list_remote() -> list[dict]:
    with _req("/backups") as r:
        return json.loads(r.read())["backups"]


def fetch(name: str) -> bytes:
    with _req("/backup?filename=" + urllib.parse.quote(name)) as r:
        blob, want = r.read(), r.headers.get("x-sha256")
    if want and sha256(blob) != want:
        raise SystemExit("checksum mismatch on download")
    return blob


def verify(path: Path) -> dict:
    c = sqlite3.connect(path)
    try:
        ok = c.execute("PRAGMA integrity_check").fetchone()[0]
        counts = {t: c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                  for t in ("patients", "visits", "rx_items", "users", "drugs", "audit_log")}
    finally:
        c.close()
    if ok != "ok":
        raise SystemExit(f"integrity check failed: {ok}")
    return counts


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--list", action="store_true")
    g.add_argument("--latest", action="store_true")
    g.add_argument("--name")
    g.add_argument("--file", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.list:
        for b in list_remote():
            print(f"{b['ts']}  {b['size']:>10}  {b['filename']}")
        return
    if not a.out:
        ap.error("--out is required")
    if a.out.exists():
        raise SystemExit(f"{a.out} exists; choose a new path")
    if a.file:
        blob = a.file.read_bytes()
    else:
        name = a.name or list_remote()[0]["filename"]
        print(f"downloading {name}", flush=True)
        blob = fetch(name)
    raw = restore_bytes(blob, load_key())
    a.out.write_bytes(raw)
    os.chmod(a.out, 0o600)
    print(json.dumps({"restored": str(a.out), "bytes": len(raw), "tables": verify(a.out)}))
    print("NOTE: backups keep only the medicines that were prescribed. After putting the restored database in place, "
          "reload the full Medex list:  run --rm tools python -m scripts.load_medex", flush=True)


if __name__ == "__main__":
    main()
