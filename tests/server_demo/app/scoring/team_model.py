"""TEMPLATE: where the team's valence/arousal model plugs in.

When the model is ready:
  1. Fill in ``TeamToneScorer`` below (load the model once in __init__, predict in score).
  2. Start the server with:   EGORAS_SCORER=app.scoring.team_model:TeamToneScorer uvicorn app.main:app
  3. Re-score existing posts:  EGORAS_SCORER=app.scoring.team_model:TeamToneScorer python -m app.cli rescore

Open question from the plan (§8, question 3): the Task 1 model is trained on the
300+ numeric features of the dataset, not on raw text. For new posts, ``score``
must compute those features from the text (or the team trains a text model).
"""
from .base import ToneScore


class TeamToneScorer:
    name = "team-model-v0"

    def __init__(self) -> None:
        # e.g. import joblib; self.model = joblib.load("path/to/model.pkl")
        self.model = None

    def score(self, text: str) -> ToneScore:
        if self.model is None:
            raise NotImplementedError("Load the team's model in TeamToneScorer.__init__ (app/scoring/team_model.py).")
        # features = extract_features(text)
        # valence, arousal = self.model.predict([features])[0]
        # return ToneScore(valence, arousal)        # valence in [-1, 1], arousal in [0, 1]
        raise NotImplementedError

    # Optional, faster for `rescore`:
    # def score_batch(self, texts): return [ToneScore(v, a) for v, a in self.model.predict(...)]
