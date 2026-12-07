"""Groq API service for AI progress coaching and next-week workout plan generation."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from dotenv import load_dotenv
from groq import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    NotFoundError,
    RateLimitError,
)

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
FALLBACK_GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "llama-3.3-70b-versatile",
]

PAIN_KEYWORDS = {
    "pain",
    "hurt",
    "hurts",
    "hurting",
    "ache",
    "aching",
    "injury",
    "injured",
    "sharp",
    "swelling",
    "swollen",
    "sprain",
    "strain",
    "numbness",
    "tingling",
    "discomfort",
    "throbbing",
}

PAIN_CONSULTATION_NOTICE = (
    "If you are experiencing pain, consult a qualified healthcare professional."
)


def detect_pain_input(user_notes: str) -> bool:
    """Return True if user notes mention pain or injury-related keywords."""
    if not user_notes:
        return False
    tokens = set(re.findall(r"[a-zA-Z]+", user_notes.lower()))
    return bool(tokens & PAIN_KEYWORDS)


def get_groq_api_key() -> Optional[str]:
    """
    Resolve GROQ_API_KEY from Streamlit secrets (for deployment) or
    environment variables / .env (for local development).
    """
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=env_path, override=True)

    try:
        import streamlit as st

        if "GROQ_API_KEY" in st.secrets:
            secret_val = str(st.secrets["GROQ_API_KEY"]).strip()
            if secret_val:
                return secret_val
    except Exception:
        # Running outside Streamlit or secrets.toml not configured locally
        pass

    env_val = os.getenv("GROQ_API_KEY", "").strip()
    if env_val and env_val != "your_groq_api_key_here":
        return env_val
    return None


def _load_prompt_template(filename: str) -> str:
    """Read a prompt file from the prompts/ directory."""
    prompt_path = Path(__file__).resolve().parent.parent / "prompts" / filename
    return prompt_path.read_text(encoding="utf-8")


def extract_json_object(raw_text: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Parse a JSON object from an LLM response, stripping optional markdown fences.
    Returns (parsed_dict, error_message).
    """
    if not raw_text or not raw_text.strip():
        return None, "The AI returned an empty response."

    cleaned = raw_text.strip()
    # Strip markdown code block fences if present
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        # Try locating outermost JSON object braces
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                return (
                    None,
                    "The AI response could not be parsed as valid JSON. Please retry.",
                )
        else:
            return (
                None,
                "The AI response did not contain a valid JSON object. Please retry.",
            )

    if not isinstance(parsed, dict):
        return None, "The AI JSON response was not a JSON object."
    return parsed, None


def _call_groq_json(
    system_prompt: str,
    user_payload: Dict[str, Any],
    client: Optional[Any] = None,
    model: str = DEFAULT_GROQ_MODEL,
    temperature: float = 0.2,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Execute a Groq chat completion expecting JSON output, with full error handling.
    Accepts an optional injected client for deterministic unit testing.
    """
    if client is None:
        api_key = get_groq_api_key()
        if not api_key:
            return (
                None,
                "GROQ_API_KEY is missing. Add it to your .env file locally or to "
                "Streamlit Secrets for deployment.",
            )
        client = Groq(api_key=api_key, timeout=30.0)

    candidate_models = [model] + [m for m in FALLBACK_GROQ_MODELS if m != model]
    completion = None
    last_not_found = False

    for candidate in candidate_models:
        try:
            completion = client.chat.completions.create(
                model=candidate,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": json.dumps(user_payload, indent=2),
                    },
                ],
                temperature=temperature,
                response_format={"type": "json_object"},
            )
            last_not_found = False
            break
        except NotFoundError:
            last_not_found = True
            continue
        except AuthenticationError:
            return (
                None,
                "Groq API authentication failed. Please verify your GROQ_API_KEY.",
            )
        except RateLimitError:
            return (
                None,
                "Groq API rate limit reached. Please wait a moment and click retry.",
            )
        except (APIConnectionError, APITimeoutError):
            return (
                None,
                "Unable to connect to the Groq API (connection or timeout error). Please retry.",
            )
        except APIError:
            return (
                None,
                "The Groq API returned a service error. Please try again shortly.",
            )
        except Exception:
            return (
                None,
                "An unexpected error occurred while contacting the Groq API. Please retry.",
            )

    if last_not_found or completion is None:
        return (
            None,
            "No compatible Groq model was available for your API key. Please check your Groq project model settings.",
        )

    try:
        choices = getattr(completion, "choices", None)
        if not choices:
            return None, "The Groq API returned no completion choices. Please retry."
        content = getattr(choices[0].message, "content", None)
    except Exception:
        return None, "Malformed response structure received from Groq API."

    return extract_json_object(content or "")


def generate_weekly_progress_report(
    summary_payload: Dict[str, Any],
    user_notes: str = "",
    client: Optional[Any] = None,
    model: str = DEFAULT_GROQ_MODEL,
) -> Tuple[Optional[Dict[str, Any]], Optional[str], bool]:
    """
    Generate Task A: AI Weekly Progress Summary from aggregated metrics only.

    Returns:
        (report_dict_or_none, error_message_or_none, pain_detected_bool)
    """
    pain_detected = detect_pain_input(user_notes)
    system_prompt = _load_prompt_template("fitness_progress_prompt.txt")

    request_data = {
        "aggregated_workout_summary": summary_payload,
        "user_optional_notes": user_notes.strip() if user_notes else "None provided.",
        "pain_flag_triggered": pain_detected,
    }

    parsed, err = _call_groq_json(
        system_prompt=system_prompt,
        user_payload=request_data,
        client=client,
        model=model,
        temperature=0.25,
    )
    if err:
        return None, err, pain_detected

    required_keys = {
        "weekly_progress_summary",
        "performance_highlights",
        "consistency_feedback",
        "improvement_observations",
        "next_week_recommendations",
    }
    if not required_keys.issubset(parsed.keys()):
        missing = sorted(required_keys - set(parsed.keys()))
        return (
            None,
            f"AI progress report missed required section(s): {', '.join(missing)}. Please retry.",
            pain_detected,
        )

    return parsed, None, pain_detected


def generate_next_week_plan(
    summary_payload: Dict[str, Any],
    user_notes: str = "",
    feedback_hint: str = "",
    client: Optional[Any] = None,
    model: str = DEFAULT_GROQ_MODEL,
) -> Tuple[Optional[Dict[str, Any]], Optional[str], bool]:
    """
    Generate Task B: Next Week's 7-Day Workout Plan JSON from aggregated metrics.

    Returns:
        (plan_dict_or_none, error_message_or_none, pain_detected_bool)
    """
    pain_detected = detect_pain_input(user_notes)
    system_prompt = _load_prompt_template("weekly_plan_prompt.txt")

    request_data: Dict[str, Any] = {
        "aggregated_workout_summary": summary_payload,
        "user_optional_notes": user_notes.strip() if user_notes else "None provided.",
    }
    if feedback_hint:
        request_data["validation_feedback_to_fix"] = feedback_hint

    parsed, err = _call_groq_json(
        system_prompt=system_prompt,
        user_payload=request_data,
        client=client,
        model=model,
        temperature=0.2,
    )
    if err:
        return None, err, pain_detected

    return parsed, None, pain_detected
