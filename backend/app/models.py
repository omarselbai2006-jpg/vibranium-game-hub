import secrets
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.timeutils import UTCDateTime, utcnow


class Role(StrEnum):
    USER = "user"
    ADMIN = "admin"


class ComputerStatus(StrEnum):
    """Әкімші қолмен қоятын күй. Карта түсі осыған және брондарға қарап есептеледі."""

    AVAILABLE = "available"
    OCCUPIED = "occupied"
    MAINTENANCE = "maintenance"


class BookingStatus(StrEnum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('user','admin')", name="ck_users_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(60))
    phone: Mapped[str | None] = mapped_column(String(20))
    avatar: Mapped[int] = mapped_column(default=0)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10), default=Role.USER)
    is_active: Mapped[bool] = mapped_column(default=True)
    # Құпиясөз ауысқанда артады, сондықтан бұрынғы токендер жарамсыз болады. Бастапқы мәні
    # кездейсоқ: SQLite жойылған id-ді қайта береді, ескі токен жаңа адамға сәйкес келмеуі керек.
    token_version: Mapped[int] = mapped_column(default=lambda: secrets.randbelow(2**31))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    bookings: Mapped[list["Booking"]] = relationship(back_populates="user", passive_deletes="all")


class Zone(Base):
    __tablename__ = "zones"
    __table_args__ = (CheckConstraint("price_per_hour > 0", name="ck_zones_price"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(Text)
    price_per_hour: Mapped[int]

    computers: Mapped[list["Computer"]] = relationship(back_populates="zone")


class Computer(Base):
    __tablename__ = "computers"
    __table_args__ = (
        CheckConstraint(
            "status IN ('available','occupied','maintenance')", name="ck_computers_status"
        ),
        Index(
            "uq_computers_label_live", "label", unique=True, sqlite_where=text("is_archived = 0")
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(12))
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="RESTRICT"), index=True)
    cpu: Mapped[str] = mapped_column(String(60))
    gpu: Mapped[str] = mapped_column(String(60))
    ram_gb: Mapped[int]
    monitor_hz: Mapped[int]
    status: Mapped[str] = mapped_column(String(12), default=ComputerStatus.AVAILABLE)
    is_archived: Mapped[bool] = mapped_column(default=False)

    zone: Mapped[Zone] = relationship(back_populates="computers", lazy="joined")


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("end_at > start_at", name="ck_bookings_period"),
        CheckConstraint("total_price >= 0", name="ck_bookings_price"),
        CheckConstraint("status IN ('confirmed','cancelled')", name="ck_bookings_status"),
        Index("ix_bookings_computer_period", "computer_id", "start_at", "end_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    computer_id: Mapped[int] = mapped_column(ForeignKey("computers.id", ondelete="RESTRICT"))
    start_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    end_at: Mapped[datetime] = mapped_column(UTCDateTime)
    hours: Mapped[int]
    # Тариф кейін өзгерсе де, брон бағасы бастапқы күйінде қалады.
    price_per_hour: Mapped[int]
    total_price: Mapped[int]
    status: Mapped[str] = mapped_column(String(12), default=BookingStatus.CONFIRMED)
    payment: Mapped[str] = mapped_column(String(16), default="demo_card")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    user: Mapped[User] = relationship(back_populates="bookings", lazy="joined")
    computer: Mapped[Computer] = relationship(lazy="joined")


class Game(Base):
    __tablename__ = "games"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(60))
    category: Mapped[str] = mapped_column(String(30), index=True)
    genre: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text)
    recommended_zone: Mapped[str] = mapped_column(ForeignKey("zones.slug", ondelete="RESTRICT"))
    is_popular: Mapped[bool] = mapped_column(default=False)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    admin_email: Mapped[str] = mapped_column(String(254))
    action: Mapped[str] = mapped_column(String(40))
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
