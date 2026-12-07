from collections import defaultdict
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bookings import live_status, open_bookings, slot_is_free
from app.models import Booking, Computer, Game, Zone
from app.schemas import (
    BusySlot,
    ComputerLiveOut,
    ComputerOut,
    GameOut,
    Id,
    Moment,
    PublicStatsOut,
    ZoneOut,
)
from app.security import ReadDb
from app.stats import public_stats
from app.timeutils import utcnow

router = APIRouter(prefix="/api", tags=["Клуб"])


def _live(
    computer: Computer,
    bookings: list[Booking],
    now: datetime,
    start_at: datetime | None = None,
    hours: int = 1,
) -> ComputerLiveOut:
    current, until = live_status(computer, bookings, now)
    return ComputerLiveOut(
        **ComputerOut.model_validate(computer).model_dump(),
        live_status=current,
        live_until=until,
        slot_available=slot_is_free(computer, bookings, start_at, hours, now) if start_at else None,
    )


def find_computer(db: Session, computer_id: int) -> Computer:
    computer = db.get(Computer, computer_id)
    if computer is None or computer.is_archived:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Компьютер табылмады")
    return computer


@router.get("/stats")
def stats(db: ReadDb) -> PublicStatsOut:
    return public_stats(db)


@router.get("/zones")
def zones(db: ReadDb) -> list[ZoneOut]:
    return [ZoneOut.model_validate(z) for z in db.scalars(select(Zone).order_by(Zone.id))]


@router.get("/computers")
def computers(
    db: ReadDb,
    zone: str | None = None,
    start_at: Moment | None = None,
    hours: Annotated[int, Query(ge=1, le=12)] = 1,
) -> list[ComputerLiveOut]:
    """Барлық орындар. start_at берілсе, таңдалған уақыттағы қолжетімділік те есептеледі."""
    now = utcnow()
    by_computer: dict[int, list[Booking]] = defaultdict(list)
    for booking in open_bookings(db, now):
        by_computer[booking.computer_id].append(booking)
    query = select(Computer).join(Zone).where(Computer.is_archived.is_(False))
    if zone:
        query = query.where(Zone.slug == zone)
    rows = db.scalars(query.order_by(Computer.zone_id, Computer.label))
    return [_live(c, by_computer[c.id], now, start_at, hours) for c in rows]


@router.get("/computers/{computer_id}")
def computer(computer_id: Id, db: ReadDb) -> ComputerLiveOut:
    item = find_computer(db, computer_id)
    now = utcnow()
    return _live(item, open_bookings(db, now, item.id), now)


@router.get("/computers/{computer_id}/busy")
def busy_slots(computer_id: Id, db: ReadDb) -> list[BusySlot]:
    """Алдағы бос емес аралықтар. Брон иелерінің деректері берілмейді."""
    item = find_computer(db, computer_id)
    return [BusySlot.model_validate(b) for b in open_bookings(db, utcnow(), item.id)]


@router.get("/games")
def games(
    db: ReadDb, search: str = "", category: str | None = None, zone: str | None = None
) -> list[GameOut]:
    query = select(Game).order_by(Game.is_popular.desc(), Game.title)
    if category:
        query = query.where(Game.category == category)
    if zone:
        query = query.where(Game.recommended_zone == zone)
    needle = search.strip().casefold()
    # SQLite LOWER() кириллицаны түрлендірмейді, сондықтан іздеу Python жағында.
    return [
        GameOut.model_validate(g)
        for g in db.scalars(query)
        if needle in f"{g.title} {g.genre} {g.description}".casefold()
    ]
