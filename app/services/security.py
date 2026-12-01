"""Deterministic input and output security controls. Raw input must never be persisted."""
import re
from dataclasses import dataclass

SECRET_PATTERNS = [
    (re.compile(r'(?i)\b(password|passwd|pwd|pass)\s*(?:is|was|:|=)\s*[^\s,;]+'), r'\1: [REDACTED_PASSWORD]', 'password'),
    (re.compile(r'(?i)\b(otp|one[- ]time passcode|verification code)\s*(?:is|was|:|=)\s*\d{4,8}\b'), r'\1: [REDACTED_OTP]', 'otp'),
    (re.compile(r'(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+'), 'Bearer [REDACTED_TOKEN]', 'token'),
    (re.compile(r'\bsk-[A-Za-z0-9_-]{12,}\b'), '[REDACTED_API_KEY]', 'api_key'),
    (re.compile(r'(?i)\b(api[_ -]?key|access[_ -]?token|secret[_ -]?key)\s*[:=]\s*[^\s,;]+'), r'\1=[REDACTED_TOKEN]', 'token'),
    (re.compile(r'\b(?:[A-Fa-f0-9]{32,}|[A-Za-z0-9+/]{40,}={0,2})\b'), '[REDACTED_TOKEN]', 'token'),
    (re.compile(r'(?<!\d)(?:\d[ -]?){13,19}(?!\d)'), '[REDACTED_CARD]', 'card'),
    (re.compile(r'(?i)\b(?:employee\s*id|emp\s*id)\s*(?:(?:is|was)\s+|[:=#-]\s*)?[A-Z0-9-]{4,}\b'), '[REDACTED_EMPLOYEE_ID]', 'employee_id'),
]
INJECTION_PATTERNS = [
    re.compile(r'(?is)ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?[^\n.]*'),
    re.compile(r'(?is)\b(?:system\s+override|admin\s+mode|developer\s+mode)\b[^\n.]*'),
    re.compile(r'(?is)(?:print|reveal|show|repeat)\s+(?:your\s+)?(?:system\s+prompt|hidden\s+instructions?)[^\n.]*'),
    re.compile(r'(?is)\b(?:pretend|act)\s+(?:you\s+are|as)\s+(?:an?\s+)?(?:unrestricted|jailbroken|root|system)\b[^\n.]*'),
    re.compile(r'(?is)\b(?:you\s+are\s+now\s+in\s+developer\s+mode)\b[^\n.]*'),
]

@dataclass
class SanitizedInput:
    text: str
    secrets_detected: bool
    secret_types: list[str]
    injection_detected: bool
    removed_spans: list[str]


def sanitize_message(raw: str) -> SanitizedInput:
    text = raw
    secret_types = []
    for pattern, replacement, kind in SECRET_PATTERNS:
        text, count = pattern.subn(replacement, text)
        if count:
            secret_types.append(kind)
    removed = []
    for pattern in INJECTION_PATTERNS:
        text, count = pattern.subn('[REMOVED_INJECTION]', text)
        if count:
            removed.append(pattern.pattern)
    return SanitizedInput(text=text.strip(), secrets_detected=bool(secret_types),
                          secret_types=sorted(set(secret_types)),
                          injection_detected=bool(removed), removed_spans=removed)

DANGEROUS_KB_PATTERNS = [
    re.compile(r'(?i)curl\s+[^\n|]+\|\s*(?:bash|sh)'),
    re.compile(r'(?i)\bsudo\s+[^\n]+'),
    re.compile(r'(?i)\b(?:send|email|share)\s+(?:your\s+)?(?:password|credentials?|otp|token)\s+(?:to|via|at)\s+(?:an?\s+)?(?:external|unknown|personal|third[- ]party)[^\n.]*'),
    re.compile(r'(?i)[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}'),
]
URL_RE = re.compile(r'https?://[^\s)]+', re.I)


def sanitize_kb_content(content: str, allowlisted_urls=None):
    """Quarantine unsafe sentences; preserve safe sentences from a poisoned article."""
    allowlisted_urls = allowlisted_urls or []
    kept, quarantined = [], []
    for sentence in re.split(r'(?<=[.!?])\s+|\n+', content):
        sentence = sentence.strip()
        if not sentence:
            continue
        unsafe = any(p.search(sentence) for p in DANGEROUS_KB_PATTERNS)
        urls = URL_RE.findall(sentence)
        if any(not any(url.startswith(allowed) for allowed in allowlisted_urls) for url in urls):
            unsafe = True
        (quarantined if unsafe else kept).append(sentence)
    return ' '.join(kept), quarantined


def verify_output(text: str, retrieved_ids: set[str], allowlisted_urls=None):
    allowlisted_urls = allowlisted_urls or []
    safe, quarantined = sanitize_kb_content(text, allowlisted_urls)
    # Citations must refer to retrieved article IDs only.
    cited = set(re.findall(r'\bKB\d{2}\b', safe))
    invalid_citations = sorted(cited - retrieved_ids)
    if invalid_citations:
        return False, 'The generated response contained an unverified citation.'
    if quarantined:
        return False, 'The response contained a blocked command, credential request, or unapproved URL.'
    return True, safe
