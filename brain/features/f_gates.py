"""The gates' feature (23 Dec plan; lua/ai-feat-gates.lua does the work in the
game): its switches, the tree under a citizen who can't walk down felled, a
gate the game still holds shut told every cycle, and journal lines for each
gate opened briefly, each split cured or given up."""

from __future__ import annotations

from digest import _d, _l
from planner_stair_wall import note_stair_wall, stair_wall_filter, stair_wall_rule      # (0.119)

NAME = "gates"
DAY = 1200
TREE_RETRY_DAYS = 3
TREE_TRIES = 3
FELL_ENEMY = 30          # tiles, as lua/ai-feat-gates.lua's
ENTRANCE_ID_ACTIONS = ("open_entrance", "way_out_open", "mission_way")

CONFIG = {
    "gates_on": True,         # all of it: distance judged, unread refuses, the spot, the split watch, the pulse
    "gates_pulse_on": True,   # a gate opened briefly with a great danger far off (off: never with one in sight)
    "gates_split_on": True,   # the two sides of an opened door or hatch looked after until they join
    "gates_let_in_on": True,  # citizens shut out let in by the game's own look within hours, no enemy near
    "gates_lost_close_on": True,  # invaders in sight: a gate bridge that never came up is pulled again, the hatch kept shut
    "gates_race_on": True,    # (0.111) a gate stays open a moment for one of ours who is ahead of the enemy, looked at every 10 ticks
    "gates_first_on": True,   # (0.119) an army (3 or more) within 60 tiles: shut at once, but for one of ours who will be through before it
    "gates_sortie_on": True,  # (0.111) a gate stays open behind soldiers sent at an enemy outside, no enemy within 12 tiles of it
    "gates_canopy_on": True,  # an enemy under a tree stands outside, not inside the fort
    "gates_call_on": True,    # those shut out called to a gate that would open for them, a soldier's outdoor job dropped
    "gates_second_way_on": True,  # a second way in dug only where a hatch closes it; one standing open gated or shut
    "gates_second_way_ask_days": 3,  # ...its gate asked for again this often
    "gates_second_way_days": 28,     # ...no gate after this many days open: shut for good (another way out open)
    "gates_past_beast_on": True,  # an unarmed soldier called in whose way in passes a danger: another way in, or off it
    "gates_sealed_on": True,  # a beast shut in the caverns with no way up is no danger to the surface's gates and trees
    "gates_perch_on": True,   # (0.114) a fruit picker on a branch, or a traveller still climbing to the map's edge, is not cut off
    "gates_call_back_on": False,  # (0.115, on trial) a bridge under way with one of ours stepping on it: its own flags set back
    "gates_call_soldier_on": False,  # (0.118, on trial) a soldier shut out alone called to the gate, and in as it opens, by a move order of his own
    "gates_lying_on": True,   # (0.116) one of ours lying on the drawbridge a danger comes to: woken, or carried in where nothing else shuts that gate
    "gates_guard_back_on": True,  # (0.119 n5) the gate's guard stands 15 steps behind its bridge, and it is not raised under soldiers at grips there
    "gates_hidden_were_on": True,  # (0.119) a werebeast in beast form within 12 tiles of a gate shuts it though hidden, to the full moon's end at the latest
    "gates_tree_on": True,    # a citizen up a tree said as such, and the tree felled
    "gates_tree_days": 2,     # ...once up there this many game days
    "gates_tree_stair_on": False,  # (0.114, on trial) a stair built beside it instead: a fall of 3 levels or more, or marked and not cut
    "gates_tree_stair_fall": 3,    # ...levels
    "gates_tree_stair_days": 10,   # ...he is not down this long after it was begun: the tree is felled after all
}


def _ext(memory) -> dict:
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    d = memory.ext.get(NAME)
    if not isinstance(d, dict):
        d = memory.ext[NAME] = {}
    return d


def _cfg(cfg, k):
    return _d(cfg).get(k, CONFIG[k])


def watch_section(s: dict) -> dict:
    return _d(_d(_d(s).get("entrances")).get("gates_watch"))


def switch_rule(s, ctx, proposals, notes) -> None:
    """The game's switches set as the config has them."""
    from planner_core import Proposal
    sec = watch_section(s)
    # (0.114 review) a stair under way went on for 14 days, its builder outside, with its switch off again
    if (_d(sec.get("tree_stair")).get("n") or 0) > 0 and not (_cfg(ctx.cfg, "gates_on") and _cfg(ctx.cfg, "gates_tree_stair_on")):
        proposals.append(Proposal("gates_switch", {"type": "gates_tree_stair", "stop": True},
                                  "the stairs up to dwarves in trees are switched off: nobody goes out to build one any more", 1))
    if not isinstance(sec.get("on"), bool):
        return                                  # an older bridge, or the section not read
    on = bool(_cfg(ctx.cfg, "gates_on"))        # (off: every part of it, each read by itself in the game's scripts)
    want = {"on": on, "pulse": on and bool(_cfg(ctx.cfg, "gates_pulse_on")),
            "split": on and bool(_cfg(ctx.cfg, "gates_split_on"))}
    have = {"on": sec.get("on"), "pulse": sec.get("pulse_on"), "split": sec.get("split_on")}
    if isinstance(sec.get("trade_siege_lane_on"), bool):
        from planner_trade_siege_lane import CONFIG as trade_lane
        want["trade_siege_lane"] = bool(_d(ctx.cfg).get("trade_siege_lane_on", trade_lane["trade_siege_lane_on"]))
        have["trade_siege_lane"] = sec["trade_siege_lane_on"]
    for k in ("let_in", "lost_close", "canopy", "call", "second_way", "past", "sealed", "race", "first", "sortie", "perch", "call_back", "call_soldier", "lying", "guard_back", "hidden_were"):
        if isinstance(sec.get(k + "_on"), bool):
            want[k], have[k] = on and bool(_cfg(ctx.cfg, f"gates_{'past_beast' if k == 'past' else k}_on")), sec[k + "_on"]
    if want != have:
        proposals.append(Proposal("gates_switch", dict({"type": "gates_switch"}, **want),
                                  "the gates' switches in the game set as the AI's settings have them", 0))


def stuck_rule(s, ctx, proposals, notes) -> None:
    """A gate that isn't a way through though it was opened: never left unsaid."""
    if not _cfg(ctx.cfg, "gates_on"):
        return
    words = {"gave_up": "reads open, but the game's walk map still holds it shut after {c} time(s) shut and open again: "
                        "the AI takes it down if it shuts anyone out",
             "stays_shut": "reads shut again each time it is opened: the way through it is not open",
             "left_split": "reads open, but the game's walk map holds it shut",
             "unread": "was opened, and whether anyone can pass it can't be read"}
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    for p in _l(watch_section(s).get("stuck")):
        p = _d(p)
        if p.get("how") in words:
            notes.append(f"the gate at x{p.get('x')} y{p.get('y')} elevation {(p.get('z') or 0) + off} "
                         + words[p["how"]].format(c=p.get("cycles") or 0))


def stair_turn(r: dict, rec: dict, ctx) -> str:
    """(0.114) "ask": a stair up to him rather than the axe; "wait": one is being built; "": the tree's turn."""
    if not _cfg(ctx.cfg, "gates_tree_stair_on") or rec.get("no_stair"):
        return ""
    begun = rec.get("stair")
    if isinstance(begun, int):
        return "wait" if 0 <= ctx.now - begun < int(_cfg(ctx.cfg, "gates_tree_stair_days")) * DAY else ""
    t = rec.get("tick")
    # (a tree that can't be marked is asked again each day: that day is its wait, or three would never pass)
    uncut = ((int(rec.get("n") or 0) >= 1 or rec.get("refused")) and isinstance(t, int)
             and ctx.now - t >= (1 if rec.get("refused") else TREE_RETRY_DAYS) * DAY)
    up = _d(r.get("perch")).get("up")
    return "ask" if uncut or (isinstance(up, int) and up >= int(_cfg(ctx.cfg, "gates_tree_stair_fall"))) else ""


def tree_rule(s, ctx, proposals, notes) -> None:
    """The tree under a citizen who can't walk down marked for felling (C, 12
    Granite y254: a gem cutter died of thirst one level up, seven stairs refused)."""
    from planner_core import Proposal, ask_player
    from planner_gates_open import up_tree
    ent = _d(s.get("entrances"))
    rows = [r for r in _l(ent.get("stranded")) if isinstance(r, dict) and up_tree(r, ctx.cfg)
            and isinstance(r.get("id"), int)
            and int(r.get("out_ticks") or 0) >= int(_cfg(ctx.cfg, "gates_tree_days")) * DAY]
    ext = _ext(ctx.memory)
    asked = ext.setdefault("trees", {})
    for k in [k for k in asked if k not in {str(r["id"]) for r in rows}]:
        del asked[k]
    if not rows:
        return
    oth = s.get("others_on_map")
    reach = _d(oth).get("threats_that_can_reach_dwarves")
    # (0.109.1) an enemy known to be over FELL_ENEMY tiles from the tree doesn't leave them there to die
    # (one that can walk in, or the watcher armed, held it however far)
    # danger_sealed: every danger in sight is shut in the caverns
    far = [r for r in rows if (r["danger_near"] > FELL_ENEMY if isinstance(r.get("danger_near"), int)
                               else reach == 0 and r.get("danger_sealed") is True)]
    if not isinstance(reach, int) or ((reach > 0 or ent.get("armed")) and not far):
        notes.append(f"{len(rows)} citizen(s) up a tree: it is felled once no enemy is about (a woodcutter must go out to it)")
        return
    if reach > 0 or ent.get("armed"):
        rows = far
    # a mark the game took back for a danger: no try of the cutters', asked again half a day on
    back = {str(b["unit_id"]): b["tick"] for b in _l(watch_section(s).get("log")) if isinstance(b, dict)
            and b.get("kind") == "tree_back" and isinstance(b.get("tick"), int) and b.get("unit_id") is not None}
    for k, t in back.items():
        rec = _d(asked.get(k))
        if isinstance(rec.get("tick"), int) and t >= rec["tick"]:
            n = int(rec.get("n") or 0) - 1
            asked[k] = dict({k2: rec[k2] for k2 in ("stair", "no_stair") if k2 in rec}, n=max(0, n), back=t)
    # (0.114) one whose rescue had to wait goes behind the others: asked first in every cycle, he kept the rest from theirs
    for r in sorted(rows, key=lambda r: (_d(asked.get(str(r["id"]))).get("wait") or 0, -int(r.get("out_ticks") or 0))):
        rec = _d(asked.get(str(r["id"])))
        name = r.get("name") or "a dwarf"
        turn = stair_turn(r, rec, ctx)
        if turn == "ask":
            up = _d(r.get("perch")).get("up")
            proposals.append(Proposal("gates_tree", {"type": "gates_tree_stair", "unit_id": r["id"]},
                                      f"{name} has been up a tree at x{r.get('x')} y{r.get('y')} for {r.get('out_days')} day(s) "
                                      f"and can't climb down: build a stair up to them ("
                                      + (f"felled, the tree would throw them down {up} levels)" if not rec.get("n")
                                         else "nobody has cut the tree)"), 0))
            return
        if turn == "wait":
            notes.append(f"{name} is up a tree at x{r.get('x')} y{r.get('y')}: a stair is being built up to them")
            continue
        if int(rec.get("n") or 0) >= TREE_TRIES:               # (0.114: said, and asked again all the same: nobody may be there)
            ask_player(notes, f"{name} has been up a tree at x{r.get('x')} y{r.get('y')} for {r.get('out_days')} day(s); "
                              f"the AI marked it for felling {rec['n']} time(s) and nobody has cut it: an axe and a "
                              "woodcutter who can get out are needed; the AI goes on asking")
        elif rec.get("refused"):
            notes.append(f"{name} is up a tree at x{r.get('x')} y{r.get('y')} and it can't be marked for felling "
                         f"({rec['refused']}): tried again")
        t = rec.get("tick")
        if isinstance(rec.get("back"), int) and 0 <= ctx.now - rec["back"] < DAY // 2:
            continue
        if isinstance(t, int) and 0 <= ctx.now - t < (1 if rec.get("refused") else TREE_RETRY_DAYS) * DAY:
            continue
        up = _d(r.get("perch")).get("up")
        proposals.append(Proposal("gates_tree", {"type": "gates_fell_tree", "unit_id": r["id"]},
                                  f"{name} has been up a tree at x{r.get('x')} y{r.get('y')} for {r.get('out_days')} day(s) "
                                  f"and can't walk down: fell it (they fall {up if isinstance(up, int) else 'a few'} level(s); "
                                  "left there they die of thirst)", 0))
        return


def second_way_rule(s, ctx, proposals, notes) -> None:
    """A second way in the AI dug that stands open with no gate (C and E, 5 Dec: to the
    run's end, the gate rule's own retry doubling to months): its gate asked for every few
    days; none after `gates_second_way_days`: walled for good, another way out open."""
    from planner_core import Proposal, ask_player, player_rules
    if not _cfg(ctx.cfg, "gates_second_way_on"):
        return
    ent = _d(s.get("entrances"))
    if not ent.get("scanned") or watch_section(s).get("second_way_on") is not True:
        return
    es = [e for e in _l(ent.get("entrances")) if isinstance(e, dict)]
    book = _ext(ctx.memory).setdefault("second_way", {})
    ways = [e for e in es if e.get("kind") == "surface" and isinstance(e.get("second_way"), int)]
    here = {str(e["second_way"]) for e in ways if not e.get("sealed")}      # (one being gated still counts its days)
    if not ent.get("capped"):
        for k in [k for k in book if k not in here]:
            del book[k]                         # closed: counted afresh if it opens again
    if not here or not player_rules(s).get("fortify_entrances", True):
        return
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    for e in ways:
        pid = str(e["second_way"])
        if pid not in here:
            continue
        rec = book.get(pid)
        if not isinstance(rec, dict) or not isinstance(rec.get("since"), int) or ctx.now < rec["since"]:
            rec = book[pid] = {"since": ctx.now}
        days = (ctx.now - rec["since"]) // DAY
        where = f"the second way in at x{e.get('x')} y{e.get('y')} elevation {(e.get('z') or 0) + off}"
        over = days >= int(_cfg(ctx.cfg, "gates_second_way_days"))
        if e.get("closing"):
            if over:
                notes.append(f"{where} has stood open {days} days: its gate or wall is planned and not built yet "
                             "(a mason, stone and the way to it are needed)")
            continue
        if over and rec.get("shut_why"):
            ask_player(notes, f"{where} has stood open {days} days: neither a gate nor a wall fits it "
                              f"({str(rec['shut_why'])[:160]}); the AI goes on trying: wall it yourself if you can")
        mine = [p for p in proposals if _d(getattr(p, "action", None)).get("entrance_id") == e.get("id")
                and p.action.get("type") in ("fortify_entrance", "cut_entrance", "build_gate_doors")]
        if mine and not over:
            continue                            # the gate rule's own turn
        last = rec.get("asked")
        if isinstance(last, int) and 0 <= ctx.now - last < int(_cfg(ctx.cfg, "gates_second_way_ask_days")) * DAY:
            continue
        others = [x for x in es if x.get("kind") == "surface" and x.get("id") != e.get("id")
                  and not isinstance(x.get("second_way"), int) and x.get("closed") is not True and not x.get("split")]
        # past the limit the gate and the wall take turns: a gate that fits now is better than a wall
        if over and others and not rec.get("wall_last"):
            style, what = "sealed", f"no gate in {days} days: shut it for good (the fort keeps its other way out)"
        elif isinstance(e.get("cut_hatches"), int) and e["cut_hatches"] > 0:
            style, what = None, "a hatch on its stair"
        else:
            style, what = "plain", "its gate asked for again"
        act = ({"type": "cut_entrance", "entrance_id": e["id"], "second_way": e["second_way"]} if style is None
               else {"type": "fortify_entrance", "entrance_id": e["id"], "style": style, "second_way": e["second_way"]})
        if mine:
            proposals[:] = [p for p in proposals if p not in mine]
        proposals.append(Proposal("second_way_shut" if style == "sealed" else "second_way_gate", act, f"{where} stands open with no gate ({days} days): {what}", 3))
        return


def note_second_way_ask(action, reply, memory, now) -> None:
    """The second way's gate or wall asked for: when, and why the wall was refused."""
    a, r = _d(action), _d(reply)
    if a.get("type") not in ("fortify_entrance", "cut_entrance") or a.get("dry_run"):
        return
    pid = a.get("second_way")
    rec = _d(_d(_ext(memory).get("second_way")).get(str(pid)))
    if not rec:
        return
    rec["asked"], rec["wall_last"] = now, a.get("style") == "sealed"
    if rec["wall_last"]:
        rec["shut_why"] = str(r.get("error") or "no answer") if r.get("ok") is not True else ""


def spot_filter(s, ctx, proposals, notes) -> None:
    """Every action whose `id` is an entrance's number names its spot too."""
    from planner_gates_open import with_spot
    by_id = {e.get("id"): e for e in _l(_d(s.get("entrances")).get("entrances")) if isinstance(e, dict)}
    for p in proposals:
        a = getattr(p, "action", None)
        if isinstance(a, dict) and a.get("type") in ENTRANCE_ID_ACTIONS and "entrance_spot" not in a:
            with_spot(a, by_id.get(a.get("id")), ctx.cfg)


def record(action, reply, memory, now) -> None:
    a, r = _d(action), _d(reply)
    note_second_way_ask(a, r, memory, now)
    note_stair_wall(a, r, memory, now)
    if a.get("type") == "gates_tree_stair" and a.get("stop"):
        return
    if a.get("type") in ("gates_tree_stair", "gates_fell_tree") and not a.get("dry_run") and r.get("waiting") and not r.get("ok"):
        _ext(memory).setdefault("trees", {}).setdefault(str(a.get("unit_id")), {})["wait"] = now
        return
    if a.get("type") == "gates_tree_stair" and not a.get("dry_run") and (r.get("ok") or not r.get("waiting")):
        rec = _ext(memory).setdefault("trees", {}).setdefault(str(a.get("unit_id")), {})
        rec["stair" if r.get("ok") else "no_stair"] = now
        return
    if a.get("type") != "gates_fell_tree" or a.get("dry_run"):
        return
    asked = _ext(memory).setdefault("trees", {})
    rec = _d(asked.get(str(a.get("unit_id"))))
    new = dict({k: rec[k] for k in ("stair", "no_stair") if k in rec}, tick=now, n=int(rec.get("n") or 0) + (1 if r.get("ok") else 0))
    if not r.get("ok"):
        new["refused"] = str(r.get("error") or "no answer")[:120]      # (0.114) no mark was made: none of the cutters' tries
    asked[str(a.get("unit_id"))] = new


def journal(s, memory) -> list:
    """The game's own log since the last cycle, a line each."""
    ext = _ext(memory)
    rows = [r for r in _l(watch_section(s).get("log")) if isinstance(r, dict) and isinstance(r.get("seq"), int)]
    if not rows:
        return []
    last = ext.get("seq") if isinstance(ext.get("seq"), int) else 0
    top = max(r["seq"] for r in rows)
    if top < last:
        last = 0                                # the game's count began anew (a load)
    ext["seq"] = top
    keep = ("came_in", "still_out", "not_shut", "cycles", "ticks", "occ", "spot", "id")
    return [dict({"kind": "gates", "event": str(r.get("kind")), "tick": r.get("tick"), "text": str(r.get("text"))[:300]},
                 **{k: r[k] for k in keep if k in r}) for r in rows if r["seq"] > last]


FEATURE = {
    "name": NAME,
    "config": CONFIG,
    "rules": [("safety", switch_rule), ("safety", stuck_rule), ("needs", tree_rule), ("needs", second_way_rule), ("needs", stair_wall_rule), ("filter", spot_filter), ("filter", stair_wall_filter)],
    "classes": {"gates_switch": "survival", "gates_tree": "survival", "gates_fell_tree": "survival", "gates_tree_stair": "survival", "second_way_gate": "survival",
                "second_way_shut": "survival", "stair_wall": "defence", "stair_open": "survival"},
    "words": {"gates_fell_tree": "fell the tree under a stuck dwarf", "gates_tree_stair": "build a stair up to a dwarf stuck in a tree", "gates_switch": "set the gates' switches", "stair_wall": "close the old stair for good"},
    "themes": {"gates_tree": "a citizen up a tree brought down", "gates_switch": "the gates' switches",
               "second_way_gate": "a gate on the second way in",
               "second_way_shut": "the second way in shut for good",
               "stair_wall": "the old stair closed for good", "stair_open": "the old stair opened again"},
    "no_cooldown": ["gates_switch"],
    "record": record,
    "journal": journal,
    "off": switch_rule,       # gates_on False reaches the game too (its waiter and its calls go on by themselves)
}
