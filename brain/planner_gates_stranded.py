"""planner_gates_stranded: the citizens stranded outside or below brought in (split out of planner_gates_stuck in
0.112, moved unchanged). planner_gates imports its names."""

from __future__ import annotations

from dataclasses import field
from culture import profile_from
from quirks import has_rule
from digest import _d, _l
from planner_core import *  # noqa: F401,F403
from planner_construct import _wings_rule, cavern_wall_style  # (0.105.30) wing walls, the Hermit's cavern walls

from planner_gates_stuck import _gate_stuck_rule, _row_danger, _way_in_doing, _way_in_rule, stuck_rows

__all__ = []


def _stranded_relook(memory, p, s: dict, cfg: dict) -> None:
    """(0.105.36, X1) open_entrance answered waiting (an enemy near the gate,
    a great danger in sight, the cavern seal): looked at again after the
    rule's own cooldown (`stranded_cooldown_ticks`), not the 2 days every
    waiting answer gets: citizens shut out go thirsty. A back-off (n > 0)
    is kept."""
    refs = getattr(memory, "refusals", None) if memory is not None else None
    if not isinstance(refs, dict):
        return
    key = refusal_key(p)
    r = _d(refs.get(key))
    at, now = r.get("at"), abs_tick(s)
    if (r and not int(r.get("n") or 0) and isinstance(at, int)
            and not 0 <= now - at < int(cfg.get("stranded_cooldown_ticks", 300))):
        refs.pop(key, None)


def _stranded_rule(s: dict, cfg: dict, proposals: list, notes: list, memory=None, any_reach=None) -> bool:
    """(0.105.26) E (3-5 Nov): 8 citizens shut outside after a surface fire
    died there. A gate the AI shut (the watcher's lockdown or another) with
    no enemy near it or them: the gates opened (open_gates). No way in at all
    (a collapse, a fire): put to the player with their names and where. Held
    while an enemy is near. True when the gates are being opened or a gate
    unstuck (the gate rule then doesn't arm them in the same cycle).
    (0.105.32) an open gate DF's walk map holds shut (_gate_stuck_rule) and a
    way dug in for the cut off (_way_in_rule) go first.
    (0.105.33) open_gates opens every gate the watcher shut: never while an
    enemy can reach the dwarves or is held off at a gate (put to the player),
    so the return is True only when nothing threatens; an unstick under way
    doesn't hold arm_gates while a threat can reach the dwarves."""
    ent = _d(s.get("entrances"))
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    if any_reach is None:
        any_reach = (bool(reachable_threats(s, _d(_d(s.get("settings")).get("traits")), cfg))
                     if isinstance(s.get("others_on_map"), dict) else False)
    reach_n = int(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") or 0)
    held = held_off_threats(s)
    unsticking = _gate_stuck_rule(s, memory, cfg, proposals, notes, off) if memory is not None else False
    if any_reach:
        unsticking = False                  # (0.105.33) the watcher arms all the same
    way_status: dict = {}
    way_new = _way_in_rule(s, memory, cfg, proposals, notes, off, way_status) if memory is not None else ""
    stuck = {id(r) for rs in stuck_rows(s).values() for r in rs}      # theirs is the gate's line, not "no way in"
    rows = [r for r in _l(ent.get("stranded")) if isinstance(r, dict)
            and (r.get("out_ticks") or 0) >= cfg.get("stranded_after_ticks", 200)
            and id(r) not in stuck]
    if not rows:
        return unsticking
    near_d = cfg.get("stranded_danger_near", 30)

    def where(r):
        return f"{r.get('name') or 'a dwarf'} (x{r.get('x')} y{r.get('y')} elevation {(r.get('z') or 0) + off})"

    def days(rs):
        d = max(int(r.get("out_days") or 0) for r in rs)
        return f"{d} day(s)" if d else f"{max(int(r.get('out_ticks') or 0) for r in rs) // 50} hour(s)"

    danger = _row_danger

    # (0.105.36, X1) an enemy near one of them no longer holds every entrance:
    # a gate the AI shut is judged per entrance in open_one, at the gates'
    # close distance (gate_close_tiles); the `stranded_danger_near` hold is
    # for the rows themselves (a way dug in: _way_in_rule; open_gates, which
    # disarms the watcher, gives way to open_one below)
    hot = [r for r in rows if danger(r) is not None and danger(r) <= near_d]
    hot_rest = [r for r in hot if not (r.get("by_ai") and r.get("cause") in ("gate_shut", "lockdown")
                                       and isinstance(_d(r.get("entrance")).get("id"), int))]
    if hot_rest:
        notes.append(f"{len(hot_rest)} citizen(s) can't get back into the fort "
                     f"({', '.join(where(r) for r in hot_rest[:3])}), but an enemy is "
                     f"{min(danger(r) for r in hot_rest)} tiles away: the AI leaves them as they are for now "
                     "(no way dug in, no gate the AI didn't shut touched) and looks again each cycle")
        rest = {id(r) for r in hot_rest}
        rows = [r for r in rows if id(r) not in rest]
        if not rows:
            return unsticking
    cave = [r for r in rows if r.get("in_cavern")]
    gate = [r for r in rows if not r.get("in_cavern") and r.get("cause") in ("gate_shut", "lockdown")]
    ai_gate = [r for r in gate if r.get("by_ai")]
    other_gate = [r for r in gate if not r.get("by_ai")]
    nopath = [r for r in rows if not r.get("in_cavern") and r.get("cause") == "no_path"]
    # (0.105.35) down in the caverns behind a shut gate: let in by their
    # entrance (open_entrance cavern_ok) as the shut-out on the surface are
    cave_shut = [r for r in cave if r.get("cause") in ("gate_shut", "lockdown")]
    cave = [r for r in cave if r not in cave_shut]
    opening = unsticking
    # (0.105.26 seal fix) not a cavern-side entrance while a forgotten beast or
    # other great danger is in the caverns (open_gates would open the way it
    # comes up by); (0.105.35) said as what the AI does: kept shut, opened by
    # the AI once the caverns are read and the danger is gone
    from planner_threats import cavern_great, deep_read
    great = cavern_great(s)
    deep_ok = deep_read(s)              # (0.105.33) the caverns unread: no beast seen is no beast gone
    close_d = int(cfg.get("gate_close_tiles", 12))
    # (0.105.47, R2 item 7) one ordinary enemy held off at the gates: kept
    # shut while it is within `one_enemy_gate_tiles`, the citizens let in by
    # another gate far from it (planner_holdfast)
    from planner_holdfast import one_enemy_hold, other_gate as far_gate
    from planner_gates_open import tree_notes, with_spot     # (0.105.153)
    # (open_entrance keeps the watcher armed, which shuts it again at the
    # gates' close distance: each gate is judged at that; the hold's own
    # distance is for open_gates, which disarms it, and for the other gate)
    hold = one_enemy_hold(s, cfg, memory) if (any_reach or reach_n > 0) else None
    alt_done: set = set()

    def cavern_side(r):
        return bool(r.get("in_cavern")) or _d(r.get("entrance")).get("kind") == "cavern"

    if great or not deep_ok:
        # (v35 fix) only the AI's own gates wait for that: the player's are
        # never opened (a way is dug in for them below)
        cave_gate = [r for r in ai_gate + cave_shut if cavern_side(r) and r.get("by_ai")]
        ai_gate = [r for r in ai_gate if r not in cave_gate]
        cave_shut = [r for r in cave_shut if not r.get("by_ai")]
        if cave_gate:
            e = _d(cave_gate[0].get("entrance"))
            g0 = _d(great[0]) if great else {}
            what = (f"{g0.get('name') or 'a great beast'} ({g0.get('kind') or 'great danger'}) is in the caverns"
                    if great else "the caverns couldn't be read this cycle (a forgotten beast may be down there)")
            notes.append(f"{len(cave_gate)} citizen(s) shut outside for {days(cave_gate)} at the cavern "
                         f"entrance at x{e.get('x')} y{e.get('y')} elevation {(e.get('z') or 0) + off} "
                         f"({', '.join(where(r) for r in cave_gate[:3])}), but {what}: the AI keeps that way "
                         "shut and opens it for them once the caverns are read and hold no great danger")

    def open_one(rs_all, why_tail):
        """open_entrance for each entrance of rs_all (cavern_ok on a cavern's,
        only reached here with the caverns read safe), unless an enemy is
        within the gates' close distance of it: then kept shut, said."""
        nonlocal opening
        by_ent = {}
        loose = []
        for r in rs_all:
            e = _d(r.get("entrance"))
            if isinstance(e.get("id"), int):
                by_ent.setdefault(e["id"], (e, []))[1].append(r)
            else:
                loose.append(r)
        opening_ids = set()
        for eid, (e, rs) in by_ent.items():
            gd0 = [r.get("gate_danger") if isinstance(r.get("gate_danger"), (int, float)) else r.get("danger_near")
                   for r in rs]
            gd0 = [d for d in gd0 if isinstance(d, (int, float))]
            if not gd0 or min(gd0) > close_d:
                opening_ids.add(eid)
        for eid, (e, rs) in by_ent.items():
            # (0.105.36, X1) the enemy's distance from this gate (from the
            # citizen when the gate's isn't read)
            gd = [r.get("gate_danger") if isinstance(r.get("gate_danger"), (int, float)) else r.get("danger_near")
                  for r in rs]
            gd = [d for d in gd if isinstance(d, (int, float))]
            near = min(gd) if gd else None
            at = f"x{e.get('x')} y{e.get('y')} elevation {(e.get('z') or 0) + off}"
            if near is not None and near <= close_d:
                alt = far_gate(s, hold, eid) if hold else None
                if alt is not None and alt["id"] not in opening_ids and alt["id"] not in alt_done:
                    alt_done.add(alt["id"])
                    # (0.105.47) let in by another gate, far from the enemy
                    proposals.append(Proposal("stranded", with_spot({"type": "open_entrance", "id": alt["id"]}, alt, cfg),
                                              f"{len(rs)} citizen(s) shut outside for {days(rs)} at the gate at {at} "
                                              f"({', '.join(where(r) for r in rs[:3])}), an enemy {near} tiles from "
                                              f"it: open the gate at x{alt.get('x')} y{alt.get('y')} instead, far "
                                              "from it (the watcher stays armed)", 0))
                    continue
                notes.append(f"{len(rs)} citizen(s) shut outside for {days(rs)} at the gate at {at} "
                             f"({', '.join(where(r) for r in rs[:3])}), an enemy {near} tiles from it: the AI keeps "
                             "it shut and opens it for them once the enemy is farther off")
                continue
            act = with_spot({"type": "open_entrance", "id": eid}, e, cfg)
            if e.get("kind") == "cavern" or any(r.get("in_cavern") for r in rs):
                act["cavern_ok"] = True
            _stranded_relook(memory, Proposal("stranded", act, "", 0), s, cfg)
            proposals.append(Proposal("stranded", act,
                                      f"{len(rs)} citizen(s) shut outside for {days(rs)} at the gate at {at} "
                                      f"({', '.join(where(r) for r in rs[:3])}){why_tail}", 0))
            # the watcher may still arm this cycle while an enemy can reach the
            # dwarves (open_entrance doesn't disarm it, and it shuts the gate
            # again if danger comes within its close distance)
            if not (any_reach or reach_n > 0):
                opening = True
        return loose

    # (0.105.33 fix) held off means a siege at the gates: invaders, a great
    # danger, or a held-off threat near a gate the AI shut. A wild animal far
    # out on the surface doesn't keep the AI's own lockdown shut on citizens
    # (main let them in; E 3-5 Nov left them out to die of thirst).
    shut_ents = [e for e in _l(ent.get("entrances")) if isinstance(e, dict) and e.get("closed")]

    def _near_shut(t):
        pos = _d(t.get("pos"))
        if not all(isinstance(pos.get(k), (int, float)) for k in ("x", "y", "z")):
            dn = t.get("distance_to_nearest_dwarf")      # unplaced: how far from any dwarf
            return not isinstance(dn, (int, float)) or dn <= near_d
        for e in shut_ents:
            if not all(isinstance(e.get(k), (int, float)) for k in ("x", "y", "z")):
                continue
            d = (max(abs(pos["x"] - e["x"]), abs(pos["y"] - e["y"])) - int(e.get("width") or 1)
                 + 3 * abs(pos["z"] - e["z"]))
            if d <= near_d:
                return True
        return False
    held = [t for t in held if t.get("invader") or t.get("great_danger") or _near_shut(t)]
    siege_on = bool(any_reach or reach_n > 0 or held)
    from planner_gate_rescue import far_out
    away = far_out(s, ai_gate, cfg)
    if away:
        notes.append(f"{len(away)} citizen(s) shut outside for {days(away)}, far from the gate "
                     f"({', '.join(where(r) for r in away[:3])}) with an army on the map: the AI opens no gate for them "
                     "until they are near it or the army is gone")
        ai_gate = [r for r in ai_gate if r not in away]
    if ai_gate and (siege_on or any(r in hot for r in ai_gate)):
        # (0.105.34, the player: nothing waits for them) open_gates would open
        # every gate the watcher shut and disarm it: a siege held off at
        # another gate would walk in. So only the entrance they stand at
        # opens (open_entrance), while no enemy is within the gates' close
        # distance of it; the watcher stays armed and shuts it again if
        # danger comes. Closer: kept shut, said, tried again each cycle.
        # (0.105.36, X1) an enemy within `stranded_danger_near` of them, no
        # siege: the same (open_gates would disarm the watcher with it near)
        open_one(ai_gate, (" while enemies are about elsewhere" if siege_on else " with an enemy about")
                 + ": open that gate alone to let them in (the watcher stays armed)")
        ai_gate = []
    if ai_gate:
        lock = any(r.get("cause") == "lockdown" for r in ai_gate)
        e = _d(ai_gate[0].get("entrance"))
        proposals.append(Proposal("stranded", {"type": "open_gates"},
                                  f"{len(ai_gate)} citizen(s) shut outside for {days(ai_gate)} by "
                                  + ("the lockdown" if lock else "a shut gate")
                                  + f" at x{e.get('x')} y{e.get('y')} ({', '.join(where(r) for r in ai_gate[:3])}) "
                                  "and no enemy near: open the gates to let them in", 0))
        opening = True
    # (v35 fix, the player: the player's things stay the player's) a gate shut
    # not by the AI (a raised bridge, the player's lever, a locked door): the
    # AI never opens it (no lever of the player's pulled, no door unlocked);
    # it digs them a way in instead (_way_in_rule), said as a plain note
    player_cave = [r for r in cave_shut if not r.get("by_ai")]
    cave_shut = [r for r in cave_shut if r.get("by_ai")]
    if other_gate:
        e = _d(other_gate[0].get("entrance"))
        at = (f" at x{e.get('x')} y{e.get('y')} elevation {(e.get('z') or 0) + off}"
              if e.get("x") is not None else "")
        lever = (f" (on the player's lever {e.get('shared_lever')}, which works "
                 f"{e.get('works_other') or 'other'} other thing(s) too)" if e.get("shared_lever") is not None else "")
        head = (f"{len(other_gate)} citizen(s) shut outside for {days(other_gate)} by a gate the AI didn't shut"
                f"{at}{lever} ({', '.join(where(r) for r in other_gate[:3])}): the gate is the player's, so the AI "
                "leaves it as it is")
        way = way_new or (_way_in_doing(s, memory, second=False) if memory is not None else "")
        if way:
            notes.append(f"{head} and digs them a way in ({way})")
        elif way_status.get("kept"):
            notes.append(f"{head}; {way_status['kept']}")
        else:
            notes.append(f"{head} and digs them a stair in " + (way_status.get("when") or "when it can"))
    if player_cave:
        notes.append(f"{len(player_cave)} citizen(s) down in the caverns shut out for {days(player_cave)} by a gate "
                     f"the AI didn't shut ({', '.join(where(r) for r in player_cave[:3])}): the gate is the "
                     "player's, so the AI leaves it as it is, and it digs no way in from a cavern (it would open "
                     "the fort to the cavern); it looks again each cycle")
    # the AI's own gate on a cavern's way, the caverns read safe: that entrance
    # opened by the AI (open_entrance cavern_ok: only that entrance's gates,
    # refused with an enemy within 12 tiles of it, a great danger in sight or
    # the cavern seal on it)
    loose = open_one(cave_shut,
                     ": its gate was shut by the AI and the caverns hold no great danger: open that "
                     "entrance to let them in")
    if loose:
        notes.append(f"{len(loose)} citizen(s) shut outside for {days(loose)} "
                     f"({', '.join(where(r) for r in loose[:4])}) by a gate the AI shut, and the "
                     "map of the entrances doesn't say which: the AI maps the entrances again and opens "
                     "it once it knows it")
        if memory is not None:
            memory.rescan_entrances = True
    nopath = tree_notes(nopath, notes, cfg, where, days)
    if nopath:
        way = way_new or (_way_in_doing(s, memory, second=False) if memory is not None else "")
        head = (f"{len(nopath)} citizen(s) stranded outside for {days(nopath)} with no way back in "
                f"(a collapse or a fire?): {', '.join(where(r) for r in nopath[:5])}"
                + (f" and {len(nopath) - 5} more" if len(nopath) > 5 else ""))
        if way:
            notes.append(f"{head}: the AI digs them a way in ({way})")
        elif way_status.get("kept"):
            # (0.105.35) the AI can do no more there: said, with what it does meanwhile
            ask_player(notes, f"{head}: {way_status['kept']}")
        else:
            notes.append(f"{head}: the AI digs them a stair in " + (way_status.get("when") or "when it can"))
    # (0.119) up a cavern's tree: "the AI can't reach them" was told 12 seconds before the AI had the tree felled (armies, 9 Timber 257)
    cave = tree_notes(cave, notes, cfg, where, days)
    if cave:
        # (0.105.47) under a cavern well: its own rescue lets them up (planner_wellsafe)
        from planner_wellsafe import well_rescue_covers
        cave = [r for r in cave if not well_rescue_covers(s, r, cfg)]
    if cave:
        # (0.115) on a mission, on the way out; far from any well: a way up behind two barriers (on trial)
        from planner_far_rescue import far_rescue, travellers_out
        lost = travellers_out(s, cave, notes, where, memory)
        cave = far_rescue(s, cfg, lost, proposals, notes, where, days, memory, skip=[r.get("id") for r in cave if r not in lost])
    if cave:
        # (0.105.35) no gate to open: no way in is dug from a cavern (the
        # bridge refuses it: a hole from the cavern into the fort)
        ask_player(notes, f"{len(cave)} citizen(s) down in the caverns can't get back up for {days(cave)} "
                          f"({', '.join(where(r) for r in cave[:4])}): no way up is left, and the AI digs no "
                          "way in from a cavern (it would open the fort to the cavern): the AI can't reach them; "
                          "it looks again each cycle and lets them in by any gate that comes to stand on their way")
    return opening
