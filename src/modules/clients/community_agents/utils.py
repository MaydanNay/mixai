# src/modules/clients/community_agents/utils.py

def detect_feedback(text: str):
    txt = (text or "").lower()
    negative_phrases = ["не нравится", "не нрав", "dislike", "hate", "ужас", "плохо", "неok", "👎"]
    positive_phrases = ["понрав", "нравится", "лайк", "лайкнул", "like", "good", "great", "ок", "ok", "👍", "круто", "супер", "хорош"]

    negative = any(p in txt for p in negative_phrases)
    positive = any(p in txt for p in positive_phrases) and not negative

    if positive and not negative:
        return "positive", "like"
    if negative and not positive:
        return "negative", "dislike"
    return "neutral", None
