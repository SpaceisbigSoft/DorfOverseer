"""(0.118 4.9) A land where nothing grows: no soil on any level the stairs reach, no shrub to gather (a glacier, bare rock).

Played without a game (tools/ground_years.py) such a fort ate its wagon empty by day 80 and starved: it waited for farms that
can't be ("food first: no farm yet"), its trade depot and its goods for the caravan waited for food in store, the caravan was
asked for food for 100 days at the most, and the wagon's four grazers starved beside it, uneaten.

barren(memory)      why nothing grows here ("" where something does, or nobody knows yet)
known               what the farm's own search found, kept from cycle to cycle (note_cycle)
lines(...)          food and drink bought to last until the next caravan
herd_rule           grazing animals no grass can feed go to the butcher, one after another
"""
from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, abs_tick, has_rule
from util import conf_soft, int_or_zero

__all__ = ["CONFIG", "barren", "known", "lines", "herd_rule"]

CONFIG = {
    "barren_on": True,
    "barren_shrubs": 20,            # this many shrubs in reach: plants are gathered, the land feeds its fort
    "barren_food_pd": 30,           # food a dwarf wanted from a caravan (0.1 a day: most of a year)
    "barren_drink_pd": 20,          # drink a dwarf (0.07 a day)
    "barren_herd_on": True,         # grazers without any grass to the butcher
    "barren_herd_days": 14,         # days without grass before the first goes
    "barren_last_food_pd": 2,       # under so much food a dwarf the other tame animals too (0: never)
    "barren_herd_again_days": 6,    # days between two
}
NO_SOIL = ("no soil on any level", "not soil (crops need soil)")
NO_GRASS = "no living grass"


def _book(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("barren"))


def barren(memory, cfg: dict | None = None) -> str:
    if conf_soft(cfg or {}, "barren_on") is False:
        return ""
    return str(_book(memory).get("why") or "")


def known(s: dict, memory, cfg: dict) -> None:
    """Soil once found, a field once laid or shrubs in reach end it at once."""
    book = memory.ext.setdefault("barren", {})
    fails, now = str(getattr(memory, "farm_failure", "") or ""), abs_tick(s)
    if "farms" not in _d(s.get("_errors")) and "labor" not in _d(s.get("_errors")):
        fields = int_or_zero(_d(s.get("farms")).get("tiles")) or any(
            isinstance(p, dict) and p.get("kind") == "farms" for p in _l(_d(s.get("projects")).get("open")))
        shrubs = int_or_zero(_d(s.get("labor")).get("shrubs"))
        if fields or shrubs >= int(cfg.get("barren_shrubs") or 20) or "there is soil at" in fails:
            book.pop("why", None)
        elif any(x in fails for x in NO_SOIL):
            book["why"] = "nothing grows here: no soil on any level the stairs reach, and no shrubs to gather"
    if "society" in _d(s.get("_errors")) or "grazers_unpastured" not in _d(s.get("society")):
        return                                       # not read: their days run on
    grassless = NO_GRASS in str(getattr(memory, "pasture_failure", "") or "") and int_or_zero(_d(s.get("society")).get("grazers_unpastured"))
    if not grassless:
        book.pop("grass", None)
    elif not isinstance(book.get("grass"), int) or book["grass"] > now:
        book["grass"] = now


def lines(s: dict, cfg: dict, memory, citizens: int, food: float, drink: float) -> tuple[float, float]:
    """(food, drink) a fort buys up to: the usual, on such a land enough for most of a year."""
    if not barren(memory, cfg):
        return food, drink
    return max(food, citizens * float(cfg.get("barren_food_pd") or 0)), max(drink, citizens * float(cfg.get("barren_drink_pd") or 0))


def herd_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg, memory = ctx.cfg, ctx.memory
    why = barren(memory, cfg)
    if why:
        notes.append(f"{why}: the fort lives on what it brought, on its animals and on the caravans; its depot and goods to sell come first")
    book, now = _book(memory), abs_tick(s)
    since = book.get("grass")
    if conf_soft(cfg, "barren_herd_on") is not True or has_rule(getattr(memory, "culture", None), "no_slaughter"):
        return
    waiting = int_or_zero(_d(s.get("society")).get("grazers_unpastured"))
    if not isinstance(since, int) or now - since < int(cfg.get("barren_herd_days") or 14) * TICKS_PER_DAY:
        waiting = 0
    none = book.get("none")                          # none of them may go (pets, out of the butcher's reach): the other animals meanwhile
    if isinstance(none, int) and 0 <= now - none < int(cfg.get("barren_herd_days") or 14) * TICKS_PER_DAY:
        waiting = 0
    from planner_core import food_per_dwarf
    tame = int_or_zero(_d(s.get("others_on_map")).get("tame_animals"))
    known_food = "prepared_meals" in _d(s.get("stocks")) and "stocks" not in _d(s.get("_errors"))
    any_ = bool(not waiting and why and tame and known_food and food_per_dwarf(s) < float(cfg.get("barren_last_food_pd") or 0))
    if not (waiting or any_):                        # (another rule's wish for an animal may be refused every time: the bridge marks one at a time)
        return
    from planner_core import _has_shop
    if not _has_shop(_d(s.get("buildings")), "Butchers"):
        if not any("Butchers" in _l(_d(p.action).get("shops")) for p in proposals) and not any(
                "Butchers" in (_l(_d(q.get("summary")).get("workshops"))) for q in _l(_d(s.get("projects")).get("open")) if isinstance(q, dict)):
            proposals.append(Proposal("barren_butcher", {"type": "start_project", "kind": "workshops", "shops": ["Butchers"], "urgent": True},
                                      (f"{waiting} grazing animal(s) starve on a land without grass" if waiting else "the food is nearly gone")
                                      + " and no butcher's shop stands: build one", 3))
        return
    last = book.get("herd")
    if isinstance(last, int) and 0 <= now - last < int(cfg.get("barren_herd_again_days") or 6) * TICKS_PER_DAY:
        return
    if any_:
        proposals.append(Proposal("barren_herd", {"type": "slaughter_one", "starving": True, "any": True},
                                  f"{food_per_dwarf(s):g} food a dwarf, and nothing grows here: one of the {tame} tame animal(s) to the butcher "
                                  "(no pet, no war or hunting animal)", 2))
        return
    proposals.append(Proposal("barren_herd", {"type": "slaughter_one", "starving": True},
                              f"{waiting} grazing animal(s) have no grass within reach since {(now - since) // TICKS_PER_DAY} days and would "
                              "starve: one of them to the butcher, its meat for the dwarves", 3))


def record(action: dict, reply: dict, memory, now: int) -> None:
    a, r = _d(action), _d(reply)
    if a.get("starving") is not True:
        return
    if r.get("ok") is True:
        memory.ext.setdefault("barren", {})["herd"] = now
    elif r.get("ok") is False and r.get("rejected") and not r.get("waiting") and not a.get("any"):
        memory.ext.setdefault("barren", {})["none"] = now
