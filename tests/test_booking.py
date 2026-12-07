"""Брондау жүйесінің сценарийлері."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

from app.models import Booking
from helpers import booking, slot
from test_database import make_booking


@pytest.mark.parametrize(
    ("computer_id", "hours", "price"),
    [(1, 1, 500), (13, 3, 2400), (25, 12, 18000)],
    ids=["STANDARD 1 сағ", "PRO 3 сағ", "VIP 12 сағ"],
)
def test_price(check, player, computer_id, hours, price):
    """Баға аймақ тарифі мен ұзақтықтан есептеледі"""
    data = booking(computer_id=computer_id, hours=hours)
    assert (
        check("POST", "/api/bookings", 201, json=data, headers=player).json()["total_price"]
        == price
    )


@pytest.mark.parametrize(
    ("hour", "hours", "expected"),
    [(11, 2, 409), (13, 1, 409), (10, 6, 409), (14, 1, 201), (11, 1, 201)],
    ids=["басы қиылысады", "ішінде", "толық жабады", "кейін жалғас", "бұрын жалғас"],
)
def test_overlap(check, player, admin, hour, hours, expected):
    """12:00–14:00 броны бар орынға екінші сұраныс"""
    check("POST", "/api/bookings", 201, json=booking(hour=12, hours=2), headers=player)
    check("POST", "/api/bookings", expected, json=booking(hour=hour, hours=hours), headers=admin)


def test_parallel_requests(client, player):
    """Он қатар сұраныстың тек біреуі ғана брон алады"""

    def send(_):
        return client.post("/api/bookings", json=booking(), headers=player).status_code

    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(send, range(10)))
    assert sorted(codes) == [201] + [409] * 9


def test_cancelled_slot_is_free(check, player, admin):
    """Тоқтатылған броннан кейін уақыт қайта босайды"""
    created = check("POST", "/api/bookings", 201, json=booking(), headers=player).json()
    check("DELETE", f"/api/bookings/{created['id']}", 204, headers=player)
    check("POST", "/api/bookings", 201, json=booking(), headers=admin)


def test_cancel_twice(check, player):
    """Бір броннан екі рет бас тартуға болмайды"""
    created = check("POST", "/api/bookings", 201, json=booking(), headers=player).json()
    check("DELETE", f"/api/bookings/{created['id']}", 204, headers=player)
    check("DELETE", f"/api/bookings/{created['id']}", 409, headers=player)


def test_started_booking(check, db, player, admin):
    """Басталған бронды ойыншы тоқтата алмайды, әкімші тоқтата алады"""
    started = datetime.now(UTC).replace(microsecond=0) - timedelta(minutes=30)
    db.add(make_booking(start=started))
    db.commit()
    check("DELETE", "/api/bookings/1", 409, headers=player)
    check("DELETE", "/api/admin/bookings/1", 204, headers=admin)
    check("DELETE", "/api/admin/bookings/99", 404, headers=admin)
    assert check("GET", "/api/admin/bookings", 200, headers=admin).json()[0]["phase"] == "cancelled"


def test_booking_limit(check, player):
    """Ойыншыда ең көбі бес алдағы брон болады"""
    for computer_id in range(1, 6):
        data = booking(computer_id=computer_id)
        check("POST", "/api/bookings", 201, json=data, headers=player)
    check("POST", "/api/bookings", 409, json=booking(computer_id=6), headers=player)


def test_maintenance_blocks_booking(check, player):
    """Техникалық қызметтегі орын брондалмайды"""
    check("POST", "/api/bookings", 409, json=booking(computer_id=8), headers=player)


def test_slot_availability(check, player):
    """Карта таңдалған уақыттағы бос орындарды көрсетеді"""
    check("POST", "/api/bookings", 201, json=booking(), headers=player)
    params = {"start_at": slot().isoformat(), "hours": 1}
    items = check("GET", "/api/computers", 200, params=params).json()
    state = {c["label"]: c["slot_available"] for c in items}
    assert (state["S-01"], state["S-02"], state["S-08"]) == (False, True, False)
    assert len(check("GET", "/api/computers/1/busy", 200).json()) == 1


def test_delete_computer_with_bookings(check, db, player, admin):
    """Алдағы броны бар компьютер жойылмайды, тарихы бары архивке өтеді"""
    created = check("POST", "/api/bookings", 201, json=booking(), headers=player).json()
    check("DELETE", "/api/admin/computers/1", 409, headers=admin)
    check("DELETE", f"/api/bookings/{created['id']}", 204, headers=player)
    check("DELETE", "/api/admin/computers/1", 204, headers=admin)
    check("GET", "/api/computers/1", 404)
    check("DELETE", "/api/admin/users/2", 409, headers=admin)
    assert db.get(Booking, created["id"]).computer.is_archived
