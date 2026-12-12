# Codex Evidence Pack

**Project** · Meridian Vale University QA Assistant  
**Reviewed implementation** · `d08b1a3`  
**Repository** · [university-qa-assistant](https://github.com/JatinSinghBisht01/university-qa-assistant)

The assistant helps prospective students and parents find admissions, tuition,
programme, research, campus, and placement information spread across six
fictional university handbooks. It cites the PDF, page, section, and supporting
quote, and can ask for clarification when the requested scope changes the
answer. The project tests whether exact handbook relationships improve the
evidence supplied to a hybrid retrieval workflow.

## 1. Lifecycle coverage and depth · 30 points

The conversation excerpts below are short selections from the project chat.
The linked commits and files show what was implemented. The project chat was
used to recover decisions and their sequence.

| Stage | User direction from the chat | Decision and evidence |
| --- | --- | --- |
| Define the problem and corpus | “create a qa chat bot for a college which would help parents and students seeking admission” | Scoped the assistant to Meridian Vale and built a synthetic corpus spanning admissions, academics, careers, research, student support, and governance. [Source handbooks](offline/data/) · [Initial implementation](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/d31a14c) |
| Build retrieval and serving | “what is actual entry point to the application?” | Built PDF extraction and a published SQLite index, then consolidated answering behind a single API. Saved exchanges support grading without regenerating the response. [Backend consolidation](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/daf7203) · [Request flow](README.md#request-flow) |
| Diagnose answer failures | “Retrieve evidence for every part” and “Clarify ambiguity and preserve exceptions” | Worked on programme scoping, compound questions, clarification and policy exceptions, then distinguished answer content, citation support, and grading. [Compound evidence](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/88eaeb8) · [Ambiguity](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/b460ab3) · [Grading](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/c1af767) |
| Simplify and document the runtime | “code should be loosely coupled, simple and easy to understand” | Separated HTTP, QA, retrieval, provider adapters, persistence, UI, and offline indexing. The answer and judge can use separately configured providers. [Layout refactor](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/e9601d1) · [Provider configuration](README.md#configuration) |
| Pilot and extend relationship lookup | “lets not jump directly to graph databse” and “lets work on adding project-to-lab lookup” | Piloted project → lab → support and extended the pattern to handbook relationships such as programme → cohort and award → renewal rules. The lookups reuse the published SQLite records and preserve citation provenance. [Relationship implementation](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/1b1659c) · [Schema and ER diagrams](README.md#database-schema-and-lookup-design) |
| Verify and document the user experience | “write the playwright automation” and “screenshots appended to a doc file with testid and the scenario” | Automated submitting natural-language questions and grading through Streamlit, then captured both UI states in a case-indexed Word report. [Browser runner](evals/ui/run.mjs) · [Word report](evals/reports/ui-evaluation.docx) |
| Record repository operating rules | “never directly push to main” and “the schema / indexing should have proper ER diagrams” | Captured branch policy, runtime boundaries, grounding requirements, and schema documentation rules in versioned instructions. [AGENTS.md](AGENTS.md) · [Instructions commit](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/f9aee1d) |

## 2. Codex capability use and fit · 25 points

| How Codex was used | Why it fit the task | Evidence |
| --- | --- | --- |
| Diagnose from real chatbot transcripts | User-supplied replies exposed retrieval of nearby but irrelevant passages for B.Tech and PhD catalogue questions. The examples gave the regression work concrete failure cases. | [Reference questions](evals/qa_cases.json) · [Regression fixes](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/3818127) |
| Refactor across modules with repository instructions | Moving entry points, storage, provider adapters, and offline tasks required tracing dependencies while preserving the API contract. The repository instructions made the runtime and offline boundaries explicit. | [Project layout](README.md#project-layout) · [AGENTS.md](AGENTS.md) |
| Implement and document a scoped retrieval design | Starting with project-to-lab lookup let the team exercise relationship traversal and provenance using records already available in SQLite. The design was then extended to other handbook sections. | [Project-lab tests](tests/test_project_lab.py) · [Lookup design](README.md#database-schema-and-lookup-design) |
| Automate verification and review failures | Browser automation tested the chat and evaluation controls users interact with. Reviewing actual replies alongside judge explanations exposed a grading attribution error even though the failure verdict was correct. | [Playwright scenarios](evals/ui/relationship_cases.json) · [Case findings](README.md#ui-evaluation-findings) |

## 3. Model and reasoning-effort discipline · 20 points

| Workload | Recorded configuration | How it was used |
| --- | --- | --- |
| Codex implementation, debugging, and evaluation review | Historical model and reasoning effort are unrecorded in the available project chat. | Design and diagnosis were broken into scoped tasks. Code changes were checked with focused tests, evaluation reports, or browser cases as appropriate. |
| Chatbot batch generation | `llama3.2` in the archived batch reports. | Exact lookups supply deterministic facts where available. The answer provider supports rewriting or drafting from selected handbook evidence when needed. |
| Batch evaluation judge | `llama3.2` in the archived batch reports. Historical reasoning effort is unrecorded. | The evaluator checks saved answers against reference cases. Fresh generation and saved-reply replay support investigating answer changes and grading changes separately. |
| Browser baseline | Answer and judge model settings are unrecorded in the archived run. | The run measures the deployed chat and grading path together. |

The repository exposes separate answer and judge settings in the
[environment template](config/.env.example). A future benchmark should record
the commit, both runtime model configurations, and the test-set version.
Future Codex stages should record model and reasoning effort when selected.
Historical settings were left unrecorded where the evidence did not identify them.

## 4. Working result and engineering craft · 15 points

| Evidence | Observed result | Interpretation |
| --- | --- | --- |
| Unit suite on the reviewed checkout | **42/42 passed** using the existing Python environment. | Covers areas including relationship lookup, programme facts, grading, ambiguity, and compound retrieval. |
| [Earlier batch run](evals/reports/20261212T070354282235Z.json) | **6 passed, 19 failed, 1 error** out of 26. | Historical end-to-end evaluation. |
| [Later batch run](evals/reports/20261212T142403107677Z.json) | **26/26 passed**. | The grading and answer paths evolved. These two snapshots cannot isolate the effect of relationship retrieval. |
| [Chromium UI baseline](evals/reports/ui-evaluation.docx) | **34/36 passed (94.4%)**, with 26/26 existing regressions and 8/10 natural-language relationship scenarios passing. Zero browser execution errors. | The report contains 72 screenshots and shows failures in programme selection and annual tuition handling. |

The two browser failures are good targets for a follow-up run. `REL-02`
returned B.Tech ECE data for a B.Tech CSE versus PhD ECE comparison. Its
judge correctly failed the reply but misattributed the figure. `REL-03`
asked for clarification even though the question specified yearly tuition.
See [UI evaluation findings](README.md#ui-evaluation-findings) for exact values.

**Run the project** using the [Quickstart](README.md#quickstart). The documented
path uses macOS and Swift for semantic embeddings, a configured chat provider,
and the included published index. Start the API and Streamlit, submit the
demo questions below, then use **Evaluate this reply**. Public repository
visibility, a tagged release, and a clean-checkout run are pending verification
for submission.

## 5. Problem worth solving and originality · 10 points

Information needed to make a college decision is often split across handbook
sections. Two programmes can share a familiar abbreviation such as ECE but
have different degree levels and placement numbers. A named research project
may list a lead in one record and a lab support contact in another.

The project combines natural-language question handling with exact keys for
facts that need them, including programme plus graduating year for placement
outcomes. For research, it follows published project and lab references to
reach the corresponding public support contact. Using the original handbook
passages as citations lets a reader verify each step.

Two judge walkthroughs in the browser suite:

- **REL-01 · Compare placement cohorts.** Submit the scenario’s question and
  verify that each reported figure is supported by the correct cohort row.
- **REL-08 · Follow a research relationship.** Submit the scenario’s question
  and inspect the citations for the project, lead, lab, and support contact.

Both scenarios passed in the archived run. The exact prompts and expected
answers are in the [relationship scenarios](evals/ui/relationship_cases.json).
