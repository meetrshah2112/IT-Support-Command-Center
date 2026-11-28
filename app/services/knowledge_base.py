import json
from app.core.config import ROOT

def retrieve(category: str, message: str):
    articles = json.loads((ROOT / 'data' / 'kb.json').read_text(encoding='utf-8'))
    matching = [a for a in articles if a['category'] == category]
    if not matching:
        terms = set(message.lower().split())
        matching = sorted(articles, key=lambda a: len(terms & set(a['content'].lower().split())), reverse=True)
        matching = [a for a in matching if len(terms & set(a['content'].lower().split())) > 0]
    return matching[0] if matching else None
