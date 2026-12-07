"""Критерий 5. Қорғаныс тексерулері."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import security
from app.config import Settings, get_settings
from app.main import app
from app.models import User
from app.timeutils import utcnow
from conftest import PASSWORD
from helpers import booking

ADMIN_ROUTES = [
    (method.upper(), path)
    for path, operations in app.openapi()["paths"].items()
    for method in operations
    if path.startswith(("/api/admin", "/api/qa")) and path != "/api/qa/summary"
]


def _url(path):
    for name in ("computer_id", "zone_id", "booking_id", "user_id"):
        path = path.replace(f"{{{name}}}", "1")
    return path.replace("{kind}", "pdf")


def _token(**changes):
    payload = {"sub": "1", "ver": 0, "exp": utcnow() + timedelta(hours=1)} | changes
    return jwt.encode(payload, get_settings().secret_key, algorithm="HS256")


def test_password_hashing(db):
    """Базада құпиясөз емес, Argon2id хеші сақталады"""
    stored = db.get(User, 1).password_hash
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored
    assert security.hash_password(PASSWORD) != security.hash_password(PASSWORD)


def test_admin_routes_anonymous(client):
    """Әкімші маршруттарының бәрі токенсіз 401 қайтарады"""
    codes = {f"{m} {p}": client.request(m, _url(p), json={}).status_code for m, p in ADMIN_ROUTES}
    assert len(codes) >= 15
    assert {k: v for k, v in codes.items() if v != 401} == {}


def test_admin_routes_player(client, player):
    """Ойыншы әкімші маршруттарының ешқайсысына өте алмайды"""
    codes = {
        f"{m} {p}": client.request(m, _url(p), json={}, headers=player).status_code
        for m, p in ADMIN_ROUTES
    }
    assert {k: v for k, v in codes.items() if v != 403} == {}


def test_foreign_booking(check, player, admin):
    """Бөтен бронға қол жеткізу 404 қайтарады (IDOR қорғанысы)"""
    created = check("POST", "/api/bookings", 201, json=booking(), headers=admin).json()
    check("DELETE", f"/api/bookings/{created['id']}", 404, headers=player)


def test_brute_force(check):
    """Бес қате әрекеттен кейін кіру уақытша шектеледі"""
    wrong = {"email": "player@example.com", "password": "Wrong2026"}
    for _ in range(5):
        check("POST", "/api/auth/login", 401, json=wrong)
    check("POST", "/api/auth/login", 429, json=wrong | {"password": PASSWORD})


@pytest.mark.parametrize(
    "token",
    [
        "garbage",
        _token(exp=utcnow() - timedelta(minutes=1)),
        _token()[:-4] + "AAAA",
        _token(ver=7),
        _token(sub="9999"),
        jwt.encode({"sub": "1", "ver": 0, "exp": 4102444800}, None, algorithm="none"),
    ],
    ids=["қоқыс", "мерзімі өткен", "қолтаңбасы бұзылған", "ескі нұсқа", "жоқ адам", "alg none"],
)
def test_invalid_tokens(check, token):
    """Жарамсыз JWT қабылданбайды"""
    check("GET", "/api/me", 401, headers={"Authorization": f"Bearer {token}"})


def test_sql_injection(check):
    """SQL инъекция жолдары кәдімгі мәтін ретінде өңделеді"""
    payload = "' OR 1=1 --"
    assert check("GET", "/api/games", 200, params={"search": payload}).json() == []
    assert check("GET", "/api/computers", 200, params={"zone": payload}).json() == []
    check("POST", "/api/auth/login", 422, json={"email": payload, "password": payload})


def test_password_never_returned(check):
    """422 жауабында енгізілген құпиясөз қайталанбайды"""
    secret = "secretwithoutdigits"
    data = {"name": "Ойыншы", "email": "x@example.com", "password": secret}
    response = check("POST", "/api/auth/register", 422, json=data)
    assert secret not in response.text


def test_no_hash_in_responses(client, admin):
    """API жауаптарында құпиясөз хеші жоқ"""
    for url in ("/api/me", "/api/admin/users", "/api/admin/bookings"):
        assert "argon2" not in client.get(url, headers=admin).text


def test_logs_have_no_secrets(client, caplog):
    """Логтарда құпиясөз бен токен жоқ"""
    caplog.set_level(logging.DEBUG)
    body = {"email": "player@example.com", "password": PASSWORD}
    token = client.post("/api/auth/login", json=body).json()["access_token"]
    client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert PASSWORD not in caplog.text
    assert token not in caplog.text


def test_internal_error_is_hidden(client, monkeypatch):
    """Ішкі қате кезінде клиентке техникалық мәлімет берілмейді"""

    def explode(_):
        raise RuntimeError("C:/secret/path")

    monkeypatch.setattr("app.routers.catalog.public_stats", explode)
    response = client.get("/api/stats")
    assert response.status_code == 500
    assert response.json() == {"detail": "Сервердің ішкі қатесі"}


def test_security_headers(client):
    """Қауіпсіздік тақырыптары әр жауапта бар"""
    headers = client.get("/api/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in headers["content-security-policy"]


def test_cors_unknown_origin(client):
    """Бөтен сайтқа CORS рұқсаты берілмейді"""
    response = client.get("/api/stats", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize(
    ("env", "host", "expected"),
    [
        ("test", "127.0.0.1", 403),
        ("development", "10.0.0.5", 403),
        ("development", "127.0.0.1", 404),
    ],
)
def test_runner_access(client, admin, monkeypatch, env, host, expected):
    """Тест іске қосу тек әзірлеу режимінде және осы компьютерден ашық"""
    monkeypatch.setattr(get_settings(), "env", env)
    local = TestClient(app, client=(host, 50000))
    # Тізімде жоқ тапсырма: рұқсат тексеруінен өтсе, 404 қайтады және ештеңе іске қосылмайды.
    response = local.post("/api/qa/runs", json={"task": "calc.exe"}, headers=admin)
    assert response.status_code == expected


def test_deleted_user_token(check, admin):
    """Жойылған адамның токені оның id-ін алған жаңа адамға жарамайды"""
    account = {"name": "Ойыншы", "password": PASSWORD}
    old = check("POST", "/api/auth/register", 201, json=account | {"email": "a@example.com"}).json()
    check("DELETE", f"/api/admin/users/{old['user']['id']}", 204, headers=admin)
    new = check("POST", "/api/auth/register", 201, json=account | {"email": "b@example.com"}).json()
    assert new["user"]["id"] == old["user"]["id"]
    old_token = {"Authorization": f"Bearer {old['access_token']}"}
    check("GET", "/api/me", 401, headers=old_token)


def test_secret_key_rules():
    """Қысқа кілт те, production режиміндегі бос кілт те қабылданбайды"""
    with pytest.raises(ValidationError):
        Settings(secret_key="short")
    with pytest.raises(ValidationError):
        Settings(env="production", secret_key="")


def test_parallel_hash_limit(monkeypatch):
    """Қатар кірулер жадты толтырмайды: бір мезетте ең көбі 4 хеш"""
    running, peak, lock = 0, 0, threading.Lock()

    class Hasher:
        def verify(self, *_):
            nonlocal running, peak
            with lock:
                running += 1
                peak = max(peak, running)
            time.sleep(0.02)
            with lock:
                running -= 1
            return True

    monkeypatch.setattr(security, "_hasher", Hasher())
    with ThreadPoolExecutor(20) as pool:
        results = list(pool.map(lambda _: security.verify_password("a", "b"), range(40)))
    assert all(results)
    assert peak == security.MAX_PARALLEL_HASHES
