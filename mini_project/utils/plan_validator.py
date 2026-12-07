"""Python-enforced 10% weekly volume limit and workout plan validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from utils.analytics import (
    enrich_workout_dataframe,
    get_overview_metrics,
    get_weekly_volume_tables,
    get_weighted_reference_weights,
)

VALID_DAYS = {
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
}


@dataclass
class PlanValidationResult:
    """Result of Python-side validation for an AI-generated next-week plan."""

    is_valid_schema: bool
    is_approved: bool
    status_code: str  # "APPROVED", "BASELINE_APPROVED", "REJECTED", "INVALID_SCHEMA"
    message: str
    previous_week_volume_kg: Optional[float]
    proposed_volume_kg: float
    max_allowed_volume_kg: Optional[float]
    comparison_available: bool
    breakdown: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


def validate_plan_schema(
    plan_data: Any,
) -> Tuple[bool, List[Dict[str, Any]], List[str]]:
    """
    Verify that the AI response matches:
    { "plan": [ { "day": str, "exercise": str, "sets": int, "reps": int }, ... ] }
    """
    errors: List[str] = []
    if not isinstance(plan_data, dict):
        return False, [], ["AI response JSON must be an object containing a 'plan' list."]

    plan_list = plan_data.get("plan")
    if not isinstance(plan_list, list) or len(plan_list) == 0:
        return False, [], ["AI JSON must contain a non-empty 'plan' array."]

    cleaned_entries: List[Dict[str, Any]] = []
    for i, entry in enumerate(plan_list, start=1):
        if not isinstance(entry, dict):
            errors.append(f"Plan entry #{i} is not a JSON object.")
            continue

        day = entry.get("day")
        exercise = entry.get("exercise")
        sets = entry.get("sets")
        reps = entry.get("reps")

        if not isinstance(day, str) or not day.strip():
            errors.append(f"Plan entry #{i} has missing or invalid 'day'.")
            continue
        if not isinstance(exercise, str) or not exercise.strip():
            errors.append(f"Plan entry #{i} has missing or invalid 'exercise'.")
            continue

        if isinstance(sets, bool) or not isinstance(sets, int) or sets < 0:
            errors.append(f"Plan entry #{i} ('{exercise}') must have integer 'sets' >= 0.")
            continue
        if isinstance(reps, bool) or not isinstance(reps, int) or reps < 0:
            errors.append(f"Plan entry #{i} ('{exercise}') must have integer 'reps' >= 0.")
            continue

        cleaned_entries.append(
            {
                "day": day.strip(),
                "exercise": exercise.strip(),
                "sets": int(sets),
                "reps": int(reps),
            }
        )

    if errors:
        return False, [], errors

    return True, cleaned_entries, []


def validate_weekly_volume_rule(
    plan_data: Any,
    df: pd.DataFrame,
) -> PlanValidationResult:
    """
    Strictly enforce the 10% weekly volume increase rule in Python.

    Formula:
        Maximum Allowed Volume = Previous Week Volume * 1.10

    Never trusts the AI to self-enforce the rule.
    Handles first-week (no prior history) without inventing a previous volume.
    """
    schema_ok, entries, schema_errors = validate_plan_schema(plan_data)
    if not schema_ok:
        return PlanValidationResult(
            is_valid_schema=False,
            is_approved=False,
            status_code="INVALID_SCHEMA",
            message="The generated workout plan did not match the required JSON schema.",
            previous_week_volume_kg=None,
            proposed_volume_kg=0.0,
            max_allowed_volume_kg=None,
            comparison_available=False,
            errors=schema_errors,
        )

    enriched = enrich_workout_dataframe(df)
    if enriched.empty:
        return PlanValidationResult(
            is_valid_schema=True,
            is_approved=False,
            status_code="REJECTED",
            message="Cannot validate plan because no workout dataset is loaded.",
            previous_week_volume_kg=None,
            proposed_volume_kg=0.0,
            max_allowed_volume_kg=None,
            comparison_available=False,
            errors=["No workout history available."],
        )

    overview = get_overview_metrics(enriched)
    has_prior_history = not overview["is_first_week_no_history"]
    volumes = get_weekly_volume_tables(enriched)
    weighted_totals = volumes["weighted_totals"]
    bw_totals = volumes["bodyweight_totals"]

    ref_weights = get_weighted_reference_weights(enriched)
    known_bw = {
        ex.strip().lower()
        for ex in enriched.loc[enriched["category"] == "bodyweight", "exercise"].unique()
    }
    known_cardio = {
        ex.strip().lower()
        for ex in enriched.loc[enriched["category"] == "cardio", "exercise"].unique()
    }

    proposed_weighted_vol = 0.0
    proposed_bw_reps = 0
    breakdown: List[Dict[str, Any]] = []
    unrecognized_exercises: List[str] = []

    for item in entries:
        ex_name = item["exercise"]
        ex_key = ex_name.lower()
        sets = item["sets"]
        reps = item["reps"]

        # Simple singular/plural normalization fallback when exact name isn't matched
        def _resolve_key(mapping, key: str):
            if key in mapping:
                return key
            if key.endswith("s") and key[:-1] in mapping:
                return key[:-1]
            if f"{key}s" in mapping:
                return f"{key}s"
            return None

        if _resolve_key(known_cardio, ex_key) is not None:
            breakdown.append(
                {
                    "day": item["day"],
                    "exercise": ex_name,
                    "sets": sets,
                    "reps": reps,
                    "modality": "Cardio",
                    "reference_weight_kg": 0.0,
                    "planned_volume_kg": 0.0,
                }
            )
            continue

        if ex_key == "rest" or (sets == 0 and reps == 0):
            breakdown.append(
                {
                    "day": item["day"],
                    "exercise": "Rest" if ex_key == "rest" else ex_name,
                    "sets": 0,
                    "reps": 0,
                    "modality": "Rest",
                    "reference_weight_kg": 0.0,
                    "planned_volume_kg": 0.0,
                }
            )
            continue

        resolved_weighted_key = _resolve_key(ref_weights, ex_key)
        if resolved_weighted_key is not None:
            canonical, ref_w = ref_weights[resolved_weighted_key]
            entry_vol = round(sets * reps * ref_w, 2)
            proposed_weighted_vol += entry_vol
            breakdown.append(
                {
                    "day": item["day"],
                    "exercise": canonical,
                    "sets": sets,
                    "reps": reps,
                    "modality": "Weighted",
                    "reference_weight_kg": ref_w,
                    "planned_volume_kg": entry_vol,
                }
            )
        elif _resolve_key(known_bw, ex_key) is not None:
            proposed_bw_reps += sets * reps
            breakdown.append(
                {
                    "day": item["day"],
                    "exercise": ex_name,
                    "sets": sets,
                    "reps": reps,
                    "modality": "Bodyweight",
                    "reference_weight_kg": 0.0,
                    "planned_volume_kg": 0.0,
                }
            )
        else:
            unrecognized_exercises.append(ex_name)
            breakdown.append(
                {
                    "day": item["day"],
                    "exercise": ex_name,
                    "sets": sets,
                    "reps": reps,
                    "modality": "Unrecognized",
                    "reference_weight_kg": 0.0,
                    "planned_volume_kg": 0.0,
                }
            )

    proposed_weighted_vol = round(proposed_weighted_vol, 2)

    if unrecognized_exercises:
        return PlanValidationResult(
            is_valid_schema=True,
            is_approved=False,
            status_code="REJECTED",
            message=(
                "Plan rejected: includes exercise(s) not present in your logged workout history "
                f"({', '.join(sorted(set(unrecognized_exercises)))}), so safe weight-based volume "
                "cannot be verified against the 10% rule."
            ),
            previous_week_volume_kg=(
                round(float(weighted_totals.iloc[-1]["total_volume_kg"]), 2)
                if has_prior_history and not weighted_totals.empty
                else None
            ),
            proposed_volume_kg=proposed_weighted_vol,
            max_allowed_volume_kg=(
                round(float(weighted_totals.iloc[-1]["total_volume_kg"]) * 1.10, 2)
                if has_prior_history and not weighted_totals.empty
                else None
            ),
            comparison_available=has_prior_history,
            breakdown=breakdown,
            errors=[
                f"Unrecognized exercise(s): {', '.join(sorted(set(unrecognized_exercises)))}"
            ],
        )

    # Case 1: First week with no prior week history -> do NOT invent previous volume
    if not has_prior_history:
        active_entries = [b for b in breakdown if b["modality"] != "Rest"]
        active_days = len({b["day"].strip().lower() for b in active_entries})
        excessive_entries = [
            b for b in active_entries if b["sets"] > 4 or b["reps"] > 15
        ]
        if active_days > 5 or excessive_entries:
            return PlanValidationResult(
                is_valid_schema=True,
                is_approved=False,
                status_code="REJECTED",
                message=(
                    "Plan rejected under safe first-week baseline limits: keep starter plans "
                    "to at most 5 active days, <= 4 sets, and <= 15 reps per exercise."
                ),
                previous_week_volume_kg=None,
                proposed_volume_kg=proposed_weighted_vol,
                max_allowed_volume_kg=None,
                comparison_available=False,
                breakdown=breakdown,
                errors=["First-week safe baseline ceiling exceeded."],
            )

        return PlanValidationResult(
            is_valid_schema=True,
            is_approved=True,
            status_code="BASELINE_APPROVED",
            message=(
                "First week detected with no prior week history: 10% week-over-week comparison "
                "cannot yet be performed. Approved under conservative baseline limits."
            ),
            previous_week_volume_kg=None,
            proposed_volume_kg=proposed_weighted_vol,
            max_allowed_volume_kg=None,
            comparison_available=False,
            breakdown=breakdown,
        )

    # Case 2: Multi-week history exists
    previous_week_vol = round(float(weighted_totals.iloc[-1]["total_volume_kg"]), 2)

    # Subcase 2a: User has multi-week history, but 0 weighted volume in previous week (e.g. bodyweight/cardio only)
    if previous_week_vol == 0.0:
        prev_bw_reps = int(bw_totals.iloc[-1]["total_reps"]) if not bw_totals.empty else 0
        if proposed_weighted_vol > 0:
            return PlanValidationResult(
                is_valid_schema=True,
                is_approved=False,
                status_code="REJECTED",
                message=(
                    "Plan rejected: previous week had 0 kg weighted volume, so weighted "
                    "exercises cannot be validated via the 10% weighted progression limit."
                ),
                previous_week_volume_kg=0.0,
                proposed_volume_kg=proposed_weighted_vol,
                max_allowed_volume_kg=0.0,
                comparison_available=True,
                breakdown=breakdown,
                errors=["Previous week weighted volume is 0 kg."],
            )
        if prev_bw_reps > 0 and proposed_bw_reps > round(prev_bw_reps * 1.10, 2):
            return PlanValidationResult(
                is_valid_schema=True,
                is_approved=False,
                status_code="REJECTED",
                message=(
                    f"Plan rejected: proposed bodyweight reps ({proposed_bw_reps}) exceed "
                    f"110% of previous week's bodyweight reps ({prev_bw_reps})."
                ),
                previous_week_volume_kg=0.0,
                proposed_volume_kg=0.0,
                max_allowed_volume_kg=0.0,
                comparison_available=True,
                breakdown=breakdown,
                errors=["Bodyweight repetition volume exceeded 10% limit."],
            )
        return PlanValidationResult(
            is_valid_schema=True,
            is_approved=True,
            status_code="APPROVED",
            message="Approved for non-weighted (bodyweight/cardio) training history within safe limits.",
            previous_week_volume_kg=0.0,
            proposed_volume_kg=0.0,
            max_allowed_volume_kg=0.0,
            comparison_available=True,
            breakdown=breakdown,
        )

    # Subcase 2b: Standard weighted 10% validation
    max_allowed_vol = round(previous_week_vol * 1.10, 2)
    if proposed_weighted_vol <= max_allowed_vol:
        return PlanValidationResult(
            is_valid_schema=True,
            is_approved=True,
            status_code="APPROVED",
            message=(
                f"APPROVED: Proposed weighted volume ({proposed_weighted_vol:,.2f} kg) is within "
                f"the maximum allowed 10% limit ({max_allowed_vol:,.2f} kg)."
            ),
            previous_week_volume_kg=previous_week_vol,
            proposed_volume_kg=proposed_weighted_vol,
            max_allowed_volume_kg=max_allowed_vol,
            comparison_available=True,
            breakdown=breakdown,
        )

    excess_kg = round(proposed_weighted_vol - max_allowed_vol, 2)
    return PlanValidationResult(
        is_valid_schema=True,
        is_approved=False,
        status_code="REJECTED",
        message=(
            f"REJECTED: Proposed weighted volume ({proposed_weighted_vol:,.2f} kg) exceeds "
            f"the maximum allowed 10% limit ({max_allowed_vol:,.2f} kg) by {excess_kg:,.2f} kg."
        ),
        previous_week_volume_kg=previous_week_vol,
        proposed_volume_kg=proposed_weighted_vol,
        max_allowed_volume_kg=max_allowed_vol,
        comparison_available=True,
        breakdown=breakdown,
        errors=[
            f"10% weekly volume limit exceeded by {excess_kg:,.2f} kg."
        ],
    )
