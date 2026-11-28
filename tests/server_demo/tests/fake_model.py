"""Stand-ins for the team's model, used to test the plug-in mechanism."""
from app.scoring import ToneScore


def predict(text):
    return {"valence": -0.2, "arousal": 0.7}


class _Model:
    name = "fake"

    def score(self, text):
        return ToneScore(0.5, 0.5)


MODEL = _Model()


class BatchModel:
    name = "batch"

    def __init__(self):
        self.batches = 0

    def score(self, text):
        raise AssertionError("score_batch should be used")

    def score_batch(self, texts):
        self.batches += 1
        return [(0.1, 0.1) for _ in texts]
