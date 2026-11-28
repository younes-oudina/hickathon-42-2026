"""Bridging: reward what is approved by people who usually disagree.

A voter's "camp" on a post is the bucket of their position gauge in that post's
egora (5 camps, from "fortement contre" to "fortement pour", see gauge.py). Voters
with no position are ignored for bridging (they still count as engagement in the
classic feed).

Agreement is a gauge too (-1 .. +1): it adds max(0, a) to the camp's "up" mass and
max(0, -a) to its "down" mass, so a lukewarm "+0.3" weighs less than a "+1".
Per camp c we estimate an approval rate with Laplace smoothing:
    r_c = (up_c + 1) / (up_c + down_c + 2)
The raw bridging is the approval of the LEAST convinced camp (min r_c), which is
only meaningful when at least two camps voted. It is then shrunk toward a prior
while there are few votes, so new posts are neither boosted nor buried.

Community notes use the same logic with a stricter threshold (Community Notes /
Pol.is idea: a note is shown only if raters from different camps find it helpful).
"""
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

PRIOR = 0.3          # bridging of a post nobody rated yet
SHRINK = 5.0         # votes needed for 50 % confidence
ONE_CAMP_FACTOR = 0.3


@dataclass
class BridgingResult:
    bridging: float
    camps: int                      # number of camps that approve
    voters: int                     # voters with a known camp
    per_camp: Dict[str, float] = field(default_factory=dict)


def bridging_from_votes(votes: Iterable[Tuple[Optional[str], float]]) -> BridgingResult:
    """votes: (camp, agreement) with agreement in -1 .. +1; camp None is ignored."""
    up: Dict[str, float] = defaultdict(float)
    down: Dict[str, float] = defaultdict(float)
    n = 0
    for camp, value in votes:
        if camp is None:
            continue
        n += 1
        up[camp] += max(0.0, float(value))
        down[camp] += max(0.0, -float(value))
    camps = set(up) | set(down)
    if not camps:
        return BridgingResult(PRIOR, 0, 0, {})
    rates = {c: (up[c] + 1) / (up[c] + down[c] + 2) for c in camps}
    if len(camps) >= 2:
        raw = min(rates.values())
    else:
        raw = ONE_CAMP_FACTOR * next(iter(rates.values()))
    conf = n / (n + SHRINK)
    approving = sum(1 for c in camps if rates[c] > 0.5 and up[c] > 0)
    return BridgingResult(conf * raw + (1 - conf) * PRIOR, approving, n, rates)


# ---------- community notes ----------

NOTE_HELPFUL_RATE = 0.6
NOTE_UNHELPFUL_RATE = 0.3


@dataclass
class NoteStatus:
    status: str                     # helpful | not_helpful | needs_more_ratings
    camps: int                      # camps where most raters found it helpful
    ratings: int


def note_status(ratings: Iterable[Tuple[Optional[str], bool]], min_ratings: int = 4) -> NoteStatus:
    yes: Dict[str, int] = defaultdict(int)
    total: Dict[str, int] = defaultdict(int)
    for camp, helpful in ratings:
        if camp is None:
            continue
        total[camp] += 1
        if helpful:
            yes[camp] += 1
    n = sum(total.values())
    rates = {c: (yes[c] + 0.5) / (total[c] + 1) for c in total}
    helpful_camps = [c for c, r in rates.items() if r >= NOTE_HELPFUL_RATE]
    if n >= min_ratings and len(helpful_camps) >= 2 and len(helpful_camps) == len(rates):
        return NoteStatus("helpful", len(helpful_camps), n)
    overall = (sum(yes.values()) + 0.5) / (n + 1)
    if n >= min_ratings and overall <= NOTE_UNHELPFUL_RATE:
        return NoteStatus("not_helpful", len(helpful_camps), n)
    return NoteStatus("needs_more_ratings", len(helpful_camps), n)


def group_votes(rows: List[Tuple[int, int, float]], camp_of: Dict[int, str]) -> Dict[int, List[Tuple[Optional[str], int]]]:
    """rows: (post_id, user_id, value) -> {post_id: [(camp, value), ...]}"""
    out: Dict[int, List[Tuple[Optional[str], int]]] = defaultdict(list)
    for post_id, user_id, value in rows:
        out[post_id].append((camp_of.get(user_id), value))
    return out
