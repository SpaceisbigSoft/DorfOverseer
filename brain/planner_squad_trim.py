"""planner_squad_trim: soldiers back to civilian life when the army is bigger
than the fort wants (item8, the player, 26 Nov: "Trim to its slider").

E (Deep mine, Militarism 0: the slider asks 10% of the citizens) kept 39
soldiers in 4 squads of ~100 citizens (~42% of the adults), its soldiers the
fort's most unmet (19 badly missing friends, a drink or prayer). Three
things held it there: the defence floor kept the third of the adults for two
years after a forgotten beast had gone (planner_defence_floor: the cap now
eases to the slider's share once the map is quiet), Goblin-haunted's quarter
more was put on top of the floor (31 made 39: now on the slider's number
alone), and the trim never ran while 5+ civilians badly wanted to train (14
in E): the fill could only ever add.

The trim (lua/ai-military-draft.lua trim: the unhappiest and those badly
missing friends, a drink or prayer first, then the least skilled at arms;
never a squad leader, one who longs to fight (0.109.5: in a warlike fort, whose
veterans stay, the recruits who long to train go last instead: `trim_longing_on`),
a squad out on orders or the training squad):
- begins once the soldiers are more than `trim_margin_min` (or
  `trim_margin_share` of the wanted number) over it, and once begun (a trim
  in the last `trim_continue_days`) goes on down to the wanted number, which
  is never below the defence floor nor the guard of 3 (soldiers_wanted);
- never while a real threat is on the map (one that can reach the dwarves,
  an invader, or a great danger that can reach them: the defence floor's
  `real`; a beast sealed in the caverns doesn't hold it for years), a dwarf is berserk, a
  fight is under way (memory.fight, `fight_freeze_days`) or the keen lift is
  held (a crisis: the wanted number is raised for the keen on purpose);
- at most `max_trim_per_cycle` a time, `trim_week_max` a week and a squad's
  worth (`trim_season_max`) a season (memory.trimmed, written by
  planner_record).
"""

from __future__ import annotations

from digest import _d
from planner_core import TICKS_PER_DAY, _traits, abs_tick

__all__ = ["green_left", "hold_why", "trim_plan", "trimmed_since", "note_slider"]


def note_slider(s: dict, memory) -> None:
    """(0.109.1) Each cycle before planning: when Militarism was last lowered (the first look
    counts as lowered: the War-hold preset fell from 150 to 124 with this version)."""
    if memory is None or "settings" in _d(s.get("_errors")) or not isinstance(s.get("settings"), dict):
        return
    from planner_gear_state import gear_mem
    m, v = gear_mem(memory), _traits(s).get("militarism", 0) or 0
    rec = _d(m.get("slider"))
    was = rec.get("mil")
    if was == v:
        return
    m.pop("wants", None)                    # (0.110 1.8) the numbers held were the old slider's
    m["slider"] = {"mil": v, "lowered": abs_tick(s) if was is None or v < was else None}


def _lowered(s: dict, memory, cfg: dict) -> bool:
    from planner_gear_state import gear_mem
    t = _d(gear_mem(memory).get("slider")).get("lowered") if memory is not None else None
    return isinstance(t, int) and 0 <= abs_tick(s) - t < cfg["trim_lowered_days"] * TICKS_PER_DAY


def trimmed_since(memory, now: int, days: float) -> int:
    """Soldiers the trim sent home in the last `days` (memory.trimmed)."""
    tr = _d(getattr(memory, "trimmed", None)) if memory is not None else {}
    return sum(1 for t in tr.values() if isinstance(t, int) and 0 <= now - t < days * TICKS_PER_DAY)


def _held_keen_lift(s: dict, memory, cfg: dict) -> bool:
    kl = _d(getattr(memory, "keen_lift", None)) if memory is not None else {}
    t = kl.get("tick")
    return (int(kl.get("n") or 0) > 0 and isinstance(t, int)
            and 0 <= abs_tick(s) - t < cfg["keen_lift_days"] * TICKS_PER_DAY)


def hold_why(s: dict, memory, cfg: dict, floor_: dict | None, any_reach: bool, berserk_now: bool) -> str | None:
    """Why nobody goes home now, None: they may ("": nothing to say)."""
    now = abs_tick(s)
    if any_reach or float(_d(floor_).get("real") or 0) > 0:
        return "a threat is on the map: no soldier goes home until it is gone"
    if berserk_now:
        return "a dwarf is berserk: no soldier goes home meanwhile"
    fight = getattr(memory, "fight", None) if memory is not None else None
    if (isinstance(fight, dict) and fight
            and 0 <= now - int(fight.get("tick") or 0) < cfg["fight_freeze_days"] * TICKS_PER_DAY):
        return "a fight is under way: the extra soldiers go home once it is over"
    if _held_keen_lift(s, memory, cfg):
        return ""     # (0.104.168) the keen lift raised the wanted number on purpose; said by the fill
    return None


def trim_plan(s: dict, memory, cfg: dict, have: int, want: int, floor_: dict | None,
              any_reach: bool, berserk_now: bool, green: int | None = None) -> dict:
    """{count, why} to send `count` soldiers home now; {note} when the army is
    over the wanted number but none go now (said); {} when nothing is to say.
    `green`: how many of them may go at all (green_left), None: not known."""
    over = have - want
    if over <= 0:
        return {}
    now = abs_tick(s)
    margin = max(cfg["trim_margin_min"], round(want * cfg["trim_margin_share"]))
    begun = trimmed_since(memory, now, cfg.get("trim_continue_days", 28)) > 0
    # (0.109.1) begun, it goes on over the season's pause (at most 4 a season: 28 days after the fourth it
    # counted as not begun, and 62 soldiers for 52 wanted stayed 62), down to trim_margin_min over
    longer = over > cfg["trim_margin_min"] and (trimmed_since(memory, now, cfg["trim_long_days"]) > 0
                                                or _lowered(s, memory, cfg))
    if over <= margin and not begun and not longer:
        return {}
    held = hold_why(s, memory, cfg, floor_, any_reach, berserk_now)
    if held is not None:
        return {"note": held} if held else {}
    if green is not None and green <= 0:        # (0.109.5) said, not asked of the bridge for ever
        return {"note": "all of them are veterans or squad leaders, who are never sent home at this Militarism"}
    season_max = int(cfg.get("trim_season_max", 4))
    days = float(cfg.get("trim_season_days", 84))
    season = trimmed_since(memory, now, days)
    week = trimmed_since(memory, now, 7)
    left = min(season_max - season, int(cfg.get("trim_week_max", 3)) - week)
    if left <= 0:
        if season >= season_max:
            return {"note": f"{season} sent home this season already (a squad's worth at most): the rest go "
                            "later in the year"}
        return {"note": f"{week} sent home this week already: a few more next week"}
    count = min(over, int(cfg["max_trim_per_cycle"]), left, over if green is None else green)
    return {"count": count, "why": f"{season + count} of at most {season_max} this season"}


def green_left(mil: dict, cfg: dict, have: int) -> int | None:
    """(0.109.5) The soldiers a warlike fort's trim may take: all but the bridge's `skilled_ids` (the leaders,
    the skilled, each squad's best three). None: not known. A crossbow squad's recruits aren't told apart
    here: the bridge's refusal names them."""
    ids = mil.get("skilled_ids")
    if not cfg.get("trim_longing_on", True) or not isinstance(ids, list):
        return None
    # (review) `have` is without the training squads, `ids` with them: at most their members taken off. Too high
    # a number is refused by the bridge and paced; too low a one said "all veterans" for good
    apart = (mil.get("soldiers_all") or have) - (mil.get("soldiers") or have)
    return max(0, have - max(0, len(ids) - max(0, apart)))
