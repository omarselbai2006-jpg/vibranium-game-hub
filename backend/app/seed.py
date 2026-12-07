"""Демонстрациялық деректер. Қайта іске қосуға қауіпсіз: бар жазбаларды өзгертпейді.

python -m app.seed                  клуб, аккаунттар, брон тарихы, ағымдағы брондар
python -m app.seed --load-users 100 жүктемелік тестке арналған аккаунттар
"""

import argparse
import io
import random
import secrets
import sys
from collections import defaultdict
from datetime import datetime, time, timedelta

from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bookings import periods_overlap
from app.config import ROOT, get_settings
from app.database import write_engine
from app.models import Booking, BookingStatus, Computer, ComputerStatus, Game, Role, User, Zone
from app.security import hash_password
from app.timeutils import club_tz, utcnow

ZONES = [
    # slug, атауы, сипаттамасы, баға, орын саны, CPU, GPU, RAM, Гц, белгі
    ("standard", "STANDARD ZONE", "Күнделікті ойынға арналған ашық зал. Командамен қатар отыруға ыңғайлы.",
     500, 12, "Intel Core i5-12400F", "RTX 3060", 16, 165, "S"),
    ("pro", "PRO ZONE", "Рейтингтік ойын мен жаттығуға арналған орындар: 240 Гц және қуатты видеокарта.",
     800, 12, "Intel Core i5-14600KF", "RTX 4070 SUPER", 32, 240, "P"),
    ("vip", "VIBRANIUM VIP", "Алты орындық жабық бөлме. Максималды графика, 360 Гц және тыныштық.",
     1500, 6, "AMD Ryzen 7 9800X3D", "RTX 5090", 64, 360, "V"),
]  # fmt: skip

GAMES = [
    ("cs2", "Counter-Strike 2", "shooter", "Тактикалық шутер", "Бес те бес форматындағы раундтар. Бір қателік бүкіл раундты шешеді, сондықтан жылдам реакция керек.", "pro", True),
    ("fortnite", "Fortnite", "battle-royale", "Королдік шайқас", "Жүз ойыншы, бір арал және кез келген жерде қабырға тұрғызу мүмкіндігі.", "standard", True),
    ("valorant", "Valorant", "shooter", "Тактикалық шутер", "Дәл ату мен агенттердің қабілеттерін біріктіретін командалық ойын.", "pro", True),
    ("dota2", "Dota 2", "moba", "MOBA", "Жүзден астам кейіпкер, екі команда және қарсыластың негізгі ғимараты.", "standard", True),
    ("gta5", "GTA V", "action", "Ашық әлем, экшен", "Лос-Сантос қаласы: сюжет, қарақшылық миссиялар және онлайн режим.", "vip", False),
    ("pubg", "PUBG", "battle-royale", "Королдік шайқас", "Шынайы баллистика мен үлкен карталар. Соңғы тірі қалған команда жеңеді.", "pro", False),
    ("minecraft", "Minecraft", "sandbox", "Құмсалғыш, құрылыс", "Блоктардан әлем құрып, достарыңмен бірге аман қалуға тырыс.", "standard", False),
    ("apex", "Apex Legends", "battle-royale", "Королдік шайқас", "Үш адамдық отряд, жылдам қозғалыс және аңыздардың ерекше қабілеттері.", "pro", False),
    ("rocket-league", "Rocket League", "sport", "Спорт, жарыс", "Зымыран қозғалтқышы бар көліктермен ойналатын футбол.", "standard", False),
    ("ea-fc", "EA SPORTS FC", "sport", "Футбол симуляторы", "Әйгілі клубтармен матч өткізіп, досыңды бір экран алдында жең.", "vip", False),
]  # fmt: skip

GUESTS = [
    "Nomad",
    "Barys",
    "Sunqar",
    "Tulpar",
    "Arlan",
    "Qyran",
    "Zhuldyz",
    "Dala",
    "Altai",
    "Jebe",
]
HISTORY_DAYS = 180

Busy = dict[int, list[tuple[datetime, datetime]]]


def migrate() -> None:
    config = Config(str(ROOT / "backend" / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend" / "migrations"))
    command.upgrade(config, "head")


def seed_club(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(Zone)):
        return
    for slug, name, about, price, count, cpu, gpu, ram, hz, prefix in ZONES:
        zone = Zone(slug=slug, name=name, description=about, price_per_hour=price)
        db.add(zone)
        for number in range(1, count + 1):
            broken = (prefix, number) in {("S", 8), ("P", 11)}
            db.add(
                Computer(
                    label=f"{prefix}-{number:02}",
                    zone=zone,
                    cpu=cpu,
                    gpu=gpu,
                    ram_gb=ram,
                    monitor_hz=hz,
                    status=ComputerStatus.MAINTENANCE if broken else ComputerStatus.AVAILABLE,
                )
            )
    db.flush()
    for slug, title, category, genre, about, zone_slug, popular in GAMES:
        db.add(
            Game(
                slug=slug,
                title=title,
                category=category,
                genre=genre,
                description=about,
                recommended_zone=zone_slug,
                is_popular=popular,
            )
        )


def _demo_password(configured: str, email: str) -> str:
    if configured:
        return configured
    generated = f"{secrets.token_urlsafe(9)}7a"
    print(f"{email} құпиясөзі: {generated}")
    return generated


def seed_accounts(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(User)):
        return
    settings = get_settings()
    demo = [
        ("admin@example.com", "Клуб әкімшісі", Role.ADMIN, settings.demo_admin_password),
        ("player@example.com", "Демо ойыншы", Role.USER, settings.demo_user_password),
    ]
    for avatar, (email, name, role, password) in enumerate(demo):
        hashed = hash_password(_demo_password(password, email))
        db.add(User(email=email, name=name, role=role, avatar=avatar, password_hash=hashed))
    for number, name in enumerate(GUESTS, start=1):
        # Қонақ аккаунттарымен ешкім кіре алмайды: құпиясөзі кездейсоқ әрі сақталмайды.
        hashed = hash_password(secrets.token_urlsafe(32))
        email = f"guest{number:02}@example.com"
        db.add(User(email=email, name=name, avatar=(number + 1) % 12, password_hash=hashed))
    db.flush()


def seed_load_users(db: Session, count: int) -> None:
    hashed = hash_password(get_settings().demo_user_password)
    for number in range(count):
        email = f"load{number:03}@example.com"
        db.add(User(email=email, name=f"Load {number}", password_hash=hashed))


class DemoActivity:
    """Қонақтардың брондары: өткен күндер, қазіргі сәт және жақын сағаттар."""

    def __init__(self, db: Session, now: datetime) -> None:
        self.db = db
        self.now = now
        # Бірдей күнге бірдей деректер шығуы үшін тұқым бекітілген.
        self.rng = random.Random(now.toordinal())  # nosec B311
        self.guests = list(db.scalars(select(User).where(User.email.like("guest%@example.com"))))
        self.player = db.scalar(select(User).where(User.email == "player@example.com"))
        self.computers = list(
            db.scalars(
                select(Computer).where(
                    Computer.status == ComputerStatus.AVAILABLE, Computer.is_archived.is_(False)
                )
            )
        )
        self.busy: Busy = defaultdict(list)
        for booking in db.scalars(select(Booking).where(Booking.status == BookingStatus.CONFIRMED)):
            self.busy[booking.computer_id].append((booking.start_at, booking.end_at))

    def add(self, computer: Computer, user: User, start: datetime, hours: int) -> bool:
        end = start + timedelta(hours=hours)
        if any(periods_overlap(start, end, *slot) for slot in self.busy[computer.id]):
            return False
        cancelled = end < self.now and self.rng.random() < 0.07
        if not cancelled:
            self.busy[computer.id].append((start, end))
        price = computer.zone.price_per_hour
        created = min(start, self.now) - timedelta(hours=self.rng.randint(1, 30))
        self.db.add(
            Booking(
                user=user,
                computer=computer,
                start_at=start,
                end_at=end,
                hours=hours,
                price_per_hour=price,
                total_price=price * hours,
                status=BookingStatus.CANCELLED if cancelled else BookingStatus.CONFIRMED,
                cancelled_at=created if cancelled else None,
                created_at=created,
                payment=self.rng.choice(["demo_card", "demo_cash"]),
            )
        )
        return True

    def history(self) -> None:
        """Соңғы толтырылған күннен кешеге дейін."""
        tz = club_tz()
        last = self.db.scalar(
            select(func.max(Booking.start_at))
            .join(User)
            .where(User.email.like("guest%@example.com"), Booking.end_at <= self.now)
        )
        today = self.now.astimezone(tz).date()
        day = (
            last.astimezone(tz).date() + timedelta(days=1)
            if last
            else today - timedelta(days=HISTORY_DAYS)
        )
        while day < today:
            weekend = day.weekday() >= 4
            for _ in range(self.rng.randint(14, 22) if weekend else self.rng.randint(7, 13)):
                start = datetime.combine(
                    day, time(self.rng.choice([10, 12, 14, 15, 16, 17, 18, 19, 20])), tz
                )
                user = self.rng.choice(self.guests)
                if self.player and self.rng.random() < 0.02:
                    user = self.player
                self.add(self.rng.choice(self.computers), user, start, self.rng.randint(1, 4))
            day += timedelta(days=1)

    def live(self) -> None:
        """Карта бос көрінбеуі үшін: 8 ойын жүріп жатыр, 4 брон жақын арада басталады."""
        slot = self.now.replace(minute=30 if self.now.minute >= 30 else 0, second=0, microsecond=0)
        active = sum(any(s <= self.now < e for s, e in slots) for slots in self.busy.values())
        soon = sum(
            any(self.now < s <= self.now + timedelta(hours=2) for s, _ in slots)
            for slots in self.busy.values()
        )
        pool = self.rng.sample(self.computers, len(self.computers))
        for computer in pool:
            if active < 8:
                start = slot - timedelta(minutes=30 * self.rng.randint(0, 2))
                active += self.add(computer, self.rng.choice(self.guests), start, 4)
            elif soon < 4:
                start = slot + timedelta(minutes=30 * self.rng.randint(1, 3))
                soon += self.add(computer, self.rng.choice(self.guests), start, 2)


def seed(load_users: int = 0) -> None:
    with Session(write_engine) as db:
        seed_club(db)
        seed_accounts(db)
        if load_users:
            seed_load_users(db, load_users)
        db.flush()
        activity = DemoActivity(db, utcnow())
        activity.history()
        db.flush()
        activity.live()
        db.commit()


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # cp1251 консолі үшін
    parser = argparse.ArgumentParser()
    parser.add_argument("--load-users", type=int, default=0)
    options = parser.parse_args()
    migrate()
    seed(options.load_users)
    print("База дайын")
