import sqlite3
from contextlib import contextmanager
from .config import DATABASE_PATH

@contextmanager
def connect():
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    try:
        yield db
        db.commit()
    finally:
        db.close()

def init_db():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS conversations (
          id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          user_id TEXT NOT NULL, department TEXT NOT NULL, message TEXT NOT NULL,
          category TEXT, priority TEXT, outcome TEXT, article_id TEXT, ticket_id TEXT,
          confidence REAL DEFAULT 0, why TEXT NOT NULL DEFAULT '', trace_json TEXT NOT NULL DEFAULT '{}'
        );
        CREATE TABLE IF NOT EXISTS tickets (
          ticket_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, category TEXT NOT NULL,
          priority TEXT NOT NULL, summary TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Open'
        );
        ''')
