# Meridian Vale University QA Assistant

## Overview

Meridian Vale QA helps prospective students and parents explore admissions,
fees, scholarships, programmes, campus services, research, and placements.
The Streamlit app answers from the [Meridian Vale handbooks](offline/data/)
and cites the PDF, page, section, and supporting quote. The handbooks
describe a fictional institution.

The backend combines exact handbook lookups with keyword and semantic search
over SQLite. It can resolve follow-up questions, ask for missing details, and
report gaps in the available evidence. The API saves each question and reply
so it can be graded later.

### UI evaluation summary

**34 of 36 scenarios passed (94.4%)** in the 13 December 2026 (IST) Chromium
baseline, with zero browser execution errors. All 26 existing regression
cases passed, and 8 of 10 natural-language relationship cases passed. The two
failures involved selecting the wrong programme for a placements comparison
and asking for clarification on a yearly tuition request.

The score measures the chatbot and in-app grading together. Read the
[full Word report](evals/reports/ui-evaluation.docx) or the
[case findings](#ui-evaluation-findings) for the expected answers and
observed replies.

The [Codex Evidence Pack](codex_evidence_pack.md) maps the project’s
development stages, model settings, and verification to the contest rubric.

The [embedding migration comparison](#embedding-migration-comparison) compares
Apple, Ollama Nomic, and an EmbeddingGemma 2 candidate on the handbook corpus.

The [system benchmark](#system-benchmark-against-the-initial-responses) compares
the current chatbot with its earliest saved replies under the same evaluator.

## Quickstart

Download `university-qa-assistant-v0.1.0-nomic-498081e.zip` from the
[v0.1.0 release assets](https://github.com/JatinSinghBisht01/university-qa-assistant/releases/tag/v0.1.0),
extract it, and run these commands from the extracted project directory. The
ZIP includes the API, Streamlit UI, dependency lockfile, and published Nomic
handbook index. GitHub’s generated source archives reflect the original tag.

You’ll need uv, Python 3.12 or later, and Ollama. The Nomic build was verified
on macOS. A clean Linux smoke test remains pending.

1. Install the locked Python dependencies.

   ```bash
   uv sync --locked
   ```

2. Start Ollama and download the embedding model and default chat model.

   ```bash
   ollama pull nomic-embed-text:v1.5
   ollama pull llama3.2
   ```

   See [Configuration](#configuration) to use a different answer or grading
   provider.

3. Start the API.

   ```bash
   uv run --locked uvicorn meridian_qa.api.main:app
   ```

4. Start Streamlit in a second terminal and open
   [http://127.0.0.1:8501](http://127.0.0.1:8501).

   ```bash
   uv run --locked --with streamlit streamlit run ui/streamlit_app.py
   ```

## Usage

### Streamlit chat

Try “What are the B.Tech branches?” or “What percentage of B.Tech ECE
placement seekers were placed in 2027?” Open the sources under a reply to
inspect its evidence. Use **Evaluate this reply** to grade the saved exchange.

The welcome screen uses the browser’s timezone for its greeting and offers
sample questions. A standalone greeting returns a short guide to the
assistant’s topics. The UI shows handbook editions and reporting cutoffs
separately.

### HTTP API

| Endpoint | Purpose |
| --- | --- |
| `POST /ask` | Ask a question with optional conversation history. Returns an answer, sources, and an exchange ID. |
| `POST /eval` | Grade a saved exchange by ID. Known questions use the matching reference case. For an ad hoc question, supply `expected_answer` and optionally `type`. |
| `GET /coverage` | Report the handbook editions, latest explicitly dated guide snapshot, and placement reporting cutoff from the published index. |

Send questions and optional conversation history to `POST /ask`. It saves the
original question, history, reply and citations in `src/meridian_qa/index/qa_exchanges.sqlite3` and
returns an `exchange_id`.

```bash
curl -s http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  -d '{"question":"What percentage of B.Tech ECE placement seekers were placed in 2027?"}'
curl -s http://127.0.0.1:8000/eval -H 'Content-Type: application/json' \
  -d '{"exchange_id":"REPLACE_WITH_RETURNED_ID"}'
```

## Configuration

Set `MERIDIAN_QA_API_URL` when Streamlit should use an API address other than
`http://127.0.0.1:8000`. See the [environment template](config/.env.example)
for available settings.

### Handbook embeddings

`EMBEDDING_MODEL` defaults to `nomic-embed-text:v1.5`.
`EMBEDDING_BASE_URL` defaults to `http://127.0.0.1:11434`.
Set the same values when building, publishing, and serving an index. The
embedding settings are independent of the answer and judge settings.
Nomic uses `search_document: ` for passages and `search_query: ` for queries.
Prefixes are applied only to inputs sent for embedding. The index stores the
provider, model tag and digest, both prefixes, and vector dimension so ranked
search can detect a mismatch. An embedding model change requires a rebuild
and publication. Exact handbook lookups read passage records directly.
The adapter also supports EmbeddingGemma 2’s retrieval prefixes for isolated
comparison runs.

### Chat providers

Ollama is the default. Set `LLM_PROVIDER` and `LLM_MODEL` for answers.
`LLM_BASE_URL` overrides the provider's default endpoint and `LLM_API_KEY`
supplies a bearer token when needed. The `openai-compatible` adapter expects a
Chat Completions base URL including its API prefix, such as `https://api.openai.com/v1`
or `http://127.0.0.1:1234/v1`, and a model that supports structured JSON Schema responses.

Set `LLM_JUDGE_PROVIDER`, `LLM_JUDGE_MODEL`, `LLM_JUDGE_BASE_URL`, and
`LLM_JUDGE_API_KEY` when the judge uses separate settings. The judge inherits
the answer settings for the same provider, except credentials are not inherited
when the judge URL differs. The legacy `OLLAMA_MODEL` and `OLLAMA_JUDGE_MODEL`
variables still work for Ollama when their provider-neutral equivalents are absent.

Copy `config/.env.example` to a local `.env` if you want uv to load settings:

```bash
uv run --locked --env-file .env uvicorn meridian_qa.api.main:app
```

Cloud chat providers receive the question and selected handbook excerpts.
A cloud judge receives the answer and citations along with the reference material.
Changing the chat provider does not require rebuilding embeddings.

## Project layout

The tree shows the main source files and data locations. Package markers and individual tests are omitted.

```text
src/meridian_qa/
  api/                  ASGI entry point and HTTP routes
  qa/                   Intent, evidence selection, and answer and grading workflows
  llm/                  Structured chat client and provider adapters
  retrieval/            SQLite records, hybrid ranking, and shared Ollama embedding client
  memory/               Exchange handling and SQLite storage
  guardrails.py         Citation validation and answer coverage
  config.py             Repository and runtime paths
  resources/            Domain vocabulary
  index/                Published handbook index and local exchange database
ui/
  streamlit_app.py      Chat, citations, and evaluation controls
  api_client.py         HTTP client for the backend
offline/
  data/                 Source handbook PDFs
  extracted/            Extracted handbook content
  index/                Staged handbook index
  scripts/              PDF extraction, index build, and publication
tests/                  Automated regression tests
evals/
  qa_cases.json         Reference questions, answers, and citations
  run.py                Fresh evaluation and saved-reply replay
  embedding_retrieval.py  Ranked evidence comparison on a fixed handbook snapshot
  ui/                   Playwright scenarios, runner, and Word report generator
  reports/              Batch comparisons, embedding benchmarks, and browser evidence
config/
  .env.example          Example API, embedding, answer, and judge settings
```

## Architecture

### Component diagram

```mermaid
flowchart TD
    UI["Streamlit UI"]
    API["Starlette API"]
    QA["QA workflow"]
    RET["Handbook retrieval"]
    EMB["Ollama embeddings"]
    LLM["Structured chat client"]
    EX[("SQLite exchanges")]
    IDX[("Published SQLite handbook index")]
    BUILD["Offline extraction and index builder"]
    PDF["Handbook PDFs"]
    JUDGE["Grading service"]
    EVAL["Batch evaluation"]
    PROVIDER["Ollama or OpenAI-compatible adapter"]

    UI -->|HTTP| API
    API -->|Ask| QA
    API -->|Save or load exchange| EX
    API -->|Grade saved reply| JUDGE
    QA -->|Exact records or ranked search| RET
    QA -->|Rewrite or draft when needed| LLM
    RET --> IDX
    RET -->|Embed query| EMB
    BUILD -->|Embed passages| EMB
    PDF --> BUILD
    BUILD -->|Explicit publish| IDX
    JUDGE -->|Semantic grading when needed| LLM
    LLM --> PROVIDER
    EVAL -->|Generate fresh replies| QA
    EVAL -->|Grade fresh or saved replies| JUDGE
```

QA owns question interpretation, vocabulary normalization, and ranking hints. Retrieval accepts prepared queries and exposes public methods for ranked evidence and exact records. The chat client selects an adapter independently for answering and judging. The handbook index and the exchange database have separate lifecycles.

### Request flow

```mermaid
sequenceDiagram
    participant U as User and Streamlit
    participant A as API
    participant Q as QA workflow
    participant R as Retrieval
    participant L as Chat provider

    U->>A: POST /ask with question and recent history
    A->>Q: Validate input and start the exchange
    Q->>Q: Normalize wording and resolve question scope
    opt Follow-up needs rewriting
        Q->>L: Rewrite the question with relevant history
        L-->>Q: Standalone question
    end
    Q->>Q: Split supported compound questions into parts
    loop Each part that needs evidence
        Q->>R: Read exact handbook records
        R-->>Q: Records with source metadata
        alt Exact lookup or clarification applies
            Q->>Q: Build the cited result or ask for missing scope
        else Answer needs passage search
            Q->>R: Search using normalized text and ranking hints
            R-->>Q: Ranked handbook passages
            Q->>L: Send the question and selected evidence
            L-->>Q: Structured claims and citation quotes
            Q->>Q: Validate quotes and determine coverage
        end
    end
    Q-->>A: Combine reply, status, and citations
    A->>A: Save question, history, and response in SQLite
    A-->>U: Return reply, sources, and exchange ID
```

Some catalogue questions and narrowly scoped follow-ups resolve early from the index. For ranked searches, retrieval compares the question embedding with stored vectors and also searches handbook keywords. The response can contain an answer, a partial answer, a clarification, or a statement that evidence is missing. Streamlit displays the reply and the cited filename, PDF page, section, and quote. Evaluating a saved reply is a separate request to `POST /eval`.

### Project mind map

```mermaid
mindmap
  root((Meridian Vale QA))
    User experience
      Streamlit chat
      Cited answers
      Saved reply grading
    Runtime
      API and exchange storage
      QA and citation validation
      Hybrid retrieval
      Configurable chat providers
    Handbook data
      Source PDFs
      Extracted pages and tables
      Published SQLite index
    Verification
      Regression tests
      Reference cases
      Fresh evaluation and replay
```

## Testing and evaluation

### Regression tests

```bash
uv run --locked python -m unittest discover -s tests
```

The latest unit and integration test run passed 47/47.

### Batch evaluation

Run the reference cases using the configured answer and judge providers.

```bash
uv run --locked -m evals.run
```

Pass `--case MV-015` to run an individual case. To test grading changes
against saved replies and citations, use replay mode.

```bash
uv run --locked -m evals.run --from-report evals/reports/REPORT.json
```

Replay reports cases with missing saved answers or changed question
histories as errors.

### System benchmark against the initial responses

The current system passed **26/26**, compared with **4/26** for the initial
saved replies (15.4% → 100%). Both sets used the same 26 questions, reference
answers, and `llama3.2` judge. The regrade preserves the initial responses
and citations. The comparison measures the combined system changes.

The [sequential comparison](evals/reports/system-benchmark.md#sequential-evaluation-runs)
shows that both post-fix batches already passed 26/26. The Nomic migration
retained that score. See the [system benchmark report](evals/reports/system-benchmark.md)
for the case examples, raw results, and reproduction commands.

### Browser evaluation and screenshot report

Start the local API and Streamlit using the commands above. Install Node.js
20 or later, then run these from the project root:

```bash
npm --prefix evals/ui ci
npm --prefix evals/ui exec -- playwright install chromium
uv run --locked --with python-docx node evals/ui/run.mjs
```

The runner exercises the actual chat and **Evaluate this reply** controls in
a fresh browser context for every case. It runs the 26 regression cases in
`evals/qa_cases.json` and the 10 natural-language relationship scenarios in
`evals/ui/relationship_cases.json`. The follow-up case sends its two user
turns in the same chat. The runner uses saved references where the question
and history match and supplies the expected answer in the form otherwise.

Each run writes `results.json`, PNGs, and `ui-evaluation.docx` under
`evals/ui/artifacts/`. The Word report groups the submitted inputs, expected
answer, observed reply, grade, and screenshots by test ID. It includes an
answer screenshot with the source panel expanded and a second screenshot
after grading. If a case errors, the runner records the failed stage, saves
a screenshot when possible, and continues.

For a smaller run or a different local port:

```bash
uv run --locked --with python-docx node evals/ui/run.mjs \
  --case MV-016 --case MV-022 --case REL-08 --url http://127.0.0.1:8501
```

Use `--list` to see the case IDs and questions, `--channel chrome` for
installed Chrome, or `--timeout SECONDS` to change the per-browser-action
timeout. To use Firefox, install it with
`npm --prefix evals/ui exec -- playwright install firefox` and pass
`--browser firefox`. To rebuild only the Word report:

```bash
uv run --locked --with python-docx python evals/ui/report.py PATH_TO/results.json
```

The screenshot directory is ignored by Git. Browser sessions are isolated
and the runner does not save browser login state.

### UI evaluation findings

The [Nomic browser retest](evals/reports/ui-nomic-retest.md) repeated the
36 scenarios and matched the archived score of 34/36. REL-02 and REL-03
remained the only failures.

The [reviewed Word report](evals/reports/ui-evaluation.docx) records the
Chromium run from 13 December 2026 (IST). It contains the questions,
expected answers, actual replies, grades, and 72 screenshots. The run
measures the chatbot and its in-app evaluator together. The run metadata
does not identify the answering or grading model.

| Scenario set | Passed | Failed |
| --- | ---: | ---: |
| Existing regression cases | 26 | 0 |
| Natural-language relationship cases | 8 | 2 |
| **Total** | **34** | **2** |

All four multi-document cases and all four cases with unavailable answers
passed. The same 26 existing regression cases also scored 26/26 in the
[earlier batch evaluation](evals/reports/20261212T142403107677Z.json).

| Case | What happened | What to improve |
| --- | --- | --- |
| `REL-02` | The question compared 2027 placements for B.Tech Computer Science and PhD Electronics and Communication Engineering. The reply gave 65/81 (80.2%), which belongs to B.Tech ECE. It missed both requested figures, 93/110 (84.5%) for B.Tech CSE and 3/4 (75.0%) for PhD ECE. The evaluator correctly failed the reply, but its explanation misattributed the figure to PhD ECE. | Verify evidence against each programme, degree and cohort in the comparison. Check the evaluator’s programme attribution separately. |
| `REL-03` | The question asked for yearly B.Tech ECE tuition. The bot asked which semester or year to price. The expected amount was ₹144,000 for two semesters at ₹72,000 each. | Recognize “yearly” as an annual tuition request and show the per-semester basis. |

The Word report is a baseline snapshot for this review. Routine run outputs
and raw screenshots stay in the ignored artifacts directory.

## Build and publish the index

When the PDFs change, refresh the extracted corpus with
`uv run --locked offline/scripts/extract_handbooks.py`. To regenerate
embeddings from the existing extraction, start Ollama with the configured
embedding model installed and run these commands from the project root.

```bash
uv run --locked -m offline.scripts.build_index
uv run --locked -m offline.scripts.build_index --publish
```

The build writes `offline/index/handbooks.sqlite3`. Publish validates and
copies it to `src/meridian_qa/index/handbooks.sqlite3`. Restart the API after
publishing because each worker caches the index. Batch evaluation uses the
same published index as the API. Saved exchanges stay in their own SQLite
database. Use `--output PATH` to build a candidate separately without replacing
either repository index.

### Embedding migration comparison

The same 14 retrieval cases, 17 evidence targets, 517 passage records, and
hybrid ranking settings were used for all three models. The benchmark checks
each prepared query’s top five before adjacent-passage expansion. A compound
case counts as complete when each of its parts retrieves its expected passage.
The benchmark bypasses intent classification and answer generation.

| Metric | Apple NLEmbedding | Ollama Nomic v1.5 | EmbeddingGemma 2 270M Q8 |
| --- | ---: | ---: | ---: |
| Expected evidence at rank one | 4/17 | 10/17 | 8/17 |
| Expected evidence in the top five | 10/17 | 14/17 | 14/17 |
| Cases with every target in the top five | 8/14 | 11/14 | 11/14 |
| Median warm retrieval time per case on the same Mac | 203.94 ms | 42.43 ms | 41.46 ms |

Both Ollama models returned four more top-five targets than Apple. EmbeddingGemma
found the hostel cancellation passage at rank five (Nomic ranked it eighth).
Nomic found the prepaid later-semester tuition passage at rank three
(EmbeddingGemma ranked it seventh). Both missed the top-five cutoff for the
ordinary grievance response timeline and the viva revaluation exception.

Each model ran sequentially with one warm-up and Ollama `llama3.2` preloaded.
The timings include the original Swift subprocess or the new Ollama requests.
The roughly 1 ms gap between the Ollama models is from one measured pass.

In a separate live answer and grading comparison with Ollama `llama3.2` for
both roles, Apple passed 26/26 and the first Nomic run passed 25/26.
Nomic’s reply to `MV-011` omitted how to request exam accommodations and
the exception for late or urgent requests. The final Nomic run passed 26/26
after linking the policy deadline, channel, and exception in the answer path.
This fix is outside the ranked retrieval benchmark. EmbeddingGemma also
passed 26/26 with the same policy fix and the same answer and judge model.

Nomic remains the published default. It matched EmbeddingGemma on top-five
coverage and the QA suite, and ranked two more targets first in this sample.

[Per-case results](evals/reports/embedding-migration.json) include model
identities and passage ranks. To rerun Nomic on a staged or published index:

```bash
uv run --locked -m evals.embedding_retrieval --index offline/index/handbooks.sqlite3
```

To reproduce the isolated EmbeddingGemma candidate without publishing it:

```bash
ollama pull embeddinggemma-2:270m-q8_0-text
EMBEDDING_MODEL=embeddinggemma-2:270m-q8_0-text \
  uv run --locked -m offline.scripts.build_index --output /tmp/handbooks-gemma.sqlite3
EMBEDDING_MODEL=embeddinggemma-2:270m-q8_0-text \
  uv run --locked -m evals.embedding_retrieval --index /tmp/handbooks-gemma.sqlite3
```

To reproduce Apple, copy the benchmark module into a checkout of the source
revision identified in the report and run it with that checkout’s original
published index and macOS Swift.

## Database schema and lookup design

The API reads the published handbook index at
`src/meridian_qa/index/handbooks.sqlite3`. The offline builder creates the
same schema at `offline/index/handbooks.sqlite3` before publication.

### Physical SQLite schema

```mermaid
erDiagram
    PASSAGES ||--|| KEYWORDS : "FTS5 rowid matches passage id"
    PASSAGES {
        INTEGER id PK
        TEXT file
        INTEGER page
        TEXT academic_year
        TEXT section
        TEXT subsection
        TEXT kind
        TEXT text
        BLOB vector
    }
    KEYWORDS {
        INTEGER rowid "Implicit FTS5 row identifier"
        TEXT text "Indexed from passages.text"
    }
    METADATA {
        TEXT key PK "Model identity, prefixes, dimension, or source checksum"
        TEXT value
    }
```

The FTS5 link uses `content='passages'` and `content_rowid='id'`. Each
passage has one logical FTS5 document after the offline rebuild through
SQLite’s external-content configuration. Document and query prefixes are
used only for vectors. Passage text and its PDF citation metadata are preserved.

| Table | Columns and purpose |
|---|---|
| `passages` | `id` is the integer primary key. `file`, `page`, `academic_year`, `section`, and `subsection` locate the evidence. `kind` distinguishes text from table rows. `text` stores the excerpt and heading context. `vector` stores the normalized embedding as a float32 BLOB. |
| `keywords` | FTS5 indexes passage `text`. Its `rowid` matches `passages.id`, with `passages` as the external content table. |
| `metadata` | `key` is the primary key and `value` stores the embedding provider, model tag, model digest, document and query prefixes, vector dimension, or extracted-source checksum. |

Saved API exchanges live in a separate SQLite database,
`src/meridian_qa/index/qa_exchanges.sqlite3`. Its `exchanges` table stores
the exchange ID as the primary key and the request, reply, citations, and
model metadata as JSON text in `data`.

```mermaid
erDiagram
    EXCHANGES {
        TEXT id PK "Exchange ID returned by the API"
        TEXT data "JSON payload with request and reply context"
    }
```

### Project, lead, and lab contact lookups

```mermaid
erDiagram
    LAB o|--o{ PROJECT : "referenced by lab ID"
    FACULTY o|--o{ PROJECT : "resolved by lead name"
    LAB ||--o| LAB_SUPPORT : "matched by source subsection"
    PROJECT {
        string project_id PK "Identifier in the project passage"
        string name
        string lab_id "Lab reference in the project passage"
        string lead_name "Lead named in the project passage"
    }
    LAB {
        string lab_id PK "Identifier in the lab passage"
        string name
    }
    FACULTY {
        string faculty_id PK "Identifier in the faculty profile"
        string name
    }
    LAB_SUPPORT {
        string contact_name "Optional named contact"
        string email "Optional published address"
        string desk_hours "Optional published hours"
    }
```

This logical model shows entities derived from `passages` at request time.
One lab can support multiple projects and one faculty member can lead multiple
projects. The lookup resolves at most one lab, one faculty profile, and one
public support record for each applicable relationship.

| Relationship | Matching rule and citation |
|---|---|
| Project → lab | Follow the explicit `LAB-*` ID. Cite the project and lab passages. If the lab entry is missing or ambiguous, report the verified ID as a partial result. |
| Project → lead | Match the source name to a unique faculty profile after removing the title and normalizing case and whitespace. Cite the project and profile. If the profile is missing or ambiguous, cite the lead name from the project alone and leave the profile unresolved. |
| Lab → public support | Match file, page, section, and subsection, and require a unique lab and support passage in that scope. Cite the lab and support passages. If the handbook publishes only a shared address, return that address. |

For example, `RES-ECE-01` names Dr. Ritika Rao as project lead and points
to `LAB-SEL`. The lab's public support passage names Nikhil Varma for
access and equipment support. These lookups use the existing SQLite schema
and index and require no rebuild.

### Project eligibility

```mermaid
erDiagram
    PROJECT ||--o{ ELIGIBILITY_ROUTE : "offers places through"
    ELIGIBILITY_ROUTE }o--o{ PROGRAMME : "accepts listed programmes"
    ELIGIBILITY_ROUTE {
        string degree
        string programme_codes "Explicit alternatives, empty for degree-wide routes"
        integer minimum_study_year "Optional lower bound"
    }
    PROJECT {
        string project_id PK
        string required_skills "All listed skills apply"
    }
    PROGRAMME {
        string programme_code PK
    }
```

The logical model is derived at request time from each current project and
its unique participation passage in the same file, page, section, and
subsection. Each published seat group becomes a separate candidate route.
The answer preserves the original rule text, including its place counts and
connectives, and cites that passage for the requirements. Completed projects
are outside this lookup.

The lookup scans the active listings for matching degrees, branch codes, and
minimum study years. It reports programme or year information still needed
and lists skills the student has yet to confirm. It reuses the project lead,
lab, and public support lookup for each result. Rules it cannot parse are
reported as unverified. The physical SQLite schema is unchanged and no
index rebuild is required.

### Relationship inventory across the handbooks

The relationships below are supported by published records or explicit
section references. Exact lookups answer requests with a resolved key.
Policy links supply complementary passages to the existing answer workflow
when the question needs interpretation. Both retain the original passage
citations.

| Handbook area | Relationships | Lookup behavior |
|---|---|---|
| Admissions and finance | Programme → admission offering, seats and focus, tuition. Degree → calendar, application, documents and acceptance. Award → eligibility, award amount and renewal. Residence and withdrawal → housing fees and refund rules. | Programme code and award ID select exact records. Application, housing and refund questions can collect linked policy passages. |
| Academic programmes | Programme → curriculum → semester → courses and credits. Examination rule → eligibility, scrutiny and revaluation; campus grievance guidance → examination procedure. | Programme code and semester select curriculum rows. Procedure questions receive the linked handbook sections. |
| Governance and student support | School → department → programme and head. Department → faculty and labs. Policy or issue → responsible office, contact and escalation process. Residence → allotment, support and fees. | Programme-to-department lookup uses the official programme list. Support and escalation questions receive relevant governance and campus passages. The exam accommodation deadline lookup cites the deadline and late-request exception from the campus guide and the office assignment from the governance handbook. |
| Campus life and transport | Society → lead, contact, activities and joining route. Shuttle route → stops, timetable and Transport Desk. Transport and accessibility requests → pass or accommodation procedure. | Published society and route IDs scope the directory lookup. Shared procedures contribute supporting evidence. |
| Research | Programme and study year → eligibility route. Project → status, lead and lab. Lab → public support. | Exact project IDs, source names, and active participation rules. A named completed project cites its status. |
| Careers | Programme → graduating cohort → outcome metrics. Degree → internship and placement eligibility. Accepted PPO → placement conduct and exception. | Programme plus graduating year selects the outcome row. Degree and policy references link careers procedures. |

### Programme and cohort keys

```mermaid
erDiagram
    DEPARTMENT ||--o{ PROGRAMME : "lists by programme code"
    PROGRAMME ||--o{ ADMISSION_OFFERING : "has cycle records"
    PROGRAMME ||--o{ TUITION_RECORD : "has edition rates"
    PROGRAMME ||--o{ SEMESTER_RECORD : "has curriculum rows"
    PROGRAMME ||--o{ PLACEMENT_OUTCOME : "has cohort outcomes"
    PROGRAMME {
        string programme_code PK
        string degree
    }
    ADMISSION_OFFERING {
        string programme_code FK
        string academic_year
        string seats_or_focus
    }
    TUITION_RECORD {
        string programme_code FK
        string academic_year
        string published_amounts
    }
    SEMESTER_RECORD {
        string programme_code FK
        int semester
        string courses_and_credits
    }
    PLACEMENT_OUTCOME {
        string programme_code PK
        int graduating_year PK
        int eligible_seekers
        int placed
        string published_rate
    }
    DEPARTMENT {
        string published_heading
    }
```

This logical view uses the catalogue's programme code as the shared key.
Placement comparisons retain the programme and graduating year together.
Tuition uses the academic edition, and curriculum uses the semester within
the indexed edition. Each resolved value cites its own row.

### Directory and policy links

```mermaid
erDiagram
    AWARD ||--o{ AWARD_RULE : "defines"
    SOCIETY ||--o{ SOCIETY_DETAIL : "publishes"
    SHUTTLE_ROUTE ||--o{ ROUTE_DETAIL : "publishes"
    POLICY_SECTION }o--o{ POLICY_SECTION : "linked by scoped question"
    AWARD {
        string award_code PK
    }
    SOCIETY {
        string society_code PK
    }
    SHUTTLE_ROUTE {
        string route_code PK
    }
    POLICY_SECTION {
        string handbook
        string section
    }
```

Award, society and route details are grouped by the ID in their subsection
heading. Shared policy evidence is selected by handbook and section, with
related sections interleaved to retain supporting evidence from both
handbooks. These diagrams describe logical lookup relationships over
`passages`, so they add no physical tables and require no rebuild.
