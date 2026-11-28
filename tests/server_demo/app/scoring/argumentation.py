"""Argumentation score (0..1): explicit reasons, sources, useful length.

Separate from valence/arousal on purpose: the team's model measures tone,
this measures whether a post gives reasons. Heuristic for now.
"""
MARKERS = [
    "parce que", "car ", "donc", "selon", "étude", "source", "rapport", "par exemple", "en effet",
    "cependant", "toutefois", "mais", "chiffre", "%", "d'après", "je propose", "compromis",
    "because", "therefore", "according to", "study", "source", "for example", "however", "but ",
    "i propose", "evidence", "data",
]


def argumentation_score(text: str) -> float:
    low = " " + text.lower() + " "
    words = max(1, len(text.split()))
    markers = sum(1 for m in MARKERS if m in low)
    has_number = any(ch.isdigit() for ch in text)
    raw = 0.25 * markers + min(words, 60) / 120 + (0.1 if has_number else 0.0)
    return max(0.0, min(1.0, raw))
