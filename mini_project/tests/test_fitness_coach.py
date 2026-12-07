"""Automated test suite covering all required AI-33 test cases."""

from __future__ import annotations

import io
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pandas as pd
import pytest
from groq import APIConnectionError, RateLimitError

from utils.ai_service import (
    PAIN_CONSULTATION_NOTICE,
    detect_pain_input,
    extract_json_object,
    generate_next_week_plan,
    generate_weekly_progress_report,
)
from utils.analytics import (
    build_ai_summary_payload,
    calculate_missed_days_for_period,
    calculate_personal_bests,
    get_consistency_metrics,
    get_overview_metrics,
)
from utils.data_loader import get_sample_dataset_path, load_csv_file
from utils.plan_validator import validate_weekly_volume_rule
from utils.validation import validate_workout_dataframe


def _make_mock_groq_client(response_content: str | None = None, side_effect=None):
    """Build a mock Groq client matching client.chat.completions.create(...)."""
    client = MagicMock()
    if side_effect is not None:
        client.chat.completions.create.side_effect = side_effect
    else:
        msg = SimpleNamespace(content=response_content)
        choice = SimpleNamespace(message=msg)
        client.chat.completions.create.return_value = SimpleNamespace(choices=[choice])
    return client


# TC-01: Valid CSV with at least 80 rows
def test_tc01_valid_csv_at_least_80_rows():
    raw_df, err, meta = load_csv_file(get_sample_dataset_path())
    assert err is None
    assert meta["rows"] >= 80
    res = validate_workout_dataframe(raw_df)
    assert res.is_valid is True
    assert res.cleaned_df is not None
    assert len(res.cleaned_df) >= 80


# TC-02: Empty CSV
def test_tc02_empty_csv():
    empty_buf = io.StringIO("")
    raw_df, err, _ = load_csv_file(empty_buf)
    assert raw_df is None
    assert err is not None and "empty" in err.lower()

    header_only_buf = io.StringIO("date,exercise,sets,reps,weight_kg,duration_min,effort\n")
    raw_df2, err2, _ = load_csv_file(header_only_buf)
    assert err2 is None
    res = validate_workout_dataframe(raw_df2)
    assert res.is_valid is False
    assert any("empty" in e.lower() for e in res.errors)


# TC-03: CSV missing required columns
def test_tc03_missing_required_columns():
    csv_text = "date,exercise,sets,reps\n2026-11-01,Squat,3,8\n"
    raw_df, err, _ = load_csv_file(io.StringIO(csv_text))
    assert err is None
    res = validate_workout_dataframe(raw_df)
    assert res.is_valid is False
    assert any("missing required column" in e.lower() for e in res.errors)


# TC-04: Invalid date format
def test_tc04_invalid_date_format():
    csv_text = (
        "date,exercise,sets,reps,weight_kg,duration_min,effort\n"
        "2026-11-01,Squat,3,8,60,0,7\n"
        "2026-99-99,Bench Press,3,8,50,0,7\n"
    )
    raw_df, _, _ = load_csv_file(io.StringIO(csv_text))
    res = validate_workout_dataframe(raw_df)
    assert res.is_valid is False
    assert len(res.invalid_rows) == 1
    assert "invalid date" in res.invalid_rows.iloc[0]["reason"].lower()


# TC-05: Negative weight
def test_tc05_negative_weight():
    csv_text = (
        "date,exercise,sets,reps,weight_kg,duration_min,effort\n"
        "2026-11-01,Squat,3,8,-20,0,7\n"
    )
    raw_df, _, _ = load_csv_file(io.StringIO(csv_text))
    res = validate_workout_dataframe(raw_df)
    assert res.is_valid is False
    assert len(res.invalid_rows) == 1
    assert "negative" in res.invalid_rows.iloc[0]["reason"].lower()


# TC-06: Invalid effort value
def test_tc06_invalid_effort_value():
    csv_text = (
        "date,exercise,sets,reps,weight_kg,duration_min,effort\n"
        "2026-11-01,Squat,3,8,60,0,12\n"
        "2026-11-02,Bench Press,3,8,50,0,0\n"
    )
    raw_df, _, _ = load_csv_file(io.StringIO(csv_text))
    res = validate_workout_dataframe(raw_df)
    assert res.is_valid is False
    assert len(res.invalid_rows) == 2
    assert all("effort" in r.lower() for r in res.invalid_rows["reason"])


# TC-07: First week with no history
def test_tc07_first_week_no_history():
    csv_text = (
        "date,exercise,sets,reps,weight_kg,duration_min,effort\n"
        "2026-11-30,Squat,3,8,60,0,7\n"
        "2026-12-02,Bench Press,3,8,50,0,7\n"
    )
    raw_df, _, _ = load_csv_file(io.StringIO(csv_text))
    val = validate_workout_dataframe(raw_df)
    assert val.is_valid is True
    overview = get_overview_metrics(val.cleaned_df)
    assert overview["is_first_week_no_history"] is True

    sample_plan = {
        "plan": [
            {"day": "Monday", "exercise": "Squat", "sets": 3, "reps": 8},
            {"day": "Tuesday", "exercise": "Rest", "sets": 0, "reps": 0},
            {"day": "Wednesday", "exercise": "Bench Press", "sets": 3, "reps": 8},
            {"day": "Thursday", "exercise": "Rest", "sets": 0, "reps": 0},
            {"day": "Friday", "exercise": "Squat", "sets": 3, "reps": 8},
            {"day": "Saturday", "exercise": "Rest", "sets": 0, "reps": 0},
            {"day": "Sunday", "exercise": "Rest", "sets": 0, "reps": 0},
        ]
    }
    plan_res = validate_weekly_volume_rule(sample_plan, val.cleaned_df)
    assert plan_res.status_code == "BASELINE_APPROVED"
    assert plan_res.comparison_available is False
    assert plan_res.previous_week_volume_kg is None


# TC-08: Week with a missed workout
def test_tc08_week_with_missed_workout():
    # Week 1 (2026-11-02), skipped Week 2 (2026-11-09), Week 3 (2026-11-16)
    csv_text = (
        "date,exercise,sets,reps,weight_kg,duration_min,effort\n"
        "2026-11-02,Squat,3,8,60,0,7\n"
        "2026-11-04,Bench Press,3,8,50,0,7\n"
        "2026-11-16,Squat,3,8,62.5,0,8\n"
    )
    raw_df, _, _ = load_csv_file(io.StringIO(csv_text))
    val = validate_workout_dataframe(raw_df)
    assert val.is_valid is True
    cons = get_consistency_metrics(val.cleaned_df)
    assert "2026-11-09" in cons["zero_workout_weeks"]

    missed = calculate_missed_days_for_period(
        val.cleaned_df,
        pd.Timestamp("2026-11-02").date(),
        pd.Timestamp("2026-11-22").date(),
        target_days_per_week=3,
    )
    assert missed["trained_days"] == 3
    assert missed["expected_training_days"] == 9
    assert missed["missed_target_days"] == 6


# TC-09: Groq API failure
def test_tc09_groq_api_failure():
    raw_df, _, _ = load_csv_file(get_sample_dataset_path())
    cleaned = validate_workout_dataframe(raw_df).cleaned_df
    summary = build_ai_summary_payload(cleaned)

    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    conn_client = _make_mock_groq_client(side_effect=APIConnectionError(request=req))
    report, err, _ = generate_weekly_progress_report(summary, client=conn_client)
    assert report is None
    assert err is not None and "connect" in err.lower()

    resp = httpx.Response(429, request=req)
    rate_client = _make_mock_groq_client(
        side_effect=RateLimitError("rate limit", response=resp, body=None)
    )
    plan, err2, _ = generate_next_week_plan(summary, client=rate_client)
    assert plan is None
    assert err2 is not None and "rate limit" in err2.lower()


# TC-10: Invalid AI-generated JSON
def test_tc10_invalid_ai_json():
    raw_df, _, _ = load_csv_file(get_sample_dataset_path())
    cleaned = validate_workout_dataframe(raw_df).cleaned_df
    summary = build_ai_summary_payload(cleaned)

    bad_client = _make_mock_groq_client(response_content="Here is your plan: {not valid json!!")
    plan, err, _ = generate_next_week_plan(summary, client=bad_client)
    assert plan is None
    assert err is not None and "json" in err.lower()

    parsed_empty, err_empty = extract_json_object("")
    assert parsed_empty is None
    assert err_empty is not None


# TC-11: AI plan exceeding the 10% limit
def test_tc11_plan_exceeding_10_percent_limit():
    raw_df, _, _ = load_csv_file(get_sample_dataset_path())
    cleaned = validate_workout_dataframe(raw_df).cleaned_df
    # Latest week Squat reference weight is 80 kg; previous week total weighted volume is 16,345 kg
    # Max allowed = 17,979.5 kg. Let's propose 7 days x 5 sets x 10 reps x 80 kg = 28,000 kg
    excessive_plan = {
        "plan": [
            {"day": d, "exercise": "Squat", "sets": 5, "reps": 10}
            for d in [
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
                "Sunday",
            ]
        ]
    }
    res = validate_weekly_volume_rule(excessive_plan, cleaned)
    assert res.is_approved is False
    assert res.status_code == "REJECTED"
    assert res.proposed_volume_kg > res.max_allowed_volume_kg


# TC-12: Valid AI plan within the 10% limit
def test_tc12_valid_plan_within_10_percent_limit():
    raw_df, _, _ = load_csv_file(get_sample_dataset_path())
    cleaned = validate_workout_dataframe(raw_df).cleaned_df
    # Total weighted volume here:
    # Mon Squat: 4*8*80 = 2560
    # Mon Bench Press: 4*8*62.5 = 2000
    # Wed Deadlift: 3*5*95 = 1425
    # Wed Lat Pulldown: 4*10*57.5 = 2300
    # Fri Squat: 4*8*80 = 2560
    # Fri Barbell Row: 4*10*57.5 = 2300
    # Total = 13,145 kg <= 17,979.5 kg
    valid_plan = {
        "plan": [
            {"day": "Monday", "exercise": "Squat", "sets": 4, "reps": 8},
            {"day": "Monday", "exercise": "Bench Press", "sets": 4, "reps": 8},
            {"day": "Tuesday", "exercise": "Running", "sets": 0, "reps": 0},
            {"day": "Wednesday", "exercise": "Deadlift", "sets": 3, "reps": 5},
            {"day": "Wednesday", "exercise": "Lat Pulldown", "sets": 4, "reps": 10},
            {"day": "Thursday", "exercise": "Rest", "sets": 0, "reps": 0},
            {"day": "Friday", "exercise": "Squat", "sets": 4, "reps": 8},
            {"day": "Friday", "exercise": "Barbell Row", "sets": 4, "reps": 10},
            {"day": "Saturday", "exercise": "Push-up", "sets": 4, "reps": 16},
            {"day": "Sunday", "exercise": "Rest", "sets": 0, "reps": 0},
        ]
    }
    res = validate_weekly_volume_rule(valid_plan, cleaned)
    assert res.is_approved is True
    assert res.status_code == "APPROVED"
    assert res.previous_week_volume_kg == 16345.0
    assert res.max_allowed_volume_kg == 17979.5
    assert res.proposed_volume_kg == 13145.0
    running_rows = [b for b in res.breakdown if b["exercise"] == "Running"]
    assert len(running_rows) == 1 and running_rows[0]["modality"] == "Cardio"

    # Unrecognized exercise must be rejected
    bad_ex_plan = {
        "plan": [
            {"day": "Monday", "exercise": "Unlogged Cable Fly", "sets": 3, "reps": 10},
        ]
    }
    bad_res = validate_weekly_volume_rule(bad_ex_plan, cleaned)
    assert bad_res.is_approved is False
    assert bad_res.status_code == "REJECTED"


# Additional safety & PR checks
def test_pain_keyword_detection_and_personal_bests():
    assert detect_pain_input("My shoulder has sharp pain during bench press") is True
    assert detect_pain_input("Feeling great and energized") is False
    assert "healthcare professional" in PAIN_CONSULTATION_NOTICE.lower()

    raw_df, _, _ = load_csv_file(get_sample_dataset_path())
    cleaned = validate_workout_dataframe(raw_df).cleaned_df
    pbs = calculate_personal_bests(cleaned)
    plank = pbs[pbs["exercise"] == "Plank Hold"].iloc[0]
    squat = pbs[pbs["exercise"] == "Squat"].iloc[0]
    assert plank["is_newly_achieved"] == False  # noqa: E712 (only 1 record, cannot verify vs earlier)
    assert squat["is_newly_achieved"] == True  # noqa: E712 (80 kg > earlier 77.5 kg)
