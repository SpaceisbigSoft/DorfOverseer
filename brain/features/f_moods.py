"""Feature `moods` (0.105.152): failed strange moods near zero. The logic is in
planner_moods, planner_mood_help and planner_mood_kit; here is what plugs in."""

from __future__ import annotations

import planner_mood_kit as MK
from digest import _d
from planner_core import Proposal, TICKS_PER_DAY, abs_tick


def _fell_due(memory, who: str, now: int, cfg) -> bool:
    last = _d(MK.peek(memory).get("fell")).get(who)
    return not (isinstance(last, int) and 0 <= now - last < MK.opt(cfg, "moods_fell_again_days") * TICKS_PER_DAY)


def mood_first_rule(s, ctx, proposals, notes) -> None:
    """The jobs that bring what a waiting mood lacks done before all others."""
    if not MK.on(ctx.cfg):
        return
    n = MK.stock(s).get("rush")
    if isinstance(n, int) and n > 0:
        proposals.append(Proposal("mood", {"type": "mood_rush"},
                                  f"{n} job(s) bring what a strange mood waits for (its animal, hide, cloth, bar "
                                  "or tree): done before the fort's other work", 0))


def mood_kit_logs_rule(s, ctx, proposals, notes) -> None:
    """The kit's logs: under the line in reach, the nearest trees are felled
    (D had 12 logs and none in reach from summer to winter 252, 546 trees
    standing and none marked)."""
    cfg = ctx.cfg
    if not MK.on(cfg):
        return
    from planner_moods import mood_reserve_counts
    base = int(cfg.get("reserve_logs") or 0)
    want, have = MK.kit_want(s, cfg, "logs", base), mood_reserve_counts(s, cfg).get("logs")
    trees = _d(MK.stock(s).get("trees"))
    near, marked = trees.get("near"), trees.get("marked")
    if (not want or have is None or have >= want or not isinstance(near, int) or near <= (marked or 0)
            or (marked or 0) >= want or s.get("civ_alert") is not False or not _fell_due(ctx.memory, "kit", abs_tick(s), cfg)):
        return
    proposals.append(Proposal("mood_logs", {"type": "mood_fell", "limit": MK.opt(cfg, "moods_fell")},
                              f"{have} log(s) in the dwarves' reach, {want} kept for strange moods (two dwarves "
                              "went mad for a log): the nearest trees are felled",
                              6 if have == 0 else 8))      # (a fort's defence comes first for the cycle's slots)


def mood_opts_rule(s, ctx, proposals, notes) -> None:
    """The bridge's careful counting follows the switch."""
    have = _d(s.get("mood_stock")).get("careful")
    if isinstance(have, bool) and have != MK.on(ctx.cfg):
        proposals.append(Proposal("mood_opts", {"type": "mood_opts", "careful": MK.on(ctx.cfg)},
                                  "the bridge's careful counting for strange moods follows the setting moods_on", 5))


def glass_short(s, cfg) -> bool:
    """A glassmaker's mood would fail here: no sand on the map and fewer raw green glass than it may ask for (1 to 3)."""
    from planner_moods import mood_reserve_counts, no_sand
    have = mood_reserve_counts(s, cfg).get("green_glass")
    return no_sand(s) and isinstance(have, int) and have < 3


def glass_draft_rule(s, ctx, proposals, notes) -> None:
    """(0.117) The draft the fort wants anyway takes its glassmakers first (lua/ai-glass-draft.lua says why and who)."""
    if not (MK.on(ctx.cfg) and MK.opt(ctx.cfg, "moods_glass_draft_on")
            and glass_short(s, ctx.cfg)):          # (whose mood it would be the game says: a farmer's best craft may be glass)
        return
    for p in proposals:
        if p.action.get("type") in ("squad_fill", "squad_swap") and not p.action.get("keen_only"):
            p.action["glass_first"] = True
            p.reason += (" (whoever's strange mood would be a glassmaker's first: it wants raw glass, which this map has not; "
                         "the moods take no trained soldier)")


def record(action, reply, memory, now) -> None:
    """A felling asked for the kit is remembered (a mood's own: note_mood_help)."""
    if _d(action).get("type") == "mood_fell" and _d(action).get("unit_id") is None and _d(reply).get("ok") is True:
        MK.ext(memory).setdefault("fell", {})["kit"] = now


FEATURE = {
    "name": "moods",
    "config": dict(MK.CONFIG),
    "rules": [("needs", mood_first_rule), ("needs", mood_kit_logs_rule), ("needs", glass_draft_rule), ("late", mood_opts_rule)],
    "classes": {"mood_logs": "survival", "mood_opts": "survival", "mood_fell": "survival", "mood_rush": "survival",
                "mood_place_shop": "survival"},
    "sections": {"mood_stock": {}},
    "words": {"mood_fell": "fell the nearest trees for a log", "mood_rush": "a strange mood's jobs first",
              "mood_place_shop": "place a workshop for a strange mood", "mood_opts": "how moods' materials are counted"},
    "themes": {"mood_logs": "materials for a strange mood", "mood_opts": "materials for a strange mood"},
    "note_cycle": MK.note_cycle,
    "record": record,
}
