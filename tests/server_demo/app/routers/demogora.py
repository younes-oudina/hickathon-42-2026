"""Demogora: each item of the day's parliamentary agenda, and each amendment, gets its own egora.

Aim: show deputies what citizens think, item by item, with arguments ranked by
bridging, and give citizens a reason to follow (and not abstain from) the debate.
Agendas are loaded with POST /api/admin/demogora (JSON). Wiring the Assemblée
nationale open data (data.assemblee-nationale.fr) into that format is roadmap.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from .. import services
from ..auth import require_admin
from ..db import get_session
from ..models import AgendaItem, Category, Egora
from ..schemas import AgendaIn

router = APIRouter(prefix="/api", tags=["demogora"])


def agenda_dates(session: Session):
    return sorted({i.date for i in session.exec(select(AgendaItem))}, reverse=True)


@router.get("/demogora")
def demogora(date: Optional[str] = None, session: Session = Depends(get_session)):
    """The agenda of a day (latest by default), each amendment with the citizens' pour/contre/abstention split."""
    dates = agenda_dates(session)
    if not dates:
        return {"date": None, "dates": [], "items": []}
    date = date or dates[0]
    items = session.exec(select(AgendaItem).where(AgendaItem.date == date).order_by(AgendaItem.position)).all()
    if not items:
        raise HTTPException(404, f"No agenda for {date}.")
    out = []
    for it in items:
        amendments = session.exec(select(Egora).where(Egora.agenda_item_id == it.id).order_by(Egora.position)).all()
        out.append({
            "id": it.id, "time": it.time, "title": it.title, "stage": it.stage, "source_url": it.source_url,
            "amendments": [{"id": a.id, "num": a.kind, "article": a.article, "summary": a.description,
                            **services.stance_split(session, a)} for a in amendments],
        })
    return {"date": date, "date_label": items[0].date_label, "seance": items[0].seance, "dates": dates, "items": out}


def import_agenda(session: Session, body: AgendaIn) -> int:
    if not session.get(Category, "demogora"):
        session.add(Category(id="demogora", label="Demogora", icon="🏛️", position=0))
    n = 0
    for i, it in enumerate(body.items):
        item = session.get(AgendaItem, it.id) or AgendaItem(id=it.id, title=it.title, date=body.date)
        item.date, item.date_label, item.seance = body.date, body.date_label, body.seance
        item.time, item.title, item.stage, item.source_url, item.position = it.time, it.title, it.stage, it.source_url, i
        session.add(item)
        for j, a in enumerate(it.amendments):
            e = session.get(Egora, a.id) or Egora(id=a.id, category_id="demogora", title=a.num)
            e.category_id, e.kind, e.article = "demogora", a.num, a.article
            e.title = f"{a.num} · {a.article}" if a.article else a.num
            e.description = e.question = a.summary
            e.agenda_item_id, e.position = it.id, j
            session.add(e)
            n += 1
    session.commit()
    return n


@router.post("/admin/demogora", dependencies=[Depends(require_admin)])
def admin_import_agenda(body: AgendaIn, session: Session = Depends(get_session)):
    """Create or update a day's agenda. Each amendment becomes an egora (id = amendment id)."""
    return {"date": body.date, "amendment_egoras": import_agenda(session, body)}
