"""Chromium браузеріндегі толық сценарийлер. Интерфейс жиналған болуы керек (npm run build)."""

import re
from datetime import timedelta

import pytest
from playwright.sync_api import expect, sync_playwright

from app.config import ROOT
from app.qa.server import LOAD_PASSWORD, isolated_server
from app.timeutils import club_tz, utcnow

PORT = 8022

pytestmark = pytest.mark.skipif(
    not (ROOT / "frontend" / "dist" / "index.html").exists(), reason="Алдымен npm run build"
)


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    with isolated_server(tmp_path_factory.mktemp("e2e"), PORT) as (url, _pid):
        yield url


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


@pytest.fixture
def page(browser, site):
    context = browser.new_context(base_url=site, viewport={"width": 1280, "height": 900})
    tab = context.new_page()
    tab.set_default_timeout(10_000)
    errors = []
    tab.on("pageerror", lambda error: errors.append(str(error)))
    yield tab
    context.close()
    assert errors == []


def login(page, email="player@example.com"):
    page.goto("/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Құпиясөз").fill(LOAD_PASSWORD)
    page.get_by_role("button", name="Кіру").click()
    page.wait_for_url("**/account")


def future_day():
    return (utcnow().astimezone(club_tz()) + timedelta(days=2)).date().isoformat()


def test_home(page):
    """Басты бет нақты санды көрсетеді, батырма картаға апарады"""
    page.goto("/")
    expect(page.get_by_role("heading", name="Ойынның жаңа деңгейін сезін")).to_be_visible()
    expect(page.locator("[data-status]")).to_have_count(30)
    page.get_by_role("button", name="360 Гц").click()
    expect(page.get_by_text("VIBRANIUM VIP: RTX 5090")).to_be_visible()
    page.get_by_role("link", name="Компьютерді брондау").click()
    expect(page.get_by_role("heading", name="Орын таңдау")).to_be_visible()


def test_register_book_cancel(page):
    """Тіркелу, VIP орынды брондау, бас тарту, шығу"""
    page.goto("/booking?zone=vip")
    page.locator("[data-status]").first.click()
    page.get_by_role("link", name="Кіріп, брондау").click()
    page.get_by_role("link", name="Тіркелу").click()
    page.get_by_label("Есіміңіз").fill("E2E ойыншы")
    page.get_by_label("Email").fill("e2e@example.com")
    page.get_by_label("Құпиясөз").fill(LOAD_PASSWORD)
    page.get_by_role("button", name="Тіркелу").click()

    sheet = page.get_by_role("dialog")
    expect(sheet.get_by_role("heading", name="V-01")).to_be_visible()
    sheet.get_by_label("Күні").fill(future_day())
    sheet.get_by_role("button", name="Бір сағатқа көбейту").click()
    expect(sheet.get_by_test_id("total")).to_have_text(re.compile(r"4\s500 ₸"))
    sheet.get_by_role("button", name="Тексеріп, растау").click()
    sheet.get_by_role("button", name="Бронды растау").click()
    expect(sheet.get_by_text("Брон расталды")).to_be_visible()

    sheet.get_by_role("link", name="Менің брондарым").click()
    page.get_by_role("button", name="Бас тарту").click()
    page.get_by_role("button", name="Броннан бас тарту").click()
    expect(page.get_by_text("Алдағы брон жоқ")).to_be_visible()
    expect(page.get_by_role("cell", name="Тоқтатылды")).to_be_visible()

    page.get_by_role("button", name="Аккаунт мәзірі").click()
    page.get_by_role("menuitem", name="Шығу").click()
    expect(page.get_by_role("link", name="Кіру")).to_be_visible()


def test_slot_survives_changes_and_login(page):
    """Уақыт өзгергенде форма жабылмайды, кіргеннен кейін таңдау сақталады"""
    page.goto("/booking")
    page.locator("#map-date").fill(future_day())
    page.locator("[data-status]").first.click()
    sheet = page.get_by_role("dialog")
    sheet.get_by_text("Кассада").click()
    sheet.get_by_role("button", name="Бір сағатқа көбейту").click()
    page.wait_for_load_state("networkidle")
    expect(sheet.get_by_role("radio", name=re.compile("Кассада"))).to_be_checked()
    sheet.get_by_role("link", name="Кіріп, брондау").click()
    page.get_by_label("Email").fill("player@example.com")
    page.get_by_label("Құпиясөз").fill(LOAD_PASSWORD)
    page.get_by_role("button", name="Кіру").click()
    expect(sheet.get_by_label("Күні")).to_have_value(future_day())
    expect(sheet.get_by_test_id("total")).to_have_text(re.compile(r"1\s500 ₸"))


def test_login_error(page):
    """Қате құпиясөз түсінікті хабарлама береді"""
    page.goto("/login")
    page.get_by_label("Email").fill("nobody@example.com")
    page.get_by_label("Құпиясөз").fill("Wrong2026")
    page.get_by_role("button", name="Кіру").click()
    expect(page.get_by_role("alert")).to_have_text("Email немесе құпиясөз қате")


def test_games_filter(page):
    """Ойын іздеу және санат сүзгісі"""
    page.goto("/games")
    expect(page.get_by_role("article")).to_have_count(10)
    page.get_by_label("Ойын іздеу").fill("футбол")
    expect(page.get_by_role("article")).to_have_count(2)
    page.get_by_label("Ойын іздеу").fill("жоқ ойын")
    page.get_by_role("button", name="Сүзгілерді тазалау").click()
    page.get_by_role("button", name="Королдік шайқас").click()
    expect(page.get_by_role("article")).to_have_count(3)


def test_profile(page):
    """Профиль мен аватар өзгереді"""
    login(page)
    page.get_by_role("tab", name="Аккаунт баптаулары").click()
    page.get_by_label("Есіміңіз").fill("Жаңа есім")
    page.get_by_role("button", name="Аватар 7").click()
    page.get_by_role("button", name="Профильді сақтау").click()
    expect(page.get_by_role("heading", name="Жаңа есім")).to_be_visible()


def test_player_cannot_open_admin(page):
    """Ойыншыға әкімші панелі ашылмайды"""
    login(page)
    page.goto("/admin")
    expect(page.get_by_role("heading", name="Бұл бөлім әкімшіге арналған")).to_be_visible()


def test_admin_manages_club(page):
    """Әкімші компьютер қосады, жояды, тарифті өзгертеді, бәрі журналға түседі"""
    login(page, "admin@example.com")
    page.goto("/admin?tab=computers")
    page.get_by_role("button", name="Компьютер қосу").click()
    page.get_by_label("Атауы").fill("e2e-1")
    page.get_by_label("Процессор").fill("Test CPU")
    page.get_by_label("Видеокарта").fill("Test GPU")
    page.get_by_role("button", name="Сақтау").click()
    expect(page.get_by_role("cell", name="E2E-1", exact=True)).to_be_visible()
    page.get_by_role("button", name="E2E-1 жою").click()
    page.get_by_role("button", name="Жою", exact=True).click()
    expect(page.get_by_role("cell", name="E2E-1", exact=True)).to_have_count(0)

    page.get_by_role("tab", name="Тарифтер").click()
    page.get_by_label("Бір сағат құны, ₸").first.fill("550")
    page.get_by_role("button", name="Тарифті сақтау").first.click()
    expect(page.get_by_text("STANDARD ZONE: 550 ₸/сағ")).to_be_visible()
    page.get_by_role("tab", name="Журнал").click()
    expect(page.get_by_role("cell", name="Тариф өзгерді")).to_be_visible()


def test_admin_pages_load(page):
    """Статистика, брондар, пайдаланушылар және QA беттері ашылады"""
    login(page, "admin@example.com")
    for tab, text in {
        "overview": "Аймақтардың жүктелуі",
        "bookings": "Соңғы 200 жазба",
        "users": "player@example.com",
    }.items():
        page.goto(f"/admin?tab={tab}")
        expect(page.get_by_text(text).first).to_be_visible()
    page.goto("/qa")
    expect(page.get_by_text("Бағалау критерийлері")).to_be_visible()
    page.get_by_role("button", name=re.compile("^Database")).click()
    expect(page.get_by_text("SQL триггерлері")).to_be_visible()


def test_defense(page):
    """Таныстырылым пернетақтамен ауысады"""
    page.goto("/defense")
    expect(page.get_by_text("Орындаған: Селбай Омар")).to_be_visible()
    page.keyboard.press("ArrowRight")
    expect(page.get_by_role("heading", name="Жұмыстың мақсаты")).to_be_visible()
    page.get_by_role("button", name="Сөйлеу мәтіні").click()
    expect(page.locator("aside")).to_be_visible()


@pytest.mark.parametrize("path", ["/", "/booking", "/games", "/qa", "/defense", "/register"])
def test_mobile_layout(browser, site, path):
    """Телефон экранында бет көлденең жылжымайды"""
    context = browser.new_context(base_url=site, viewport={"width": 360, "height": 740})
    phone = context.new_page()
    errors = []
    phone.on("pageerror", lambda error: errors.append(str(error)))
    phone.goto(path)
    phone.wait_for_load_state("networkidle")
    overflow = phone.evaluate("document.documentElement.scrollWidth - innerWidth")
    context.close()
    assert overflow <= 0
    assert errors == []
