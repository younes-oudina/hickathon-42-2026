"""Admin and research endpoints: media accounts, new egoras, rescoring, the pitch experiment."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from .. import diversity, gauge as gauge_mod, services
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
                  per_egora_top: int = Query(5, ge=1, le=50),
                  session: Session = Depends(get_session)):
    """The pitch numbers: top-N of the engagement feed vs the Egoras feed (tone zone + opinion
    diversity), on the same posts. Metrics in diversity.list_metrics."""
    stmt = select(Post).where(Post.parent_id == None)  # noqa: E711
    if category:
        stmt = stmt.where(Post.egora_id.in_([e.id for e in session.exec(select(Egora).where(Egora.category_id == category))]))
    posts = list(session.exec(stmt).all())

    def to_item(p: dict) -> diversity.Item:
        return diversity.Item(p["tone"]["valence"], p["tone"]["arousal"], p["args"], p["bridging"], p["age_hours"], p["gauge"])

    def summary(mode: str, ps: list, n_top: int) -> dict:
        items = services.ranked_feed(session, ps, mode, None)["top"][:n_top]
        n = len(items) or 1
        out = {
            "posts": len(items),
            "share_off_zone": round(sum(1 for p in items if p["tone"]["zone"] < diversity.ZONE_GATE) / n, 3),
        }
        out.update(diversity.list_metrics([to_item(p) for p in items]))
        return out

    modes = ("classic", "egoras")
    res = {m: summary(m, posts, top) for m in modes}

    # Per egora (what a user actually sees in one feed): mean of each metric over the egoras' top 5
    by_egora: dict = {}
    for p in posts:
        by_egora.setdefault(p.egora_id, []).append(p)
    feeds = [ps for ps in by_egora.values() if len(ps) >= 3]
    per_egora = {}
    for m in modes:
        rows = [summary(m, ps, per_egora_top) for ps in feeds]
        keys = [k for k in rows[0] if k != "posts"] if rows else []
        per_egora[m] = {k: round(sum(r[k] for r in rows) / len(rows), 3) for k in keys}
    return {"top": top, **res,
            "per_egora": {"top": per_egora_top, "egoras_compared": len(feeds), **per_egora},
            "weights": {"quality": {"bridging": diversity.W_BRIDGING, "args": diversity.W_ARGS, "fresh": diversity.W_FRESH},
                        "mmr_lambda": diversity.MMR_LAMBDA}}
