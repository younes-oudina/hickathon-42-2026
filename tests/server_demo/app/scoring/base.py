"""The contract between the server and the team's valence/arousal model.

To plug the real model in, write ONE of these and point EGORAS_SCORER at it
("package.module:attribute"):

1. A class with a ``score(text) -> ToneScore`` method (optionally ``score_batch``):

       class TeamModel:
           name = "team-v1"
           def __init__(self):
               self.model = joblib.load("model.pkl")
           def score(self, text: str) -> ToneScore:
               v, a = self.model.predict([features(text)])[0]
               return ToneScore(valence=v, arousal=a)

2. Or just a function returning a dict or a (valence, arousal) tuple:

       def predict(text: str) -> dict:
           return {"valence": ..., "arousal": ...}

Scales expected by the server: valence in [-1, 1] (negative .. positive),
arousal in [0, 1] (calm .. very energetic). If the model uses another scale,
wrap it with ``rescaled(...)`` below. Out-of-range values are clipped.
"""
from dataclasses import dataclass
from typing import Any, Callable, Iterable, List, Protocol, runtime_checkable


@dataclass(frozen=True)
class ToneScore:
    valence: float   # -1 .. 1
    arousal: float   # 0 .. 1

    def clipped(self) -> "ToneScore":
        return ToneScore(
            valence=max(-1.0, min(1.0, float(self.valence))),
            arousal=max(0.0, min(1.0, float(self.arousal))),
        )


@runtime_checkable
class ToneScorer(Protocol):
    name: str

    def score(self, text: str) -> ToneScore: ...


def to_tone(value: Any) -> ToneScore:
    """Accept ToneScore, {"valence", "arousal"} dicts, or (valence, arousal) pairs."""
    if isinstance(value, ToneScore):
        return value.clipped()
    if isinstance(value, dict):
        return ToneScore(value["valence"], value["arousal"]).clipped()
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return ToneScore(value[0], value[1]).clipped()
    raise TypeError(f"Scorer returned {type(value).__name__}; expected ToneScore, dict or (valence, arousal)")


def score_many(scorer: ToneScorer, texts: Iterable[str]) -> List[ToneScore]:
    texts = list(texts)
    batch = getattr(scorer, "score_batch", None)
    if callable(batch):
        return [to_tone(v) for v in batch(texts)]
    return [to_tone(scorer.score(t)) for t in texts]


class FunctionScorer:
    """Adapts a plain function text -> dict | tuple | ToneScore to the ToneScorer protocol."""

    def __init__(self, fn: Callable[[str], Any], name: str = "") -> None:
        self.fn = fn
        self.name = name or getattr(fn, "__name__", "function")

    def raw(self, text: str) -> Any:
        return self.fn(text)

    def score(self, text: str) -> ToneScore:
        return to_tone(self.fn(text))


def rescaled(scorer: Any, valence_range=(-1.0, 1.0), arousal_range=(0.0, 1.0)) -> ToneScorer:
    """Wrap a scorer whose outputs use other scales, e.g. SAM 1..9: rescaled(m, (1, 9), (1, 9)).

    ``scorer`` may be a scorer object or a plain function. Its score() must return the
    RAW values (not clipped): use ToneScore only once you are in the server's scale.
    """
    if not hasattr(scorer, "score"):
        scorer = FunctionScorer(scorer)
    v0, v1 = valence_range
    a0, a1 = arousal_range

    class _Rescaled:
        name = f"{getattr(scorer, 'name', 'scorer')}-rescaled"

        def score(self, text: str) -> ToneScore:
            out = scorer.raw(text) if hasattr(scorer, "raw") else scorer.score(text)
            raw = to_tone_unclipped(out)
            return ToneScore(
                valence=-1 + 2 * (raw[0] - v0) / (v1 - v0),
                arousal=(raw[1] - a0) / (a1 - a0),
            ).clipped()

    return _Rescaled()


def to_tone_unclipped(value: Any):
    if isinstance(value, ToneScore):
        return value.valence, value.arousal
    if isinstance(value, dict):
        return value["valence"], value["arousal"]
    return value[0], value[1]
