from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True)}


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    is_admin: Mapped[bool]


class Token(Base):
    __tablename__ = "tokens"
    __table_args__ = (Index("tokens_expiry", "expires_at"),)
    digest: Mapped[bytes] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime]


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (Index("rooms_active", "is_active", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    capacity: Mapped[int]
    is_active: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        UniqueConstraint("user_id", "idem_key"),
        Index("by_start", "user_id", "starts_at", "id"),
        Index("by_creation", "user_id", "created_at", "id"),
        Index("by_room", "user_id", "resource_id", "starts_at", "id"),
        Index("by_state", "user_id", "status", "starts_at", "id"),
        Index("pending_expiry", "created_at", postgresql_where=text("status = 'pending'")),
        Index(
            "occupied", "resource_id", "ends_at", postgresql_where=text("status <> 'cancelled'")
        ),
    )
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    resource_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    status: Mapped[str] = mapped_column(Text, default="pending")
    comment: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
    calendar_data_stale: Mapped[bool]
    idem_key: Mapped[UUID]
    body_hash: Mapped[bytes]


class Equipment(Base):
    __tablename__ = "equipment"
    __table_args__ = (Index("rooms_by_equipment", "kind", "resource_id"),)
    resource_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
