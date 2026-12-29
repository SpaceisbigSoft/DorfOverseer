"""(0.116) What a fort's type shows in its first year (docs/fort-types.md).

On the model all six types dug the same nine levels up to autumn: "young" lasts until 40 meals a dwarf lie in store, and almost
everything a slider asks for waits for that. So, once the bedrooms are dug and the hall, the basic benches, food and drink are there
(the lines the Monastery's first temple has had since 0.115: planner_growth.first_basics), and nobody is lying dead or hurt:

  level   the first level after those is the type's own; the spare tombs with nobody to bury, which stood there, come after the hospital
            Militarism +100     the barracks, before the first soldiers
            Trade +100          a second craftsdwarf's and a jeweller's
            Outsiders -100      the stores, with rooms for cloth, leather and gems too
            Mining +100         a second mason's and a second smelter
            Agriculture +100    a farmer's and a loom (milk, cheese, wool)
          (Piety +120 has its temple: planner_growth.piety_slot)
  goods   Trade +100: crafts to sell while the fort is young
  dogs    Militarism +100: war dogs trained while the fort is young

A bed for each, the line the Monastery's shrine has, was the wrong one here: in the five years played on 26 Dec 2026 (0.115) migrants
came before their beds, so it held first on day 214 to 339, long after the spare tombs. Bedrooms dug for four in five
(`type_first_rooms`; their beds are on the carpenter's list) held on day 154 to 253 (tools/type_played.py).

Every one of these a grown fort of that type does anyway: only the day is earlier, and only the spare tombs are later, at most
`type_first_tombs_days`. Off (`type_first_on`): as 0.115.
memory.ext["type_first"]: {"tombs": tick since when they wait}."""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick, care_waiting, player_rules, young_fort

CONFIG = {"type_first_on": True, "type_first_slider": 100, "type_first_tombs_days": 112, "type_first_rooms": 0.8}
PLANNER_CONFIG.update({k: v for k, v in CONFIG.items() if k not in PLANNER_CONFIG})
# (slider, its sign, the level, its benches: how many must stand)
OWN = (("militarism", 1, "barracks", {}), ("trade", 1, "workshops", {"Craftsdwarfs": 2, "Jewelers": 1}), ("outsiders", -1, "storage", {}),
       ("mining", 1, "workshops", {"Masons": 2, "Smelter": 2}), ("agriculture", 1, "workshops", {"Farmers": 1, "Loom": 1}))
OF_TYPE = {"War-hold": "militarism", "Merchant city": "trade", "Hermit hold": "outsiders", "Deep mine": "mining", "Garden fort": "agriculture"}
MORE_PILES = ["cloth", "leather", "gems"]
WORDS = {"militarism": "a fort of soldiers drills from the start", "trade": "a trading fort makes goods to sell", "outsiders": "a closed fort lives off its stores",
         "piety": "a devout fort studies", "mining": "a mining fort works its stone and ore", "agriculture": "a farming fort milks, shears and spins"}


def _slider(traits, k: str) -> float:
    v = _d(traits).get(k)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def on(cfg) -> bool:
    return _d(cfg).get("type_first_on") is True


def _rooms(cfg: dict):
    """(0.116e) A start's first plan has its config from before this file was read: the number was missing there."""
    return cfg.get("type_first_rooms", CONFIG["type_first_rooms"])


def own(traits: dict, cfg: dict) -> tuple | None:
    """The row of OWN whose slider leans the furthest, None under the line."""
    rows = [(sign * _slider(traits, k), k, kind, shops) for k, sign, kind, shops in OWN]
    best = max(rows, key=lambda r: r[0])
    if best[0] >= cfg["type_first_slider"]:
        return best[1:]
    from design_rules import mix_of                         # (0.119 mix) between types: the larger one's that has a level of its own
    for name, _share in mix_of(traits):
        row = next((r for r in rows if r[1] == OF_TYPE.get(name) and r[0] > 0), None)
        if row:
            return row[1:]
    return None


def ready(s: dict, traits: dict, cfg: dict, memory, slider: str, sign: int = 1) -> bool:
    """A young fort of this type that has what it needs to live: what waits for a grown fort may begin."""
    from planner_growth import first_basics
    return on(cfg) and sign * _slider(traits, slider) >= cfg["type_first_slider"] and first_basics(s, cfg, memory, _rooms(cfg)) and _nobody_down(s)


def _nobody_down(s: dict) -> bool:
    d = _d(s.get("dead"))
    return not ({"dead", "dwarves"} & set(_d(s.get("_errors")))) and not d.get("unburied") and not d.get("ghosts") and not care_waiting(s)


def _beds_coming(open_: list) -> int:
    """The beds of the bedroom levels still being dug (once furnished they are among the fort's beds)."""
    return sum(n for p in open_ if p.get("kind") == "bedrooms" and p.get("phase") == "dig" for n in [_d(p.get("summary")).get("beds")] if isinstance(n, int))


def level(s: dict, traits: dict, cfg: dict, memory, allow: dict, open_: list) -> tuple | None:
    """(the start_project action, why) of the type's own first level, None when it stands, is under way or can't come yet."""
    from planner_growth import first_basics
    from planner_type_work import after_stores, library_next
    library = on(cfg) and library_next(s, traits, cfg, memory)        # (0.117) a devout fort's second own level, after its temple
    mine = ("piety", "library", {}) if library else own(traits, cfg) if on(cfg) else None
    if mine is None:
        return None
    slider, kind, shops = mine
    # (0.116 barracks) the played War-hold never had a bed for each (7 for 14, 13 for 20, 19 for 20) and was no young fort with 20
    # dwarves: its barracks came on day 327. With soldiers there, beds under way are beds enough, and a grown fort's comes too
    men = kind == "barracks" and bool(_d(s.get("military")).get("soldiers"))
    if (_slider(traits, "piety") >= cfg["character_piety_bend"] and not library or not (men or library or young_fort(s, cfg)) or player_rules(s)["fort_goal"] == "maintain"
            or len(open_) >= (_d(s.get("projects")).get("max_open") or 2) or not first_basics(s, cfg, memory, _rooms(cfg), _beds_coming(open_) if men else 0)
            or not _nobody_down(s)):
        return None
    b, a = _d(s.get("buildings")), {"type": "start_project", "kind": kind}
    if not allow.get(kind, True) or any(p.get("kind") == kind for p in open_):
        return None
    if kind == "barracks":
        if _d(b.get("zones")).get("Barracks"):
            return None
        a["beds"] = 4
    elif kind == "storage":
        # (0.118y) 300 tiles and more: beside the first hospital they held every new level up, the beds too, for 30 days of digging
        if allow.get("hospital", True) and not _d(_d(s.get("locations")).get("count")).get("HOSPITAL"):
            return None
        # (any pile at all counted as the stores: the first new fort played had two by summer, both for food by the kitchen)
        from planner_building_stores import BASIC_STOCKPILES
        from planner_stores import storage_gap, storage_rows
        rows, begun = storage_rows(s, cfg), getattr(memory, "storage_started", None)
        told = "logistics" not in _d(s.get("_errors")) and all(isinstance(_d(rows.get(k)).get("tiles"), int) for k in MORE_PILES)
        lacks = [k for k in BASIC_STOCKPILES + MORE_PILES if not told or _d(rows.get(k)).get("tiles") == 0]
        if (not told and b.get("stockpiles") or not set(MORE_PILES) & set(lacks)
                or isinstance(begun, int) and 0 <= abs_tick(s) - begun < storage_gap(s, cfg) * TICKS_PER_DAY):
            then = after_stores(slider, kind, cfg)                    # (0.117) its stores are there: its own cloth
            if then is None or not allow.get(then[0], True) or any(p.get("kind") == then[0] for p in open_):
                return None
            kind, shops = then
            a = {"type": "start_project", "kind": kind}
        else:
            a.update(piles=lacks, room_size=7)
    if kind == "library":
        a["bookcases"] = 6
    elif kind == "workshops":
        from planner_capacity import standing
        from planner_metal_later import METAL, waits as metal_waits
        # (0.119c) a smelter that waits for rooms and goods is not asked for here: struck out later, it took the turn of every other level
        held = METAL if metal_waits(s, memory, cfg) else ()
        a["shops"] = [w for w, n in shops.items() if standing(b, w) < n and w not in held]
        if not a["shops"]:
            return None
    from planner_core import Proposal, _refused_wait
    if _refused_wait(memory, Proposal("build", a, "", 6), abs_tick(s), s.get("bridge_version"), s) is not None:
        return None                                     # (one the game keeps refusing holds nothing up)
    what = ", ".join(a["shops"]) if shops else {"barracks": "the barracks", "storage": "the stores, with rooms to spare", "library": "a library"}[kind]
    return a, f"{WORDS[slider]} ({slider.capitalize()} {_slider(traits, slider):+.0f}): {what} before the spare tombs"


def tombs_wait(s: dict, traits: dict, cfg: dict, memory, allow: dict) -> bool:
    """Spare tombs with nobody to bury come after the first hospital, a young fort's own level having gone ahead of them."""
    if (not on(cfg) or memory is None or own(traits, cfg) is None or _slider(traits, "piety") >= cfg["character_piety_bend"] or not young_fort(s, cfg)
            or not allow.get("hospital", True) or not _nobody_down(s) or "locations" in _d(s.get("_errors"))
            or _d(_d(s.get("locations")).get("count")).get("HOSPITAL")):
        return False
    book, now = memory.ext.get("type_first"), abs_tick(s)
    if not isinstance(book, dict):                      # (a save turns an empty {} into [])
        book = memory.ext["type_first"] = {}
    since = book.get("tombs")
    if not isinstance(since, int) or since > now:       # (an older save loaded)
        since = book["tombs"] = now
    return now - since < cfg["type_first_tombs_days"] * TICKS_PER_DAY


def dogs_early(s: dict, cfg: dict, traits, memory=None) -> bool:
    return ready(s, _d(traits), cfg, memory, "militarism")


def goods_early(s: dict, cfg: dict, traits, memory=None) -> bool:
    return ready(s, _d(traits), cfg, memory, "trade")
