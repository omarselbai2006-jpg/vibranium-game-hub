from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.bookings import booking_phase, cancel_booking, create_booking
from app.models import Booking
from app.schemas import AdminBookingOut, BookingIn, BookingOut, Id
from app.security import CurrentUser, CurrentWriter, ReadDb, WriteDb
from app.timeutils import utcnow

router = APIRouter(prefix="/api/bookings", tags=["Брондау"])


def booking_out(booking: Booking, now: datetime) -> AdminBookingOut:
    return AdminBookingOut(
        id=booking.id,
        computer_id=booking.computer_id,
        computer_label=booking.computer.label,
        zone_slug=booking.computer.zone.slug,
        zone_name=booking.computer.zone.name,
        start_at=booking.start_at,
        end_at=booking.end_at,
        hours=booking.hours,
        price_per_hour=booking.price_per_hour,
        total_price=booking.total_price,
        payment=booking.payment,  # type: ignore[arg-type]
        phase=booking_phase(booking, now),
        created_at=booking.created_at,
        user_id=booking.user_id,
        user_name=booking.user.name,
        user_email=booking.user.email,
    )


@router.get("", response_model=list[BookingOut])
def my_bookings(user: CurrentUser, db: ReadDb) -> list[AdminBookingOut]:
    now = utcnow()
    query = select(Booking).where(Booking.user_id == user.id).order_by(Booking.start_at.desc())
    return [booking_out(b, now) for b in db.scalars(query)]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=BookingOut)
def book(data: BookingIn, user: CurrentWriter, db: WriteDb) -> AdminBookingOut:
    return booking_out(create_booking(db, user, data), utcnow())


@router.delete("/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel(booking_id: Id, user: CurrentWriter, db: WriteDb) -> None:
    booking = db.get(Booking, booking_id)
    # Бөтен бронның бар-жоғы білінбеуі үшін екі жағдайда да 404.
    if booking is None or booking.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Брон табылмады")
    cancel_booking(db, booking, by_admin=False)
    db.commit()
