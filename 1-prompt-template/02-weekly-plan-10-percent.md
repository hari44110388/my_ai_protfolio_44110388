# Prompt Template 2: Weekly Plan with 10% Volume Budget

**Goal:** Generate a 7-day plan whose weighted volume is at most 10% above last week's volume.

## Before

```text
Create a 7-day workout plan for next week based on my workout history.
Return JSON with day, exercise, sets and reps.
```

The model had no volume limit to work with, so it sometimes planned far too much.

## After (from `mini_project/prompts/weekly_plan_prompt.txt`)

```text
Use ONLY exercise names from the logged history, or "Rest".
Before outputting JSON, compute sets * reps * reference_weight_kg for every
weighted entry and sum them.
Aim for 95%-105% of previous_week_weighted_volume_kg and NEVER exceed
max_allowed_weighted_volume_kg (= previous_week_weighted_volume_kg * 1.10).
If validation_feedback_to_fix is provided from a rejected attempt, reduce
sets/reps or replace an entry with a rest/cardio day until the total is
within the limit.
Return ONLY the JSON object: {"plan": [{"day","exercise","sets","reps"}]}
```

## Score (measured by the Python validator)

Limit for the test week: previous volume x 1.10 = **17,979.5 kg**.

| Version | Proposed volume | Python result |
|---------|-----------------|---------------|
| Before (test TC-11 over-limit plan) | 28,000 kg | **REJECTED** |
| After, `openai/gpt-oss-120b` | 15,880 kg | **APPROVED** |
| After, `openai/gpt-oss-20b` | 16,655 kg | **APPROVED** |

The prompt asks the AI to respect the limit, but the 10% rule is still enforced in Python (`utils/plan_validator.py`), so the AI is never trusted alone.
