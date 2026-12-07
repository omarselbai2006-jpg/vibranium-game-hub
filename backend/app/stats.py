"""Статистика нақты брондардан есептеледі. Түсім демонстрациялық төлемдерге негізделген."""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bookings import booking_phase, live_status, open_bookings
from app.models import Booking, BookingStatus, Computer, User, Zone
from app.schemas import (
    AdminStatsOut,
    PublicStatsOut,
    SeriesPoint,
    TopComputer,
    UserStatsOut,
    ZoneLoad,
)
from app.timeutils import club_tz, utcnow

Group = Literal["day", "week", "month"]


def public_stats(db: Session) -> PublicStatsOut:
    now = utcnow()
    by_computer: dict[int, list[Booking]] = defaultdict(list)
    open_items = open_bookings(db, now)
    for booking in open_items:
        by_computer[booking.computer_id].append(booking)
    computers = db.scalars(select(Computer).where(Computer.is_archived.is_(False))).all()
    counts = Counter(live_status(c, by_computer[c.id], now)[0] for c in computers)
    return PublicStatsOut(
        total=len(computers),
        free=counts["free"],
        occupied=counts["occupied"],
        reserved=counts["reserved"],
        maintenance=counts["maintenance"],
        active_bookings=len(open_items),
    )


def user_stats(db: Session, user: User) -> UserStatsOut:
    now = utcnow()
    bookings = db.scalars(select(Booking).where(Booking.user_id == user.id)).all()
    kept = [b for b in bookings if b.status == BookingStatus.CONFIRMED]
    played = sum(
        (min(now, b.end_at) - b.start_at).total_seconds() / 3600 for b in kept if b.start_at < now
    )
    zones: Counter[str] = Counter()
    for booking in kept:
        zones[booking.computer.zone.name] += booking.hours
    return UserStatsOut(
        total_bookings=len(bookings),
        active_bookings=sum(booking_phase(b, now) in ("upcoming", "active") for b in bookings),
        hours_played=round(played, 1),
        total_spent=sum(b.total_price for b in kept),
        favorite_zone=zones.most_common(1)[0][0] if zones else None,
    )


def period_starts(group: Group, today: date) -> list[date]:
    """Кезеңдердің басталу күндері, ескіден жаңаға қарай."""
    if group == "day":
        return [today - timedelta(days=i) for i in range(13, -1, -1)]
    if group == "week":
        monday = today - timedelta(days=today.weekday())
        return [monday - timedelta(weeks=i) for i in range(7, -1, -1)]
    months = []
    year, month = today.year, today.month
    for _ in range(6):
        months.append(date(year, month, 1))
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return months[::-1]


def admin_stats(db: Session, group: Group) -> AdminStatsOut:
    tz = club_tz()
    now = utcnow()
    today = now.astimezone(tz).date()
    starts = period_starts(group, today)
    since = datetime.combine(starts[0], datetime.min.time(), tz)
    bookings = db.scalars(
        select(Booking).where(Booking.start_at >= since, Booking.start_at <= now)
    ).all()
    kept = [b for b in bookings if b.status == BookingStatus.CONFIRMED]

    grouped: dict[date, list[Booking]] = defaultdict(list)
    per_computer: dict[int, list[Booking]] = defaultdict(list)
    for booking in kept:
        day = booking.start_at.astimezone(tz).date()
        grouped[max(s for s in starts if s <= day)].append(booking)
        per_computer[booking.computer_id].append(booking)

    period_days = (today - starts[0]).days + 1
    zones = []
    for zone in db.scalars(select(Zone).order_by(Zone.id)):
        items = [b for b in kept if b.computer.zone_id == zone.id]
        capacity = sum(not c.is_archived for c in zone.computers) * period_days * 24
        hours = sum(b.hours for b in items)
        zones.append(
            ZoneLoad(
                slug=zone.slug,
                name=zone.name,
                bookings=len(items),
                hours=hours,
                revenue=sum(b.total_price for b in items),
                load_percent=round(hours / capacity * 100, 1) if capacity else 0,
            )
        )

    top = sorted(per_computer.values(), key=lambda x: sum(b.hours for b in x), reverse=True)[:8]
    return AdminStatsOut(
        group=group,
        period_days=period_days,
        visits=len(kept),
        unique_visitors=len({b.user_id for b in kept}),
        revenue=sum(b.total_price for b in kept),
        cancelled=len(bookings) - len(kept),
        series=[
            SeriesPoint(
                period=start.isoformat(),
                visits=len(grouped[start]),
                revenue=sum(b.total_price for b in grouped[start]),
                hours=sum(b.hours for b in grouped[start]),
            )
            for start in starts
        ],
        zones=zones,
        top_computers=[
            TopComputer(
                label=items[0].computer.label,
                zone_slug=items[0].computer.zone.slug,
                bookings=len(items),
                hours=sum(b.hours for b in items),
            )
            for items in top
        ],
    )
