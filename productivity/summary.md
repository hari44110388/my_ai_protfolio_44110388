# Productivity 1: Summary

**Task:** Summarise the AI-33 project brief in 5 lines.

**Prompt used:**

```text
Summarise this project brief in 5 short bullet points for a student: <brief text>
```

**Summary (AI output, edited by me):**

- The Fitness Log Progress Coach tracks workout progress from an uploaded training log (`workout_log.csv`, at least 80 rows).
- Pandas calculates weekly volume, personal bests and consistency; the AI never does the maths.
- The Groq API writes a weekly progress summary and a next-week plan as JSON.
- The plan's volume must not exceed last week's by more than 10%; Python rejects any plan that does.
- The submission needs a GitHub repo, a live Streamlit link, a test log (10+ tests) and a full README, with no hard-coded API key.
