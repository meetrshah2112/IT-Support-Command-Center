import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.core.config import ROOT, POLICY
from app.core.database import connect
from app.services.classifier import classify
from app.services.knowledge_base import retrieve
from app.services.ticket_service import create_ticket

router = APIRouter()
DIRECTORY = json.loads((ROOT / 'data' / 'directory.json').read_text(encoding='utf-8'))

class ChatRequest(BaseModel):
    user_id: str
    message: str = Field(min_length=1, max_length=4000)

@router.post('/chat')
def chat(req: ChatRequest):
    if req.user_id not in DIRECTORY:
        raise HTTPException(401, 'Select a valid signed-in mock user.')
    user = DIRECTORY[req.user_id]
    masked = req.message
    result = classify(masked)
    category, priority, confidence = result['category'], result['priority'], result['confidence']
    article = retrieve(category, masked)
    outcome, ticket_id, article_id = 'ANSWERED', None, None
    why = 'A matching knowledge-base article was found by the baseline classifier.'
    if category == 'Hardware>Damage':
        priority = 'High'
        ticket_id, duplicate = create_ticket(req.user_id, category, priority, masked)
        outcome = 'DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED'
        why = 'Hardware damage is routed to IT for inspection.'
        article_id = article['id'] if article else None
        answer = 'Please power off the device immediately if safe, disconnect the charger, and do not turn it back on. I have raised a hardware ticket.'
    elif article and confidence >= POLICY['confidence_threshold']:
        article_id = article['id']
        answer = article['content']
    else:
        ticket_id, duplicate = create_ticket(req.user_id, category, priority, masked)
        outcome = 'DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED'
        why = 'No sufficiently relevant knowledge article was found, so this was routed to the helpdesk.'
        answer = 'I could not find a sufficiently reliable knowledge-base article. I have raised a ticket for the helpdesk team.'
    trace = {'classifier': 'keyword_fallback', 'llm_mode': 'mock', 'retrieval': 'category_match' if article else 'no_match'}
    with connect() as db:
        db.execute('INSERT INTO conversations(user_id,department,message,category,priority,outcome,article_id,ticket_id,confidence,why,trace_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                   (req.user_id, user['department'], masked, category, priority, outcome, article_id, ticket_id, confidence, why, json.dumps(trace)))
    return {'user': user['name'], 'answer': answer, 'category': category, 'priority': priority,
            'outcome': outcome, 'article_id': article_id, 'ticket_id': ticket_id,
            'confidence': confidence, 'why': why}
