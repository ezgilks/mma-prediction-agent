from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base

if TYPE_CHECKING:
    from models.prediction import Prediction


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Fighter(Base):
    __tablename__ = "fighters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Identity
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    nickname: Mapped[str | None] = mapped_column(String(200))
    weight_class: Mapped[str | None] = mapped_column(String(50))
    stance: Mapped[str | None] = mapped_column(String(20))   # Orthodox / Southpaw / Switch
    reach_inches: Mapped[float | None] = mapped_column(Float)
    height_inches: Mapped[float | None] = mapped_column(Float)

    # Win/loss record
    wins: Mapped[int] = mapped_column(Integer, default=0)
    losses: Mapped[int] = mapped_column(Integer, default=0)
    draws: Mapped[int] = mapped_column(Integer, default=0)
    no_contests: Mapped[int] = mapped_column(Integer, default=0)

    # Striking (per-minute / percentage stats from UFC Stats)
    sig_strikes_landed_per_min: Mapped[float | None] = mapped_column(Float)
    sig_strikes_absorbed_per_min: Mapped[float | None] = mapped_column(Float)
    striking_accuracy_pct: Mapped[float | None] = mapped_column(Float)   # 0.0–1.0
    striking_defense_pct: Mapped[float | None] = mapped_column(Float)    # 0.0–1.0
    knockdown_ratio: Mapped[float | None] = mapped_column(Float)

    # Grappling
    takedown_avg_per_15min: Mapped[float | None] = mapped_column(Float)
    takedown_accuracy_pct: Mapped[float | None] = mapped_column(Float)   # 0.0–1.0
    takedown_defense_pct: Mapped[float | None] = mapped_column(Float)    # 0.0–1.0
    submission_avg_per_15min: Mapped[float | None] = mapped_column(Float)

    # Source metadata
    profile_url: Mapped[str | None] = mapped_column(Text)
    last_scraped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    # Relationships — string refs avoid a circular import at runtime
    predictions_as_a: Mapped[list[Prediction]] = relationship(
        "Prediction",
        foreign_keys="Prediction.fighter_a_id",
        back_populates="fighter_a",
    )
    predictions_as_b: Mapped[list[Prediction]] = relationship(
        "Prediction",
        foreign_keys="Prediction.fighter_b_id",
        back_populates="fighter_b",
    )
