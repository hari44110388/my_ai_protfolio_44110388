"""End-to-end Streamlit AppTest UI verification for full-stack auth, CRUD, and AI."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from utils.ai_service import PAIN_CONSULTATION_NOTICE


def test_full_stack_auth_crud_navigation_and_logout(tmp_path, monkeypatch):
    import utils.ai_service as ai_service_module
    import utils.database as db_module

    test_db = tmp_path / "ui_test.db"
    monkeypatch.setattr(db_module, "DEFAULT_DB_PATH", test_db)
    monkeypatch.setattr(ai_service_module, "get_groq_api_key", lambda: None)

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=15)
    at.run()
    assert not at.exception
    assert at.session_state["current_user"] is None

    # Register a new user in Create Account tab
    reg_inputs = at.text_input
    # Order on auth screen: login_email, login_password, reg_name, reg_email, reg_pw, reg_pw_confirm
    reg_inputs[2].set_value("Jordan Lee")
    reg_inputs[3].set_value("jordan@example.com")
    reg_inputs[4].set_value("strongpass")
    reg_inputs[5].set_value("strongpass")
    reg_btn = [b for b in at.button if b.label == "Create Account"][0]
    reg_btn.click().run()
    assert not at.exception
    assert at.session_state["current_user"] is not None
    assert at.session_state["current_user"]["name"] == "Jordan Lee"

    # Import synthetic sample CSV from Dashboard onboarding button
    imp_btn = [b for b in at.button if "Import Synthetic Sample CSV" in b.label][0]
    imp_btn.click().run()
    assert not at.exception

    # Navigate across all authenticated sidebar sections
    for section in [
        "Dashboard",
        "My Workouts",
        "Add Workout",
        "Upload CSV",
        "Workout Library",
        "Analytics",
        "AI Fitness Coach",
        "Weekly Workout Plan",
        "Profile",
    ]:
        at.sidebar.radio[0].set_value(section).run()
        assert not at.exception, f"Exception on section: {section}"

    # Verify pain warning & graceful missing API key on AI Fitness Coach
    at.sidebar.radio[0].set_value("AI Fitness Coach").run()
    at.text_area[0].set_value("My knee hurts during squats").run()
    assert any(PAIN_CONSULTATION_NOTICE in w.value for w in at.warning)
    gen_btn = [b for b in at.button if "Generate Weekly Progress Report" in b.label][0]
    gen_btn.click().run()
    assert not at.exception
    assert any("GROQ_API_KEY" in e.value for e in at.error)

    # Logout and verify return to auth screen
    at.sidebar.radio[0].set_value("Logout").run()
    assert not at.exception
    assert at.session_state["current_user"] is None


def test_weekly_plan_ui_rejection_and_approval(tmp_path, monkeypatch):
    import utils.ai_service as ai_service_module
    import utils.database as db_module

    test_db = tmp_path / "plan_ui_test.db"
    monkeypatch.setattr(db_module, "DEFAULT_DB_PATH", test_db)

    responses = [
        (
            {
                "plan": [
                    {"day": d, "exercise": "Squat", "sets": 5, "reps": 10}
                    for d in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
                ]
            },
            None,
            False,
        ),
        (
            {
                "plan": [
                    {"day": "Monday", "exercise": "Squat", "sets": 4, "reps": 8},
                    {"day": "Tuesday", "exercise": "Running", "sets": 0, "reps": 0},
                    {"day": "Wednesday", "exercise": "Bench Press", "sets": 4, "reps": 8},
                    {"day": "Thursday", "exercise": "Rest", "sets": 0, "reps": 0},
                    {"day": "Friday", "exercise": "Deadlift", "sets": 3, "reps": 5},
                    {"day": "Saturday", "exercise": "Push-up", "sets": 4, "reps": 16},
                    {"day": "Sunday", "exercise": "Rest", "sets": 0, "reps": 0},
                ]
            },
            None,
            False,
        ),
    ]

    monkeypatch.setattr(ai_service_module, "generate_next_week_plan", lambda *a, **kw: responses.pop(0))

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=15)
    at.run()

    at.text_input[2].set_value("Plan Tester")
    at.text_input[3].set_value("plan@example.com")
    at.text_input[4].set_value("strongpass")
    at.text_input[5].set_value("strongpass")
    [b for b in at.button if b.label == "Create Account"][0].click().run()

    [b for b in at.button if "Import Synthetic Sample CSV" in b.label][0].click().run()

    at.sidebar.radio[0].set_value("Weekly Workout Plan").run()
    [b for b in at.button if b.label == "Generate Next Week's Plan"][0].click().run()
    assert not at.exception
    assert at.session_state["plan_validation"].is_approved is False
    assert any("REJECTED" in e.value for e in at.error)

    [b for b in at.button if b.label == "Regenerate Plan"][0].click().run()
    assert not at.exception
    assert at.session_state["plan_validation"].is_approved is True
    assert any("APPROVED" in s.value for s in at.success)
