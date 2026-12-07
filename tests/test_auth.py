"""Тіркелу, кіру, шығу, профиль."""

import pytest

from app.security import COOKIE_NAME
from conftest import PASSWORD
from helpers import booking

NEW_USER = {"name": "Жаңа ойыншы", "email": "Fresh@Example.com", "password": "Qazaq2026"}


def test_register_starts_session(check):
    """Тіркелген соң сессия бірден ашылады"""
    body = check("POST", "/api/auth/register", 201, json=NEW_USER).json()
    assert body["user"]["email"] == "fresh@example.com"
    assert body["user"]["role"] == "user"
    assert check("GET", "/api/me", 200).json()["name"] == "Жаңа ойыншы"


def test_register_duplicate(check):
    """Бір email екі рет тіркелмейді, регистр маңызды емес"""
    check("POST", "/api/auth/register", 201, json=NEW_USER)
    check("POST", "/api/auth/register", 409, json=NEW_USER | {"email": "FRESH@example.com"})


def test_login_and_logout(check):
    """Кіру мен шығу cookie арқылы жұмыс істейді"""
    body = {"email": "player@example.com", "password": PASSWORD}
    check("POST", "/api/auth/login", 200, json=body)
    check("GET", "/api/me", 200)
    check("POST", "/api/auth/logout", 204)
    check("GET", "/api/me", 401)


@pytest.mark.parametrize(
    ("email", "password"),
    [("player@example.com", "Wrong2026"), ("nobody@example.com", "Wrong2026")],
    ids=["қате құпиясөз", "жоқ email"],
)
def test_bad_login(check, email, password):
    """Қате кіру деректері бірдей хабарлама береді"""
    body = check("POST", "/api/auth/login", 401, json={"email": email, "password": password})
    assert body.json()["detail"] == "Email немесе құпиясөз қате"


def test_blocked_user(check, admin, player):
    """Бұғатталған пайдаланушы кіре де, әрекет жасай да алмайды"""
    blocked = {"role": "user", "is_active": False}
    check("PUT", "/api/admin/users/2", 200, json=blocked, headers=admin)
    check("GET", "/api/me", 403, headers=player)
    login = {"email": "player@example.com", "password": PASSWORD}
    check("POST", "/api/auth/login", 403, json=login)


def test_password_change_revokes_tokens(check, player, client):
    """Құпиясөз ауысқанда ескі токендер жарамсыз болады"""
    data = {"current_password": PASSWORD, "new_password": "Brand2026new"}
    fresh = check("PUT", "/api/me/password", 200, json=data, headers=player).json()
    client.cookies.clear()
    check("GET", "/api/me", 401, headers=player)
    check("GET", "/api/me", 200, headers={"Authorization": f"Bearer {fresh['access_token']}"})


def test_password_change_needs_current(check, player):
    """Қазіргі құпиясөз қате болса, ауыстыруға болмайды"""
    data = {"current_password": "Wrong2026", "new_password": "Brand2026new"}
    check("PUT", "/api/me/password", 400, json=data, headers=player)


def test_cookie_flags(client):
    """Сессия cookie-і HttpOnly және SameSite=Strict"""
    response = client.post(
        "/api/auth/login", json={"email": "player@example.com", "password": PASSWORD}
    )
    header = response.headers["set-cookie"].lower()
    assert header.startswith(COOKIE_NAME)
    assert "httponly" in header
    assert "samesite=strict" in header


def test_user_stats(check, player):
    """Жеке кабинет статистикасы брондардан есептеледі"""
    check("POST", "/api/bookings", 201, json=booking(computer_id=25, hours=3), headers=player)
    stats = check("GET", "/api/me/stats", 200, headers=player).json()
    assert stats == {
        "total_bookings": 1,
        "active_bookings": 1,
        "hours_played": 0,
        "total_spent": 4500,
        "favorite_zone": "VIBRANIUM VIP",
    }
