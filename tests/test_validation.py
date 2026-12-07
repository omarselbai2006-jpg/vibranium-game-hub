"""Қате және шекаралық деректер."""

from datetime import timedelta

import pytest

from helpers import NEW_COMPUTER, booking, slot

REGISTER = {"name": "Ойыншы", "email": "valid@example.com", "password": "Qazaq2026"}


@pytest.mark.parametrize(
    "password", ["", "Ab1", "onlyletters", "1234567890", "a1" * 65],
    ids=["бос", "қысқа", "тек әріп", "тек сан", "тым ұзын"],
)  # fmt: skip
def test_weak_password(check, password):
    """Әлсіз құпиясөз қабылданбайды"""
    check("POST", "/api/auth/register", 422, json=REGISTER | {"password": password})


@pytest.mark.parametrize("email", ["", "abc", "a@b", "a b@example.com"])
def test_bad_email(check, email):
    """Қате email қабылданбайды"""
    errors = check("POST", "/api/auth/register", 422, json=REGISTER | {"email": email}).json()
    assert errors["errors"] == [{"field": "email", "message": "Email дұрыс емес"}]


def test_blank_name(check):
    """Бос орыннан тұратын есім қабылданбайды"""
    check("POST", "/api/auth/register", 422, json=REGISTER | {"name": "    "})


def test_role_cannot_be_injected(check):
    """Тіркелу кезінде role өрісін қосуға болмайды"""
    check("POST", "/api/auth/register", 422, json=REGISTER | {"role": "admin"})


@pytest.mark.parametrize("hours", [0, -1, 13, 1.5, "екі"])
def test_bad_duration(check, player, hours):
    """Ұзақтық 1–12 аралығындағы бүтін сан"""
    check("POST", "/api/bookings", 422, json=booking(hours=hours), headers=player)


@pytest.mark.parametrize(
    "shift",
    [timedelta(days=-2), timedelta(days=40), timedelta(minutes=10)],
    ids=["өткен уақыт", "30 күннен кейін", "30 минутқа еселі емес"],
)
def test_bad_start(check, player, shift):
    """Рұқсат етілмеген басталу уақыты 400 қайтарады"""
    data = booking() | {"start_at": (slot() + shift).isoformat()}
    check("POST", "/api/bookings", 400, json=data, headers=player)


def test_start_without_timezone(check, player):
    """Уақыт белдеуі жоқ мән қабылданбайды"""
    data = booking() | {"start_at": "2030-01-01T12:00:00"}
    body = check("POST", "/api/bookings", 422, json=data, headers=player).json()
    assert body["detail"] == "Уақыт белдеуін көрсетіңіз"


@pytest.mark.parametrize(
    "change", [{"label": "<b>"}, {"ram_gb": 0}, {"monitor_hz": 5000}, {"status": "broken"}]
)
def test_bad_computer(check, admin, change):
    """Компьютердің қате деректері қабылданбайды"""
    check("POST", "/api/admin/computers", 422, json=NEW_COMPUTER | change, headers=admin)


@pytest.mark.parametrize("price", [0, -100, 1_000_000])
def test_bad_price(check, admin, price):
    """Тариф оң әрі шектен аспайтын сан"""
    check("PUT", "/api/admin/zones/1", 422, json={"price_per_hour": price}, headers=admin)


def test_bad_profile(check, player):
    """Профильдегі қате телефон мен аватар"""
    data = {"name": "Ойыншы", "phone": "abc", "avatar": 99}
    body = check("PUT", "/api/me", 422, json=data, headers=player).json()
    assert {e["field"] for e in body["errors"]} == {"phone", "avatar"}


def test_extreme_values(check, player):
    """Тым үлкен id мен шеткі күн 500 емес, 422 қайтарады"""
    huge = 10**20
    check("GET", f"/api/computers/{huge}", 422)
    check("POST", "/api/bookings", 422, json=booking(huge), headers=player)
    check("GET", "/api/computers?start_at=9999-12-31T23:00:00Z&hours=12", 422)


def test_odd_timezone(check, player):
    """30 минуттық қадам UTC бойынша тексеріледі"""
    start = slot(2).strftime("%Y-%m-%dT%H:%M:%S") + "+05:45"
    check("POST", "/api/bookings", 400, json=booking() | {"start_at": start}, headers=player)
