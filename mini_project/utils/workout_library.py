"""Workout exercise library and manual workout entry validation."""

from __future__ import annotations

from datetime import date
from typing import Dict, List

WORKOUT_LIBRARY: List[Dict[str, str]] = [
    {
        "exercise": "Bench Press",
        "category": "Weighted",
        "muscle_group": "Chest, Shoulders, Triceps",
        "description": "Barbell or dumbbell horizontal press for upper-body pushing strength.",
    },
    {
        "exercise": "Squats",
        "category": "Weighted",
        "muscle_group": "Quadriceps, Glutes, Core",
        "description": "Compound lower-body knee-dominant movement.",
    },
    {
        "exercise": "Push-ups",
        "category": "Bodyweight",
        "muscle_group": "Chest, Triceps, Core",
        "description": "Classic bodyweight horizontal pressing movement.",
    },
    {
        "exercise": "Shoulder Press",
        "category": "Weighted",
        "muscle_group": "Deltoids, Triceps",
        "description": "Overhead pressing strength exercise with barbell or dumbbells.",
    },
    {
        "exercise": "Lat Pulldown",
        "category": "Weighted",
        "muscle_group": "Latissimus Dorsi, Biceps",
        "description": "Vertical cable pulling movement targeting upper back width.",
    },
    {
        "exercise": "Running",
        "category": "Cardio",
        "muscle_group": "Cardiovascular, Lower Body",
        "description": "Outdoor or treadmill aerobic endurance session.",
    },
    {
        "exercise": "Cycling",
        "category": "Cardio",
        "muscle_group": "Cardiovascular, Quadriceps",
        "description": "Stationary or road cycling endurance training.",
    },
    {
        "exercise": "Deadlift",
        "category": "Weighted",
        "muscle_group": "Hamstrings, Glutes, Lower & Upper Back",
        "description": "Compound posterior-chain hip-hinge strength lift.",
    },
    {
        "exercise": "Bicep Curls",
        "category": "Weighted",
        "muscle_group": "Biceps, Forearms",
        "description": "Isolated elbow-flexion arm strength exercise.",
    },
    {
        "exercise": "Plank",
        "category": "Bodyweight",
        "muscle_group": "Core, Abdominals, Stabilizers",
        "description": "Isometric trunk stability hold.",
    },
    {
        "exercise": "Barbell Row",
        "category": "Weighted",
        "muscle_group": "Mid Back, Lats, Biceps",
        "description": "Horizontal barbell pulling movement for back thickness.",
    },
    {
        "exercise": "Pull-up",
        "category": "Bodyweight",
        "muscle_group": "Lats, Upper Back, Biceps",
        "description": "Bodyweight vertical pulling exercise.",
    },
    {
        "exercise": "Lunges",
        "category": "Bodyweight",
        "muscle_group": "Quadriceps, Glutes",
        "description": "Unilateral lower-body lunge movement.",
    },
    {
        "exercise": "Rowing",
        "category": "Cardio",
        "muscle_group": "Cardiovascular, Full Body",
        "description": "Ergometer rowing endurance conditioning.",
    },
]


def get_workout_library() -> List[Dict[str, str]]:
    """Return a copy of the curated workout library."""
    return [dict(item) for item in WORKOUT_LIBRARY]


def get_exercise_names() -> List[str]:
    """Return sorted exercise names from the library."""
    return [item["exercise"] for item in WORKOUT_LIBRARY]


def get_exercise_default_category(exercise_name: str) -> str:
    """Return the default category for a library exercise (fallback 'Weighted')."""
    target = exercise_name.strip().lower()
    for item in WORKOUT_LIBRARY:
        if item["exercise"].lower() == target:
            return item["category"]
    return "Weighted"


def validate_manual_workout_input(
    workout_date: date,
    exercise: str,
    category: str,
    sets: int,
    reps: int,
    weight_kg: float,
    duration_min: float,
    effort: float,
) -> List[str]:
    """Validate manual workout form fields before writing to SQLite."""
    errors: List[str] = []
    if workout_date is None:
        errors.append("Workout date is required.")
    if not exercise or not exercise.strip():
        errors.append("Exercise name cannot be empty.")
    if category not in {"Weighted", "Bodyweight", "Cardio"}:
        errors.append("Exercise category must be Weighted, Bodyweight, or Cardio.")

    if sets < 0 or reps < 0 or weight_kg < 0 or duration_min < 0:
        errors.append("Sets, reps, weight, and duration cannot be negative.")
    if effort < 1 or effort > 10:
        errors.append("Effort level must be between 1 and 10.")

    if category == "Weighted":
        if sets <= 0 or reps <= 0:
            errors.append("Weighted exercises require positive sets and reps.")
        if weight_kg <= 0:
            errors.append("Weighted exercises require weight_kg > 0 (use Bodyweight if 0 kg).")
    elif category == "Bodyweight":
        if sets <= 0 or reps <= 0:
            errors.append("Bodyweight exercises require positive sets and reps.")
    elif category == "Cardio":
        if duration_min <= 0:
            errors.append("Cardio exercises require duration_min > 0.")

    return errors
