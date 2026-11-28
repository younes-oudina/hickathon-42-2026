"""Placeholder scorers, used until the team's model is ready.

HeuristicToneScorer is a small lexicon + punctuation rule set (FR + EN). It is the
same logic as the demo frontend's "mirror", so both agree. It is NOT a model:
swap it for the real one via EGORAS_SCORER (see base.py).
"""
import re

from .base import ToneScore

NEG = [
    "honte", "nul", "idiot", "débile", "pourri", "voleur", "crève", "parasite", "traître", "scandale",
    "menteur", "mentir", "dégueulasse", "haine", "ridicule", "stupide", "con ", "imbécile", "liberticide",
    "fric", "dégage", "minable", "pathétique",
    "shame", "stupid", "idiot", "liar", "disgusting", "hate", "pathetic", "corrupt", "traitor", "moron",
]
POS = [
    "merci", "bravo", "bien", "bonne", "intéressant", "d'accord", "accord", "utile", "juste", "solide",
    "enthousiaste", "génial", "super", "content", "ravi", "espoir", "beau", "impressionnant",
    "thank", "great", "agree", "useful", "interesting", "hope", "glad", "good",
]
_UPPER = re.compile(r"[A-ZÀ-Þ]")
_LETTER = re.compile(r"[A-Za-zÀ-ÿ]")


class HeuristicToneScorer:
    name = "heuristic-v0"

    def score(self, text: str) -> ToneScore:
        low = " " + text.lower() + " "
        neg = sum(1 for w in NEG if w in low)
        pos = sum(1 for w in POS if w in low)
        excl = text.count("!")
        letters = len(_LETTER.findall(text))
        caps = len(_UPPER.findall(text)) / letters if letters else 0.0
        valence = (pos - 1.6 * neg) / 3
        arousal = 0.2 + 0.08 * excl + 1.2 * caps + 0.12 * (neg + pos)
        return ToneScore(valence, arousal).clipped()


class NeutralToneScorer:
    """Always neutral. Handy to check what the ranking does without any tone signal."""
    name = "neutral"

    def score(self, text: str) -> ToneScore:
        return ToneScore(0.0, 0.3)
