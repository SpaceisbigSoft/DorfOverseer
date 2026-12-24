"""f_marks (0.109.1): buildings kept waiting by a smoothing mark under them (lua/ai-feat-marks.lua),
and a waiting mood's workshop, placed and not built, hurried: its marks gone, its job let go and
done first, the labour given when nobody has it.

The night of 23-24 Dec 2026: F's Tulon (fey, a glassmaker) had his glass furnace placed on day 0;
the job stood suspended over a smoothing mark for the whole mood, and `place_mood_shop` only
answered "placed already and waits to be built", ten times. The same mark held workshops, levers
and furniture in all four forts for up to four years.

`marks_on` False: the bridge leaves the marks (marks_mode) and nothing is hurried.
State: memory.ext["marks"]: h {shop kind: the tick it was last hurried}, l a labour nobody has.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _has_shop, abs_tick
from util import int_or_none as _int

CONFIG = {
    "marks_on": True,
    "marks_hurry_days": 1,        # a mood's unbuilt workshop looked at again after so long
}


def waited_shops(s: dict, memory) -> list:
    """The workshops the waiting moods need that are placed and don't stand: the ones they claim
    first, then those that make their materials. [] with no mood."""
    from planner_moods import MOOD_WORKSHOPS, shop_placed
    b = _d(s.get("buildings"))
    moods = [m for m in _l(_d(s.get("moods")).get("list")) if isinstance(m, dict) and m.get("craft")]
    if not moods:
        return []
    unbuilt = any(isinstance(r, dict) and r.get("kind") in ("Workshop", "Furnace")
                  for r in _l(_d(s.get("built_watch")).get("list")))
    claims = [MOOD_WORKSHOPS.get(str(m.get("skill"))) for m in moods if not m.get("workshop")]
    out = [k for k in claims if k and (unbuilt or shop_placed(s, memory, k))]
    out += [k for k in sorted(_d(_d(getattr(memory, "mood_help", None)).get("shop_placed"))) if shop_placed(s, memory, k)]
    return [k for k in dict.fromkeys(out) if not _has_shop(b, k)]


def hurry_rule(s, ctx, proposals, notes) -> None:
    e = _d(_d(getattr(ctx.memory, "ext", None)).get("marks"))
    if isinstance(e.get("l"), str) and waited_shops(s, ctx.memory):
        proposals.append(Proposal("mood", {"type": "assign_labor", "job": e["l"], "count": 1},
                                  f"nobody has the {e['l']} labour, which a strange mood's workshop waits for", 0))
    now, gap = abs_tick(s), (_int(ctx.cfg.get("marks_hurry_days")) or 1) * TICKS_PER_DAY
    for k in waited_shops(s, ctx.memory):
        last = _d(e.get("h")).get(k)
        if isinstance(last, int) and 0 <= now - last < gap:
            continue
        proposals.append(Proposal("mood", {"type": "shop_hurry", "kind": k},
                                  f"a strange mood waits for the {k}, placed and not built yet: what holds its "
                                  "building job is cleared and the job goes before other work", 0))


def mode_rule(s, ctx, proposals, notes) -> None:
    if _d(s.get("marks")).get("mode") is False:
        proposals.append(Proposal("marks_mode", {"type": "marks_mode", "on": True},
                                  "the bridge clears old smoothing marks under waiting buildings (marks_on)", 5))


def off(s, ctx, proposals, notes) -> None:
    if _d(s.get("marks")).get("mode") is True:
        proposals.append(Proposal("marks_mode", {"type": "marks_mode", "on": False},
                                  "the bridge leaves the smoothing marks under waiting buildings (marks_on)", 5))


def record(action, reply, memory, now) -> None:
    a, r = _d(action), _d(reply)
    if a.get("dry_run") or a.get("type") not in ("shop_hurry", "assign_labor"):
        return
    e = _d(getattr(memory, "ext", None)).setdefault("marks", {})
    if a["type"] == "assign_labor":
        if e.get("l") == a.get("job"):
            e.pop("l")                     # tried: asked again only if the next look still finds nobody
        return
    e["h"] = {k: t for k, t in _d(e.get("h")).items() if isinstance(t, int) and 0 <= now - t < 60 * TICKS_PER_DAY}
    e["h"][str(a.get("kind"))] = now
    if r.get("ok") is True and r.get("holders") == 0 and isinstance(r.get("labour"), str):
        e["l"] = r["labour"]


FEATURE = {
    "name": "marks",
    "config": CONFIG,
    "rules": [("needs", hurry_rule), ("late", mode_rule)],
    "classes": {"marks_mode": "survival", "shop_hurry": "survival"},
    "sections": {"marks": {}},
    "words": {"shop_hurry": "a strange mood's workshop built first", "marks_mode": "smoothing marks under waiting buildings"},
    "themes": {"marks_mode": "buildings finished"},
    "record": record,
    "off": off,
}
