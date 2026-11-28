from app.core.config import CATEGORIES


def classify(message: str) -> dict:
    text = message.lower()
    for item in CATEGORIES['categories']:
        for keyword in item.get('keywords', []):
            if keyword in text:
                return {"category": item['name'], "priority": item['default_priority'], "confidence": 0.72}
    return {"category": "Other", "priority": "Medium", "confidence": 0.30}
