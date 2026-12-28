"""planner_seal_proof (0.110, 2.3): the cavern seal by what it holds, not by what was ordered.

A, spring of 256: door 1267 of the standing seal found open ten times; each lock was answered "ok" and nothing
more was done. lua/ai-feat-seal.lua puts walls behind the seal's doors and says whether they hold; here:
- keep_rule: while the seal stands and a great beast lives below, `seal_keep` gives the seal's plan (after three
  days without it the game's own watcher of the locks stopped) and has the walls looked at. (0.111) Once, and
  again when a fact of it changes (a beast, a way, a door's state) or the game holds it no more (`kept`); until
  then the report itself keeps it fresh. It was asked for every day, 25 times in 32 days, to hear the same;
- leak_rule: a beast that can walk to the dwarves with every lock on, a day long: a way in nobody has on
  record. The entrances are mapped again (what is found gets its door, planner_threats._cavern_doors), said;
- down_rule: the seal gone and a wall left: taken down.
`seal_on` False: the game is told, the walls come down, everything as before."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, abs_tick
from util import is_num

__all__ = ["CONFIG", "keep_rule", "leak_rule", "down_rule", "off_rule", "keep_action", "record"]

CONFIG = {
    "seal_on": True,                        # (0.110, 2.3) walls at the seal's doors, their effect looked at
    "seal_keep_cooldown_ticks": 1200,
    "seal_walls_down_cooldown_ticks": 1200,
    "seal_round_on": False,              # (0.115, on trial) a door that parts nothing (a way of the fort's own leads round it) is let go
    "seal_pocket_on": True,                 # (0.118) a hatch takes up to 8 walls, set round the lever of a well's shaft gate beside it
    "seal_leak_days": 1,                    # a beast with a way in this long: the entrances mapped again...
    "seal_leak_again_days": 7,              # ...and no sooner again than this
}
ALL_CAVERNS = "all caverns"
RETRY = 600                                 # a scan proposed and not done: proposed again after this


def _sec(s: dict) -> dict:
    if "seal_walls" in _d(s.get("_errors")):
        return {}
    v = s.get("seal_walls")
    return v if isinstance(v, dict) and "walls" in v else {}


def _sealed(s: dict) -> bool:
    v = _d(_d(s.get("threats")).get("sealed")).get(ALL_CAVERNS)
    return isinstance(v, dict) and v.get("opening") is not True          # (0.118: opened, only a bridge still to come down)


def keep_action(s: dict, great: list) -> dict:
    """The seal call's own fields, as planner_threats sends them."""
    from planner_cavern_seal import beast_far_side
    from planner_threats import seal_tiles
    caverns = [c for c in _l(_d(s.get("deep")).get("caverns")) if isinstance(c, dict)]
    act = {"type": "seal_keep", "on": True}
    tiles = []
    for c in caverns:
        for p in seal_tiles(c) if c.get("open") else []:
            t = {k: p.get(k) for k in ("x", "y", "z")}
            if all(is_num(v) for v in t.values()) and t not in tiles:
                tiles.append(t)
    if tiles:
        act["tiles"] = tiles[:20]
    zs = [z for c in caverns if is_num(c.get("z_top")) and is_num(c.get("z_bottom")) for z in (c["z_top"], c["z_bottom"])]
    if zs:
        act["z1"], act["z2"] = int(min(zs)), int(max(zs))
    bz, ids = beast_far_side(great, caverns)
    if bz:
        act["beast_zs"] = [list(z) for z in bz]
    if ids:
        act["beast_ids"] = ids[:10]
    return act


def _facts_of(act: dict, rows: list) -> list:
    """What a seal_keep would tell or find: the beasts, the ways, each door's state. Plain lists (kept in memory)."""
    return [sorted(act.get("beast_ids") or [], key=str), act.get("beast_zs") or [], act.get("z1"), act.get("z2"),
            sorted([t["x"], t["y"], t["z"]] for t in act.get("tiles") or []),
            sorted([str(r.get("door")), str(r.get("state"))] for r in rows)]


def _below(s: dict) -> list:
    """The great beasts the seal is for: those in the caverns, seen or not."""
    from planner_cavern_seal import great_on_map
    return [b for b in great_on_map(s) if str(_d(b).get("layer") or "") != "upper_levels"
            or _d(b).get("kind") == "forgotten beast"]


def keep_rule(s, ctx, proposals, notes) -> None:
    v = _sec(s)
    if not v or not _sealed(s):
        return
    from planner_threats import deep_read
    if not deep_read(s) or any(_d(p.action).get("type") == "seal_cavern" for p in proposals):
        return                                       # (sealed anew or opened this cycle: that call does it)
    great = _below(s)
    if not great:
        return
    rows = [r for r in _l(v.get("rows")) if isinstance(r, dict)]
    n = sum(1 for r in rows if r.get("state") == "walled")
    todo = [r for r in rows if r.get("state") in ("lock", "walling", "open")]
    names = ", ".join(str(_d(b).get("name") or "a great beast") for b in great[:2])
    act, ext = keep_action(s, great), ctx.memory.ext.setdefault("seal", {})
    want = ctx.cfg.get("seal_round_on") is True
    if want or v.get("round_on") is True:
        act["round"] = want
    round_pocket = ctx.cfg.get("seal_pocket_on") is not False
    if not round_pocket or v.get("pocket_off") is True:
        act["pocket"] = round_pocket
    facts, open_now = _facts_of(act, rows) + ([want] if "round" in act else []) + ([["pocket", round_pocket]] if "pocket" in act else []), any(r.get("state") == "open" and not r.get("unbuilt") for r in rows)
    if open_now or v.get("kept") is not True or ext.get("kept") != facts:
        ext["keep_try"] = facts                      # (theirs once the game has answered: `record`)
        proposals.append(Proposal("seal_keep", act,
                              f"{names} below: the seal's {len(rows)} door(s) looked at, {n} walled, {len(todo)} by a "
                              "lock alone (a beast breaks doors, no wall)", 2))
    for r in rows:
        if r.get("unbuilt"):                         # (0.112, B 257: a rescue stair's hatch "locked" 68 times in 20 days, never built)
            notes.append(f"the cavern seal's door {r.get('door')} is ordered and not built yet: it holds nothing till then")
        elif r.get("state") == "walling" and isinstance(r.get("no_way"), dict):      # (0.119, armies y257-259: 2 of 3 walls for three years)
            w = r["no_way"]
            notes.append(f"the cavern seal's door {r.get('door')} has {r.get('built')} of {r.get('need')} walls and holds by its lock: "
                         f"nobody can walk to where the last goes (x{w.get('x')} y{w.get('y')} z{w.get('z')})")
        elif r.get("state") in ("round", "wide", "parts", "built", "well", "stairs", "beyond", "lost", "way_open", "unread", "lever") and r.get("why"):
            notes.append(f"the cavern seal's door {r.get('door')} holds by its lock only: {r['why']}")


def leak_rule(s, ctx, proposals, notes) -> None:
    v, ext = _sec(s), ctx.memory.ext.setdefault("seal", {})
    who = [str(x) for x in _l(v.get("leak"))]
    if not v or not _sealed(s) or not who:
        ext.pop("leak", None)
        return
    now, was = abs_tick(s), ext.get("leak")
    if not (isinstance(was, dict) and isinstance(was.get("since"), int) and was["since"] <= now):
        was = ext["leak"] = {"since": now}
    if now - was["since"] < ctx.cfg.get("seal_leak_days", 1) * 1200:
        return
    last = was.get("asked")
    notes.append(f"the caverns are sealed and {who[0]} can still walk to the dwarves: a way in that no door of the "
                 "seal is on" + ("; the entrances were mapped again and it is not found yet" if isinstance(last, int)
                                 else "; the entrances are mapped again to find it"))
    if isinstance(last, int) and 0 <= now - last < ctx.cfg.get("seal_leak_again_days", 7) * 1200:
        return
    if any(_d(p.action).get("type") == "scan_entrances" for p in proposals):
        return
    if isinstance(was.get("tried"), int) and 0 <= now - was["tried"] < RETRY:
        return
    was["tried"] = now                               # (the week runs from a scan the game did: `record`)
    proposals.append(Proposal("seal_leak", {"type": "scan_entrances"},
                              f"{who[0]} can walk to the dwarves though every way on record is locked: map the "
                              "entrances again, what is found gets its door", 1))


def record(action, reply, memory, now) -> None:
    """A scan the game did, whoever asked for it: the week until the next one runs from here. A seal_keep it did:
    not asked again for the same facts."""
    if _d(action).get("type") == "seal_keep" and _d(action).get("on") is True and _d(reply).get("ok") is True:
        ext = memory.ext.setdefault("seal", {})
        if isinstance(ext.get("keep_try"), list):
            ext["kept"] = ext["keep_try"]
    if _d(action).get("type") == "scan_entrances" and _d(reply).get("ok") is True and isinstance(now, int):
        was = _d(memory.ext.get("seal")).get("leak")
        if isinstance(was, dict) and isinstance(was.get("tried"), int):
            was["asked"] = now


def _stay_up(v: dict, notes: list) -> None:
    """(0.110 r3) A wall the game would not mark for removal is asked for again each day; it is said."""
    n = v.get("down_failed")
    if is_num(n) and n > 0:
        notes.append(f"{n} wall(s) of the cavern seal could not be marked for removal: tried again each day")


def down_rule(s, ctx, proposals, notes) -> None:
    v = _sec(s)
    if v and not _sealed(s):
        _stay_up(v, notes)
    if v and not _sealed(s) and is_num(v.get("walls")) and v["walls"] > 0 and not v.get("sealed"):
        proposals.append(Proposal("seal_walls_down", {"type": "seal_walls_down"},
                                  f"nothing is sealed any more and {v['walls']} wall(s) of the seal stand: down with them", 2))


def off_rule(s, ctx, proposals, notes) -> None:
    v = _sec(s)
    walls = v.get("walls") if is_num(v.get("walls")) else 0
    if v and (v.get("on") is not False or walls > 0):        # (0.110 r2) asked again until the last wall is down
        proposals.append(Proposal("seal_keep", {"type": "seal_keep", "on": False},
                                  "the seal's walls are switched off: those standing come down", 3))
