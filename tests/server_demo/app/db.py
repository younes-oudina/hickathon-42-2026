from typing import Iterator, Optional

from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from .config import settings

_engine: Optional[Engine] = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = make_engine(settings.db_url)
    return _engine


def make_engine(url: str) -> Engine:
    kwargs = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            from sqlalchemy.pool import StaticPool
            kwargs["poolclass"] = StaticPool
    return create_engine(url, **kwargs)


def set_engine(engine: Engine) -> None:
    """Used by tests to swap in an in-memory database."""
    global _engine
    _engine = engine


def init_db() -> None:
    from . import models  # noqa: F401  (registers the tables)
    engine = get_engine()
    from sqlalchemy import inspect
    insp = inspect(engine)
    if insp.has_table("position") and "gauge" not in {c["name"] for c in insp.get_columns("position")}:
        raise RuntimeError(
            "This database was created before the position gauge existed. "
            "Reset it once with:  python -m app.cli seed --reset   (or delete egoras.db)")
    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
