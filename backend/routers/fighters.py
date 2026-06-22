from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models.fighter import Fighter
from schemas.fighter import FighterRead
from services.fighter_service import FighterNotFoundError, ScraperError, get_fighter

router = APIRouter()


@router.get("/", response_model=list[FighterRead])
async def list_fighters(db: AsyncSession = Depends(get_db)) -> list[Fighter]:
    """Return all fighters currently stored in the DB, sorted alphabetically."""
    result = await db.execute(select(Fighter).order_by(Fighter.name))
    return list(result.scalars().all())


@router.get("/{name}", response_model=FighterRead)
async def get_fighter_by_name(
    name: str, db: AsyncSession = Depends(get_db)
) -> Fighter:
    """
    Fetch a fighter by exact name.  Triggers a Wikipedia scrape if the fighter
    is not in the DB or if the cached data is stale.
    """
    try:
        await get_fighter(name, db)
    except FighterNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ScraperError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    result = await db.execute(select(Fighter).where(Fighter.name == name))
    fighter = result.scalar_one_or_none()
    if fighter is None:
        raise HTTPException(status_code=404, detail=f"Fighter '{name}' not found.")
    return fighter


@router.delete("/{fighter_id}", status_code=204)
async def delete_fighter(
    fighter_id: int, db: AsyncSession = Depends(get_db)
) -> None:
    """Remove a fighter and all their predictions from the DB."""
    fighter = await db.get(Fighter, fighter_id)
    if fighter is None:
        raise HTTPException(status_code=404, detail="Fighter not found.")
    await db.delete(fighter)
    await db.commit()
