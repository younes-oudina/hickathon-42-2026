"""Read-side logic shared by the routers: per-post stats, serialization, ranking."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Tuple

from sqlmodel import Session, select

from . import bridging, diversity, gauge as gauge_mod, ranking
from .config import settings
from .models import CommunityNote, Egora, NoteRating, Position, Post, User, Vote, as_utc, utcnow
from .scoring import argumentation_score, get_scorer, to_tone

MODES = ("egoras", "classic", "chrono")


@dataclass
class PostStats:
    bridging: float
    camps: int
    engagement: int
    reply_count: int
    note: Optional[dict]


def age_hours(created_at: datetime, now: Optional[datetime] = None) -> float:
    now = now or utcnow()
    return max(0.0, (as_utc(now) - as_utc(created_at)).total_seconds() / 3600)


def score_text(text: str) -> Tuple[float, float, float, str]:
    scorer = get_scorer()
    tone = to_tone(scorer.score(text))
    return tone.valence, tone.arousal, argumentation_score(text), getattr(scorer, "name", "scorer")


def camps_by_egora(session: Session, egora_ids: Iterable[str]) -> Dict[str, Dict[int, str]]:
    ids = list(set(egora_ids))
    out: Dict[str, Dict[int, str]] = defaultdict(dict)
    if not ids:
        return out
    for pos in session.exec(select(Position).where(Position.egora_id.in_(ids))):
        out[pos.egora_id][pos.user_id] = gauge_mod.camp_of(pos.gauge)
    return out


def compute_stats(session: Session, posts: List[Post]) -> Dict[int, PostStats]:
    if not posts:
        return {}
    ids = [p.id for p in posts]
    camps = camps_by_egora(session, [p.egora_id for p in posts])
    egora_of = {p.id: p.egora_id for p in posts}

    votes: Dict[int, List[Tuple[Optional[str], int]]] = defaultdict(list)
    for v in session.exec(select(Vote).where(Vote.post_id.in_(ids))):
        votes[v.post_id].append((camps[egora_of[v.post_id]].get(v.user_id), v.value))

    replies: Dict[int, int] = defaultdict(int)
    for r in session.exec(select(Post.parent_id).where(Post.parent_id.in_(ids))):
        replies[r] += 1

    notes: Dict[int, List[CommunityNote]] = defaultdict(list)
    for n in session.exec(select(CommunityNote).where(CommunityNote.post_id.in_(ids))):
        notes[n.post_id].append(n)
    note_ids = [n.id for ns in notes.values() for n in ns]
    ratings: Dict[int, List[Tuple[int, bool]]] = defaultdict(list)
    if note_ids:
        for r in session.exec(select(NoteRating).where(NoteRating.note_id.in_(note_ids))):
            ratings[r.note_id].append((r.user_id, r.helpful))

    out: Dict[int, PostStats] = {}
    for p in posts:
        b = bridging.bridging_from_votes(votes[p.id])
        shown = None
        for n in notes[p.id]:
            st = bridging.note_status(((camps[p.egora_id].get(u), h) for u, h in ratings[n.id]), settings.note_min_ratings)
            if st.status == "helpful" and (shown is None or st.camps > shown["camps"]):
                shown = {"id": n.id, "text": n.text, "camps": st.camps,
                         "raters": f"Jugée utile par des contributeurs de {st.camps} camps différents"}
        out[p.id] = PostStats(
            bridging=b.bridging, camps=b.camps,
            engagement=p.seed_engagement + len(votes[p.id]) + 2 * replies[p.id],
            reply_count=replies[p.id], note=shown,
        )
    return out


def rank_input(p: Post, s: PostStats, now: Optional[datetime] = None) -> ranking.RankInput:
    return ranking.RankInput(p.valence, p.arousal, p.args, s.bridging, age_hours(p.created_at, now), s.engagement)


def item(p: Post, s: PostStats, now: Optional[datetime] = None) -> diversity.Item:
    return diversity.Item(p.valence, p.arousal, p.args, s.bridging, age_hours(p.created_at, now), p.gauge)


def serialize(p: Post, s: PostStats, author: User, mode: str, my_vote: Optional[int] = None, now: Optional[datetime] = None,
              new_camp_label: Optional[str] = None) -> dict:
    ri = rank_input(p, s, now)
    it = item(p, s, now)
    score, boosted = diversity.relevance(it), not diversity.gated_out(it)
    if mode == "egoras":
        why = diversity.why(it, s.camps, author.is_media, s.note is not None, new_camp_label)
    else:
        why = ranking.why(ri, mode)
    return {
        "id": p.id,
        "egora_id": p.egora_id,
        "parent_id": p.parent_id,
        "author": {"pseudo": author.pseudo, "is_media": author.is_media},
        "gauge": p.gauge,
        "gauge_label": gauge_mod.label(p.gauge),
        "stance": p.stance,
        "text": p.text,
        "created_at": as_utc(p.created_at).isoformat(),
        "age_hours": round(ri.age_hours, 3),
        "reply_count": s.reply_count,
        "tone": {"valence": round(p.valence, 3), "arousal": round(p.arousal, 3),
                 "zone": round(diversity.zone_score(p.valence, p.arousal), 3), "scorer": p.scorer},
        "args": round(p.args, 3),
        "bridging": round(s.bridging, 3),
        "camps": s.camps,
        "score": round(score, 4),
        "boosted": boosted,
        "why": why,
        "note": s.note,
        "my_agreement": my_vote,
        # Like/dislike counts are deliberately absent.
    }


def ranked_feed(session: Session, posts: List[Post], mode: str, viewer: Optional[User]) -> dict:
    if mode not in MODES:
        mode = "egoras"
    now = utcnow()
    stats = compute_stats(session, posts)
    authors = {u.id: u for u in session.exec(select(User).where(User.id.in_({p.author_id for p in posts})))} if posts else {}
    mine: Dict[int, int] = {}
    if viewer and posts:
        for v in session.exec(select(Vote).where(Vote.user_id == viewer.id, Vote.post_id.in_([p.id for p in posts]))):
            mine[v.post_id] = int(round(v.value * 100))

    def ri(p: Post) -> ranking.RankInput:
        return rank_input(p, stats[p.id], now)

    if mode == "classic":
        top, low = sorted(posts, key=lambda p: -ranking.classic_score(ri(p))), []
    elif mode == "chrono":
        top, low = sorted(posts, key=lambda p: as_utc(p.created_at), reverse=True), []
    else:   # Egoras: tone zone (pre-criterion) -> quality -> MMR opinion diversity, see diversity.py
        items = {p.id: item(p, stats[p.id], now) for p in posts}
        rel = {pid: diversity.relevance(it) for pid, it in items.items()}
        kept = [p for p in posts if not diversity.gated_out(items[p.id])]
        low = sorted((p for p in posts if diversity.gated_out(items[p.id])), key=lambda p: -rel[p.id])
        top = diversity.mmr(kept, lambda p: rel[p.id], lambda p: p.gauge)
    if mode == "egoras" and viewer:
        # The viewer's own fresh posts show first for them (like the demo).
        top.sort(key=lambda p: not (p.author_id == viewer.id and age_hours(p.created_at, now) < 0.25))

    new_camp: Dict[int, str] = {}
    if mode == "egoras":
        seen = set()
        for i, p in enumerate(top):
            if p.gauge is None:
                continue
            c = gauge_mod.camp_of(p.gauge)
            if c not in seen and i > 0:
                new_camp[p.id] = gauge_mod.label(p.gauge)
            seen.add(c)

    def ser(p: Post) -> dict:
        return serialize(p, stats[p.id], authors[p.author_id], mode, mine.get(p.id), now, new_camp.get(p.id))

    return {"mode": mode, "top": [ser(p) for p in top], "not_boosted": [ser(p) for p in low]}


def thermometer(session: Session, egora: Egora) -> dict:
    posts = session.exec(select(Post).where(Post.egora_id == egora.id)).all()
    zones = [diversity.zone_score(p.valence, p.arousal) for p in posts]
    avg = sum(zones) / len(zones) if zones else 1.0
    now = utcnow()
    buckets: Dict[int, List[float]] = defaultdict(list)
    for p, z in zip(posts, zones):
        age = age_hours(p.created_at, now)
        if age < 24:
            buckets[int(age)].append(z)
    timeline = [{"hours_ago": k, "avg_zone": round(sum(v) / len(v), 3), "posts": len(v)} for k, v in sorted(buckets.items())]
    return {"egora_id": egora.id, "avg_zone": round(avg, 3), "label": ranking.thermometer_label(avg),
            "posts": len(posts), "last_24h": timeline}


def stance_split(session: Session, egora: Egora) -> dict:
    """Distribution of the position gauge: 5-camp histogram, average, and the 3-way summary.

    Seeded "past participants" (seed_pour/contre/abs) are added at representative gauge values.
    """
    hist = [0] * len(gauge_mod.CAMPS)
    total = 0.0
    seeded = [(egora.seed_contre, -80, -40), (egora.seed_abs, 0, 0), (egora.seed_pour, 40, 80)]
    for count, g1, g2 in seeded:
        half = count // 2
        for g, c in ((g1, half), (g2, count - half)):
            hist[gauge_mod.camp_index(g)] += c
            total += g * c
    for pos in session.exec(select(Position).where(Position.egora_id == egora.id)):
        hist[gauge_mod.camp_index(pos.gauge)] += 1
        total += pos.gauge
    n = sum(hist)
    pct = lambda x: round(100 * x / n) if n else 0  # noqa: E731
    return {
        "n": n,
        "avg_gauge": round(total / n) if n else 0,
        "histogram": [{"camp": cid, "label": lab, "pct": pct(h)} for (_, cid, lab), h in zip(gauge_mod.CAMPS, hist)],
        # 3-way summary (|gauge| <= 20 = undecided), e.g. for the synthesis sent to deputies
        "split": {"contre": pct(hist[0] + hist[1]), "abs": pct(hist[2]), "pour": pct(hist[3] + hist[4])},
    }
