"""Pluggable tone scoring. ``get_scorer()`` returns the scorer named by EGORAS_SCORER."""
import importlib
import inspect
from typing import Optional

from ..config import settings
from .argumentation import argumentation_score
from .base import FunctionScorer, ToneScore, ToneScorer, rescaled, score_many, to_tone

__all__ = [
    "ToneScore", "ToneScorer", "FunctionScorer", "rescaled", "score_many", "to_tone",
    "argumentation_score", "get_scorer", "load_scorer", "set_scorer",
]

_scorer: Optional[ToneScorer] = None


def load_scorer(spec: str) -> ToneScorer:
    """Load "package.module:attribute". The attribute may be a class, an instance or a function."""
    if ":" not in spec:
        raise ValueError(f"EGORAS_SCORER must look like 'module:attribute', got {spec!r}")
    module_name, attr = spec.split(":", 1)
    obj = getattr(importlib.import_module(module_name), attr)
    if inspect.isclass(obj):
        obj = obj()
    if hasattr(obj, "score") and callable(obj.score):
        if not getattr(obj, "name", ""):
            try:
                obj.name = attr
            except AttributeError:
                pass
        return obj
    if callable(obj):
        return FunctionScorer(obj, name=attr)
    raise TypeError(f"{spec} is neither a scorer nor a function")


def get_scorer() -> ToneScorer:
    global _scorer
    if _scorer is None:
        _scorer = load_scorer(settings.scorer)
    return _scorer


def set_scorer(scorer: Optional[ToneScorer]) -> None:
    global _scorer
    _scorer = scorer
