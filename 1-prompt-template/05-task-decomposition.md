# Prompt Template 5: Task Decomposition

**Goal:** Turn one big project idea into small steps that AI can build one by one.

## Before (one-shot prompt)

```text
Develop an AI-powered Fitness Log Progress Coach web application using
Python, Streamlit, Pandas and Groq API.
```

Result: one huge answer, hard to test, with mistakes hidden inside.

## After (decomposed into tasks)

```text
Build the Fitness Log Progress Coach in these separate steps.
Finish and test each step before the next.

1. User registration and login (hashed passwords, per-user data).
2. CSV upload with validation (required columns, bad dates, negative
   weights, effort 1-10) and a clear error for wrong or empty files.
3. Pandas analytics: weekly volume, personal bests, days trained.
4. Charts per exercise and a personal-best list.
5. Groq weekly progress summary (JSON output).
6. Groq next-week plan with a Python check for the 10% volume limit.
7. Error handling: API errors, empty results, invalid AI JSON.
8. Tests (10+ inputs) and a test-log.md.
```

## Score (rubric, 5 checks)

| Check | Before | After |
|-------|--------|-------|
| Each step can be tested separately | No | Yes |
| Numbers computed in Pandas, not by AI | No | Yes |
| Safety and the 10% rule included | No | Yes |
| Error handling planned | No | Yes |
| Tests planned | Yes | Yes |
| **Total** | **1/5** | **5/5** |

The result was the full app with 20 passing tests (see `mini_project/test-log.md`).
