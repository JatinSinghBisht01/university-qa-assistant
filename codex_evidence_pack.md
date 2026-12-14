# Codex Evidence Pack

**Project** · Meridian Vale University QA Assistant

**Reviewed implementation** · `feature/nomic-embedding-migration` working tree based on `7e961e3`

**Repository** · [university-qa-assistant](https://github.com/JatinSinghBisht01/university-qa-assistant)

The assistant helps prospective students and parents find admissions, tuition,
programme, research, campus, and placement information spread across six
fictional university handbooks. It cites the PDF, page, section, and supporting
quote, and can ask for clarification when the requested scope changes the
answer. The project tests whether exact handbook relationships improve the
evidence supplied to a hybrid retrieval workflow.

## 1. Lifecycle coverage and depth · 30 points

The conversation excerpts below are short selections from the project chat.
The linked commits and files show what was implemented. The migration and retest evidence describes the local working tree.

| Stage | User direction from the chat | Decision and evidence |
| --- | --- | --- |
| Define the problem and corpus | “create a qa chat bot for a college which would help parents and students seeking admission” | Scoped the assistant to Meridian Vale and built a synthetic corpus spanning admissions, academics, careers, research, student support, and governance. [Source handbooks](offline/data/) · [Initial implementation](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/d31a14c) |
| Build retrieval and serving | “what is actual entry point to the application?” | Built PDF extraction and a published SQLite index, then consolidated answering behind a single API. Saved exchanges support grading without regenerating the response. [Backend consolidation](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/daf7203) · [Request flow](README.md#request-flow) |
| Diagnose answer failures | “Retrieve evidence for every part” and “Clarify ambiguity and preserve exceptions” | Worked on programme scoping, compound questions, clarification and policy exceptions, then distinguished answer content, citation support, and grading. [Compound evidence](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/88eaeb8) · [Ambiguity](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/b460ab3) · [Grading](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/c1af767) |
| Simplify and document the runtime | “code should be loosely coupled, simple and easy to understand” | Separated HTTP, QA, retrieval, provider adapters, persistence, UI, and offline indexing. The answer and judge can use separately configured providers. [Layout refactor](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/e9601d1) · [Provider configuration](README.md#configuration) |
| Pilot and extend relationship lookup | “lets not jump directly to graph databse” and “lets work on adding project-to-lab lookup” | Piloted project → lab → support and extended the pattern to handbook relationships such as programme → cohort and award → renewal rules. The lookups reuse the published SQLite records and preserve citation provenance. [Relationship implementation](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/1b1659c) · [Schema and ER diagrams](README.md#database-schema-and-lookup-design) |
| Verify and document the user experience | “write the playwright automation” and “screenshots appended to a doc file with testid and the scenario” | Automated submitting natural-language questions and grading through Streamlit, then captured both UI states in a case-indexed Word report. [Browser runner](evals/ui/run.mjs) · [Word report](evals/reports/ui-evaluation.docx) |
| Replace the macOS embedding dependency | “once the migration is done compare the results from new embedding model with the previous apple baseline embedding model” | Rebuilt and verified both SQLite snapshots for 517 unchanged passages. Compared Apple, Nomic, and EmbeddingGemma 2 with the same ranking settings, then selected Nomic for the published index. [Embedding client](src/meridian_qa/retrieval/embeddings.py) · [Comparison](README.md#embedding-migration-comparison) |
| Compare the system across development stages | “compare the results with the sequential tests we carried out” | Regraded saved replies and original citations with today’s evaluator, and generated a fresh Nomic run on the same 26 cases. This separated changes in grading from changes in the answers. [System benchmark and timeline](evals/reports/system-benchmark.md#sequential-evaluation-runs) |
| Retest the full browser suite | “now test it in ui using playwright for the 36 testcases we had” | Ran all 36 scenarios through Streamlit chat and saved-reply grading. Used Playwright locators in the in-app browser after standalone Chromium closed at launch. [Nomic UI retest](evals/reports/ui-nomic-retest.md) |
| Record repository operating rules | “never directly push to main” and “the schema / indexing should have proper ER diagrams” | Captured branch policy, runtime boundaries, grounding requirements, and schema documentation rules in versioned instructions. [AGENTS.md](AGENTS.md) · [Instructions commit](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/f9aee1d) |

## 2. Codex capability use and fit · 25 points

| How Codex was used | Why it fit the task | Evidence |
| --- | --- | --- |
| Diagnose from real chatbot transcripts | User-supplied replies exposed retrieval of nearby but irrelevant passages for B.Tech and PhD catalogue questions. The examples gave the regression work concrete failure cases. | [Reference questions](evals/qa_cases.json) · [Regression fixes](https://github.com/JatinSinghBisht01/university-qa-assistant/commit/3818127) |
| Refactor across modules with repository instructions | Moving entry points, storage, provider adapters, and offline tasks required tracing dependencies while preserving the API contract. The repository instructions made the runtime and offline boundaries explicit. | [Project layout](README.md#project-layout) · [AGENTS.md](AGENTS.md) |
| Implement and document a scoped retrieval design | Starting with project-to-lab lookup let the team exercise relationship traversal and provenance using records already available in SQLite. The design was then extended to other handbook sections. | [Project-lab tests](tests/test_project_lab.py) · [Lookup design](README.md#database-schema-and-lookup-design) |
| Automate verification and review failures | Browser automation tested the chat and evaluation controls users interact with. Reviewing actual replies alongside judge explanations exposed a grading attribution error even though the failure verdict was correct. | [Playwright scenarios](evals/ui/relationship_cases.json) · [Case findings](README.md#ui-evaluation-findings) |
| Compare model choices with controlled retrieval and replay | Built isolated candidate indexes and held the corpus, prepared queries, ranking, and evidence labels fixed. Replayed historical replies with their citations, then verified behaviour separately through the browser. | [Retrieval benchmark runner](evals/embedding_retrieval.py) · [Sequential replay results](evals/reports/system-sequential-replays.json) |

## 3. Model and reasoning-effort discipline · 20 points

| Workload | Recorded configuration | How it was used |
| --- | --- | --- |
| Codex implementation, debugging, and evaluation review | Historical model and reasoning effort are unrecorded in the available project chat. | Design and diagnosis were broken into scoped tasks. Code changes were checked with focused tests, evaluation reports, or browser cases as appropriate. |
| Chatbot batch generation | `llama3.2` in the archived batch reports. | Exact lookups supply deterministic facts where available. The answer provider supports rewriting or drafting from selected handbook evidence when needed. |
| Batch evaluation judge | `llama3.2` in the archived batch reports. Historical reasoning effort is unrecorded. | The evaluator checks saved answers against reference cases. Fresh generation and saved-reply replay support investigating answer changes and grading changes separately. |
| Embedding migration | Apple NLEmbedding revision 1, Ollama `nomic-embed-text:v1.5`, and `embeddinggemma-2:270m-q8_0-text`. | Used each Ollama model’s retrieval prefixes and recorded digests and vector dimensions. Both Ollama candidates found 14/17 top-five targets. Nomic found 10/17 at rank one versus EmbeddingGemma’s 8/17, so Nomic remains the default. |
| Browser evaluation | The archived run did not record answer or judge settings. The Nomic retest explicitly used Ollama `llama3.2` for both. | Kept the browser scenarios and grading inputs consistent across both runs. |

The [environment template](config/.env.example) configures embedding,
answer, and judge models independently. The full model metadata, corpus
checksum, and ranks are in the [embedding comparison results](evals/reports/embedding-migration.json).

## 4. Working result and engineering craft · 15 points

| Evidence | Observed result | Interpretation |
| --- | --- | --- |
| Unit and integration tests | **47/47 passed** on the current Nomic checkout. | Covers embedding profiles and index compatibility alongside lookup, grading, clarification, and regression behaviour. |
| [Sequential system benchmark](evals/reports/system-benchmark.md#sequential-evaluation-runs) | **4/26** initial replies, **10/26** early follow-up, **26/26** in both post-fix runs, and **26/26** in the fresh Nomic run under today’s evaluator. | The core suite reached 26/26 before the embedding migration. The original 0/26 used earlier grading rules. |
| [Ranked retrieval comparison](README.md#embedding-migration-comparison) | **10/17** top-five evidence hits with Apple and **14/17** with each Ollama candidate. Median warm retrieval per case was about **204 ms**, **42 ms**, and **41 ms** for Apple, Nomic, and EmbeddingGemma respectively. | Same 14 cases and 17 targets. The timings cover the complete local retrieval paths in one measured pass. |
| [Archived Chromium baseline](evals/reports/ui-evaluation.docx) | **34/36** and 72 screenshots. | Captured the original browser run as a case-indexed Word report. |
| [Current Nomic browser retest](evals/reports/ui-nomic-retest.md) | **34/36 (94.4%)**. All 26 core cases and 8 of 10 relationship cases passed. | Standalone Chromium closed before testing. The in-app browser completed all 36 cases with Playwright locators. This retest produced no new screenshot document. |

Two browser cases still fail. `REL-02` returns B.Tech ECE’s placement figures
for a question comparing B.Tech CSE and PhD ECE. The latest grader correctly
identified the wrong cohort. `REL-03` asks which semester or year to price
when the user already specified yearly tuition. The
[retest report](evals/reports/ui-nomic-retest.md) records the expected values
and observed replies.

**Run the reviewed build** using the [Quickstart](README.md#quickstart).
The Nomic embedding path uses Ollama over HTTP and the included index.
Local API, Streamlit, and browser verification ran on macOS. A Linux
clean-checkout smoke test and a release containing this migration remain
pending. The earlier `v0.1.0` release predates the migration and uses the
Apple Swift embedding path.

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

Both scenarios passed in the archived browser run and the Nomic retest. The exact prompts and expected
answers are in the [relationship scenarios](evals/ui/relationship_cases.json).
