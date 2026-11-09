"""Password hashing, server-side sessions in a signed cookie, role guards, login rate limit."""
from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeSerializer
from passlib.context import CryptContext

from . import config
from .db import SessionLocal, SessionRow, User

pwd = CryptContext(schemes=["argon2"], deprecated="auto")
COOKIE = "kk_session"


def hash_password(p: str) -> str:
    return pwd.hash(p)


def verify_password(p: str, h: str) -> bool:
    try:
        return pwd.verify(p, h)
    except Exception:
        return False


_DUMMY_HASH = None


def dummy_verify(p: str) -> None:
    """Spend the same time as a real verify so unknown usernames are not distinguishable by timing."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = pwd.hash(secrets.token_hex(8))
    verify_password(p, _DUMMY_HASH)


def _signer() -> URLSafeSerializer:
    return URLSafeSerializer(config.SECRET_KEY, salt="kakara-session")


def create_session(db, user: User, response: Response) -> None:
    sid = secrets.token_urlsafe(32)
    db.add(SessionRow(id=sid, user_id=user.id, created_at=config.iso_now(),
                      expires_at=time.time() + config.SESSION_HOURS * 3600))
    db.flush()
    response.set_cookie(COOKIE, _signer().dumps(sid), max_age=config.SESSION_HOURS * 3600,
                        httponly=True, samesite="lax", secure=config.COOKIE_SECURE, path="/")


def destroy_session(db, request: Request, response: Response) -> None:
    sid = _read_sid(request)
    if sid:
        db.query(SessionRow).filter(SessionRow.id == sid).delete()
    response.delete_cookie(COOKIE, path="/")


def _read_sid(request: Request) -> str | None:
    raw = request.cookies.get(COOKIE)
    if not raw:
        return None
    try:
        return _signer().loads(raw)
    except BadSignature:
        return None


def get_db():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def current_user_optional(request: Request, db=Depends(get_db)) -> User | None:
    sid = _read_sid(request)
    if not sid:
        return None
    row = db.get(SessionRow, sid)
    if not row or row.expires_at < time.time():
        if row:
            db.delete(row)
        return None
    user = db.get(User, row.user_id)
    if not user or not user.active:
        return None
    return user


def current_user(user: User | None = Depends(current_user_optional)) -> User:
    if user is None:
        raise HTTPException(401, "Not signed in")
    return user


def require(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Not allowed for your role")
        return user
    return dep


class RateLimiter:
    """Sliding-window limiter, in memory (single uvicorn worker)."""

    def __init__(self, limit: int, window: float):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def _trim(self, key: str, t: float) -> deque:
        q = self.hits[key]
        while q and q[0] <= t - self.window:
            q.popleft()
        return q

    def blocked(self, key: str) -> bool:
        with self.lock:
            return len(self._trim(key, time.monotonic())) >= self.limit

    def hit(self, key: str) -> None:
        with self.lock:
            self._trim(key, time.monotonic()).append(time.monotonic())

    def reset(self):
        with self.lock:
            self.hits.clear()


login_limiter = RateLimiter(5, 60)  # 5 failed sign-ins per minute per IP


def client_ip(request: Request) -> str:
    # Only trust X-Real-IP when a reverse proxy we control sets it (TRUST_PROXY=1); otherwise it is spoofable.
    if config.TRUST_PROXY and request.headers.get("x-real-ip"):
        return request.headers["x-real-ip"]
    return request.client.host if request.client else "?"
