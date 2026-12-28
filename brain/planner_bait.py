"""(0.109; 0.118 prey) The bait room: a short open passage outside the gates, walled with fortifications, cage traps on
its floor and a living animal on a chain at its end (lua/ai-bait.lua has the drawing). Its bait was a table until the
ninth game: no beast went for it.

On since 0.119 (`bait_on`; beast_bait passed 28 Dec 2026). Before: whether a beast comes for the animal is unproven in 53.17; the bench's
`beast_bait` judges it (brain/scenario_beast.py), with this switched on for its own copy.

Before it, peace built nothing that draws a beast to a trap. The kill zones and the siege's lane lie
in the way in, which a shut gate leaves without a reason to walk; the lure pocket waits for a beast
already sealed in a cavern; the Drop (off) has a bait, for the caverns only.

  bait_room   the next step, only in quiet times: the place, the walls, the traps, the chain, the animal
  bait_parts  what it lacks: mechanisms, cages, a chain or rope

It holds cyclopes, giants, ettins, minotaurs and most megabeasts. Forgotten beasts and titans never
spring a trap (TRAPAVOID) unless webbed, and nothing here webs: with one about, that is said.
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, Proposal, queued, young_fort
from planner_siege_lane import _links_short, lane_quiet
from util import is_int as _int

__all__ = ["CONFIG", "section", "build", "journal"]

CONFIG = {
    "bait_on": True,                        # (0.119) beast_bait passed 28 Dec; the owner: lure it into a trap if it makes sense
    "bait_min_citizens": 25,
    "bait_room_cooldown_ticks": 300,
    "bait_parts_cooldown_ticks": 1200,
}
CHAINS = {"metal_chain", "cloth_rope", "yarn_rope", "silk_rope"}
TABLES = {"stone_table", "wooden_table", "metal_table", "glass_table"}


def section(s: dict) -> dict | None:
    d = s.get("bait")
    if not isinstance(d, dict) or not d.get("state") or "error" in d or "bait" in _d(s.get("_errors")):
        return None
    return d


def _gated(s: dict) -> bool:
    """Every way in from the surface shuts: by one that doesn't, a bait only calls the beast in."""
    ways = [e for e in _l(_d(s.get("entrances")).get("entrances")) if isinstance(e, dict) and e.get("kind") != "cavern"]
    return bool(ways) and all(e.get("sealed") is True for e in ways)


def _avoiders(s: dict) -> list:
    return [str(t.get("name") or "a beast") for t in _l(_d(s.get("killzones")).get("threats"))
            if isinstance(t, dict) and t.get("great") and t.get("trapavoid") is True]


def _order(s: dict, proposals: list, recipe: str, also: set, n: int, why: str) -> None:
    if not queued(s, also | {recipe}):
        proposals.append(Proposal("bait_parts", {"type": "work_order", "recipe": recipe, "amount": n}, why, 5, True))


def build(s: dict, ctx, proposals: list, notes: list) -> None:
    d = section(s)
    if d is None:
        return
    for name in _avoiders(s)[:1]:
        notes.append(f"{name} avoids traps: the bait room does not hold it")
    cfg, m, now = ctx.cfg, ctx.memory.ext.setdefault("bait", {}), ctx.now
    state, stage = d["state"], str(d.get("stage") or "")
    if state == "ready":
        return
    if young_fort(s, cfg) and state in ("none", "refused") or (ctx.citizens or 0) < int(cfg["bait_min_citizens"]):
        return
    if not lane_quiet(s, ctx.memory, ctx.traits, cfg) or not _gated(s):
        return
    step = {"type": "bait_room"}
    if state in ("none", "refused"):
        if state == "refused" and (d.get("retry_ticks") or 0) > 0:
            notes.append(f"no place for the bait room ({game_text(d.get('why'), 120)})")
            return
        proposals.append(Proposal("bait_room", step, "a bait room outside the gates (a chained animal behind three cage traps), for a "
                                  "great beast that hunts: a place for it is looked for", 6))
        return
    if stage == "chain" and not d.get("wait") and d.get("chains") == 0:
        _order(s, proposals, "cloth_rope", CHAINS, 1, "the bait room's animal wants a rope or a chain")      # (stuck: metal_chain, by STUCK_FALLBACKS)
        return
    if d.get("no_animal"):
        notes.append("the bait room waits for an animal to spare (grown, tame, nobody's pet, no grazer, three of its kind)")
        return
    if stage == "traps" and _int(d.get("missing")) and _int(d.get("mechanisms")):
        short = d["missing"] - d["mechanisms"]
        if short > 0:
            _order(s, proposals, "mechanisms", set(), short, f"the bait room's traps want {d['missing']} mechanism(s), "
                                                             f"{d['mechanisms']} free")
        if d["mechanisms"] < 1 or _links_short(s):
            return                          # a gate's lever has the mechanisms first
    if stage == "cages":
        t = _d(d.get("traps"))
        lack = (t.get("built") or 0) - (t.get("loaded") or 0) - (t.get("full") or 0) - (d.get("cages") or 0)
        if lack > 0:
            _order(s, proposals, "wooden_cage", set(), lack, "cages for the bait room's traps")
        return                              # DF's own haulers load them
    if d.get("wait"):
        # under way: asked again once a day
        last = m.get("asked")
        if _int(last) and 0 <= now - last < TICKS_PER_DAY:
            return
    m["asked"] = now
    proposals.append(Proposal("bait_room", step, f"the bait room's next step ({stage})", 5))


def journal(s: dict, memory) -> list[dict]:
    """A line when its state, stage or catches change."""
    d = section(s)
    if d is None:
        return []
    m = memory.ext.setdefault("bait", {})
    now = [d["state"], d.get("stage"), len(_l(d.get("caught")))]
    if m.get("told") == now or (m.get("told") is None and d["state"] == "none"):
        return []
    m["told"] = now
    return [{"kind": "bait", **{k: d[k] for k in ("state", "stage", "why", "mouth", "traps", "caught") if d.get(k) not in (None, [])}}]
