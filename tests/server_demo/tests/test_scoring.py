import pytest

from app.scoring import FunctionScorer, ToneScore, load_scorer, rescaled, score_many, to_tone
from app.scoring.heuristic import HeuristicToneScorer


def test_heuristic_flags_hostile_text():
    s = HeuristicToneScorer()
    hot = s.score("Tous des voleurs, c'est une HONTE !!!")
    calm = s.score("Je pense que l'amendement est utile, car il protège les petits budgets.")
    assert hot.valence < 0 and hot.arousal > 0.65
    assert calm.valence >= 0 and calm.arousal < 0.5


def test_to_tone_accepts_dict_tuple_and_clips():
    assert to_tone({"valence": 2, "arousal": -1}) == ToneScore(1.0, 0.0)
    assert to_tone((-0.5, 0.4)) == ToneScore(-0.5, 0.4)
    with pytest.raises(TypeError):
        to_tone("nope")


def test_load_scorer_from_class_function_and_instance():
    assert load_scorer("app.scoring.heuristic:HeuristicToneScorer").name == "heuristic-v0"
    f = load_scorer("tests.fake_model:predict")
    assert isinstance(f, FunctionScorer) and f.score("x") == ToneScore(-0.2, 0.7)
    assert load_scorer("tests.fake_model:MODEL").score("x") == ToneScore(0.5, 0.5)


def test_batch_is_used_when_available():
    m = load_scorer("tests.fake_model:BatchModel")
    assert score_many(m, ["a", "b"]) == [ToneScore(0.1, 0.1), ToneScore(0.1, 0.1)]
    assert m.batches == 1


def test_rescaled_sam_scale():
    sam = FunctionScorer(lambda t: (9, 1))   # SAM 1..9 scale: max valence, min arousal
    assert rescaled(sam, (1, 9), (1, 9)).score("x") == ToneScore(1.0, 0.0)
