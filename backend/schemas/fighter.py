from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FighterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    nickname: str | None
    weight_class: str | None
    stance: str | None
    reach_inches: float | None
    height_inches: float | None

    wins: int
    losses: int
    draws: int
    no_contests: int

    sig_strikes_landed_per_min: float | None
    sig_strikes_absorbed_per_min: float | None
    striking_accuracy_pct: float | None
    striking_defense_pct: float | None
    knockdown_ratio: float | None

    takedown_avg_per_15min: float | None
    takedown_accuracy_pct: float | None
    takedown_defense_pct: float | None
    submission_avg_per_15min: float | None

    profile_url: str | None
    last_scraped_at: datetime | None
    created_at: datetime
