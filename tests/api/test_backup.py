import gzip
import sqlite3

import pytest
from cryptography.exceptions import InvalidTag

from app.backup import decrypt, encrypt, load_key, make_backup, restore_bytes


def test_encrypt_decrypt_roundtrip():
    key = load_key("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
    blob = encrypt(b"hello", key)
    assert blob[:4] == b"KKB1" and b"hello" not in blob
    assert decrypt(blob, key) == b"hello"
    bad = bytearray(blob); bad[-1] ^= 1
    with pytest.raises(InvalidTag):
        decrypt(bytes(bad), key)
    with pytest.raises(InvalidTag):
        decrypt(blob, load_key("AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="))


def test_bad_key_rejected():
    with pytest.raises(RuntimeError):
        load_key("c2hvcnQ=")


def test_live_wal_snapshot_restore(tmp_path):
    db = tmp_path / "live.db"
    c = sqlite3.connect(db)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE t (x)")
    c.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(1000)])
    c.commit()  # data still (partly) in the WAL, connection open
    key = load_key("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
    raw = restore_bytes(make_backup(db, key), key)
    out = tmp_path / "restored.db"
    out.write_bytes(raw)
    assert sqlite3.connect(out).execute("SELECT count(*) FROM t").fetchone()[0] == 1000
    c.close()


def test_backup_drops_unprescribed_drugs(tmp_path):
    db = tmp_path / "live.db"
    c = sqlite3.connect(db)
    c.executescript("""CREATE TABLE drugs (id INTEGER PRIMARY KEY, brand TEXT, dosage_text TEXT);
        CREATE TABLE rx_items (id INTEGER PRIMARY KEY, drug_id INTEGER REFERENCES drugs(id), name TEXT);
        CREATE TABLE patients (id INTEGER PRIMARY KEY, name TEXT);""")
    c.executemany("INSERT INTO drugs VALUES (?,?,?)", [(i, f"B{i}", "x" * 2000) for i in range(1, 3001)])
    c.executemany("INSERT INTO rx_items VALUES (?,?,?)", [(1, 42, "Tab. B42"), (2, None, "free text")])
    c.execute("INSERT INTO patients VALUES (1, 'P')")
    c.commit()
    key = load_key("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
    blob = make_backup(db, key)
    out = tmp_path / "restored.db"
    out.write_bytes(restore_bytes(blob, key))
    r = sqlite3.connect(out)
    assert r.execute("SELECT id FROM drugs").fetchall() == [(42,)]
    assert r.execute("SELECT count(*) FROM rx_items").fetchone()[0] == 2
    assert r.execute("SELECT count(*) FROM patients").fetchone()[0] == 1
    assert r.execute("PRAGMA foreign_key_check").fetchall() == []
    assert len(blob) < 20_000                                    # vs ~6 MB of drug text in the live file
    assert c.execute("SELECT count(*) FROM drugs").fetchone()[0] == 3000   # live database untouched
