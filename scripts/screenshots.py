"""Интерфейстің нақты скриншоттары: screenshots/ бумасына сақталады.

    python scripts/screenshots.py            (http://127.0.0.1:8000 іске қосулы болуы керек)

Құпиясөз .env файлындағы VGH_DEMO_ADMIN_PASSWORD мәнінен алынады.
"""

import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.config import get_settings  # noqa: E402

URL = "http://127.0.0.1:8000"
OUT = ROOT / "screenshots"
PUBLIC = {
    "01-home": "/",
    "02-booking": "/booking",
    "04-games": "/games",
    "05-register": "/register",
}
ADMIN = {
    "06-account": "/account",
    "07-admin": "/admin",
    "08-admin-computers": "/admin?tab=computers",
    "09-qa": "/qa",
    "10-qa-load": "/qa?tab=load",
    "11-qa-security": "/qa?tab=security",
    "12-defense": "/defense",
}


def shoot(page: Page, name: str, path: str | None = None, full: bool = False) -> None:
    if path:
        page.goto(URL + path)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1300)
    page.screenshot(path=OUT / f"{name}.png", full_page=full)
    overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
    print(name, "көлденең асып кету:" if overflow > 0 else "ok", max(overflow, 0) or "")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="kk-KZ")
        page.on("pageerror", lambda error: print("JS қатесі:", error))
        for name, path in PUBLIC.items():
            shoot(page, name, path)
        shoot(page, "01-home-full", "/", full=True)
        page.goto(URL + "/booking")
        page.locator("[data-status=free]").first.click()
        shoot(page, "03-booking-form")

        page.goto(URL + "/login")
        page.get_by_label("Email").fill("admin@example.com")
        page.get_by_label("Құпиясөз").fill(get_settings().demo_admin_password)
        page.get_by_role("button", name="Кіру").click()
        page.wait_for_url("**/account")
        for name, path in ADMIN.items():
            shoot(page, name, path, full=name.startswith(("07", "09", "10", "11")))
        state = page.context.storage_state()

        phone = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            storage_state=state,
        ).new_page()
        for name, path in {
            "20-mobile-home": "/",
            "21-mobile-booking": "/booking",
            "22-mobile-qa": "/qa",
            "23-mobile-admin": "/admin",
            "24-mobile-defense": "/defense",
        }.items():
            shoot(phone, name, path)
        browser.close()


if __name__ == "__main__":
    main()
