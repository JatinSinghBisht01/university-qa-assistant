# Nomic browser evaluation

The current assistant passed **34 of 36 UI scenarios (94.4%)**. It matched
the archived [Chromium baseline](ui-evaluation.docx), including both failures.

| Scenario set | Passed | Failed |
| --- | ---: | ---: |
| Core cases, MV-001 through MV-026 | 26 | 0 |
| Relationship cases, REL-01 through REL-10 | 8 | 2 |
| **Total** | **34** | **2** |

All relationship cases passed except REL-02 and REL-03.

| Case | Expected | Observed |
| --- | --- | --- |
| REL-02 · 2027 placement comparison for B.Tech CSE and PhD ECE | B.Tech CSE 93/110 (84.5%) and PhD ECE 3/4 (75.0%). | Returned B.Tech ECE’s 80.2% and ₹8.4 LPA median CTC, then said it could not verify B.Tech CSE. The judge correctly identified B.Tech ECE as the wrong cohort. |
| REL-03 · Yearly B.Tech ECE tuition | ₹144,000 for two semesters at ₹72,000 each. | Asked which semester or year to price. The judge failed the clarification because it left the annual amount unanswered. |

The run used the current branch’s Nomic handbook index with Ollama
`llama3.2` for answers and grading. The standalone Playwright runner’s
Chromium process closed before it could run any cases. The completed run
used Playwright locators in the in-app browser against the same live
Streamlit app and API. Each scenario started a fresh chat, except the
follow-up case kept both turns together. Saved references graded single-turn
core cases. The follow-up and relationship cases used the configured expected
answers in the UI’s grading form. The recovered run completed all 36 cases
with recorded verdicts. No new screenshot document was generated.
