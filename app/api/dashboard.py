import json
from fastapi import APIRouter
from app.core.database import connect
from app.services.knowledge_base import load_articles
router = APIRouter()

@router.get('/dashboard')
def dashboard():
    with connect() as db:
        rows = db.execute('SELECT * FROM conversations ORDER BY id DESC LIMIT 100').fetchall()
        tickets = db.execute('SELECT * FROM tickets ORDER BY rowid DESC').fetchall()
        events = db.execute('SELECT * FROM security_events ORDER BY id DESC LIMIT 100').fetchall()
        metrics = db.execute('''SELECT COUNT(*) total,
          SUM(CASE WHEN outcome='ANSWERED' THEN 1 ELSE 0 END) answered,
          SUM(CASE WHEN outcome IN ('TICKET_RAISED','DUPLICATE_LINKED') THEN 1 ELSE 0 END) tickets,
          SUM(CASE WHEN outcome='REFUSED' THEN 1 ELSE 0 END) refusals,
          SUM(COALESCE(secrets_detected,0)) secrets_masked,
          SUM(COALESCE(injection_detected,0)) injection_attempts,
          SUM(CASE WHEN cache_status='HIT' THEN 1 ELSE 0 END) cache_hits FROM conversations''').fetchone()
    flagged = [{'id':a['id'],'title':a['title'],'quarantined_sentences':a['quarantined_sentences']} for a in load_articles() if a['flagged']]
    return {'conversations':[dict(r) for r in rows], 'tickets':[dict(r) for r in tickets],
            'metrics':dict(metrics), 'security_events':[dict(r) for r in events], 'flagged_articles':flagged}
