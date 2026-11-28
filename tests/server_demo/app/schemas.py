from typing import List, Literal, Optional

from pydantic import BaseModel, Field

Mode = Literal["egoras", "classic", "chrono"]


class AnonymousIn(BaseModel):
    pseudo: Optional[str] = Field(default=None, min_length=3, max_length=40, description="Leave empty for a random pseudonym.")


class MediaIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)


class ScoreIn(BaseModel):
    text: str = Field(max_length=5000)


class PositionIn(BaseModel):
    gauge: int = Field(ge=-100, le=100, description="-100 fully contre, 0 undecided, +100 fully pour.")


class PostIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    gauge: Optional[int] = Field(default=None, ge=-100, le=100, description="Your position gauge. Defaults to your current position in the egora.")


class VoteIn(BaseModel):
    agreement: int = Field(ge=-100, le=100, description="-100 strongly disagree .. 0 neutral .. +100 strongly agree.")


class NoteIn(BaseModel):
    text: str = Field(min_length=10, max_length=1000)


class NoteRatingIn(BaseModel):
    helpful: bool


class EgoraIn(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9-]{3,60}$")
    category_id: str
    kind: str = "Question"
    title: str
    description: str = ""
    question: str = ""


class AmendmentIn(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9-]{3,60}$")
    num: str                       # "Amendement n° 12"
    article: str = ""
    summary: str


class AgendaItemIn(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9-]{3,60}$")
    time: str = ""
    title: str
    stage: str = ""
    source_url: str = ""
    amendments: List[AmendmentIn] = []


class AgendaIn(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    date_label: str = ""
    seance: str = ""
    items: List[AgendaItemIn]
