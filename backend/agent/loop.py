import hashlib
import json
import re
from typing import Any

import anthropic

from agent.client import get_client
from agent.prompts import SYSTEM_PROMPT, build_prediction_prompt
from agent.tools import TOOL_SCHEMAS, dispatch_tool
from config import get_settings

# Maximum number of tool-use rounds before we abort to prevent runaway loops.
_MAX_ROUNDS = 10


class AgentError(Exception):
    pass


_MOCK_METHODS = ["Decision", "KO/TKO", "Submission"]

_MOCK_ADVANTAGES = {
    "striker": "elite striking and knockout power",
    "wrestler": "dominant wrestling and cage control",
    "grappler": "world-class submission grappling",
    "cardio": "superior cardio and pace",
    "reach": "significant reach and range advantage",
    "experience": "championship-level experience",
}

_MOCK_ANALYSES = [
    "{winner} controls the distance effectively and outworks {loser} over 25 minutes.",
    "{winner}'s pressure and volume are expected to be too much for {loser} to handle.",
    "{winner} exploits key defensive gaps in {loser}'s game to secure the victory.",
    "{winner} dictates where the fight takes place and imposes their game plan throughout.",
    "{loser} has no answer for {winner}'s pace and output across all three rounds.",
]


def _mock_prediction(fighter_a: str, fighter_b: str) -> dict[str, Any]:
    # Derive a stable seed from the matchup so the same pair always gets the same result.
    seed = int(hashlib.md5(f"{fighter_a}:{fighter_b}".lower().encode()).hexdigest(), 16)

    winner, loser = (fighter_a, fighter_b) if seed % 2 == 0 else (fighter_b, fighter_a)
    method = _MOCK_METHODS[(seed >> 4) % len(_MOCK_METHODS)]
    confidence = round(0.55 + ((seed >> 8) % 30) / 100, 2)  # 0.55 – 0.84

    adv_keys = list(_MOCK_ADVANTAGES.keys())
    winner_adv = _MOCK_ADVANTAGES[adv_keys[(seed >> 12) % len(adv_keys)]]
    loser_adv = _MOCK_ADVANTAGES[adv_keys[(seed >> 16) % len(adv_keys)]]

    analysis_tpl = _MOCK_ANALYSES[(seed >> 20) % len(_MOCK_ANALYSES)]
    analysis = f"[MOCK] {analysis_tpl.format(winner=winner, loser=loser)}"

    return {
        "predicted_winner": winner,
        "confidence": confidence,
        "predicted_method": method,
        "key_advantages": {
            winner: winner_adv,
            loser: loser_adv,
        },
        "reasoning": analysis,
    }


async def run_agent(fighter_a: str, fighter_b: str) -> dict[str, Any]:
    """Run the full tool-use loop for a matchup and return a structured prediction."""
    settings = get_settings()

    if settings.mock_agent:
        return _mock_prediction(fighter_a, fighter_b)

    client = get_client()

    messages: list[anthropic.types.MessageParam] = [
        {"role": "user", "content": build_prediction_prompt(fighter_a, fighter_b)},
    ]

    for round_num in range(_MAX_ROUNDS):
        try:
            response = await client.messages.create(
                model=settings.anthropic_model,
                max_tokens=settings.anthropic_max_tokens,
                system=SYSTEM_PROMPT,
                tools=TOOL_SCHEMAS,
                messages=messages,
            )
        except anthropic.APIStatusError as exc:
            raise AgentError(f"Anthropic API error {exc.status_code}: {exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise AgentError(f"Could not connect to Anthropic API: {exc}") from exc
        except anthropic.APIError as exc:
            raise AgentError(f"Anthropic API error: {exc}") from exc

        if response.stop_reason == "end_turn":
            return _parse_final_response(response, fighter_a, fighter_b)

        if response.stop_reason == "max_tokens":
            raise AgentError("Agent hit max_tokens before producing a final prediction.")

        if response.stop_reason != "tool_use":
            raise AgentError(f"Unexpected stop_reason: {response.stop_reason!r}")

        # --- dispatch all tool calls in this round ---
        messages.append({"role": "assistant", "content": response.content})

        tool_results: list[anthropic.types.ToolResultBlockParam] = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            result = await dispatch_tool(block.name, block.input)  # type: ignore[arg-type]
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result),
                }
            )

        messages.append({"role": "user", "content": tool_results})

    raise AgentError(f"Agent did not produce a final prediction after {_MAX_ROUNDS} rounds.")


def _parse_final_response(
    response: anthropic.types.Message,
    fighter_a: str,
    fighter_b: str,
) -> dict[str, Any]:
    """Extract and validate the JSON prediction from the agent's final text block."""
    text = ""
    for block in response.content:
        if block.type == "text":
            text = block.text.strip()
            break

    if not text:
        raise AgentError("Agent returned an empty final response.")

    # Strip markdown fences if the model wrapped the JSON despite instructions.
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)

    try:
        prediction = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AgentError(f"Agent final response was not valid JSON: {exc}\n\nRaw:\n{text}") from exc

    _validate_prediction(prediction, fighter_a, fighter_b)
    return prediction


def _validate_prediction(data: dict[str, Any], fighter_a: str, fighter_b: str) -> None:
    required = {"predicted_winner", "confidence", "predicted_method", "key_advantages", "reasoning"}
    missing = required - data.keys()
    if missing:
        raise AgentError(f"Prediction JSON missing required keys: {missing}")

    confidence = data["confidence"]
    if not isinstance(confidence, (int, float)) or not (0.0 <= confidence <= 1.0):
        raise AgentError(f"confidence must be a float in [0.0, 1.0], got {confidence!r}")

    # Normalise method so the model's varied phrasing always maps to a canonical value.
    data["predicted_method"] = _normalise_method(data["predicted_method"])


def _normalise_method(raw: str | None) -> str:
    if not raw:
        return "Decision"
    s = raw.strip().lower()
    if any(k in s for k in ("ko", "tko", "knockout", "stoppage")):
        return "KO/TKO"
    if any(k in s for k in ("sub", "choke", "lock", "triangle", "armbar")):
        return "Submission"
    return "Decision"
