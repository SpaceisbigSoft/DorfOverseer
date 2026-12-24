"""(0.109) The ambush: a baited pit outside the gates with a slab of rock over it, for a great beast
no cage trap takes (lua/ai-ambush.lua has the drawing; docs/beasts.md what it answers and what not).

Off by default (`ambush_on`): that a beast goes for the table, and what a fall does in 53.17, are
unproven; the bench's `beast_ambush` judges both.

  ambush_build  the next step, only in quiet times: the place, the pit, the rooms, the support with
                its lever and link, the table, the slab cut free, the walls; the same again after a fall
  ambush_parts  mechanisms and a table made for it
  ambush_arm    built and whole: armed, and renewed about daily, in peace and with a beast about
                alike (no dwarf is needed for it). The bridge's watcher springs it. Not renewed (the
                brain gone) it stands down by itself after three days
  off           `ambush_on` False: disarmed at once; what is built stands, whoever is shut in is let out
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_bait import TABLES, _gated
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, queued, young_fort
from planner_siege_lane import _links_short, lane_quiet
from util import is_int as _int, is_num as _num

__all__ = ["CONFIG", "section", "build", "arm", "off", "journal"]

CONFIG = {
    "ambush_on": False,                     # off until the bench's beast_ambush has passed
    "ambush_min_citizens": 30,
    "ambush_build_cooldown_ticks": 300,
    "ambush_arm_cooldown_ticks": 100,
    "ambush_parts_cooldown_ticks": 1200,
}
MECHANISMS = 3                              # the lever's one and the link's two
STEP = {"type": "beast_ambush", "step": "build"}


def section(s: dict) -> dict | None:
    d = s.get("ambush")
    if not isinstance(d, dict) or not d.get("state") or "error" in d or "ambush" in _d(s.get("_errors")):
        return None
    return d


def arm(s: dict, ctx, proposals: list, notes: list) -> None:
    d = section(s)
    if d is None or d.get("given_up"):
        return
    act = {"type": "beast_ambush", "step": "arm"}
    if d["state"] == "armed":
        held = _d(d.get("watch")).get("held")
        if held:
            notes.append(f"the ambush is held: {held}")
        if not _num(d.get("renewed_ticks")) or d["renewed_ticks"] >= TICKS_PER_DAY // 2:
            proposals.append(Proposal("ambush_arm", act, "the armed ambush is kept for another day", 1))
    elif d["state"] == "ready":
        if d.get("arm_why"):
            notes.append(f"the ambush is not armed: {game_text(d['arm_why'], 120)}")
        else:
            proposals.append(Proposal("ambush_arm", act, "the pit outside the gates is built and empty: armed", 1))


def off(s: dict, ctx, proposals: list, notes: list) -> None:
    """Switched off (or its lease over): never left armed."""
    d = section(s)
    if d is None:
        return
    if d.get("trapped"):
        proposals.append(Proposal("ambush_build", dict(STEP), "someone is shut in the ambush's rooms: let out", 0))
    if d.get("armed") is True or d["state"] == "armed":
        proposals.append(Proposal("ambush_arm", {"type": "ambush_disarm", "why": "switched off"},
                                  "the ambush is switched off: disarmed", 1))


def build(s: dict, ctx, proposals: list, notes: list) -> None:
    d = section(s)
    if d is None:
        return
    cfg, m, now = ctx.cfg, ctx.memory.ext.setdefault("ambush", {}), ctx.now
    state, stage = d["state"], str(d.get("stage") or "")
    if d.get("trapped"):                    # whoever is behind its walls: whatever else is about (the bridge waits for a danger near)
        proposals.append(Proposal("ambush_build", dict(STEP), "someone is shut in the ambush's rooms: let out", 0))
        return
    if state == "spoilt":
        notes.append(f"the ambush is given up, the ground round it is no longer whole ({game_text(d.get('why'), 120)})")
        return
    if d.get("given_up"):
        notes.append(f"the ambush: {d.get('misses')} falls killed nothing, no more are built")
        return
    if state not in ("none", "refused", "building"):
        return
    if (ctx.citizens or 0) < int(cfg["ambush_min_citizens"]) or state != "building" and young_fort(s, cfg):
        return
    if not lane_quiet(s, ctx.memory, ctx.traits, cfg) or not _gated(s):
        return
    if state != "building":
        if state == "refused" and (d.get("retry_ticks") or 0) > 0:
            notes.append(f"no place for the ambush ({game_text(d.get('why'), 120)})")
            return
        proposals.append(Proposal("ambush_build", dict(STEP), "a baited pit outside the gates with a slab of rock over it, for a "
                                  "great beast no trap takes: a place for it is looked for", 6))
        return
    if stage == "bait" and not d.get("wait") and d.get("tables") == 0:
        if not queued(s, TABLES):
            proposals.append(Proposal("ambush_parts", {"type": "work_order", "recipe": "stone_table", "amount": 1},
                                      "the ambush's table", 5, True))
        return
    if stage in ("support", "lever", "link") and not d.get("wait"):
        want, have = 2 if stage == "link" else MECHANISMS, d.get("mechanisms")
        if not _int(have):
            return
        if have < want and not queued(s, {"mechanisms"}):
            proposals.append(Proposal("ambush_parts", {"type": "work_order", "recipe": "mechanisms", "amount": want - have},
                                      f"the ambush's lever and link want {want} mechanisms, {have} free", 5, True))
        if stage != "support" and (have < want or _links_short(s)):
            return                          # (a gate's lever has the mechanisms first)
    if d.get("wait"):
        last = m.get("asked")
        if _int(last) and 0 <= now - last < TICKS_PER_DAY:
            return
    m["asked"] = now
    proposals.append(Proposal("ambush_build", dict(STEP), f"the ambush's next step ({stage.replace('_', ' ')})", 5))


def journal(s: dict, memory) -> list[dict]:
    """A line when its state or stage changes, or a fall has its result."""
    d = section(s)
    if d is None:
        return []
    f = _d(d.get("fired"))
    now = [d["state"], d.get("stage"), f.get("result"), d.get("misses"), len(_l(d.get("killed")))]
    m = memory.ext.setdefault("ambush", {})
    if m.get("told") == now or (m.get("told") is None and d["state"] == "none"):
        return []
    m["told"] = now
    return [{"kind": "ambush", "tick": abs_tick(s), "state": d["state"], "stage": d.get("stage"),
             "why": d.get("why") or d.get("arm_why"), "fired": f or None, "misses": d.get("misses"), "stair": d.get("stair")}]
