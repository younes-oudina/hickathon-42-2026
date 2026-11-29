"""Word-median model: the valence and arousal of a post are the MEDIANS of the valence and
arousal of its words.

Where the word values come from (``lexicon_fr.tsv``, 71k French words, NRC 0..1 scale)
-----------------------------------------------------------------------------------------
data/ has no word list: it gives, for every speech, aggregates of the NRC VAD lexicon
(nrc_V_median, nrc_A_median, ...). Those were computed upstream on an English translation of
the speeches (e.g. the one-word speech "Merci" counts 2 lexicon hits, "Effectivement" 3), so
the exact French->value mapping cannot be read back. Instead, tools/build_lexicon.py learns a
value per French word from ~1.2M speeches in data/ (ridge regression of the speech medians
on its words). On 20,000 held-out short speeches, the median of these word values correlates
0.67 (valence) and 0.58 (arousal) with the dataset's own medians. Function words ("le",
"pas", ...) are not in the lexicon, so negation is not handled.

Two scorers
-----------
- ``WordMedianScorer``: the raw spec. Median on the 0..1 scale, valence mapped to -1..1.
- ``CalibratedWordMedianScorer`` (default): same medians, then mapped through their
  percentiles on the dataset (lexicon_fr_quantiles.json). Medians of words are always
  close to neutral (90 % of speeches have a valence median between 0.46 and 0.63), so
  without this almost every post would sit at the same spot of the tone zone. The mapping is
  monotonic: it changes the scale, not the order.
"""
import bisect
import json
import re
import statistics
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .base import ToneScore

HERE = Path(__file__).parent
LEXICON_FILE = HERE / "lexicon_fr.tsv"
QUANTILES_FILE = HERE / "lexicon_fr_quantiles.json"
TOKEN = re.compile(r"[a-zà-öø-ÿœæ]+")


def load_lexicon(path: Path = LEXICON_FILE) -> Dict[str, Tuple[float, float]]:
    lex: Dict[str, Tuple[float, float]] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("word\t"):
                continue
            word, v, a = line.rstrip("\n").split("\t")[:3]
            lex[word] = (float(v), float(a))
    return lex


class WordMedianScorer:
    name = "word-median-v1"

    def __init__(self, lexicon: Optional[Dict[str, Tuple[float, float]]] = None) -> None:
        self.lexicon = lexicon if lexicon is not None else load_lexicon()

    def word_values(self, text: str) -> List[Tuple[str, float, float]]:
        """Known words of the text (repeated words count each time), with their (valence, arousal)."""
        return [(w, *self.lexicon[w]) for w in TOKEN.findall(text.lower()) if w in self.lexicon]

    def nrc(self, text: str) -> Optional[Tuple[float, float]]:
        """Median (valence, arousal) on the dataset's 0..1 scale, or None if no word is known."""
        hits = self.word_values(text)
        if not hits:
            return None
        return statistics.median(v for _, v, _ in hits), statistics.median(a for _, _, a in hits)

    def score(self, text: str) -> ToneScore:
        r = self.nrc(text)
        if r is None:
            return ToneScore(0.0, 0.5)
        return ToneScore(2 * r[0] - 1, r[1]).clipped()


def _percentile(q: List[float], x: float) -> float:
    """Position of x in the quantile table q (101 values), as 0..1, linearly interpolated."""
    if x <= q[0]:
        return 0.0
    if x >= q[-1]:
        return 1.0
    i = bisect.bisect_right(q, x) - 1
    lo, hi = q[i], q[i + 1]
    frac = 0.0 if hi == lo else (x - lo) / (hi - lo)
    return (i + frac) / (len(q) - 1)


class CalibratedWordMedianScorer(WordMedianScorer):
    name = "word-median-calibrated-v1"

    def __init__(self, lexicon=None, quantiles_path: Path = QUANTILES_FILE) -> None:
        super().__init__(lexicon)
        q = json.loads(Path(quantiles_path).read_text(encoding="utf-8"))
        self.qv, self.qa = q["valence"], q["arousal"]

    def score(self, text: str) -> ToneScore:
        r = self.nrc(text)
        if r is None:
            return ToneScore(0.0, 0.5)
        return ToneScore(2 * _percentile(self.qv, r[0]) - 1, _percentile(self.qa, r[1])).clipped()
