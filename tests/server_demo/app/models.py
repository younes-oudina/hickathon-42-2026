"""Database tables.

Design rules taken from the Egoras plan:
- Pseudonyms only: no real name or e-mail is ever stored.
- Nothing is deleted: there is no delete for posts. Heated posts are simply not boosted.
- Like/dislike counts are hidden: votes are stored, but the API only returns your own vote.
"""
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel, UniqueConstraint


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(dt: datetime) -> datetime:
    """SQLite may hand back naive datetimes depending on the driver version: treat them as UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


STANCES = ("pour", "contre", "abs")


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    pseudo: str = Field(index=True, unique=True)
    token_hash: Optional[str] = Field(default=None, index=True)
    is_media: bool = False          # labelled media account, same ranking rules as everyone
    is_seed: bool = False           # simulated demo user
    created_at: datetime = Field(default_factory=utcnow)


class Category(SQLModel, table=True):
    id: str = Field(primary_key=True)        # "politique", "demogora", ...
    label: str
    icon: str = ""
    position: int = 0


class AgendaItem(SQLModel, table=True):
    """Demogora: one item of the day's parliamentary agenda."""
    id: str = Field(primary_key=True)
    date: str = Field(index=True)            # ISO date "2026-11-28"
    date_label: str = ""
    seance: str = ""
    time: str = ""
    title: str
    stage: str = ""
    source_url: str = ""
    position: int = 0


class Egora(SQLModel, table=True):
    """A feed about one precise topic: a law, a film, a question, or one amendment (Demogora)."""
    id: str = Field(primary_key=True)
    category_id: str = Field(foreign_key="category.id", index=True)
    kind: str = "Question"                   # "Loi", "Film", "Amendement n° 12", ...
    title: str
    description: str = ""
    question: str = ""                       # the statement people are pour/contre
    members_hint: int = 0                    # seeded audience size (display only)
    seed_pour: int = 0                       # seeded past positions, added to real ones
    seed_contre: int = 0
    seed_abs: int = 0
    agenda_item_id: Optional[str] = Field(default=None, foreign_key="agendaitem.id", index=True)
    article: str = ""                        # Demogora: "Article 3"
    position: int = 0
    created_at: datetime = Field(default_factory=utcnow)


class Position(SQLModel, table=True):
    """A user's position on an egora's question, on the gauge -100 (contre) .. +100 (pour).
    Its bucket (see app/gauge.py) is the user's 'camp' for bridging."""
    __table_args__ = (UniqueConstraint("user_id", "egora_id"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    egora_id: str = Field(foreign_key="egora.id", index=True)
    gauge: int                               # -100 (fully contre) .. 0 (undecided) .. +100 (fully pour)
    updated_at: datetime = Field(default_factory=utcnow)


class Post(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    egora_id: str = Field(foreign_key="egora.id", index=True)
    author_id: int = Field(foreign_key="user.id", index=True)
    parent_id: Optional[int] = Field(default=None, foreign_key="post.id", index=True)
    gauge: Optional[int] = None              # author's position gauge when posting
    stance: Optional[str] = None             # 3-way summary of that gauge (pour | contre | abs)
    text: str
    # Tone, from the pluggable scorer (valence -1..1, arousal 0..1).
    valence: float = 0.0
    arousal: float = 0.0
    scorer: str = ""                         # which scorer produced the values
    args: float = 0.0                        # argumentation score 0..1
    seed_engagement: int = 0                 # simulated likes/shares for the "classic" comparison feed
    created_at: datetime = Field(default_factory=utcnow, index=True)


class Vote(SQLModel, table=True):
    """Agreement gauge on a post, stored as -1 .. +1 (-100 .. +100 in the API). Counts are never shown."""
    __table_args__ = (UniqueConstraint("user_id", "post_id"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    post_id: int = Field(foreign_key="post.id", index=True)
    value: float                             # -1 (strongly disagree) .. +1 (strongly agree)
    created_at: datetime = Field(default_factory=utcnow)


class CommunityNote(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    post_id: int = Field(foreign_key="post.id", index=True)
    author_id: int = Field(foreign_key="user.id")
    text: str
    created_at: datetime = Field(default_factory=utcnow)


class NoteRating(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("user_id", "note_id"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    note_id: int = Field(foreign_key="communitynote.id", index=True)
    helpful: bool
    created_at: datetime = Field(default_factory=utcnow)


class Ad(SQLModel, table=True):
    """Contextual ads: picked by category only, never by user profile, never seen by the ranking."""
    id: Optional[int] = Field(default=None, primary_key=True)
    brand: str
    text: str
    tag: str = ""
    categories: str = ""                     # comma-separated category ids
