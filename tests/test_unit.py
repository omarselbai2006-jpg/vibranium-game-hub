"""Бизнес-ережелер мен QA модулінің unit тесттері. HTTP қолданылмайды."""

import json
import sys
import threading
import time
from datetime import UTC, date, datetime, timedelta

import pytest
from docx import Document
from fastapi import HTTPException

from app import bookings
from app.models import Booking, Computer
from app.qa import report, report_content, runner, summary
from app.qa.tasks import Stage
from app.security import hash_password, verify_password
from app.seed import seed
from app.stats import admin_stats, period_starts, public_stats

NOW = datetime(2026, 12, 8, 12, 10, tzinfo=UTC)


def booked(start_hour, end_hour, status="confirmed"):
    day = NOW.replace(minute=0)
    return Booking(
        start_at=day.replace(hour=start_hour), end_at=day.replace(hour=end_hour), status=status
    )


def test_booking_price():
    """Баға формуласы"""
    assert bookings.booking_price(800, 3) == 2400
    with pytest.raises(ValueError):
        bookings.booking_price(800, 0)


@pytest.mark.parametrize(
    ("start", "end", "overlap"), [(9, 12, False), (9, 13, True), (13, 14, True), (15, 16, False)]
)
def test_periods_overlap(start, end, overlap):
    """Аралықтардың қиылысуы: 12–15 пен басқа аралық"""
    a, b = booked(12, 15), booked(start, end)
    assert bookings.periods_overlap(a.start_at, a.end_at, b.start_at, b.end_at) is overlap


@pytest.mark.parametrize(
    ("item", "phase"),
    [
        (booked(13, 14), "upcoming"),
        (booked(12, 14), "active"),
        (booked(9, 11), "completed"),
        (booked(13, 14, "cancelled"), "cancelled"),
    ],
    ids=["алда", "жүріп жатыр", "аяқталды", "тоқтатылды"],
)
def test_booking_phase(item, phase):
    """Бронның кезеңі уақыттан есептеледі"""
    assert bookings.booking_phase(item, NOW) == phase


@pytest.mark.parametrize(
    ("manual", "items", "expected"),
    [
        ("available", [], "free"),
        ("available", [booked(12, 14)], "occupied"),
        ("available", [booked(14, 15)], "reserved"),
        ("available", [booked(18, 19)], "free"),
        ("occupied", [], "occupied"),
        ("maintenance", [booked(12, 14)], "maintenance"),
    ],
)
def test_live_status(manual, items, expected):
    """Картадағы төрт түс"""
    assert bookings.live_status(Computer(status=manual), items, NOW)[0] == expected


def test_walk_in_hold():
    """Қонақ отырған орын бір сағатқа ғана ұсталады"""
    computer = Computer(status="occupied")
    soon, later = NOW + timedelta(minutes=20), NOW + timedelta(hours=2)
    assert not bookings.slot_is_free(computer, [], soon, 1, NOW)
    assert bookings.slot_is_free(computer, [], later, 1, NOW)


def test_validate_start():
    """Басталу уақытының ережелері"""
    bookings.validate_start(NOW.replace(minute=30), NOW)
    for bad in (NOW.replace(minute=0), NOW.replace(minute=45), NOW.replace(minute=0, year=2027)):
        with pytest.raises(HTTPException):
            bookings.validate_start(bad, NOW)


def test_period_starts():
    """Статистика кезеңдері жыл ауысуын дұрыс өтеді"""
    assert period_starts("month", date(2026, 2, 10))[0] == date(2025, 9, 1)
    assert period_starts("week", date(2026, 12, 8))[-1] == date(2026, 12, 7)
    assert len(period_starts("day", date(2026, 12, 8))) == 14


def test_verify_password():
    """Хеш тексеру, бүлінген хеш те қате шығармайды"""
    hashed = hash_password("Qazaq2026")
    assert verify_password("Qazaq2026", hashed)
    assert not verify_password("qazaq2026", hashed)
    assert not verify_password("Qazaq2026", "broken")
    assert not verify_password("vibranium-timing-guard", None)


def test_seed_is_repeatable(db):
    """Seed екі рет іске қосылса да, деректер қайталанбайды"""
    db.close()
    seed(load_users=1)
    first = public_stats(db)
    db.close()
    seed()
    assert public_stats(db) == first
    assert (first.total, first.occupied, first.reserved) == (30, 8, 4)
    stats = admin_stats(db, "month")
    assert sum(p.visits for p in stats.series) == stats.visits > 500


@pytest.fixture
def runs_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "RUNS_DIR", tmp_path)
    return tmp_path


def test_run_command_output():
    """Команда шығысы мен коды алынады"""
    lines = []
    argv = [sys.executable, "-c", "print('сәлем'); raise SystemExit(3)"]
    assert runner.run_command(argv, lines.append, threading.Event(), 20, {}) == 3
    assert lines == ["сәлем"]


def test_run_command_timeout():
    """Ұзақ процесс уақыты біткенде тоқтатылады"""
    argv = [sys.executable, "-c", "import time; time.sleep(60)"]
    with pytest.raises(TimeoutError):
        runner.run_command(argv, print, threading.Event(), 1, {})


def test_runner_lifecycle(runs_dir, monkeypatch):
    """Бір уақытта бір тапсырма, тоқтату және нәтиже файлы"""

    def slow(_categories, _coverage, _log, cancel, _tmp):
        cancel.wait(10)
        raise runner.Cancelled

    monkeypatch.setattr(runner, "run_pytest", slow)
    worker = runner.Runner()
    assert not worker.cancel()
    assert worker.start("unit")
    assert not worker.start("api")
    assert worker.cancel()
    deadline = time.monotonic() + 5
    while worker.busy and time.monotonic() < deadline:
        time.sleep(0.02)
    assert worker.state()["last_status"] == "cancelled"
    assert summary.load_runs()[0]["status"] == "cancelled"


def test_execute_statuses(runs_dir, monkeypatch):
    """Сәтсіз тест failed, күтпеген тоқтау error күйін береді"""
    monkeypatch.setattr(runner, "run_pytest", lambda *_: {"cases": [{"outcome": "failed"}]})
    assert runner.execute("unit", print, threading.Event())["status"] == "failed"

    def crash(*_):
        raise RuntimeError("pytest 4 кодымен тоқтады")

    monkeypatch.setattr(runner, "run_pytest", crash)
    result = runner.execute("unit", print, threading.Event())
    assert (result["status"], result["error"]) == ("error", "pytest 4 кодымен тоқтады")


def test_run_bandit(tmp_path):
    """Bandit нәтижесі қауіп деңгейлеріне бөлінеді"""
    result = runner.run_bandit(print, threading.Event(), tmp_path)
    assert result["lines"] > 500
    assert result["high"] == 0


def test_parse_coverage():
    """Қамту: QA модулі бизнес-логикаға кірмейді"""

    def item(total, covered):
        return {
            "summary": {
                "num_statements": total,
                "covered_lines": covered,
                "percent_covered": covered / total * 100,
            }
        }

    data = {
        "files": {
            "backend\\app\\stats.py": item(10, 9),
            "backend\\app\\qa\\runner.py": item(10, 1),
        },
        "totals": {"percent_covered": 50},
    }
    result = runner.parse_coverage(data)
    assert (result["total"], result["business"]) == (50, 90)


def test_parse_locust(tmp_path):
    """Locust CSV файлынан P95, қате пайызы және ресурстар алынады"""
    (tmp_path / "x_stats.csv").write_text(
        "Type,Name,Request Count,Failure Count,Average Response Time,Max Response Time,"
        "Average Content Size,Requests/s,50%,95%\n"
        "GET,/api/stats,200,4,20,90,1024,10,15,60\n"
        ",Aggregated,200,4,20,90,1024,10,15,60\n"
    )
    (tmp_path / "x_stats_history.csv").write_text(
        "Timestamp,User Count,Name,Requests/s,50%,95%\n"
        "100,0,Aggregated,0,N/A,N/A\n"
        "101,5,Aggregated,10,15,60\n"
    )
    samples = [{"t": 101, "cpu": 30.0, "ram": 90.0}]
    result = runner.parse_locust(tmp_path / "x", Stage(5, 60), samples)
    assert (result["error_percent"], result["p95_ms"], result["cpu_max"]) == (2.0, 60, 30.0)
    assert result["throughput_kbs"] == 10
    assert not result["passed"]
    assert result["series"][1]["cpu"] == 30.0


def test_empty_summary(runs_dir):
    """Тест іске қосылмаса, нәтиже ойдан шығарылмайды"""
    result = summary.build_summary()
    assert result["tests"]["total"] == 0
    assert result["tests"]["pass_rate"] is None
    assert [c["status"] for c in result["criteria"][1:6]] == ["missing"] * 5
    assert sum(c["max_points"] for c in result["criteria"]) == 100


def test_ci_status_without_git(monkeypatch, tmp_path):
    """GitHub қосылмаса, build күйі көрсетілмейді"""
    monkeypatch.setattr(summary, "_ci_cache", None)
    monkeypatch.setattr(summary, "ROOT", tmp_path)
    status = summary.ci_status()
    assert (status["connected"], status["last_run"]) == (False, None)
    monkeypatch.setattr(summary, "_ci_cache", None)


def test_report_without_results(runs_dir, monkeypatch, tmp_path):
    """Есеп нәтиже болмаса да жасалады және сан ойдан қоспайды"""
    monkeypatch.setattr(report, "REPORTS", tmp_path)
    report.build_reports()
    assert (tmp_path / "report.pdf").read_bytes().startswith(b"%PDF")
    text = "\n".join(p.text for p in Document(tmp_path / "report.docx").paragraphs)
    assert all(title in text for title in report_content.SECTIONS)
    assert "Жүктемелік тест әлі іске қосылмаған" in text


def test_broken_run_is_reported(runs_dir):
    """Соңғы іске қосу қатемен тоқтаса, бұл жасырылмайды"""
    run = {"task": "api", "title": "REST API", "started_at": NOW.isoformat(), "seconds": 1}
    case = {
        "category": "api",
        "name": "t",
        "title": "t",
        "outcome": "passed",
        "seconds": 1,
        "http": [],
    }
    old = run | {"id": "1-api", "status": "passed", "cases": [case]}
    new = run | {"id": "2-api", "status": "error", "error": "pytest 2 кодымен тоқтады"}
    for item in (old, new):
        (runs_dir / f"{item['id']}.json").write_text(json.dumps(item), "utf-8")
    result = summary.build_summary()
    assert result["tests"]["total"] == 1
    assert "pytest 2" in result["warnings"][0]
