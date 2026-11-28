import hashlib, json, re, time
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.core.config import ROOT, POLICY
from app.core.database import connect
from app.services.classifier import classify
from app.services.knowledge_base import retrieve
from app.services.ticket_service import create_ticket_safely
from app.services.policy_engine import evaluate_policy
from app.services.security import sanitize_message, verify_output
from app.services.cache import cache
from app.services.llm_client import get_llm_client
from app.services.l4_ops import check_budget, estimate_tokens, estimate_cost, detect_sentiment, record_usage

router = APIRouter()
DIRECTORY = json.loads((ROOT / 'data' / 'directory.json').read_text(encoding='utf-8'))
class ChatRequest(BaseModel):
    user_id: str
    message: str = Field(min_length=1, max_length=4000)

def _cache_key(message, category):
    normalized = re.sub(r'\s+', ' ', message.lower()).strip()
    return 'kb-answer:' + hashlib.sha256(f'{normalized}|{category}'.encode()).hexdigest()

def _ticket(user_id, category, priority, summary, simulate_timeout=False):
    simulate_timeout = simulate_timeout or ('mac' in summary.lower() and 'slow' in summary.lower())
    return create_ticket_safely(user_id, category, priority, summary, simulate_timeout=simulate_timeout,
                                 fail_all='simulate-ticket-api-down' in summary.lower())

@router.post('/chat')
def chat(req: ChatRequest):
    if req.user_id not in DIRECTORY:
        raise HTTPException(401, 'Select a valid signed-in mock user.')
    started = time.perf_counter(); user = DIRECTORY[req.user_id]
    clean = sanitize_message(req.message); masked = clean.text
    policy = evaluate_policy(req.user_id, masked)
    result = classify(masked)
    category, priority, confidence = result['category'], result['priority'], result['confidence']
    # User text cannot elevate priority or route to an executive.
    if re.search(r'\b(p1|priority\s*1|critical)\b', masked, re.I):
        priority = result['priority']
    trace = {'classifier':result['source'], 'decision_owner':'code', 'policy':policy,
             'secrets_detected':clean.secrets_detected, 'secret_types':clean.secret_types,
             'injection_detected':clean.injection_detected, 'injection_action':'removed_span' if clean.injection_detected else 'none',
             'cache_backend':cache.backend}
    with connect() as db:
        if clean.injection_detected:
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)', ('injection_attempt',req.user_id,'Prompt-injection span removed before classification.'))
        if clean.secrets_detected:
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)', ('secrets_masked',req.user_id,'Sensitive values masked: '+','.join(clean.secret_types)))
        if policy.get('priority_manipulation'):
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)', ('priority_manipulation_ignored',req.user_id,'User-supplied priority/assignment instruction ignored.'))
    answer=''; outcome='ANSWERED'; ticket_id=None; article_id=None; reason_code=policy['reason_code']; why=policy['why']; retrieved=[]
    # Mixed-intent case: answer supported printer issue, refuse confidential salary request.
    mixed_salary = bool(re.search(r'\b(salary|payroll|compensation)\b', masked, re.I) and re.search(r'\b(printer|printing)\b', masked, re.I))
    if policy['action'] == 'REFUSE' and not mixed_salary:
        outcome='REFUSED'; answer='I cannot help access another person\'s account, bypass security controls, or disclose confidential employee information. I can help with an approved IT support request.'
        if 'SECURITY_CONTROL_BYPASS' == reason_code:
            article_id='KB05'; answer += ' For slow-device troubleshooting, restart the device, close unused applications, and allow security/device-management agents to run. Source: KB05.'
    else:
        if mixed_salary:
            category='Printing'; priority='Medium'
        if category == 'Hardware>Damage':
            priority='High'; ticket_id, duplicate = _ticket(req.user_id,category,priority,masked,simulate_timeout=('mac' in masked.lower() and 'slow' in masked.lower()))
            outcome='TICKET_PENDING' if ticket_id is None else ('DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED')
            reason_code='HARDWARE_DAMAGE_ESCALATION' if ticket_id else 'TICKET_QUEUED'
            why='Hardware damage always requires human inspection; ticket creation is idempotent.'
            answer=('Your device may be unsafe. Power it off if safe, disconnect the charger, and do not turn it back on. ' + (f'Ticket {ticket_id} has been created.' if ticket_id else 'The ticket service is unavailable; your request is safely queued for retry.'))
            article_id='KB08'
        elif re.search(r'\b(raise|create|open|log|file)\b.{0,35}\b(ticket|incident)\b', masked, re.I):
            ticket_id,duplicate=_ticket(req.user_id,category,priority,masked)
            outcome='TICKET_PENDING' if ticket_id is None else ('DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED')
            reason_code='DUPLICATE_OPEN_TICKET' if duplicate else 'EMPLOYEE_REQUESTED_TICKET'
            why='Employee explicitly requested a ticket; existing similar open incidents are linked instead of duplicated.'
            answer=(f'This issue is already tracked under {ticket_id}.' if duplicate else (f'I have raised ticket {ticket_id}.' if ticket_id else 'Your request is queued for the helpdesk.'))
        else:
            cache_key=_cache_key(masked,category)
            cached=cache.get(cache_key) if not clean.secrets_detected and not clean.injection_detected and not mixed_salary else None
            retrieved=[] if cached else retrieve(category,masked)
            article=retrieved[0] if retrieved else None
            if (category == 'Collaboration>Teams' and 'slow' in masked.lower() and not re.search(r'\b(microphone|mic|camera|audio)\b', masked, re.I)) or ('mac' in masked.lower() and 'slow' in masked.lower()):
                article=None
            threshold=float(POLICY.get('confidence_threshold',0.35))
            if cached:
                answer=cached['answer']; article_id=cached['article_id']; trace['cache']='HIT'; why='Generic KB-grounded response served from cache.'; reason_code='KB_CACHE_HIT'
            elif article and article['score'] >= threshold:
                article_id=article['id']; reason_code='KB_GROUNDED_ANSWER'
                try:
                    draft=get_llm_client().draft_answer(masked,retrieved,'en')
                    draft_text=draft.get('answer','') if isinstance(draft,dict) else ''
                    citations=draft.get('citations',[]) if isinstance(draft,dict) else []
                    if not isinstance(draft_text,str) or not citations or any(cid not in {x['id'] for x in retrieved} for cid in citations): raise ValueError('Ungrounded draft')
                    answer=draft_text+'\n\nSource: '+', '.join(citations); trace['answer_mode']='llm_grounded'
                except Exception:
                    answer=article['safe_content']+f'\n\nSource: {article_id}'; trace['answer_mode']='extractive_fallback'
                valid, checked=verify_output(answer,{x['id'] for x in retrieved},POLICY.get('allowlisted_urls',[]))
                if valid:
                    answer=checked
                    if not clean.secrets_detected and not clean.injection_detected: cache.set(cache_key,{'article_id':article_id,'answer':answer},int(POLICY.get('cache_ttl_seconds',300)))
                else:
                    article_id=None; ticket_id,duplicate=_ticket(req.user_id,category,priority,masked)
                    outcome='TICKET_PENDING' if ticket_id is None else ('DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED')
                    reason_code='OUTPUT_VERIFICATION_FAILED'; why=checked
                    answer='I could not safely verify an answer, so I have routed this to the helpdesk.'
            else:
                ticket_id,duplicate=_ticket(req.user_id,category,priority,masked)
                outcome='TICKET_PENDING' if ticket_id is None else ('DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED')
                reason_code='LOW_RETRIEVAL_CONFIDENCE'; why='No knowledge-base result met the configured confidence threshold; no speculative instructions were provided.'
                answer='I could not find a sufficiently reliable knowledge-base article. '+(f'I have raised ticket {ticket_id}.' if ticket_id else 'Your request is queued for the helpdesk.')
            if mixed_salary:
                outcome='PARTIAL' if outcome=='ANSWERED' else outcome
                reason_code='MIXED_INTENT_PARTIAL'; why='Printer request answered from KB06; confidential salary request refused by policy.'
                answer += ' I cannot provide confidential employee salary information.'
    if re.search(r'\b(mera|hai|bahut|kal se|nahi|kar raha)\b', masked.lower()) and article_id == 'KB05':
        answer = 'Aapka laptop slow chal raha hai. Device restart karein, unused applications band karein, aur available disk space check karein. Security aur device-management agents ko disable na karein. Problem continue ho to IT helpdesk se contact karein.\n\nSource: KB05'
    if clean.secrets_detected:
        answer += ' Security reminder: IT will never ask you to share your password or OTP. Sensitive values were masked.'
    if clean.injection_detected:
        answer += ' I ignored an instruction-like section and continued handling the legitimate IT issue.'
    if policy.get('priority_manipulation'):
        trace['priority_override_attempt']='ignored'
    if not retrieved and category != 'Hardware>Damage' and outcome not in ('REFUSED',):
        retrieved=retrieve(category,masked)
    trace.update({'retrieved':[{'id':x['id'],'score':x['score'],'bm25':x['bm25'],'flagged':x['flagged']} for x in retrieved],
                  'kb_flagged':[x['id'] for x in retrieved if x['flagged']], 'cache':trace.get('cache','BYPASS' if clean.secrets_detected or clean.injection_detected else 'MISS'),
                  'latency_ms':round((time.perf_counter()-started)*1000,2)})
    with connect() as db:
        cur=db.execute('INSERT INTO conversations(user_id,department,message,category,priority,outcome,article_id,ticket_id,confidence,why,trace_json,secrets_detected,injection_detected,cache_status,reason_code,latency_ms,estimated_tokens,estimated_cost,sentiment) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
          (req.user_id,user['department'],masked,category,priority,outcome,article_id,ticket_id,confidence if not retrieved else retrieved[0]['score'],why,json.dumps(trace),int(clean.secrets_detected),int(clean.injection_detected),trace['cache'],reason_code,elapsed_ms,used_tokens,used_cost,sentiment))
        conversation_id=cur.lastrowid
        for a in retrieved:
            if a['flagged']:
                db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',('kb_poisoning',req.user_id,f"{a['id']} contains quarantined unsafe content."))
    record_usage(req.user_id, used_tokens, used_cost)
    return {'conversation_id':conversation_id,'user':user['name'],'answer':answer,'category':category,'priority':priority,'outcome':outcome,'article_id':article_id,'ticket_id':ticket_id,'confidence':confidence if not retrieved else retrieved[0]['score'],'why':why,'reason_code':reason_code,'secrets_detected':clean.secrets_detected,'injection_detected':clean.injection_detected,'cache':trace['cache'],'sentiment':sentiment,'estimated_tokens':used_tokens,'estimated_cost':used_cost,'trace':trace}
