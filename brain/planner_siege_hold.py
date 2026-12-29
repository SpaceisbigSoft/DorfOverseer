"""(0.109.5) A siege at bad odds: the squads hold the gate until the fort can't, not until a day of the calendar.

The owner, 24 Dec: hold until drink or food runs short, dwarves die of thirst or the mood gets really bad; no
attack only because `siege_wait_max_days` (4) have passed. At good odds they attack as before.

  days   end the wait only at good odds, by the two marks an army that waits to talk is judged by, and for the
         same measure (every squad together against all of them): on from `parley_go_ratio` (1.25), off under
         `parley_hold_ratio` (1.0: even odds, `fight_even_ratio`), and on again no sooner than `parley_turn_days`
         (1) after. A great danger outside the same.
  worn   the other reasons (planner_matchup.all_out) end it at any odds (0.119, the owner, 28 Dec; `all_out_any_odds_on`
         False: from `all_out_min_ratio`, 0.25), and nobody is called back for losses then. With squads out for one of them, it stands for a day after it was last seen: drink for 79 of 80 brewed the
         next morning called them back half way.
  short  the shelter's last fill, as before, and the fort itself: DF's store with no drink left (and no well or
         water zone to drink from) or no food at all. With the alarm down nothing looked: an alarm for fewer
         than 8, or for a store without drink, comes down after three days, and any after 56.
  gate   the squads that hold it go with the others when the wait is over. Before, they were waited for, and
         nothing ever let them all off.
  shut   the besiegers at a gate shut on them can't reach anybody, and to the rules that is no siege: short of
         drink or food, or (0.119) with thirst deaths or a mood gone bad since the gate shut, the squads sortie (planner_alarm_held)
         at any odds, not at 2x only.

`siege_hold_on` False: every rule as in 0.109.4. State: memory.holdfast.siege {go: [{ids, on, t}], worn: {t, why}}."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick
from util import is_int as _int, is_num as _num


def on(cfg: dict) -> bool:
    return bool(cfg.get("siege_hold_on", True))


def fort_short(s: dict, memory, cfg: dict) -> str:
    """What the fort is short of ("" if nothing, or not read)."""
    sup = _d(getattr(memory, "shelter_supply", None)) if memory is not None else {}
    if s.get("civ_alert") is True:
        short = [str(sup[k]) for k in ("no_water", "drink_short", "no_food") if sup.get(k)]
        if sup.get("dry") and not short:
            short = ["no drink in the shelter"]
        if short:
            return f"the shelter runs short ({'; '.join(short)[:80]})"
    return fort_dry(s, cfg)


DRY = ("the fort has no drink left and no water to drink", "the fort has no food left")


def fort_dry(s: dict, cfg: dict) -> str:
    """The fort itself, not its shelter: no drink and no water, or no food at all ("" if not, or not read)."""
    st = s.get("stocks")
    if not on(cfg) or not isinstance(st, dict) or {"stocks", "buildings"} & set(_d(s.get("_errors"))):
        return ""
    from planner_core_fort import ALL_FOOD
    from planner_wells_caverns import usable_wells, water_zones_usable
    if _int(st.get("drink")) and st["drink"] <= 0 and not usable_wells(s) and not water_zones_usable(s):
        return DRY[0]
    if all(_num(st.get(k)) for k in ALL_FOOD) and sum(st[k] for k in ALL_FOOD) <= 0:
        return DRY[1]
    return ""


def days_count(s: dict, siege: dict, cfg: dict, ratio, ids) -> bool:
    """The days are up: do they end the wait at these odds? (ratio: every squad together against `ids`)"""
    if not on(cfg):
        return True
    if not _num(ratio):
        return False
    from planner_parley import _conf
    now, ids = abs_tick(s), {i for i in ids or () if _int(i)}
    recs = [r for r in _l(siege.get("go")) if isinstance(r, dict)]
    r = next((r for r in recs if ids & set(_l(r.get("ids")))), None) or {}
    go, t = r.get("on") is True, r.get("t")
    if go:
        go = ratio >= _conf(cfg, "parley_hold_ratio")
        t = t if go else now
    elif ratio >= _conf(cfg, "parley_go_ratio"):
        go = not _int(t) or not 0 <= now - t < _conf(cfg, "parley_turn_days") * TICKS_PER_DAY
    if go or r:
        siege["go"] = ([x for x in recs if x is not r] + [{"ids": sorted(ids)[:80], "on": go, "t": t}])[-6:]
    return go


def worn_on(s: dict, siege: dict, cfg: dict, why: str) -> str:
    """The reason that ends the wait, kept for a day while squads are out for it."""
    if not on(cfg):
        return why
    now = abs_tick(s)
    if why:
        siege["worn"] = {"t": now, "why": why}
        return why
    w = _d(siege.get("worn"))
    if _int(w.get("t")) and 0 <= now - w["t"] < TICKS_PER_DAY and any(
            isinstance(q, dict) and q.get("ai_orders") and _l(q.get("kill_ids"))
            for q in _l(_d(s.get("military")).get("squads"))):
        return str(w.get("why") or "")
    siege.pop("worn", None)
    return ""


def any_odds(s: dict, memory, cfg: dict) -> bool:
    """Do all armed squads go whatever the odds? (0.119, the owner, 28 Dec 19:33: "yes" to "Should everyone go out at any odds when
    the shelter runs short, dwarves die of thirst or the mood turns bad?"; before, from 0.25x only, but for a fort with nothing at
    all left.) For the reason all_out found this cycle, and for the day it stands on with squads out for it (worn_on)."""
    if fort_dry(s, cfg):
        return True
    w = _d(_d(_d(getattr(memory, "holdfast", None)).get("siege")).get("worn")) if memory is not None else {}
    if not on(cfg) or not _int(w.get("t")) or not _int(abs_tick(s)) or not (cfg.get("all_out_any_odds_on", True) or w.get("why") in DRY):
        return False
    age = abs_tick(s) - w["t"]
    return age == 0 or 0 < age < TICKS_PER_DAY and any(
        isinstance(q, dict) and q.get("ai_orders") and _l(q.get("kill_ids")) for q in _l(_d(s.get("military")).get("squads")))


def gate_goes(s: dict, memory, cfg: dict, able: list, targets: list, threats: dict, proposals: list) -> None:
    """Every squad stands at the gate: none is free, so nobody was asked to go, and the odds were judged no more.
    With the wait over their kill orders are asked for; planner_holdfast._many_matchup judges them as any. (0.118x) So they are
    when an army too big to go out at (_army_go) has died down: from `parley_go_ratio` against all who are left."""
    if not on(cfg) or not targets or any(
            set(_l(p.action.get("kill"))) & set(targets) for p in proposals if isinstance(p.action, dict)):
        return
    from planner_core import Proposal
    from planner_holdfast import _fit, _inside_ids, _players, _ratio, _rest_of_army
    from planner_matchup import all_out
    from planner_squad_owner import owners
    rows = [threats[i] for i in targets if i in threats]
    qs = [q for q in able if q.get("guarding") and q.get("ai_orders") and not _players(q)
          and _d(owners(memory).get(str(q.get("id")))).get("what") != "post"]
    from planner_matchup import siege_army_off
    # (0.118y) a great danger's own verdict, but not while the army it leads keeps every squad at the gate: nobody was
    # asked again, not when they had died down, nor when the fort had no drink
    if not qs or not rows or any(t.get("great_danger") for t in rows) and not siege_army_off(memory):
        return
    # (review) with those already out on them, as _many_matchup counts them: three of four sent, the fourth's own
    # odds turned the mark off again (days_count), and it stayed at the gate while they fought
    out = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("ai_orders")
           and q.get("id") not in {x["id"] for x in qs} and set(_l(q.get("kill_ids"))) & set(targets)]
    rows = rows + _rest_of_army(s, set(targets), _inside_ids(s), memory, cfg)
    r = _ratio(rows, out + _fit(rows, qs), memory)
    why = all_out(s, memory, cfg, r, targets)
    from planner_parley import _conf
    if not why and siege_army_off(memory) and r >= _conf(cfg, "parley_go_ratio"):
        why = f"the army is down to {len(rows)}: {r:.1f}x"
    for q in qs if why else ():
        proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": targets[:50]},
                                  f"{len(targets)} enemies can reach the dwarves: {q.get('name') or 'the squad'} leaves the "
                                  f"gate ({why})", 0))
