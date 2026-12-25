from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import COOKIE_NAME, JWT_ALGORITHM, JWT_EXPIRE_MINUTES, JWT_SECRET_KEY
from app.database import get_db
from app.models import User, UserRole
from app.schemas import UserRegister
from app.services.interval import ConflictError, ForbiddenError, UnauthorizedError

BEARER_HEADERS = {"WWW-Authenticate": "Bearer"}

# auto_error=False agar endpoint dapat menerima token dari Bearer header MAUPUN HttpOnly cookie
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if len(raw) > 72:
        raise ValueError("Password maksimal 72 byte.")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    raw = plain_password.encode("utf-8")
    if len(raw) > 72:
        return False
    return bcrypt.checkpw(raw, password_hash.encode("utf-8"))


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError(
            "Sesi login sudah kedaluwarsa. Silakan login kembali.",
            headers=BEARER_HEADERS,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError(
            "Token autentikasi tidak valid.",
            headers=BEARER_HEADERS,
        ) from exc


def authenticate_user(db: Session, username: str, password: str) -> User:
    normalized = username.strip().lower()
    user = db.scalar(select(User).where(User.username == normalized))
    if not user or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Username atau password salah.", headers=BEARER_HEADERS)
    return user


def register_viewer(db: Session, payload: UserRegister) -> User:
    exists = db.scalar(select(User).where(User.username == payload.username))
    if exists:
        raise ConflictError(f"Username '{payload.username}' sudah digunakan.")
    user = User(
        username=payload.username,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=UserRole.VIEWER.value,  # Selalu viewer, abaikan segala upaya eskalasi
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"Username '{payload.username}' sudah digunakan.") from exc
    db.refresh(user)
    return user


def get_current_user(
    request: Request,
    bearer_token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Ambil user aktif dari header Bearer (prioritas) atau cookie HttpOnly."""
    token = bearer_token or request.cookies.get(COOKIE_NAME)
    if not token:
        raise UnauthorizedError("Silakan login terlebih dahulu.", headers=BEARER_HEADERS)

    payload = decode_access_token(token)
    try:
        user_id = int(payload.get("sub", ""))
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Payload token tidak valid.", headers=BEARER_HEADERS) from exc

    # Selalu verifikasi ke DB agar perubahan peran atau penghapusan akun langsung berlaku
    user = db.get(User, user_id)
    if not user:
        raise UnauthorizedError("Akun pengguna tidak ditemukan.", headers=BEARER_HEADERS)
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != UserRole.ADMIN.value:
        raise ForbiddenError("Akses ditolak. Tindakan ini hanya diizinkan untuk peran Admin.")
    return current_user
