from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models.prediction import Prediction
from schemas.prediction import PredictionResponse, ResultUpdate
from services.prediction_service import record_result

router = APIRouter()


@router.get("/", response_model=list[PredictionResponse])
async def list_predictions(db: AsyncSession = Depends(get_db)) -> list[Prediction]:
    """Return all predictions, most recent first."""
    result = await db.execute(
        select(Prediction).order_by(Prediction.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/{prediction_id}", response_model=PredictionResponse)
async def get_prediction(
    prediction_id: int, db: AsyncSession = Depends(get_db)
) -> Prediction:
    prediction = await db.get(Prediction, prediction_id)
    if prediction is None:
        raise HTTPException(status_code=404, detail="Prediction not found.")
    return prediction


@router.patch("/{prediction_id}/result", response_model=PredictionResponse)
async def update_prediction_result(
    prediction_id: int,
    body: ResultUpdate,
    db: AsyncSession = Depends(get_db),
) -> Prediction:
    """
    Record the actual fight outcome.  Sets is_correct automatically by comparing
    predicted_winner to actual_winner (case-insensitive).
    """
    prediction = await record_result(
        prediction_id, body.actual_winner, body.actual_method, db
    )
    if prediction is None:
        raise HTTPException(status_code=404, detail="Prediction not found.")
    return prediction
