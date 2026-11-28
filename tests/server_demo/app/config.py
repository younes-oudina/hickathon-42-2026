"""Runtime settings, read from environment variables (all optional)."""
import os
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent.parent


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


class Settings:
    def __init__(self) -> None:
        # SQLite file next to the server by default. Any SQLAlchemy URL works (e.g. Postgres).
        self.db_url = _env("EGORAS_DB_URL", f"sqlite:///{SERVER_DIR / 'egoras.db'}")
        # "module:attribute" of the valence/arousal scorer. See app/scoring/base.py.
        self.scorer = _env("EGORAS_SCORER", "app.scoring.lexicon:CalibratedWordMedianScorer")
        # Static frontend served at "/" (the existing demo). Empty string disables it.
        self.frontend_dir = _env("EGORAS_FRONTEND_DIR", str(SERVER_DIR.parent / "demo_egoras"))
        # Seed the demo content when the database is empty.
        self.seed_on_start = _env("EGORAS_SEED_ON_START", "1") == "1"
        # Token for /api/admin/* endpoints (media accounts, agenda import, rescoring).
        self.admin_token = _env("EGORAS_ADMIN_TOKEN", "dev-admin-token")
        # Community notes: minimum ratings before a note can be shown.
        self.note_min_ratings = int(_env("EGORAS_NOTE_MIN_RATINGS", "4"))


settings = Settings()
