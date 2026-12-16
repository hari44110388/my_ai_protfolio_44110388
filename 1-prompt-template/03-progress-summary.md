# Prompt Template 3: Weekly Progress Summary (No Invented Numbers)

**Goal:** Write a motivating weekly summary that uses only numbers calculated by Pandas.

## Before

```text
Here is my workout data. Write a weekly progress summary and motivate me.
```

## After (from `mini_project/prompts/fitness_progress_prompt.txt`)

```text
You are an encouraging, evidence-grounded fitness progress coach.
1. Base EVERY statement strictly on the aggregated summary JSON provided.
2. NEVER invent numbers, weights, dates or personal bests not in the input.
3. NEVER claim improvement unless the summary shows an increase or a new PR.
4. No medical, injury or supplement advice.
5. If is_first_week_no_history is true, say this is a baseline week.
Return ONLY valid JSON with keys: weekly_progress_summary,
performance_highlights, consistency_feedback, improvement_observations,
next_week_recommendations.
```

## Score (rubric, 5 checks)

| Check | Before | After |
|-------|--------|-------|
| Uses only numbers from the input | No (invents totals) | Yes |
| Claims improvement only when data shows it | No | Yes |
| Handles first week with no history | No | Yes |
| Output is structured JSON with fixed keys | No | Yes |
| No medical or supplement advice | Yes | Yes |
| **Total** | **1/5** | **5/5** |

Only a small aggregated summary is sent to the AI, never the whole CSV.
