# AI Portfolio - Kobaku Srihari

**Name:** Kobaku Srihari
**Course:** Generative AI (AI-33), Placement Training Programme, T.I.M.E. (SIST Phase 3 Technical Training)
**GitHub:** hari44110388

## Skills

- **Languages and libraries:** Python, Pandas, Plotly, SQLite
- **Web apps:** Streamlit (Streamlit Community Cloud deployment)
- **Generative AI:** Groq API (LLM calls with JSON-mode output), prompt engineering, task decomposition, JSON-formatted prompts
- **Quality and safety:** pytest, `streamlit.testing.v1.AppTest`, deterministic validation of AI output, responsible-AI guardrails
- **Security basics:** PBKDF2 password hashing, API keys kept in `.env` / Streamlit Secrets (never committed)

## Portfolio Contents

| # | Criterion | Location |
|---|-----------|----------|
| 1 | README (this file) | `README.md` |
| 2 | Prompt templates (5, each with before / after / score) | [`1-prompt-template/`](./1-prompt-template/) |
| 3 | AI coding (code + bug found and fixed) | [`ai-coding/`](./ai-coding/) |
| 4 | Productivity (summary, email, slide outline) | [`productivity/`](./productivity/) |
| 5 | Reflection | [`reflection.md`](./reflection.md) |
| 6 | Individual AI mini-project | [`mini_project/`](./mini_project/) |

## Mini-Project: Fitness Log Progress Coach (AI-33)

A multi-user Streamlit web app that tracks workout progress from a training log and gives safe, motivating weekly feedback.

- Upload a CSV workout log (`date, exercise, sets, reps, weight_kg, duration_min, effort`), validated before import
- Weekly volume, personal bests and consistency are computed with Pandas, never by the LLM
- Groq API writes the weekly progress summary and a 7-day plan as JSON
- A Python check rejects any plan whose volume exceeds last week's by more than 10%
- Safety: no medical, injury or supplement advice; a "consult a professional" note appears for pain-related input

**Live app:** https://myaiprotfolio44110388-nr5umjavvuvt9xvgtofebg.streamlit.app/
**Details:** [`mini_project/README.md`](./mini_project/README.md) and [`mini_project/test-log.md`](./mini_project/test-log.md)
