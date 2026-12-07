import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

LiveStatus = Literal["free", "occupied", "reserved", "maintenance"]
BookingPhase = Literal["upcoming", "active", "completed", "cancelled"]
Payment = Literal["demo_card", "demo_cash"]


def _strong_password(value: str) -> str:
    if not re.search(r"[^\W\d_]", value) or not re.search(r"\d", value):
        raise ValueError("Құпиясөзде кемінде бір әріп және бір сан болуы керек")
    return value


Password = Annotated[
    str, StringConstraints(min_length=8, max_length=128), AfterValidator(_strong_password)
]


def _sane_year(value: datetime) -> datetime:
    if not 2000 <= value.year < 2100:
        raise ValueError("Күн рұқсат етілген аралықтан тыс")
    return value


Moment = Annotated[AwareDatetime, AfterValidator(_sane_year)]
# SQLite бүтін санының шегі. Одан үлкен сан 500 емес, 422 қайтарады.
Id = Annotated[int, Field(ge=1, le=2**63 - 1)]
LowerEmail = Annotated[EmailStr, AfterValidator(str.lower)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9 ()\-]{10,20}$")]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterIn(In):
    name: Name
    email: LowerEmail
    password: Password


class LoginIn(In):
    email: LowerEmail
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class ProfileIn(In):
    name: Name
    phone: Phone | None = None
    avatar: int = Field(ge=0, le=11)


class PasswordIn(In):
    current_password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    new_password: Password


class UserOut(Out):
    id: int
    email: str
    name: str
    phone: str | None
    avatar: int
    role: Literal["user", "admin"]
    is_active: bool
    created_at: datetime


class SessionOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class UserStatsOut(BaseModel):
    total_bookings: int
    active_bookings: int
    hours_played: float
    total_spent: int
    favorite_zone: str | None


class ZoneOut(Out):
    id: int
    slug: str
    name: str
    description: str
    price_per_hour: int


class ZonePriceIn(In):
    price_per_hour: int = Field(gt=0, le=100_000)


class ComputerIn(In):
    label: Annotated[
        str,
        StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9\-]{2,12}$"),
    ]
    zone_id: int
    cpu: ShortText
    gpu: ShortText
    ram_gb: int = Field(ge=4, le=512)
    monitor_hz: int = Field(ge=60, le=1000)
    status: Literal["available", "occupied", "maintenance"] = "available"


class ComputerStatusIn(In):
    status: Literal["available", "occupied", "maintenance"]


class ComputerOut(Out):
    id: int
    label: str
    cpu: str
    gpu: str
    ram_gb: int
    monitor_hz: int
    status: Literal["available", "occupied", "maintenance"]
    zone: ZoneOut


class ComputerLiveOut(ComputerOut):
    live_status: LiveStatus
    # Ағымдағы брон аяқталатын немесе жақын брон басталатын уақыт
    live_until: datetime | None = None
    # Тек start_at пен hours берілгенде толтырылады
    slot_available: bool | None = None


class ComputerUpdateOut(ComputerOut):
    upcoming_bookings: int


class BusySlot(Out):
    start_at: datetime
    end_at: datetime


class BookingIn(In):
    computer_id: Id
    start_at: Moment
    hours: int = Field(ge=1, le=12)
    payment: Payment = "demo_card"


class BookingOut(BaseModel):
    id: int
    computer_id: int
    computer_label: str
    zone_slug: str
    zone_name: str
    start_at: datetime
    end_at: datetime
    hours: int
    price_per_hour: int
    total_price: int
    payment: Payment
    phase: BookingPhase
    created_at: datetime


class AdminBookingOut(BookingOut):
    user_id: int
    user_name: str
    user_email: str


class GameOut(Out):
    id: int
    slug: str
    title: str
    category: str
    genre: str
    description: str
    recommended_zone: str
    is_popular: bool


class PublicStatsOut(BaseModel):
    total: int
    free: int
    occupied: int
    reserved: int
    maintenance: int
    active_bookings: int


class AdminUserOut(UserOut):
    bookings_count: int


class AdminUserIn(In):
    role: Literal["user", "admin"]
    is_active: bool


class SeriesPoint(BaseModel):
    period: str
    visits: int
    revenue: int
    hours: int


class ZoneLoad(BaseModel):
    slug: str
    name: str
    bookings: int
    hours: int
    revenue: int
    load_percent: float


class TopComputer(BaseModel):
    label: str
    zone_slug: str
    bookings: int
    hours: int


class AdminStatsOut(BaseModel):
    group: Literal["day", "week", "month"]
    period_days: int
    visits: int
    unique_visitors: int
    revenue: int
    cancelled: int
    series: list[SeriesPoint]
    zones: list[ZoneLoad]
    top_computers: list[TopComputer]


class AuditOut(Out):
    id: int
    admin_email: str
    action: str
    details: str
    created_at: datetime
