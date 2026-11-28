"""Admin and research endpoints: media accounts, new egoras, rescoring, the pitch experiment."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from .. import gauge as gauge_mod, ranking, services
from ..auth import issue_token, require_admin
from ..db import get_session
from ..models import Category, Egora, Post, User
from ..schemas import EgoraIn, MediaIn
from ..scoring import argumentation_score, get_scorer, score_many

router = APIRouter(prefix="/api")


@router.post("/admin/media", tags=["admin"], dependencies=[Depends(require_admin)])
def create_media(body: MediaIn, session: Session = Depends(get_session)):
    """Create a labelled media account. It follows the same ranking rules as everyone."""
    if session.exec(select(User).where(User.pseudo == body.name)).first():
        raise HTTPException(409, "Name already taken.")
    user = User(pseudo=body.name, is_media=True)
    token = issue_token(user)
    session.add(user)
    session.commit()
    return {"pseudo": user.pseudo, "is_media": True, "token": token}


@router.post("/admin/egoras", tags=["admin"], dependencies=[Depends(require_admin)])
def create_egora(body: EgoraIn, session: Session = Depends(get_session)):
    if not session.get(Category, body.category_id):
        raise HTTPException(400, "Unknown category.")
    if session.get(Egora, body.id):
        raise HTTPException(409, "Egora id already exists.")
    e = Egora(**body.model_dump())
    session.add(e)
    session.commit()
    return e


def rescore_all(session: Session) -> int:
    """Re-run the current scorer on every post (use it when the real model lands)."""
    scorer = get_scorer()
    posts = session.exec(select(Post)).all()
    tones = score_many(scorer, [p.text for p in posts])
    for p, t in zip(posts, tones):
        p.valence, p.arousal, p.args = t.valence, t.arousal, argumentation_score(p.text)
        p.scorer = getattr(scorer, "name", "scorer")
        session.add(p)
    session.commit()
    return len(posts)


@router.post("/admin/rescore", tags=["admin"], dependencies=[Depends(require_admin)])
def admin_rescore(session: Session = Depends(get_session)):
    return {"rescored": rescore_all(session), "scorer": getattr(get_scorer(), "name", "")}


@router.get("/stats/compare", tags=["research"])
def compare_feeds(top: int = Query(20, ge=1, le=500), category: Optional[str] = None,
                  session: Session = Depends(get_session)):
    """The pitch number: top-N of the engagement feed vs the Egoras feed, on the same posts."""
    stmt = select(Post).where(Post.parent_id == None)  # noqa: E711
    if category:
        stmt = stmt.where(Post.egora_id.in_([e.id for e in session.exec(select(Egora).where(Egora.category_id == category))]))
    posts = list(session.exec(stmt).all())

    def summary(mode: str) -> dict:
        items = services.ranked_feed(session, posts, mode, None)["top"][:top]
        n = len(items) or 1
        return {
            "posts": len(items),
            "avg_heat": round(sum(p["tone"]["heat"] for p in items) / n, 3),
            "share_heated": round(sum(1 for p in items if p["tone"]["heat"] > 0.5) / n, 3),
            "avg_args": round(sum(p["args"] for p in items) / n, 3),
            "camps_represented": len({gauge_mod.camp_of(p["gauge"]) for p in items if p["gauge"] is not None}),
            "avg_bridging": round(sum(p["bridging"] for p in items) / n, 3),
        }

    classic, egoras = summary("classic"), summary("egoras")
    drop = (1 - egoras["avg_heat"] / classic["avg_heat"]) if classic["avg_heat"] else 0.0
    return {"top": top, "classic": classic, "egoras": egoras, "heat_reduction": round(drop, 3),
            "weights": ranking.WEIGHTS}
