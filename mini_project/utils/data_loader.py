"""CSV file loading utilities for Fitness Log Progress Coach."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pandas as pd


def load_csv_file(
    source: Any,
) -> Tuple[Optional[pd.DataFrame], Optional[str], Dict[str, Any]]:
    """
    Safely read a workout CSV file from a file path or Streamlit UploadedFile.

    Returns:
        (dataframe_or_none, error_message_or_none, metadata_dict)
    """
    metadata: Dict[str, Any] = {
        "rows": 0,
        "columns": 0,
        "column_names": [],
        "date_range": "N/A",
    }

    try:
        if hasattr(source, "seek"):
            source.seek(0)
        df = pd.read_csv(source)
    except pd.errors.EmptyDataError:
        return None, "The uploaded CSV file is empty or contains no headers.", metadata
    except pd.errors.ParserError:
        return (
            None,
            "Unable to parse the CSV file. Please verify it is a valid comma-separated CSV.",
            metadata,
        )
    except UnicodeDecodeError:
        return (
            None,
            "Unable to decode the file. Please save the CSV using UTF-8 encoding.",
            metadata,
        )
    except FileNotFoundError:
        return None, "The requested CSV file could not be found.", metadata
    except Exception:
        return (
            None,
            "An unexpected error occurred while reading the CSV file. Please check the file format.",
            metadata,
        )

    # Clean whitespace and potential UTF-8 BOM from column headers
    df.columns = [str(col).replace("\ufeff", "").strip() for col in df.columns]

    metadata["rows"] = int(len(df))
    metadata["columns"] = int(len(df.columns))
    metadata["column_names"] = list(df.columns)

    if "date" in df.columns and len(df) > 0:
        parsed_dates = pd.to_datetime(df["date"], errors="coerce")
        valid_dates = parsed_dates.dropna()
        if not valid_dates.empty:
            min_d = valid_dates.min().strftime("%Y-%m-%d")
            max_d = valid_dates.max().strftime("%Y-%m-%d")
            metadata["date_range"] = f"{min_d} to {max_d}"

    return df, None, metadata


def get_sample_dataset_path() -> Path:
    """Return the absolute path to the bundled synthetic sample dataset."""
    return Path(__file__).resolve().parent.parent / "data" / "workout_log.csv"
