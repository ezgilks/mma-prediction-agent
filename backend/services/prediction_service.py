from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent.loop import AgentError, run_agent
from models.fighter import Fighter
from models.prediction import Prediction
from services.fighter_service import FighterNotFoundError, ScraperError, get_fighter


async def create_prediction(
    fighter_a_name: str,
    fighter_b_name: str,
    event_name: str | None,
    fight_date: date | None,
    db: AsyncSession,
) -> Prediction:
    """
    Full prediction pipeline:
      1. Ensure both fighters are scraped and in the DB.
      2. Run the Anthropic agent loop (its tool calls will hit the DB cache).
      3. Persist and return the Prediction row.

    Raises FighterNotFoundError, ScraperError, or AgentError on failure.
    """
    # Step 1 — scrape if needed (commits fighter rows to DB).
    await get_fighter(fighter_a_name, db)
    await get_fighter(fighter_b_name, db)

    # Step 2 — fetch fighter IDs for the FK columns.
    fighter_a = await _require_fighter(fighter_a_name, db)
    fighter_b = await _require_fighter(fighter_b_name, db)

    # Step 3 — run the agent; tool calls hit the now-warm DB cache.
    result: dict[str, Any] = await run_agent(fighter_a_name, fighter_b_name)

    # Step 4 — persist.
    prediction = Prediction(
        fighter_a_id=fighter_a.id,
        fighter_b_id=fighter_b.id,
        fighter_a_name=fighter_a_name,
        fighter_b_name=fighter_b_name,
        predicted_winner=result["predicted_winner"],
        confidence=result["confidence"],
        predicted_method=result.get("predicted_method"),
        reasoning={
            "key_advantages": result.get("key_advantages", {}),
            "reasoning": result.get("reasoning", ""),
        },
        event_name=event_name,
        fight_date=fight_date,
    )
    db.add(prediction)
    await db.commit()
    await db.refresh(prediction)
    return prediction


async def record_result(
    prediction_id: int,
    actual_winner: str,
    actual_method: str | None,
    db: AsyncSession,
) -> Prediction | None:
    """
    Record the actual fight outcome for a stored prediction and set is_correct.
    Returns None if the prediction ID does not exist.
    """
    prediction = await db.get(Prediction, prediction_id)
    if prediction is None:
        return None

    prediction.actual_winner = actual_winner
    prediction.actual_method = actual_method
    prediction.is_correct = (
        prediction.predicted_winner.strip().lower() == actual_winner.strip().lower()
    )

    await db.commit()
    await db.refresh(prediction)
    return prediction


async def _require_fighter(name: str, db: AsyncSession) -> Fighter:
    result = await db.execute(select(Fighter).where(Fighter.name == name))
    fighter = result.scalar_one_or_none()
    if fighter is None:
        raise FighterNotFoundError(f"Fighter '{name}' not found in DB after scrape.")
    return fighter
