"""Set floor hall grammars and track whose works the fort begins or refuses."""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha1
from math import isfinite


OF_TYPE = {
    "War-hold": "war",
    "Monastery": "prayer",
    "Merchant city": "trade",
    "Hermit hold": "solitude",
    "Deep mine": "dig",
    "Garden fort": "life",
}

TRAITS = ("war", "prayer", "trade", "solitude", "dig", "life")

HABITS = {
    "war": {
        "habit": "guarded turns and short wings",
        "never": "a long line of sight",
        "form": {"name": "guarded_cross", "wide": 3, "spur": 3},
        "hall": {
            "run": 14, "run_min": 8, "arms_max": 4, "sides": "both",
            "stagger": 2, "node": 3, "bay": 0, "grow": ["arm", "turn"],
            "turns": "alternate", "balance": True, "axis": "ahead",
            "vary": {"run": [13, 14, 16], "stagger": [2, 3], "turns": ["alternate", "both"]},
        },
    },
    "prayer": {
        "habit": "a walk round a court with equal cells on its outer side",
        "never": "a crooked or dead-end walk",
        "form": {"name": "cloister", "wide": 3, "spur": 3},
        "hall": {
            "run": 24, "run_min": 10, "arms_max": 1, "sides": "one",
            "stagger": 0, "node": 3, "bay": 0, "grow": ["turn"],
            "turns": "right", "balance": False, "axis": "ahead",
            "vary": {"run": [22, 24, 27]},
        },
    },
    "trade": {
        "habit": "one straight broad street with bays",
        "never": "a bend on the way to the goods",
        "form": {"name": "street", "wide": 3, "spur": 3},
        "hall": {
            "run": 78, "run_min": 12, "arms_max": 2, "sides": "both",
            "stagger": 0, "node": 5, "bay": 4, "grow": ["arm", "turn"],
            "turns": "alternate", "balance": False, "axis": "ahead",
            "vary": {"bay": [3, 4, 5], "run": [70, 78]},
        },
    },
    "solitude": {
        "habit": "screened bends and narrow, quiet spurs",
        "never": "two doors that face each other",
        "form": {"name": "bends", "wide": 3, "spur": 1},
        "hall": {
            "run": 12, "run_min": 6, "arms_max": 1, "sides": "alternate",
            "stagger": 3, "node": 3, "bay": 0, "grow": ["turn"],
            "turns": "alternate", "balance": False, "axis": "side",
            "vary": {"run": [12, 13, 15], "stagger": [3, 4]},
        },
    },
    "dig": {
        "habit": "long crosscuts from the shaft with rooms off them",
        "never": "a hall that turns before the vein is reached",
        "form": {"name": "crosscuts", "wide": 3, "spur": 3},
        "hall": {
            "run": 60, "run_min": 12, "arms_max": 4, "sides": "both",
            "stagger": 0, "node": 3, "bay": 0, "grow": ["arm", "turn"],
            "turns": "both", "balance": True, "axis": "cross",
            "lead_more": 4,          # the landing kept clear for the hauling: rooms begin past it (a guess)
            "vary": {"run": [50, 60, 70], "stagger": [0, 2]},
        },
    },
    "life": {
        "habit": "curving ways round open or planted places",
        "never": "a straight bare corridor",
        "form": {"name": "courts", "wide": 3, "spur": 3},
        "hall": {
            "run": 15, "run_min": 8, "arms_max": 3, "sides": "both",
            "stagger": 0, "node": 5, "bay": 0, "grow": ["turn", "arm"],
            "turns": "left", "balance": False, "axis": "ahead",
            "vary": {"run": [14, 16, 18]},
        },
    },
}

ROOMS = {
    "war": {"bedrooms": ["guard", "any"], "dining": ["guard", "near"], "hospital": ["guard", "far"], "storage": ["guard", "far"]},
    "prayer": {"bedrooms": ["worship", "any"], "library": ["worship", "near"], "dining": ["worship", "near"]},
    "trade": {"tavern": ["common", "near"], "workshops": ["stores", "near"], "storage": ["crafts", "near"]},
    "solitude": {"dining": ["stores", "far"], "storage": ["stores", "far"], "temple": ["crypt", "far"]},
    "dig": {"dining": ["crafts", "mid"], "workshops": ["forges", "near"], "tavern": ["crafts", "mid"]},
    "life": {"garden": ["common", "near"], "dining": ["sleeping", "near"], "temple": ["worship", "near"]},
}

_COMPASS = ("north", "east", "south", "west")


def pick(seed, what, values):
    if not values:
        return None
    digest = sha1(f"{seed}|{what}".encode("utf-8")).hexdigest()
    return values[int(digest[:8], 16) % len(values)]


def ways(axis, dirs, seed) -> list[str]:
    if not isinstance(dirs, (list, tuple)):
        dirs = ()
    preferred = [direction for direction in dirs if direction in _COMPASS]
    first = preferred[0] if preferred else "east"
    opposite = _COMPASS[(_COMPASS.index(first) + 2) % len(_COMPASS)]
    ordered = dict.fromkeys([*preferred, *_COMPASS])
    sides = [direction for direction in ordered if direction not in (first, opposite)]
    if axis in ("side", "cross"):
        if pick(seed, "ways", sides) == sides[1]:
            sides.reverse()
        return [*sides, first, opposite]
    return [first, opposite, *sides]


def _number(value) -> bool:
    return (isinstance(value, int) and not isinstance(value, bool)) or (isinstance(value, float) and isfinite(value))


def of(trait, seed="fort", dirs=(), traits=None, kind=None) -> dict | None:
    if trait not in TRAITS:
        return None

    habit = HABITS[trait]
    hall = habit["hall"].copy()
    for key, values in hall["vary"].items():
        hall[key] = pick(seed, f"{trait}|{key}", values)

    run = hall["run"]
    size = traits.get("size") if isinstance(traits, dict) else None
    if _number(size):
        if size >= 50:
            run = (run * 115 + 50) // 100
        elif size <= -50:
            run = (run * 85 + 50) // 100

    turns = hall["turns"]
    if hall["sides"] != "one" and turns in ("left", "right") and pick(seed, f"{trait}|mirror", [False, True]):
        turns = "right" if turns == "left" else "left"

    return {
        "who": trait,
        "form": habit["form"].copy(),
        "run_max": max(12, min(80, run)),
        "run_min": hall["run_min"],
        "arms_max": hall["arms_max"],
        "sides": hall["sides"],
        "stagger": hall["stagger"],
        "bay": hall["bay"],
        "node": hall["node"],
        "grow": hall["grow"].copy(),
        "turns": turns,
        "balance": hall["balance"],
        "dirs": ways(hall["axis"], dirs, seed),
        **({"lead_more": hall["lead_more"]} if hall.get("lead_more") else {}),      # on top of the Spacing slider's lead
    }


def parts_of(mix, nearest=None) -> list[tuple[str, float]]:
    weights: dict[str, Fraction] = {}
    if isinstance(mix, (list, tuple)):
        for part in mix:
            if not isinstance(part, (list, tuple)) or len(part) != 2:
                continue
            name, share = part
            if not isinstance(name, str) or name not in OF_TYPE or not _number(share) or share <= 0:
                continue
            trait = OF_TYPE[name]
            weights[trait] = weights.get(trait, 0) + Fraction(share)

    if weights:
        total = sum(weights.values())
        return [(trait, float(weight / total)) for trait, weight in weights.items()]
    if isinstance(nearest, str) and nearest in OF_TYPE:
        return [(OF_TYPE[nearest], 1.0)]
    return []


def clean(rec) -> dict:
    record = rec.copy() if isinstance(rec, dict) else {}
    record["v"] = 1
    for field in ("begun", "refused", "row"):
        counts = record.get(field)
        if not isinstance(counts, dict):
            counts = {}
        record[field] = {
            trait: count
            for trait, count in counts.items()
            if trait in TRAITS and isinstance(count, int) and not isinstance(count, bool) and count >= 0
        }
    return record


def begun(rec, trait) -> dict:
    if trait in TRAITS:
        rec.update(clean(rec))
        rec["begun"][trait] = rec["begun"].get(trait, 0) + 1
        rec["row"].clear()
    return rec


def refused(rec, trait) -> dict:
    if trait in TRAITS:
        rec.update(clean(rec))
        for field in ("refused", "row"):
            rec[field][trait] = rec[field].get(trait, 0) + 1
    return rec


def turn(parts, rec, voice=None, tries=3) -> str | None:
    if not parts:
        return None

    record = clean(rec)
    counts = record["begun"]
    total = sum(counts.get(trait, 0) for trait, _ in parts)
    eligible = [(trait, share) for trait, share in parts if record["row"].get(trait, 0) < tries] or parts
    # Use decimal shares for exact comparisons at ties and at the voice threshold.
    behind = {trait: Fraction(str(share)) * (total + 1) - counts.get(trait, 0) for trait, share in eligible}
    winner, _ = max(eligible, key=lambda part: (behind[part[0]], part[1]))
    if isinstance(voice, str) and voice in behind and behind[winner] - behind[voice] <= Fraction(3, 4):
        return voice
    return winner


def words(trait) -> str:
    if trait not in TRAITS:
        return ""
    habit = HABITS[trait]
    return f"{habit['habit']}; never {habit['never']}"


def room(trait, kind) -> tuple[str, str] | None:
    if trait not in TRAITS or not isinstance(kind, str):
        return None
    placement = ROOMS[trait].get(kind)
    if placement is None:
        return None
    role, zone = placement
    return role, zone
