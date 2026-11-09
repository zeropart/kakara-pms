"""SQLite (WAL) schema via SQLAlchemy 2.0."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import (Boolean, Float, ForeignKey, Index, Integer, LargeBinary, String, Text, inspect,
                        UniqueConstraint, create_engine, event)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker
from sqlalchemy.schema import CreateIndex, CreateTable
from sqlalchemy.types import TypeDecorator

from . import config


class JSONText(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect):
        return None if value is None else json.dumps(value, ensure_ascii=False)

    def process_result_value(self, value, dialect):
        return None if value is None else json.loads(value)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16))  # admin | doctor | assistant
    display_name: Mapped[str] = mapped_column(String(120), default="")
    qualification: Mapped[str] = mapped_column(String(200), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[str] = mapped_column(String(32))
    signature: Mapped[bytes | None] = mapped_column(LargeBinary)       # doctor's e-signature (PNG/JPEG)
    signature_mime: Mapped[str | None] = mapped_column(String(20))
    signature_updated: Mapped[str | None] = mapped_column(String(32))


class SessionRow(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[str] = mapped_column(String(32))
    expires_at: Mapped[float] = mapped_column(Float)


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_code: Mapped[str] = mapped_column(String(16), unique=True)
    phone: Mapped[str] = mapped_column(String(20), index=True)  # shared by family members
    name: Mapped[str] = mapped_column(String(120))
    age: Mapped[float | None] = mapped_column(Float)
    sex: Mapped[str] = mapped_column(String(1), default="F")
    height_cm: Mapped[float | None] = mapped_column(Float)
    weight_kg: Mapped[float | None] = mapped_column(Float)
    history: Mapped[str] = mapped_column(Text, default="")
    guardian: Mapped[str | None] = mapped_column(String(120), default="")   # e.g. "Mother: Rahima Begum"
    created_at: Mapped[str] = mapped_column(String(32))
    updated_at: Mapped[str] = mapped_column(String(32))
    visits: Mapped[list["Visit"]] = relationship(back_populates="patient")


class Visit(Base):
    __tablename__ = "visits"
    __table_args__ = (UniqueConstraint("patient_id", "visit_date"), UniqueConstraint("visit_date", "serial"),
                      Index("ix_visits_date_status", "visit_date", "status"))
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    visit_date: Mapped[str] = mapped_column(String(10))
    serial: Mapped[int] = mapped_column(Integer)
    complaint: Mapped[str] = mapped_column(Text, default="")
    bp: Mapped[str] = mapped_column(String(16), default="")
    temp_f: Mapped[str] = mapped_column(String(8), default="")
    pulse: Mapped[str] = mapped_column(String(8), default="")
    rbs: Mapped[str] = mapped_column(String(40), default="")
    muac: Mapped[str | None] = mapped_column(String(8), default="")   # mid-upper arm circumference, cm (front desk)
    status: Mapped[str] = mapped_column(String(16), default="waiting")
    checks: Mapped[dict | None] = mapped_column(JSONText)
    diagnosis: Mapped[str] = mapped_column(Text, default="")
    investigations: Mapped[list | None] = mapped_column(JSONText)
    advice_keys: Mapped[list | None] = mapped_column(JSONText)
    advice_text: Mapped[str] = mapped_column(Text, default="")
    follow_up: Mapped[str] = mapped_column(String(120), default="")
    has_rx: Mapped[bool] = mapped_column(Boolean, default=False)  # doctor saved at least a draft
    forwarded_at: Mapped[str | None] = mapped_column(String(32))
    prescribed_at: Mapped[str | None] = mapped_column(String(32))
    printed_at: Mapped[str | None] = mapped_column(String(32))
    printed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    prescribed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[str] = mapped_column(String(32))
    patient: Mapped[Patient] = relationship(back_populates="visits")
    rx_items: Mapped[list["RxItem"]] = relationship(order_by="RxItem.position", cascade="all, delete-orphan")


class RxItem(Base):
    __tablename__ = "rx_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(200))
    dose: Mapped[str] = mapped_column(String(120), default="")
    freq: Mapped[str] = mapped_column(String(60), default="")
    timing: Mapped[str] = mapped_column(String(40), default="")
    days: Mapped[str] = mapped_column(String(20), default="")
    drug_id: Mapped[int | None] = mapped_column(ForeignKey("drugs.id"), index=True)


class Drug(Base):
    __tablename__ = "drugs"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand: Mapped[str] = mapped_column(String(200))
    brand_lc: Mapped[str] = mapped_column(String(200), index=True)
    strength: Mapped[str] = mapped_column(String(200), default="")
    form: Mapped[str] = mapped_column(String(120), default="")
    generic: Mapped[str] = mapped_column(String(300), default="")
    manufacturer: Mapped[str] = mapped_column(String(200), default="")
    unit_price: Mapped[str] = mapped_column(String(40), default="")
    dosage_text: Mapped[str] = mapped_column(Text, default="")
    indications_text: Mapped[str] = mapped_column(Text, default="")


class AdvicePreset(Base):
    __tablename__ = "advice_presets"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    en: Mapped[str] = mapped_column(String(300))
    bn: Mapped[str] = mapped_column(String(300))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[str] = mapped_column(String(32), index=True)
    user_id: Mapped[int | None] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(40), default="")
    entity_id: Mapped[int | None] = mapped_column(Integer)
    details: Mapped[dict | None] = mapped_column(JSONText)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


_engine = None
SessionLocal = sessionmaker(expire_on_commit=False)


def init_engine(url: str | None = None):
    global _engine
    if url is None:
        config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{config.DB_PATH}"
    _engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 15})

    @event.listens_for(_engine, "connect")
    def _pragmas(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=15000")
        cur.close()

    SessionLocal.configure(bind=_engine)
    Base.metadata.create_all(_engine)
    _add_missing_columns(_engine)
    _drop_phone_unique(_engine)
    return _engine


def _add_missing_columns(eng) -> None:
    """Tiny forward-only migration: add columns that exist in the models but not yet in the database."""
    insp = inspect(eng)
    with eng.begin() as c:
        for table in Base.metadata.sorted_tables:
            have = {col["name"] for col in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have:
                    c.exec_driver_sql(f'ALTER TABLE {table.name} ADD COLUMN "{col.name}" '
                                      f'{col.type.compile(eng.dialect)}')


def _drop_phone_unique(eng) -> None:
    """Databases created before family numbers had UNIQUE(phone). SQLite cannot drop a column constraint, so
    rebuild the patients table once (ids are kept, so visits stay linked)."""
    raw = eng.raw_connection()
    try:
        cur = raw.cursor()
        uniq = [r[1] for r in cur.execute("PRAGMA index_list('patients')").fetchall() if r[2]]
        if not any([c[2] for c in cur.execute(f"PRAGMA index_info('{i}')").fetchall()] == ["phone"] for i in uniq):
            return
        t = Patient.__table__
        cols = ", ".join(f'"{c.name}"' for c in t.columns)
        ddl = str(CreateTable(t).compile(eng)).strip().replace("CREATE TABLE patients", "CREATE TABLE patients_new", 1)
        raw.commit()
        cur.execute("PRAGMA foreign_keys=OFF")
        cur.execute("BEGIN IMMEDIATE")
        cur.execute(ddl)
        cur.execute(f"INSERT INTO patients_new ({cols}) SELECT {cols} FROM patients")
        cur.execute("DROP TABLE patients")
        cur.execute("ALTER TABLE patients_new RENAME TO patients")
        for ix in t.indexes:
            cur.execute(str(CreateIndex(ix).compile(eng)))
        if cur.execute("PRAGMA foreign_key_check").fetchall():
            raise RuntimeError("foreign key check failed while rebuilding patients")
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        try:
            raw.cursor().execute("PRAGMA foreign_keys=ON")
        finally:
            raw.close()


def engine():
    return _engine
