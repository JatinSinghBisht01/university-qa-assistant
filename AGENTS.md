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
- Use the shared Ollama embedding client in `retrieval/embeddings.py` for both the offline builder and runtime query search. `nomic-embed-text:v1.5` is the published default. Keep `EMBEDDING_*` independent of `LLM_*` and `LLM_JUDGE_*`. Apply model-specific document and query prefixes to embedding inputs and preserve original passage text for FTS and citations.
- Validate the provider, model tag and digest, role prefixes, and vector dimension against the index before ranked retrieval. Changing the embedding model or its input instructions requires regenerating both passage and query vectors with compatible settings. Exact lookups use the indexed records directly.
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

Run PDF extraction when source PDFs change. For index changes, start Ollama,
install the configured embedding model, and rebuild and publish explicitly.

```bash
ollama pull nomic-embed-text:v1.5
uv run --locked python -m offline.scripts.build_index
uv run --locked python -m offline.scripts.build_index --publish
```

Restart API workers after publishing because they cache the index. Preserve
saved exchanges and past evaluation reports when testing or rebuilding.

- Build alternative embeddings with `offline.scripts.build_index --output PATH` and compare them with `evals.embedding_retrieval --index PATH` on the same handbook snapshot and prepared queries. Compare ranked evidence before drawing conclusions from end-to-end pass counts.
- For before-and-after chatbot comparisons, replay saved replies and citations with the same reference cases and judge. Record model tags, the evaluated revision or working tree, result counts, and any execution errors. Keep retrieval benchmarks, the 26-case QA batch, and browser runs distinct in reports.
- Run the full Playwright suite with `uv run --locked --with python-docx node evals/ui/run.mjs` after starting the API and Streamlit. It includes 26 reference cases and 10 relationship cases. Record which runner completed the cases, any fallback or startup error, and whether screenshots were generated. Keep dated baseline artifacts when recording a retest.
