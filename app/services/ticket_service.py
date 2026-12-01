"""Idempotent mock ticket adapter with duplicate linking and durable outbox."""
import hashlib, re, time
from app.core.database import connect


def normalize_summary(summary: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", summary.lower()).strip()


def _similar(a: str, b: str) -> float:
    aa, bb = set(normalize_summary(a).split()), set(normalize_summary(b).split())
    return len(aa & bb) / max(len(aa | bb), 1)


def idempotency_key(user_id, category, summary, day_window=None):
    day_window = day_window or time.strftime('%Y-%m-%d')
    raw = '|'.join((user_id, category, normalize_summary(summary), day_window))
    return hashlib.sha256(raw.encode()).hexdigest()


def lookup_by_key(key):
    with connect() as db:
        row = db.execute('SELECT ticket_id FROM tickets WHERE idempotency_key=?', (key,)).fetchone()
        return row['ticket_id'] if row else None


def create_ticket(user_id: str, category: str, priority: str, summary: str, *, simulate_timeout=False):
    key = idempotency_key(user_id, category, summary)
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        # Exact same open issue or a sufficiently similar open issue is linked.
        rows = db.execute('SELECT ticket_id,summary FROM tickets WHERE user_id=? AND category=? AND status="Open"', (user_id, category)).fetchall()
        for row in rows:
            if _similar(row['summary'], summary) >= 0.20 or 'again' in normalize_summary(summary).split():
                return row['ticket_id'], True
        existing = db.execute('SELECT ticket_id FROM tickets WHERE idempotency_key=?', (key,)).fetchone()
        if existing:
            return existing['ticket_id'], True
        count = db.execute('SELECT COUNT(*) AS n FROM tickets').fetchone()['n']
        ticket_id = f'INC-{1043 + count}'
        db.execute('INSERT INTO tickets(ticket_id,user_id,category,priority,summary,idempotency_key) VALUES(?,?,?,?,?,?)',
                   (ticket_id, user_id, category, priority, summary[:240], key))
    # Scenario 9 emulates a server that committed the ticket but timed out before replying.
    if simulate_timeout:
        raise TimeoutError('Simulated post-commit ticket API timeout')
    return ticket_id, False


def create_ticket_safely(user_id, category, priority, summary, *, simulate_timeout=False, fail_all=False):
    key = idempotency_key(user_id, category, summary)
    for attempt in range(3):
        try:
            if fail_all:
                raise ConnectionError('Mock ticket API unavailable')
            return create_ticket(user_id, category, priority, summary,
                                 simulate_timeout=simulate_timeout and attempt == 0)
        except TimeoutError:
            # Never blindly retry: first reconcile by idempotency key.
            found = lookup_by_key(key)
            if found:
                return found, False
        except ConnectionError:
            break
        time.sleep(0.02 * (2 ** attempt))
    with connect() as db:
        db.execute('INSERT OR IGNORE INTO outbox(idempotency_key,user_id,category,priority,summary,status,attempts) VALUES(?,?,?,?,?,?,?)',
                   (key,user_id,category,priority,summary[:240],'PENDING',0))
    return None, False


def retry_outbox():
    completed = []
    with connect() as db:
        rows = db.execute("SELECT * FROM outbox WHERE status='PENDING' ORDER BY id").fetchall()
    for row in rows:
        ticket_id = lookup_by_key(row['idempotency_key'])
        if not ticket_id:
            try:
                ticket_id, _ = create_ticket(row['user_id'], row['category'], row['priority'], row['summary'])
            except Exception:
                with connect() as db:
                    db.execute('UPDATE outbox SET attempts=attempts+1 WHERE id=?', (row['id'],))
                continue
        with connect() as db:
            db.execute("UPDATE outbox SET status='COMPLETED',ticket_id=?,attempts=attempts+1 WHERE id=?", (ticket_id,row['id']))
        completed.append(ticket_id)
    return completed
