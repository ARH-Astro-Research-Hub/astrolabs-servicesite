from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import Date, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    """Owner of saved profiles and account credentials."""

    __tablename__ = "users"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ChartCalculation(Base):
    __tablename__ = "chart_calculations"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    input_hash: Mapped[str] = mapped_column(String(64), unique=True)
    birth_inputs: Mapped[dict] = mapped_column(JSONB)
    ayanamsa: Mapped[str] = mapped_column(String(64))
    lagna: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    planets: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    houses: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    dasha_tree: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    bav: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    sav: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (UniqueConstraint("user_id", "name"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    # As entered, for display. Calculations use the shared row's UTC instant.
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    birth_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    birth_place: Mapped[str | None] = mapped_column(String(200), nullable=True)
    calculation_id: Mapped[UUID] = mapped_column(
        ForeignKey("chart_calculations.id", ondelete="RESTRICT"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Credential(Base):
    __tablename__ = "credentials"
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    email: Mapped[str] = mapped_column(String(254), unique=True)
    # None for accounts that sign in with Google only.
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    failures: Mapped[int] = mapped_column(default=0, server_default="0")
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Report(Base):
    """An AI report, kept so that it reads the same every time it is opened."""

    __tablename__ = "reports"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    profile_id: Mapped[UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    report_type: Mapped[str] = mapped_column(String(64))
    input_hash: Mapped[str] = mapped_column(String(64))
    version: Mapped[int]
    model: Mapped[str] = mapped_column(String(128))
    document: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ReportFeedback(Base):
    """Whether a past checkpoint matched the reader's memory."""

    __tablename__ = "report_feedback"
    report_id: Mapped[UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), primary_key=True
    )
    checkpoint: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    rating: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
