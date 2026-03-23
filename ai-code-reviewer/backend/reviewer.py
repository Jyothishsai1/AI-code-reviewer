"""
OpenAI-powered code review logic.

Parses model output as JSON with issues, suggestions, refactored code, and score.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from dotenv import load_dotenv
from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError

# Load environment variables from project root .env when running from backend/
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

logger = logging.getLogger(__name__)

# Model name: configurable via env; default is a capable, cost-effective option.
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

SYSTEM_PROMPT = """You are an expert software engineer performing code review.

Analyze the user's code and respond with a single JSON object only (no markdown fences, no extra text).
Use this exact schema:
{
  "score": <number from 0 to 10, where 10 is excellent>,
  "issues": [<string>, ...],
  "suggestions": [<string>, ...],
  "refactored_code": <string with improved version of the code, or empty string if not applicable>,
  "problematic_lines": [
    {"line": <1-based integer line number>, "issue": <short issue description>},
    ...
  ]
}

Rules:
- "issues" should list concrete problems: bugs, security risks, style violations, missing error handling, etc.
- "suggestions" should list actionable improvements (not duplicates of issues unless framed as how to fix).
- "refactored_code" should be production-quality when you can improve clarity or correctness; otherwise explain briefly in suggestions only and use "" for refactored_code.
- "problematic_lines" should include only lines that exist in the submitted input code.
- Be specific and reference line-level or construct-level details when helpful.
- If the input is empty or not code, set score to 0, explain in issues, and keep refactored_code as "".
"""


class ReviewerError(Exception):
    """Raised when review cannot be completed (API or parsing failure)."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _get_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not api_key.strip():
        raise ReviewerError(
            "OPENAI_API_KEY is not set. Add it to your .env file.",
            status_code=503,
        )
    return OpenAI(api_key=api_key.strip())


def _parse_review_payload(content: str) -> dict[str, Any]:
    """Parse and validate JSON from the model."""
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        logger.warning("Invalid JSON from model: %s", e)
        raise ReviewerError("Model returned invalid JSON.", status_code=502) from e

    required = ("score", "issues", "suggestions", "refactored_code")
    for key in required:
        if key not in data:
            raise ReviewerError(f"Missing field in model response: {key}", status_code=502)

    score = data["score"]
    if not isinstance(score, (int, float)):
        raise ReviewerError("score must be a number", status_code=502)
    score = max(0, min(10, float(score)))

    issues = data["issues"]
    suggestions = data["suggestions"]
    refactored = data["refactored_code"]
    problematic_lines_raw = data.get("problematic_lines", [])

    if not isinstance(issues, list):
        issues = [str(issues)]
    else:
        issues = [str(x) for x in issues]

    if not isinstance(suggestions, list):
        suggestions = [str(suggestions)]
    else:
        suggestions = [str(x) for x in suggestions]

    if refactored is None:
        refactored = ""
    elif not isinstance(refactored, str):
        refactored = str(refactored)

    problematic_lines: list[dict[str, Any]] = []
    if isinstance(problematic_lines_raw, list):
        for item in problematic_lines_raw:
            if not isinstance(item, dict):
                continue
            line = item.get("line")
            issue = item.get("issue", "")
            if isinstance(line, (int, float)) and int(line) > 0:
                problematic_lines.append(
                    {"line": int(line), "issue": str(issue).strip() or "Potential issue"}
                )

    return {
        "score": round(score, 1),
        "issues": issues,
        "suggestions": suggestions,
        "refactored_code": refactored,
        "problematic_lines": problematic_lines,
    }


def review_code(code: str) -> dict[str, Any]:
    """
    Send code to OpenAI and return structured review fields.

    Raises ReviewerError on configuration, API, or parsing failures.
    """
    client = _get_client()
    user_content = code if code.strip() else "(empty input)"

    try:
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
        )
    except RateLimitError as e:
        logger.exception("OpenAI rate limit")
        raise ReviewerError(
            "OpenAI rate limit exceeded. Try again shortly.",
            status_code=429,
        ) from e
    except APIConnectionError as e:
        logger.exception("OpenAI connection error")
        raise ReviewerError(
            "Could not reach OpenAI. Check your network connection.",
            status_code=503,
        ) from e
    except APIStatusError as e:
        logger.exception("OpenAI API status error: %s", e.status_code)
        # Surface auth/rate-limit to clients; map other upstream errors to 502.
        status = getattr(e, "status_code", None) or 502
        if status == 429:
            client_status = 429
        elif status in (401, 403):
            client_status = status
        else:
            client_status = 502
        msg = getattr(e, "message", None) or str(e)
        raise ReviewerError(
            f"OpenAI API error: {msg}",
            status_code=client_status,
        ) from e
    except Exception as e:
        logger.exception("Unexpected error calling OpenAI")
        raise ReviewerError(
            "An unexpected error occurred while calling the AI service.",
            status_code=502,
        ) from e

    choice = response.choices[0] if response.choices else None
    if not choice or not choice.message or not choice.message.content:
        raise ReviewerError("Empty response from model.", status_code=502)

    return _parse_review_payload(choice.message.content)
