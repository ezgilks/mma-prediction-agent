from __future__ import annotations

from datetime import date, datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base

if TYPE_CHECKING:
    from models.fighter import Fighter


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Fighter references: FK for integrity + denormalized name so records survive
    # a fighter rename or deletion without losing historical prediction data.
    fighter_a_id: Mapped[int] = mapped_column(ForeignKey("fighters.id"), nullable=False)
    fighter_b_id: Mapped[int] = mapped_column(ForeignKey("fighters.id"), nullable=False)
    fighter_a_name: Mapped[str] = mapped_column(String(200), nullable=False)
    fighter_b_name: Mapped[str] = mapped_column(String(200), nullable=False)

    # Prediction output
    predicted_winner: Mapped[str] = mapped_column(String(200), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)       # 0.0–1.0
    predicted_method: Mapped[str | None] = mapped_column(String(50))       # KO/TKO | Submission | Decision
    reasoning: Mapped[dict] = mapped_column(JSON, nullable=False)          # full structured agent output

    # Actual result — filled in after the fight via PATCH /predictions/{id}/result
    actual_winner: Mapped[str | None] = mapped_column(String(200))
    actual_method: Mapped[str | None] = mapped_column(String(50))
    is_correct: Mapped[bool | None] = mapped_column(Boolean)               # derived when actual_winner is set

    # Event context
    event_name: Mapped[str | None] = mapped_column(String(300))
    fight_date: Mapped[date | None] = mapped_column(Date)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    # Relationships — string refs avoid a circular import at runtime
    fighter_a: Mapped[Fighter] = relationship(
        "Fighter",
        foreign_keys=[fighter_a_id],
        back_populates="predictions_as_a",
    )
    fighter_b: Mapped[Fighter] = relationship(
        "Fighter",
        foreign_keys=[fighter_b_id],
        back_populates="predictions_as_b",
    )
