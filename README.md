# university-qa-assistant

An extensible AI-powered question-answering assistant for university knowledge bases. It helps students and parents find information about admissions, academic programmes, campus life, and student support.

## Project overview

This project demonstrates a local retrieval-augmented generation (RAG) workflow for university handbooks. It extracts text and tables from PDF documents, builds a hybrid SQLite index with keyword and semantic search, and uses a local Ollama model to answer questions with supporting source passages.

The system includes PDF extraction, hybrid retrieval, vocabulary normalization, structured answer generation, evaluation cases, and a web API.

## Example documents

The PDF documents in this repository describe **Meridian Vale**, a hypothetical and fictional university. They were created using ChatGPT for demonstration purposes and do not represent any real institution or person.

## Ask and evaluate

Run the application from the project root:

```bash
uv run --locked uvicorn app.main:app
```

Send questions and optional conversation history to `POST /ask`. It saves the
original question, history, reply and citations in `app/index/qa_exchanges.sqlite3` and
returns an `exchange_id`.

```bash
curl -s http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  -d '{"question":"What percentage of B.Tech ECE placement seekers were placed in 2027?"}'
curl -s http://127.0.0.1:8000/eval -H 'Content-Type: application/json' \
  -d '{"exchange_id":"REPLACE_WITH_RETURNED_ID"}'
```

Evaluation grades the saved reply using the matching question and history from
`app/resources/qa_cases.json`. For an ad hoc question, include `expected_answer`
and optionally `type` in the evaluation request. Ollama supplies the judge.
Set `OLLAMA_JUDGE_MODEL` to choose a separate installed model.

For a batch run that generates fresh answers, use
`uv run --locked -m offline.scripts.evaluate`.

To test a grading change against answers from an existing report, replay the
saved replies with the current reference cases:

```bash
uv run --locked -m offline.scripts.evaluate --from-report offline/evaluation/reports/REPORT.json
```

Replay grades each saved answer and its original citations without generating
a new answer. Cases with no saved answer or changed question history are
reported as replay errors.


## Backend layout

| Location | Responsibility |
|---|---|
| `app/` | API entry point, controllers, models, services, and JSON views |
| `app/resources/` | Embedding helper, vocabulary, and evaluation reference cases |
| `app/index/` | Published handbook index and saved API exchanges |
| `offline/data/` | Source handbooks |
| `offline/extracted/` | Extracted PDF pages |
| `offline/index/` | Index built and checked before publication |
| `offline/scripts/` | Extraction, index build and publication, and batch evaluation |
| `offline/evaluation/` | Regression tests and batch reports |

## Build and publish the index

From the project root:

```bash
uv run --locked offline/scripts/extract_handbooks.py
uv run --locked -m offline.scripts.build_index
uv run --locked -m offline.scripts.build_index --publish
```

The build writes `offline/index/handbooks.sqlite3`. Publish validates and
copies it to `app/index/handbooks.sqlite3`. Restart the API after publishing
because each worker caches the index. Batch evaluation uses the same published
index as the API. Publishing only replaces the handbook index.
