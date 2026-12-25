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


def free_miners(s: dict, cfg: dict, proposals: list) -> None:
    """(0.109.1) Drink or meals short: the miners kept to digging brew, plant and cook again."""
    n = sum(1 for r in _l(_d(s.get("labor")).get("miners_now")) if isinstance(r, dict) and r.get("kept"))
    if n and not fed(s, cfg):
        from planner_core import Proposal
        proposals.append(Proposal("free_miners", {"type": "free_miners"},
                                  f"drink or meals are short: the {n} miner(s) kept to digging go back to all their work", 1))


def keep_miners(s: dict, cfg: dict, dig: dict) -> int:
    """(0.109 x3) How many miners to keep to digging for a level that stands still: its jobs wait
    for a miner in open, dry, cold reach. The bench, 23 Dec: 4 miners, 4 picks held, 11 dwarves
    on every other labour, nobody idle: no tile dug in 45 days, at priority 1 too, but in the 10
    days of an alarm that stopped the other work. Half the miners at most, the rest as before."""
    miners = int(_d(s.get("labor")).get("miners") or 0)
    if not fed(s, cfg, FED):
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
