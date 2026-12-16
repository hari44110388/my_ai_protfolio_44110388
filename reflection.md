# Reflection

**What I built:** A Fitness Log Progress Coach with Streamlit, Pandas, SQLite and the Groq API, deployed on Streamlit Community Cloud with 20 passing tests.

**What I learned**

- AI should write the words, but Python should do the maths and enforce the rules. The 10% limit is checked in code, so a wrong AI plan is rejected instead of shown.
- A good prompt has strict rules and a fixed JSON schema. Adding the volume budget to my weekly plan prompt changed the result from a rejected 28,000 kg plan to approved plans around 16,000 kg.
- AI-written code can fail in the real environment. My hard-coded model returned a 404, and a fallback loop with clear error messages fixed it.
- Testing edge cases (empty CSV, first week with no history, a missed week, bad AI JSON) found problems that normal inputs never showed.

**What was difficult:** Getting the AI to stay inside the volume limit, and handling every API error without crashing the app.

**What I would do next time**

- Commit smaller changes more often, so the history shows each step.
- Write the README and portfolio files while building, not at the end.
- Add charts for cardio and bodyweight progress, and test with a larger real-world dataset.
