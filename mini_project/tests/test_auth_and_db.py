"""Tests for authentication, SQLite per-user isolation, workout CRUD, library, and CSV dedup."""

from __future__ import annotations

from datetime import date

from utils.auth import authenticate_user, hash_password, register_user, verify_password
from utils.data_loader import get_sample_dataset_path, load_csv_file
from utils.database import (
    add_workout,
    delete_workout,
    get_user_workouts,
    get_workout_by_id,
    import_workouts_dedup,
    init_db,
    update_user_name,
    update_workout,
)
from utils.validation import validate_workout_dataframe
from utils.workout_library import get_exercise_names, validate_manual_workout_input


def test_password_hashing_and_verification():
    pw_hash = hash_password("StrongPass123!")
    assert pw_hash.startswith("pbkdf2_sha256$")
    assert verify_password("StrongPass123!", pw_hash) is True
    assert verify_password("WrongPassword", pw_hash) is False


def test_registration_login_and_duplicate_email(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)

    ok, user, msg = register_user("Alex Morgan", "Alex@Example.com", "secret123", "secret123", db_path=db_path)
    assert ok is True
    assert user is not None
    assert user["email"] == "alex@example.com"

    # Duplicate email rejected
    ok_dup, _, msg_dup = register_user("Other", "alex@example.com", "secret123", "secret123", db_path=db_path)
    assert ok_dup is False
    assert "exists" in msg_dup.lower()

    # Invalid login rejected
    ok_bad, _, _ = authenticate_user("alex@example.com", "wrongpw", db_path=db_path)
    assert ok_bad is False

    # Valid login succeeds
    ok_login, logged_user, _ = authenticate_user("ALEX@example.com", "secret123", db_path=db_path)
    assert ok_login is True
    assert logged_user["name"] == "Alex Morgan"

    # Profile update
    ok_prof, _ = update_user_name(logged_user["id"], "Alex M.", db_path=db_path)
    assert ok_prof is True


def test_per_user_isolation_and_workout_crud(tmp_path):
    db_path = tmp_path / "test.db"
    _, user_a, _ = register_user("User A", "a@test.com", "pass123", "pass123", db_path=db_path)
    _, user_b, _ = register_user("User B", "b@test.com", "pass123", "pass123", db_path=db_path)

    wid_a = add_workout(
        user_id=user_a["id"],
        workout_date="2026-12-01",
        exercise="Bench Press",
        category="Weighted",
        sets=3,
        reps=10,
        weight_kg=60.0,
        duration_min=0.0,
        effort=8.0,
        notes="Felt strong",
        db_path=db_path,
    )

    # User B must see 0 workouts and cannot view/edit/delete User A's workout
    assert get_user_workouts(user_b["id"], db_path=db_path).empty
    assert get_workout_by_id(user_b["id"], wid_a, db_path=db_path) is None
    assert (
        update_workout(
            user_b["id"], wid_a, "2026-12-01", "Squats", "Weighted", 3, 8, 80, 0, 8, "", db_path=db_path
        )
        is False
    )
    assert delete_workout(user_b["id"], wid_a, db_path=db_path) is False

    # User A can view, update, and delete their own workout
    df_a = get_user_workouts(user_a["id"], db_path=db_path)
    assert len(df_a) == 1
    assert df_a.iloc[0]["exercise"] == "Bench Press"

    assert (
        update_workout(
            user_a["id"], wid_a, "2026-12-01", "Bench Press", "Weighted", 4, 8, 65.0, 0.0, 9.0, "Updated PR", db_path=db_path
        )
        is True
    )
    updated = get_workout_by_id(user_a["id"], wid_a, db_path=db_path)
    assert updated["weight_kg"] == 65.0
    assert updated["notes"] == "Updated PR"

    assert delete_workout(user_a["id"], wid_a, db_path=db_path) is True
    assert get_user_workouts(user_a["id"], db_path=db_path).empty


def test_csv_import_duplicate_prevention(tmp_path):
    db_path = tmp_path / "test.db"
    _, user, _ = register_user("CSV User", "csv@test.com", "pass123", "pass123", db_path=db_path)

    raw_df, err, _ = load_csv_file(get_sample_dataset_path())
    assert err is None
    cleaned = validate_workout_dataframe(raw_df).cleaned_df

    first_import = import_workouts_dedup(user["id"], cleaned, source="csv", db_path=db_path)
    assert first_import["imported_count"] == 88
    assert first_import["skipped_duplicates"] == 0

    # Re-importing same CSV must skip all 88 duplicates
    second_import = import_workouts_dedup(user["id"], cleaned, source="csv", db_path=db_path)
    assert second_import["imported_count"] == 0
    assert second_import["skipped_duplicates"] == 88
    assert len(get_user_workouts(user["id"], db_path=db_path)) == 88


def test_workout_library_and_manual_validation():
    names = set(get_exercise_names())
    required_10 = {
        "Bench Press",
        "Squats",
        "Push-ups",
        "Shoulder Press",
        "Lat Pulldown",
        "Running",
        "Cycling",
        "Deadlift",
        "Bicep Curls",
        "Plank",
    }
    assert required_10.issubset(names)

    errs = validate_manual_workout_input(date(2026, 12, 1), "Bench Press", "Weighted", 3, 10, 0.0, 0.0, 7)
    assert any("weight_kg > 0" in e for e in errs)
    assert validate_manual_workout_input(date(2026, 12, 1), "Running", "Cardio", 0, 0, 0.0, 30.0, 7) == []
