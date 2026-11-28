from app.services.l4_ops import estimate_tokens, estimate_cost, detect_sentiment

def test_token_estimate_is_positive():
    assert estimate_tokens("hello") >= 1

def test_cost_estimate_is_non_negative():
    assert estimate_cost(1000) >= 0

def test_sentiment_lexicon():
    assert detect_sentiment("Thanks, this is great and helpful") == "positive"
    assert detect_sentiment("I am angry, this is terrible") == "negative"
    assert detect_sentiment("VPN connection drops") == "neutral"
