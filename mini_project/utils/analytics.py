"""Pandas-based workout analytics for Fitness Log Progress Coach."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


def enrich_workout_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Add derived category, separate volume metrics, and Monday-start week columns."""
    if df is None or df.empty:
        return pd.DataFrame()

    enriched = df.copy()
    enriched["date"] = pd.to_datetime(enriched["date"]).dt.normalize()

    if "category" in enriched.columns:
        normalized_cat = enriched["category"].astype(str).str.strip().str.lower()
        valid_cats = normalized_cat.isin(["weighted", "bodyweight", "cardio"])
        inferred = np.select(
            [
                (enriched["duration_min"] > 0) & (enriched["weight_kg"] == 0),
                (enriched["weight_kg"] > 0),
            ],
            ["cardio", "weighted"],
            default="bodyweight",
        )
        enriched["category"] = np.where(valid_cats, normalized_cat, inferred)
    else:
        conditions = [
            (enriched["duration_min"] > 0) & (enriched["weight_kg"] == 0),
            (enriched["weight_kg"] > 0),
        ]
        choices = ["cardio", "weighted"]
        enriched["category"] = np.select(conditions, choices, default="bodyweight")

    enriched["weighted_volume_kg"] = np.where(
        enriched["category"] == "weighted",
        enriched["sets"] * enriched["reps"] * enriched["weight_kg"],
        0.0,
    )
    enriched["bodyweight_reps"] = np.where(
        enriched["category"] == "bodyweight",
        enriched["sets"] * enriched["reps"],
        0,
    )
    enriched["cardio_minutes"] = np.where(
        enriched["category"] == "cardio",
        enriched["duration_min"],
        0.0,
    )

    # Week starting Monday (W-SUN period starts on Monday)
    enriched["week_start"] = (
        enriched["date"]
        .dt.to_period("W-SUN")
        .apply(lambda p: p.start_time.normalize())
    )
    enriched["week_label"] = enriched["week_start"].dt.strftime("%Y-%m-%d")
    return enriched


def get_spanned_weeks(enriched: pd.DataFrame) -> pd.DatetimeIndex:
    """Return every Monday-start week from first logged week to last logged week."""
    if enriched.empty:
        return pd.DatetimeIndex([])
    min_week = enriched["week_start"].min()
    max_week = enriched["week_start"].max()
    return pd.date_range(start=min_week, end=max_week, freq="W-MON")


def get_overview_metrics(df: pd.DataFrame) -> Dict[str, Any]:
    """Calculate core summary metrics strictly using Pandas."""
    enriched = enrich_workout_dataframe(df)
    if enriched.empty:
        return {
            "total_records": 0,
            "total_workout_days": 0,
            "num_spanned_weeks": 0,
            "avg_training_days_per_week": 0.0,
            "latest_week_training_days": 0,
            "latest_week_workout_count": 0,
            "current_calendar_week_workouts": 0,
            "avg_effort": 0.0,
            "date_min": None,
            "date_max": None,
            "is_first_week_no_history": True,
        }

    spanned_weeks = get_spanned_weeks(enriched)
    total_workout_days = int(enriched["date"].dt.date.nunique())
    num_spanned_weeks = int(len(spanned_weeks))
    latest_week = spanned_weeks.max()
    latest_week_days = int(
        enriched.loc[enriched["week_start"] == latest_week, "date"].dt.date.nunique()
    )
    latest_week_count = int((enriched["week_start"] == latest_week).sum())

    today_ts = pd.Timestamp.now().normalize()
    current_week_start = today_ts.to_period("W-SUN").start_time.normalize()
    current_cal_week_count = int((enriched["week_start"] == current_week_start).sum())

    return {
        "total_records": int(len(enriched)),
        "total_workout_days": total_workout_days,
        "num_spanned_weeks": num_spanned_weeks,
        "avg_training_days_per_week": round(
            total_workout_days / max(num_spanned_weeks, 1), 2
        ),
        "latest_week_training_days": latest_week_days,
        "latest_week_workout_count": latest_week_count,
        "current_calendar_week_workouts": current_cal_week_count,
        "avg_effort": round(float(enriched["effort"].mean()), 2),
        "date_min": enriched["date"].min().strftime("%Y-%m-%d"),
        "date_max": enriched["date"].max().strftime("%Y-%m-%d"),
        "is_first_week_no_history": num_spanned_weeks <= 1,
    }


def get_weekly_volume_tables(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """
    Calculate weekly volume separated strictly by exercise modality:
    - Weighted: Sets x Reps x Weight_kg (kg)
    - Bodyweight: Sets x Reps (reps)
    - Cardio: Duration (minutes)
    """
    enriched = enrich_workout_dataframe(df)
    spanned_weeks = get_spanned_weeks(enriched)
    base_weeks = pd.DataFrame({"week_start": spanned_weeks})
    if not base_weeks.empty:
        base_weeks["week_label"] = base_weeks["week_start"].dt.strftime("%Y-%m-%d")

    weighted_df = enriched[enriched["category"] == "weighted"]
    bodyweight_df = enriched[enriched["category"] == "bodyweight"]
    cardio_df = enriched[enriched["category"] == "cardio"]

    # Weighted
    if not weighted_df.empty:
        weekly_weighted_by_ex = (
            weighted_df.groupby(["week_start", "week_label", "exercise"], as_index=False)
            .agg(
                volume_kg=("weighted_volume_kg", "sum"),
                total_sets=("sets", "sum"),
                total_reps=("reps", "sum"),
                avg_weight_kg=("weight_kg", "mean"),
            )
            .sort_values(["week_start", "exercise"])
        )
        weekly_weighted_totals = (
            weighted_df.groupby(["week_start", "week_label"], as_index=False)["weighted_volume_kg"]
            .sum()
            .rename(columns={"weighted_volume_kg": "total_volume_kg"})
        )
        weekly_weighted_totals = base_weeks.merge(
            weekly_weighted_totals, on=["week_start", "week_label"], how="left"
        ).fillna({"total_volume_kg": 0.0})
    else:
        weekly_weighted_by_ex = pd.DataFrame(
            columns=["week_start", "week_label", "exercise", "volume_kg", "total_sets", "total_reps", "avg_weight_kg"]
        )
        weekly_weighted_totals = base_weeks.copy()
        weekly_weighted_totals["total_volume_kg"] = 0.0

    # Bodyweight
    if not bodyweight_df.empty:
        weekly_bw_by_ex = (
            bodyweight_df.groupby(["week_start", "week_label", "exercise"], as_index=False)
            .agg(total_reps=("bodyweight_reps", "sum"), total_sets=("sets", "sum"))
            .sort_values(["week_start", "exercise"])
        )
        weekly_bw_totals = (
            bodyweight_df.groupby(["week_start", "week_label"], as_index=False)["bodyweight_reps"]
            .sum()
            .rename(columns={"bodyweight_reps": "total_reps"})
        )
        weekly_bw_totals = base_weeks.merge(
            weekly_bw_totals, on=["week_start", "week_label"], how="left"
        ).fillna({"total_reps": 0})
        weekly_bw_totals["total_reps"] = weekly_bw_totals["total_reps"].astype(int)
    else:
        weekly_bw_by_ex = pd.DataFrame(
            columns=["week_start", "week_label", "exercise", "total_reps", "total_sets"]
        )
        weekly_bw_totals = base_weeks.copy()
        weekly_bw_totals["total_reps"] = 0

    # Cardio
    if not cardio_df.empty:
        weekly_cardio_by_ex = (
            cardio_df.groupby(["week_start", "week_label", "exercise"], as_index=False)
            .agg(total_duration_min=("cardio_minutes", "sum"))
            .sort_values(["week_start", "exercise"])
        )
        weekly_cardio_totals = (
            cardio_df.groupby(["week_start", "week_label"], as_index=False)["cardio_minutes"]
            .sum()
            .rename(columns={"cardio_minutes": "total_duration_min"})
        )
        weekly_cardio_totals = base_weeks.merge(
            weekly_cardio_totals, on=["week_start", "week_label"], how="left"
        ).fillna({"total_duration_min": 0.0})
    else:
        weekly_cardio_by_ex = pd.DataFrame(
            columns=["week_start", "week_label", "exercise", "total_duration_min"]
        )
        weekly_cardio_totals = base_weeks.copy()
        weekly_cardio_totals["total_duration_min"] = 0.0

    return {
        "weighted_by_exercise": weekly_weighted_by_ex,
        "weighted_totals": weekly_weighted_totals,
        "bodyweight_by_exercise": weekly_bw_by_ex,
        "bodyweight_totals": weekly_bw_totals,
        "cardio_by_exercise": weekly_cardio_by_ex,
        "cardio_totals": weekly_cardio_totals,
    }


def get_consistency_metrics(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute weekly training days, average training days/week, and zero-workout weeks."""
    enriched = enrich_workout_dataframe(df)
    if enriched.empty:
        return {
            "total_unique_days": 0,
            "avg_days_per_week": 0.0,
            "weekly_consistency": pd.DataFrame(),
            "zero_workout_weeks": [],
        }

    spanned_weeks = get_spanned_weeks(enriched)
    base_weeks = pd.DataFrame({"week_start": spanned_weeks})
    base_weeks["week_label"] = base_weeks["week_start"].dt.strftime("%Y-%m-%d")

    grouped = (
        enriched.groupby(["week_start", "week_label"], as_index=False)
        .agg(
            training_days=("date", lambda s: s.dt.date.nunique()),
            workout_records=("exercise", "count"),
            avg_effort=("effort", "mean"),
        )
    )
    weekly = base_weeks.merge(grouped, on=["week_start", "week_label"], how="left")
    weekly["training_days"] = weekly["training_days"].fillna(0).astype(int)
    weekly["workout_records"] = weekly["workout_records"].fillna(0).astype(int)
    weekly["avg_effort"] = weekly["avg_effort"].round(2)

    zero_weeks = weekly.loc[weekly["training_days"] == 0, "week_label"].tolist()
    total_unique_days = int(enriched["date"].dt.date.nunique())
    avg_days = round(float(weekly["training_days"].mean()), 2) if not weekly.empty else 0.0

    return {
        "total_unique_days": total_unique_days,
        "avg_days_per_week": avg_days,
        "weekly_consistency": weekly,
        "zero_workout_weeks": zero_weeks,
    }


def calculate_missed_days_for_period(
    df: pd.DataFrame,
    start_date: date,
    end_date: date,
    target_days_per_week: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Calculate missed workout days within an explicitly selected comparison period.
    """
    if end_date < start_date:
        start_date, end_date = end_date, start_date

    all_dates = pd.date_range(start=start_date, end=end_date, freq="D")
    total_days = int(len(all_dates))

    enriched = enrich_workout_dataframe(df)
    if enriched.empty:
        trained_dates_set = set()
    else:
        mask = (enriched["date"].dt.date >= start_date) & (
            enriched["date"].dt.date <= end_date
        )
        trained_dates_set = set(enriched.loc[mask, "date"].dt.date.unique())

    trained_count = int(len(trained_dates_set))
    non_training_dates = [
        d.strftime("%Y-%m-%d") for d in all_dates if d.date() not in trained_dates_set
    ]

    result: Dict[str, Any] = {
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "total_calendar_days": total_days,
        "trained_days": trained_count,
        "non_training_calendar_days": len(non_training_dates),
        "non_training_dates": non_training_dates,
    }

    if target_days_per_week is not None and target_days_per_week > 0:
        weeks_in_period = total_days / 7.0
        expected_days = int(round(weeks_in_period * target_days_per_week))
        missed_vs_target = max(0, expected_days - trained_count)
        result["target_days_per_week"] = int(target_days_per_week)
        result["expected_training_days"] = expected_days
        result["missed_target_days"] = missed_vs_target

    return result


def calculate_personal_bests(df: pd.DataFrame) -> pd.DataFrame:
    """
    Identify Personal Bests per exercise separated by category (never comparing
    weighted kg against bodyweight reps or cardio minutes).

    Marks `is_newly_achieved = True` ONLY when the PR occurred in the most
    recent logged week AND strictly exceeds an earlier recorded baseline for
    that same exercise.
    """
    enriched = enrich_workout_dataframe(df)
    if enriched.empty:
        return pd.DataFrame(
            columns=[
                "exercise",
                "category",
                "best_weight_kg",
                "best_reps",
                "best_duration_min",
                "best_display",
                "date_achieved",
                "details",
                "is_newly_achieved",
                "previous_best_display",
            ]
        )

    latest_week_start = enriched["week_start"].max()
    records: List[Dict[str, Any]] = []

    for (exercise, category), group in enriched.groupby(["exercise", "category"]):
        sub = group.sort_values("date").copy()

        if category == "weighted":
            max_val = float(sub["weight_kg"].max())
            top_rows = sub[sub["weight_kg"] == max_val].sort_values(
                ["weighted_volume_kg", "date"], ascending=[False, True]
            )
            best_row = top_rows.iloc[0]
            first_pr_date = sub[sub["weight_kg"] == max_val]["date"].min()
            earlier = sub[sub["date"] < first_pr_date]
            is_new = False
            prev_disp = "No earlier record"
            if not earlier.empty:
                prev_max = float(earlier["weight_kg"].max())
                prev_disp = f"{prev_max:g} kg"
                if max_val > prev_max and first_pr_date >= latest_week_start:
                    is_new = True

            records.append(
                {
                    "exercise": exercise,
                    "category": "Weighted",
                    "best_weight_kg": round(max_val, 2),
                    "best_reps": int(best_row["reps"]),
                    "best_duration_min": 0.0,
                    "best_display": f"{max_val:g} kg",
                    "date_achieved": first_pr_date.strftime("%Y-%m-%d"),
                    "details": f"{int(best_row['sets'])} sets x {int(best_row['reps'])} reps @ {max_val:g} kg",
                    "is_newly_achieved": is_new,
                    "previous_best_display": prev_disp,
                }
            )

        elif category == "bodyweight":
            max_session_reps = int(sub["bodyweight_reps"].max())
            max_single_set_reps = int(sub["reps"].max())
            top_rows = sub[sub["bodyweight_reps"] == max_session_reps].sort_values("date")
            best_row = top_rows.iloc[0]
            first_pr_date = best_row["date"]
            earlier = sub[sub["date"] < first_pr_date]
            is_new = False
            prev_disp = "No earlier record"
            if not earlier.empty:
                prev_max = int(earlier["bodyweight_reps"].max())
                prev_disp = f"{prev_max} total reps"
                if max_session_reps > prev_max and first_pr_date >= latest_week_start:
                    is_new = True

            records.append(
                {
                    "exercise": exercise,
                    "category": "Bodyweight",
                    "best_weight_kg": 0.0,
                    "best_reps": max_single_set_reps,
                    "best_duration_min": 0.0,
                    "best_display": f"{max_session_reps} total reps (max {max_single_set_reps}/set)",
                    "date_achieved": first_pr_date.strftime("%Y-%m-%d"),
                    "details": f"{int(best_row['sets'])} sets x {int(best_row['reps'])} reps",
                    "is_newly_achieved": is_new,
                    "previous_best_display": prev_disp,
                }
            )

        else:  # cardio
            max_dur = float(sub["duration_min"].max())
            top_rows = sub[sub["duration_min"] == max_dur].sort_values("date")
            best_row = top_rows.iloc[0]
            first_pr_date = best_row["date"]
            earlier = sub[sub["date"] < first_pr_date]
            is_new = False
            prev_disp = "No earlier record"
            if not earlier.empty:
                prev_max = float(earlier["duration_min"].max())
                prev_disp = f"{prev_max:g} min"
                if max_dur > prev_max and first_pr_date >= latest_week_start:
                    is_new = True

            records.append(
                {
                    "exercise": exercise,
                    "category": "Cardio",
                    "best_weight_kg": 0.0,
                    "best_reps": 0,
                    "best_duration_min": round(max_dur, 2),
                    "best_display": f"{max_dur:g} min",
                    "date_achieved": first_pr_date.strftime("%Y-%m-%d"),
                    "details": f"Duration: {max_dur:g} min (Effort {best_row['effort']:g}/10)",
                    "is_newly_achieved": is_new,
                    "previous_best_display": prev_disp,
                }
            )

    pb_df = pd.DataFrame(records).sort_values(["category", "exercise"]).reset_index(drop=True)
    return pb_df


def get_personal_best_history(df: pd.DataFrame) -> pd.DataFrame:
    """
    Build a chronological progression table of running Personal Bests over time
    for plotting Personal Best history without mixing units across modalities.
    """
    enriched = enrich_workout_dataframe(df)
    if enriched.empty:
        return pd.DataFrame(
            columns=["date", "exercise", "category", "metric_value", "unit"]
        )

    pr_events: List[Dict[str, Any]] = []
    for (exercise, category), grp in enriched.groupby(["exercise", "category"]):
        sub = grp.sort_values("date")
        best_so_far = -1.0
        for _, row in sub.iterrows():
            if category == "weighted":
                val = float(row["weight_kg"])
                unit = "kg"
            elif category == "bodyweight":
                val = float(row["bodyweight_reps"])
                unit = "reps"
            else:
                val = float(row["duration_min"])
                unit = "min"

            if val > best_so_far:
                best_so_far = val
                pr_events.append(
                    {
                        "date": row["date"],
                        "exercise": exercise,
                        "category": category.capitalize(),
                        "metric_value": val,
                        "unit": unit,
                    }
                )

    if not pr_events:
        return pd.DataFrame(
            columns=["date", "exercise", "category", "metric_value", "unit"]
        )
    return pd.DataFrame(pr_events).sort_values("date").reset_index(drop=True)


def get_weekly_performance_comparison(df: pd.DataFrame) -> Dict[str, Any]:
    """Compare the latest logged week against the immediately preceding week."""
    volumes = get_weekly_volume_tables(df)
    consistency = get_consistency_metrics(df)
    w_tot = volumes["weighted_totals"]
    bw_tot = volumes["bodyweight_totals"]
    c_tot = volumes["cardio_totals"]
    cons_df = consistency["weekly_consistency"]

    if len(w_tot) < 2:
        return {"available": False}

    curr_w = float(w_tot.iloc[-1]["total_volume_kg"])
    prev_w = float(w_tot.iloc[-2]["total_volume_kg"])
    curr_bw = int(bw_tot.iloc[-1]["total_reps"])
    prev_bw = int(bw_tot.iloc[-2]["total_reps"])
    curr_c = float(c_tot.iloc[-1]["total_duration_min"])
    prev_c = float(c_tot.iloc[-2]["total_duration_min"])
    curr_d = int(cons_df.iloc[-1]["training_days"])
    prev_d = int(cons_df.iloc[-2]["training_days"])

    return {
        "available": True,
        "latest_week": w_tot.iloc[-1]["week_label"],
        "previous_week": w_tot.iloc[-2]["week_label"],
        "weighted_kg_curr": round(curr_w, 2),
        "weighted_kg_prev": round(prev_w, 2),
        "weighted_kg_delta": round(curr_w - prev_w, 2),
        "bodyweight_reps_curr": curr_bw,
        "bodyweight_reps_prev": prev_bw,
        "bodyweight_reps_delta": curr_bw - prev_bw,
        "cardio_min_curr": round(curr_c, 2),
        "cardio_min_prev": round(prev_c, 2),
        "cardio_min_delta": round(curr_c - prev_c, 2),
        "training_days_curr": curr_d,
        "training_days_prev": prev_d,
        "training_days_delta": curr_d - prev_d,
    }


def get_weighted_reference_weights(df: pd.DataFrame) -> Dict[str, Tuple[str, float]]:
    """
    Return mapping of lowercase exercise name -> (canonical_name, reference_weight_kg)
    using each weighted exercise's most recent logged week average weight (or latest session).
    """
    enriched = enrich_workout_dataframe(df)
    weighted = enriched[enriched["category"] == "weighted"]
    if weighted.empty:
        return {}

    latest_week = enriched["week_start"].max()
    ref_map: Dict[str, Tuple[str, float]] = {}

    for exercise, grp in weighted.groupby("exercise"):
        in_latest = grp[grp["week_start"] == latest_week]
        if not in_latest.empty:
            ref_weight = float(in_latest["weight_kg"].mean())
        else:
            latest_date = grp["date"].max()
            ref_weight = float(grp[grp["date"] == latest_date]["weight_kg"].mean())
        ref_map[exercise.strip().lower()] = (exercise.strip(), round(ref_weight, 2))

    return ref_map


def build_ai_summary_payload(
    df: pd.DataFrame,
    missed_days_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Build a compact aggregated summary JSON dictionary to send to the Groq LLM.
    Never sends raw CSV rows.
    """
    enriched = enrich_workout_dataframe(df)
    overview = get_overview_metrics(enriched)
    volumes = get_weekly_volume_tables(enriched)
    consistency = get_consistency_metrics(enriched)
    pbs = calculate_personal_bests(enriched)

    weighted_totals = volumes["weighted_totals"]
    has_prior_history = not overview["is_first_week_no_history"]

    prev_week_weighted_vol: Optional[float] = None
    max_allowed_weighted_vol: Optional[float] = None
    if has_prior_history and not weighted_totals.empty:
        prev_week_weighted_vol = round(
            float(weighted_totals.iloc[-1]["total_volume_kg"]), 2
        )
        max_allowed_weighted_vol = round(prev_week_weighted_vol * 1.10, 2)

    latest_week = enriched["week_start"].max() if not enriched.empty else None
    recent_week_summary: List[Dict[str, Any]] = []
    if latest_week is not None:
        latest_df = enriched[enriched["week_start"] == latest_week]
        for (ex, cat), g in latest_df.groupby(["exercise", "category"]):
            item: Dict[str, Any] = {
                "exercise": ex,
                "category": cat,
                "sessions": int(len(g)),
                "total_sets": int(g["sets"].sum()),
                "total_reps": int(g["reps"].sum()),
                "avg_effort": round(float(g["effort"].mean()), 2),
            }
            if cat == "weighted":
                item["avg_weight_kg"] = round(float(g["weight_kg"].mean()), 2)
                item["weekly_volume_kg"] = round(float(g["weighted_volume_kg"].sum()), 2)
            elif cat == "bodyweight":
                item["weekly_total_reps"] = int(g["bodyweight_reps"].sum())
            else:
                item["weekly_duration_min"] = round(float(g["cardio_minutes"].sum()), 2)
            recent_week_summary.append(item)

    ref_weights_map = get_weighted_reference_weights(enriched)
    ref_weights_readable = {
        canonical: weight for canonical, weight in ref_weights_map.values()
    }

    pb_list = []
    if not pbs.empty:
        for _, row in pbs.iterrows():
            pb_list.append(
                {
                    "exercise": row["exercise"],
                    "category": row["category"],
                    "best": row["best_display"],
                    "date_achieved": row["date_achieved"],
                    "newly_achieved_this_week": bool(row["is_newly_achieved"]),
                    "previous_best": row["previous_best_display"],
                }
            )

    weekly_cons_list = []
    if not consistency["weekly_consistency"].empty:
        for _, row in consistency["weekly_consistency"].iterrows():
            weekly_cons_list.append(
                {
                    "week_starting": row["week_label"],
                    "training_days": int(row["training_days"]),
                    "workout_records": int(row["workout_records"]),
                }
            )

    weekly_weighted_list = [
        {
            "week_starting": r["week_label"],
            "total_volume_kg": round(float(r["total_volume_kg"]), 2),
        }
        for _, r in weighted_totals.iterrows()
    ]

    weekly_bw_list = [
        {
            "week_starting": r["week_label"],
            "total_reps": int(r["total_reps"]),
        }
        for _, r in volumes["bodyweight_totals"].iterrows()
    ]

    weekly_cardio_list = [
        {
            "week_starting": r["week_label"],
            "total_duration_min": round(float(r["total_duration_min"]), 2),
        }
        for _, r in volumes["cardio_totals"].iterrows()
    ]

    known_bw = sorted(
        enriched.loc[enriched["category"] == "bodyweight", "exercise"].unique().tolist()
    )
    known_cardio = sorted(
        enriched.loc[enriched["category"] == "cardio", "exercise"].unique().tolist()
    )

    payload: Dict[str, Any] = {
        "overview": overview,
        "has_prior_history": has_prior_history,
        "is_first_week_no_history": not has_prior_history,
        "previous_week_weighted_volume_kg": prev_week_weighted_vol,
        "max_allowed_weighted_volume_kg": max_allowed_weighted_vol,
        "weighted_exercise_reference_weights_kg": ref_weights_readable,
        "known_bodyweight_exercises": known_bw,
        "known_cardio_exercises": known_cardio,
        "weekly_weighted_volume_kg": weekly_weighted_list,
        "weekly_bodyweight_reps": weekly_bw_list,
        "weekly_cardio_minutes": weekly_cardio_list,
        "weekly_consistency": weekly_cons_list,
        "zero_workout_weeks": consistency["zero_workout_weeks"],
        "recent_week_exercises": recent_week_summary,
        "personal_bests": pb_list,
    }

    if missed_days_info:
        payload["explicit_missed_days_comparison"] = {
            "start_date": missed_days_info.get("start_date"),
            "end_date": missed_days_info.get("end_date"),
            "trained_days": missed_days_info.get("trained_days"),
            "non_training_calendar_days": missed_days_info.get(
                "non_training_calendar_days"
            ),
            "missed_target_days": missed_days_info.get("missed_target_days"),
        }

    return payload
