"""Egoras ranking: tone zone (pre-criterion) -> debate quality -> opinion-diversity re-ranking.

Step 1  zone_score(valence, arousal)  in [0, 1]
        Recommended tone zone from coefs.png: 1 inside an ellipse of the valence/arousal
        plane (Russell's circumplex), decreasing with distance. Used as a pre-criterion:
        a multiplicative weight, plus a gate (low zone + no cross-camp support => not boosted).
Step 2  quality = 0.50 bridging + 0.30 argumentation + 0.20 freshness
        relevance = zone_weight x quality
Step 3  Maximal Marginal Relevance (Carbonell & Goldstein 1998) over the authors' gauge
        positions, so the top of the feed covers several opinion camps.

Every constant is listed here; CALCULS.md gives the sources and says which ones are our choices.
"""
import math
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, TypeVar

# ---- Step 1: tone zone (constants read off coefs.png; scale 0..1, 0.5 = neutral valence) ----
ZONE_CENTER_V = 0.72
ZONE_CENTER_A = 0.50
ZONE_RADIUS_V = 0.20          # ellipse spans valence 0.52 .. 0.92
ZONE_RADIUS_A = 0.25          # ellipse spans arousal 0.25 .. 0.75
ZONE_DECAY = 0.75             # Gaussian decay outside the ellipse, fitted to the 0.9/0.7/0.5/0.3 contours
ZONE_FLOOR = 0.2              # weight = FLOOR + (1 - FLOOR) * zone: off-zone posts are down-weighted, never zeroed
ZONE_GATE = 0.3               # zone below this AND bridging below BRIDGING_GATE => not boosted
BRIDGING_GATE = 0.3

# ---- Step 2: debate quality ----
W_BRIDGING, W_ARGS, W_FRESH = 0.50, 0.30, 0.20
FRESH_HALF_LIFE_H = 12.0

# ---- Step 3: diversity ----
MMR_LAMBDA = 0.7              # 1 = pure relevance, 0 = pure diversity
SIM_WIDTH = 40.0              # gauge points; one camp is ~40 wide, so another camp counts as clearly different
NO_GAUGE_SIMILARITY = 0.5     # posts without an author position (e.g. media explainers)


def to_unit(valence: float) -> float:
    """Server valence (-1..1) -> the png's scale (0..1, 0.5 neutral)."""
    return (valence + 1) / 2


def zone_distance(v01: float, a01: float) -> float:
    return math.hypot((v01 - ZONE_CENTER_V) / ZONE_RADIUS_V, (a01 - ZONE_CENTER_A) / ZONE_RADIUS_A)


def zone_score(valence: float, arousal: float) -> float:
    """1 inside the recommended ellipse, then exp(-(d-1)^2 / (2 * 0.75^2))."""
    d = zone_distance(to_unit(valence), arousal)
    if d <= 1:
        return 1.0
    return math.exp(-((d - 1) ** 2) / (2 * ZONE_DECAY ** 2))


def zone_weight(z: float) -> float:
    return ZONE_FLOOR + (1 - ZONE_FLOOR) * z


@dataclass
class Item:
    valence: float
    arousal: float
    args: float
    bridging: float
    age_hours: float
    gauge: Optional[int]


def freshness(age_hours: float) -> float:
    return math.exp(-age_hours / FRESH_HALF_LIFE_H)


def quality(it: Item) -> float:
    return W_BRIDGING * it.bridging + W_ARGS * it.args + W_FRESH * freshness(it.age_hours)


def relevance(it: Item) -> float:
    return zone_weight(zone_score(it.valence, it.arousal)) * quality(it)


def gated_out(it: Item) -> bool:
    """Pre-criterion gate: far from the tone zone and not approved across camps."""
    return zone_score(it.valence, it.arousal) < ZONE_GATE and it.bridging < BRIDGING_GATE


def components(it: Item) -> Dict[str, float]:
    z = zone_score(it.valence, it.arousal)
    return {"zone": z, "zone_weight": zone_weight(z), "bridging": it.bridging, "args": it.args,
            "fresh": freshness(it.age_hours), "quality": quality(it), "relevance": zone_weight(z) * quality(it)}


def similarity(g1: Optional[int], g2: Optional[int]) -> float:
    """Opinion similarity of two authors from their gauges (Gaussian kernel):
    1 = same position, 0.61 at 40 points apart (next camp), 0.14 at 80, ~0 at the opposite end."""
    if g1 is None or g2 is None:
        return NO_GAUGE_SIMILARITY
    return math.exp(-((g1 - g2) / SIM_WIDTH) ** 2 / 2)


T = TypeVar("T")


def mmr(items: Sequence[T], rel: Callable[[T], float], gauge: Callable[[T], Optional[int]],
        lam: float = MMR_LAMBDA) -> List[T]:
    """Greedy MMR: next = argmax  lam * rel_norm(p) - (1 - lam) * max_{s already shown} sim(p, s).
    Relevance is divided by the best relevance so both terms are on 0..1."""
    pool = list(items)
    if not pool:
        return []
    top = max(rel(p) for p in pool) or 1.0
    chosen: List[T] = []
    while pool:
        def gain(p: T) -> float:
            red = max((similarity(gauge(p), gauge(s)) for s in chosen), default=0.0)
            return lam * rel(p) / top - (1 - lam) * red
        best = max(pool, key=gain)
        chosen.append(best)
        pool.remove(best)
    return chosen


# ---- diversity / tone metrics for a ranked list (used by /api/stats/compare) ----

CAMP_BOUNDS = [(-60, 0), (-21, 1), (20, 2), (59, 3), (100, 4)]


def camp_index(g: int) -> int:
    for upper, i in CAMP_BOUNDS:
        if g <= upper:
            return i
    return 4


def list_metrics(items: Sequence[Item]) -> Dict[str, float]:
    n = len(items) or 1
    gauges = [it.gauge for it in items if it.gauge is not None]
    counts = [0] * 5
    for g in gauges:
        counts[camp_index(g)] += 1
    total = sum(counts)
    ent = -sum(c / total * math.log(c / total) for c in counts if c) / math.log(5) if total else 0.0
    pairs = [(a, b) for i, a in enumerate(gauges) for b in gauges[i + 1:]]
    ild = sum(abs(a - b) / 200 for a, b in pairs) / len(pairs) if pairs else 0.0
    pro = sum(1 for g in gauges if g > 20)
    con = sum(1 for g in gauges if g < -20)
    return {
        "camps_represented": sum(1 for c in counts if c),
        "camp_entropy": round(ent, 3),               # Shannon entropy of camps / log(5): 1 = evenly spread
        "intra_list_diversity": round(ild, 3),       # mean pairwise gauge distance / 200
        "pour_contre_balance": round(1 - abs(pro - con) / (pro + con), 3) if pro + con else 0.0,
        "avg_zone": round(sum(zone_score(it.valence, it.arousal) for it in items) / n, 3),
        "avg_bridging": round(sum(it.bridging for it in items) / n, 3),
        "avg_args": round(sum(it.args for it in items) / n, 3),
    }


# ---- "Why am I seeing this?" for the Egoras feed (French, like the frontend) ----

def why(it: Item, camps: int, is_media: bool, has_note: bool, new_camp_label: Optional[str] = None) -> List[str]:
    z = zone_score(it.valence, it.arousal)
    if gated_out(it):
        return [
            "Non mis en avant : ton loin de la zone recommandée (très négatif ou très agité) et approuvé par un seul camp.",
            "Il n'est pas supprimé : il reste public, sur le profil de son auteur et dans le fil chronologique.",
        ]
    r: List[str] = []
    if new_camp_label:
        r.append(f"Diversité des opinions : premier message « {new_camp_label} » de ce fil.")
    if camps >= 3:
        r.append(f"Jugé utile par des personnes de {camps} camps qui sont d'habitude en désaccord.")
    elif camps == 2:
        r.append("Jugé utile par des personnes de 2 camps différents.")
    if it.args >= 0.7:
        r.append("Argumenté : raisons explicites, exemples ou sources.")
    if z >= 0.999:
        r.append("Ton dans la zone recommandée : plutôt positif, énergie modérée.")
    elif z < ZONE_GATE:
        r.append("Ton loin de la zone recommandée, mais approuvé par plusieurs camps : il reste mis en avant.")
    if is_media:
        r.append("Compte média labellisé : mêmes règles de classement que tout le monde, aucune priorité payée.")
    if has_note:
        r.append("Une note de la communauté ajoute du contexte.")
    if not r:
        r.append("Message récent dans une egora que vous suivez.")
    return r
