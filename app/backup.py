"""Encrypted backups: SQLite online backup -> gzip -> AES-256-GCM.

File format (".kkb"): b"KKB1" | 12-byte nonce | ciphertext+tag. The header is authenticated as AAD.
BACKUP_KEY is 32 random bytes, base64 in .env.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import os
import sqlite3
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"KKB1"


def load_key(b64: str | None = None) -> bytes:
    b64 = b64 or os.environ.get("BACKUP_KEY", "")
    key = base64.b64decode(b64) if b64 else b""
    if len(key) != 32:
        raise RuntimeError("BACKUP_KEY must be 32 bytes, base64-encoded")
    return key


def encrypt(data: bytes, key: bytes) -> bytes:
    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, data, MAGIC)


def decrypt(blob: bytes, key: bytes) -> bytes:
    if blob[:4] != MAGIC:
        raise ValueError("not a Kakara backup file")
    return AESGCM(key).decrypt(blob[4:16], blob[16:], MAGIC)


def _slim(c: sqlite3.Connection) -> None:
    """Drop the Medex reference rows nobody has prescribed (~24,700 rows, ~99% of the file). They are public data
    and come back with scripts.load_medex; drugs used on a prescription stay, so every rx_items row still resolves."""
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='drugs'").fetchone():
        c.execute("DELETE FROM drugs WHERE id NOT IN (SELECT drug_id FROM rx_items WHERE drug_id IS NOT NULL)")
        c.commit()
        c.execute("VACUUM")


def snapshot(db_path: Path, slim: bool = True) -> bytes:
    """Consistent copy of a live WAL database via the sqlite3 online backup API (slim: without unused Medex rows)."""
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "snap.db"
        src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        dst = sqlite3.connect(out)
        with dst:
            src.backup(dst)
        src.close()
        dst.execute("PRAGMA journal_mode=DELETE")
        if slim:
            _slim(dst)
        dst.close()
        return out.read_bytes()


def make_backup(db_path: Path, key: bytes) -> bytes:
    return encrypt(gzip.compress(snapshot(db_path), 6), key)


def restore_bytes(blob: bytes, key: bytes) -> bytes:
    raw = gzip.decompress(decrypt(blob, key))
    if not raw.startswith(b"SQLite format 3\x00"):
        raise ValueError("decrypted payload is not a SQLite database")
    return raw


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()
