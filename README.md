# university-qa-assistant

An extensible AI-powered question-answering assistant for university knowledge bases. It helps students and parents find information about admissions, academic programmes, campus life, and student support.

## Project overview

This project demonstrates a local retrieval-augmented generation (RAG) workflow for university handbooks. It extracts text and tables from PDF documents, builds a hybrid SQLite index with keyword and semantic search, and uses a configurable chat provider to answer questions with supporting source passages.

The system includes PDF extraction, hybrid retrieval, vocabulary normalization, structured answer generation, evaluation cases, and a web API.

## Example documents

The PDF documents in this repository describe **Meridian Vale**, a hypothetical and fictional university. They were created using ChatGPT for demonstration purposes and do not represent any real institution or person.

## Ask and evaluate

Run the application from the project root:

```bash
uv run --locked uvicorn meridian_qa.api.main:app
```

Send questions and optional conversation history to `POST /ask`. It saves the
original question, history, reply and citations in `src/meridian_qa/index/qa_exchanges.sqlite3` and
returns an `exchange_id`.

```bash
curl -s http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  -d '{"question":"What percentage of B.Tech ECE placement seekers were placed in 2027?"}'
curl -s http://127.0.0.1:8000/eval -H 'Content-Type: application/json' \
  -d '{"exchange_id":"REPLACE_WITH_RETURNED_ID"}'
```

Evaluation grades the saved reply using the matching question and history from
`evals/qa_cases.json`. For an ad hoc question, include `expected_answer`
and optionally `type` in the evaluation request. The configured judge provider grades the reply. Set `LLM_JUDGE_MODEL` to choose the judge model.

For a batch run that generates fresh answers, use
`uv run --locked -m evals.run`.

To test a grading change against answers from an existing report, replay the
saved replies with the current reference cases:

```bash
uv run --locked -m evals.run --from-report evals/reports/REPORT.json
```

Replay grades each saved answer and its original citations without generating
a new answer. Cases with no saved answer or changed question history are
reported as replay errors.


## Project layout

The tree shows the main source files and data locations. Package markers and individual tests are omitted.

```text
src/meridian_qa/
  api/                  ASGI entry point and HTTP routes
  qa/                   Intent, evidence selection, and answer and grading workflows
  llm/                  Structured chat client and provider adapters
  retrieval/            SQLite handbook records and hybrid ranking
  memory/               Exchange handling and SQLite storage
  guardrails.py         Citation validation and answer coverage
  config.py             Repository and runtime paths
  resources/            Swift embedding helper and vocabulary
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
  reports/              Evaluation results
config/
  .env.example          Example API, answer model, and judge settings
```

Run regression tests with `uv run --locked python -m unittest discover -s tests`.

## Project mind map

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

## System architecture

```mermaid
flowchart TD
    UI["Streamlit UI"]
    API["Starlette API"]
    QA["QA workflow"]
    RET["Handbook retrieval"]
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
    PDF --> BUILD
    BUILD -->|Explicit publish| IDX
    JUDGE -->|Semantic grading when needed| LLM
    LLM --> PROVIDER
    EVAL -->|Generate fresh replies| QA
    EVAL -->|Grade fresh or saved replies| JUDGE
```

QA owns question interpretation, vocabulary normalization, and ranking hints. Retrieval accepts prepared queries and exposes public methods for ranked evidence and exact records. The chat client selects an adapter independently for answering and judging. The handbook index and the exchange database have separate lifecycles.

## Request flow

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

## Chat providers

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

## Streamlit UI

Start the API first, then run this in another terminal from the project root:

```bash
uv run --locked --with streamlit streamlit run ui/streamlit_app.py
```

Streamlit is installed on demand. The UI calls the HTTP API and shows replies,
citations, and saved-reply grading. Set `MERIDIAN_QA_API_URL` for an API address
other than `http://127.0.0.1:8000`. See `config/.env.example` for the model and API
environment settings.

The welcome screen uses the browser’s timezone for its greeting and offers
clickable sample questions. A greeting on its own gets a short guide to the
assistant’s topics. A greeting followed by a question continues through QA.

`GET /coverage` reads the published index for handbook editions, the latest
explicitly dated guide snapshot, and the placement reporting cutoff. The UI
displays those dates with separate labels because policies and reports can
have different effective dates.

## Build and publish the index

From the project root:

```bash
uv run --locked offline/scripts/extract_handbooks.py
uv run --locked -m offline.scripts.build_index
uv run --locked -m offline.scripts.build_index --publish
```

The build writes `offline/index/handbooks.sqlite3`. Publish validates and
copies it to `src/meridian_qa/index/handbooks.sqlite3`. Restart the API after publishing
because each worker caches the index. Batch evaluation uses the same published
index as the API. Publishing only replaces the handbook index.
