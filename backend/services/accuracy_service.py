from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.fighter import Fighter
from models.prediction import Prediction
from schemas.prediction import AccuracyResponse, WeightClassStats


async def get_accuracy_stats(db: AsyncSession) -> AccuracyResponse:
    """
    Compute prediction accuracy metrics across all predictions that have
    a recorded actual result.

    Metrics:
      - overall_accuracy: correct / total-with-results
      - high_confidence_accuracy: same but filtered to confidence >= 0.8
      - by_weight_class: per-division breakdown (joined via fighter_a)
    """
    total: int = (await db.scalar(select(func.count()).select_from(Prediction))) or 0

    # Load every prediction that has a recorded result.
    rows = (
        await db.execute(select(Prediction).where(Prediction.actual_winner.isnot(None)))
    ).scalars().all()

    n_with_results = len(rows)
    n_correct = sum(1 for p in rows if p.is_correct)
    overall_accuracy = n_correct / n_with_results if n_with_results else None

    high_conf = [p for p in rows if p.confidence >= 0.8]
    hc_correct = sum(1 for p in high_conf if p.is_correct)
    high_confidence_accuracy = hc_correct / len(high_conf) if high_conf else None

    by_weight_class = await _weight_class_breakdown(db)

    return AccuracyResponse(
        total_predictions=total,
        predictions_with_results=n_with_results,
        correct_predictions=n_correct,
        overall_accuracy=overall_accuracy,
        high_confidence_accuracy=high_confidence_accuracy,
        by_weight_class=by_weight_class,
    )


async def _weight_class_breakdown(db: AsyncSession) -> dict[str, WeightClassStats]:
    """Join predictions with fighter_a to bucket results by weight class."""
    stmt = (
        select(Prediction, Fighter.weight_class)
        .join(Fighter, Fighter.id == Prediction.fighter_a_id)
        .where(Prediction.actual_winner.isnot(None))
    )
    result = await db.execute(stmt)

    buckets: dict[str, dict[str, int]] = {}
    for prediction, weight_class in result:
        wc = weight_class or "Unknown"
        if wc not in buckets:
            buckets[wc] = {"total": 0, "correct": 0}
        buckets[wc]["total"] += 1
        if prediction.is_correct:
            buckets[wc]["correct"] += 1

    return {
        wc: WeightClassStats(
            total=counts["total"],
            correct=counts["correct"],
            accuracy=counts["correct"] / counts["total"] if counts["total"] else None,
        )
        for wc, counts in buckets.items()
    }
