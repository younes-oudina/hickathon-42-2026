"""The Egoras ranking. Same formula as the demo frontend (app.js), so both agree.

    score = 0.40 · bridging + 0.25 · argumentation + 0.20 · (1 − heat)
          + 0.05 · positive energy + 0.10 · freshness

heat ("emballement") is high only when arousal is high AND valence very negative:
firm, argued disagreement (negative valence, moderate arousal) is NOT penalised.
Nothing is removed: a post with high heat and no cross-camp support is just
"not boosted" (moved to the bottom section, still public).
"""
import math
from dataclasses import dataclass
from typing import Dict, List

WEIGHTS: Dict[str, float] = {"bridging": 0.40, "args": 0.25, "calm": 0.20, "pos_energy": 0.05, "fresh": 0.10}
HEAT_AROUSAL_THRESHOLD = 0.65
HEAT_VALENCE_THRESHOLD = 0.4
FRESH_HALF_LIFE_H = 12.0


def _sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def heat(valence: float, arousal: float) -> float:
    return _sig(10 * (arousal - HEAT_AROUSAL_THRESHOLD)) * _sig(10 * (-valence - HEAT_VALENCE_THRESHOLD))


@dataclass
class RankInput:
    valence: float
    arousal: float
    args: float
    bridging: float
    age_hours: float
    engagement: float = 0.0


def components(p: RankInput) -> Dict[str, float]:
    return {
        "bridging": p.bridging,
        "args": p.args,
        "calm": 1 - heat(p.valence, p.arousal),
        "pos_energy": max(0.0, p.valence) * p.arousal,
        "fresh": math.exp(-p.age_hours / FRESH_HALF_LIFE_H),
    }


def egoras_score(p: RankInput) -> float:
    c = components(p)
    return sum(WEIGHTS[k] * c[k] for k in WEIGHTS)


def classic_score(p: RankInput) -> float:
    """Engagement-driven feed, for comparison only ("anger pays")."""
    return p.engagement / math.pow(p.age_hours + 2, 0.8)


def not_boosted(p: RankInput) -> bool:
    return heat(p.valence, p.arousal) > 0.5 and p.bridging < 0.3


def why(p: RankInput, camps: int, is_media: bool, has_note: bool, mode: str = "egoras") -> List[str]:
    """Human-readable 'Why am I seeing this?' reasons (French, like the frontend)."""
    h = heat(p.valence, p.arousal)
    if mode == "classic":
        r = [f"Parce qu'il fait réagir : {int(p.engagement)} interactions."]
        if h > 0.5:
            r.append("Les messages en colère génèrent plus d'interactions, donc le fil classique les pousse.")
        return r
    if mode == "chrono":
        return ["Fil chronologique : du plus récent au plus ancien, sans classement."]
    if not_boosted(p):
        return [
            "Non mis en avant : ton très hostile, peu d'arguments, et approuvé par un seul camp.",
            "Il n'est pas supprimé : il reste public, sur le profil de son auteur et dans le fil chronologique.",
        ]
    r: List[str] = []
    if camps >= 3:
        r.append(f"Jugé utile par des personnes de {camps} camps qui sont d'habitude en désaccord.")
    elif camps == 2:
        r.append("Jugé utile par des personnes de 2 camps différents.")
    if p.args >= 0.7:
        r.append("Argumenté : raisons explicites, exemples ou sources.")
    if p.arousal < 0.45 and h < 0.2:
        r.append("Ton posé.")
    if max(0.0, p.valence) * p.arousal > 0.3:
        r.append("Énergie positive, que le classement favorise légèrement.")
    if is_media:
        r.append("Compte média labellisé : mêmes règles de classement que tout le monde, aucune priorité payée.")
    if has_note:
        r.append("Une note de la communauté ajoute du contexte.")
    if not r:
        r.append("Message récent dans une egora que vous suivez.")
    return r


def mirror(valence: float, arousal: float, args: float, length: int) -> Dict[str, str]:
    """Soft friction shown before publishing. Never blocks."""
    if length < 8:
        return {"level": "", "message": "Le miroir analyse le ton de votre message pendant que vous écrivez. Il ne bloque jamais rien."}
    if heat(valence, arousal) > 0.5:
        return {"level": "hot", "message": "Votre message est très énergique et négatif. Il sera publié, mais peu mis en avant. Voulez-vous le reformuler ? Vous pouvez aussi publier tel quel."}
    if args < 0.35:
        return {"level": "warn", "message": "Ton plutôt posé. Ajouter une raison (« parce que… », un exemple, une source) aide les autres camps à vous lire."}
    if max(0.0, valence) * arousal > 0.3:
        return {"level": "good", "message": "Message énergique et positif, et argumenté. Parfait pour faire avancer le débat."}
    return {"level": "good", "message": "Ton posé et argumenté. Ce type de message a le plus de chances d'être jugé utile par plusieurs camps."}


def thermometer_label(avg_heat: float) -> str:
    if avg_heat < 0.15:
        return "calme"
    if avg_heat < 0.35:
        return "animé"
    return "ça chauffe"
