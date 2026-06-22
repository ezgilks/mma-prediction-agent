from typing import Any

import anthropic

# ---------------------------------------------------------------------------
# Tool schemas — passed verbatim to the Anthropic API in every request.
# ---------------------------------------------------------------------------

TOOL_SCHEMAS: list[anthropic.types.ToolParam] = [
    {
        "name": "search_fighter_stats",
        "description": (
            "Look up a UFC/MMA fighter's statistics. Returns their win/loss record, "
            "physical attributes (stance, reach, height), striking stats (accuracy, "
            "output, defence, knockdown ratio), and grappling stats (takedown rate, "
            "accuracy, defence, submission rate). Call this once per fighter before "
            "running analyze_matchup."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "fighter_name": {
                    "type": "string",
                    "description": "Full name of the fighter (e.g. 'Islam Makhachev').",
                },
            },
            "required": ["fighter_name"],
        },
    },
    {
        "name": "analyze_matchup",
        "description": (
            "Perform a structured dimension-by-dimension matchup analysis given two "
            "fighters and their stats. Evaluates striking, grappling, cardio, recent "
            "form, and style compatibility. Returns a breakdown of who holds the "
            "advantage in each area and why."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "fighter_a_name": {
                    "type": "string",
                    "description": "Name of the first fighter.",
                },
                "fighter_b_name": {
                    "type": "string",
                    "description": "Name of the second fighter.",
                },
                "stats_a": {
                    "type": "object",
                    "description": "Stats object returned by search_fighter_stats for fighter A.",
                },
                "stats_b": {
                    "type": "object",
                    "description": "Stats object returned by search_fighter_stats for fighter B.",
                },
            },
            "required": ["fighter_a_name", "fighter_b_name", "stats_a", "stats_b"],
        },
    },
    {
        "name": "calculate_probabilities",
        "description": (
            "Convert a structured matchup analysis into numerical win probabilities "
            "and a predicted finish method. Returns win probability for each fighter "
            "(summing to 1.0) and the most likely method of victory "
            "(KO/TKO | Submission | Decision)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "analysis": {
                    "type": "object",
                    "description": "The analysis object returned by analyze_matchup.",
                },
            },
            "required": ["analysis"],
        },
    },
]

# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

async def search_fighter_stats(fighter_name: str) -> dict[str, Any]:
    """Fetch real fighter stats from Wikipedia via fighter_service, with DB caching."""
    from database import AsyncSessionLocal
    from services.fighter_service import FighterNotFoundError, ScraperError, get_fighter

    try:
        async with AsyncSessionLocal() as db:
            return await get_fighter(fighter_name, db)
    except FighterNotFoundError as exc:
        return {"name": fighter_name, "error": str(exc), "record": {}, "recent_fights": []}
    except ScraperError as exc:
        return {"name": fighter_name, "error": str(exc), "record": {}, "recent_fights": []}


async def analyze_matchup(
    fighter_a_name: str,
    fighter_b_name: str,
    stats_a: dict[str, Any],
    stats_b: dict[str, Any],
) -> dict[str, Any]:
    return {
        "striking_advantage": None,
        "grappling_advantage": None,
        "cardio_advantage": None,
        "recent_form_advantage": None,
        "style_notes": "Stylistic analysis not yet available.",
        "key_advantages": {
            fighter_a_name: [],
            fighter_b_name: [],
        },
        "_stub": True,
        "_note": "Matchup analysis not yet implemented — returning placeholder data.",
    }


async def calculate_probabilities(analysis: dict[str, Any]) -> dict[str, Any]:
    return {
        "fighter_a_win_probability": 0.5,
        "fighter_b_win_probability": 0.5,
        "predicted_method": "Decision",
        "method_probabilities": {
            "KO/TKO": 0.0,
            "Submission": 0.0,
            "Decision": 1.0,
        },
        "_stub": True,
        "_note": "Probability calculation not yet implemented — returning 50/50.",
    }


# ---------------------------------------------------------------------------
# Dispatch table — maps tool name → async handler.
# ---------------------------------------------------------------------------

_HANDLERS: dict[str, Any] = {
    "search_fighter_stats": search_fighter_stats,
    "analyze_matchup": analyze_matchup,
    "calculate_probabilities": calculate_probabilities,
}


async def dispatch_tool(name: str, inputs: dict[str, Any]) -> Any:
    handler = _HANDLERS.get(name)
    if handler is None:
        return {"error": f"Unknown tool '{name}'. Valid tools: {list(_HANDLERS)}"}
    return await handler(**inputs)
