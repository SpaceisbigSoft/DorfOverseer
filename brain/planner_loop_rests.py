"""(0.111) The same thing asked again while nothing came of it: a rest that doubles, and wakes when the facts change.

The bridge's "ok" is no effect. LOOPS names, action by action, the facts that must move for one more ask to be worth it,
and the first and the longest rest in game days. An ask answered "ok" while its facts stand as they stood at the ask
before is one in vain; from the FREE-th on the step rests (first, twice that, ... longest) after its last ask. One fact
changed (a tree down, a drink more, a squad's bolts) and it is free again at once, its count at nothing.

The effect ledger rests what the ledger can judge after its days; this holds what lies between: rules whose effect no
report names, and asks that come every few days while each check still waits. Not here on purpose: seal_keep (it renews
the seal's plan, which is stale after three days), what the alarm, gates and the fight need, a mood that waits now.
Defence rests in peace only, and nothing rests in a crisis of food or drink. Switch: idle_loops_on."""

from __future__ import annotations

import json

from digest import _d, _l
from util import is_num

DAY = 1200
FREE = 3                 # so many asks in vain before the first rest
KEEP = 24
FORGET_DAYS = 336


def _n(v) -> int:
    return int(v) if is_num(v) else 0


def _stocks(s, *keys) -> list:
    st = _d(s.get("stocks"))
    return [_n(st.get(k)) for k in keys]


def _logs(s, a):
    # (logs come and go with every bed: a tree down is the fact, and how short the store is, by tens)
    return [_n(_d(s.get("wood")).get("trees_removed")), _stocks(s, "wood")[0] // 25]


def _hides(s, a):
    h = _d(s.get("herd"))
    return [_stocks(s, "leather")[0], _n(h.get("tame")), sum(_n(_d(k).get("marked")) for k in _l(h.get("kinds"))), _n(_d(s.get("supplies")).get("hides"))]


def _chairs(s, a):
    desk = _l(_d(s.get("order_desk")).get("offices"))
    return [_n(_d(_d(s.get("buildings")).get("other")).get("Chair")), _n(_d(s.get("supplies")).get("chairs")), len(desk)]


def _melt(s, a):
    g = _d(_d(s.get("military")).get("gear"))
    return [sum(_n(v) for v in _d(g.get("bars")).values()) // 3, _n(_d(s.get("disposal")).get("marked_melt"))]


def _bolts(s, a):
    m = _d(s.get("military"))
    return [_n(_d(m.get("gear")).get("bolts_free")) // 25,
            sum(_n(_d(_d(q).get("ammo")).get("units")) for q in _l(m.get("squads"))) // 25]


def _dump(s, a):
    v = _d(s.get("disposal"))
    return [_n(v.get("marked_dump")) // 5, _n(v.get("dumped_items")) // 5] + (
        [sum(_n(_d(z).get("near_unmarked")) for z in _l(v.get("dump_zones"))) // 5] if a.get("near") else [])


def _drinks(s, a):
    """The kinds there are, and by tens how much of the store is the commonest."""
    by = [_n(v) for v in _d(_d(s.get("supplies")).get("drink_by_kind")).values() if _n(v) >= 10]
    return [len(by), 10 * max(by) // max(1, sum(by)) if by else 0]


def _crew(s, a):
    v = _d(s.get("show_halls"))
    return [a.get("want"), len(_l(v.get("crew"))), a.get("zone_id")]     # (0.118: another hall in hand: asked at once)


# action: (the first rest, the longest, the facts, asks in vain that are free). Whose rule: only for the words
LOOPS = {
    "fell_near": (7, 28, _logs, FREE),
    "mood_fell": (7, 28, _logs, FREE),
    "slaughter_one": (7, 28, _hides, FREE),
    "bootstrap_chair": (7, 56, _chairs, FREE),
    "melt_spare": (14, 56, _melt, FREE),
    "assign_bolts": (4, 7, _bolts, FREE),
    "mark_dump": (7, 28, _dump, FREE),
    "farms_brew_kinds": (7, 28, _drinks, FREE),
    "hall_crew": (5, 5, _crew, 1),               # it binds for a week: a full crew is asked again on the fifth day, not the third
}


# what each reads: a report without one of these tells nothing
READS = {"fell_near": ("wood", "stocks"), "mood_fell": ("wood", "stocks"), "slaughter_one": ("herd", "stocks", "supplies"),
         "bootstrap_chair": ("buildings", "supplies", "order_desk"), "melt_spare": ("military", "disposal"), "assign_bolts": ("military",),
         "mark_dump": ("disposal",), "farms_brew_kinds": ("supplies",), "hall_crew": ("show_halls",)}


def facts_of(s: dict, a: dict) -> list | None:
    """The facts, or None when a section they come from is missing or failed: no change, and nothing to count by."""
    bad = _d(s.get("_errors"))
    if any(k in bad or not s.get(k) for k in READS[a["type"]]):
        return None
    return LOOPS[a["type"]][2](s, a)


def key_of(a: dict) -> str | None:
    t = a.get("type")
    if t not in LOOPS or a.get("dry_run") or a.get("unit_id") is not None or a.get("mood") or a.get("urgent"):
        return None                                  # (somebody waits for it now)
    if t == "hall_crew" and not a.get("want"):
        return None
    if t == "mark_dump":
        return f"{t}:" + ("near" if a.get("near") else ",".join(sorted(map(str, _l(a.get("reasons"))))) or "all")
    return f"{t}:all" if t == "farms_brew_kinds" and a.get("all") else t         # (all the brews: another ask than some)


def _same(a, b) -> bool:
    return json.dumps(a) == json.dumps(b)


def rest_days(rec: dict, t: str) -> int:
    first, most, _, free = LOOPS[t]
    n = _n(rec.get("n")) - free
    return 0 if n < 0 else min(most, first * 2 ** min(n, 10))


def hold_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The filter: what rests is taken out; what goes has its facts put down for the answer."""
    if not ctx.cfg.get("idle_loops_on", True) or ctx.memory is None or not isinstance(ctx.now, int) or _d(getattr(ctx.memory, "crisis", None)).get("why"):
        return
    from planner_refusal_streak import danger
    b = ctx.memory.ext.setdefault("idle", {}).setdefault("loops", {})
    keep, now = [], ctx.now
    for p in proposals:
        a = _d(p.action)
        k = key_of(a)
        if k is None:
            keep.append(p)
            continue
        t = a["type"]
        facts, rec = facts_of(s, a), _d(b.get(k))
        if rec and not 0 <= now - _n(rec.get("at")) <= FORGET_DAYS * DAY:
            rec = {}                                 # (an older save, or long ago)
        if facts is not None and rec and rec.get("at") and not _same(rec.get("f"), facts):
            rec = {"at": rec["at"], "n": 0, "f": facts}
        days = rest_days(rec, t)
        if days and now - rec["at"] < days * DAY - DAY // 2 and not (t == "assign_bolts" and danger(ctx.memory, s, ctx.cfg)):
            if not rec.get("said") and t != "hall_crew":
                notes.append(f"{p.rule}: held: {t.replace('_', ' ')} asked {rec['n']} times and nothing came of it: rests {days} "
                             "day(s), sooner if the fort changes")
                rec["said"] = True
            b[k] = rec
            continue
        if facts is not None:
            b[k] = {**rec, "ask": facts}
        else:
            _d(b.get(k)).pop("ask", None)
        keep.append(p)
    proposals[:] = keep


def record(action: dict, reply: dict, memory, now) -> None:
    """Answered "ok": one more ask with these facts. A refusal has back-offs of its own."""
    k = key_of(_d(action))
    b = _d(_d(_d(getattr(memory, "ext", None)).get("idle")).get("loops"))
    rec = b.get(k) if k else None
    if not isinstance(rec, dict) or "ask" not in rec or not isinstance(now, int):
        return
    facts = rec.pop("ask")
    if _d(reply).get("ok") is not True:
        return
    again = rec.get("at") is not None and _same(rec.get("f"), facts)
    b[k] = {"at": now, "f": facts, "n": _n(rec.get("n")) + 1 if again else 1}
    for old in sorted(b, key=lambda q: _n(_d(b[q]).get("at")))[:-KEEP]:
        b.pop(old, None)
