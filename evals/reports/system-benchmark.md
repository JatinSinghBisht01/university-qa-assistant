# System benchmark against the initial responses

The current assistant passed **26 of 26 cases (100%)**. The initial assistant’s
saved replies passed **4 of 26 (15.4%)** when graded by the same current
evaluator. **22 cases moved from fail to pass**, with no execution errors in
either run.

## Method

The comparison ran on 14 December 2026 against the 26 reference cases in
[`evals/qa_cases.json`](../qa_cases.json). All 26 original questions and
conversation histories matched the current cases. The replay kept the original
replies and citations and applied the current reference answers and grader.
The fresh run used the branch’s published `nomic-embed-text:v1.5` index.
The current answer provider and the judge for both runs were Ollama
`llama3.2`. The implementation tested was the local
`feature/nomic-embedding-migration` working tree based on `7e961e3`.

The [original report](20261212T053350637738Z.json) scored 0/26 under its
original grading rules. The 4/26 below is the comparable baseline under the
current rules. The difference between those two scores came from regrading
the same saved replies.

## Results

| Grading dimension | Initial replies, regraded | Current replies |
| --- | ---: | ---: |
| Overall pass | 4/26 | 26/26 |
| Answer content | 8/26 | 26/26 |
| Citation support | 9/26 | 26/26 |
| Response status | 4/26 | 26/26 |

| Scenario type | Initial replies, regraded | Current replies |
| --- | ---: | ---: |
| Answer | 0/15 | 15/15 |
| Multi-document | 0/4 | 4/4 |
| Clarification | 0/2 | 2/2 |
| Follow-up | 0/1 | 1/1 |
| Unanswered | 4/4 | 4/4 |

| Case | Initial reply | Current reply |
| --- | --- | --- |
| `MV-005` · Attendance exception | Ruled out sitting the theory exam at 70% attendance. | States the Dean’s approval condition, required evidence, and five-working-day deadline. |
| `MV-008` · Project lead and skills | Named the project lead and said the skills were unspecified. | Cites the lead and the separate requirement for basic circuits and Python. |
| `MV-011` · Exam accommodation | Gave the 15-working-day deadline and reported partial coverage. | Gives the deadline, the Accessibility Office request channel, and the rule for urgent or late requests. |
| `MV-015` · Cohort placement rate | Gave the correct figure alongside unrequested compensation and reported partial coverage. | Identifies B.Tech ECE’s 2027 cohort and gives the supported figure of 65/81 (80.2%) as a complete answer. |
| `MV-021` · Unscoped placement request | Returned PhD placement figures without resolving the requested scope. | Asks for the graduating year and whether the user wants a specific programme or the overall figure. |

The case-level reports preserve the inputs, replies, citations, grading
dimensions, and verdicts. [Initial replies regraded](system-initial-replay.json)
· [Current replies](system-current-nomic.json)

This is a regression benchmark on cases used during development. The result
captures the combined changes to question interpretation, relationship
lookups, retrieval, answer assembly, and response status. The separate
[embedding comparison](embedding-migration.json) isolates ranked retrieval.

## Sequential evaluation runs

All stages used the same 26 question and history inputs. The current-judge
column replays the archived replies and original citations against today’s
reference cases, using the same grading workflow as the latest Nomic run.

| Stage | Archived result | Under the current grader | What changed |
| --- | ---: | ---: | --- |
| [Initial batch](20261212T053350637738Z.json) | 0/26 | 4/26 | Four correct abstentions pass on replay. |
| [Early follow-up batch](20261212T070354282235Z.json) | 6/26, 1 error | 10/26, 1 error | The same saved replies gained four passes on regrading. MV-016 has no saved reply following an Ollama error. |
| [Historical regrade of that follow-up](20261212-regression-regrade.json) | 10/26, 1 error | Same follow-up replies as above | This was a grading rerun of the follow-up batch. It did not generate new replies. |
| [First post-fix batch](20261212T142251Z-regression-fixes.json) | 26/26 | 26/26 | First archived run to pass all 26. |
| [Second post-fix batch](20261212T142403107677Z.json) | 26/26 | 26/26 | Fresh generation after the regression fixes. |
| [Current Nomic batch](system-current-nomic.json) | 26/26 | 26/26 | Nomic retained full pass coverage after the migration. |

The largest change on the fixed set occurred between the early follow-up and
the first post-fix batch. The latest Nomic run matched the historical 26/26
ceiling. Some replies still improved within that score. For MV-011, the
later post-fix reply gave the exam accommodation deadline, while the current
reply also cites where to apply and how urgent or late requests are handled.

The [archived Playwright run](ui-evaluation.docx) covered a broader set.
It passed the same 26 core cases and 8 of 10 additional relationship cases
(34/36 overall). The current 26-case batch did not retest those extra cases,
including the REL-02 placement comparison and REL-03 annual tuition failures.

[Sequential replay results](system-sequential-replays.json) record each case’s
verdict and grading dimensions.

## UI verification

The Playwright runner reached Streamlit, but Chromium closed during launch
before any browser scenario ran. A Streamlit test harness check passed against
the live API for `MV-006`, including the cited reply and saved-reply grade.
The [archived browser report](ui-evaluation.docx) remains the separate browser
baseline.

## Reproduce

Use the same Ollama answer and judge model and the published Nomic index.
Run these from the project root. The replay exits with status 1 when it
successfully grades a report containing failures.

```bash
export LLM_PROVIDER=ollama LLM_MODEL=llama3.2
export LLM_JUDGE_PROVIDER=ollama LLM_JUDGE_MODEL=llama3.2
export EMBEDDING_MODEL=nomic-embed-text:v1.5

uv run --locked -m evals.run \
  --from-report evals/reports/20261212T053350637738Z.json \
  --output /tmp/meridian-initial-replay.json
uv run --locked -m evals.run --output /tmp/meridian-current-benchmark.json
```

A subsequent [Nomic browser retest](ui-nomic-retest.md) completed all 36
scenarios with Playwright locators in the in-app browser and passed 34.
