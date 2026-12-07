"""Бастапқы схема және қосарлы бронға қарсы триггерлер"""

import sqlalchemy as sa
from alembic import op

from app.timeutils import UTCDateTime

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


OVERLAP = """
CREATE TRIGGER {name} BEFORE {event} ON bookings
WHEN NEW.status = 'confirmed'
BEGIN
    SELECT RAISE(ABORT, 'booking_overlap')
    WHERE EXISTS (
        SELECT 1 FROM bookings
        WHERE computer_id = NEW.computer_id
          AND status = 'confirmed'
          AND id IS NOT NEW.id
          AND start_at < NEW.end_at
          AND end_at > NEW.start_at
    );
END
"""


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("avatar", sa.Integer(), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("token_version", sa.Integer(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint("role IN ('user','admin')", name="ck_users_role"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_users_email"), ["email"], unique=True)

    op.create_table(
        "zones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("price_per_hour", sa.Integer(), nullable=False),
        sa.CheckConstraint("price_per_hour > 0", name="ck_zones_price"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=True),
        sa.Column("admin_email", sa.String(length=254), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_audit_log_created_at"), ["created_at"], unique=False)

    op.create_table(
        "computers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=12), nullable=False),
        sa.Column("zone_id", sa.Integer(), nullable=False),
        sa.Column("cpu", sa.String(length=60), nullable=False),
        sa.Column("gpu", sa.String(length=60), nullable=False),
        sa.Column("ram_gb", sa.Integer(), nullable=False),
        sa.Column("monitor_hz", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("is_archived", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "status IN ('available','occupied','maintenance')", name="ck_computers_status"
        ),
        sa.ForeignKeyConstraint(["zone_id"], ["zones.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("computers", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_computers_zone_id"), ["zone_id"], unique=False)
        batch_op.create_index(
            "uq_computers_label_live",
            ["label"],
            unique=True,
            sqlite_where=sa.text("is_archived = 0"),
        )

    op.create_table(
        "games",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=60), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("genre", sa.String(length=60), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("recommended_zone", sa.String(length=20), nullable=False),
        sa.Column("is_popular", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["recommended_zone"], ["zones.slug"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    with op.batch_alter_table("games", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_games_category"), ["category"], unique=False)

    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("computer_id", sa.Integer(), nullable=False),
        sa.Column("start_at", UTCDateTime(), nullable=False),
        sa.Column("end_at", UTCDateTime(), nullable=False),
        sa.Column("hours", sa.Integer(), nullable=False),
        sa.Column("price_per_hour", sa.Integer(), nullable=False),
        sa.Column("total_price", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("payment", sa.String(length=16), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("cancelled_at", UTCDateTime(), nullable=True),
        sa.CheckConstraint("status IN ('confirmed','cancelled')", name="ck_bookings_status"),
        sa.CheckConstraint("end_at > start_at", name="ck_bookings_period"),
        sa.CheckConstraint("total_price >= 0", name="ck_bookings_price"),
        sa.ForeignKeyConstraint(["computer_id"], ["computers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.create_index(
            "ix_bookings_computer_period", ["computer_id", "start_at", "end_at"], unique=False
        )
        batch_op.create_index(batch_op.f("ix_bookings_start_at"), ["start_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_bookings_user_id"), ["user_id"], unique=False)
    op.execute(OVERLAP.format(name="trg_bookings_no_overlap_insert", event="INSERT"))
    op.execute(
        OVERLAP.format(
            name="trg_bookings_no_overlap_update",
            event="UPDATE OF computer_id, start_at, end_at, status",
        )
    )


def downgrade() -> None:
    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_bookings_user_id"))
        batch_op.drop_index(batch_op.f("ix_bookings_start_at"))
        batch_op.drop_index("ix_bookings_computer_period")

    op.drop_table("bookings")
    with op.batch_alter_table("games", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_games_category"))

    op.drop_table("games")
    with op.batch_alter_table("computers", schema=None) as batch_op:
        batch_op.drop_index("uq_computers_label_live", sqlite_where=sa.text("is_archived = 0"))
        batch_op.drop_index(batch_op.f("ix_computers_zone_id"))

    op.drop_table("computers")
    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_audit_log_created_at"))

    op.drop_table("audit_log")
    op.drop_table("zones")
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_users_email"))

    op.drop_table("users")
