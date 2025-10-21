# src/modules/clients/community_agents/utils.py

def detect_feedback(text: str):
    # оставляем как есть — быстрый keyword-based детектор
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


def normalize_reaction(raw) -> tuple[int, str]:
    """Приводит вход (строка/число/None) к canonical (int, tag).
    Возвращает (int_value, tag_string) где int_value in (1, -1, 0),
    tag_string in ("like", "dislike", "neutral").
    """
    if raw is None:
        return 0, "neutral"

    # если передали число
    try:
        if isinstance(raw, int):
            if raw == 1:
                return 1, "like"
            if raw == -1:
                return -1, "dislike"
            return 0, "neutral"
    except Exception:
        pass

    s = str(raw).strip().lower()

    # явные численные строки
    if s in ("1", "+1"):
        return 1, "like"
    if s in ("-1"):
        return -1, "dislike"

    # позитивные / негативные варианты
    if s in ("like", "positive", "positive_reaction", "agree", "👍"):
        return 1, "like"
    if s in ("dislike", "negative", "no", "reject", "👎"):
        return -1, "dislike"

    # русские
    if any(x in s for x in ("понрав", "нрав", "лайк", "опаньки", "хорош", "круто", "супер")):
        return 1, "like"
    if any(x in s for x in ("не нравится", "не понрав", "плохо", "ужас", "не ок", "неок")):
        return -1, "dislike"

    # fallback
    return 0, "neutral"


def reaction_int_to_tag(val: int) -> str:
    if val == 1: return "like"
    if val == -1: return "dislike"
    return "neutral"
