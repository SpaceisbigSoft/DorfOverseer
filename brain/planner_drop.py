"""The Drop (0.106): a great beast lured onto prepared tiles of the cavern way, and a slab
of rock dropped on it. The game's side is lua/ai-drop.lua (its head has the drawing).

Off by default (`drop_on`): nothing of it has run in a game yet.

  drop_build  the next step, one a cooldown: the site, the two rooms, the support, its lever and
              link, the slab cut free, the walls. The bridge judges each step by the map. Also
              the clean-up, and the new slab after a fall.
  drop_parts  mechanisms made for its lever and link.
  drop_arm    a great beast is in the way's cavern and every fact is good (the bridge's arm_why:
              nobody below, nobody in the tunnel, the drawbridge proven up, a bait): armed. The
              bridge's own watcher springs it; no lever is pulled from here.
  drop_keep   an armed Drop is renewed about daily: not renewed (this switched off, the brain
              gone), it disarms itself after three days.
              (0.114: `off` disarms it at once.)
  drop_ambush while a beast is near, up to two free armed squads wait at the top of the stair,
              behind the hatch and the raised drawbridge; called off once it is over. They are
              never sent in.

make_way (the filter) keeps the other rules from undoing it: while the way's hatch is open for
its builders (the drawbridge up) "its job is done" does not shut it; no lure pocket or kill zone
goes in its tunnel; while it is armed nothing lowers the drawbridge or opens the seal, but for a
citizen left outside (then the bridge disarms it).
"""

from __future__ import annotations

from actuator_claims import ordered_squads
from digest import _d, _l, game_text
from planner_bait import TABLES
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, can_fight, queued, young_fort
from planner_cavern_way import cavern_way
from util import is_int as _int, is_num as _num

__all__ = ["CONFIG", "section", "build", "arm", "ambush", "make_way", "off", "journal"]

CONFIG = {
    "drop_on": False,                 # off until the live checks of a staged beast pass
    "drop_shaft": False,              # the deck under the slab opened first (only if a slab stops on it)
    "drop_bait": "animal",            # "animal" (a table when none is spare) or "table"
    "drop_min_citizens": 30,
    "drop_squads": 2,
    "drop_build_cooldown_ticks": 300,
    "drop_arm_cooldown_ticks": 100,
    "drop_keep_cooldown_ticks": 600,
    "drop_parts_cooldown_ticks": 1200,
    "drop_ambush_cooldown_ticks": 100,
}
MECHANISMS = 3                        # the lever's one and the link's two
DANGER_TILES = 25
LATER = ("none", "refused", "waiting")     # no Drop in the tunnel yet
SPRUNG = ("armed", "fired")


def _drop_c(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def section(s: dict) -> dict | None:
    d = s.get("drop")
    if not isinstance(d, dict) or not d.get("state") or "error" in d or "drop" in _d(s.get("_errors")):
        return None
    return d


def _way_near(s: dict) -> bool:
    """A danger near the cavern way's door, or that can't be told."""
    w = cavern_way(s)
    if w is None or not isinstance(w.get("dangers"), list):
        return True
    return any(not isinstance(x, dict) or not _num(x.get("d")) or x["d"] <= DANGER_TILES for x in w["dangers"])


def build(s: dict, ctx, proposals: list, notes: list) -> None:
    d = section(s)
    if d is None:
        return
    cfg, m, now = ctx.cfg, ctx.memory.ext.setdefault("drop", {}), ctx.now
    state, stage = d["state"], str(d.get("stage") or "")
    step = {"type": "drop", "step": "build"}
    if _drop_c(cfg, "drop_shaft"):
        step["shaft"] = True
    if _drop_c(cfg, "drop_bait") == "table":
        step["bait"] = "table"
    if d.get("trapped"):
        # whoever is behind its walls first: whatever else is about, in a fort of any size
        proposals.append(Proposal("drop_build", step, "someone is shut in the Drop's rooms: let out", 0))
        return
    if state in SPRUNG or state == "resting":
        return
    if d.get("given_up"):
        if d.get("door_held") and not d.get("beast"):
            proposals.append(Proposal("drop_build", step, "the Drop is given up: the cavern way's door given back", 5))
        notes.append(f"the Drop: {d.get('misses')} falls killed nothing, no more are built")
        return
    if state == "waiting":
        notes.append(f"the Drop waits: {game_text(d.get('why'), 120)}")
        return
    if young_fort(s, cfg) or (ctx.citizens or 0) < int(_drop_c(cfg, "drop_min_citizens")):
        return
    if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
        if state != "ready":
            notes.append("the Drop's next step waits: enemies can reach the dwarves")
        return
    if state in ("none", "refused"):
        w = cavern_way(s) or {}
        if state == "refused" and (d.get("retry_ticks") or 0) > 0:
            notes.append(f"the Drop has no place in the cavern way ({game_text(d.get('why'), 120)})")
            return
        if w.get("state") == "ready" and w.get("guard") == "bridge" and w.get("bridge_linked") is True:
            proposals.append(Proposal("drop_build", step, "a slab of rock over the cavern way's tunnel, to drop on a "
                                      "great beast that comes in: a place for it is looked for", 6))
        return
    if state == "ready":
        # built: only the table for a bait, or the way's door given back, are left to do
        if not d.get("beast") and not d.get("bait") and not d.get("table_open") and d.get("tables") == 0:
            if not queued(s, TABLES):                    # (0.117) nobody ever had one made, and the gate was opened for it in vain
                proposals.append(Proposal("drop_parts", {"type": "work_order", "recipe": "stone_table", "amount": 1},
                                          "the Drop's bait: no spare animal, and no table free", 5, True))
            if not d.get("hatch_open") and not d.get("door_held"):
                return
        # (0.117) and the way's hatch let down behind its builders: it stood open till its three days were over
        if not d.get("beast") and (not d.get("bait") or d.get("table_open") or d.get("door_held") or d.get("hatch_open")):
            proposals.append(Proposal("drop_build", step, "the Drop is built: its bait, the way's door and hatch seen to", 5))
        return
    if d.get("stalled"):
        notes.append(f"the Drop's step ({stage.replace('_', ' ')}) has made no headway for a month")
    if stage in ("support", "lever", "link") and _int(d.get("mechanisms")) and not d.get("wait"):
        short = (MECHANISMS if stage != "link" else 2) - d["mechanisms"]
        if short > 0:
            if not queued(s, {"mechanisms"}):
                proposals.append(Proposal("drop_parts", {"type": "work_order", "recipe": "mechanisms", "amount": short},
                                          f"the Drop's lever and its link need {MECHANISMS} mechanisms, "
                                          f"{d['mechanisms']} free", 5, True))
            if stage != "support":
                return
    if d.get("wait"):
        # under way: asked again now and then (the hatch may have to be opened for its builders again)
        last = m.get("asked")
        if _int(last) and 0 <= now - last < TICKS_PER_DAY:
            return
    m["asked"] = now
    proposals.append(Proposal("drop_build", step, f"the Drop's next step ({stage.replace('_', ' ')})",
                              5))


def arm(s: dict, ctx, proposals: list, notes: list) -> None:
    d = section(s)
    if d is None:
        return
    name = _d(d.get("beast")).get("name") or "a great beast"
    if d["state"] == "armed":
        w = _d(d.get("watch"))
        notes.append(f"the Drop is armed for {name} ({d.get('days') or 0} day(s), bait: {d.get('bait') or 'none'})"
                     + (f"; held: {w['held']}" if w.get("held") else ""))
        if not _num(d.get("renewed_ticks")) or d["renewed_ticks"] >= TICKS_PER_DAY // 2:
            proposals.append(Proposal("drop_keep", {"type": "drop", "step": "keep"},
                                      "the armed Drop is kept for another day", 1))
    elif d["state"] == "ready" and d.get("beast"):
        if d.get("arm_why"):
            notes.append(f"the Drop is not armed for {name}: {game_text(d['arm_why'], 120)}")
        else:
            proposals.append(Proposal("drop_arm", {"type": "drop", "step": "arm"},
                                      f"{name} is in the caverns, nobody is below and the way's drawbridge is up: "
                                      "the Drop is baited and armed", 1))


def off(s: dict, ctx, proposals: list, notes: list) -> None:
    """(0.114 review) Switched off: disarmed now, not in three days; nobody is left shut in, no squad at its post."""
    d = section(s)
    if d is None or d["state"] in LATER:
        return
    if d.get("trapped"):
        proposals.append(Proposal("drop_build", {"type": "drop", "step": "build"}, "someone is shut in the Drop's rooms: let out", 0))
    if d["state"] == "armed":
        proposals.append(Proposal("drop_arm", {"type": "drop_disarm", "why": "switched off"}, "the Drop is switched off: disarmed", 1))
    if d["state"] != "fired":
        ambush({**s, "drop": {**d, "state": "off"}}, ctx, proposals, notes)       # (its post alone: called off)


def ambush(s: dict, ctx, proposals: list, notes: list) -> None:
    d = section(s)
    post = _d(_d(d).get("post"))
    if d is None or not all(_int(post.get(c)) for c in "xyz"):
        return
    at = {c: post[c] for c in "xyz"}
    squads = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]
    there = [q for q in squads if {c: _d(q.get("stationed")).get(c) for c in "xyz"} == at]
    near = _d(d.get("watch")).get("near")
    busy = {i for p in proposals for i in ordered_squads(p.action)}      # (0.117: a uniform asked for it keeps no squad from its post)
    for q in [q for q in there if q.get("parched") and q["id"] not in busy and q.get("ai_orders") and (q.get("orders") or 0) <= q["ai_orders"]]:      # (0.111) an arming lasts up to 28 days
        proposals.append(Proposal("drop_ambush", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                  f"{q.get('name') or 'the squad'} goes to drink: off its post behind the Drop", 1))
        busy.add(q["id"])
    if d["state"] == "fired" or (d["state"] == "armed" and _num(near)):
        free = [q for q in squads if q not in there and q["id"] not in busy and not q.get("ai_orders")
                and not q.get("orders") and not q.get("sheltering") and not q.get("parched") and can_fight(q, ctx.cfg)]
        free.sort(key=lambda q: (-(_d(q.get("power")).get("power") or 0), q["id"]))
        for q in free[:max(0, int(_drop_c(ctx.cfg, "drop_squads")) - len(there))]:
            proposals.append(Proposal("drop_ambush", {"type": "squad_station", "squad_id": q["id"], **at,
                                                      "what": "behind the Drop"},
                                      f"a great beast nears the Drop: {q.get('name') or 'a squad'} waits at the top of "
                                      "the cavern way's stair, behind its hatch and raised drawbridge", 1))
    elif d["state"] != "armed":
        for q in there:
            if q["id"] not in busy and q.get("ai_orders") and (q.get("orders") or 0) <= q["ai_orders"]:
                proposals.append(Proposal("drop_ambush", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                          f"the Drop is no longer armed: {q.get('name') or 'the squad'} comes off its "
                                          "post", 2))


def make_way(s: dict, ctx, proposals: list, notes: list) -> None:
    d = section(s)
    if d is None or d["state"] in ("none", "refused"):
        return
    w = cavern_way(s) or {}
    door = _d(w.get("door"))
    here = tuple(door.get(c) for c in "xyz")
    key = ",".join(str(v) for v in here)
    ours = {e.get("id") for e in _l(_d(s.get("killzones")).get("entrances"))
            if isinstance(e, dict) and tuple(e.get(c) for c in "xyz") == here}
    # B1 up: the open hatch lets nothing in. With the bait's builders in the tunnel the door is locked
    builders = (d.get("hatch_open") and w.get("bridge_up") is True or d.get("table_open")) and not _way_near(s)

    def bad(p) -> bool:
        a = p.action
        t = a.get("type")
        if p.rule == "cavern_way_shut":
            # (0.111) nor for the door it has locked itself while its table is set (shut and opened by turns)
            return bool(builders) and (p.priority > 0 or bool(d.get("table_open")) and "door is locked" in str(a.get("why")))
        if d["state"] != "waiting" and (t in ("build_lure", "lure_open") and a.get("opening") == key
                                        or t == "build_killzone" and a.get("entrance_id") in ours):
            return True
        if d["state"] in SPRUNG:
            if t == "cavern_way":
                return a.get("step") == "build" or a.get("step") == "open" and a.get("why") != "stranded"
            return t == "seal_cavern" and a.get("open") is True
        return False

    out = [p for p in proposals if bad(p)]
    if out:
        proposals[:] = [p for p in proposals if not any(p is x for x in out)]
        notes.append("the Drop is " + ("armed" if d["state"] in SPRUNG else "in the cavern way") + ": left out "
                     + ", ".join(sorted({p.rule for p in out})))


def journal(s: dict, memory) -> list:
    """A line when its state or stage changes, or a fall has its result."""
    d = section(s)
    if d is None or d["state"] == "none":
        return []
    f = _d(d.get("fired"))
    now = [d["state"], d.get("stage"), f.get("result"), d.get("kills"), d.get("misses")]
    m = memory.ext.setdefault("drop", {})
    if m.get("said") == now:
        return []
    m["said"] = now
    return [{"kind": "drop", "tick": abs_tick(s), "state": d["state"], "stage": d.get("stage"),
             "why": d.get("why") or d.get("arm_why"), "fired": f or None, "kills": d.get("kills"),
             "misses": d.get("misses")}]
