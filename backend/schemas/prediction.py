from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MatchupRequest(BaseModel):
    fighter_a: str = Field(..., min_length=2, description="Full name of the first fighter")
    fighter_b: str = Field(..., min_length=2, description="Full name of the second fighter")
    event_name: str | None = None
    fight_date: date | None = None


class ResultUpdate(BaseModel):
    actual_winner: str = Field(..., min_length=2)
    actual_method: str | None = Field(
        None, description="KO/TKO | Submission | Decision"
    )


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fighter_a_name: str
    fighter_b_name: str
    predicted_winner: str
    confidence: float
    predicted_method: str | None
    reasoning: dict[str, Any]

    actual_winner: str | None
    actual_method: str | None
    is_correct: bool | None

    event_name: str | None
    fight_date: date | None
    created_at: datetime


class WeightClassStats(BaseModel):
    total: int
    correct: int
    accuracy: float | None


class AccuracyResponse(BaseModel):
    total_predictions: int
    predictions_with_results: int
    correct_predictions: int
    overall_accuracy: float | None
    high_confidence_accuracy: float | None  # predictions where confidence >= 0.8
    by_weight_class: dict[str, WeightClassStats]
