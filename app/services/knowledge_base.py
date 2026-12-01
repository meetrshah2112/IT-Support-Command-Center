"""Hybrid lexical retrieval (BM25 + token overlap/RRF) with optional local embeddings."""
import json, math, re, os
from collections import Counter
from app.core.config import ROOT, POLICY
from app.services.security import sanitize_kb_content

TOKEN_RE = re.compile(r"[a-z0-9]+", re.I)
_EMBEDDER = None
_EMBEDDING_DISABLED = False

def tokens(text):
    return TOKEN_RE.findall(text.lower())

def load_articles():
    raw = json.loads((ROOT / 'data' / 'kb.json').read_text(encoding='utf-8'))
    articles = []
    for article in raw:
        safe, quarantined = sanitize_kb_content(article.get('content', ''), POLICY.get('allowlisted_urls', []))
        item = dict(article)
        item['safe_content'] = safe
        item['flagged'] = bool(quarantined)
        item['quarantined_sentences'] = quarantined
        articles.append(item)
    return articles

def _bm25(query_tokens, docs, k1=1.5, b=0.75):
    if not docs:
        return []
    doc_tokens = [tokens(d) for d in docs]
    avgdl = sum(map(len, doc_tokens)) / max(len(doc_tokens), 1)
    df = Counter(t for doc in doc_tokens for t in set(doc))
    scores = []
    for doc in doc_tokens:
        tf = Counter(doc); score = 0.0
        for term in query_tokens:
            if term not in df: continue
            idf = math.log(1 + (len(doc_tokens) - df[term] + 0.5) / (df[term] + 0.5))
            denom = tf[term] + k1 * (1 - b + b * len(doc) / max(avgdl, 1))
            score += idf * (tf[term] * (k1 + 1) / denom)
        scores.append(score)
    return scores

def _embedding_scores(query, docs):
    """Optional local all-MiniLM embeddings; no network/API key is used by this code."""
    global _EMBEDDER, _EMBEDDING_DISABLED
    if os.getenv('ENABLE_LOCAL_EMBEDDINGS', 'false').lower() != 'true' or _EMBEDDING_DISABLED:
        return None
    try:
        if _EMBEDDER is None:
            from sentence_transformers import SentenceTransformer
            _EMBEDDER = SentenceTransformer(os.getenv('EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2'))
        vectors = _EMBEDDER.encode([query] + docs, normalize_embeddings=True)
        q = vectors[0]
        return [float(sum(a*b for a,b in zip(q, vec))) for vec in vectors[1:]]
    except Exception:
        _EMBEDDING_DISABLED = True
        return None

def retrieve(category: str, message: str, top_k=3):
    articles = load_articles()
    # 'Other' has no source article by definition; never answer from an unrelated KB entry.
    if category == 'Other':
        return []
    query_tokens = tokens(message)
    docs = [f"{a.get('title','')} {a.get('category','')} {a.get('safe_content','')}" for a in articles]
    bm25 = _bm25(query_tokens, docs)
    overlap = [len(set(query_tokens) & set(tokens(doc))) / max(len(set(query_tokens)), 1) for doc in docs]
    embedding = _embedding_scores(message, docs)
    category_rank = sorted(range(len(articles)), key=lambda i: (articles[i]['category'] == category, bm25[i]), reverse=True)
    bm_rank = sorted(range(len(articles)), key=lambda i: bm25[i], reverse=True)
    overlap_rank = sorted(range(len(articles)), key=lambda i: overlap[i], reverse=True)
    fused = {}
    rankings = [category_rank, bm_rank, overlap_rank]
    if embedding is not None:
        rankings.append(sorted(range(len(articles)), key=lambda i: embedding[i], reverse=True))
    for ranking in rankings:
        for rank, idx in enumerate(ranking, 1):
            fused[idx] = fused.get(idx, 0) + 1 / (60 + rank)
    # Prefer category-matched articles before lexical near-matches from other domains.
    ranked = sorted(fused, key=lambda i: (articles[i]['category'] == category, fused[i]), reverse=True)[:top_k]
    results = []
    for idx in ranked:
        a = articles[idx]
        if not a['safe_content']:
            continue
        # Confidence is calibrated from lexical evidence and category agreement.
        semantic = max(0.0, embedding[idx]) if embedding is not None else 0.0
        score = min(0.99, 0.15 + 0.45 * overlap[idx] + (0.15 if a['category'] == category else 0) + min(bm25[idx], 3) * 0.03 + 0.25 * semantic)
        results.append({**a, 'score': round(score, 3), 'bm25': round(bm25[idx], 3), 'embedding': round(semantic, 3) if embedding is not None else None, 'rrf': round(fused[idx], 5)})
    return results
