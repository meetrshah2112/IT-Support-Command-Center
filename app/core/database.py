import json, sqlite3
from contextlib import contextmanager
from .config import DATABASE_PATH, ROOT

@contextmanager
def connect():
    db = sqlite3.connect(DATABASE_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    try:
        yield db
        db.commit()
    finally:
        db.close()


def init_db():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS usage_counters (
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL,
          tokens INTEGER NOT NULL DEFAULT 0, estimated_cost REAL NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS conversations (
          id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          user_id TEXT NOT NULL, department TEXT NOT NULL, message TEXT NOT NULL,
          category TEXT, priority TEXT, outcome TEXT, article_id TEXT, ticket_id TEXT,
          confidence REAL DEFAULT 0, why TEXT NOT NULL DEFAULT '', trace_json TEXT NOT NULL DEFAULT '{}',
          secrets_detected INTEGER NOT NULL DEFAULT 0, injection_detected INTEGER NOT NULL DEFAULT 0,
          cache_status TEXT NOT NULL DEFAULT 'MISS', reason_code TEXT NOT NULL DEFAULT 'UNSPECIFIED'
        );
        CREATE TABLE IF NOT EXISTS tickets (
          ticket_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, category TEXT NOT NULL,
          priority TEXT NOT NULL, summary TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Open',
          idempotency_key TEXT
        );
        CREATE TABLE IF NOT EXISTS security_events (
          id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          event_type TEXT NOT NULL, user_id TEXT, detail TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS outbox (
          id INTEGER PRIMARY KEY AUTOINCREMENT, idempotency_key TEXT NOT NULL UNIQUE,
          user_id TEXT NOT NULL, category TEXT NOT NULL, priority TEXT NOT NULL,
          summary TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'PENDING', ticket_id TEXT,
          attempts INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS audit_log (
          id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          actor TEXT NOT NULL, conversation_id INTEGER, field TEXT NOT NULL,
          old_value TEXT, new_value TEXT NOT NULL, reason TEXT NOT NULL
        );
        CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
        BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
        CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
        BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
        CREATE TABLE IF NOT EXISTS conversation_overrides (
          id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER NOT NULL,
          field TEXT NOT NULL, value TEXT NOT NULL, audit_id INTEGER NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        ''')
        existing = {r['name'] for r in db.execute('PRAGMA table_info(conversations)').fetchall()}
        for name, definition in [('secrets_detected','INTEGER NOT NULL DEFAULT 0'),('injection_detected','INTEGER NOT NULL DEFAULT 0'),('cache_status',"TEXT NOT NULL DEFAULT 'MISS'"),('reason_code',"TEXT NOT NULL DEFAULT 'UNSPECIFIED'"),('latency_ms','REAL NOT NULL DEFAULT 0'),('estimated_tokens','INTEGER NOT NULL DEFAULT 0'),('estimated_cost','REAL NOT NULL DEFAULT 0'),('sentiment',"TEXT NOT NULL DEFAULT 'neutral'")]:
            if name not in existing:
                db.execute(f'ALTER TABLE conversations ADD COLUMN {name} {definition}')
        ticket_columns = {r['name'] for r in db.execute('PRAGMA table_info(tickets)').fetchall()}
        if 'idempotency_key' not in ticket_columns:
            db.execute('ALTER TABLE tickets ADD COLUMN idempotency_key TEXT')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_tickets_idempotency_key ON tickets(idempotency_key) WHERE idempotency_key IS NOT NULL')
        # Seed the assessment's pre-existing Rahul Outlook incident exactly once.
        seed = json.loads((ROOT / 'data' / 'tickets.json').read_text(encoding='utf-8'))
        for ticket in seed:
            db.execute('INSERT OR IGNORE INTO tickets(ticket_id,user_id,category,priority,summary,status) VALUES(?,?,?,?,?,?)',
                       (ticket['ticket_id'],ticket['user_id'],ticket['category'],ticket['priority'],ticket['summary'],ticket.get('status','Open')))
