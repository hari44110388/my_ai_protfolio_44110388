"""Fitness Log Progress Coach — Full-Stack Multi-User Streamlit App (AI-33)."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.ai_service import (
    DEFAULT_GROQ_MODEL,
    PAIN_CONSULTATION_NOTICE,
    detect_pain_input,
    generate_next_week_plan,
    generate_weekly_progress_report,
    get_groq_api_key,
)
from utils.analytics import (
    build_ai_summary_payload,
    calculate_missed_days_for_period,
    calculate_personal_bests,
    enrich_workout_dataframe,
    get_consistency_metrics,
    get_overview_metrics,
    get_personal_best_history,
    get_weekly_performance_comparison,
    get_weekly_volume_tables,
)
from utils.auth import authenticate_user, register_user
from utils.data_loader import get_sample_dataset_path, load_csv_file
from utils.database import (
    add_workout,
    delete_workout,
    get_user_by_id,
    get_user_workouts,
    get_workout_by_id,
    import_workouts_dedup,
    init_db,
    update_user_name,
    update_workout,
)
from utils.plan_validator import PlanValidationResult, validate_weekly_volume_rule
from utils.validation import REQUIRED_COLUMNS, validate_workout_dataframe
from utils.workout_library import (
    get_exercise_default_category,
    get_exercise_names,
    get_workout_library,
    validate_manual_workout_input,
)

# ---------------------------------------------------------------------------
# Page Configuration & Custom Theme CSS
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Fitness Log Progress Coach",
    page_icon="🏋️",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    .stApp {
        background:
            radial-gradient(circle at 88% 8%, rgba(34, 197, 94, 0.10) 0%, transparent 32%),
            radial-gradient(circle at 12% 18%, rgba(56, 189, 248, 0.08) 0%, transparent 35%),
            linear-gradient(180deg, #0b1120 0%, #080d1a 55%, #060913 100%);
        color: #f8fafc;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }

    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d1526 0%, #080c17 100%);
        border-right: 1px solid rgba(148, 163, 184, 0.14);
    }

    /* Sidebar Brand & User Card */
    .sidebar-brand {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        padding: 0.45rem 0.25rem 0.75rem 0.25rem;
        margin-bottom: 0.55rem;
        border-bottom: 1px solid rgba(148, 163, 184, 0.14);
    }
    .sidebar-brand-title {
        font-size: 0.98rem;
        font-weight: 800;
        letter-spacing: 0.04em;
        color: #f8fafc;
        line-height: 1.15;
    }
    .sidebar-brand-sub {
        font-size: 0.72rem;
        color: #4ade80;
        font-weight: 600;
        letter-spacing: 0.06em;
        text-transform: uppercase;
    }
    .sidebar-user-card {
        background: rgba(15, 23, 42, 0.75);
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-radius: 12px;
        padding: 0.7rem 0.85rem;
        margin-bottom: 0.65rem;
    }
    .sidebar-user-name {
        font-size: 0.94rem;
        font-weight: 700;
        color: #f8fafc;
        margin: 0;
    }
    .sidebar-user-email {
        font-size: 0.76rem;
        color: #94a3b8;
        margin: 0.15rem 0 0 0;
        word-break: break-word;
    }

    /* Hero Banner */
    .hero-banner {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1.25rem;
        background: linear-gradient(135deg, rgba(17, 24, 39, 0.96) 0%, rgba(15, 23, 42, 0.92) 60%, rgba(16, 185, 129, 0.14) 100%);
        border: 1px solid rgba(34, 197, 94, 0.28);
        border-radius: 18px;
        padding: 1.25rem 1.65rem;
        margin-bottom: 1.35rem;
        box-shadow: 0 14px 34px rgba(0, 0, 0, 0.36);
    }
    .hero-left {
        display: flex;
        align-items: center;
        gap: 1.15rem;
    }
    .hero-logo-wrap {
        flex-shrink: 0;
        width: 62px;
        height: 62px;
        border-radius: 16px;
        background: linear-gradient(145deg, rgba(34, 197, 94, 0.18), rgba(15, 23, 42, 0.95));
        border: 1px solid rgba(74, 222, 128, 0.38);
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 6px 18px rgba(34, 197, 94, 0.14);
    }
    .hero-badge {
        display: inline-block;
        background: rgba(34, 197, 94, 0.14);
        color: #4ade80;
        border: 1px solid rgba(34, 197, 94, 0.32);
        border-radius: 999px;
        padding: 0.18rem 0.68rem;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-bottom: 0.42rem;
    }
    .hero-title {
        font-size: 1.82rem;
        font-weight: 800;
        letter-spacing: 0.03em;
        color: #f8fafc;
        margin: 0 0 0.22rem 0;
        line-height: 1.18;
    }
    .hero-subtitle {
        font-size: 0.96rem;
        color: #94a3b8;
        margin: 0;
    }
    .hero-right-pill {
        flex-shrink: 0;
        background: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(56, 189, 248, 0.28);
        border-radius: 12px;
        padding: 0.55rem 0.9rem;
        text-align: right;
    }
    .hero-right-kicker {
        font-size: 0.68rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #38bdf8;
        font-weight: 700;
    }
    .hero-right-val {
        font-size: 0.88rem;
        font-weight: 700;
        color: #e2e8f0;
    }

    @media (max-width: 768px) {
        .hero-banner {
            flex-direction: column;
            align-items: flex-start;
        }
        .hero-right-pill {
            display: none;
        }
    }

    /* Metric & Glass Cards */
    .metric-card {
        background: linear-gradient(180deg, rgba(17, 24, 39, 0.92) 0%, rgba(15, 23, 42, 0.85) 100%);
        border: 1px solid rgba(148, 163, 184, 0.15);
        border-top: 3px solid #22c55e;
        border-radius: 14px;
        padding: 1.0rem 1.1rem;
        box-shadow: 0 8px 22px rgba(0, 0, 0, 0.25);
        margin-bottom: 0.75rem;
        transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
    }
    .metric-card:hover {
        transform: translateY(-2px);
        border-color: rgba(74, 222, 128, 0.42);
        box-shadow: 0 12px 26px rgba(16, 185, 129, 0.12);
    }
    .metric-label {
        font-size: 0.74rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #94a3b8;
        margin-bottom: 0.3rem;
    }
    .metric-value {
        font-size: 1.6rem;
        font-weight: 800;
        font-variant-numeric: tabular-nums;
        color: #f8fafc;
        line-height: 1.15;
    }
    .metric-sub {
        font-size: 0.76rem;
        color: #4ade80;
        margin-top: 0.28rem;
    }

    .glass-card {
        background: rgba(17, 24, 39, 0.84);
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-radius: 14px;
        padding: 1.2rem 1.35rem;
        margin-bottom: 1rem;
        box-shadow: 0 8px 20px rgba(0, 0, 0, 0.22);
    }
    .card-heading {
        font-size: 1.04rem;
        font-weight: 700;
        color: #4ade80;
        margin-bottom: 0.55rem;
    }

    .feature-mini {
        background: rgba(17, 24, 39, 0.72);
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-radius: 12px;
        padding: 0.85rem 1rem;
        text-align: center;
        margin-top: 0.75rem;
    }
    .feature-mini-title {
        font-size: 0.84rem;
        font-weight: 700;
        color: #4ade80;
        margin-bottom: 0.2rem;
    }
    .feature-mini-desc {
        font-size: 0.76rem;
        color: #94a3b8;
        margin: 0;
    }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.4rem;
        background: rgba(15, 23, 42, 0.65);
        padding: 0.3rem;
        border-radius: 12px;
        border: 1px solid rgba(148, 163, 184, 0.12);
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        padding: 0.45rem 0.9rem;
        color: #94a3b8;
        font-weight: 600;
    }
    .stTabs [aria-selected="true"] {
        background: rgba(34, 197, 94, 0.16) !important;
        color: #4ade80 !important;
    }

    .status-pill-ok {
        display: inline-block;
        padding: 0.28rem 0.8rem;
        border-radius: 999px;
        background: rgba(34, 197, 94, 0.18);
        border: 1px solid #22c55e;
        color: #4ade80;
        font-weight: 700;
        font-size: 0.8rem;
    }
    .status-pill-bad {
        display: inline-block;
        padding: 0.28rem 0.8rem;
        border-radius: 999px;
        background: rgba(239, 68, 68, 0.18);
        border: 1px solid #ef4444;
        color: #f87171;
        font-weight: 700;
        font-size: 0.8rem;
    }

    .stButton > button {
        border-radius: 10px;
        font-weight: 600;
        border: 1px solid rgba(34, 197, 94, 0.4);
        transition: all 0.16s ease;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #16a34a 0%, #22c55e 100%);
        color: #04130a;
        border: none;
        box-shadow: 0 4px 14px rgba(34, 197, 94, 0.25);
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

GYM_LOGO_SVG = """
<svg width="38" height="38" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg" aria-label="Gym Coach Logo">
  <rect x="4" y="16" width="5" height="16" rx="2" fill="#4ADE80"/>
  <rect x="10" y="12" width="5" height="24" rx="2.2" fill="#22C55E"/>
  <rect x="33" y="12" width="5" height="24" rx="2.2" fill="#22C55E"/>
  <rect x="39" y="16" width="5" height="16" rx="2" fill="#4ADE80"/>
  <rect x="15" y="21.5" width="18" height="5" rx="2.5" fill="#E2E8F0"/>
  <path d="M13 36L20 29L25 32.5L35 21" stroke="#38BDF8" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M30.5 21H35V25.5" stroke="#38BDF8" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""

SIDEBAR_LOGO_SVG = """
<svg width="32" height="32" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg" aria-label="Gym Emblem">
  <rect x="2" y="2" width="44" height="44" rx="12" fill="#0F172A" stroke="#22C55E" stroke-opacity="0.45" stroke-width="2"/>
  <rect x="8" y="17" width="4" height="14" rx="1.6" fill="#4ADE80"/>
  <rect x="13" y="13.5" width="4.5" height="21" rx="2" fill="#22C55E"/>
  <rect x="30.5" y="13.5" width="4.5" height="21" rx="2" fill="#22C55E"/>
  <rect x="36" y="17" width="4" height="14" rx="1.6" fill="#4ADE80"/>
  <rect x="17.5" y="22" width="13" height="4" rx="2" fill="#F8FAFC"/>
</svg>
"""

PLOTLY_LAYOUT_DEFAULTS = dict(
    template="plotly_dark",
    paper_bgcolor="rgba(17, 24, 39, 0.0)",
    plot_bgcolor="rgba(15, 23, 42, 0.55)",
    font=dict(color="#e2e8f0", family="Inter, sans-serif"),
    margin=dict(l=24, r=24, t=44, b=28),
)

SIDEBAR_SECTIONS = [
    "Dashboard",
    "My Workouts",
    "Add Workout",
    "Upload CSV",
    "Workout Library",
    "Analytics",
    "AI Fitness Coach",
    "Weekly Workout Plan",
    "Profile",
    "Logout",
]


# ---------------------------------------------------------------------------
# Session State & Helpers
# ---------------------------------------------------------------------------
def _init_session_state() -> None:
    init_db()
    defaults: Dict[str, Any] = {
        "current_user": None,
        "nav_section": "Dashboard",
        "prefill_exercise": None,
        "ai_progress_report": None,
        "ai_progress_error": None,
        "ai_pain_flag": False,
        "next_week_plan_raw": None,
        "plan_validation": None,
        "plan_error": None,
        "plan_pain_flag": False,
        "last_csv_upload_stats": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _reset_ai_outputs() -> None:
    st.session_state["ai_progress_report"] = None
    st.session_state["ai_progress_error"] = None
    st.session_state["ai_pain_flag"] = False
    st.session_state["next_week_plan_raw"] = None
    st.session_state["plan_validation"] = None
    st.session_state["plan_error"] = None
    st.session_state["plan_pain_flag"] = False


def _logout_user() -> None:
    st.session_state["current_user"] = None
    st.session_state["nav_section"] = "Dashboard"
    st.session_state["prefill_exercise"] = None
    st.session_state["last_csv_upload_stats"] = None
    _reset_ai_outputs()


def _render_metric_card(label: str, value: str, subtext: str = "") -> None:
    sub_html = f'<div class="metric-sub">{subtext}</div>' if subtext else ""
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_hero_header(subtitle_override: Optional[str] = None) -> None:
    sub = subtitle_override or "Track your performance. Understand your progress. Improve consistently."
    st.markdown(
        f"""
        <div class="hero-banner">
            <div class="hero-left">
                <div class="hero-logo-wrap">{GYM_LOGO_SVG}</div>
                <div>
                    <div class="hero-badge">AI-33 • Generative AI Fitness Platform</div>
                    <h1 class="hero-title">FITNESS LOG PROGRESS COACH</h1>
                    <p class="hero-subtitle">{sub}</p>
                </div>
            </div>
            <div class="hero-right-pill">
                <div class="hero-right-kicker">Safety Guardrail</div>
                <div class="hero-right-val">10% Max Weekly Volume</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _import_sample_csv_for_user(user_id: int) -> Optional[Dict[str, int]]:
    sample_path = get_sample_dataset_path()
    raw_df, load_err, _ = load_csv_file(sample_path)
    if load_err or raw_df is None:
        st.error(load_err or "Failed to load sample CSV.")
        return None
    val_res = validate_workout_dataframe(raw_df)
    if not val_res.is_valid or val_res.cleaned_df is None:
        st.error("Sample CSV validation failed.")
        return None
    stats = import_workouts_dedup(user_id=user_id, df=val_res.cleaned_df, source="sample")
    _reset_ai_outputs()
    return stats


def _load_active_user_workouts(user: Dict[str, Any]) -> pd.DataFrame:
    return get_user_workouts(int(user["id"]))


# ---------------------------------------------------------------------------
# Authentication View
# ---------------------------------------------------------------------------
def render_auth_screen() -> None:
    _render_hero_header("Sign in or create your personal fitness log account.")

    col_spacer1, col_card, col_spacer2 = st.columns([1, 2, 1])
    with col_card:
        tab_login, tab_register = st.tabs(["Login", "Create Account"])

        with tab_login:
            with st.form("login_form"):
                login_email = st.text_input("Email Address", placeholder="you@example.com")
                login_password = st.text_input("Password", type="password")
                submit_login = st.form_submit_button("Login", type="primary", width="stretch")

            if submit_login:
                ok, user, msg = authenticate_user(login_email, login_password)
                if ok and user:
                    st.session_state["current_user"] = user
                    st.session_state["nav_section"] = "Dashboard"
                    _reset_ai_outputs()
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        with tab_register:
            with st.form("register_form"):
                reg_name = st.text_input("Full Name", placeholder="Alex Morgan")
                reg_email = st.text_input("Email Address", placeholder="alex@example.com")
                reg_pw = st.text_input("Password (min 6 characters)", type="password")
                reg_pw_confirm = st.text_input("Confirm Password", type="password")
                submit_reg = st.form_submit_button("Create Account", type="primary", width="stretch")

            if submit_reg:
                ok, user, msg = register_user(reg_name, reg_email, reg_pw, reg_pw_confirm)
                if ok and user:
                    st.session_state["current_user"] = user
                    st.session_state["nav_section"] = "Dashboard"
                    _reset_ai_outputs()
                    st.success(f"Account created! Welcome, {user['name']}.")
                    st.rerun()
                else:
                    st.error(msg)

        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            st.markdown(
                """
                <div class="feature-mini">
                    <div class="feature-mini-title">Private SQLite Vault</div>
                    <p class="feature-mini-desc">Isolated personal logs & CRUD</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with fc2:
            st.markdown(
                """
                <div class="feature-mini">
                    <div class="feature-mini-title">Pandas + Plotly</div>
                    <p class="feature-mini-desc">PRs, consistency & volume</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with fc3:
            st.markdown(
                """
                <div class="feature-mini">
                    <div class="feature-mini-title">Groq AI + 10% Cap</div>
                    <p class="feature-mini-desc">Safe weekly coaching & plans</p>
                </div>
                """,
                unsafe_allow_html=True,
            )


def _render_empty_workouts_cta(user_id: int, message: str, key_prefix: str) -> None:
    """Display a clear onboarding call-to-action on any page when a user has 0 workouts."""
    st.info(message)
    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("Add Your First Workout", type="primary", width="stretch", key=f"{key_prefix}_add"):
            st.session_state["nav_section"] = "Add Workout"
            st.rerun()
    with b2:
        if st.button("Upload Workout CSV", width="stretch", key=f"{key_prefix}_csv"):
            st.session_state["nav_section"] = "Upload CSV"
            st.rerun()
    with b3:
        if st.button("Import Synthetic Sample CSV", width="stretch", key=f"{key_prefix}_sample"):
            stats = _import_sample_csv_for_user(user_id)
            if stats:
                st.success(
                    f"Imported {stats['imported_count']} synthetic sample rows into your account."
                )
                st.rerun()


# ---------------------------------------------------------------------------
# Section 1: Dashboard
# ---------------------------------------------------------------------------
def render_dashboard_page(user: Dict[str, Any]) -> None:
    st.subheader(f"Welcome back, {user['name']}!")
    df = _load_active_user_workouts(user)

    if df.empty:
        _render_empty_workouts_cta(
            int(user["id"]),
            "Your personal workout log is empty. Add a workout manually, upload a CSV, "
            "or import the synthetic sample dataset into your account to explore analytics.",
            key_prefix="dash_empty",
        )
        return

    overview = get_overview_metrics(df)
    pbs_df = calculate_personal_bests(df)
    new_pr_count = int(pbs_df["is_newly_achieved"].sum()) if not pbs_df.empty else 0

    # Summary Metric Cards
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        _render_metric_card(
            "Total Workouts",
            f"{overview['total_records']}",
            f"{overview['date_min']} → {overview['date_max']}",
        )
    with c2:
        _render_metric_card(
            "Total Workout Days",
            f"{overview['total_workout_days']}",
            f"{overview['num_spanned_weeks']} week(s) spanned",
        )
    with c3:
        _render_metric_card(
            "Current Week Workouts",
            f"{overview['current_calendar_week_workouts']}",
            f"Latest active week: {overview['latest_week_workout_count']}",
        )
    with c4:
        _render_metric_card(
            "Average Effort",
            f"{overview['avg_effort']} / 10",
            f"Avg {overview['avg_training_days_per_week']} days/week",
        )
    with c5:
        _render_metric_card(
            "Personal Bests",
            f"{len(pbs_df)}",
            f"{new_pr_count} new in latest week",
        )

    volumes = get_weekly_volume_tables(df)
    consistency = get_consistency_metrics(df)
    enriched = enrich_workout_dataframe(df)

    # Row 1: Weekly Workout Progress & Workout Frequency
    col_l, col_r = st.columns(2)
    with col_l:
        w_totals = volumes["weighted_totals"]
        if not w_totals.empty and w_totals["total_volume_kg"].sum() > 0:
            fig_vol = go.Figure()
            fig_vol.add_trace(
                go.Bar(
                    x=w_totals["week_label"],
                    y=w_totals["total_volume_kg"],
                    name="Weighted Volume (kg)",
                    marker_color="#22c55e",
                    opacity=0.85,
                )
            )
            fig_vol.add_trace(
                go.Scatter(
                    x=w_totals["week_label"],
                    y=w_totals["total_volume_kg"],
                    mode="lines+markers",
                    name="Trend",
                    line=dict(color="#86efac", width=2.5),
                )
            )
            fig_vol.update_layout(
                **PLOTLY_LAYOUT_DEFAULTS,
                title="Weekly Workout Progress (Weighted Volume kg)",
                xaxis_title="Week Starting",
                yaxis_title="Volume (kg)",
            )
            st.plotly_chart(fig_vol, width="stretch")
        else:
            st.info("Log weighted exercises to view weekly kg volume progress.")

    with col_r:
        cons_df = consistency["weekly_consistency"]
        if not cons_df.empty:
            fig_freq = px.bar(
                cons_df,
                x="week_label",
                y="training_days",
                text="training_days",
                title="Workout Frequency (Training Days per Week)",
                labels={"week_label": "Week Starting", "training_days": "Training Days"},
                color_discrete_sequence=["#10b981"],
            )
            fig_freq.update_traces(textposition="outside")
            fig_freq.update_layout(**PLOTLY_LAYOUT_DEFAULTS, yaxis=dict(range=[0, 7.5]))
            st.plotly_chart(fig_freq, width="stretch")

    # Row 2: Exercise-wise Strength Improvement & Cardio Progress
    col_l2, col_r2 = st.columns(2)
    with col_l2:
        ex_options = sorted(enriched["exercise"].unique().tolist())
        chosen_ex = st.selectbox("Exercise Progress View", options=ex_options, key="dash_ex_sel")
        ex_df = enriched[enriched["exercise"] == chosen_ex].sort_values("date")
        ex_cat = ex_df["category"].iloc[0]
        if ex_cat == "weighted":
            y_col, y_label = "weight_kg", "Weight (kg)"
        elif ex_cat == "cardio":
            y_col, y_label = "duration_min", "Duration (min)"
        else:
            y_col, y_label = "bodyweight_reps", "Total Session Reps"

        fig_ex = px.line(
            ex_df,
            x="date",
            y=y_col,
            markers=True,
            title=f"Exercise-Wise Progress: {chosen_ex}",
            labels={"date": "Date", y_col: y_label},
            color_discrete_sequence=["#22c55e"],
        )
        fig_ex.update_traces(line=dict(width=3), marker=dict(size=8))
        fig_ex.update_layout(**PLOTLY_LAYOUT_DEFAULTS)
        st.plotly_chart(fig_ex, width="stretch")

    with col_r2:
        cardio_weekly = volumes["cardio_by_exercise"]
        if not cardio_weekly.empty:
            fig_cardio = px.area(
                cardio_weekly,
                x="week_label",
                y="total_duration_min",
                color="exercise",
                markers=True,
                title="Cardio Progress by Week (Minutes)",
                labels={"week_label": "Week Starting", "total_duration_min": "Duration (min)"},
                color_discrete_sequence=["#22c55e", "#38bdf8", "#a855f7", "#f59e0b"],
            )
            fig_cardio.update_layout(**PLOTLY_LAYOUT_DEFAULTS)
            st.plotly_chart(fig_cardio, width="stretch")
        else:
            st.info("Log cardio workouts to view weekly cardio duration progress.")

    # Row 3: Personal Best History Chart
    pr_history = get_personal_best_history(df)
    if not pr_history.empty:
        weighted_pr_hist = pr_history[pr_history["category"] == "Weighted"]
        if not weighted_pr_hist.empty:
            fig_pr = px.line(
                weighted_pr_hist,
                x="date",
                y="metric_value",
                color="exercise",
                markers=True,
                title="Personal Best History (Weighted Lifts Progression in kg)",
                labels={"date": "Date Achieved", "metric_value": "Personal Best (kg)"},
            )
            fig_pr.update_layout(**PLOTLY_LAYOUT_DEFAULTS)
            st.plotly_chart(fig_pr, width="stretch")

    # Recent Workout Activities
    st.markdown("#### Recent Workout Activities")
    recent_df = df.sort_values(["date", "id"], ascending=[False, False]).head(10).copy()
    recent_df["date"] = recent_df["date"].dt.strftime("%Y-%m-%d")
    st.dataframe(
        recent_df[["date", "exercise", "category", "sets", "reps", "weight_kg", "duration_min", "effort", "notes"]],
        width="stretch",
        hide_index=True,
    )


# ---------------------------------------------------------------------------
# Section 2: My Workouts (View, Search, Filter, Details, Edit, Delete)
# ---------------------------------------------------------------------------
def render_my_workouts_page(user: Dict[str, Any]) -> None:
    st.subheader("My Workouts")
    user_id = int(user["id"])
    df = _load_active_user_workouts(user)

    if df.empty:
        _render_empty_workouts_cta(
            user_id,
            "You have no logged workouts yet. Add a workout manually, upload a CSV, "
            "or import the synthetic sample dataset below.",
            key_prefix="myw_empty",
        )
        return

    min_d = df["date"].min().date()
    max_d = df["date"].max().date()
    all_exercises = sorted(df["exercise"].unique().tolist())
    all_categories = sorted(df["category"].unique().tolist())

    f1, f2, f3, f4 = st.columns([2, 2, 1.5, 1.5])
    with f1:
        search_q = st.text_input("Search Exercises or Notes", placeholder="e.g., Squat, cardio, PR...")
    with f2:
        date_range = st.date_input("Date Range", value=(min_d, max_d), min_value=min_d, max_value=max_d)
    with f3:
        ex_filter = st.multiselect("Exercise", options=all_exercises, default=all_exercises)
    with f4:
        cat_filter = st.multiselect("Category", options=all_categories, default=all_categories)

    if isinstance(date_range, tuple) and len(date_range) == 2:
        d_start, d_end = date_range
    else:
        d_start, d_end = min_d, max_d

    filtered = df[
        (df["date"].dt.date >= d_start)
        & (df["date"].dt.date <= d_end)
        & (df["exercise"].isin(ex_filter if ex_filter else all_exercises))
        & (df["category"].isin(cat_filter if cat_filter else all_categories))
    ].copy()

    if search_q.strip():
        q = search_q.strip().lower()
        filtered = filtered[
            filtered["exercise"].str.lower().str.contains(q, na=False)
            | filtered["notes"].str.lower().str.contains(q, na=False)
        ]

    filtered = filtered.sort_values(["date", "id"], ascending=[False, False])
    st.caption(f"Showing {len(filtered)} of {len(df)} total workout records.")

    display_df = filtered.copy()
    display_df["date"] = display_df["date"].dt.strftime("%Y-%m-%d")
    st.dataframe(
        display_df[
            ["id", "date", "exercise", "category", "sets", "reps", "weight_kg", "duration_min", "effort", "notes", "source"]
        ],
        width="stretch",
        hide_index=True,
    )

    if filtered.empty:
        return

    st.divider()
    st.markdown("#### View, Edit, or Delete a Workout")
    option_map = {
        int(row["id"]): f"#{int(row['id'])} — {row['date'].strftime('%Y-%m-%d')} | {row['exercise']} ({row['category']})"
        for _, row in filtered.iterrows()
    }
    selected_id = st.selectbox(
        "Select Workout Record",
        options=list(option_map.keys()),
        format_func=lambda wid: option_map[wid],
    )

    record = get_workout_by_id(user_id=user_id, workout_id=int(selected_id))
    if not record:
        st.error("Workout record not found for your account.")
        return

    col_det, col_edit = st.columns([1, 1.4])
    with col_det:
        st.markdown(
            f"""
            <div class="glass-card">
                <div class="card-heading">Workout Details (#{record['id']})</div>
                <p><strong>Date:</strong> {record['workout_date']}</p>
                <p><strong>Exercise:</strong> {record['exercise']} ({record['category']})</p>
                <p><strong>Sets × Reps:</strong> {record['sets']} × {record['reps']}</p>
                <p><strong>Weight:</strong> {record['weight_kg']} kg</p>
                <p><strong>Duration:</strong> {record['duration_min']} min</p>
                <p><strong>Effort:</strong> {record['effort']} / 10</p>
                <p><strong>Notes:</strong> {record['notes'] or 'None'}</p>
                <p><strong>Source:</strong> {record['source']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        confirm_del = st.checkbox("Confirm delete this workout record", key=f"del_chk_{selected_id}")
        if st.button("Delete Workout", disabled=not confirm_del, width="stretch"):
            if delete_workout(user_id=user_id, workout_id=int(selected_id)):
                _reset_ai_outputs()
                st.success(f"Deleted workout #{selected_id}.")
                st.rerun()
            else:
                st.error("Could not delete workout record.")

    with col_edit:
        with st.form(f"edit_workout_form_{selected_id}"):
            st.markdown("##### Edit Workout")
            e_date = st.date_input(
                "Workout Date",
                value=pd.Timestamp(record["workout_date"]).date(),
            )
            e_ex = st.text_input("Exercise Name", value=record["exercise"])
            cat_options = ["Weighted", "Bodyweight", "Cardio"]
            cat_idx = cat_options.index(record["category"]) if record["category"] in cat_options else 0
            e_cat = st.selectbox("Category", options=cat_options, index=cat_idx)
            c_a, c_b, c_c, c_d = st.columns(4)
            with c_a:
                e_sets = st.number_input("Sets", min_value=0, value=int(record["sets"]), step=1)
            with c_b:
                e_reps = st.number_input("Reps", min_value=0, value=int(record["reps"]), step=1)
            with c_c:
                e_weight = st.number_input("Weight (kg)", min_value=0.0, value=float(record["weight_kg"]), step=2.5)
            with c_d:
                e_dur = st.number_input("Duration (min)", min_value=0.0, value=float(record["duration_min"]), step=1.0)
            e_effort = st.slider("Effort (1–10)", min_value=1, max_value=10, value=int(round(float(record["effort"]))))
            e_notes = st.text_area("Optional Notes", value=record["notes"])
            save_btn = st.form_submit_button("Save Changes", type="primary", width="stretch")

        if save_btn:
            errs = validate_manual_workout_input(
                e_date, e_ex, e_cat, int(e_sets), int(e_reps), float(e_weight), float(e_dur), float(e_effort)
            )
            if errs:
                for er in errs:
                    st.error(er)
            else:
                ok = update_workout(
                    user_id=user_id,
                    workout_id=int(selected_id),
                    workout_date=e_date.strftime("%Y-%m-%d"),
                    exercise=e_ex,
                    category=e_cat,
                    sets=int(e_sets),
                    reps=int(e_reps),
                    weight_kg=float(e_weight),
                    duration_min=float(e_dur),
                    effort=float(e_effort),
                    notes=e_notes,
                )
                if ok:
                    _reset_ai_outputs()
                    st.success(f"Updated workout #{selected_id}.")
                    st.rerun()
                else:
                    st.error("Failed to update workout record.")


# ---------------------------------------------------------------------------
# Section 3: Add Workout
# ---------------------------------------------------------------------------
def render_add_workout_page(user: Dict[str, Any]) -> None:
    st.subheader("Add Workout")
    user_id = int(user["id"])

    library_names = get_exercise_names()
    options = library_names + ["Custom Exercise..."]
    prefill = st.session_state.get("prefill_exercise")
    default_idx = options.index(prefill) if prefill in options else 0

    selected_choice = st.selectbox("Select from Workout Library", options=options, index=default_idx)
    if selected_choice == "Custom Exercise...":
        exercise_name = st.text_input("Custom Exercise Name", placeholder="e.g., Incline Dumbbell Press")
        default_cat = "Weighted"
    else:
        exercise_name = selected_choice
        default_cat = get_exercise_default_category(selected_choice)

    cat_options = ["Weighted", "Bodyweight", "Cardio"]
    cat_idx = cat_options.index(default_cat) if default_cat in cat_options else 0

    with st.form("add_workout_form", clear_on_submit=False):
        col1, col2 = st.columns(2)
        with col1:
            w_date = st.date_input("Workout Date", value=date.today())
        with col2:
            w_cat = st.selectbox("Exercise Category", options=cat_options, index=cat_idx)

        c_a, c_b, c_c, c_d = st.columns(4)
        with c_a:
            w_sets = st.number_input("Sets", min_value=0, value=0 if w_cat == "Cardio" else 3, step=1)
        with c_b:
            w_reps = st.number_input("Reps", min_value=0, value=0 if w_cat == "Cardio" else 10, step=1)
        with c_c:
            w_weight = st.number_input("Weight (kg)", min_value=0.0, value=40.0 if w_cat == "Weighted" else 0.0, step=2.5)
        with c_d:
            w_dur = st.number_input("Duration (min)", min_value=0.0, value=25.0 if w_cat == "Cardio" else 0.0, step=1.0)

        w_effort = st.slider("Effort Level (1–10)", min_value=1, max_value=10, value=7)
        w_notes = st.text_area("Optional Notes", placeholder="How did the session feel?")
        submitted = st.form_submit_button("Add Workout", type="primary", width="stretch")

    if submitted:
        errs = validate_manual_workout_input(
            w_date, exercise_name, w_cat, int(w_sets), int(w_reps), float(w_weight), float(w_dur), float(w_effort)
        )
        if errs:
            for er in errs:
                st.error(er)
        else:
            new_id = add_workout(
                user_id=user_id,
                workout_date=w_date.strftime("%Y-%m-%d"),
                exercise=exercise_name,
                category=w_cat,
                sets=int(w_sets),
                reps=int(w_reps),
                weight_kg=float(w_weight),
                duration_min=float(w_dur),
                effort=float(w_effort),
                notes=w_notes,
                source="manual",
            )
            st.session_state["prefill_exercise"] = None
            _reset_ai_outputs()
            st.success(f"Workout #{new_id} ({exercise_name}) saved to your account!")


# ---------------------------------------------------------------------------
# Section 4: Upload CSV (with Duplicate Prevention)
# ---------------------------------------------------------------------------
def render_upload_csv_page(user: Dict[str, Any]) -> None:
    st.subheader("Upload Workout History CSV")
    user_id = int(user["id"])

    st.write(
        "Required columns: "
        + ", ".join(f"`{c}`" for c in REQUIRED_COLUMNS)
        + ". Duplicate records already stored in your account are automatically skipped."
    )

    col_u, col_s = st.columns([2, 1])
    with col_u:
        uploaded_file = st.file_uploader("Upload CSV File", type=["csv"])
    with col_s:
        st.write("")
        st.write("")
        if st.button("Import Synthetic Sample CSV", width="stretch"):
            stats = _import_sample_csv_for_user(user_id)
            if stats:
                st.session_state["last_csv_upload_stats"] = stats

    if st.session_state.get("last_csv_upload_stats"):
        s = st.session_state["last_csv_upload_stats"]
        st.success(
            f"Import Complete — Submitted: {s['total_submitted']} | "
            f"Imported New: {s['imported_count']} | Skipped Duplicates: {s['skipped_duplicates']}"
        )

    if uploaded_file is not None:
        raw_df, load_err, meta = load_csv_file(uploaded_file)
        if load_err:
            st.error(load_err)
            return

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            _render_metric_card("Rows", str(meta["rows"]))
        with m2:
            _render_metric_card("Columns", str(meta["columns"]))
        with m3:
            _render_metric_card("Date Range", str(meta["date_range"]))
        with m4:
            matched = sum(1 for c in REQUIRED_COLUMNS if c in set(meta["column_names"]))
            _render_metric_card("Required Columns", f"{matched} / {len(REQUIRED_COLUMNS)}")

        st.markdown("#### Uploaded CSV Preview")
        st.dataframe(raw_df.head(100), width="stretch", hide_index=True)

        val_res = validate_workout_dataframe(raw_df)
        if not val_res.is_valid or val_res.cleaned_df is None:
            for err_msg in val_res.errors:
                st.error(err_msg)
            if not val_res.invalid_rows.empty:
                st.markdown("#### Invalid Rows Found")
                st.dataframe(val_res.invalid_rows, width="stretch", hide_index=True)
            st.warning("No records were imported because validation failed.")
            return

        st.success(f"Validation passed ({len(val_res.cleaned_df)} valid rows ready to import).")
        if st.button("Import Valid Records into My Account", type="primary", width="stretch"):
            stats = import_workouts_dedup(user_id=user_id, df=val_res.cleaned_df, source="csv")
            st.session_state["last_csv_upload_stats"] = stats
            _reset_ai_outputs()
            st.rerun()


# ---------------------------------------------------------------------------
# Section 5: Workout Library
# ---------------------------------------------------------------------------
def render_workout_library_page() -> None:
    st.subheader("Workout Library")
    library = get_workout_library()
    lib_df = pd.DataFrame(library)

    c1, c2 = st.columns([2, 1])
    with c1:
        q = st.text_input("Search Library", placeholder="Search by exercise or muscle group...")
    with c2:
        cat_f = st.multiselect(
            "Filter by Category",
            options=["Weighted", "Bodyweight", "Cardio"],
            default=["Weighted", "Bodyweight", "Cardio"],
        )

    filtered = lib_df[lib_df["category"].isin(cat_f if cat_f else ["Weighted", "Bodyweight", "Cardio"])]
    if q.strip():
        ql = q.strip().lower()
        filtered = filtered[
            filtered["exercise"].str.lower().str.contains(ql)
            | filtered["muscle_group"].str.lower().str.contains(ql)
            | filtered["description"].str.lower().str.contains(ql)
        ]

    st.dataframe(
        filtered.rename(
            columns={
                "exercise": "Exercise",
                "category": "Category",
                "muscle_group": "Target Muscle Group",
                "description": "Description",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    if not filtered.empty:
        col_pick, col_go = st.columns([2, 1])
        with col_pick:
            chosen = st.selectbox("Quick Log Exercise", options=filtered["exercise"].tolist())
        with col_go:
            st.write("")
            st.write("")
            if st.button("Log This Exercise", type="primary", width="stretch"):
                st.session_state["prefill_exercise"] = chosen
                st.session_state["nav_section"] = "Add Workout"
                st.rerun()


# ---------------------------------------------------------------------------
# Section 6: Analytics
# ---------------------------------------------------------------------------
def render_analytics_page(user: Dict[str, Any]) -> None:
    st.subheader("Workout Analytics (Python & Pandas)")
    df = _load_active_user_workouts(user)
    if df.empty:
        _render_empty_workouts_cta(
            int(user["id"]),
            "No workout records found in your account. Add workouts, upload a CSV, or import sample data first.",
            key_prefix="an_empty",
        )
        return

    volumes = get_weekly_volume_tables(df)
    consistency = get_consistency_metrics(df)
    pbs_df = calculate_personal_bests(df)
    comp = get_weekly_performance_comparison(df)
    enriched = enrich_workout_dataframe(df)

    tabs = st.tabs(
        [
            "Weekly Volume (Separated)",
            "Weekly Performance Comparison",
            "Consistency & Missed Days",
            "Personal Bests",
            "Effort Analysis",
        ]
    )

    with tabs[0]:
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("##### Weighted Exercises (Sets × Reps × Weight_kg)")
            w_ex = volumes["weighted_by_exercise"]
            if not w_ex.empty:
                st.dataframe(w_ex[["week_label", "exercise", "total_sets", "total_reps", "avg_weight_kg", "volume_kg"]], width="stretch", hide_index=True)
            else:
                st.info("No weighted records.")
        with col2:
            st.markdown("##### Weekly Weighted Totals (kg)")
            st.dataframe(volumes["weighted_totals"][["week_label", "total_volume_kg"]], width="stretch", hide_index=True)

        col3, col4 = st.columns(2)
        with col3:
            st.markdown("##### Bodyweight Exercises (Total Reps)")
            bw_ex = volumes["bodyweight_by_exercise"]
            if not bw_ex.empty:
                st.dataframe(bw_ex[["week_label", "exercise", "total_sets", "total_reps"]], width="stretch", hide_index=True)
            else:
                st.info("No bodyweight records.")
        with col4:
            st.markdown("##### Cardio Activities (Duration min)")
            c_ex = volumes["cardio_by_exercise"]
            if not c_ex.empty:
                st.dataframe(c_ex[["week_label", "exercise", "total_duration_min"]], width="stretch", hide_index=True)
            else:
                st.info("No cardio records.")

    with tabs[1]:
        if not comp.get("available"):
            st.info("At least two weeks of workout data are needed for week-over-week comparisons.")
        else:
            st.caption(f"Comparing latest week ({comp['latest_week']}) vs previous week ({comp['previous_week']}).")
            m1, m2, m3, m4 = st.columns(4)
            with m1:
                _render_metric_card("Weighted Volume", f"{comp['weighted_kg_curr']:,.1f} kg", f"Delta: {comp['weighted_kg_delta']:+,.1f} kg")
            with m2:
                _render_metric_card("Bodyweight Reps", f"{comp['bodyweight_reps_curr']}", f"Delta: {comp['bodyweight_reps_delta']:+d} reps")
            with m3:
                _render_metric_card("Cardio Duration", f"{comp['cardio_min_curr']:,.1f} min", f"Delta: {comp['cardio_min_delta']:+,.1f} min")
            with m4:
                _render_metric_card("Training Days", f"{comp['training_days_curr']} days", f"Delta: {comp['training_days_delta']:+d} days")

    with tabs[2]:
        st.dataframe(
            consistency["weekly_consistency"][["week_label", "training_days", "workout_records", "avg_effort"]],
            width="stretch",
            hide_index=True,
        )
        min_d, max_d = enriched["date"].min().date(), enriched["date"].max().date()
        p1, p2, p3 = st.columns(3)
        with p1:
            cs = st.date_input("Start Date", value=min_d, key="an_m_start")
        with p2:
            ce = st.date_input("End Date", value=max_d, key="an_m_end")
        with p3:
            tgt = st.number_input("Target Days / Week", min_value=1, max_value=7, value=4, key="an_m_tgt")
        missed = calculate_missed_days_for_period(df, cs, ce, target_days_per_week=int(tgt))
        mc1, mc2, mc3 = st.columns(3)
        with mc1:
            _render_metric_card("Trained Days", str(missed["trained_days"]))
        with mc2:
            _render_metric_card("Expected Days", str(missed.get("expected_training_days", 0)))
        with mc3:
            _render_metric_card("Missed vs Target", str(missed.get("missed_target_days", 0)))

    with tabs[3]:
        new_pbs = pbs_df[pbs_df["is_newly_achieved"] == True]  # noqa: E712
        if not new_pbs.empty:
            st.success(f"{len(new_pbs)} verified new Personal Best(s) achieved in the latest week!")
        st.dataframe(
            pbs_df[["exercise", "category", "best_display", "date_achieved", "previous_best_display", "is_newly_achieved"]],
            width="stretch",
            hide_index=True,
        )

    with tabs[4]:
        eff_ex = (
            enriched.groupby(["exercise", "category"], as_index=False)
            .agg(sessions=("effort", "count"), avg_effort=("effort", "mean"))
            .sort_values("avg_effort", ascending=False)
        )
        eff_ex["avg_effort"] = eff_ex["avg_effort"].round(2)
        fig = px.bar(
            eff_ex,
            x="exercise",
            y="avg_effort",
            color="category",
            title="Average Effort by Exercise (1–10)",
            color_discrete_map={"weighted": "#22c55e", "bodyweight": "#38bdf8", "cardio": "#f59e0b"},
        )
        fig.update_layout(**PLOTLY_LAYOUT_DEFAULTS, yaxis=dict(range=[0, 10.5]))
        st.plotly_chart(fig, width="stretch")


# ---------------------------------------------------------------------------
# Section 7: AI Fitness Coach
# ---------------------------------------------------------------------------
def render_ai_coach_page(user: Dict[str, Any]) -> None:
    st.subheader("AI Fitness Progress Coach")
    df = _load_active_user_workouts(user)
    if df.empty:
        _render_empty_workouts_cta(
            int(user["id"]),
            "Log at least one workout, upload a CSV, or import sample data before requesting an AI coaching report.",
            key_prefix="ai_empty",
        )
        return

    overview = get_overview_metrics(df)
    if overview["is_first_week_no_history"]:
        st.info("Single-week baseline detected: AI feedback will cover this week without fabricating multi-week trends.")

    user_notes = st.text_area(
        "Optional Coaching Focus or Notes",
        placeholder="e.g., Focus on my consistency and upper-body strength progression...",
        key="coach_notes_input",
    )
    if detect_pain_input(user_notes):
        st.warning(PAIN_CONSULTATION_NOTICE)

    b1, b2 = st.columns([2, 1])
    with b1:
        gen_btn = st.button("Generate Weekly Progress Report", type="primary", width="stretch")
    with b2:
        retry_btn = False
        if st.session_state.get("ai_progress_error"):
            retry_btn = st.button("Retry Report", width="stretch")

    if gen_btn or retry_btn:
        summary_payload = build_ai_summary_payload(df)
        with st.spinner("Generating coaching report from aggregated workout metrics..."):
            report, err, pain_flag = generate_weekly_progress_report(
                summary_payload=summary_payload,
                user_notes=user_notes,
            )
        st.session_state["ai_progress_report"] = report
        st.session_state["ai_progress_error"] = err
        st.session_state["ai_pain_flag"] = pain_flag

    if st.session_state.get("ai_progress_error"):
        st.error(st.session_state["ai_progress_error"])

    report = st.session_state.get("ai_progress_report")
    if report:
        if st.session_state.get("ai_pain_flag"):
            st.warning(PAIN_CONSULTATION_NOTICE)

        st.markdown(
            f'<div class="glass-card"><div class="card-heading">Weekly Progress Summary</div><p>{report.get("weekly_progress_summary", "")}</p></div>',
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2)
        with c1:
            bullets = "".join(f"<li>{x}</li>" for x in report.get("performance_highlights", []))
            st.markdown(f'<div class="glass-card"><div class="card-heading">Exercise Improvement & Highlights</div><ul>{bullets}</ul></div>', unsafe_allow_html=True)
            st.markdown(f'<div class="glass-card"><div class="card-heading">Improvement Observations</div><p>{report.get("improvement_observations", "")}</p></div>', unsafe_allow_html=True)
        with c2:
            st.markdown(f'<div class="glass-card"><div class="card-heading">Consistency Feedback</div><p>{report.get("consistency_feedback", "")}</p></div>', unsafe_allow_html=True)
            recs = "".join(f"<li>{x}</li>" for x in report.get("next_week_recommendations", []))
            st.markdown(f'<div class="glass-card"><div class="card-heading">Suggestions for Next Week</div><ul>{recs}</ul></div>', unsafe_allow_html=True)

    st.caption("Responsible AI Note: Insights are informational only—never medical diagnosis, injury treatment, or supplement advice.")


# ---------------------------------------------------------------------------
# Section 8: Weekly Workout Plan
# ---------------------------------------------------------------------------
def _trigger_plan_generation(df: pd.DataFrame, user_notes: str, feedback_hint: str = "") -> None:
    summary_payload = build_ai_summary_payload(df)
    with st.spinner("Generating 7-day plan via Groq and enforcing Python 10% volume limit..."):
        raw_plan, err, pain_flag = generate_next_week_plan(
            summary_payload=summary_payload,
            user_notes=user_notes,
            feedback_hint=feedback_hint,
        )
    st.session_state["plan_pain_flag"] = pain_flag
    if err:
        st.session_state["plan_error"] = err
        st.session_state["next_week_plan_raw"] = None
        st.session_state["plan_validation"] = None
        return

    val_res = validate_weekly_volume_rule(raw_plan, df)
    st.session_state["plan_error"] = None
    st.session_state["next_week_plan_raw"] = raw_plan
    st.session_state["plan_validation"] = val_res


def render_weekly_plan_page(user: Dict[str, Any]) -> None:
    st.subheader("AI Weekly Workout Plan (10% Volume Guardrail)")
    df = _load_active_user_workouts(user)
    if df.empty:
        _render_empty_workouts_cta(
            int(user["id"]),
            "Log workouts, upload a CSV, or import sample data before generating a personalized 7-day plan.",
            key_prefix="plan_empty",
        )
        return

    st.info("AI-generated plans are training suggestions only, not medical or certified fitness advice.")
    plan_notes = st.text_input("Optional Next-Week Preference", placeholder="e.g., 4 training days with 3 rest days")
    if detect_pain_input(plan_notes):
        st.warning(PAIN_CONSULTATION_NOTICE)

    b1, b2 = st.columns([2, 1])
    with b1:
        gen_btn = st.button("Generate Next Week's Plan", type="primary", width="stretch")
    with b2:
        regen_btn = st.button("Regenerate Plan", width="stretch")

    if gen_btn:
        _trigger_plan_generation(df, plan_notes)
    elif regen_btn:
        prev_val: Optional[PlanValidationResult] = st.session_state.get("plan_validation")
        hint = ""
        if prev_val and not prev_val.is_approved and prev_val.max_allowed_volume_kg is not None:
            hint = f"Previous attempt ({prev_val.proposed_volume_kg} kg) exceeded {prev_val.max_allowed_volume_kg} kg. Reduce volume."
        _trigger_plan_generation(df, plan_notes, feedback_hint=hint)

    if st.session_state.get("plan_error"):
        st.error(st.session_state["plan_error"])
        return

    val_res: Optional[PlanValidationResult] = st.session_state.get("plan_validation")
    if val_res is None:
        summary = build_ai_summary_payload(df)
        if summary["has_prior_history"] and summary["previous_week_weighted_volume_kg"] is not None:
            m1, m2 = st.columns(2)
            with m1:
                _render_metric_card("Previous Week Volume", f"{summary['previous_week_weighted_volume_kg']:,.2f} kg")
            with m2:
                _render_metric_card("Max Allowed (+10%)", f"{summary['max_allowed_weighted_volume_kg']:,.2f} kg")
        return

    prev_str = f"{val_res.previous_week_volume_kg:,.2f} kg" if val_res.previous_week_volume_kg is not None else "N/A"
    max_str = f"{val_res.max_allowed_volume_kg:,.2f} kg" if val_res.max_allowed_volume_kg is not None else "N/A"
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        _render_metric_card("Previous Week Volume", prev_str)
    with m2:
        _render_metric_card("Proposed Plan Volume", f"{val_res.proposed_volume_kg:,.2f} kg")
    with m3:
        _render_metric_card("Maximum Allowed (+10%)", max_str)
    with m4:
        _render_metric_card("Validation Status", val_res.status_code)

    if val_res.is_approved:
        st.success(val_res.message)
        plan_rows = st.session_state["next_week_plan_raw"].get("plan", [])
        plan_df = pd.DataFrame(plan_rows)[["day", "exercise", "sets", "reps"]].rename(
            columns={"day": "Day", "exercise": "Exercise", "sets": "Sets", "reps": "Reps"}
        )
        st.dataframe(plan_df, width="stretch", hide_index=True)
        if val_res.breakdown:
            with st.expander("Python Volume Breakdown"):
                st.dataframe(pd.DataFrame(val_res.breakdown), width="stretch", hide_index=True)
    else:
        st.error(val_res.message)
        st.warning("Rejected plans are not shown as approved recommendations. Click **Regenerate Plan**.")


# ---------------------------------------------------------------------------
# Section 9: Profile
# ---------------------------------------------------------------------------
def render_profile_page(user: Dict[str, Any]) -> None:
    st.subheader("Account Profile")
    fresh_user = get_user_by_id(int(user["id"])) or user
    df = _load_active_user_workouts(fresh_user)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            f"""
            <div class="glass-card">
                <div class="card-heading">Account Information</div>
                <p><strong>Name:</strong> {fresh_user['name']}</p>
                <p><strong>Email:</strong> {fresh_user['email']}</p>
                <p><strong>Member Since:</strong> {fresh_user.get('created_at', 'N/A')}</p>
                <p><strong>Total Saved Workouts:</strong> {len(df)}</p>
                <p><strong>AI Model:</strong> <code>{DEFAULT_GROQ_MODEL}</code></p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c2:
        with st.form("profile_update_form"):
            new_name = st.text_input("Display Name", value=fresh_user["name"])
            save_prof = st.form_submit_button("Update Profile Name", type="primary", width="stretch")

        if save_prof:
            ok, msg = update_user_name(int(fresh_user["id"]), new_name)
            if ok:
                st.session_state["current_user"]["name"] = new_name.strip()
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

        if not df.empty:
            export_df = df.copy()
            export_df["date"] = export_df["date"].dt.strftime("%Y-%m-%d")
            csv_bytes = export_df[
                ["date", "exercise", "sets", "reps", "weight_kg", "duration_min", "effort", "notes"]
            ].to_csv(index=False).encode("utf-8")
            st.download_button(
                "Download My Workouts as CSV",
                data=csv_bytes,
                file_name="my_workout_history.csv",
                mime="text/csv",
                width="stretch",
            )


# ---------------------------------------------------------------------------
# Main Application Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    _init_session_state()

    current_user: Optional[Dict[str, Any]] = st.session_state.get("current_user")
    if current_user is None:
        render_auth_screen()
        return

    with st.sidebar:
        st.markdown(
            f"""
            <div class="sidebar-brand">
                {SIDEBAR_LOGO_SVG}
                <div>
                    <div class="sidebar-brand-title">PROGRESS COACH</div>
                    <div class="sidebar-brand-sub">AI-33 Gym Analytics</div>
                </div>
            </div>
            <div class="sidebar-user-card">
                <p class="sidebar-user-name">{current_user['name']}</p>
                <p class="sidebar-user-email">{current_user['email']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        current_idx = (
            SIDEBAR_SECTIONS.index(st.session_state["nav_section"])
            if st.session_state["nav_section"] in SIDEBAR_SECTIONS
            else 0
        )
        chosen_section = st.radio(
            "Navigation",
            options=SIDEBAR_SECTIONS,
            index=current_idx,
            label_visibility="collapsed",
        )
        if chosen_section != st.session_state["nav_section"]:
            st.session_state["nav_section"] = chosen_section
            if chosen_section == "Logout":
                _logout_user()
                st.rerun()

        st.divider()
        user_df = _load_active_user_workouts(current_user)
        st.markdown(
            f'<span class="status-pill-ok">Saved Workouts: {len(user_df)}</span>',
            unsafe_allow_html=True,
        )
        st.write("")
        if get_groq_api_key():
            st.markdown('<span class="status-pill-ok">Groq API: Configured</span>', unsafe_allow_html=True)
        else:
            st.markdown('<span class="status-pill-bad">Groq API: Missing</span>', unsafe_allow_html=True)

    _render_hero_header()

    section = st.session_state["nav_section"]
    if section == "Dashboard":
        render_dashboard_page(current_user)
    elif section == "My Workouts":
        render_my_workouts_page(current_user)
    elif section == "Add Workout":
        render_add_workout_page(current_user)
    elif section == "Upload CSV":
        render_upload_csv_page(current_user)
    elif section == "Workout Library":
        render_workout_library_page()
    elif section == "Analytics":
        render_analytics_page(current_user)
    elif section == "AI Fitness Coach":
        render_ai_coach_page(current_user)
    elif section == "Weekly Workout Plan":
        render_weekly_plan_page(current_user)
    elif section == "Profile":
        render_profile_page(current_user)
    elif section == "Logout":
        _logout_user()
        st.rerun()


if __name__ == "__main__":
    main()
