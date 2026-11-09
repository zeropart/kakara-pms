"""Request validation (pydantic v2)."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

FREE = dict(max_length=2000)


def _num_or_blank(v: str, lo: float, hi: float, name: str) -> str:
    v = (v or "").strip()
    if not v:
        return ""
    try:
        x = float(v)
    except ValueError:
        raise ValueError(f"{name} must be a number")
    if not lo <= x <= hi:
        raise ValueError(f"{name} out of range")
    return v


class Login(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=200)


class PatientIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    age: float = Field(ge=0, le=130)
    sex: Literal["M", "F", "O"]
    height_cm: float | None = Field(default=None, ge=20, le=260)
    weight_kg: float | None = Field(default=None, ge=1, le=400)
    history: str = Field(default="", **FREE)
    guardian: str = Field(default="", max_length=120)

    @field_validator("guardian")
    @classmethod
    def strip_guardian(cls, v):
        return (v or "").strip()

    @field_validator("name")
    @classmethod
    def strip_name(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("name is required")
        return v


class VisitDeskIn(BaseModel):
    complaint: str = Field(min_length=1, **FREE)
    bp: str = Field(default="", max_length=16)
    temp_f: str = Field(default="", max_length=8)
    pulse: str = Field(default="", max_length=8)
    rbs: str = Field(default="", max_length=40)  # free text, e.g. "FBS - 10, 2HABF - 9.1"
    muac: str = Field(default="", max_length=8)  # cm

    @field_validator("muac")
    @classmethod
    def v_muac(cls, v):
        return _num_or_blank(v, 5, 60, "MUAC")

    @field_validator("complaint")
    @classmethod
    def strip_c(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("chief complaint is required")
        return v

    @field_validator("bp")
    @classmethod
    def v_bp(cls, v):
        v = (v or "").strip()
        if v and not re.fullmatch(r"\d{2,3}\s*/\s*\d{2,3}", v):
            raise ValueError("BP must look like 120/80")
        return v.replace(" ", "")

    @field_validator("temp_f")
    @classmethod
    def v_temp(cls, v):
        return _num_or_blank(v, 80, 115, "Temperature")

    @field_validator("pulse")
    @classmethod
    def v_pulse(cls, v):
        return _num_or_blank(v, 20, 250, "Pulse")

    @field_validator("rbs")
    @classmethod
    def v_rbs(cls, v):
        return (v or "").strip()


class CheckIn(PatientIn, VisitDeskIn):
    phone: str = Field(default="", max_length=20)   # "" = patient has no phone
    patient_id: int | None = None   # existing patient picked from the list; None = register a new one

    @field_validator("phone")
    @classmethod
    def digits(cls, v):
        d = re.sub(r"\D", "", v or "")
        if d and not 6 <= len(d) <= 15:
            raise ValueError("phone needs 6-15 digits")
        return d


class DeskEdit(PatientIn, VisitDeskIn):
    pass


class MedIn(BaseModel):
    name: str = Field(max_length=200)
    dose: str = Field(default="", max_length=120)
    freq: str = Field(default="", max_length=60)
    timing: str = Field(default="", max_length=40)
    days: str = Field(default="", max_length=20)
    drug_id: int | None = None


CHECK_KEYS = ["anaemia", "jaundice", "dehydration", "gland", "oedema", "rr", "muac", "lung", "others",
              "dm", "htn", "arthritic", "skin"]


class RxIn(BaseModel):
    checks: dict[str, str] = Field(default_factory=dict)
    diagnosis: str = Field(default="", **FREE)
    meds: list[MedIn] = Field(default_factory=list, max_length=40)
    investigations: list[str] = Field(default_factory=list, max_length=60)
    advice_keys: list[str] = Field(default_factory=list, max_length=60)
    advice_text: str = Field(default="", **FREE)
    follow_up: str = Field(default="", max_length=120)
    send: bool = False

    @field_validator("checks")
    @classmethod
    def v_checks(cls, v):
        out = {}
        for k, val in v.items():
            if k in CHECK_KEYS:
                out[k] = str(val)[:200].strip()
        return out

    @field_validator("investigations")
    @classmethod
    def v_inv(cls, v):
        seen, out = set(), []
        for x in v:
            x = str(x).strip()[:120]
            if x and x not in seen:
                seen.add(x); out.append(x)
        return out


class NotesIn(BaseModel):
    complaint: str | None = Field(default=None, max_length=2000)
    history: str | None = Field(default=None, max_length=2000)


_SIG_RE = re.compile(r"^data:image/(png|jpeg);base64,([A-Za-z0-9+/=\s]+)$")
SIG_MAX = 300_000


def parse_signature(v: str) -> tuple[bytes, str]:
    """data:image/png|jpeg;base64,... -> (bytes, mime). Checks the real file header, not just the label."""
    import base64
    m = _SIG_RE.match(v or "")
    if not m:
        raise ValueError("signature must be a PNG or JPEG image")
    raw = base64.b64decode(m.group(2))
    if len(raw) > SIG_MAX:
        raise ValueError("signature image is too large (max 300 KB)")
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return raw, "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return raw, "image/jpeg"
    raise ValueError("signature must be a PNG or JPEG image")


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-z0-9._-]+$")
    password: str = Field(min_length=8, max_length=200)
    role: Literal["doctor", "assistant"]
    display_name: str = Field(min_length=1, max_length=120)
    qualification: str = Field(default="", max_length=200)
    signature: str | None = Field(default=None, max_length=420_000)  # data URL

    @field_validator("signature")
    @classmethod
    def v_sig(cls, v):
        if v:
            parse_signature(v)
        return v or None


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    qualification: str | None = Field(default=None, max_length=200)
    role: Literal["doctor", "assistant"] | None = None
    active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=200)
    signature: str | None = Field(default=None, max_length=420_000)  # data URL; "" removes it

    @field_validator("signature")
    @classmethod
    def v_sig(cls, v):
        if v:
            parse_signature(v)
        return v


class SettingsIn(BaseModel):
    vhp_name: str = Field(min_length=1, max_length=80)
    patient_code_prefix: str = Field(default="KKR", min_length=1, max_length=8, pattern=r"^[A-Z0-9]+$")
    doctor_name: str = Field(default="", max_length=120)
    doctor_qualification: str = Field(default="", max_length=200)


class AdviceItem(BaseModel):
    key: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9_-]+$")
    en: str = Field(min_length=1, max_length=300)
    bn: str = Field(min_length=1, max_length=300)
    active: bool = True


class AdviceList(BaseModel):
    items: list[AdviceItem] = Field(max_length=200)


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(min_length=8, max_length=200)
