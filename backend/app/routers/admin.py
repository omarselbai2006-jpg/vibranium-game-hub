from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bookings import cancel_booking, open_bookings
from app.models import AuditLog, Booking, Computer, User, Zone
from app.routers.bookings import booking_out
from app.routers.catalog import find_computer
from app.schemas import (
    AdminBookingOut,
    AdminStatsOut,
    AdminUserIn,
    AdminUserOut,
    AuditOut,
    ComputerIn,
    ComputerOut,
    ComputerStatusIn,
    ComputerUpdateOut,
    Id,
    UserOut,
    ZoneOut,
    ZonePriceIn,
)
from app.security import AdminUser, AdminWriter, ReadDb, WriteDb
from app.stats import admin_stats
from app.timeutils import utcnow

router = APIRouter(prefix="/api/admin", tags=["Әкімші"])


def audit(db: Session, admin: User, action: str, details: str) -> None:
    db.add(AuditLog(admin_id=admin.id, admin_email=admin.email, action=action, details=details))


def _zone(db: Session, zone_id: int) -> Zone:
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Аймақ табылмады")
    return zone


def _flush_unique_label(db: Session, label: str) -> None:
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"{label} атауы бар компьютер бұрын қосылған"
        ) from error


def _save_computer(db: Session, computer: Computer) -> ComputerUpdateOut:
    upcoming = len(open_bookings(db, utcnow(), computer.id))
    db.commit()
    return ComputerUpdateOut(
        **ComputerOut.model_validate(computer).model_dump(), upcoming_bookings=upcoming
    )


@router.get("/stats")
def stats(
    _: AdminUser, db: ReadDb, group: Literal["day", "week", "month"] = "day"
) -> AdminStatsOut:
    return admin_stats(db, group)


@router.post("/computers", status_code=status.HTTP_201_CREATED)
def create_computer(data: ComputerIn, admin: AdminWriter, db: WriteDb) -> ComputerOut:
    zone = _zone(db, data.zone_id)
    computer = Computer(**data.model_dump(exclude={"zone_id"}), zone=zone)
    db.add(computer)
    _flush_unique_label(db, data.label)
    audit(db, admin, "computer.create", f"{data.label}, {zone.name}")
    db.commit()
    return ComputerOut.model_validate(computer)


@router.put("/computers/{computer_id}")
def update_computer(
    computer_id: Id, data: ComputerIn, admin: AdminWriter, db: WriteDb
) -> ComputerUpdateOut:
    computer = find_computer(db, computer_id)
    computer.zone = _zone(db, data.zone_id)
    for field, value in data.model_dump(exclude={"zone_id"}).items():
        setattr(computer, field, value)
    _flush_unique_label(db, data.label)
    audit(db, admin, "computer.update", computer.label)
    return _save_computer(db, computer)


@router.put("/computers/{computer_id}/status")
def set_computer_status(
    computer_id: Id, data: ComputerStatusIn, admin: AdminWriter, db: WriteDb
) -> ComputerUpdateOut:
    computer = find_computer(db, computer_id)
    audit(db, admin, "computer.status", f"{computer.label}: {computer.status} > {data.status}")
    computer.status = data.status
    return _save_computer(db, computer)


@router.delete("/computers/{computer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_computer(computer_id: Id, admin: AdminWriter, db: WriteDb) -> None:
    computer = find_computer(db, computer_id)
    if open_bookings(db, utcnow(), computer.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Алдымен осы компьютердің алдағы брондарын тоқтатыңыз"
        )
    audit(db, admin, "computer.delete", computer.label)
    if db.scalar(select(Booking.id).where(Booking.computer_id == computer.id).limit(1)):
        computer.is_archived = True  # брон тарихы сақталуы керек
    else:
        db.delete(computer)
    db.commit()


@router.put("/zones/{zone_id}")
def update_price(zone_id: Id, data: ZonePriceIn, admin: AdminWriter, db: WriteDb) -> ZoneOut:
    zone = _zone(db, zone_id)
    audit(db, admin, "zone.price", f"{zone.name}: {zone.price_per_hour} > {data.price_per_hour} ₸")
    zone.price_per_hour = data.price_per_hour
    db.commit()
    return ZoneOut.model_validate(zone)


@router.get("/bookings")
def bookings(
    _: AdminUser, db: ReadDb, limit: Annotated[int, Query(ge=1, le=500)] = 200
) -> list[AdminBookingOut]:
    now = utcnow()
    rows = db.scalars(select(Booking).order_by(Booking.start_at.desc()).limit(limit))
    return [booking_out(b, now) for b in rows]


@router.delete("/bookings/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_any_booking(booking_id: Id, admin: AdminWriter, db: WriteDb) -> None:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Брон табылмады")
    cancel_booking(db, booking, by_admin=True)
    audit(db, admin, "booking.cancel", f"№{booking.id}, {booking.computer.label}")
    db.commit()


@router.get("/users")
def users(_: AdminUser, db: ReadDb) -> list[AdminUserOut]:
    rows = db.execute(
        select(User, func.count(Booking.id))
        .outerjoin(Booking, Booking.user_id == User.id)
        .group_by(User.id)
        .order_by(User.id)
    )
    return [
        AdminUserOut(**UserOut.model_validate(user).model_dump(), bookings_count=count)
        for user, count in rows
    ]


def _other_user(db: Session, admin: User, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Пайдаланушы табылмады")
    if user.id == admin.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Өз аккаунтыңызды бұл жерден өзгертуге болмайды"
        )
    return user


@router.put("/users/{user_id}")
def update_user(user_id: Id, data: AdminUserIn, admin: AdminWriter, db: WriteDb) -> UserOut:
    user = _other_user(db, admin, user_id)
    user.role, user.is_active = data.role, data.is_active
    state = "белсенді" if data.is_active else "бұғатталған"
    audit(db, admin, "user.update", f"{user.email}: {data.role}, {state}")
    db.commit()
    return UserOut.model_validate(user)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: Id, admin: AdminWriter, db: WriteDb) -> None:
    user = _other_user(db, admin, user_id)
    if db.scalar(select(Booking.id).where(Booking.user_id == user.id).limit(1)):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Брон тарихы бар пайдаланушыны жою мүмкін емес, бұғаттаңыз"
        )
    audit(db, admin, "user.delete", user.email)
    db.delete(user)
    db.commit()


@router.get("/audit")
def audit_log(_: AdminUser, db: ReadDb) -> list[AuditOut]:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(200))
    return [AuditOut.model_validate(r) for r in rows]
