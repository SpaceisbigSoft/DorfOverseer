"""(0.109 x3) How many miners are kept to digging for a level that stands still, and what they do."""

from __future__ import annotations

from digest import _d, _l

# (0.109 x3) what the report says of a tile whose dig job nobody can take (lua dig_progress)
DIG_BARRED = ("can't reach", "no open ground", "warm stone", "hidden", "aquifer", "damp")


FED = 1.5        # (0.109.1) nobody is kept under so many times the urgent line; those kept are let go at the line itself


def stocks_read(s: dict) -> bool:
    """(0.110) Are both drink and meals counted? One that is missing is no sign that there is enough."""
    x = _d(s.get("stocks"))
    return "stocks" not in _d(s.get("_errors")) and not x.get("error") and all(
        isinstance(x.get(k), (int, float)) and not isinstance(x.get(k), bool) for k in ("drink", "prepared_meals"))


def fed(s: dict, cfg: dict, times: float = 1.0) -> bool:
    """Drink and meals at `times` the urgent line or over; a stocks section that failed, or lacks one of the two, is not."""
    if not stocks_read(s):
        return False
    mouths = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    return not any(isinstance(n := _d(s.get("stocks")).get(k), (int, float))
                   and n < times * mouths * cfg[f"urgent_{line}_per_dwarf"] for k, line in (("drink", "drink"), ("prepared_meals", "meals")))


def _workshops(s: dict) -> dict | None:
    """{kind: how many}; None when the report has none to read (an empty one comes as [])."""
    b = s.get("buildings")
    if not isinstance(b, dict) or "error" in b or "buildings" in _d(s.get("_errors")) or "workshops" not in b:
        return None
    return _d(b["workshops"])


def founding(s: dict) -> bool:
    """(0.115) Does the fort stand without its first staircase?"""
    f = _d(s.get("founding"))
    return f.get("stairs") is False and "error" not in f and "founding" not in _d(s.get("_errors"))


def nothing_to_make_with(s: dict, cfg: dict) -> bool:
    """(0.115) A young fort with neither still nor kitchen: nobody can brew or cook till both are dug."""
    shops = _workshops(s)
    return (shops is not None and not shops.get("Still") and not shops.get("Kitchen")
            and int(_d(s.get("dwarves")).get("total") or 0) < cfg["young_fort"])


def dig_fed(s: dict, cfg: dict, times: float = 1.0) -> bool:
    """(0.115) `fed`, as the digging reads it. The first new fort (25 Dec, `found`): 0 meals till day 58, for want of
    a kitchen, so its one miner was never spared "to brew, plant and cook": he picked fruit with the other six, and the
    first tile of the staircase the kitchen hangs on fell on day 29. While a young fort has no still the drink line says
    nothing of the miners, and without a kitchen, or with raw food in plenty, the meals line does not."""
    if fed(s, cfg, times):
        return True
    shops = _workshops(s)
    pop = int(_d(s.get("dwarves")).get("total") or 0)
    if shops is None or not stocks_read(s) or not 0 < pop < cfg["young_fort"]:
        return False
    from planner_core_fort import food_per_dwarf
    st = _d(s.get("stocks"))
    drink = not shops.get("Still") or st["drink"] >= times * pop * cfg["urgent_drink_per_dwarf"]
    meals = (not shops.get("Kitchen") or st["prepared_meals"] >= times * pop * cfg["urgent_meals_per_dwarf"]
             or food_per_dwarf(s) >= cfg["found_food_per_dwarf"] * min(1.0, times / FED))
    return drink and meals


FOOD_HEAD = 6       # (0.117) food of every kind a head, three seasons of it, with which one digs on though meals are few


def one_digs_on(s: dict, cfg: dict, was: int) -> bool:
    """(0.117) Meals are below their line, but nobody goes hungry: drink over its own, food enough of every kind. Then the
    crew shrinks to one and not to none. The War-hold of 26 Dec: seven migrants came on day 90, that halved the meals a
    head to 2, 8.5 of all food a head lay in store; nobody dug for 35 days with 336 tiles marked and seven dwarves
    without a bed. One who digs already stays at the line itself; none is begun under half as much again."""
    if not stocks_read(s):
        return False
    from planner_core_fort import food_per_dwarf
    times = 1.0 if was else FED
    mouths = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    return s["stocks"]["drink"] >= times * mouths * cfg["urgent_drink_per_dwarf"] and food_per_dwarf(s) >= times * FOOD_HEAD


def digs_on(s: dict, cfg: dict) -> bool:
    """(0.117) Is anybody left to dig: the store is no reason not to, or the crew stands all the same?"""
    n = _d(s.get("dig_crew")).get("n")
    return dig_fed(s, cfg) or isinstance(n, int) and not isinstance(n, bool) and n > 0


def free_miners(s: dict, cfg: dict, proposals: list) -> None:
    """(0.109.1) Drink or meals short: the miners kept to digging brew, plant and cook again."""
    n = sum(1 for r in _l(_d(s.get("labor")).get("miners_now")) if isinstance(r, dict) and r.get("kept"))
    if n and not dig_fed(s, cfg):
        from planner_core import Proposal
        proposals.append(Proposal("free_miners", {"type": "free_miners"},
                                  f"drink or meals are short: the {n} miner(s) kept to digging go back to all their work", 1))


def keep_miners(s: dict, cfg: dict, dig: dict) -> int:
    """(0.109 x3) How many miners to keep to digging for a level that stands still: its jobs wait
    for a miner in open, dry, cold reach. The bench, 23 Dec: 4 miners, 4 picks held, 11 dwarves
    on every other labour, nobody idle: no tile dug in 45 days, at priority 1 too, but in the 10
    days of an alarm that stopped the other work. Half the miners at most, the rest as before."""
    miners = int(_d(s.get("labor")).get("miners") or 0)
    if not dig_fed(s, cfg, FED):
        return 0
    if not miners or not int(dig.get("queued") or 0) or not any(
            "no worker" in str(w) and not any(b in str(w) for b in DIG_BARRED) for w in _l(dig.get("waiting"))):
        return 0
    return max(0, min(int(cfg.get("dig_keep_miners") or 0), max(1, miners // 2)))


OWN_DIGS = ("projects", "labor", "stocks", "werewatch", "water", "waterworks", "cavern_way", "descent")
WATER_SETTLED = ("done", "running", "held", "retired")         # any other stage has its hole, plug or farm still to dig
WAY_NO_DIG = ("none", "refused", "lever", "lever_building", "hatch", "hatch_building", "link", "linking",
              "door", "door_building", "ready")                # and bridge_...: ai-cavern-way status()


def fort_digs(s: dict) -> str:
    """(0.109.4) What of the fort's own, outside the projects, still has tiles to dig ("" when nothing): a cistern
    or water work not settled, the cavern way, the stair past the cavern. What is unread counts as one."""
    errors = {str(k).split(".")[0] for k in _d(s.get("_errors"))}
    for k in OWN_DIGS:
        v = s.get(k)
        if k in errors or not isinstance(v, dict) or not v or "error" in v:
            return f"{k} unread"
    water, works = s["water"], s["waterworks"].get("works")
    cis = water.get("cistern_status")                          # (null while there is none)
    if water.get("cistern_status_error") or not (cis is None or isinstance(cis, (dict, list))):
        return "water unread"
    if works is None or not isinstance(works, (dict, list)):
        return "waterworks unread"
    rows = [("cistern", cis)] if cis else []
    rows += list(works.items()) if isinstance(works, dict) else [("work", r) for r in works]
    for name, r in rows:
        if not isinstance(r, dict) or r.get("stage") not in WATER_SETTLED or r.get("dig_left"):
            return str(name)
    way = str(s["cavern_way"].get("state"))
    if way not in WAY_NO_DIG and not way.startswith("bridge_"):
        return "cavern_way"
    return "" if s["descent"].get("state") in ("none", "built", "blocked") else "descent"


def ruler_may_keep(s: dict, memory, cfg: dict, p: dict, open_: list, seen: dict, still_ticks: int) -> bool:
    """(0.109.4) May miners be kept for the ruler's own level p? Only while the fort has no digging of its own
    they could be wanted for: every other level cut off, or a well that stands as still (those kept dig that
    too), nothing urgent, no walled cell to dig. The bench, 24 Dec: 11 miners, all at the kitchen, the fields
    and the piles; the ruler's tavern in reach, 0 of 127 tiles in 31 days, and three raises said "2 miner(s)
    kept" while the game's side kept none for a level at priority 4."""
    import ruler_place
    from planner_core import abs_tick
    if not ruler_place._on(cfg, "ruler_dig_keep_on") or ruler_place.danger(s, memory):
        return False
    if fort_digs(s) or s["werewatch"].get("digging"):
        return False
    now = abs_tick(s)
    for q in open_:
        if q is p or q.get("phase") != "dig":
            continue
        dig, reach = _d(q.get("dig")), _d(_d(q.get("dig")).get("reach"))
        since = _d(seen.get(str(q.get("id"))))
        still = (since.get("dug") == int(dig.get("dug") or 0) and isinstance(since.get("tick"), int)
                 and now - since["tick"] >= still_ticks)
        cut_off = reach.get("reachable") == 0 and reach.get("partial") is not True
        if q.get("urgent") or not (cut_off or (q.get("kind") == "well" and still and not dig.get("digging"))):
            return False
    return True


def miners_doing(s: dict) -> str:
    rows = [r for r in _l(_d(s.get("labor")).get("miners_now")) if isinstance(r, dict)]
    return (" (the miners now: " + ", ".join(
        str(r.get("job")) + ("" if r.get("pick") is not False else " with no pick") + (" (kept)" if r.get("kept") else " (assigned work only)" if r.get("only") else "")
        for r in rows) + ")") if rows else ""
