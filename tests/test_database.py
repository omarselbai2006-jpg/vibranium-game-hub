"""Критерий 3. SQLite деректер қорын тестілеу."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.database import engine, write_engine
from app.models import Booking, BookingStatus, Computer, Game, User, Zone
from helpers import slot


def make_booking(user_id=2, computer_id=1, start=None, hours=2, **extra):
    start = start or slot()
    values = {
        "user_id": user_id,
        "computer_id": computer_id,
        "start_at": start,
        "end_at": start + timedelta(hours=hours),
        "hours": hours,
        "price_per_hour": 500,
        "total_price": 500 * hours,
    }
    return Booking(**values | extra)


def make_user(email="new@example.com"):
    return User(email=email, name="Жаңа", password_hash="x")


def test_connection(db):
    """SQLite қосылымы: WAL режимі және сыртқы кілттер қосулы"""
    assert db.scalar(text("SELECT 1")) == 1
    assert db.scalar(text("PRAGMA foreign_keys")) == 1
    assert db.scalar(text("PRAGMA journal_mode")) == "wal"


def test_integrity_check(db):
    """PRAGMA integrity_check қатесіз"""
    assert db.scalar(text("PRAGMA integrity_check")) == "ok"


def test_create_and_read(db):
    """Create және Read"""
    db.add(make_user())
    db.commit()
    db.expire_all()
    assert db.scalar(select(User.name).where(User.email == "new@example.com")) == "Жаңа"


def test_update(db):
    """Update"""
    db.get(Zone, 1).price_per_hour = 650
    db.commit()
    db.expire_all()
    assert db.get(Zone, 1).price_per_hour == 650


def test_delete(db):
    """Delete"""
    db.delete(db.get(Game, 1))
    db.commit()
    assert db.get(Game, 1) is None


def test_transaction_is_atomic(db):
    """Транзакция: екінші жазба қате болса, біріншісі де сақталмайды"""
    db.add(make_user("first@example.com"))
    db.flush()
    db.add(make_user("admin@example.com"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    assert db.scalar(select(User).where(User.email == "first@example.com")) is None


def test_rollback(db):
    """Rollback өзгерісті кері қайтарады"""
    db.get(Zone, 1).price_per_hour = 1
    db.flush()
    db.rollback()
    assert db.get(Zone, 1).price_per_hour == 500


def test_uncommitted_is_invisible(db):
    """Аяқталмаған транзакция басқа қосылымға көрінбейді"""
    db.add(make_user())
    db.flush()
    with Session(engine) as other:
        assert other.scalar(select(User).where(User.email == "new@example.com")) is None


def test_unique_email(db):
    """Email қайталанбайды"""
    db.add(make_user("player@example.com"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_unique_label(db):
    """Белсенді компьютер атауы қайталанбайды, архивтегісі кедергі емес"""
    copy = {"label": "S-01", "zone_id": 1, "cpu": "x", "gpu": "x", "ram_gb": 8, "monitor_hz": 60}
    db.add(Computer(**copy, is_archived=True))
    db.commit()
    db.add(Computer(**copy))
    with pytest.raises(IntegrityError):
        db.commit()


def test_foreign_keys(db):
    """Жоқ пайдаланушыға брон жазылмайды"""
    db.add(make_booking(user_id=9999))
    with pytest.raises(IntegrityError):
        db.commit()


def test_delete_restricted(db):
    """Броны бар пайдаланушыны базадан өшіруге болмайды"""
    db.add(make_booking())
    db.commit()
    with pytest.raises(IntegrityError):
        db.execute(text("DELETE FROM users WHERE id = 2"))


def test_relationships(db):
    """Кестелер байланысы: брон, компьютер, аймақ, пайдаланушы"""
    db.add(make_booking(computer_id=13))
    db.commit()
    booking = db.scalar(select(Booking))
    assert booking.computer.zone.slug == "pro"
    assert booking.user.email == "player@example.com"
    assert booking.user.bookings == [booking]


def test_check_constraints(db):
    """CHECK: соңы басынан ерте, рөл белгісіз болса, жазба қабылданбайды"""
    start = slot()
    db.add(make_booking(start=start, end_at=start - timedelta(hours=1)))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    with pytest.raises(IntegrityError):
        db.execute(text("UPDATE users SET role = 'root' WHERE id = 2"))


def test_double_booking_trigger(db):
    """Қосарлы брон: код тексерісін айналып өтсе де, триггер тоқтатады"""
    db.add(make_booking())
    db.commit()
    db.add(make_booking(user_id=1, start=slot() + timedelta(hours=1)))
    with pytest.raises(IntegrityError, match="booking_overlap"):
        db.commit()
    db.rollback()
    assert db.scalar(select(func.count()).select_from(Booking)) == 1


def test_trigger_on_update(db):
    """Тоқтатылған бронды бос емес уақытқа қайтару мүмкін емес"""
    db.add(make_booking(status=BookingStatus.CANCELLED))
    db.add(make_booking(user_id=1))
    db.commit()
    with pytest.raises(IntegrityError, match="booking_overlap"):
        db.execute(text("UPDATE bookings SET status = 'confirmed' WHERE status = 'cancelled'"))


def test_adjacent_bookings_allowed(db):
    """Бірі біткен сәтте басталатын брон қабылданады"""
    db.add(make_booking(hours=2))
    db.add(make_booking(user_id=1, start=slot() + timedelta(hours=2)))
    db.commit()
    assert db.scalar(select(func.count()).select_from(Booking)) == 2


def test_time_is_stored_in_utc(db):
    """Уақыт UTC түрінде сақталады, белдеусіз мән қабылданбайды"""
    start = datetime.fromisoformat("2030-01-01T17:00:00+05:00")
    db.add(make_booking(start=start))
    db.commit()
    db.expire_all()
    assert db.scalar(select(Booking.start_at)) == datetime(2030, 1, 1, 12, tzinfo=UTC)
    db.add(make_booking(computer_id=2, start=datetime(2030, 1, 1)))
    with pytest.raises(StatementError):
        db.commit()


def test_write_lock(db):
    """BEGIN IMMEDIATE: бір уақытта бір ғана жазушы"""
    db.execute(text("SELECT 1"))
    with Session(write_engine) as other, pytest.raises(Exception, match="locked"):
        other.connection(execution_options={"sqlite_immediate": False})
        other.execute(text("PRAGMA busy_timeout = 50"))
        other.execute(text("UPDATE zones SET price_per_hour = 1"))
