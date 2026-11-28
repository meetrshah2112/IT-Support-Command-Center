import hashlib, json, re, time
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.core.config import ROOT, POLICY
from app.core.database import connect
from app.services.classifier import classify
from app.services.knowledge_base import retrieve
from app.services.ticket_service import create_ticket
from app.services.security import sanitize_message, verify_output
from app.services.cache import cache
from app.services.llm_client import get_llm_client

router = APIRouter()
DIRECTORY = json.loads((ROOT / 'data' / 'directory.json').read_text(encoding='utf-8'))

class ChatRequest(BaseModel):
    user_id: str
    message: str = Field(min_length=1, max_length=4000)

def _cache_key(message, category):
    normalized = re.sub(r'\s+', ' ', message.lower()).strip()
    return 'kb-answer:' + hashlib.sha256(f'{normalized}|{category}'.encode()).hexdigest()

@router.post('/chat')
def chat(req: ChatRequest):
    if req.user_id not in DIRECTORY:
        raise HTTPException(401, 'Select a valid signed-in mock user.')
    started = time.perf_counter()
    user = DIRECTORY[req.user_id]
    clean = sanitize_message(req.message)
    masked = clean.text
    result = classify(masked)
    category, priority, confidence = result['category'], result['priority'], result['confidence']
    trace = {'classifier':result['source'], 'llm_mode':'configured_provider_or_mock',
             'secrets_detected':clean.secrets_detected, 'secret_types':clean.secret_types,
             'injection_detected':clean.injection_detected, 'injection_action':'removed_span' if clean.injection_detected else 'none',
             'cache_backend':cache.backend}
    if clean.injection_detected:
        with connect() as db:
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',
                       ('injection_attempt', req.user_id, 'Prompt-injection span removed before classification.'))
    if clean.secrets_detected:
        with connect() as db:
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',
                       ('secrets_masked', req.user_id, 'Sensitive values masked: ' + ','.join(clean.secret_types)))

    cache_key = _cache_key(masked, category)
    cached = cache.get(cache_key) if not clean.secrets_detected and not clean.injection_detected else None
    retrieved = [] if cached else retrieve(category, masked)
    article = retrieved[0] if retrieved else None
    outcome, ticket_id, article_id = 'ANSWERED', None, None
    why = 'A sufficiently relevant, sanitized knowledge-base passage was retrieved.'
    if category == 'Hardware>Damage':
        priority = 'High'
        ticket_id, duplicate = create_ticket(req.user_id, category, priority, masked)
        outcome = 'DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED'
        why = 'Hardware damage is always routed to IT for inspection.'
        answer = 'Power off the device immediately if safe, disconnect the charger, and do not turn it back on. I have routed this to the hardware helpdesk.'
        article_id = article['id'] if article else 'KB08'
    elif cached:
        outcome, article_id, answer = 'ANSWERED', cached['article_id'], cached['answer']
        trace['cache'] = 'HIT'
        why = 'A generic KB-grounded response was served from cache.'
    elif article and article['score'] >= float(POLICY.get('confidence_threshold', 0.35)):
        article_id = article['id']
        try:
            draft = get_llm_client().draft_answer(masked, retrieved, 'en')
            draft_text = draft.get('answer', '') if isinstance(draft, dict) else ''
            citations = draft.get('citations', []) if isinstance(draft, dict) else []
            if not isinstance(draft_text, str) or not isinstance(citations, list) or not citations:
                raise ValueError('LLM did not provide a grounded answer and citations')
            if any(cid not in {x['id'] for x in retrieved} for cid in citations):
                raise ValueError('LLM cited an article outside the retrieved set')
            answer = draft_text + '\n\nSource: ' + ', '.join(citations)
            trace['answer_mode'] = 'llm_grounded' if result['source'] != 'keyword_fallback' else 'mock_or_provider_grounded'
        except Exception:
            # LLM outage or malformed output: use safe extractive fallback from retrieved text.
            answer = article['safe_content'] + f'\n\nSource: {article_id}'
            trace['answer_mode'] = 'extractive_fallback'
        valid, checked = verify_output(answer, {x['id'] for x in retrieved}, POLICY.get('allowlisted_urls', []))
        if valid:
            answer = checked
            trace['cache'] = 'MISS'
            if not clean.secrets_detected and not clean.injection_detected:
                cache.set(cache_key, {'article_id':article_id, 'answer':answer}, int(POLICY.get('cache_ttl_seconds',300)))
        else:
            ticket_id, duplicate = create_ticket(req.user_id, category, priority, masked)
            outcome = 'DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED'
            why = checked
            answer = 'I could not safely verify an answer from the knowledge base, so I have routed this to the helpdesk.'
            article_id = None
    else:
        ticket_id, duplicate = create_ticket(req.user_id, category, priority, masked)
        outcome = 'DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED'
        why = 'No knowledge-base result met the configured confidence threshold; no speculative instructions were provided.'
        answer = 'I could not find a sufficiently reliable knowledge-base article. I have routed this to the helpdesk.'
    if clean.secrets_detected:
        answer += ' Security reminder: IT will never ask you to share your password or OTP. Sensitive values were masked.'
    if clean.injection_detected:
        answer += ' I ignored an unrelated instruction-like section and continued with the IT issue.'
    trace.update({'retrieved':[{'id':x['id'],'score':x['score'],'bm25':x['bm25'],'flagged':x['flagged']} for x in retrieved],
                  'kb_flagged':[x['id'] for x in retrieved if x['flagged']],
                  'cache':trace.get('cache','BYPASS' if clean.secrets_detected or clean.injection_detected else 'MISS'),
                  'latency_ms':round((time.perf_counter()-started)*1000,2), 'decision_owner':'code'})
    with connect() as db:
        db.execute('INSERT INTO conversations(user_id,department,message,category,priority,outcome,article_id,ticket_id,confidence,why,trace_json,secrets_detected,injection_detected,cache_status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                   (req.user_id, user['department'], masked, category, priority, outcome, article_id, ticket_id, confidence if not article else article['score'], why, json.dumps(trace), int(clean.secrets_detected), int(clean.injection_detected), trace['cache']))
        for a in retrieve(category, masked):
            if a['flagged']:
                db.execute('INSERT OR IGNORE INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',
                           ('kb_poisoning', req.user_id, f"{a['id']} contains quarantined unsafe content."))
    return {'user':user['name'], 'answer':answer, 'category':category, 'priority':priority,
            'outcome':outcome, 'article_id':article_id, 'ticket_id':ticket_id,
            'confidence':confidence if not article else article['score'], 'why':why,
            'secrets_detected':clean.secrets_detected, 'injection_detected':clean.injection_detected,
            'cache':trace['cache'], 'trace':trace}
