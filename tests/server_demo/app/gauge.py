"""The position gauge ("jauge"): instead of a pour / contre / abstention vote, people place
themselves on a continuous scale from -100 (fully contre) to +100 (fully pour), 0 = undecided.

The same scale is used for agreeing with a post (-100 = strongly disagree, +100 = strongly agree).

For bridging, the gauge is cut into 5 camps. A post that people from both ends of the
gauge (and the middle) agree with is what the ranking boosts.
"""
from typing import Optional

# (upper bound inclusive, camp id, French label)
CAMPS = [
    (-60, "contre_fort", "Fortement contre"),
    (-21, "contre", "Plutôt contre"),
    (20, "partage", "Partagé·e"),
    (59, "pour", "Plutôt pour"),
    (100, "pour_fort", "Fortement pour"),
]
CAMP_IDS = [c[1] for c in CAMPS]
STANCE_THRESHOLD = 20       # |gauge| <= 20 counts as "abs" (undecided) in the 3-way summary


def clamp(g: float) -> int:
    return int(max(-100, min(100, round(g))))


def camp_of(gauge: Optional[int]) -> Optional[str]:
    if gauge is None:
        return None
    for upper, cid, _ in CAMPS:
        if gauge <= upper:
            return cid
    return CAMPS[-1][1]


def camp_index(gauge: int) -> int:
    return CAMP_IDS.index(camp_of(gauge))


def label(gauge: Optional[int]) -> str:
    if gauge is None:
        return ""
    for upper, _, lab in CAMPS:
        if gauge <= upper:
            return lab
    return CAMPS[-1][2]


def stance_of(gauge: Optional[int]) -> Optional[str]:
    """3-way summary kept for the Demogora synthesis sent to deputies."""
    if gauge is None:
        return None
    if gauge > STANCE_THRESHOLD:
        return "pour"
    if gauge < -STANCE_THRESHOLD:
        return "contre"
    return "abs"
