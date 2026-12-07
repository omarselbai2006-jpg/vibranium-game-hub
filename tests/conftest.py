"""Ортақ фикстуралар. Тесттер уақытша базада жүреді, backend/data/ бумасына тимейді."""

import json
import os
import secrets
import shutil
import tempfile
from pathlib import Path

WORKDIR = Path(tempfile.mkdtemp(prefix="vgh-tests-"))
DATABASE = WORKDIR / "test.db"
PASSWORD = f"Test{secrets.token_hex(6)}9"
os.environ |= {
    "VGH_ENV": "test",
    "VGH_SECRET_KEY": secrets.token_urlsafe(48),
    "VGH_DATABASE_URL": f"sqlite:///{DATABASE.as_posix()}",
    "VGH_DEMO_ADMIN_PASSWORD": PASSWORD,
    "VGH_DEMO_USER_PASSWORD": PASSWORD,
}

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app import seed  # noqa: E402
from app.database import engine, write_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import login_throttle  # noqa: E402

RESULTS = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" or (report.when == "setup" and not report.passed):
        title = (item.function.__doc__ or item.name).strip().splitlines()[0]
        if params := getattr(item, "callspec", None):
            # pytest кириллицаны \u049b түрінде жазады
            title += f" [{params.id.encode().decode('unicode_escape')}]"
        RESULTS.append(
            {
                "category": Path(item.fspath).stem.removeprefix("test_"),
                "name": item.name,
                "title": title,
                "outcome": "failed" if report.failed else report.outcome,
                "seconds": round(report.duration, 4),
                "http": getattr(item, "http_log", []),
                "message": str(report.longrepr)[-600:] if report.failed else None,
            }
        )
    elif report.when == "teardown" and report.failed and RESULTS:
        # Фикстура соңындағы тексеру де (мысалы, браузердегі JS қатесі) тест нәтижесіне кіреді.
        RESULTS[-1] |= {"outcome": "failed", "message": str(report.longrepr)[-600:]}


def pytest_sessionfinish():
    if target := os.environ.get("VGH_TEST_JSON"):
        Path(target).write_text(json.dumps(RESULTS, ensure_ascii=False), "utf-8")
    engine.dispose()
    shutil.rmtree(WORKDIR, ignore_errors=True)


@pytest.fixture(scope="session")
def template():
    """Миграциядан өткен база: 30 компьютер, екі аккаунт, брон жоқ."""
    seed.migrate()
    with Session(write_engine) as session:
        seed.seed_club(session)
        seed.seed_accounts(session)
        session.commit()
    engine.dispose()
    return shutil.copy(DATABASE, WORKDIR / "template.db")


@pytest.fixture
def database(template):
    """Әр тест таза базадан басталады."""
    engine.dispose()
    for suffix in ("-wal", "-shm"):
        Path(f"{DATABASE}{suffix}").unlink(missing_ok=True)
    shutil.copy(template, DATABASE)
    login_throttle.clear()
    yield
    engine.dispose()


@pytest.fixture
def db(database):
    with Session(write_engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client(database):
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def check(client, request):
    """Сұраныс жіберіп, кодын тексереді және QA кестесіне нақты нәтижені жазады."""
    log = request.node.http_log = []

    def send(method, url, expected, **kwargs):
        response = client.request(method, url, **kwargs)
        log.append(
            {
                "method": method,
                "endpoint": url,
                "expected": expected,
                "actual": response.status_code,
                "ms": round(response.elapsed.total_seconds() * 1000, 1),
            }
        )
        assert response.status_code == expected, response.text
        return response

    return send


def _login(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    client.cookies.clear()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin(client):
    return _login(client, "admin@example.com")


@pytest.fixture
def player(client):
    return _login(client, "player@example.com")
