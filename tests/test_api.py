"""Критерий 2. REST API интеграциялық тесттері."""

from helpers import NEW_COMPUTER, booking


def test_health(check):
    """Сервер жұмыс істеп тұр"""
    assert check("GET", "/api/health", 200).json() == {"status": "ok"}


def test_computers_list(check):
    """Компьютерлер тізімі: 30 орын, 12/12/6"""
    items = check("GET", "/api/computers", 200).json()
    zones = [c["zone"]["slug"] for c in items]
    assert [zones.count(z) for z in ("standard", "pro", "vip")] == [12, 12, 6]


def test_computers_by_zone(check):
    """Аймақ бойынша сүзгі"""
    items = check("GET", "/api/computers?zone=vip", 200).json()
    assert {c["gpu"] for c in items} == {"RTX 5090"}


def test_computer_by_id(check):
    """Бір компьютердің деректері"""
    assert check("GET", "/api/computers/1", 200).json()["label"] == "S-01"


def test_missing_computer(check):
    """Жоқ компьютер 404 қайтарады"""
    check("GET", "/api/computers/9999", 404)
    check("GET", "/api/computers/9999/busy", 404)


def test_games_search_and_filter(check):
    """Ойын каталогы: іздеу, санат, аймақ"""
    assert len(check("GET", "/api/games", 200).json()) == 10
    found = check("GET", "/api/games?search=ШУТЕР", 200).json()
    assert {g["slug"] for g in found} == {"cs2", "valorant"}
    sport = check("GET", "/api/games?category=sport&zone=vip", 200).json()
    assert [g["slug"] for g in sport] == ["ea-fc"]


def test_zones_and_stats(check):
    """Тарифтер мен жалпы статистика"""
    assert [z["price_per_hour"] for z in check("GET", "/api/zones", 200).json()] == [500, 800, 1500]
    stats = check("GET", "/api/stats", 200).json()
    assert stats["total"] == 30
    assert stats["free"] + stats["maintenance"] == 30


def test_create_booking(check, player):
    """Брон жасау 201 қайтарады"""
    body = check("POST", "/api/bookings", 201, json=booking(), headers=player).json()
    assert body["total_price"] == 1000
    assert body["phase"] == "upcoming"


def test_delete_booking(check, player):
    """Броннан бас тарту 204 қайтарады"""
    created = check("POST", "/api/bookings", 201, json=booking(), headers=player).json()
    check("DELETE", f"/api/bookings/{created['id']}", 204, headers=player)
    assert check("GET", "/api/bookings", 200, headers=player).json()[0]["phase"] == "cancelled"


def test_booking_conflict(check, player, admin):
    """Бос емес уақыт 409 қайтарады"""
    check("POST", "/api/bookings", 201, json=booking(), headers=player)
    check("POST", "/api/bookings", 409, json=booking(), headers=admin)


def test_missing_booking(check, player):
    """Жоқ брон 404 қайтарады"""
    check("DELETE", "/api/bookings/9999", 404, headers=player)
    check("POST", "/api/bookings", 404, json=booking(computer_id=9999), headers=player)


def test_update_profile(check, player):
    """Профильді PUT арқылы өзгерту"""
    data = {"name": "Жаңа есім", "phone": "+7 700 000 00 00", "avatar": 5}
    assert check("PUT", "/api/me", 200, json=data, headers=player).json()["name"] == "Жаңа есім"


def test_empty_body(check):
    """Бос дене 422 қайтарады"""
    errors = check("POST", "/api/auth/register", 422, json={}).json()["errors"]
    assert {e["field"] for e in errors} == {"name", "email", "password"}


def test_broken_json(check, player):
    """Бұзылған JSON 400 қайтарады"""
    headers = player | {"Content-Type": "application/json"}
    check("POST", "/api/bookings", 400, content=b'{"computer_id": 1,', headers=headers)


def test_auth_required(check):
    """Токенсіз сұраныс 401 қайтарады"""
    check("GET", "/api/bookings", 401)
    check("POST", "/api/bookings", 401, json=booking())


def test_admin_required(check, player):
    """Ойыншыға әкімші API жабық, 403"""
    check("POST", "/api/admin/computers", 403, json=NEW_COMPUTER, headers=player)
    check("GET", "/api/admin/users", 403, headers=player)


def test_computer_crud(check, admin):
    """Компьютердің толық циклі: POST, PUT, PUT status, DELETE"""
    url = "/api/admin/computers"
    item = check("POST", url, 201, json=NEW_COMPUTER, headers=admin).json()
    check("POST", url, 409, json=NEW_COMPUTER, headers=admin)
    changed = NEW_COMPUTER | {"gpu": "RTX 4060", "zone_id": 2}
    updated = check("PUT", f"{url}/{item['id']}", 200, json=changed, headers=admin).json()
    assert (updated["gpu"], updated["zone"]["slug"]) == ("RTX 4060", "pro")
    body = {"status": "maintenance"}
    check("PUT", f"{url}/{item['id']}/status", 200, json=body, headers=admin)
    live = check("GET", f"/api/computers/{item['id']}", 200).json()
    assert live["live_status"] == "maintenance"
    check("DELETE", f"{url}/{item['id']}", 204, headers=admin)
    check("DELETE", f"{url}/{item['id']}", 404, headers=admin)


def test_computer_unknown_zone(check, admin):
    """Жоқ аймаққа компьютер қосу 404 қайтарады"""
    check("POST", "/api/admin/computers", 404, json=NEW_COMPUTER | {"zone_id": 99}, headers=admin)


def test_zone_price(check, admin, player):
    """Тариф өзгерсе, жаңа брон жаңа бағамен есептеледі"""
    old = check("POST", "/api/bookings", 201, json=booking(), headers=player).json()
    check("PUT", "/api/admin/zones/1", 200, json={"price_per_hour": 600}, headers=admin)
    new = check("POST", "/api/bookings", 201, json=booking(hour=18), headers=player).json()
    assert (old["total_price"], new["total_price"]) == (1000, 1200)


def test_admin_users(check, admin):
    """Пайдаланушыны бұғаттау, жою және өзін өзгертуге тыйым"""
    users = check("GET", "/api/admin/users", 200, headers=admin).json()
    ids = {u["email"]: u["id"] for u in users}
    body = {"role": "user", "is_active": False}
    url = "/api/admin/users"
    check("PUT", f"{url}/{ids['player@example.com']}", 200, json=body, headers=admin)
    check("PUT", f"{url}/{ids['admin@example.com']}", 409, json=body, headers=admin)
    check("DELETE", f"{url}/{ids['guest01@example.com']}", 204, headers=admin)
    check("DELETE", f"{url}/9999", 404, headers=admin)


def test_admin_stats_and_audit(check, admin):
    """Статистика кезеңдері және әрекеттер журналы"""
    for group, points in {"day": 14, "week": 8, "month": 6}.items():
        body = check("GET", f"/api/admin/stats?group={group}", 200, headers=admin).json()
        assert len(body["series"]) == points
    check("PUT", "/api/admin/zones/1", 200, json={"price_per_hour": 550}, headers=admin)
    log = check("GET", "/api/admin/audit", 200, headers=admin).json()
    assert log[0]["action"] == "zone.price"


def test_unknown_route(check):
    """Жоқ маршрут 404 қайтарады"""
    check("GET", "/api/no-such-route", 404)
