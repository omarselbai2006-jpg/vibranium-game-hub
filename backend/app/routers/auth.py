from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.models import Role, User
from app.schemas import (
    LoginIn,
    PasswordIn,
    ProfileIn,
    RegisterIn,
    SessionOut,
    UserOut,
    UserStatsOut,
)
from app.security import (
    COOKIE_NAME,
    CurrentUser,
    CurrentWriter,
    ReadDb,
    WriteDb,
    create_access_token,
    hash_password,
    login_throttle,
    verify_password,
)
from app.stats import user_stats

router = APIRouter(prefix="/api", tags=["Аккаунт"])


def _start_session(response: Response, user: User) -> SessionOut:
    settings = get_settings()
    token = create_access_token(user)
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.access_token_minutes * 60,
        httponly=True,
        samesite="strict",
        secure=settings.env == "production",
        path="/api",
    )
    return SessionOut(access_token=token, user=UserOut.model_validate(user))


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, response: Response, db: WriteDb) -> SessionOut:
    # Хештеу баяу, сондықтан db.add-тан, яғни жазу транзакциясынан бұрын орындалады.
    password_hash = hash_password(data.password)
    user = User(email=data.email, name=data.name, password_hash=password_hash, role=Role.USER)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Бұл email бұрын тіркелген") from error
    return _start_session(response, user)


@router.post("/auth/login")
def login(data: LoginIn, request: Request, response: Response, db: ReadDb) -> SessionOut:
    key = (request.client.host if request.client else "-", data.email)
    login_throttle.check(key)
    user = db.scalar(select(User).where(User.email == data.email))
    if not verify_password(data.password, user.password_hash if user else None) or user is None:
        login_throttle.fail(key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email немесе құпиясөз қате")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Аккаунт бұғатталған")
    login_throttle.reset(key)
    return _start_session(response, user)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/api", httponly=True, samesite="strict")


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.put("/me")
def update_profile(data: ProfileIn, user: CurrentWriter, db: WriteDb) -> UserOut:
    user.name, user.phone, user.avatar = data.name, data.phone, data.avatar
    db.commit()
    return UserOut.model_validate(user)


@router.put("/me/password")
def change_password(
    data: PasswordIn, response: Response, user: CurrentWriter, db: WriteDb
) -> SessionOut:
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Қазіргі құпиясөз қате")
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1
    db.commit()
    return _start_session(response, user)


@router.get("/me/stats")
def my_stats(user: CurrentUser, db: ReadDb) -> UserStatsOut:
    return user_stats(db, user)
