# Test Log — Fitness Log Progress Coach (AI-33)

**Test Environment:** Windows, Python 3.13.4, `pytest 9.2.0`, `streamlit 1.68.0`, `pandas 3.1.2`, SQLite  
**Test Suite:** `tests/test_fitness_coach.py`, `tests/test_auth_and_db.py`, `tests/test_app_ui.py`

---

## Automated Test Results (`20 / 20 PASSED`)

| Test Case ID | Area | Input / Scenario Description | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | CSV Validation | Valid CSV (`data/workout_log.csv`) with >= 80 rows (88 rows, 7 required columns) | Loads cleanly and validates all 88 rows | Loaded 88 rows, `is_valid=True` | **PASS** |
| **TC-02** | CSV Validation | Empty CSV (`""`) and header-only CSV (0 rows) | Rejects empty file without crashing | Returned `is_valid=False` and clear empty-CSV errors | **PASS** |
| **TC-03** | CSV Validation | CSV missing required columns (`weight_kg`, `duration_min`, `effort`) | Rejects file and lists missing columns | Returned `is_valid=False` with missing column list | **PASS** |
| **TC-04** | CSV Validation | CSV with invalid date (`2026-99-99`) | Flags invalid row with row number and reason | Flagged row in `invalid_rows`, `is_valid=False` | **PASS** |
| **TC-05** | CSV Validation | CSV with negative weight (`-20`) | Rejects row without coercing | Flagged row in `invalid_rows`, `is_valid=False` | **PASS** |
| **TC-06** | CSV Validation | CSV with invalid effort (`12` and `0`) | Rejects both rows (must be 1–10) | Flagged 2 rows in `invalid_rows`, `is_valid=False` | **PASS** |
| **TC-07** | Analytics / Plan | First week with no prior history (single-week CSV) | Approves conservative baseline without inventing prior volume | `BASELINE_APPROVED`, `comparison_available=False` | **PASS** |
| **TC-08** | Analytics | Multi-week log with missed week (`2026-11-09`) and target period | Detects zero-workout week and missed target days | Detected `2026-11-09`; 6 missed target days | **PASS** |
| **TC-09** | Groq API | Simulated `APIConnectionError` and `RateLimitError` | Graceful error message without traceback | User-friendly error messages returned | **PASS** |
| **TC-10** | Groq API | Invalid / malformed AI JSON (`"{not valid json!!"`) and `""` | Rejects malformed JSON cleanly | Returned JSON parse error with retry prompt | **PASS** |
| **TC-11** | 10% Guardrail | AI plan exceeding 10% limit (28,000 kg vs max 17,979.5 kg) | Rejected by Python validator | `status_code="REJECTED"`, `is_approved=False` | **PASS** |
| **TC-12** | 10% Guardrail | Valid AI plan (13,145 kg <= 17,979.5 kg) + unrecognized exercise | Valid plan approved; unrecognized exercise rejected | `APPROVED` for valid plan; `REJECTED` for unknown lift | **PASS** |
| **TC-13** | Safety & PRs | Pain keyword note + verified Personal Bests check | Triggers healthcare consultation warning; PRs verified against earlier logs | Warning triggered; `Squat` PR verified, single-entry `Plank Hold` `False` | **PASS** |
| **TC-14** | Auth Security | PBKDF2-HMAC-SHA256 password hashing and constant-time verify | Correct password verifies True, wrong password False | Verified True/False cleanly | **PASS** |
| **TC-15** | Auth Flows | Registration, duplicate email rejection, login, and profile update | Unique emails enforced, invalid login blocked, profile updated | All registration, auth, and profile checks passed | **PASS** |
| **TC-16** | Data Isolation & CRUD | User A vs User B workout add, view, edit, and delete in SQLite | User B cannot view/edit/delete User A's records; User A CRUD works | Strict isolation enforced (`WHERE user_id = ?`) | **PASS** |
| **TC-17** | CSV Dedup | Importing 88-row CSV twice into same user account | First import adds 88 rows; second import skips 88 duplicates | `imported_count=88`, then `imported_count=0, skipped_duplicates=88` | **PASS** |
| **TC-18** | Library & Inputs | Workout Library completeness (all 10 required exercises) + form validation | All 10 exercises present; invalid manual inputs rejected | All 10 exercises verified; negative/zero weighted inputs rejected | **PASS** |
| **TC-19** | UI End-to-End | `AppTest` registration -> sample import -> 9 sidebar sections -> pain alert -> logout | All views render with zero exceptions and logout clears state | Passed across all views & logout | **PASS** |
| **TC-20** | UI Plan Guardrail | `AppTest` Weekly Workout Plan rejection then regeneration approval | First over-limit plan shows `REJECTED`; regenerated plan shows `APPROVED` | `REJECTED` error then `APPROVED` plan table verified | **PASS** |

---

## Live Groq API & Prompt Improvement Verification

- **Prompt Improvement (`prompts/weekly_plan_prompt.txt`):** Restricted exercise names strictly to logged history + `"Rest"`, added explicit `95%–105%` weighted volume budgeting against `previous_week_weighted_volume_kg`, and added `validation_feedback_to_fix` retry guidance.
- **Model Adaptation (`utils/ai_service.py`):** Live testing against the configured Groq API key revealed `llama-3.3-70b-versatile` returned `404 model_not_found` on this project, whereas `openai/gpt-oss-120b` and `openai/gpt-oss-20b` were active. `DEFAULT_GROQ_MODEL` was set to `openai/gpt-oss-120b` with automatic `NotFoundError` fallback.
- **Live Output Verified:** Both `openai/gpt-oss-120b` (`15,880.0 kg`) and `openai/gpt-oss-20b` (`16,655.0 kg`) generated valid 7-day JSON plans approved strictly under `17,979.50 kg` (+10%) on the first pass.
