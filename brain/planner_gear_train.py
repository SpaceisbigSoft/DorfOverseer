"""planner_gear_train (106 gear): the squads train on "Constant training" and
rest on "Ready".

Why (six War-holds, 5 Dec, 0.105.150): the squads began on, and came back from
every rest to, "Staggered training". DF's staggered blocks put a squad in
civilian clothes for three months at a time: 39% of the soldiers on it held a
weapon and 27% wore body armour, against 96% and 78% on Constant (95 squad
readings). 98 squads were sent there after a rest and 14 ever left it: by the
last year 74% of the army stood on it, 6 of 65 armed in fort E.

- A squad trains on Constant. One on Staggered goes to Constant once; put back
  on Staggered by the player it stays.
- A rest is DF's "Ready" (uniform on all year, no orders) where the game has
  it, off duty as before where it hasn't. A month later the squad trains again.
- From `train_min_citizens` dwarves at least one armed squad stays in uniform
  all year, at Militarism -50 and below too (there it stands on Ready).
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, abs_tick
from planner_gear_state import (MONTH, ai_squad_ids, armed_of, gear_mem, in_uniform, is_off, is_ready, note_rest,
                                off_orders, on, ready_rests, rest_routine, resting, routine_named)
from planner_military_squads import _training_rotation, idle_hands
from planner_squad_life import rest_ticks

__all__ = ["train_rules", "keep_one_ready"]


def _name(q: dict) -> str:
    return q.get("name") or "a squad"


def _put(q: dict, routine: str, why: str, prio: int = 4) -> Proposal:
    return Proposal("train", {"type": "squad_routine", "squad_id": q["id"], "routine": routine}, why, prio)


def keep_one_ready(squads: list, proposals: list, cfg: dict) -> None:
    """No rest off duty that would leave the fort without one armed squad in
    uniform (a rest on Ready keeps the uniform on, so it never does)."""
    need = int(cfg.get("min_squad_to_fight", 3))
    offs = [p for p in proposals if p.action.get("type") == "squad_routine" and is_off(p.action.get("routine"))]
    by_id = {q.get("id"): q for q in squads}
    going = {p.action.get("squad_id") for p in offs}
    if not offs or any(in_uniform(q) and armed_of(q) >= need for q in squads if q.get("id") not in going):
        return
    armed = [p for p in offs if in_uniform(_d(by_id.get(p.action.get("squad_id"))))
             and armed_of(_d(by_id.get(p.action.get("squad_id")))) >= need]
    if armed:
        best = max(armed, key=lambda p: armed_of(by_id[p.action["squad_id"]]))
        proposals[:] = [p for p in proposals if p is not best]


def tools_keep(s: dict, cfg: dict, job: str) -> int:
    """How many outside the squads must do a tool's work before the soldiers are taken off it. (0.118) A fort under
    `train_min_citizens` is given one woodcutter (planner_labor), so two never came: Deep mine, game 7: the militia
    commander was on the list beside the one cutter, and the guard of two stood off duty, unarmed, from day 112 to 187."""
    keep = int(cfg.get("gear_tools_keep", 2))
    small = int(_d(s.get("dwarves")).get("total") or 0) < int(cfg.get("train_min_citizens", 15))
    return min(keep, 1) if small and job == "woodcutting" else keep


def _tools_clash(s: dict, cfg: dict, sid=None) -> bool:
    """A soldier is one of the last miners or woodcutters: DF dresses him for the pick
    or for the squad, so such a squad stays off duty (f_gear.tool_soldiers takes the
    work off the soldiers once enough others do it). (0.107.4) `sid`: only for the
    squad he is in (the bridge's `soldier_squads`; an older one doesn't say: every squad)."""
    jobs = _d(_d(s.get("labor")).get("jobs"))
    def his(r):
        ids = r.get("soldier_squads")
        return sid is None or not isinstance(ids, list) or sid in ids
    return any(int(_d(jobs.get(j)).get("soldiers") or 0) > 0 and his(_d(jobs.get(j)))
               and int(_d(jobs.get(j)).get("doing") or 0) < tools_keep(s, cfg, j)
               for j in ("mining", "woodcutting"))


def train_rules(s: dict, memory, cfg: dict, rules_: dict, traits: dict, citizens: int, squads: list,
                routines: list, any_reach: bool, proposals: list) -> bool:
    """The routines' proposals; returns `many_idle` (the drafting reads it)."""
    from planner_leisure import company_short, soldiers_short_of_leisure
    many_idle = bool(idle_hands(s, memory, cfg) and not soldiers_short_of_leisure(s, cfg)
                     and not company_short(s, cfg))
    if not rules_["train_squads"]:
        return many_idle
    squads = [q for q in squads if q.get("id") is not None]
    note_rest(s, memory, squads)
    constant = routine_named(routines, "constant", "training")
    train_to = (constant or next((r for r in routines if "training" in r.lower() and "staggered" not in r.lower()), None)
                or routine_named(routines, "training"))
    off, rest = routine_named(routines, "off duty"), rest_routine(routines, cfg)
    small = citizens < cfg["train_min_citizens"]
    mil = traits.get("militarism", 0) or 0
    now = abs_tick(s)
    manned = [q for q in squads if (q.get("members") or 0) > 0]
    mine = ai_squad_ids(memory, squads)
    # (the list itself is the memory's: a copy with the AI's off duty orders whose answer was lost)
    booked, trained = memory.squads_rested, memory.squads_trained
    rested = list(booked) + [i for i in sorted(off_orders(memory)) if i not in booked]
    ready = ready_rests(memory)                        # the AI's own rests on Ready: {squad: since}

    def players(q):              # the AI trained it and the player sent it off duty: his call
        return is_off(q.get("routine")) and q["id"] in trained and q["id"] not in rested

    if any_reach:
        # (0.105.54, "fight back") enemies about: a squad off duty goes on
        # training: in uniform and armed (one on Ready is both already)
        for q in manned if train_to else ():
            if (is_off(q.get("routine")) and not q.get("ai_orders") and not (q.get("orders") or 0)
                    and not q.get("sheltering") and not players(q)):
                proposals.append(_put(q, train_to, f"enemies can reach the dwarves and {_name(q)} sits off duty: on "
                                      f"{train_to.lower()} (in uniform and armed, ready at the barracks)", 2))
        return many_idle
    if small:
        # a small fort needs every pair of hands: a squad the AI put on
        # training goes back to work until the fort has grown (yours stay)
        # (0.106.2) not days after a danger, nor while many hands are idle
        from planner_draft_guard import held_danger, keeps_training, may_train
        import planner_war_drill as war_drill             # (0.116) a War-hold's guard drills in a small fort too
        # (0.107 x3) works in uniform (Ready: no orders, the weapon stays on). Off duty DF has them put it
        # away: b2, 23 Dec: three soldiers GIVEN weapons, none held one; and nothing is handed out to them
        easy = rest if rest and is_ready(rest) and on(cfg, "gear_small_ready_on") else None
        small_ids = gear_mem(memory).setdefault("small", [])
        for q in manned if easy else ():
            if (is_off(q.get("routine")) and q["id"] in mine and not players(q) and not q.get("ai_orders")
                    and not q.get("training") and not _tools_clash(s, cfg, q["id"])):
                if q["id"] not in small_ids:
                    small_ids.append(q["id"])
                proposals.append(_put(q, easy, f"{_name(q)} works in uniform ({easy}: no training, the weapon on "
                                      f"them): off duty its weapons lie in a bin, and only {citizens} dwarves are here",
                                      2 if held_danger(s, memory, cfg) else 4))
        ordered = {p.action.get("squad_id") for p in proposals if p.rule == "train"}
        for q in manned if train_to else ():
            if ((is_off(q.get("routine")) or (easy and is_ready(q.get("routine")) and q["id"] in ready and not (
                    q["id"] in trained and 0 <= now - ready[q["id"]] < MONTH)))
                    and q["id"] not in ordered and not q.get("ai_orders") and not q.get("training")
                    and (may_train(s, memory, cfg, q, many_idle, mil)
                         or is_ready(q.get("routine")) and not _tools_clash(s, cfg, q["id"]) and war_drill.begins(s, memory, cfg, q))):
                proposals.append(_put(q, train_to, (f"many hands are idle: {_name(q)} trains meanwhile " if many_idle else
                                                    f"{war_drill.why(s)}: {_name(q)} trains ") + f"({train_to.lower()})"))
        for q in squads if off and not keeps_training(s, memory, cfg, many_idle) else ():
            if q["id"] in trained and q["id"] not in rested and not q.get("ai_orders") and not is_off(q.get("routine")):
                if not is_ready(q.get("routine")) and war_drill.goes_on(s, memory, cfg, q):
                    continue
                if easy and (is_ready(q.get("routine")) or not _tools_clash(s, cfg, q["id"])):
                    if not is_ready(q.get("routine")):
                        if q["id"] not in small_ids:
                            small_ids.append(q["id"])
                        proposals.append(_put(q, easy, f"{_name(q)}: only {citizens} dwarves, every pair of hands is "
                                              f"needed: back to work, in uniform ({easy}), no training until the fort "
                                              f"has {cfg['train_min_citizens']}"))
                    continue
                proposals.append(_put(q, off, f"{_name(q)}: only {citizens} dwarves, every pair of hands is needed: "
                                      f"off duty until the fort has {cfg['train_min_citizens']}"))
        return many_idle
    if not train_to:
        return many_idle
    first = len(proposals)
    rotating = set()
    from planner_peace_drill import peaceful, turns
    drill = bool(rest and is_ready(rest) and mil <= -50 and peaceful(s, cfg))       # (0.118) the turns below are its rotation
    drill = drill and sum(q["id"] in mine and q["id"] in trained and not resting(q) for q in manned) <= 1   # (more on training still: the old one rests half)
    if rest and not drill and not many_idle and mil < cfg["train_rotate_below_militarism"]:
        # the monthly turns read "off duty" and squads_rested: a squad the AI rests
        # on Ready is shown to them so (the memory's own list is put back)
        view = [dict(q, routine="Off duty") if is_ready(q.get("routine")) else q for q in squads]
        try:
            memory.squads_rested = list(rested) + [i for i in ready if i not in rested]
            rotating = _training_rotation(s, memory, view, train_to, rest, cfg, proposals)
        finally:
            memory.squads_rested = booked
    if mil <= -50:
        # a peaceful fort's squads train by short turns (planner_peace_drill), and one armed squad stands in uniform
        if drill:
            proposals.extend(turns(s, memory, cfg, manned, train_to, rest))
            rotating = {p.action.get("squad_id") for p in proposals[first:]}
        need = int(cfg.get("min_squad_to_fight", 3))
        free = [q for q in manned if q["id"] in mine and not in_uniform(q) and not q.get("ai_orders")
                and not q.get("training") and q["id"] not in rotating]
        if (rest and is_ready(rest) and free and not rotating
                and not any(in_uniform(q) and armed_of(q) >= min(need, q["members"]) for q in manned)):
            q = max(free, key=lambda q: (armed_of(q), q["members"], -q["id"]))
            proposals.append(_put(q, rest, f"no armed squad is in uniform: {_name(q)} stands ready (uniform on, no "
                                  "training), one squad all year"))
        tail = proposals[first:]
        keep_one_ready(squads, tail, cfg)
        proposals[first:] = tail
        return many_idle
    starved = [x for x in _l(_d(s.get("needs")).get("starved_soldiers")) if isinstance(x, dict)]
    mtd = _d(_d(_d(s.get("needs")).get("needs")).get("MartialTraining"))
    mts = mtd.get("badly_soldiers")
    mt_badly = int(mts if isinstance(mts, int) and not isinstance(mts, bool) else (mtd.get("badly") or 0))
    cit_n = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    train_all = mt_badly >= max(5, cit_n * cfg["train_all_share"])
    keen_n = int(_d(s.get("needs")).get("keen_civilians") or 0)
    at = _d(getattr(memory, "rested_at", None))
    gm = gear_mem(memory)
    seen = gm.setdefault("constant", [])                # squads seen on Constant: moved off Staggered once
    for q in manned:
        sid, r = q["id"], str(q.get("routine") or "").lower()
        if "constant" in r and sid in mine and sid not in seen:
            seen.append(sid)
        if "constant" in r and sid in _l(gm.get("small")):
            gm["small"].remove(sid)                     # (0.107 x3) it trains: Ready from now on is a rest
        if sid in rotating or q.get("training"):        # (0.105.47) the training squad is planner_training's
            continue
        if resting(q):
            if players(q) or (is_ready(r) and sid not in ready and sid not in _l(gm.get("small"))):
                continue                                # the player's choice (off duty, or Ready)
            t = ready.get(sid) if is_ready(r) else at.get(str(sid))
            if is_ready(r) and sid in _l(gm.get("small")):
                t = None                                # (0.107 x3) no rest: the fort was small, and has grown
            if (isinstance(t, int) and (is_ready(r) or (sid in rested and len(squads) > 1))
                    and 0 <= now - t < rest_ticks(cfg, cfg.get("train_rest_month_ticks", MONTH))):
                continue                                # its month's rest isn't over
            proposals.append(_put(q, train_to, f"{_name(q)} " + ("has rested its month: back to "
                                                                 if is_ready(r) else "sits off duty: put it on ")
                                  + train_to.lower()))
        elif "staggered" in r and "staggered" not in train_to.lower():
            if sid in mine and sid not in seen and not q.get("ai_orders"):
                proposals.append(_put(q, train_to, f"{_name(q)} is on staggered training, whose months off put its "
                                      f"weapons and armour away: on {train_to.lower()} (it rests by turns, in "
                                      "uniform)"))
        elif ("constant" in r and sid in mine and not q.get("ai_orders") and not train_all and rest and is_ready(rest)
              and keen_n < cfg["soldier_swap_keen_min"] and len(starved) >= cfg["staggered_starved_min"]
              and mil < cfg["train_rotate_below_militarism"] and len(manned) < 2
              and not 0 <= now - int(_d(gm.get("rest")).get(str(sid)) or -10 * MONTH) < MONTH):
            # (0.104.72) one squad has nobody to take turns with: a month on Ready
            proposals.append(_put(q, rest, f"training is met and {len(starved)} soldiers badly miss other things: "
                                  f"{_name(q)} rests a month in uniform ({rest})", 5))
    if len(seen) > 40:
        del seen[:-40]
    tail = proposals[first:]
    keep_one_ready(squads, tail, cfg)
    proposals[first:] = tail
    return many_idle
