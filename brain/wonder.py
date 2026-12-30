"""Choose fort shapes and landmark sites from the Wonder slider."""

from __future__ import annotations

from hashlib import sha1
from math import isfinite
from typing import Sequence, TypeVar

KEY = "wonder"
PLAIN, SOME, BOLD, WILD = 0, 1, 2, 3
BANDS = ((-40, PLAIN), (39, SOME), (100, BOLD), (200, WILD))

SHAPES = ("plain", "rounded", "pillared", "octagonal", "round", "cruciform", "nave")
HALLS = ("dining", "tavern", "temple", "library", "memorial", "barracks", "garden", "hospital")
STRONG = ("octagonal", "round", "cruciform", "nave", "pillared")
PLANS = ("cross", "court", "rotunda", "crescent", "honeycomb")

_WORDS = (
    "straight halls, plain rooms, no landmark of its own",
    "one discovery beside a daily way, once the essentials stand",
    "squares where halls turn, bays, bold homes and big halls",
    "every hall and home a shape of its own",
)

T = TypeVar("T")


def value(traits: object) -> float:
    if not isinstance(traits, dict):
        return 0.0

    raw = traits.get(KEY, 0.0)
    if isinstance(raw, bool):
        return 0.0
    if isinstance(raw, int):
        return float(max(-200, min(200, raw)))

    try:
        slider = float(raw)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    if not isfinite(slider):
        return 0.0
    return max(-200.0, min(200.0, slider))


def wonder_level(traits: object) -> int:
    slider = value(traits)
    if slider <= -40:
        return PLAIN
    if slider < 40:
        return SOME
    if slider <= 100:
        return BOLD
    return WILD


def without(traits: object) -> dict:
    if not isinstance(traits, dict):
        return {}
    result = traits.copy()
    result.pop(KEY, None)
    return result


def pick(seed: object, what: str, values: Sequence[T] | None) -> T | None:
    if not values:
        return None
    digest = sha1(f"{seed}|{what}".encode("utf-8")).hexdigest()
    return values[int(digest[:8], 16) % len(values)]


def hall(habit: object, level: int, seed: object) -> dict:
    if not isinstance(habit, dict):
        return {}

    result = {key: item.copy() if isinstance(item, list) else item for key, item in habit.items()}
    if level == PLAIN:
        result.update(node=3, bay=0, stagger=0)
    if level in (BOLD, WILD):
        result["node"] = 5
        if result.get("bay", 0) == 0:
            result["bay"] = pick(seed, "wonder|bay", (3, 4, 5))
    if level == WILD:
        if result.get("sides") != "one":
            result["stagger"] = pick(seed, "wonder|stagger", (2, 3, 4))
        if result.get("turns") == "alternate":
            result["turns"] = "both"
    return result


def outline(kind: str, now: T, level: int, seed: object, n: int = 0) -> str | T:
    if kind not in HALLS:
        return now

    shape = now if isinstance(now, str) and now in SHAPES else "plain"
    if level == PLAIN:
        return "plain"
    if level == WILD or (level == BOLD and (n % 2 or shape in ("plain", "rounded"))):
        options = tuple(option for option in STRONG if option != shape)
        return pick(seed, f"wonder|{kind}|{n}", options) or shape
    return shape


def homes(level: int, seed: object, n: int = 0) -> str | None:
    if level == BOLD and n % 2:
        return pick(seed, f"wonder|homes|{n}", PLANS)
    if level != WILD:
        return None

    previous = None
    for index in range(n + 1):
        plan = pick(seed, f"wonder|homes|{index}", PLANS)
        if previous is not None and plan == previous:
            plan = PLANS[(PLANS.index(previous) + 1) % len(PLANS)]
        previous = plan
    return previous


def site_score(site: object, level: int) -> float:
    if level == PLAIN or not isinstance(site, dict):
        return 0.0

    near = site.get("near")
    near_count = len(near) if isinstance(near, list) else 0
    if level == WILD:
        levels = site.get("levels")
        extra_levels = max(0, levels - 1) if isinstance(levels, int) else 0
        return min(near_count, 2) * 1.0 + min(extra_levels, 2) * 0.5

    district = site.get("district")
    beside_daily_way = isinstance(district, str) and any(w in district.lower() for w in ("homes", "hall"))
    score = 1.5 if beside_daily_way else 0.0
    if level == BOLD:
        score += min(near_count, 2) * 0.5
    return score


def landmark_wanted(level: int) -> bool:
    return level != PLAIN


def words(traits: object) -> str:
    return _WORDS[wonder_level(traits)]
