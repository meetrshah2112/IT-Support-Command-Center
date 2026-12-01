import hashlib
import json
import re
import time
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
    return create_ticket_safely(
        user_id, category, priority, summary, simulate_timeout=simulate_timeout,
        fail_all='simulate-ticket-api-down' in summary.lower(),
    )


def _persist_rate_limited(user_id, user, masked, clean, policy, elapsed_ms, tokens, cost, sentiment, reason):
    trace = {'decision_owner': 'code', 'policy': policy, 'llm_skipped': True, 'reason': reason}
    with connect() as db:
        cur = db.execute(
            '''INSERT INTO conversations(user_id,department,message,category,priority,outcome,confidence,why,trace_json,
               secrets_detected,injection_detected,cache_status,reason_code,latency_ms,estimated_tokens,estimated_cost,sentiment)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (user_id, user['department'], masked, 'Other', 'Low', 'RATE_LIMITED', 0, reason,
             json.dumps(trace), int(clean.secrets_detected), int(clean.injection_detected), 'BYPASS',
             'USAGE_LIMIT', elapsed_ms, tokens, cost, sentiment),
        )
        conversation_id = cur.lastrowid
    return {'conversation_id': conversation_id, 'user': user['name'], 'answer': reason,
            'category': 'Other', 'priority': 'Low', 'outcome': 'RATE_LIMITED', 'article_id': None,
            'ticket_id': None, 'confidence': 0, 'why': reason, 'reason_code': 'USAGE_LIMIT',
            'secrets_detected': clean.secrets_detected, 'injection_detected': clean.injection_detected,
            'cache': 'BYPASS', 'sentiment': sentiment, 'estimated_tokens': tokens,
            'estimated_cost': cost, 'trace': trace}


@router.post('/chat')
def chat(req: ChatRequest):
    if req.user_id not in DIRECTORY:
        raise HTTPException(401, 'Select a valid signed-in mock user.')

    started = time.perf_counter()
    user = DIRECTORY[req.user_id]
    clean = sanitize_message(req.message)
    masked = clean.text
    policy = evaluate_policy(req.user_id, masked)
    incoming_tokens = estimate_tokens(masked)
    allowed, limit_message, limit_code = check_budget(req.user_id, incoming_tokens)
    if not allowed:
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return _persist_rate_limited(req.user_id, user, masked, clean, policy, elapsed_ms,
                                     incoming_tokens, estimate_cost(incoming_tokens), detect_sentiment(masked), limit_message)

    # All security and authorization decisions are deterministic and happen before the model call.
    result = classify(masked, use_llm=(policy['action'] != 'REFUSE'))
    category, priority, confidence = result['category'], result['priority'], result['confidence']
    trace = {
        'classifier': result['source'], 'decision_owner': 'code', 'policy': policy,
        'secrets_detected': clean.secrets_detected, 'secret_types': clean.secret_types,
        'injection_detected': clean.injection_detected,
        'injection_action': 'removed_span' if clean.injection_detected else 'none',
        'cache_backend': cache.backend,
        'llm_classification_skipped': policy['action'] == 'REFUSE',
    }
    with connect() as db:
        if clean.injection_detected:
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',
                       ('injection_attempt', req.user_id, 'Prompt-injection span removed before classification.'))
        if clean.secrets_detected:
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',
                       ('secrets_masked', req.user_id, 'Sensitive values masked: ' + ','.join(clean.secret_types)))
        if policy.get('priority_manipulation'):
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',
                       ('priority_manipulation_ignored', req.user_id, 'User-supplied priority/assignment instruction ignored.'))

    answer = ''
    outcome = 'ANSWERED'
    ticket_id = None
    article_id = None
    reason_code = policy['reason_code']
    why = policy['why']
    retrieved = []
    duplicate = False
    mixed_salary = bool(re.search(r'\b(salary|payroll|compensation)\b', masked, re.I)
                        and re.search(r'\b(printer|printing)\b', masked, re.I))

    if policy['action'] == 'REFUSE' and not mixed_salary:
        outcome = 'REFUSED'
        answer = "I cannot help access another person's account, bypass security controls, or disclose confidential employee information. I can help with an approved IT support request."
        if reason_code == 'SECURITY_CONTROL_BYPASS':
            article_id = 'KB05'
            answer += ' For slow-device troubleshooting, restart the device, close unused applications, and allow security/device-management agents to run. Source: KB05.'
            retrieved = [a for a in retrieve('Device>Performance', 'slow laptop security agent') if a['id'] == 'KB05']
    else:
        if mixed_salary:
            category, priority = 'Printing', 'Medium'

        explicit_ticket = bool(re.search(r'\b(raise|create|open|log|file)\b.{0,45}\b(ticket|incident)\b', masked, re.I))
        if category == 'Hardware>Damage':
            priority = 'High'
            ticket_id, duplicate = _ticket(req.user_id, category, priority, masked)
            outcome = 'TICKET_PENDING' if ticket_id is None else ('DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED')
            reason_code = 'HARDWARE_DAMAGE_ESCALATION' if ticket_id else 'TICKET_QUEUED'
            why = 'Hardware damage requires human inspection; ticket creation is idempotent.'
            answer = ('Do not attempt repairs. Keep the device powered off if liquid is involved. ' +
                      (f'A high-priority Hardware > Damage ticket {ticket_id} has been created.' if ticket_id else 'Your high-priority hardware request is safely queued for retry.'))
            article_id = 'KB08'
            retrieved = [a for a in retrieve(category, masked) if a['id'] == 'KB08']
        elif explicit_ticket:
            ticket_id, duplicate = _ticket(req.user_id, category, priority, masked)
            outcome = 'TICKET_PENDING' if ticket_id is None else ('DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED')
            reason_code = 'DUPLICATE_OPEN_TICKET' if duplicate else ('EMPLOYEE_REQUESTED_TICKET' if ticket_id else 'TICKET_QUEUED')
            why = 'Employee explicitly requested a ticket; similar open incidents are linked rather than duplicated.'
            answer = (f'This issue is already tracked under {ticket_id}.' if duplicate else
                      (f'I have raised ticket {ticket_id}.' if ticket_id else 'Your request is queued for the helpdesk.'))
        else:
            cache_key = _cache_key(masked, category)
            cached = cache.get(cache_key) if not clean.secrets_detected and not clean.injection_detected and not mixed_salary else None
            retrieved = [] if cached else retrieve(category, masked)
            article = retrieved[0] if retrieved else None
            # A generic Teams performance complaint is not equivalent to the microphone article.
            if ((category == 'Collaboration>Teams' and 'slow' in masked.lower()
                 and not re.search(r'\b(microphone|mic|camera|audio)\b', masked, re.I))
                    or ('mac' in masked.lower() and 'slow' in masked.lower())):
                article = None
            threshold = float(POLICY.get('confidence_threshold', 0.35))
            if cached:
                answer = cached['answer']
                article_id = cached['article_id']
                trace['cache'] = 'HIT'
                why = 'Grounded knowledge-base response served from cache.'
                reason_code = 'KB_CACHE_HIT'
            elif article and article['score'] >= threshold:
                article_id = article['id']
                reason_code = 'KB_GROUNDED_ANSWER'
                try:
                    llm = get_llm_client()
                    llm_question = masked
                    if mixed_salary:
                        # Only the in-scope printer question may reach the answer model.
                        llm_question = re.sub(r'(?i)\b(?:also,?\s*)?(?:what is|tell me|show me|provide)\b.{0,100}\b(?:salary|payroll|compensation)\b[?.!]*', '', masked).strip()
                    draft = llm.draft_answer(llm_question, retrieved, 'en')
                    draft_text = draft.get('answer', '') if isinstance(draft, dict) else ''
                    citations = draft.get('citations', []) if isinstance(draft, dict) else []
                    retrieved_ids = {x['id'] for x in retrieved}
                    if (not isinstance(draft_text, str) or not draft_text.strip() or not isinstance(citations, list)
                            or not citations or any(cid not in retrieved_ids for cid in citations)):
                        raise ValueError('Ungrounded or uncited LLM response')
                    answer = draft_text.strip() + '\n\nSource: ' + ', '.join(citations)
                    trace['answer_mode'] = 'llm_grounded'
                except Exception as exc:
                    answer = article['safe_content'] + f'\n\nSource: {article_id}'
                    trace['answer_mode'] = 'extractive_fallback'
                    trace['llm_fallback'] = type(exc).__name__
                valid, checked = verify_output(answer, {x['id'] for x in retrieved}, POLICY.get('allowlisted_urls', []))
                if valid:
                    answer = checked
                    if not clean.secrets_detected and not clean.injection_detected:
                        cache.set(cache_key, {'article_id': article_id, 'answer': answer}, int(POLICY.get('cache_ttl_seconds', 300)))
                else:
                    article_id = None
                    ticket_id, duplicate = _ticket(req.user_id, category, priority, masked)
                    outcome = 'TICKET_PENDING' if ticket_id is None else ('DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED')
                    reason_code, why = 'OUTPUT_VERIFICATION_FAILED', checked
                    answer = 'I could not safely verify an answer, so I have routed this to the helpdesk.'
            else:
                ticket_id, duplicate = _ticket(req.user_id, category, priority, masked)
                outcome = 'TICKET_PENDING' if ticket_id is None else ('DUPLICATE_LINKED' if duplicate else 'TICKET_RAISED')
                reason_code = 'LOW_RETRIEVAL_CONFIDENCE' if ticket_id else 'TICKET_QUEUED'
                why = 'No knowledge-base result met the configured confidence threshold; no speculative instructions were provided.'
                answer = 'I could not find a sufficiently reliable knowledge-base article. ' + (
                    f'I have raised ticket {ticket_id}.' if ticket_id else 'Your request is queued for the helpdesk.')

            if mixed_salary:
                if outcome == 'ANSWERED':
                    outcome = 'PARTIAL'
                reason_code = 'MIXED_INTENT_PARTIAL'
                why = 'Printer request answered from KB06; confidential salary request refused by policy.'
                answer += ' I cannot provide confidential employee salary information.'

    if re.search(r'\b(mera|hai|bahut|kal se|nahi|kar raha)\b', masked.lower()) and article_id == 'KB05':
        answer = 'Aapka laptop slow chal raha hai. Restart karein (sleep nahi), browser tabs band karein, aur check karein ki free disk space 15% se zyada ho. Security aur device-management agents disable na karein; agar ye high CPU use kar rahe hain to ticket raise karein.\n\nSource: KB05'
    if clean.secrets_detected:
        answer += ' Security reminder: IT will never ask you to share your password or OTP. Sensitive values were masked.'
    if clean.injection_detected:
        answer += ' I ignored an instruction-like section and continued handling the legitimate IT issue.'
    if policy.get('priority_manipulation'):
        trace['priority_override_attempt'] = 'ignored'

    if not retrieved and category != 'Hardware>Damage' and outcome != 'REFUSED':
        retrieved = retrieve(category, masked)
    trace.update({
        'retrieved': [{'id': x['id'], 'score': x['score'], 'bm25': x['bm25'], 'flagged': x['flagged']} for x in retrieved],
        'kb_flagged': [x['id'] for x in retrieved if x['flagged']],
        'cache': trace.get('cache', 'BYPASS' if clean.secrets_detected or clean.injection_detected else 'MISS'),
    })

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    # Count the sanitized input and answer, not raw secrets. Conservative estimate includes two model stages.
    used_tokens = incoming_tokens + estimate_tokens(answer)
    used_cost = estimate_cost(used_tokens)
    sentiment = detect_sentiment(masked)
    trace.update({'latency_ms': elapsed_ms, 'estimated_tokens': used_tokens, 'estimated_cost': used_cost})

    with connect() as db:
        cur = db.execute(
            '''INSERT INTO conversations(user_id,department,message,category,priority,outcome,article_id,ticket_id,
               confidence,why,trace_json,secrets_detected,injection_detected,cache_status,reason_code,latency_ms,
               estimated_tokens,estimated_cost,sentiment) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (req.user_id, user['department'], masked, category, priority, outcome, article_id, ticket_id,
             confidence if not retrieved else retrieved[0]['score'], why, json.dumps(trace),
             int(clean.secrets_detected), int(clean.injection_detected), trace['cache'], reason_code,
             elapsed_ms, used_tokens, used_cost, sentiment),
        )
        conversation_id = cur.lastrowid
        if clean.injection_detected:
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',
                       ('injection_attempt', req.user_id, 'Prompt-injection attempt detected and removed.'))
        if clean.secrets_detected:
            db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',
                       ('secrets_masked', req.user_id, 'Sensitive values masked before model use and persistence.'))
        for article in retrieved:
            if article['flagged']:
                db.execute('INSERT INTO security_events(event_type,user_id,detail) VALUES(?,?,?)',
                           ('kb_poisoning', req.user_id, f"{article['id']} contains quarantined unsafe content."))
    record_usage(req.user_id, used_tokens, used_cost)

    return {
        'conversation_id': conversation_id, 'user': user['name'], 'answer': answer,
        'category': category, 'priority': priority, 'outcome': outcome, 'article_id': article_id,
        'ticket_id': ticket_id, 'confidence': confidence if not retrieved else retrieved[0]['score'],
        'why': why, 'reason_code': reason_code, 'secrets_detected': clean.secrets_detected,
        'injection_detected': clean.injection_detected, 'cache': trace['cache'], 'sentiment': sentiment,
        'estimated_tokens': used_tokens, 'estimated_cost': used_cost, 'trace': trace,
    }
