from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from agent.loop import AgentError
from database import get_db
from schemas.prediction import AccuracyResponse, MatchupRequest, PredictionResponse
from services.accuracy_service import get_accuracy_stats
from services.fighter_service import FighterNotFoundError, ScraperError
from services.prediction_service import create_prediction

router = APIRouter()


@router.post("/predict", response_model=PredictionResponse, status_code=201)
async def predict_matchup(
    body: MatchupRequest,
    db: AsyncSession = Depends(get_db),
) -> object:
    """
    Run the full agent pipeline for a matchup between two fighters:
      1. Scrape/cache both fighters from Wikipedia.
      2. Run the Anthropic tool-use loop to produce a structured prediction.
      3. Persist and return the prediction.

    This endpoint can take 15–45 seconds on first call (scraping + LLM).
    Subsequent calls for the same fighters are faster because stats are cached.
    """
    if body.fighter_a.strip().lower() == body.fighter_b.strip().lower():
        raise HTTPException(status_code=422, detail="fighter_a and fighter_b must be different.")

    try:
        prediction = await create_prediction(
            fighter_a_name=body.fighter_a,
            fighter_b_name=body.fighter_b,
            event_name=body.event_name,
            fight_date=body.fight_date,
            db=db,
        )
    except FighterNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ScraperError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    except AgentError as exc:
        raise HTTPException(status_code=500, detail=f"Agent error: {exc}")

    return prediction


@router.get("/accuracy", response_model=AccuracyResponse)
async def accuracy_stats(db: AsyncSession = Depends(get_db)) -> AccuracyResponse:
    """
    Return aggregate accuracy metrics across all predictions that have a
    recorded actual result.  Use PATCH /predictions/{id}/result to add results.
    """
    return await get_accuracy_stats(db)
