import os

# In-memory database, no static frontend, before the app is imported.
os.environ["EGORAS_DB_URL"] = "sqlite://"
os.environ["EGORAS_FRONTEND_DIR"] = ""
os.environ["EGORAS_ADMIN_TOKEN"] = "test-admin"
# API tests use the small rule-based scorer so ranking expectations stay fixed;
# the word-median model has its own tests (test_lexicon.py).
os.environ["EGORAS_SCORER"] = "app.scoring.heuristic:HeuristicToneScorer"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

from app import db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client():
    engine = db.make_engine("sqlite://")
    db.set_engine(engine)
    with TestClient(create_app()) as c:   # lifespan creates tables and seeds
        yield c
    SQLModel.metadata.drop_all(engine)


def new_user(client, pseudo=None):
    r = client.post("/api/auth/anonymous", json={"pseudo": pseudo} if pseudo else {})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
