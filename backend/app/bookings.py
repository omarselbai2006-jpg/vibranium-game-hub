"""Брондаудың бизнес-ережелері: уақыт, баға, қолжетімділік, бас тарту."""

from collections.abc import Iterable
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import Session

from app.models import Booking, BookingStatus, Computer, ComputerStatus, Role, User
from app.schemas import BookingIn, BookingPhase, LiveStatus
from app.timeutils import utcnow

SLOT_MINUTES = 30
MAX_DAYS_AHEAD = 30
MAX_UPCOMING_PER_USER = 5
RESERVED_WINDOW = timedelta(hours=2)
# Әкімші «бос емес» деп белгілеген орын (кассадан келген қонақ) осынша уақыт ұсталады.
WALK_IN_HOLD = timedelta(hours=1)


def booking_price(price_per_hour: int, hours: int) -> int:
    if price_per_hour <= 0 or hours <= 0:
        raise ValueError("Баға мен ұзақтық оң сан болуы керек")
    return price_per_hour * hours


def periods_overlap(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """Шекаралас аралықтар (біреуі біткенде екіншісі басталады) қиылыспайды."""
    return a_start < b_end and a_end > b_start


def booking_phase(booking: Booking, now: datetime) -> BookingPhase:
    if booking.status == BookingStatus.CANCELLED:
        return "cancelled"
    if now < booking.start_at:
        return "upcoming"
    return "active" if now < booking.end_at else "completed"


def live_status(
    computer: Computer, bookings: Iterable[Booking], now: datetime
) -> tuple[LiveStatus, datetime | None]:
    """Карта түсі. bookings: осы компьютердің аяқталмаған расталған брондары."""
    if computer.status == ComputerStatus.MAINTENANCE:
        return "maintenance", None
    ordered = sorted(bookings, key=lambda b: b.start_at)
    for booking in ordered:
        if booking.start_at <= now < booking.end_at:
            return "occupied", booking.end_at
    if computer.status == ComputerStatus.OCCUPIED:
        return "occupied", None
    for booking in ordered:
        if now < booking.start_at <= now + RESERVED_WINDOW:
            return "reserved", booking.start_at
    return "free", None


def validate_start(start_at: datetime, now: datetime) -> None:
    start_at = start_at.astimezone(UTC)
    if start_at.minute % SLOT_MINUTES or start_at.second or start_at.microsecond:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Басталу уақыты 30 минутқа еселі болуы керек"
        )
    if start_at <= now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Өтіп кеткен уақытты брондау мүмкін емес")
    if start_at > now + timedelta(days=MAX_DAYS_AHEAD):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Ең көбі {MAX_DAYS_AHEAD} күн бұрын брондауға болады"
        )


def open_bookings(db: Session, now: datetime, computer_id: int | None = None) -> list[Booking]:
    query = select(Booking).where(Booking.status == BookingStatus.CONFIRMED, Booking.end_at > now)
    if computer_id is not None:
        query = query.where(Booking.computer_id == computer_id)
    return list(db.scalars(query.order_by(Booking.start_at)))


def slot_is_free(
    computer: Computer, bookings: Iterable[Booking], start_at: datetime, hours: int, now: datetime
) -> bool:
    if computer.status == ComputerStatus.MAINTENANCE:
        return False
    if computer.status == ComputerStatus.OCCUPIED and start_at < now + WALK_IN_HOLD:
        return False
    end_at = start_at + timedelta(hours=hours)
    return not any(periods_overlap(start_at, end_at, b.start_at, b.end_at) for b in bookings)


def create_booking(db: Session, user: User, data: BookingIn) -> Booking:
    now = utcnow()
    validate_start(data.start_at, now)

    computer = db.get(Computer, data.computer_id)
    if computer is None or computer.is_archived:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Компьютер табылмады")
    if computer.status == ComputerStatus.MAINTENANCE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Компьютер техникалық қызмет көрсетуде")

    upcoming = db.scalar(
        select(func.count())
        .select_from(Booking)
        .where(
            Booking.user_id == user.id,
            Booking.status == BookingStatus.CONFIRMED,
            Booking.start_at > now,
        )
    )
    if user.role != Role.ADMIN and (upcoming or 0) >= MAX_UPCOMING_PER_USER:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Бір уақытта ең көбі {MAX_UPCOMING_PER_USER} алдағы брон болады",
        )
    existing = open_bookings(db, now, computer.id)
    if not slot_is_free(computer, existing, data.start_at, data.hours, now):
        raise HTTPException(status.HTTP_409_CONFLICT, "Бұл уақытта компьютер бос емес")

    booking = Booking(
        user=user,
        computer=computer,
        start_at=data.start_at,
        end_at=data.start_at + timedelta(hours=data.hours),
        hours=data.hours,
        price_per_hour=computer.zone.price_per_hour,
        total_price=booking_price(computer.zone.price_per_hour, data.hours),
        status=BookingStatus.CONFIRMED,
        payment=data.payment,
    )
    db.add(booking)
    try:
        db.commit()
    except DatabaseError as error:
        db.rollback()
        # Соңғы қорғаныс: миграциядағы trg_bookings_no_overlap триггері
        if "booking_overlap" in str(error.orig):
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Бұл уақытта компьютер бос емес"
            ) from error
        raise
    return booking


def cancel_booking(db: Session, booking: Booking, *, by_admin: bool) -> None:
    """Commit шақырушы жақта: әкімші бас тартқанда аудит жазбасы бірге сақталады."""
    now = utcnow()
    phase = booking_phase(booking, now)
    if phase == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "Брон бұрын тоқтатылған")
    if phase == "completed" or (phase == "active" and not by_admin):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Басталған немесе аяқталған броннан бас тартуға болмайды"
        )
    booking.status = BookingStatus.CANCELLED
    booking.cancelled_at = now
    db.flush()
