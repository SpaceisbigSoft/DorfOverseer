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
    """The bridge's careful counting, and what was bought counted as the fort's, follow their switches."""
    have = _d(s.get("mood_stock")).get("careful")
    if isinstance(have, bool) and have != MK.on(ctx.cfg):
        proposals.append(Proposal("mood_opts", {"type": "mood_opts", "careful": MK.on(ctx.cfg)},
                                  "the bridge's careful counting for strange moods follows the setting moods_on", 5))
        return
    have, want = _d(s.get("mood_stock")).get("imports"), bool(MK.opt(ctx.cfg, "moods_imports_on"))
    if isinstance(have, bool) and have != want:
        proposals.append(Proposal("mood_opts", {"type": "mood_opts", "imports": want},
                                  "whether bought cloth and leather count as the fort's follows the setting moods_imports_on", 5))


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


def glass_mine_rule(s, ctx, proposals, notes) -> None:
    """(0.118) A glassmaker given a pick: his mood is of his best craft, and a miner's asks for stone. One a week, while
    raw glass is short, a pick lies free and something is to be dug; never under the alarm."""
    g, lb = _d(_d(s.get("mood_stock")).get("glassers")), _d(s.get("labor"))
    # (0.119) free: those the game would give one to (a glassmaker in a squad is none); an older bridge tells n and digging only
    can = g["free"] if isinstance(g.get("free"), int) else (g.get("n") or 0) - (g.get("digging") or 0)
    n = [x if isinstance(x, int) else 0 for x in (can, 0, lb.get("picks"), lb.get("miners"), lb.get("dig"))]
    if not (MK.on(ctx.cfg) and MK.opt(ctx.cfg, "moods_glass_mine_on") and n[0] > n[1] and n[2] > n[3] and n[4] >= 20
            and s.get("civ_alert") is False and glass_short(s, ctx.cfg)):
        return
    if g.get("free") == 0:                             # (0.119) all of them soldiers, nobles or kept to a bench: the bridge has nobody to give the pick
        notes.append(f"{n[0] - n[1]} glassmaker(s) and no raw glass for the strange mood of one, and none of them is free to dig: that danger stands")
        return
    proposals.append(Proposal("moods_glass_mine", {"type": "glass_mine"},
                              f"{g['free'] if type(g.get('free')) is int else n[0] - n[1]} glassmaker(s) and no raw glass for the strange mood of one: a pick lies free, he digs "
                              "too (the mood is of the best craft, and a miner's asks for stone)", 6))


def record(action, reply, memory, now) -> None:
    """A felling asked for the kit is remembered (a mood's own: note_mood_help)."""
    if _d(action).get("type") == "mood_fell" and _d(action).get("unit_id") is None and _d(reply).get("ok") is True:
        MK.ext(memory).setdefault("fell", {})["kit"] = now


FEATURE = {
    "name": "moods",
    "config": dict(MK.CONFIG),
    "rules": [("needs", mood_first_rule), ("needs", mood_kit_logs_rule), ("needs", glass_draft_rule), ("late", mood_opts_rule), ("late", glass_mine_rule)],
    "classes": {"mood_logs": "survival", "mood_opts": "survival", "glass_mine": "survival", "moods_glass_mine": "survival", "mood_fell": "survival", "mood_rush": "survival",
                "mood_place_shop": "survival"},
    "sections": {"mood_stock": {}},
    "words": {"mood_fell": "fell the nearest trees for a log", "mood_rush": "a strange mood's jobs first",
              "mood_place_shop": "place a workshop for a strange mood", "mood_opts": "how moods' materials are counted",
              "glass_mine": "a glassmaker given a pick"},
    "themes": {"mood_logs": "materials for a strange mood", "mood_opts": "materials for a strange mood", "moods_glass_mine": "materials for a strange mood"},
    "note_cycle": MK.note_cycle,
    "record": record,
}
