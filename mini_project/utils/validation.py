"""Strict validation for uploaded workout CSV datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pandas as pd

REQUIRED_COLUMNS: List[str] = [
    "date",
    "exercise",
    "sets",
    "reps",
    "weight_kg",
    "duration_min",
    "effort",
]

NUMERIC_COLUMNS: List[str] = ["sets", "reps", "weight_kg", "duration_min", "effort"]


@dataclass
class ValidationResult:
    """Structured result of workout CSV validation."""

    is_valid: bool
    cleaned_df: Optional[pd.DataFrame] = None
    errors: List[str] = field(default_factory=list)
    invalid_rows: pd.DataFrame = field(default_factory=pd.DataFrame)
    metadata: Dict[str, Any] = field(default_factory=dict)


def _is_missing(value: Any) -> bool:
    """Return True if value is NaN, None, or an empty/whitespace string."""
    if pd.isna(value):
        return True
    if isinstance(value, str) and value.strip() == "":
        return True
    return False


def validate_workout_dataframe(df: Optional[pd.DataFrame]) -> ValidationResult:
    """
    Validate a raw workout DataFrame against all schema and domain rules.

    Never silently drops or coerces invalid rows into valid records.
    All invalid rows are collected with row numbers and clear error reasons.
    """
    if df is None:
        return ValidationResult(
            is_valid=False,
            errors=["No data was loaded from the CSV file."],
        )

    work_df = df.copy()
    work_df.columns = [str(c).replace("\ufeff", "").strip() for c in work_df.columns]

    missing_cols = [col for col in REQUIRED_COLUMNS if col not in work_df.columns]
    metadata: Dict[str, Any] = {
        "rows": int(len(work_df)),
        "columns": int(len(work_df.columns)),
        "present_columns": list(work_df.columns),
        "missing_columns": missing_cols,
        "date_range": "N/A",
    }

    if len(work_df.columns) == 0 or len(work_df) == 0:
        return ValidationResult(
            is_valid=False,
            errors=["The uploaded CSV file is empty (0 workout rows)."],
            metadata=metadata,
        )

    if missing_cols:
        return ValidationResult(
            is_valid=False,
            errors=[
                f"Missing required column(s): {', '.join(missing_cols)}. "
                f"Required columns are: {', '.join(REQUIRED_COLUMNS)}."
            ],
            metadata=metadata,
        )

    # Parse date and numeric columns without silently discarding errors
    parsed_dates = pd.to_datetime(work_df["date"], errors="coerce")
    valid_dates = parsed_dates.dropna()
    if not valid_dates.empty:
        metadata["date_range"] = (
            f"{valid_dates.min().strftime('%Y-%m-%d')} to "
            f"{valid_dates.max().strftime('%Y-%m-%d')}"
        )

    numeric_series: Dict[str, pd.Series] = {}
    for col in NUMERIC_COLUMNS:
        numeric_series[col] = pd.to_numeric(work_df[col], errors="coerce")

    invalid_records: List[Dict[str, Any]] = []

    for idx, row in work_df.iterrows():
        row_reasons: List[str] = []
        csv_row_num = int(idx) + 2  # +1 for 0-index, +1 for header row

        # Check missing values in required columns
        missing_fields = [col for col in REQUIRED_COLUMNS if _is_missing(row[col])]
        if missing_fields:
            row_reasons.append(f"Missing value(s) in: {', '.join(missing_fields)}")

        # Date validation
        if "date" not in missing_fields and pd.isna(parsed_dates.loc[idx]):
            row_reasons.append(f"Invalid date format '{row['date']}'")

        # Exercise validation
        if "exercise" not in missing_fields and not isinstance(row["exercise"], str):
            # Allow stringifiable non-empty names only if not purely numeric NaN
            if str(row["exercise"]).strip() == "":
                row_reasons.append("Exercise name cannot be blank")

        # Numeric checks
        parsed_vals: Dict[str, float] = {}
        for col in NUMERIC_COLUMNS:
            if col in missing_fields:
                continue
            val = numeric_series[col].loc[idx]
            if pd.isna(val):
                row_reasons.append(f"Non-numeric value '{row[col]}' in '{col}'")
            else:
                parsed_vals[col] = float(val)

        # Domain range checks when numeric parsing succeeded
        if "sets" in parsed_vals:
            if parsed_vals["sets"] < 0:
                row_reasons.append("Negative value in 'sets'")
            elif parsed_vals["sets"] % 1 != 0:
                row_reasons.append("'sets' must be a whole number")

        if "reps" in parsed_vals:
            if parsed_vals["reps"] < 0:
                row_reasons.append("Negative value in 'reps'")
            elif parsed_vals["reps"] % 1 != 0:
                row_reasons.append("'reps' must be a whole number")

        if "weight_kg" in parsed_vals and parsed_vals["weight_kg"] < 0:
            row_reasons.append("Negative value in 'weight_kg'")

        if "duration_min" in parsed_vals and parsed_vals["duration_min"] < 0:
            row_reasons.append("Negative value in 'duration_min'")

        if "effort" in parsed_vals:
            if parsed_vals["effort"] < 1 or parsed_vals["effort"] > 10:
                row_reasons.append(
                    f"Invalid effort value ({parsed_vals['effort']}); must be between 1 and 10"
                )

        # Activity consistency checks
        if all(k in parsed_vals for k in ("sets", "reps", "weight_kg", "duration_min")):
            sets_v = parsed_vals["sets"]
            reps_v = parsed_vals["reps"]
            weight_v = parsed_vals["weight_kg"]
            dur_v = parsed_vals["duration_min"]

            if dur_v == 0 and (sets_v <= 0 or reps_v <= 0):
                row_reasons.append(
                    "Strength exercises (duration_min = 0) require positive sets and reps"
                )
            elif dur_v > 0 and weight_v > 0 and (sets_v <= 0 or reps_v <= 0):
                row_reasons.append(
                    "Weighted entries require positive sets and reps"
                )

        if row_reasons:
            invalid_records.append(
                {
                    "csv_row": csv_row_num,
                    "date": row["date"],
                    "exercise": row["exercise"],
                    "sets": row["sets"],
                    "reps": row["reps"],
                    "weight_kg": row["weight_kg"],
                    "duration_min": row["duration_min"],
                    "effort": row["effort"],
                    "reason": "; ".join(row_reasons),
                }
            )

    if invalid_records:
        invalid_df = pd.DataFrame(invalid_records)
        return ValidationResult(
            is_valid=False,
            cleaned_df=None,
            errors=[
                f"Validation failed: {len(invalid_records)} row(s) contain invalid or missing data. "
                "Please fix the highlighted rows in your CSV and upload again."
            ],
            invalid_rows=invalid_df,
            metadata=metadata,
        )

    # Build clean typed DataFrame
    cleaned = pd.DataFrame(
        {
            "date": parsed_dates.dt.normalize(),
            "exercise": work_df["exercise"].astype(str).str.strip(),
            "sets": numeric_series["sets"].astype(int),
            "reps": numeric_series["reps"].astype(int),
            "weight_kg": numeric_series["weight_kg"].astype(float),
            "duration_min": numeric_series["duration_min"].astype(float),
            "effort": numeric_series["effort"].astype(float),
        }
    )
    cleaned = cleaned.sort_values("date").reset_index(drop=True)

    return ValidationResult(
        is_valid=True,
        cleaned_df=cleaned,
        errors=[],
        invalid_rows=pd.DataFrame(),
        metadata=metadata,
    )
