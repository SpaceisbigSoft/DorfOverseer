"""(0.115) What the first new fort ever played (the scene `found`, 25 Dec 2026: seven dwarves, 340 days) showed of the
first year's food and drink. Read by planner_farms and planner_stores.

  drink into the pots   three times within a day or two the drink fell by what the meals rose: day 63 to 65 by 25, day
                        141 to 145 by 82 (7.8 to 2.2 a head) with 161 fruits in store. The ban on it stood for the
                        meals' worth alone. Now: none while drink is under its target and there is other food to cook.
  fields too early      42 tiles were laid on the first day under the open sky; the fort had seeds of underground crops
                        only, and nothing grew on them all year. Now: only for seeds that grow there.
  fields too late       two asks before there was a staircase to dig from were booked as refusals like that of day 34,
                        and doubled its wait to 112 days: first field on day 146. Now: no ask before the staircase, and
                        a young fort with seeds and no underground field asks again after 7, 14, 28 days.
  (0.116) meals of what no cook takes
                        two meal orders of day 87 made nothing till day 141: 121 growths lay in store as 63 "food stacks"
                        and no cook could use one. They were hurried three times each beside a brew with no plant left:
                        nine of the first eleven orders put first. Now: meals by cook_stacks (the bridge's count of solid
                        food a cook may take), and what has nothing to be made of is not hurried.
  (0.116) raw fish      a fisherman brought in 46 in the year and no fishery was ever dug (its line is 50): nobody can
                        eat or cook one uncleaned. Now: from two a head on in a small fort.
  (0.118) soil taken    three of the seven new forts of 26 Dec stood on a hillside (Deep mine, Hermit hold, game 8's
                        War-hold): the first shops were placed in the one soil level under a roof, and the farm asked
                        for in the same breath had no place left ("overlaps another AI project"). First plots on day
                        41, 67 and 68, on the floors of finished halls; the other four forts had a farm level marked
                        on day 18. Now the farm level is placed first; the shops go beside or under it, and are still
                        dug first (`urgent`). tests/embark_world.py: farm refused before on two such hills, both placed now.
  (0.118h) no field in two years
                        the night of 27 Dec, a new Deep mine: ten asks, each refused (no soil within a corridor of its one
                        stair), and the field under the sky taken off the ask each time, because the type builds nothing up
                        there. 65 seeds of underground crops and some 110 of brewable surface crops lay unused; all its drink
                        came of wild plants, and from summer of the second year there was none to brew: 12.4 drinks a
                        head on day 151 fell to 0.4 (32 dwarves). Now the last resort of every type is a field under the sky by the
                        gate (sky_last), and a fort without a field gathers for its stills from the drink's target, not
                        from 2 a head (wild_brew).
"""
from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY

FIELD_DAYS, FIELD_DAYS_MOST = 7, 28
YOUNG_MEALS, YOUNG_FOOD = 7, 14           # cooked meals, and all food, a head in a young fort: one ate 2 to 5 meals in its first year
FED, FED_KEPT = 5, 3                      # food a head, meals and raw, from which a young fort's drink feeds nobody; under which it may
OTHER_FOOD, OTHER_FOOD_KEPT = 2, 1        # units of raw food a head from which the cooks can do without drink; under which not


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def drink_for_cups(s: dict, memory, cfg: dict) -> bool:
    """Is the drink wanted in the cups, and is there something else to cook?"""
    from planner_core_fort import RAW_FOOD
    from planner_guests import mouths
    st = _d(s.get("stocks"))
    drink, meals = st.get("drink"), st.get("prepared_meals")
    if memory is None or "stocks" in _d(s.get("_errors")) or "error" in st \
            or any(not isinstance(v, int) or isinstance(v, bool) for v in (drink, meals)):
        return False
    held = getattr(memory, "drink_cook_ban", False) is True
    citizens = max(1, _n(_d(s.get("dwarves")).get("total")))
    if drink <= 0 or drink >= mouths(s, citizens, cfg, True) * cfg["drink_per_dwarf"] * (1.2 if held else 1.0):
        return False
    # (a grown fort's plants may all be kept from the cooks for seed or the still: there the meals alone say it)
    raw = sum(_n(st.get(k)) for k in RAW_FOOD) if citizens < cfg["young_fort"] else 0
    if young_fed(s, cfg, held):
        return True
    return (raw >= citizens * (OTHER_FOOD_KEPT if held else OTHER_FOOD)
            or meals >= citizens * cfg["meals_per_dwarf"] * (0.5 if held else 0.75))


def young_fed(s: dict, cfg: dict, held: bool) -> bool:
    """(0.116) Few meals is not hunger where fruit, plants and fish are eaten raw. In the five new forts of 26 Dec the ban on
    cooking drink went at "only 28 meals for 7" with 10 to 29 food a head; 80 to 200 drink a fort became meals, some 50 at
    one meal, and whole stacks of those rotted in the kitchen. Raw fish is not counted: nobody eats it uncleaned."""
    from planner_core_fort import RAW_FOOD
    st, citizens = _d(s.get("stocks")), max(1, _n(_d(s.get("dwarves")).get("total")))
    return (citizens < cfg["young_fort"]
            and _n(st.get("prepared_meals")) + sum(_n(st.get(k)) for k in RAW_FOOD) >= citizens * (FED_KEPT if held else FED))


def meals_line(s: dict, cfg: dict, target: float, stock: float = 1.0) -> float:
    """(0.116) The meals a young fort keeps: YOUNG_MEALS a head, and as many more as its raw food falls short of YOUNG_FOOD a
    head in all (both by its Stockpile slider); never more than it wanted before. The five new forts of 26 Dec cooked for
    12 to 24 a head (345 meals for 15) with 11 to 28 food a head: 244 to 305 made, 20 to 57 eaten, 39 to 134 rotted.
    Raw plants, fish and fruit keep in the piles, and are eaten as they are."""
    from planner_core_fort import RAW_FOOD
    n = _n(_d(s.get("dwarves")).get("total"))
    if n <= 0 or n >= cfg["young_fort"]:
        return target
    raw = sum(_n(_d(s.get("stocks")).get(k)) for k in RAW_FOOD)
    return min(target, max(n * YOUNG_MEALS * max(1.0, min(1.5, stock)), n * YOUNG_FOOD * max(1.0, min(2.0, stock)) - raw))


def cook_stacks(s: dict) -> int | None:
    """Stacks of solid food the cooks may take now; None: not told (an older bridge, a failed read)."""
    v = _d(s.get("farms_kitchen")).get("cook_stacks")
    return v if isinstance(v, int) and not isinstance(v, bool) and "farms_kitchen" not in _d(s.get("_errors")) else None


def nothing_for(s: dict, recipe: str, order_id=None) -> bool:
    """Is there surely nothing in store this brew or meal could be made of?"""
    if recipe in ("prepare_easy_meal", "prepare_fine_meal", "prepare_lavish_meal"):
        return cook_stacks(s) == 0
    key = {"brew_drink": "brewable_plants", "brew_drink_from_fruit": "brewable_growths"}.get(recipe)
    if key is None or "supplies" in _d(s.get("_errors")) or _d(s.get("supplies")).get(key) != 0:
        return False
    # (a job that holds its barrel already may hold its plants too)
    return not _d(_d(s.get("farms_watch")).get("brew_holding")).get(str(order_id))


def fishery_line(s: dict, cfg: dict) -> int:
    """So many raw fish are worth a fishery."""
    return min(cfg["fishery_raw_fish"], max(1, 2 * _n(_d(s.get("dwarves")).get("total"))))


def seeds_for(s: dict, underground: bool) -> int | None:
    """Seeds in store of crops that grow there; None when the report names no crops."""
    crops = [c for c in _d(_d(s.get("farms")).get("crops")).values() if isinstance(c, dict)]
    if not crops:
        return None
    return sum(_n(c.get("seeds")) for c in crops if bool(c.get("underground")) is underground
               and (c.get("seasons") is None or _l(c.get("seasons"))))


def sky_fields(s: dict, cfg: dict) -> bool:
    """May the fort's first field lie under the open sky?"""
    n = seeds_for(s, False)
    return n is None or n >= cfg["seeds_per_plot"] or (seeds_for(s, True) or 0) < cfg["seeds_per_plot"]


# --- (0.119) fields follow the seeds -------------------------------------------------------------
# The new Garden fort of 28 Dec had no field under the sky in four years: 498 seeds of surface crops waited, 28 of its 34
# plots under the ground lay bare with 2 seeds for them, and 180 more tiles were laid there.

GARDEN_SKY_SEEDS = 20             # brewable surface seeds at which a Garden fort lays its first field under the sky
SKY_LEAST, SKY_MORE = 9, 20       # tiles of a first field, and of an addition, at least


def garden_fields(traits: dict, cfg: dict) -> bool:
    """A fort whose fields belong under the sky: Agriculture and Surface as high as the garden court asks."""
    return (_n(_d(traits).get("agriculture")) >= cfg["garden_court_agriculture"]
            and _n(_d(traits).get("surface")) >= cfg["garden_court_surface"])


def under_room(s: dict, live: list) -> int | None:
    """Tiles the underground seeds in store could still fill past the bare plots there; None: no such plots, or not told."""
    under = [p for p in live if p.get("underground")]
    seeds = seeds_for(s, True)
    if not under or seeds is None:
        return None
    # (a dead plot grows none of those seeds, or it were not dead: it takes none of them)
    return seeds - sum(_n(p.get("tiles")) for p in under if p.get("fallow") and not p.get("dead"))


def sky_seeds(s: dict) -> int:
    """Seeds of brewable surface crops that grow this season or the next (the bridge's own test, surface_grows)."""
    fm, names = _d(s.get("farms")), ("spring", "summer", "autumn", "winter")
    i = names.index(fm["season"]) if fm.get("season") in names else 0
    soon = {names[i], names[(i + 1) % 4]}
    return sum(_n(v.get("seeds")) for v in _d(fm.get("crops")).values()
               if isinstance(v, dict) and v.get("brews") and not v.get("underground") and soon & set(_l(v.get("seasons"))))


def sky_field(s: dict, memory, traits: dict, cfg: dict, citizens: int, live: list, target: int) -> tuple[int, str] | None:
    """Tiles of plots to lay under the sky now, and why. A Garden fort: as soon as it has the seeds, up to half its fields.
    Any other fort but one that keeps under the ground: when its underground seeds don't fill the plots there."""
    import customs
    import masterplan
    from dig_keepers import founding
    from planner_booze import field_danger
    from planner_stores import plants_plenty
    if (memory is None or {"farms", "stocks"} & set(_d(s.get("_errors"))) or getattr(memory, "farm_crops_player", False)
            or masterplan.underground_only(traits) or customs.keeps_under(traits) or founding(s) or field_danger(s)):
        return None
    # (room: 1 to 3 tiles are no field, the rule for those below asks for 4 at least)
    garden, seeds, room = garden_fields(traits, cfg), sky_seeds(s), under_room(s, live)
    if seeds < (GARDEN_SKY_SEEDS if garden else cfg["surface_farm_seeds"]):
        return None
    if not garden and (room is None or room > 3 or plants_plenty(s, memory, cfg, citizens)):
        return None
    have = sum(_n(p.get("tiles")) for p in live if not p.get("underground") and not p.get("dead"))
    top = max(cfg["surface_farm_tiles"], target // 2) if garden else cfg["surface_farm_tiles"]
    n = min(top, seeds) - have
    if n < (SKY_MORE if have else SKY_LEAST):
        return None
    return n, (f"{seeds} seeds of brewable surface crops wait"
               + (" and a Garden fort's fields lie under the sky" if garden else
                  f", and the plots under the ground have no seeds left to fill them ({seeds_for(s, True)})")
               + f": lay out {n} tiles of plots under the sky, by the gate where there is room")


def searched(why) -> bool:
    """(0.118o) Does this refusal of a farm level say the ground was looked through (lua ai-builder-farms, farm_level_why)? One for want
    of a free project or of a way to the stairs says nothing of the soil."""
    return any(x in str(why or "") for x in ("no soil on any level", "there is soil at"))


def sky_last(s: dict, memory, cfg: dict) -> bool:
    """(0.118h) No soil under the ground, as the last search said, no field there, and seeds that grow under the sky."""
    if cfg.get("farm_sky_last_on") is False or not searched(getattr(memory, "farm_failure", "")):
        return False
    fm = _d(s.get("farms"))
    return ("error" not in fm and "farms" not in _d(s.get("_errors")) and not _n(fm.get("plots_underground"))
            and (seeds_for(s, False) or 0) >= cfg["seeds_per_plot"])


def sky_asked(memory, action: dict, ok, now: int) -> None:
    """A refused ask that looked under the sky too is kept: only then has the wait after a refusal a reason up there."""
    if ok is True:
        memory.ext.pop("farm_sky", None)
    elif ok is False and action.get("outside"):
        memory.ext["farm_sky"] = {"at": now}


def sky_unasked(memory) -> bool:
    return not isinstance(memory.ext.get("farm_sky"), dict)


def wild_brew(s: dict, memory, cfg: dict) -> bool:
    """(0.118h) A fort without a field, its drink under the target and little a still can brew: the wild plants are all its
    drink, and by winter few stand. (The ordinary line, 2 drinks a head, came on day 313 of the Deep mine's second year.)"""
    from planner_farms import drink_below_target, has_farms
    if cfg.get("gather_wild_brew_on") is False or {"stocks", "supplies", "farms"} & set(_d(s.get("_errors"))) or has_farms(s):
        return False
    pop, sup = _n(_d(s.get("dwarves")).get("total")), _d(s.get("supplies"))
    return (pop > 0 and "brewable_plants" in sup and drink_below_target(s, pop, cfg, memory)
            and _n(sup.get("brewable_plants")) + _n(sup.get("brewable_growths")) < pop)


def fields_soon(s: dict, memory, cfg: dict, now: int) -> bool | None:
    """A young fort with underground seeds and no field for them: does it still wait after a refusal? None: the usual wait."""
    fm = _d(s.get("farms"))
    if (_n(_d(s.get("dwarves")).get("total")) >= cfg["young_fort"] or _n(fm.get("plots_underground"))
            or (seeds_for(s, True) or 0) < cfg["seeds_per_plot"]):
        return None
    from planner_retry_wait import RETRY_BOOK, fail_count
    n = fail_count(memory, "farms")
    at = _d(_d(_d(getattr(memory, "repeat_book", None)).get(RETRY_BOOK)).get("farms")).get("at")
    if not n or not isinstance(at, int):
        return None
    return 0 <= now - at < min(FIELD_DAYS_MOST, FIELD_DAYS * 2 ** min(n - 1, 5)) * TICKS_PER_DAY


# --- hands and beds ---------------------------------------------------------------------------

def _jobs(s: dict, kind: str) -> int:
    return _n(_d(_d(s.get("jobs")).get("by_type")).get(kind))


def picking_glut(s: dict, cfg: dict) -> bool:
    """More plants marked for picking than the fort can want: they lie before every hand that comes free."""
    return _jobs(s, "GatherPlants") > cfg["gather_jobs_max"]


FRUIT_FOOD, FRUIT_FOOD_LOW = 20, 12       # food a head at which a young fort's fruit zone rests, and goes again


def fruit_enough(s: dict, cfg: dict, paused: bool) -> bool | None:
    """Has a young fort fruit enough, to eat and for its stills? (day 145: 159 fruits to pick for 10 hands, 22.8 food a
    head and 28 plants to brew in store; a brew, a cistern's buckets and the furniture waited.) None: not a young fort."""
    from planner_core_fort import food_per_dwarf
    pop, sup = _n(_d(s.get("dwarves")).get("total")), _d(s.get("supplies"))
    if not 0 < pop < cfg["young_fort"] or {"stocks", "supplies"} & set(_d(s.get("_errors"))) or "brewable_growths" not in sup:
        return None
    brew = _n(sup.get("brewable_growths")) + _n(sup.get("brewable_plants"))
    return (food_per_dwarf(s) >= (FRUIT_FOOD_LOW if paused else FRUIT_FOOD)
            and brew >= (pop / 3 if paused else pop))


GROWN_FOOD, GROWN_FOOD_LOW = 40, 20      # ...and a grown one's


def fruit_plenty(s: dict, paused: bool) -> bool:
    """(0.119) A grown fort with fruit enough: B (27 Dec) had 45 food a head and 2,800 plants to brew, and its zone kept
    250 to 358 jobs waiting for two years, for the pause asked 150 food a head."""
    from planner_core_fort import food_per_dwarf
    pop, sup = _n(_d(s.get("dwarves")).get("total")), _d(s.get("supplies"))
    if pop <= 0 or {"stocks", "supplies"} & set(_d(s.get("_errors"))) or "brewable_plants" not in sup:
        return False
    return (food_per_dwarf(s) >= (GROWN_FOOD_LOW if paused else GROWN_FOOD)
            and _n(sup.get("brewable_plants")) >= pop * (1 if paused else 2))


def many_bedless(s: dict) -> bool:
    """A quarter of the fort (three at least) without a bedroom: their level is a need, and takes no ordinary slot.
    (Day 117: 7 households without, and a shrine, a cistern, a smithy and two levels short of one box held every slot.)"""
    h, pop = _d(s.get("homes")), _n(_d(s.get("dwarves")).get("total"))
    if "error" in h or "homes" in _d(s.get("_errors")):
        return False
    for p in _l(_d(s.get("projects")).get("open")):
        if isinstance(p, dict) and p.get("kind") == "bedrooms" and (
                p.get("phase") != "furnish" or _n(_d(p.get("furnish")).get("days")) < 7):
            return False                   # (its rooms are being given out: the count of the roomless follows)
    # (households, and the grown without a room: the lower, a couple needs one room and an old count of one is no need)
    lack = [_n(h[k]) for k in ("rooms_wanted", "adults_roomless") if k in h]
    return bool(lack) and min(lack) - _n(h.get("free_bedrooms")) - _n(h.get("free_waiting")) >= max(3, pop / 4)


def farm_first(s: dict, cfg: dict, proposals: list) -> None:
    """(0.118) The first levels of a fort: its farm level before the others, in the same cycle; nothing else is moved."""
    pr = _d(s.get("projects"))
    if cfg.get("farm_first_on") is False or "projects" in _d(s.get("_errors")) or pr.get("open") or pr.get("done_total") != 0:
        return
    farm = next((p for p in proposals if p.action.get("type") == "farm_plots" and p.action.get("dig") is True), None)
    at = next((i for i, p in enumerate(proposals) if p.action.get("type") == "start_project"), None)
    if farm is None or at is None:
        return
    levels = [p.priority for p in proposals if p.action.get("type") == "start_project"]
    farm.priority = min(farm.priority, *levels)
    if proposals.index(farm) > at:
        proposals.remove(farm)
        proposals.insert(at, farm)
