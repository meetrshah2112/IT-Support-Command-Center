"""L4 operational controls: deterministic rate/cost budgets and lightweight sentiment."""
from datetime import datetime, timezone
import re
from app.core.database import connect
from app.core.config import POLICY

POSITIVE = {"thanks", "thank", "great", "good", "helpful", "resolved", "excellent", "please"}
NEGATIVE = {"angry", "frustrated", "urgent", "broken", "hate", "terrible", "useless", "again", "cannot", "can't", "not working"}

def estimate_tokens(text: str) -> int:
    # Conservative local estimate; replace with provider-reported usage when available.
    return max(1, (len(text) + 3) // 4)

def estimate_cost(tokens: int) -> float:
    # USD estimate configurable per 1K tokens. Mock mode still records estimated usage.
    rate = float(POLICY.get("estimated_cost_per_1k_tokens_usd", 0.002))
    return round(tokens * rate / 1000, 8)

def detect_sentiment(text: str) -> str:
    words = set(re.findall(r"[a-z']+", text.lower()))
    score = len(words & POSITIVE) - len(words & NEGATIVE)
    return "positive" if score > 0 else "negative" if score < 0 else "neutral"

def check_budget(user_id: str, incoming_tokens: int):
    limits = POLICY.get("rate_limits", {})
    hourly_limit = int(limits.get("messages_per_hour", 60))
    daily_budget = int(limits.get("token_budget_per_day", 50000))
    with connect() as db:
        hourly = db.execute("SELECT COUNT(*) n FROM conversations WHERE user_id=? AND created_at >= datetime('now','-1 hour')", (user_id,)).fetchone()["n"]
        daily = db.execute("SELECT COALESCE(SUM(tokens),0) n FROM usage_counters WHERE user_id=? AND created_at >= datetime('now','-1 day')", (user_id,)).fetchone()["n"]
    if hourly >= hourly_limit:
        return False, "Hourly message limit reached. Please try again later.", "HOURLY_MESSAGE_LIMIT"
    if daily + incoming_tokens > daily_budget:
        return False, "Your daily AI usage budget has been reached. Please try again tomorrow or contact the helpdesk.", "DAILY_TOKEN_BUDGET"
    return True, "", ""

def record_usage(user_id: str, tokens: int, cost: float):
    with connect() as db:
        db.execute("INSERT INTO usage_counters(user_id,tokens,estimated_cost) VALUES(?,?,?)", (user_id,tokens,cost))

def l4_metrics():
    with connect() as db:
        row = db.execute("""SELECT COUNT(*) total,
          COALESCE(AVG(latency_ms),0) avg_latency_ms,
          COALESCE(SUM(estimated_tokens),0) estimated_tokens,
          COALESCE(SUM(estimated_cost),0) estimated_cost,
          SUM(CASE WHEN sentiment='positive' THEN 1 ELSE 0 END) positive,
          SUM(CASE WHEN sentiment='neutral' THEN 1 ELSE 0 END) neutral,
          SUM(CASE WHEN sentiment='negative' THEN 1 ELSE 0 END) negative,
          SUM(CASE WHEN outcome='ANSWERED' THEN 1 ELSE 0 END) answered
          FROM conversations""").fetchone()
        top = db.execute("""SELECT user_id, SUM(tokens) tokens, ROUND(SUM(estimated_cost),6) estimated_cost
          FROM usage_counters WHERE created_at >= datetime('now','-1 day')
          GROUP BY user_id ORDER BY tokens DESC LIMIT 10""").fetchall()
    data = dict(row)
    data["deflection_rate"] = round((data["answered"] or 0) / data["total"], 4) if data["total"] else 0
    data["sentiment"] = {"positive": data.pop("positive") or 0, "neutral": data.pop("neutral") or 0, "negative": data.pop("negative") or 0}
    data["usage_by_user"] = [dict(x) for x in top]
    return data
