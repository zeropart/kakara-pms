#!/usr/bin/env python3
"""Nightly backup: SQLite online backup -> gzip -> AES-256-GCM -> $BACKUP_DIR (keep 30) -> Convex.

Run inside the app container:  docker compose run --rm app python -m scripts.backup
Exit code 0 = local file written AND uploaded; 2 = local file written, upload failed; 1 = failed.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config  # noqa: E402
from app.backup import load_key, make_backup, sha256  # noqa: E402

KEEP = 30


def upload(blob: bytes, filename: str) -> dict:
    url, secret = os.environ.get("CONVEX_URL", "").rstrip("/"), os.environ.get("CONVEX_BACKUP_SECRET", "")
    if not url or not secret:
        raise RuntimeError("CONVEX_URL / CONVEX_BACKUP_SECRET not set")
    req = urllib.request.Request(f"{url}/backup", data=blob, method="POST", headers={
        "X-Backup-Secret": secret, "X-Filename": filename, "X-Sha256": sha256(blob),
        "Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def prune(d: Path, keep: int = KEEP) -> list[str]:
    files = sorted(d.glob("kakara-*.db.gz.kkb"))
    gone = files[:-keep] if len(files) > keep else []
    for f in gone:
        f.unlink()
    return [f.name for f in gone]


def main() -> int:
    key = load_key()
    config.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
    name = f"kakara-{stamp}.db.gz.kkb"
    blob = make_backup(config.DB_PATH, key)
    out = config.BACKUP_DIR / name
    tmp = out.with_suffix(".part")
    tmp.write_bytes(blob)
    os.chmod(tmp, 0o600)
    tmp.rename(out)
    pruned = prune(config.BACKUP_DIR)
    res = {"file": str(out), "size": len(blob), "sha256": sha256(blob), "pruned": pruned}
    try:
        res["convex"] = upload(blob, name)
        code = 0
    except Exception as e:
        res["convex_error"] = str(e)
        code = 2
    print(json.dumps(res), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
