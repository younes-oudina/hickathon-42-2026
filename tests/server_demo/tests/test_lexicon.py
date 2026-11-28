import json
import statistics

from app.scoring import load_scorer
from app.scoring.lexicon import QUANTILES_FILE, CalibratedWordMedianScorer, WordMedianScorer, _percentile

LEX = {"honte": (0.1, 0.8), "excellent": (0.95, 0.6), "loi": (0.6, 0.5), "voleurs": (0.2, 0.7)}


def test_post_score_is_median_of_word_scores():
    s = WordMedianScorer(LEX)
    text = "Une HONTE, cette loi : des voleurs, des voleurs !"
    words = [w for w, _, _ in s.word_values(text)]
    assert words == ["honte", "loi", "voleurs", "voleurs"]          # repeated words count each time
    v, a = s.nrc(text)
    assert v == statistics.median([0.1, 0.6, 0.2, 0.2]) and a == statistics.median([0.8, 0.5, 0.7, 0.7])
    t = s.score(text)
    assert abs(t.valence - (2 * v - 1)) < 1e-9 and t.arousal == a


def test_no_known_word_is_neutral():
    s = WordMedianScorer(LEX)
    assert s.nrc("rien de connu ici") is None
    assert s.score("rien de connu ici").valence == 0.0


def test_calibration_is_monotonic():
    q = list(range(101))
    assert _percentile(q, -5) == 0 and _percentile(q, 50) == 0.5 and _percentile(q, 500) == 1
    s = CalibratedWordMedianScorer(LEX)
    assert s.score("honte").valence < s.score("loi").valence < s.score("excellent").valence


def test_shipped_lexicon_loads_and_orders_words_sensibly():
    s = load_scorer("app.scoring.lexicon:CalibratedWordMedianScorer")
    assert len(s.lexicon) > 50000
    assert s.score("Merci, c'est un excellent compromis.").valence > 0.5
    assert s.score("C'est une honte, une catastrophe.").valence < -0.5
    check = json.loads(QUANTILES_FILE.read_text(encoding="utf-8"))["held_out_check"]
    assert check["valence"]["corr"] > 0.6
