"""Everything around the Egoras feed that is not the feed itself (which is app/diversity.py):
the classic engagement feed (for comparison), "why am I seeing this?" for the classic and
chronological feeds, the mirror shown before publishing, and the debate thermometer.

Tone is judged everywhere by the same criterion: the recommended zone of coefs.png
(diversity.zone_score). There is no separate "heat" formula any more.
"""
import math
from dataclasses import dataclass
from typing import Dict, List

from . import diversity


@dataclass
class RankInput:
    valence: float
    arousal: float
    args: float
    bridging: float
    age_hours: float
    engagement: float = 0.0


def classic_score(p: RankInput) -> float:
    """Engagement-driven feed, for comparison only ("anger pays")."""
    return p.engagement / math.pow(p.age_hours + 2, 0.8)


def off_zone(valence: float, arousal: float) -> bool:
    return diversity.zone_score(valence, arousal) < diversity.ZONE_GATE


def why(p: RankInput, mode: str) -> List[str]:
    """'Why am I seeing this?' for the classic and chronological feeds (French, like the frontend)."""
    if mode == "classic":
        r = [f"Parce qu'il fait réagir : {int(p.engagement)} interactions."]
        if off_zone(p.valence, p.arousal):
            r.append("Les messages hostiles ou très agités génèrent plus d'interactions, donc le fil classique les pousse.")
        return r
    return ["Fil chronologique : du plus récent au plus ancien, sans classement."]


def mirror(valence: float, arousal: float, args: float, length: int) -> Dict[str, str]:
    """Soft friction shown before publishing. Never blocks."""
    if length < 8:
        return {"level": "", "message": "Le miroir analyse le ton de votre message pendant que vous écrivez. Il ne bloque jamais rien."}
    z = diversity.zone_score(valence, arousal)
    if z < diversity.ZONE_GATE:
        return {"level": "hot", "message": "Votre ton est loin de la zone recommandée (très négatif ou très agité). Le message sera publié, mais peu mis en avant tant que plusieurs camps ne l'approuvent pas. Voulez-vous le reformuler ? Vous pouvez aussi publier tel quel."}
    if args < 0.35:
        return {"level": "warn", "message": "Ajouter une raison (« parce que… », un exemple, une source) aide les autres camps à vous lire."}
    if z >= 0.999:
        return {"level": "good", "message": "Ton dans la zone recommandée et argumenté. Ce type de message a le plus de chances d'être jugé utile par plusieurs camps."}
    return {"level": "good", "message": "Ton proche de la zone recommandée, et argumenté."}


def thermometer_label(avg_zone: float) -> str:
    """Average zone score of a debate's posts: 1 = everyone in the recommended tone."""
    if avg_zone >= 0.7:
        return "constructif"
    if avg_zone >= 0.4:
        return "mitigé"
    return "tendu"
