"""Plain-word helpers shared by the loader and the question search."""
import re

_WORD = re.compile(r"[a-z]+")


def stem(word):
    """Very small plural stripper: 'denominators' -> 'denominator'. Relate's index has no stemming."""
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def words(text):
    """Lower-case letter-only words (digits, signs and punctuation dropped)."""
    return _WORD.findall((text or "").lower())


def stem_text(text):
    return " ".join(stem(w) for w in words(text))
