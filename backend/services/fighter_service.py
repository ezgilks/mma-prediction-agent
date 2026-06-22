"""
Fetches and caches UFC/MMA fighter stats using Wikipedia as the data source.

UFC Stats (ufcstats.com) is the canonical source for per-minute strike rates,
accuracy %, and grappling averages, but it is protected by Cloudflare bot
detection and is not accessible via plain httpx. Those fields are stored as
NULL and filled in if a scraper is added later.

Wikipedia provides: bio (height, reach, style, weight class), W-L record,
and recent fight history — enough for the agent to reason meaningfully.

Public API
----------
    get_fighter(name, db)  →  stats dict matching agent/tools.py search_fighter_stats shape
    FighterNotFoundError    — no Wikipedia article found for this fighter
    ScraperError            — network or parse failure
"""

import re
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from models.fighter import Fighter

_WP_API = "https://en.wikipedia.org/w/api.php"
_HEADERS = {"User-Agent": "MMAResearchAgent/1.0 (educational; contact via GitHub)"}

# Weight classes in ascending order — used for classification from text.
_WEIGHT_CLASS_KEYWORDS = [
    "Strawweight", "Flyweight", "Bantamweight", "Featherweight",
    "Lightweight", "Welterweight", "Middleweight",
    "Light Heavyweight", "Heavyweight", "Super Heavyweight",
]


class FighterNotFoundError(Exception):
    pass


class ScraperError(Exception):
    pass


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def get_fighter(name: str, db: AsyncSession) -> dict[str, Any]:
    """
    Return a stats dict for the named fighter.

    Uses cached DB data if it is fresh; otherwise scrapes Wikipedia and
    upserts the result before returning.  If scraping fails but stale data
    exists in the DB it is returned as a fallback rather than raising.
    """
    fighter = await _db_lookup(name, db)

    if fighter is not None and _is_fresh(fighter):
        return _to_stats_dict(fighter, recent_fights=[])

    try:
        scraped = await _scrape_fighter(name)
    except FighterNotFoundError:
        raise
    except Exception as exc:
        if fighter is not None:
            # Stale data is better than nothing.
            return _to_stats_dict(fighter, recent_fights=[])
        raise ScraperError(f"Could not fetch stats for '{name}': {exc}") from exc

    fighter = await _upsert_fighter(fighter, scraped, db)
    return _to_stats_dict(fighter, recent_fights=scraped.get("recent_fights", []))


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

async def _db_lookup(name: str, db: AsyncSession) -> Fighter | None:
    result = await db.execute(select(Fighter).where(Fighter.name == name))
    return result.scalar_one_or_none()


def _is_fresh(fighter: Fighter) -> bool:
    if fighter.last_scraped_at is None:
        return False
    # SQLite returns offset-naive datetimes even when the column declares timezone=True.
    # Treat any naive timestamp read from DB as UTC.
    ts = fighter.last_scraped_at
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    stale_after = timedelta(hours=get_settings().scraper_stale_after_hours)
    return ts > datetime.now(timezone.utc) - stale_after


async def _upsert_fighter(
    existing: Fighter | None,
    scraped: dict[str, Any],
    db: AsyncSession,
) -> Fighter:
    fighter = existing if existing is not None else Fighter(name=scraped["name"])
    if existing is None:
        db.add(fighter)

    rec = scraped.get("record", {})
    fighter.wins = rec.get("wins", 0)
    fighter.losses = rec.get("losses", 0)
    fighter.draws = rec.get("draws", 0)
    fighter.no_contests = rec.get("no_contests", 0)

    fighter.nickname = scraped.get("nickname")
    fighter.weight_class = scraped.get("weight_class")
    fighter.stance = scraped.get("stance")
    fighter.reach_inches = scraped.get("reach_inches")
    fighter.height_inches = scraped.get("height_inches")

    # Detailed career stats — None until UFC Stats scraper is available.
    striking = scraped.get("striking", {})
    fighter.sig_strikes_landed_per_min = striking.get("sig_strikes_landed_per_min")
    fighter.sig_strikes_absorbed_per_min = striking.get("sig_strikes_absorbed_per_min")
    fighter.striking_accuracy_pct = striking.get("striking_accuracy_pct")
    fighter.striking_defense_pct = striking.get("striking_defense_pct")
    fighter.knockdown_ratio = striking.get("knockdown_ratio")

    grappling = scraped.get("grappling", {})
    fighter.takedown_avg_per_15min = grappling.get("takedown_avg_per_15min")
    fighter.takedown_accuracy_pct = grappling.get("takedown_accuracy_pct")
    fighter.takedown_defense_pct = grappling.get("takedown_defense_pct")
    fighter.submission_avg_per_15min = grappling.get("submission_avg_per_15min")

    fighter.profile_url = scraped.get("profile_url")
    fighter.last_scraped_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(fighter)
    return fighter


# ---------------------------------------------------------------------------
# Scraping orchestration
# ---------------------------------------------------------------------------

async def _scrape_fighter(name: str) -> dict[str, Any]:
    settings = get_settings()
    async with httpx.AsyncClient(
        headers=_HEADERS,
        timeout=settings.scraper_timeout_seconds,
        follow_redirects=True,
    ) as client:
        title, wp_url = await _find_wikipedia_article(client, name)
        return await _scrape_wikipedia_article(client, name, title, wp_url)


async def _find_wikipedia_article(
    client: httpx.AsyncClient, name: str
) -> tuple[str, str]:
    """Search Wikipedia for the fighter and return (article_title, article_url)."""
    resp = await client.get(
        _WP_API,
        params={
            "action": "query",
            "list": "search",
            "srsearch": f"{name} MMA fighter",
            "srlimit": 5,
            "format": "json",
        },
    )
    resp.raise_for_status()
    hits = resp.json().get("query", {}).get("search", [])
    if not hits:
        # Retry without "MMA fighter" qualifier
        resp = await client.get(
            _WP_API,
            params={"action": "query", "list": "search", "srsearch": name, "srlimit": 5, "format": "json"},
        )
        resp.raise_for_status()
        hits = resp.json().get("query", {}).get("search", [])

    if not hits:
        raise FighterNotFoundError(f"No Wikipedia article found for '{name}'")

    # Prefer the article whose title most closely matches the fighter's name.
    title = _best_title_match(name, [h["title"] for h in hits])
    url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
    return title, url


async def _scrape_wikipedia_article(
    client: httpx.AsyncClient,
    name: str,
    title: str,
    wp_url: str,
) -> dict[str, Any]:
    resp = await client.get(
        _WP_API,
        params={"action": "parse", "page": title, "prop": "text", "format": "json"},
    )
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise FighterNotFoundError(f"Wikipedia article '{title}' not found: {data['error']}")

    html = data["parse"]["text"]["*"]
    soup = BeautifulSoup(html, "html.parser")

    bio = _parse_infobox(soup)
    record, recent_fights = _parse_fight_table(soup)

    # Infobox wins/losses take precedence over fight-table record when available
    # because the infobox is kept more current.
    if bio.get("wins") is not None:
        record["wins"] = bio.pop("wins")
    if bio.get("losses") is not None:
        record["losses"] = bio.pop("losses")
    if bio.get("draws") is not None:
        record["draws"] = bio.pop("draws")
    if bio.get("no_contests") is not None:
        record["no_contests"] = bio.pop("no_contests")

    return {
        "name": name,
        "profile_url": wp_url,
        "record": record,
        **bio,
        # Detailed career stats require UFC Stats — not available from Wikipedia.
        "striking": {
            "sig_strikes_landed_per_min": None,
            "sig_strikes_absorbed_per_min": None,
            "striking_accuracy_pct": None,
            "striking_defense_pct": None,
            "knockdown_ratio": None,
        },
        "grappling": {
            "takedown_avg_per_15min": None,
            "takedown_accuracy_pct": None,
            "takedown_defense_pct": None,
            "submission_avg_per_15min": None,
        },
        "recent_fights": recent_fights,
    }


# ---------------------------------------------------------------------------
# HTML parsers
# ---------------------------------------------------------------------------

def _parse_infobox(soup: BeautifulSoup) -> dict[str, Any]:
    """Extract bio fields from the martial artist infobox."""
    bio: dict[str, Any] = {
        "nickname": None,
        "weight_class": None,
        "stance": None,
        "reach_inches": None,
        "height_inches": None,
    }

    ibox = soup.find("table", class_="infobox")
    if not ibox:
        return bio

    for row in ibox.find_all("tr"):
        th = row.find("th")
        td = row.find("td")
        if not th or not td:
            continue

        label = th.get_text(separator=" ", strip=True).lower()
        value = td.get_text(separator=" ", strip=True)

        if not value:
            continue

        if label == "height":
            bio["height_inches"] = _parse_height_inches(value)
        elif label == "reach":
            bio["reach_inches"] = _parse_reach_inches(value)
        elif label in ("division", "weight class"):
            bio["weight_class"] = _parse_weight_class(value)
        elif label in ("style", "fighting style", "stance"):
            bio["stance"] = _parse_stance(value)
        elif label == "nickname":
            bio["nickname"] = value.strip('"').strip("'") or None
        # Win/loss breakdown from the infobox stats section
        elif label == "wins":
            bio["wins"] = _parse_int(value)
        elif label == "losses":
            bio["losses"] = _parse_int(value)
        elif label == "draws":
            bio["draws"] = _parse_int(value)
        elif label in ("no contest", "no contests"):
            bio["no_contests"] = _parse_int(value)

    return bio


def _parse_fight_table(soup: BeautifulSoup) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """
    Find the MMA fight record table (class="wikitable", headers contain "Res.")
    and return (record_dict, recent_fights_list).
    """
    default_record: dict[str, int] = {"wins": 0, "losses": 0, "draws": 0, "no_contests": 0}

    fight_table = None
    for tbl in soup.find_all("table", class_="wikitable"):
        ths = [th.get_text(strip=True) for th in tbl.find_all("th")]
        if "Res." in ths and "Opponent" in ths:
            fight_table = tbl
            break

    if fight_table is None:
        return default_record, []

    # Determine column indices from header row.
    header_row = fight_table.find("tr")
    if not header_row:
        return default_record, []
    col_names = [th.get_text(strip=True) for th in header_row.find_all("th")]
    idx = {name: i for i, name in enumerate(col_names)}

    tbody = fight_table.find("tbody")
    rows = tbody.find_all("tr") if tbody else fight_table.find_all("tr")[1:]

    fights: list[dict[str, Any]] = []
    record = dict(default_record)

    for row in rows:
        cells = row.find_all("td")
        if not cells:
            continue

        def cell(key: str) -> str:
            i = idx.get(key, -1)
            return cells[i].get_text(separator=" ", strip=True) if 0 <= i < len(cells) else ""

        result_raw = cell("Res.").strip()
        result = _normalise_result(result_raw)
        if result == "W":
            record["wins"] += 1
        elif result == "L":
            record["losses"] += 1
        elif result == "D":
            record["draws"] += 1
        elif result == "NC":
            record["no_contests"] += 1

        if len(fights) < 5:
            fights.append({
                "result": result,
                "opponent": cell("Opponent"),
                "method": cell("Method"),
                "event": cell("Event"),
                "date": cell("Date"),
                "round": _parse_int(cell("Round")),
                "time": cell("Time") or None,
            })

    return record, fights


# ---------------------------------------------------------------------------
# Output shape
# ---------------------------------------------------------------------------

def _to_stats_dict(fighter: Fighter, recent_fights: list[dict[str, Any]]) -> dict[str, Any]:
    """Convert a Fighter ORM row into the shape expected by agent/tools.py."""
    return {
        "name": fighter.name,
        "record": {
            "wins": fighter.wins,
            "losses": fighter.losses,
            "draws": fighter.draws,
            "no_contests": fighter.no_contests,
        },
        "weight_class": fighter.weight_class,
        "stance": fighter.stance,
        "reach_inches": fighter.reach_inches,
        "height_inches": fighter.height_inches,
        "striking": {
            "sig_strikes_landed_per_min": fighter.sig_strikes_landed_per_min,
            "sig_strikes_absorbed_per_min": fighter.sig_strikes_absorbed_per_min,
            "striking_accuracy_pct": fighter.striking_accuracy_pct,
            "striking_defense_pct": fighter.striking_defense_pct,
            "knockdown_ratio": fighter.knockdown_ratio,
        },
        "grappling": {
            "takedown_avg_per_15min": fighter.takedown_avg_per_15min,
            "takedown_accuracy_pct": fighter.takedown_accuracy_pct,
            "takedown_defense_pct": fighter.takedown_defense_pct,
            "submission_avg_per_15min": fighter.submission_avg_per_15min,
        },
        "recent_fights": recent_fights,
        "profile_url": fighter.profile_url,
        "last_scraped_at": fighter.last_scraped_at.isoformat() if fighter.last_scraped_at else None,
    }


# ---------------------------------------------------------------------------
# Primitive parsers
# ---------------------------------------------------------------------------

def _best_title_match(name: str, titles: list[str]) -> str:
    """
    Return the title whose words best overlap with the searched name.
    Raises FighterNotFoundError when no title shares any word with the name —
    which means Wikipedia returned an unrelated article via fuzzy matching.
    """
    name_words = set(name.lower().split())

    def score(title: str) -> int:
        return len(name_words & set(title.lower().split()))

    ranked = sorted(titles, key=score, reverse=True)
    best = ranked[0]
    if score(best) == 0:
        raise FighterNotFoundError(
            f"No Wikipedia article found matching '{name}'. "
            f"Closest results: {titles[:3]}"
        )
    return best


def _normalise_result(raw: str) -> str:
    mapping = {"win": "W", "loss": "L", "draw": "D", "no contest": "NC", "nc": "NC"}
    return mapping.get(raw.lower(), raw.upper()[:1] or "?")


def _parse_height_inches(text: str) -> float | None:
    # "5 ft 10 in ..." or "5'10\""
    m = re.search(r"(\d+)\s*ft\s*(\d+)\s*in", text)
    if m:
        return float(int(m.group(1)) * 12 + int(m.group(2)))
    m = re.search(r"(\d+)'\s*(\d+)\"", text)
    if m:
        return float(int(m.group(1)) * 12 + int(m.group(2)))
    return None


def _parse_reach_inches(text: str) -> float | None:
    # Wikipedia formats reach as "84+1⁄2 in (215 cm)".  get_text() splits the
    # vulgar fraction into tokens ("84 + 1 ⁄ 2 in"), so only "2" ends up adjacent
    # to "in".  Instead: collect every number that appears before the first "in",
    # then return the first one >= 50 (no MMA fighter has < 50" reach).
    in_match = re.search(r"\bin\b", text)
    if not in_match:
        return None
    candidates = [float(n) for n in re.findall(r"[\d.]+", text[: in_match.start()])]
    return next((v for v in candidates if v >= 50), None)


def _parse_weight_class(text: str) -> str | None:
    """
    Extract the most recent weight class from a division string.
    e.g. "Lightweight (2010–2025) Welterweight (2025–present)" → "Welterweight"
    """
    # Check for known keywords; scan right-to-left for the most recent.
    for wc in reversed(_WEIGHT_CLASS_KEYWORDS):
        if wc.lower() in text.lower():
            return wc
    return None


def _parse_stance(text: str) -> str | None:
    """Return Orthodox/Southpaw/Switch if present; otherwise None."""
    for stance in ("Orthodox", "Southpaw", "Switch"):
        if stance.lower() in text.lower():
            return stance
    return None


def _parse_int(text: str) -> int | None:
    m = re.search(r"\d+", str(text))
    return int(m.group()) if m else None


def _parse_float(text: str) -> float | None:
    m = re.search(r"[\d.]+", str(text))
    try:
        return float(m.group()) if m else None
    except ValueError:
        return None
