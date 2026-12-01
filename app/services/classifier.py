"""Deterministic classifier plus optional validated LLM suggestion."""
from app.core.config import CATEGORIES
from app.services.llm_client import get_llm_client

ALLOWED_CATEGORIES = {item['name'] for item in CATEGORIES['categories']}
ALLOWED_PRIORITIES = set(CATEGORIES.get('priorities', ['Low', 'Medium', 'High', 'Critical']))


def classify(message: str, *, use_llm: bool = True) -> dict:
    text = message.lower()
    if ('laptop' in text or 'computer' in text or 'mac' in text) and any(
        word in text for word in ('slow', 'sluggish', 'bahut slow', 'dheere')
    ):
        fallback = {'category': 'Device>Performance', 'priority': 'Medium', 'confidence': 0.78,
                    'source': 'hinglish_keyword_fallback'}
    else:
        fallback = {'category': 'Other', 'priority': 'Medium', 'confidence': 0.30,
                    'source': 'keyword_fallback'}
        for item in CATEGORIES['categories']:
            for keyword in item.get('keywords', []):
                if keyword in text:
                    fallback = {'category': item['name'], 'priority': item['default_priority'],
                                'confidence': 0.72, 'source': 'keyword_fallback'}
                    break
            if fallback['category'] != 'Other':
                break

    # A policy refusal must not send the refused request to an external model.
    if not use_llm:
        fallback['source'] += '_policy_only'
        return fallback
    if fallback['category'] != 'Other':
        # Deterministic keyword matches are sufficient; avoid an unnecessary classification call.
        return fallback

    try:
        suggestion = get_llm_client().classify(message)
        intents = suggestion.get('intents', []) if isinstance(suggestion, dict) else []
        if intents:
            first = intents[0]
            category, priority = first.get('category'), first.get('priority')
            if (category in ALLOWED_CATEGORIES and priority in ALLOWED_PRIORITIES
                    and first.get('in_scope', True) is not False and fallback['category'] == 'Other'):
                return {'category': category, 'priority': priority, 'confidence': 0.55,
                        'source': 'validated_llm_suggestion'}
    except Exception:
        pass
    return fallback
