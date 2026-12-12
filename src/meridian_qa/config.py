"""Paths shared by the API and project tools."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX_DIR = Path(__file__).resolve().parent / "index"
INDEX = INDEX_DIR / "handbooks.sqlite3"
EXCHANGES = INDEX_DIR / "qa_exchanges.sqlite3"
RESOURCES = Path(__file__).resolve().parent / "resources"
CASES = ROOT / "evals" / "qa_cases.json"
EMBEDDING_HELPER = RESOURCES / "embed.swift"
