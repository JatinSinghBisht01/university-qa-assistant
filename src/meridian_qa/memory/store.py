"""SQLite persistence for saved chatbot exchanges."""
from contextlib import closing
import json
import sqlite3

from meridian_qa.config import EXCHANGES


def save_exchange(exchange):
    EXCHANGES.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(EXCHANGES)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS exchanges (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
        db.execute("INSERT INTO exchanges VALUES (?, ?)", (exchange["id"], json.dumps(exchange)))


def load_exchange(exchange_id):
    if not EXCHANGES.exists():
        return None
    with closing(sqlite3.connect(EXCHANGES)) as db:
        table = db.execute("SELECT 1 FROM sqlite_master WHERE name = 'exchanges'").fetchone()
        row = db.execute("SELECT data FROM exchanges WHERE id = ?", (exchange_id,)).fetchone() if table else None
    return json.loads(row[0]) if row else None
