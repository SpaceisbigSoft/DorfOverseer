"""The gates' feature (23 Dec plan; lua/ai-feat-gates.lua does the work in the
game): its switches, the tree under a citizen who can't walk down felled, a
gate the game still holds shut told every cycle, and journal lines for each
gate opened briefly, each split cured or given up."""

from __future__ import annotations

from digest import _d, _l

NAME = "gates"
DAY = 1200
TREE_RETRY_DAYS = 3
TREE_TRIES = 3
ENTRANCE_ID_ACTIONS = ("open_entrance", "way_out_open", "mission_way")

CONFIG = {
    "gates_on": True,         # all of it: distance judged, unread refuses, the spot, the split watch, the pulse
    "gates_pulse_on": True,   # a gate opened briefly with a great danger far off (off: never with one in sight)
    "gates_split_on": True,   # the two sides of an opened door or hatch looked after until they join
    "gates_let_in_on": True,  # citizens shut out let in by the game's own look within hours, no enemy near
    "gates_lost_close_on": True,  # invaders in sight: a gate bridge that never came up is pulled again, the hatch kept shut
    "gates_canopy_on": True,  # an enemy under a tree stands outside, not inside the fort
    "gates_call_on": True,    # those shut out called to a gate that would open for them, a soldier's outdoor job dropped
    "gates_tree_on": True,    # a citizen up a tree said as such, and the tree felled
    "gates_tree_days": 2,     # ...once up there this many game days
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
    if not isinstance(sec.get("on"), bool):
        return                                  # an older bridge, or the section not read
    on = bool(_cfg(ctx.cfg, "gates_on"))        # (off: every part of it, each read by itself in the game's scripts)
    want = {"on": on, "pulse": on and bool(_cfg(ctx.cfg, "gates_pulse_on")),
            "split": on and bool(_cfg(ctx.cfg, "gates_split_on"))}
    have = {"on": sec.get("on"), "pulse": sec.get("pulse_on"), "split": sec.get("split_on")}
    for k in ("let_in", "lost_close", "canopy", "call"):
        if isinstance(sec.get(k + "_on"), bool):
            want[k], have[k] = on and bool(_cfg(ctx.cfg, f"gates_{k}_on")), sec[k + "_on"]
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
    if not isinstance(reach, int) or reach > 0 or ent.get("armed"):
        notes.append(f"{len(rows)} citizen(s) up a tree: it is felled once no enemy is about (a woodcutter must go out to it)")
        return
    for r in sorted(rows, key=lambda r: -int(r.get("out_ticks") or 0)):
        rec = _d(asked.get(str(r["id"])))
        name = r.get("name") or "a dwarf"
        if int(rec.get("n") or 0) >= TREE_TRIES:
            ask_player(notes, f"{name} has been up a tree at x{r.get('x')} y{r.get('y')} for {r.get('out_days')} day(s); "
                              f"the AI marked it for felling {rec['n']} time(s) and nobody has cut it: an axe and a "
                              "woodcutter who can get out are needed")
            continue
        t = rec.get("tick")
        if isinstance(t, int) and 0 <= ctx.now - t < TREE_RETRY_DAYS * DAY:
            continue
        up = _d(r.get("perch")).get("up")
        proposals.append(Proposal("gates_tree", {"type": "gates_fell_tree", "unit_id": r["id"]},
                                  f"{name} has been up a tree at x{r.get('x')} y{r.get('y')} for {r.get('out_days')} day(s) "
                                  f"and can't walk down: fell it (they fall {up if isinstance(up, int) else 'a few'} level(s); "
                                  "left there they die of thirst)", 0))
        return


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
    if a.get("type") != "gates_fell_tree" or a.get("dry_run"):
        return
    asked = _ext(memory).setdefault("trees", {})
    rec = _d(asked.get(str(a.get("unit_id"))))
    if r.get("ok") or not r.get("waiting"):
        asked[str(a.get("unit_id"))] = {"tick": now, "n": int(rec.get("n") or 0) + 1}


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
    "rules": [("safety", switch_rule), ("safety", stuck_rule), ("needs", tree_rule), ("filter", spot_filter)],
    "classes": {"gates_switch": "survival", "gates_tree": "survival", "gates_fell_tree": "survival"},
    "words": {"gates_fell_tree": "fell the tree under a stuck dwarf", "gates_switch": "set the gates' switches"},
    "themes": {"gates_tree": "a citizen up a tree brought down", "gates_switch": "the gates' switches"},
    "no_cooldown": ["gates_switch"],
    "record": record,
    "journal": journal,
    "off": switch_rule,       # gates_on False reaches the game too (its waiter and its calls go on by themselves)
}
