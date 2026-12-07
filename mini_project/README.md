# Fitness Log Progress Coach (AI-33)

> **Track your performance. Understand your progress. Improve consistently.**

A full-stack, multi-user Generative AI fitness tracking web application built with **Python**, **Streamlit**, **SQLite**, **Pandas**, **Plotly**, and the **Groq API**. Users register and sign in securely, log and manage personal workouts, upload CSV workout history with duplicate protection, browse a curated Workout Library, inspect deterministic Pandas analytics and Plotly charts, receive AI-powered progress coaching, and generate 7-day workout plans enforced by a strict Python **10% weekly volume limit**.

---

## 1. Project Overview & Objectives

**Fitness Log Progress Coach (AI-33)** delivers end-to-end personal fitness analytics backed by SQLite persistence and Groq LLM coaching. All numerical calculations—weekly volumes, workout consistency, Personal Best verification, and the 10% progression guardrail—are computed deterministically in Python/Pandas rather than delegated to the LLM.

## 2. Technology Stack

- **Frontend & UI:** Streamlit, Custom CSS (dark navy & green accent theme), Plotly
- **Database & Auth:** SQLite (`data/fitness_coach.db`), `hashlib.pbkdf2_hmac` (SHA-256, 260,000 iterations + random 16-byte salt), `st.session_state`
- **Analytics:** Python 3.13, Pandas
- **AI Integration:** Groq Python SDK (`groq`), JSON-mode completions (`openai/gpt-oss-120b` with fallback to `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, and `llama-3.3-70b-versatile`)
- **Configuration:** `python-dotenv` (`.env`), Streamlit Secrets (`st.secrets`)
- **Testing:** `pytest`, `streamlit.testing.v1.AppTest`

## 3. Application Features & Sidebar Sections

### Authentication
- **Registration & Login:** Full name, email, and password with validation and PBKDF2-HMAC-SHA256 hashing.
- **Per-User Isolation:** Every SQLite query (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) is strictly scoped by `user_id`.

### Sidebar Navigation (Logged-In)
1. **Dashboard:** Personalized welcome banner, 5 KPI cards (Total Workouts, Total Workout Days, Current Week Workouts, Average Effort, Personal Bests), 5 Plotly progress charts (Weekly Workout Progress, Exercise-Wise Strength Improvement, Workout Frequency, Cardio Progress, Personal Best History), and Recent Workout Activities.
2. **My Workouts:** Search by exercise/notes, filter by date/exercise/category, view individual workout details, edit workouts, and delete workouts.
3. **Add Workout:** Manual workout form with date, exercise selection from the Workout Library (or custom), category, sets, reps, weight (kg), duration (min), effort (1–10), and optional notes.
4. **Upload CSV:** Validates `date, exercise, sets, reps, weight_kg, duration_min, effort`, previews rows, lists invalid rows/reasons, imports valid records into SQLite, prevents duplicate imports, and reports import statistics (plus one-click import of the synthetic sample dataset `data/workout_log.csv`).
5. **Workout Library:** Includes `Bench Press`, `Squats`, `Push-ups`, `Shoulder Press`, `Lat Pulldown`, `Running`, `Cycling`, `Deadlift`, `Bicep Curls`, `Plank`, and additional sample movements, with quick-log navigation.
6. **Analytics:** Separated Weighted (kg), Bodyweight (reps), and Cardio (minutes) weekly tables, week-over-week performance comparisons, consistency & missed-days calculator, verified Personal Bests, and effort analysis.
7. **AI Fitness Coach:** Groq-powered weekly summary, exercise improvement observations, consistency feedback, motivation, and next-week suggestions from aggregated summaries only.
8. **Weekly Workout Plan:** 7-day JSON schedule (`Day`, `Exercise`, `Sets`, `Reps`, `Rest` days) strictly checked in Python against the 10% weekly volume limit.
9. **Profile:** View account info, update display name, and export personal workouts to CSV.
10. **Logout:** Clears session state cleanly.

## 4. Dataset & 10% Volume Validation

- **Sample Dataset (`data/workout_log.csv`):** 88 synthetic rows spanning 6 weeks (`2026-10-26` to `2026-12-06`). Zero real personal data.
- **10% Rule (`utils/plan_validator.py`):**
  - `max_allowed_volume_kg = previous_week_volume_kg * 1.10`
  - Any AI plan exceeding `max_allowed_volume_kg` or referencing unlogged exercises is strictly `REJECTED` in Python and blocked from appearing as an approved plan.
  - First-week logs with no prior history use a conservative baseline check (`BASELINE_APPROVED`) without inventing a prior volume.

## 5. Installation & Running Locally

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add your real GROQ_API_KEY in .env
streamlit run app.py
```

For Streamlit Community Cloud deployment, configure `GROQ_API_KEY` in **App Settings → Secrets**.

## 6. Testing & Responsible AI

- **Automated Tests:** `20 / 20` tests passing (`.\.venv\Scripts\python.exe -m pytest -v`) covering registration/login, per-user isolation, workout CRUD, CSV validation & duplicate prevention, Workout Library, analytics, Groq error handling, 10% guardrail enforcement, and full Streamlit `AppTest` navigation. See [test-log.md](file:///c:/Users/placement/Desktop/fitnessCoach/test-log.md).
- **Responsible AI:** No medical diagnoses, injury treatments, or supplement advice. Pain-related inputs trigger: *"If you are experiencing pain, consult a qualified healthcare professional."*

## 7. Project Links

- **GitHub Repository:** _Not yet published (add repository URL after pushing)._
- **Live Streamlit Deployment:** _Not yet deployed (add Streamlit Community Cloud URL after deployment)._
