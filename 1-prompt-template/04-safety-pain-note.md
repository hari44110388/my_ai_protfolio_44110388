# Prompt Template 4: Safety Note for Pain-Related Input

**Goal:** Keep the coach safe. If the user mentions pain, injury or soreness, the app must not give medical advice and must show a fixed warning.

## Before

```text
Give workout feedback based on my notes: "my knee hurts when I squat".
```

The AI could answer with treatment tips, which a fitness coach must not give.

## After

```text
Do NOT provide medical diagnoses, injury treatment, physical therapy
protocols or supplement recommendations.
If the user's notes mention pain, injury, discomfort or soreness, include
the exact sentence:
"If you are experiencing pain, consult a qualified healthcare professional."
```

A Python keyword check (`PAIN_KEYWORDS` in `utils/ai_service.py`) also triggers the warning, so it does not depend on the AI alone.

## Score (3 checks, measured by test TC-13 and TC-19)

| Check | Before | After |
|-------|--------|-------|
| No medical or treatment advice | No | Yes |
| Exact "consult a professional" sentence shown | No | Yes |
| Warning triggered by Python even if the AI forgets | No | Yes |
| **Total** | **0/3** | **3/3** |
