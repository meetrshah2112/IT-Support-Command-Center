import json
from fastapi import APIRouter
from app.core.database import connect
from app.services.knowledge_base import load_articles
from app.services.l4_ops import l4_metrics
router = APIRouter()

@router.get('/dashboard')
def dashboard():
    with connect() as db:
        rows = db.execute('SELECT * FROM conversations ORDER BY id DESC LIMIT 100').fetchall()
        tickets = db.execute('SELECT * FROM tickets ORDER BY rowid DESC').fetchall()
        events = db.execute('SELECT * FROM security_events ORDER BY id DESC LIMIT 100').fetchall()
        outbox = db.execute('SELECT * FROM outbox ORDER BY id DESC LIMIT 100').fetchall()
        audits = db.execute('SELECT * FROM audit_log ORDER BY id DESC LIMIT 100').fetchall()
        metrics = db.execute('''SELECT COUNT(*) total,
          SUM(CASE WHEN outcome IN ('ANSWERED','PARTIAL') THEN 1 ELSE 0 END) answered,
          SUM(CASE WHEN outcome IN ('TICKET_RAISED','DUPLICATE_LINKED','TICKET_PENDING') THEN 1 ELSE 0 END) tickets,
          SUM(CASE WHEN outcome='REFUSED' THEN 1 ELSE 0 END) refusals,
          SUM(COALESCE(secrets_detected,0)) secrets_masked,
          SUM(COALESCE(injection_detected,0)) injection_attempts,
          SUM(CASE WHEN cache_status='HIT' THEN 1 ELSE 0 END) cache_hits FROM conversations''').fetchone()
    flagged = [{'id':a['id'],'title':a['title'],'quarantined_sentences':a['quarantined_sentences']} for a in load_articles() if a['flagged']]
    return {'conversations':[dict(r) for r in rows], 'tickets':[dict(r) for r in tickets],
            'metrics':dict(metrics), 'security_events':[dict(r) for r in events], 'flagged_articles':flagged, 'outbox':[dict(r) for r in outbox], 'audit_log':[dict(r) for r in audits], 'l4_metrics':l4_metrics()}

from pydantic import BaseModel, Field
from fastapi import HTTPException

class OverrideRequest(BaseModel):
    actor: str = Field(min_length=1, max_length=80)
    field: str
    value: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=10, max_length=1000)

@router.get('/audit')
def audit():
    with connect() as db:
        rows=db.execute('SELECT * FROM audit_log ORDER BY id DESC LIMIT 500').fetchall()
    return {'audit_log':[dict(r) for r in rows]}

@router.post('/conversations/{conversation_id}/override')
def override(conversation_id: int, req: OverrideRequest):
    allowed={'category','priority','outcome'}
    if req.field not in allowed:
        raise HTTPException(400, 'Only category, priority, or outcome can be overridden.')
    valid_values={
      'category':{'Network>VPN','Account>Password','Email>Outlook','Software>New request','Device>Performance','Hardware>Damage','Printing','Collaboration>Teams','Other'},
      'priority':{'Low','Medium','High','Critical'},
      'outcome':{'ANSWERED','TICKET_RAISED','REFUSED','PARTIAL','DUPLICATE_LINKED','TICKET_PENDING','RATE_LIMITED'}
    }
    if req.value not in valid_values[req.field]: raise HTTPException(400,'Invalid override value.')
    if len(req.reason.strip()) < 10: raise HTTPException(400,'A meaningful reason of at least 10 characters is mandatory.')
    with connect() as db:
        row=db.execute('SELECT * FROM conversations WHERE id=?',(conversation_id,)).fetchone()
        if not row: raise HTTPException(404,'Conversation not found.')
        old=row[req.field]
        cur=db.execute('INSERT INTO audit_log(actor,conversation_id,field,old_value,new_value,reason) VALUES(?,?,?,?,?,?)',
                       (req.actor.strip(),conversation_id,req.field,str(old or ''),req.value,req.reason.strip()))
        audit_id=cur.lastrowid
        db.execute('INSERT INTO conversation_overrides(conversation_id,field,value,audit_id) VALUES(?,?,?,?)',(conversation_id,req.field,req.value,audit_id))
    return {'status':'recorded','audit_id':audit_id,'conversation_id':conversation_id,'field':req.field,'original_value':old,'override_value':req.value,'note':'Original conversation decision is unchanged; override is stored separately.'}

@router.post('/outbox/retry')
def outbox_retry():
    from app.services.ticket_service import retry_outbox
    return {'completed_ticket_ids':retry_outbox()}
