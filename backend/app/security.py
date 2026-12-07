"""Құпиясөзді хештеу, JWT және рөлдерді тексеру."""

import threading
import time
from datetime import timedelta
from typing import Annotated, Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_read_db, get_write_db
from app.models import Role, User
from app.timeutils import utcnow

ALGORITHM = "HS256"
COOKIE_NAME = "vgh_session"

_hasher = PasswordHasher()
# Бір хеш 64 МБ жад алады. Шек болмаса, 40 қатар кіру 2,5 ГБ RAM толтырады.
MAX_PARALLEL_HASHES = 4
_hash_slots = threading.BoundedSemaphore(MAX_PARALLEL_HASHES)
# Бар және жоқ email үшін тексеру уақыты бірдей болуы керек (user enumeration қорғанысы).
_DUMMY_HASH = _hasher.hash("vibranium-timing-guard")


def hash_password(password: str) -> str:
    with _hash_slots:
        return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        with _hash_slots:
            matched = _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return matched and password_hash is not None


def create_access_token(user: User) -> str:
    settings = get_settings()
    now = utcnow()
    payload = {
        "sub": str(user.id),
        "ver": user.token_version,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(
            token,
            get_settings().secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub", "ver"]},
        )
    except jwt.PyJWTError:
        return None


def _extract_token(request: Request) -> str | None:
    scheme, _, value = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() == "bearer" and value:
        return value
    return request.cookies.get(COOKIE_NAME)


def authenticate_request(request: Request, db: Session) -> User:
    token = _extract_token(request)
    payload = decode_token(token) if token else None
    user = db.get(User, int(payload["sub"])) if payload else None
    if user is None or payload is None or payload["ver"] != user.token_version:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Жүйеге кіру қажет",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Аккаунт бұғатталған")
    return user


def _require_admin(user: User) -> User:
    if user.role != Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Бұл әрекет тек әкімшіге рұқсат етілген")
    return user


ReadDb = Annotated[Session, Depends(get_read_db)]
WriteDb = Annotated[Session, Depends(get_write_db)]


def _reader(request: Request, db: ReadDb) -> User:
    return authenticate_request(request, db)


def _writer(request: Request, db: WriteDb) -> User:
    return authenticate_request(request, db)


def _admin_reader(user: Annotated[User, Depends(_reader)]) -> User:
    return _require_admin(user)


def _admin_writer(user: Annotated[User, Depends(_writer)]) -> User:
    return _require_admin(user)


# *Writer нұсқалары пайдаланушыны сол сұраныстың жазу транзакциясында жүктейді.
CurrentUser = Annotated[User, Depends(_reader)]
CurrentWriter = Annotated[User, Depends(_writer)]
AdminUser = Annotated[User, Depends(_admin_reader)]
AdminWriter = Annotated[User, Depends(_admin_writer)]


class LoginThrottle:
    """Құпиясөзді таңдап алуға қарсы шектеу: IP пен email жұбы бойынша сәтсіз әрекеттер саны."""

    def __init__(self) -> None:
        self._failures: dict[tuple[str, str], list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: tuple[str, str]) -> list[float]:
        cutoff = time.monotonic() - get_settings().login_lock_seconds
        return [t for t in self._failures.get(key, []) if t > cutoff]

    def check(self, key: tuple[str, str]) -> None:
        with self._lock:
            recent = self._recent(key)
            if recent:
                self._failures[key] = recent
            else:
                self._failures.pop(key, None)
        if len(recent) >= get_settings().login_max_failures:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Сәтсіз әрекет тым көп. Бірнеше минуттан кейін қайталап көріңіз",
            )

    def fail(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures[key] = [*self._recent(key), time.monotonic()]

    def reset(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


login_throttle = LoginThrottle()
