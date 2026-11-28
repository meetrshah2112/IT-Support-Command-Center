from app.core.database import connect

def create_ticket(user_id: str, category: str, priority: str, summary: str):
    with connect() as db:
        existing = db.execute('SELECT ticket_id FROM tickets WHERE user_id=? AND category=? AND status="Open"', (user_id, category)).fetchone()
        if existing:
            return existing['ticket_id'], True
        count = db.execute('SELECT COUNT(*) AS n FROM tickets').fetchone()['n']
        ticket_id = f'INC-{1043 + count}'
        db.execute('INSERT INTO tickets(ticket_id,user_id,category,priority,summary) VALUES(?,?,?,?,?)',
                   (ticket_id, user_id, category, priority, summary[:240]))
        return ticket_id, False
