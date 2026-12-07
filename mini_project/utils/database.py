"""SQLite persistence layer with strict per-user data isolation."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

import pandas as pd

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "fitness_coach.db"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def infer_category(weight_kg: float, duration_min: float) -> str:
    """Infer canonical exercise category from numeric workout metrics."""
    if float(duration_min) > 0 and float(weight_kg) == 0:
        return "Cardio"
    if float(weight_kg) > 0:
        return "Weighted"
    return "Bodyweight"


@contextmanager
def _get_connection(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    target = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    """Create database tables and indexes if they do not exist."""
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS workouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                workout_date TEXT NOT NULL,
                exercise TEXT NOT NULL,
                category TEXT NOT NULL,
                sets INTEGER NOT NULL,
                reps INTEGER NOT NULL,
                weight_kg REAL NOT NULL,
                duration_min REAL NOT NULL,
                effort REAL NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT 'manual',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_workouts_user_date
            ON workouts (user_id, workout_date);
            """
        )


def create_user(
    name: str,
    email: str,
    password_hash: str,
    db_path: Optional[Path] = None,
) -> Tuple[bool, Optional[int], str]:
    """Insert a new user record with unique lowercase email."""
    init_db(db_path)
    normalized_email = email.strip().lower()
    now = _utc_now_iso()
    try:
        with _get_connection(db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO users (name, email, password_hash, created_at)
                VALUES (?, ?, ?, ?);
                """,
                (name.strip(), normalized_email, password_hash, now),
            )
            return True, int(cur.lastrowid), "Account created successfully."
    except sqlite3.IntegrityError:
        return False, None, "An account with this email already exists."


def get_user_by_email(
    email: str,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a user row by normalized email."""
    init_db(db_path)
    normalized_email = email.strip().lower()
    with _get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?;",
            (normalized_email,),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(
    user_id: int,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch public user profile fields by user ID."""
    init_db(db_path)
    with _get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?;",
            (int(user_id),),
        ).fetchone()
    return dict(row) if row else None


def update_user_name(
    user_id: int,
    new_name: str,
    db_path: Optional[Path] = None,
) -> Tuple[bool, str]:
    """Update a user's display name."""
    cleaned = new_name.strip()
    if len(cleaned) < 2:
        return False, "Name must be at least 2 characters."
    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute(
            "UPDATE users SET name = ? WHERE id = ?;",
            (cleaned, int(user_id)),
        )
        if cur.rowcount == 0:
            return False, "User account not found."
    return True, "Profile name updated successfully."


def add_workout(
    user_id: int,
    workout_date: str,
    exercise: str,
    category: str,
    sets: int,
    reps: int,
    weight_kg: float,
    duration_min: float,
    effort: float,
    notes: str = "",
    source: str = "manual",
    db_path: Optional[Path] = None,
) -> int:
    """Insert a single workout record owned strictly by `user_id`."""
    init_db(db_path)
    now = _utc_now_iso()
    with _get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO workouts (
                user_id, workout_date, exercise, category,
                sets, reps, weight_kg, duration_min, effort,
                notes, source, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                int(user_id),
                str(workout_date)[:10],
                exercise.strip(),
                category.strip(),
                int(sets),
                int(reps),
                float(weight_kg),
                float(duration_min),
                float(effort),
                notes.strip(),
                source,
                now,
                now,
            ),
        )
        return int(cur.lastrowid)


def get_user_workouts(
    user_id: int,
    db_path: Optional[Path] = None,
) -> pd.DataFrame:
    """
    Fetch all workouts belonging strictly to `user_id` as a Pandas DataFrame.
    Returns columns compatible with analytics & validation pipelines.
    """
    init_db(db_path)
    with _get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, workout_date AS date, exercise, category,
                   sets, reps, weight_kg, duration_min, effort,
                   notes, source, created_at, updated_at
            FROM workouts
            WHERE user_id = ?
            ORDER BY workout_date ASC, id ASC;
            """,
            (int(user_id),),
        ).fetchall()

    columns = [
        "id",
        "date",
        "exercise",
        "category",
        "sets",
        "reps",
        "weight_kg",
        "duration_min",
        "effort",
        "notes",
        "source",
        "created_at",
        "updated_at",
    ]
    if not rows:
        return pd.DataFrame(columns=columns)

    df = pd.DataFrame([dict(r) for r in rows], columns=columns)
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df["sets"] = df["sets"].astype(int)
    df["reps"] = df["reps"].astype(int)
    df["weight_kg"] = df["weight_kg"].astype(float)
    df["duration_min"] = df["duration_min"].astype(float)
    df["effort"] = df["effort"].astype(float)
    return df


def get_workout_by_id(
    user_id: int,
    workout_id: int,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a single workout record ONLY if it belongs to `user_id`."""
    init_db(db_path)
    with _get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, user_id, workout_date, exercise, category,
                   sets, reps, weight_kg, duration_min, effort,
                   notes, source, created_at, updated_at
            FROM workouts
            WHERE id = ? AND user_id = ?;
            """,
            (int(workout_id), int(user_id)),
        ).fetchone()
    return dict(row) if row else None


def update_workout(
    user_id: int,
    workout_id: int,
    workout_date: str,
    exercise: str,
    category: str,
    sets: int,
    reps: int,
    weight_kg: float,
    duration_min: float,
    effort: float,
    notes: str = "",
    db_path: Optional[Path] = None,
) -> bool:
    """Update a workout record ONLY if it belongs to `user_id`."""
    init_db(db_path)
    now = _utc_now_iso()
    with _get_connection(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE workouts
            SET workout_date = ?, exercise = ?, category = ?,
                sets = ?, reps = ?, weight_kg = ?, duration_min = ?,
                effort = ?, notes = ?, updated_at = ?
            WHERE id = ? AND user_id = ?;
            """,
            (
                str(workout_date)[:10],
                exercise.strip(),
                category.strip(),
                int(sets),
                int(reps),
                float(weight_kg),
                float(duration_min),
                float(effort),
                notes.strip(),
                now,
                int(workout_id),
                int(user_id),
            ),
        )
        return cur.rowcount > 0


def delete_workout(
    user_id: int,
    workout_id: int,
    db_path: Optional[Path] = None,
) -> bool:
    """Delete a workout record ONLY if it belongs to `user_id`."""
    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM workouts WHERE id = ? AND user_id = ?;",
            (int(workout_id), int(user_id)),
        )
        return cur.rowcount > 0


def import_workouts_dedup(
    user_id: int,
    df: pd.DataFrame,
    source: str = "csv",
    db_path: Optional[Path] = None,
) -> Dict[str, int]:
    """
    Import validated workout rows for `user_id` while preventing accidental
    duplicate imports against existing user records and intra-CSV duplicates.
    """
    init_db(db_path)
    if df is None or df.empty:
        return {"total_submitted": 0, "imported_count": 0, "skipped_duplicates": 0}

    with _get_connection(db_path) as conn:
        existing_rows = conn.execute(
            """
            SELECT workout_date, exercise, sets, reps, weight_kg, duration_min, effort
            FROM workouts
            WHERE user_id = ?;
            """,
            (int(user_id),),
        ).fetchall()

        seen_signatures = {
            (
                str(r["workout_date"])[:10],
                str(r["exercise"]).strip().lower(),
                int(r["sets"]),
                int(r["reps"]),
                round(float(r["weight_kg"]), 2),
                round(float(r["duration_min"]), 2),
                round(float(r["effort"]), 2),
            )
            for r in existing_rows
        }

        now = _utc_now_iso()
        to_insert: List[Tuple[Any, ...]] = []
        skipped = 0

        for _, row in df.iterrows():
            date_str = pd.Timestamp(row["date"]).strftime("%Y-%m-%d")
            ex_str = str(row["exercise"]).strip()
            sets_v = int(row["sets"])
            reps_v = int(row["reps"])
            weight_v = round(float(row["weight_kg"]), 2)
            dur_v = round(float(row["duration_min"]), 2)
            effort_v = round(float(row["effort"]), 2)
            notes_v = str(row["notes"]).strip() if "notes" in df.columns and pd.notna(row.get("notes")) else ""

            sig = (date_str, ex_str.lower(), sets_v, reps_v, weight_v, dur_v, effort_v)
            if sig in seen_signatures:
                skipped += 1
                continue

            seen_signatures.add(sig)
            category = infer_category(weight_v, dur_v)
            to_insert.append(
                (
                    int(user_id),
                    date_str,
                    ex_str,
                    category,
                    sets_v,
                    reps_v,
                    weight_v,
                    dur_v,
                    effort_v,
                    notes_v,
                    source,
                    now,
                    now,
                )
            )

        if to_insert:
            conn.executemany(
                """
                INSERT INTO workouts (
                    user_id, workout_date, exercise, category,
                    sets, reps, weight_kg, duration_min, effort,
                    notes, source, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                to_insert,
            )

    return {
        "total_submitted": int(len(df)),
        "imported_count": int(len(to_insert)),
        "skipped_duplicates": int(skipped),
    }
