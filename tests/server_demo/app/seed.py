"""Demo content: the fictional egoras, agenda and posts of the static demo (seed_data.json),
plus simulated citizens who place themselves on the position gauge and rate posts, so bridging is computed for real.

Tone (valence, arousal) of seeded posts comes from the active scorer, like any new post.
The demo's hand-written tone labels in seed_data.json are no longer used. The argumentation
score keeps the demo's labels.
"""
import json
import random
from datetime import timedelta
from pathlib import Path

from sqlmodel import Session, SQLModel, select

from . import gauge as gauge_mod
from .scoring import get_scorer, to_tone
from .models import Ad, Category, CommunityNote, Egora, NoteRating, Position, Post, User, Vote, utcnow
from .routers.demogora import import_agenda
from .schemas import AgendaIn

SEED_FILE = Path(__file__).with_name("seed_data.json")
N_CITIZENS = 40
DEMO_DATE = "2026-11-28"


def is_empty(session: Session) -> bool:
    return session.exec(select(Category)).first() is None


def reset(engine) -> None:
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)


def seed(session: Session, rng_seed: int = 42) -> dict:
    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    rng = random.Random(rng_seed)
    now = utcnow()

    for i, c in enumerate(data["categories"]):
        session.add(Category(id=c["id"], label=c["label"], icon=c.get("icon", ""), position=i))
    for i, e in enumerate(data["egoras"]):
        session.add(Egora(id=e["id"], category_id=e["cat"], kind=e["kind"], title=e["title"], description=e["desc"],
                          question=e.get("question", ""), members_hint=e.get("members", 0), position=i))
    session.commit()

    dg = data["demogora"]
    import_agenda(session, AgendaIn(date=DEMO_DATE, date_label=dg["date"], seance=dg["seance"], items=[
        {"id": it["id"], "time": it["time"], "title": it["title"], "stage": it["stage"],
         "amendments": [{"id": a["id"], "num": a["num"], "article": a["article"], "summary": a["summary"]} for a in it["amendments"]]}
        for it in dg["items"]]))
    splits = {a["id"]: a for it in dg["items"] for a in it["amendments"]}
    for eid, a in splits.items():
        e = session.get(Egora, eid)
        e.members_hint = a["n"]
        # Simulated past participants, so the split matches the demo.
        e.seed_pour = round(a["n"] * a["split"]["pour"] / 100)
        e.seed_contre = round(a["n"] * a["split"]["contre"] / 100)
        e.seed_abs = round(a["n"] * a["split"]["abs"] / 100)
        session.add(e)

    # Authors
    authors = {}
    for p in data["posts"]:
        if p["author"] not in authors:
            u = User(pseudo=p["author"], is_media=bool(p.get("media")), is_seed=True)
            session.add(u)
            authors[p["author"]] = u
    citizens = [User(pseudo=f"Citoyen_{i:02d}", is_seed=True) for i in range(N_CITIZENS)]
    session.add_all(citizens)
    session.commit()

    # Citizens' positions on every egora, on the gauge (-100 contre .. +100 pour)
    def gauge_for(stance: str, extreme: bool = False) -> int:
        if stance == "pour":
            return rng.randint(85, 100) if extreme else rng.randint(21, 100)
        if stance == "contre":
            return -rng.randint(85, 100) if extreme else -rng.randint(21, 100)
        return rng.randint(-20, 20)

    egora_ids = [e.id for e in session.exec(select(Egora))]
    gauge_of = {}
    for c in citizens:
        for eid in egora_ids:
            st = rng.choices(["pour", "contre", "abs"], weights=[0.42, 0.40, 0.18])[0]
            g = gauge_for(st)
            session.add(Position(user_id=c.id, egora_id=eid, gauge=g))
            gauge_of[(c.id, eid)] = g
    post_gauge = {}
    for p in data["posts"]:
        u = authors[p["author"]]
        if not p.get("stance"):
            continue
        key = (u.id, p["egora"])
        if key not in gauge_of:   # heated rants sit at the ends of the gauge
            gauge_of[key] = gauge_for(p["stance"], extreme=p["arousal"] > 0.8 and p["valence"] < 0)
            session.add(Position(user_id=u.id, egora_id=p["egora"], gauge=gauge_of[key]))
        post_gauge[p["id"]] = gauge_of[key]

    scorer = get_scorer()
    # Posts, agreement gauges that reproduce each post's intended cross-camp support, notes
    n_votes = 0
    for p in data["posts"]:
        g = post_gauge.get(p["id"])
        tone = to_tone(scorer.score(p["text"]))     # the active model, like any new post
        post = Post(egora_id=p["egora"], author_id=authors[p["author"]].id, gauge=g, stance=gauge_mod.stance_of(g),
                    text=p["text"], valence=tone.valence, arousal=tone.arousal, args=p["args"],
                    scorer=getattr(scorer, "name", "scorer"),
                    seed_engagement=p.get("engagement", 0), created_at=now - timedelta(hours=p["ageH"]))
        session.add(post)
        session.commit()
        session.refresh(post)
        target = p.get("bridging", 0.5)
        for c in citizens:
            if rng.random() > 0.7:
                continue
            same = post.stance is not None and gauge_mod.stance_of(gauge_of[(c.id, post.egora_id)]) == post.stance
            p_up = 0.9 if same else target
            strength = rng.uniform(0.3, 1.0)
            session.add(Vote(user_id=c.id, post_id=post.id, value=round(strength if rng.random() < p_up else -strength, 2)))
            n_votes += 1
        if p.get("note"):
            note = CommunityNote(post_id=post.id, author_id=citizens[0].id, text=p["note"]["text"])
            session.add(note)
            session.commit()
            session.refresh(note)
            for c in rng.sample(citizens, 12):
                session.add(NoteRating(user_id=c.id, note_id=note.id, helpful=rng.random() < 0.9))

    for a in data.get("ads", []):
        session.add(Ad(brand=a["brand"], text=a["text"], tag=a.get("tag", ""), categories=",".join(a.get("cats", []))))
    session.commit()
    return {"egoras": len(egora_ids), "posts": len(data["posts"]), "citizens": N_CITIZENS, "votes": n_votes}
