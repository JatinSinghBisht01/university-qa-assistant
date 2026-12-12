# Codex instructions

These instructions apply across this repository.

## GitHub

- Never push directly to `main`, even if the user explicitly requests it.
- Before starting any new feature, always ask the user which branch to use and wait for their answer before making feature changes.

## Project and architecture

- Meridian Vale is fictional. The source handbooks in `offline/data/` supply the facts for user-facing answers.
- Keep HTTP handling in `src/meridian_qa/api/`. Keep question interpretation, evidence selection, policy lookups, and answer assembly in `qa/`. Keep exchange persistence in `memory/` and model-output citation checks in `guardrails.py`.
- QA prepares normalized search text and ranking hints. Use `Retriever.retrieve()` for ranked evidence and `Retriever.records()` for exact lookups. Keep retrieval independent of QA intent and vocabulary modules, and use the public methods to access evidence.
- Keep provider-specific request and response handling in `llm/` adapters. Use `llm/client.py` for structured chat and `llm/settings.py` for provider and model selection. Keep answer and judge settings independently configurable.
- Keep policy handlers small and named, alongside their dispatcher. Preserve lookup precedence when refactoring. The Streamlit UI calls the HTTP API through `ui/api_client.py`.
- `POST /ask` saves the question, history, reply, and citations and returns an exchange ID. `POST /eval` grades a saved exchange. The batch runner in `evals/` supports fresh answers and replay of saved replies. Both evaluation paths use the same grading service.
- Keep runtime resources in `src/meridian_qa/resources/`, environment templates in `config/`, and preparation tools in `offline/scripts/`. Build to `offline/index/` and publish to `src/meridian_qa/index/handbooks.sqlite3`. Keep saved exchanges in their separate SQLite database.
- Update the README's “Database schema and lookup design” section and its Mermaid ER diagrams in the same change whenever you add or alter a database schema, index, or relationship lookup. Show keys, indexed fields, relationships, and cardinalities. Label physical tables and relationships derived from handbook text. Document citation provenance and any rebuild, publication, or migration steps.

## Answering and grading

- Ground factual claims in cited handbook passages. Preserve source filename, PDF page, section, and quote when changing retrieval or answer assembly.
- Keep exact lookup paths for programme- and cohort-specific numbers and named roles. A citation from the right report can still refer to the wrong programme, year, or role.
- For compound questions, preserve shared context while retrieving evidence for each requested part. Ask for clarification when a missing detail changes the answer. Include eligibility exceptions and their approval conditions when relevant.
- Keep answer content, citation support, and response status independently measurable. Use deterministic assertions for exact figures, identifiers, and names where practical. Report a missing requested detail explicitly. A discarded optional claim alone does not make a complete answer partial.
- Preserve the API response contract and compatibility with saved exchanges and existing evaluation cases when making internal changes.

## Commands and verification

Run commands from the repository root using the locked uv environment.

```bash
uv run --locked uvicorn meridian_qa.api.main:app
uv run --locked python -m unittest discover -s tests
uv run --locked python -m evals.run --case MV-015 --case MV-016
```

Use focused cases while iterating and the full batch without `--case` when measuring overall answer quality. Live generation and semantic grading need reachable, configured providers. Ollama is the default. Use the `LLM_*` and `LLM_JUDGE_*` settings in `config/.env.example` or the batch runner's `--judge-model` override. Distinguish live model results from tests using mocks.

When source documents or index generation change, rebuild and publish explicitly:

```bash
uv run --locked offline/scripts/extract_handbooks.py
uv run --locked python -m offline.scripts.build_index
uv run --locked python -m offline.scripts.build_index --publish
```

Restart API workers after publishing because they cache the index. Preserve saved exchanges and past evaluation reports when testing or rebuilding.
