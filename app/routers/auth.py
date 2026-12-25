from fastapi import APIRouter, Depends, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.config import COOKIE_NAME, COOKIE_SECURE, JWT_EXPIRE_MINUTES
from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, TokenResponse, UserRegister, UserResponse
from app.services.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    register_viewer,
)

router = APIRouter(prefix="/api/auth", tags=["Auth"])


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=JWT_EXPIRE_MINUTES * 60,
        path="/",
    )


@router.post("/login", response_model=TokenResponse)
def api_login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = authenticate_user(db, payload.username, payload.password)
    token = create_access_token(user)
    _set_auth_cookie(response, token)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/token", response_model=TokenResponse)
def api_oauth2_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Endpoint kompatibel OAuth2 form untuk tombol Authorize di Swagger /docs."""
    user = authenticate_user(db, form_data.username, form_data.password)
    token = create_access_token(user)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def api_register(payload: UserRegister, db: Session = Depends(get_db)):
    return register_viewer(db, payload)


@router.post("/logout")
def api_logout(response: Response):
    response.delete_cookie(key=COOKIE_NAME, path="/", samesite="lax", secure=COOKIE_SECURE)
    return {"message": "Berhasil logout."}


@router.get("/me", response_model=UserResponse)
def api_me(current_user: User = Depends(get_current_user)):
    return current_user
