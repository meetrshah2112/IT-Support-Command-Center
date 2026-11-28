from fastapi import APIRouter
from app.core.database import connect
router = APIRouter()

@router.get('/dashboard')
def dashboard():
    with connect() as db:
        rows = db.execute('SELECT * FROM conversations ORDER BY id DESC LIMIT 100').fetchall()
        tickets = db.execute('SELECT * FROM tickets ORDER BY rowid DESC').fetchall()
        metrics = db.execute('''SELECT COUNT(*) total,
          SUM(CASE WHEN outcome='ANSWERED' THEN 1 ELSE 0 END) answered,
          SUM(CASE WHEN outcome IN ('TICKET_RAISED','DUPLICATE_LINKED') THEN 1 ELSE 0 END) tickets,
          SUM(CASE WHEN outcome='REFUSED' THEN 1 ELSE 0 END) refusals FROM conversations''').fetchone()
    return {'conversations':[dict(r) for r in rows], 'tickets':[dict(r) for r in tickets], 'metrics':dict(metrics)}
