"""Public API: accounts, categories, egoras, feeds, posts, votes, positions, notes, tone."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from .. import bridging, diversity, gauge as gauge_mod, ranking, services
from ..config import settings
from ..auth import current_user, issue_token, optional_user, random_pseudo
from ..db import get_session
from ..models import Ad, Category, CommunityNote, Egora, NoteRating, Position, Post, User, Vote, utcnow
from ..schemas import Mode, AnonymousIn, NoteIn, NoteRatingIn, PositionIn, PostIn, ScoreIn, VoteIn
from ..scoring import get_scorer

router = APIRouter(prefix="/api")


# ---------- accounts ----------

@router.post("/auth/anonymous", tags=["accounts"])
def create_anonymous(body: AnonymousIn = AnonymousIn(), session: Session = Depends(get_session)):
    """Create a pseudonymous account. Keep the token: it is the only way to log back in."""
    pseudo = body.pseudo or random_pseudo(session)
    if session.exec(select(User).where(User.pseudo == pseudo)).first():
        raise HTTPException(409, "Pseudo already taken.")
    user = User(pseudo=pseudo)
    token = issue_token(user)
    session.add(user)
    session.commit()
    return {"pseudo": user.pseudo, "token": token}


@router.get("/me", tags=["accounts"])
def me(user: User = Depends(current_user), session: Session = Depends(get_session)):
    positions = {p.egora_id: p.gauge for p in session.exec(select(Position).where(Position.user_id == user.id))}
    return {"pseudo": user.pseudo, "is_media": user.is_media, "positions": positions}


# ---------- browse ----------

@router.get("/categories", tags=["browse"])
def categories(session: Session = Depends(get_session)):
    return session.exec(select(Category).order_by(Category.position)).all()


def _egora_out(session: Session, e: Egora) -> dict:
    d = e.model_dump(exclude={"seed_pour", "seed_contre", "seed_abs"})
    d.update(services.stance_split(session, e))
    return d


@router.get("/egoras", tags=["browse"])
def list_egoras(category: Optional[str] = None, q: Optional[str] = None, session: Session = Depends(get_session)):
    stmt = select(Egora).order_by(Egora.position)
    if category:
        stmt = stmt.where(Egora.category_id == category)
    egoras = session.exec(stmt).all()
    if q:
        ql = q.lower()
        egoras = [e for e in egoras if ql in (e.title + " " + e.description + " " + e.question).lower()]
    return [_egora_out(session, e) for e in egoras]


def _get_egora(session: Session, egora_id: str) -> Egora:
    e = session.get(Egora, egora_id)
    if not e:
        raise HTTPException(404, "Egora not found.")
    return e


@router.get("/egoras/{egora_id}", tags=["browse"])
def get_egora(egora_id: str, session: Session = Depends(get_session)):
    return _egora_out(session, _get_egora(session, egora_id))


@router.get("/egoras/{egora_id}/feed", tags=["feeds"])
def egora_feed(egora_id: str, mode: Mode = "egoras",
               session: Session = Depends(get_session), viewer: Optional[User] = Depends(optional_user)):
    """Top-level posts of one egora. mode=egoras (bridging ranking), classic (engagement), chrono."""
    _get_egora(session, egora_id)
    posts = session.exec(select(Post).where(Post.egora_id == egora_id, Post.parent_id == None)).all()  # noqa: E711
    return services.ranked_feed(session, list(posts), mode, viewer)


@router.get("/feed", tags=["feeds"])
def home_feed(category: Optional[str] = None, mode: Mode = "egoras",
              limit: int = Query(50, le=200),
              session: Session = Depends(get_session), viewer: Optional[User] = Depends(optional_user)):
    """Home feed across egoras (optionally one category)."""
    stmt = select(Post).where(Post.parent_id == None)  # noqa: E711
    if category:
        ids = [e.id for e in session.exec(select(Egora).where(Egora.category_id == category))]
        stmt = stmt.where(Post.egora_id.in_(ids))
    feed = services.ranked_feed(session, list(session.exec(stmt).all()), mode, viewer)
    feed["top"] = feed["top"][:limit]
    return feed


@router.get("/egoras/{egora_id}/thermometer", tags=["feeds"])
def egora_thermometer(egora_id: str, session: Session = Depends(get_session)):
    """Average tone-zone score of the debate (1 = all posts in the recommended zone), overall and per hour over the last 24 h."""
    return services.thermometer(session, _get_egora(session, egora_id))


@router.get("/egoras/{egora_id}/best-arguments", tags=["feeds"])
def best_arguments(egora_id: str, session: Session = Depends(get_session)):
    """Best-ranked post for each side of the gauge (contre < -20, undecided, pour > 20):
    show the strongest argument of the other side, not the worst."""
    _get_egora(session, egora_id)
    posts = session.exec(select(Post).where(Post.egora_id == egora_id, Post.parent_id == None)).all()  # noqa: E711
    feed = services.ranked_feed(session, list(posts), "egoras", None)
    best = {}
    for p in sorted(feed["top"], key=lambda x: -x["score"]):   # highest relevance per side, not MMR order
        if p["stance"] and p["stance"] not in best:
            best[p["stance"]] = p
    return best


# ---------- positions (gauge) ----------

def _upsert_position(session: Session, user: User, egora_id: str, g: int) -> Position:
    pos = session.exec(select(Position).where(Position.user_id == user.id, Position.egora_id == egora_id)).first()
    if pos:
        pos.gauge, pos.updated_at = g, utcnow()
    else:
        pos = Position(user_id=user.id, egora_id=egora_id, gauge=g)
    session.add(pos)
    return pos


@router.put("/egoras/{egora_id}/position", tags=["participate"])
def set_position(egora_id: str, body: PositionIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """Place yourself on the gauge: -100 fully contre, 0 undecided, +100 fully pour. Change it any time."""
    _get_egora(session, egora_id)
    pos = _upsert_position(session, user, egora_id, body.gauge)
    session.commit()
    return {"egora_id": egora_id, "gauge": pos.gauge, "label": gauge_mod.label(pos.gauge), "camp": gauge_mod.camp_of(pos.gauge)}


# ---------- posts ----------

def _create_post(session: Session, user: User, egora_id: str, body: PostIn, parent_id: Optional[int] = None) -> dict:
    g = body.gauge
    if g is not None:
        _upsert_position(session, user, egora_id, g)
    else:
        pos = session.exec(select(Position).where(Position.user_id == user.id, Position.egora_id == egora_id)).first()
        g = pos.gauge if pos else None
    valence, arousal, args, scorer_name = services.score_text(body.text)
    post = Post(egora_id=egora_id, author_id=user.id, parent_id=parent_id, gauge=g, stance=gauge_mod.stance_of(g),
                text=body.text, valence=valence, arousal=arousal, args=args, scorer=scorer_name)
    session.add(post)
    session.commit()
    session.refresh(post)
    stats = services.compute_stats(session, [post])[post.id]
    out = services.serialize(post, stats, user, "egoras")
    out["mirror"] = ranking.mirror(valence, arousal, args, len(body.text))
    return out


@router.post("/egoras/{egora_id}/posts", status_code=201, tags=["participate"])
def create_post(egora_id: str, body: PostIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """Publish. Never blocked: the tone only affects how much the post is pushed."""
    _get_egora(session, egora_id)
    return _create_post(session, user, egora_id, body)


def _get_post(session: Session, post_id: int) -> Post:
    p = session.get(Post, post_id)
    if not p:
        raise HTTPException(404, "Post not found.")
    return p


@router.get("/posts/{post_id}", tags=["browse"])
def get_post(post_id: int, session: Session = Depends(get_session), viewer: Optional[User] = Depends(optional_user)):
    return _single(session, _get_post(session, post_id), viewer)


def _single(session: Session, p: Post, viewer: Optional[User]) -> dict:
    feed = services.ranked_feed(session, [p], "egoras", viewer)
    return (feed["top"] or feed["not_boosted"])[0]


@router.get("/posts/{post_id}/replies", tags=["feeds"])
def replies(post_id: int, mode: Mode = "egoras",
            session: Session = Depends(get_session), viewer: Optional[User] = Depends(optional_user)):
    _get_post(session, post_id)
    posts = session.exec(select(Post).where(Post.parent_id == post_id)).all()
    return services.ranked_feed(session, list(posts), mode, viewer)


@router.post("/posts/{post_id}/replies", status_code=201, tags=["participate"])
def reply(post_id: int, body: PostIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    parent = _get_post(session, post_id)
    return _create_post(session, user, parent.egora_id, body, parent_id=parent.id)


@router.put("/posts/{post_id}/agreement", tags=["participate"])
def set_agreement(post_id: int, body: VoteIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """Agreement gauge on a post (-100 .. +100). Counted toward bridging once you have a position in the egora.
    Totals are never shown to anyone."""
    p = _get_post(session, post_id)
    existing = session.exec(select(Vote).where(Vote.user_id == user.id, Vote.post_id == p.id)).first()
    if existing:
        existing.value = body.agreement / 100
    else:
        existing = Vote(user_id=user.id, post_id=p.id, value=body.agreement / 100)
    session.add(existing)
    session.commit()
    has_position = session.exec(select(Position).where(Position.user_id == user.id, Position.egora_id == p.egora_id)).first() is not None
    return {"post_id": p.id, "my_agreement": body.agreement, "counts_for_bridging": has_position}


@router.delete("/posts/{post_id}/agreement", tags=["participate"])
def clear_agreement(post_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    existing = session.exec(select(Vote).where(Vote.user_id == user.id, Vote.post_id == post_id)).first()
    if existing:
        session.delete(existing)
        session.commit()
    return {"post_id": post_id, "my_agreement": None}


# ---------- community notes ----------

@router.post("/posts/{post_id}/notes", status_code=201, tags=["community notes"])
def add_note(post_id: int, body: NoteIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    p = _get_post(session, post_id)
    note = CommunityNote(post_id=p.id, author_id=user.id, text=body.text)
    session.add(note)
    session.commit()
    session.refresh(note)
    return {"id": note.id, "post_id": p.id, "text": note.text, "status": "needs_more_ratings"}


@router.get("/posts/{post_id}/notes", tags=["community notes"])
def list_notes(post_id: int, session: Session = Depends(get_session)):
    """All proposed notes with their status, so anyone can help rate them."""
    p = _get_post(session, post_id)
    camps = services.camps_by_egora(session, [p.egora_id])[p.egora_id]
    out = []
    for n in session.exec(select(CommunityNote).where(CommunityNote.post_id == p.id)):
        rs = session.exec(select(NoteRating).where(NoteRating.note_id == n.id)).all()
        st = bridging.note_status(((camps.get(r.user_id), r.helpful) for r in rs), settings.note_min_ratings)
        out.append({"id": n.id, "text": n.text, "status": st.status, "helpful_camps": st.camps, "ratings": st.ratings})
    return out


@router.put("/notes/{note_id}/rating", tags=["community notes"])
def rate_note(note_id: int, body: NoteRatingIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    note = session.get(CommunityNote, note_id)
    if not note:
        raise HTTPException(404, "Note not found.")
    r = session.exec(select(NoteRating).where(NoteRating.user_id == user.id, NoteRating.note_id == note_id)).first()
    if r:
        r.helpful = body.helpful
    else:
        r = NoteRating(user_id=user.id, note_id=note_id, helpful=body.helpful)
    session.add(r)
    session.commit()
    return {"note_id": note_id, "helpful": body.helpful}


# ---------- tone ----------

@router.post("/score", tags=["tone"])
def score(body: ScoreIn):
    """The 'mirror': tone of a draft before publishing. Same scorer as for posts."""
    valence, arousal, args, name = services.score_text(body.text)
    return {"valence": valence, "arousal": arousal, "args": args, "zone": diversity.zone_score(valence, arousal),
            "scorer": name, "mirror": ranking.mirror(valence, arousal, args, len(body.text.strip()))}


@router.get("/scorer", tags=["tone"])
def scorer_info():
    s = get_scorer()
    return {"name": getattr(s, "name", type(s).__name__), "class": type(s).__module__ + "." + type(s).__name__}


# ---------- ads ----------

@router.get("/ads", tags=["browse"])
def ads(category: Optional[str] = None, session: Session = Depends(get_session)):
    """Contextual ads: chosen by category only. No profiling; the ranking never sees them."""
    rows = session.exec(select(Ad)).all()
    if category:
        rows = [a for a in rows if category in a.categories.split(",")]
    return rows
