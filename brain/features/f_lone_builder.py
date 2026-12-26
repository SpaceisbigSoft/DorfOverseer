"""(0.113) One builder called to a building nobody comes to build (lua/ai-feat-lone_builder.lua). OFF as shipped, on trial.

Fort B's shore well: 97 days with its parts there and asked first ten times, nobody came. Players' cure (DF bug 12966): a small
burrow round the site with one dwarf in it. For what a fort lives by only: a well, a lever, a gate's piece, the depot, a
workshop. The bridge judges who and when (nobody while the alarm is on, a danger is in sight or a gate is shut) and lets him
out by itself, within two days at the longest. Never where builders were turned back by dangerous ground, nor a site the
near-gates burrow keeps the civilians from: more of the same would not help there.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY
from util import int_or_none as _int

CONFIG = {
    "lone_builder_on": False,            # no game has shown it: it takes a dwarf's freedom for up to two days
    "lone_builder_days": 21,             # its parts there and nobody building so long
    "lone_builder_tries": 3,             # calls for one building...
    "lone_builder_again_days": 3,        # ...so far apart...
    "lone_builder_rest_days": 28,        # ...then left alone so long
    "lone_builder_cooldown_ticks": 600,
}
KINDS = ("Well", "Lever", "Bridge", "Floodgate", "Hatch", "Door", "TradeDepot", "Furnace", "Workshop")      # the most needed first
OWN = ("Bridge", "Floodgate", "Hatch", "Door")      # only as the AI's own gate pieces and doors


def _sec(s: dict) -> dict:
    x = _d(s.get("lone_builder"))
    return {} if x.get("error") or "lone_builder" in _d(s.get("_errors")) else x


def wanted(s: dict, days: int) -> list:
    """The buildings one dwarf should be called to, the most needed first."""
    from planner_built import _read, blocker
    if not _read(s, "built_watch"):
        return []
    out = []
    for r in _l(s["built_watch"].get("list")):
        if not isinstance(r, dict) or _int(r.get("id")) is None or (_int(r.get("days")) or 0) < days:
            continue
        kind = r.get("trap") if r.get("kind") == "Trap" else r.get("kind")
        if kind not in KINDS or kind in OWN and r.get("own") is not True or blocker(r)[0] != "idle":
            continue
        if r.get("planned") or r.get("suspended") or r.get("nojob") or r.get("kept") or r.get("reach") is not True:
            continue
        if (_int(r.get("back")) or 0) >= 2 and "dangerous" in str(r.get("back_why")):
            continue
        out.append({**r, "kind": kind})
    return sorted(out, key=lambda r: (KINDS.index(r["kind"]), -r["days"], r["id"]))


def lone_builder_rule(s, ctx, proposals, notes) -> None:
    x, cfg = _sec(s), {k: ctx.cfg.get(k, v) for k, v in CONFIG.items()}
    if not x:
        return
    now = _d(x.get("now"))
    if now:
        notes.append(f"{now.get('name') or 'one dwarf'} is called to build the {now.get('kind')} nobody came to, and nothing else, for two days at most")
        return
    leash = _d(_d(s.get("arrivals")).get("leash"))
    if s.get("civ_alert") or _d(s.get("near_gates")).get("on") is True and (leash.get("on") is not True or leash.get("soldiers")):      # (as the bridge's peril())
        return
    e = _d(_d(ctx.memory.ext).get("lone_builder"))
    tried, no = _d(e.get("tried")), _d(e.get("no"))
    for r in wanted(s, cfg["lone_builder_days"]):
        n, at = (_l(tried.get(str(r["id"]))) + [0, None])[:2]
        rest = cfg["lone_builder_rest_days"] if n and n % cfg["lone_builder_tries"] == 0 else cfg["lone_builder_again_days"]
        if n and isinstance(at, int) and 0 <= ctx.now - at < rest * TICKS_PER_DAY:
            continue
        at = no.get(str(r["id"]))
        if isinstance(at, int) and 0 <= ctx.now - at < cfg["lone_builder_again_days"] * TICKS_PER_DAY:       # (refused for itself: the next one's turn)
            continue
        proposals.append(Proposal("lone_builder", {"type": "lone_builder", "id": r["id"]},
                                  f"the {r['kind']} at x{r.get('x')} y{r.get('y')} elevation {r.get('e')} has had its parts for {r['days']} days and nobody "
                                  "comes: one free dwarf in a small burrow of the site and its parts, let out when it stands, at any alarm, "
                                  "or after two days", 5))
        return


def record(action, reply, memory, now) -> None:
    a = _d(action)
    if a.get("type") != "lone_builder" or a.get("dry_run") or a.get("stop") or not isinstance(getattr(memory, "ext", None), dict):
        return
    if _d(reply).get("ok") is not True:          # (nobody was called: not one of its tries; the cooldown keeps it from every cycle)
        if a.get("id") is not None and _d(reply).get("building") == a.get("id"):      # (it was this building, not the hour)
            e = memory.ext.setdefault("lone_builder", {})
            e["no"] = dict(list({**{k: v for k, v in _d(e.get("no")).items() if k != str(a["id"])}, str(a["id"]): now}.items())[-30:])
        return
    e = memory.ext.setdefault("lone_builder", {})
    t, k = _d(e.get("tried")), str(a.get("id"))
    n = _int((_l(t.get(k)) + [0])[0]) or 0
    t.pop(k, None)
    e["tried"] = dict(list({**t, k: [n + 1, now]}.items())[-30:])


def journal(s, memory) -> list:
    last = _d(_sec(s).get("last"))
    if not last or not isinstance(getattr(memory, "ext", None), dict):
        return []
    e = memory.ext.setdefault("lone_builder", {})
    if e.get("last") == last.get("tick"):
        return []
    e["last"] = last.get("tick")
    return [{"kind": "lone_builder", "building": last.get("building"), "built": last.get("built") is True, "why": last.get("why"), "ticks": last.get("ticks"),
             "text": f"the dwarf called to the {last.get('kind')} was let out after {last.get('ticks')} ticks: {last.get('why')}"}]


def off(s, ctx, proposals, notes) -> None:
    if _d(_sec(s).get("now")):
        proposals.append(Proposal("lone_builder", {"type": "lone_builder", "stop": True}, "lone_builder_on is off: the dwarf called to a building is let out", 2))


FEATURE = {
    "name": "lone_builder",
    "config": CONFIG,
    "rules": [("late", lone_builder_rule)],
    "off": off,
    "record": record,
    "journal": journal,
    "classes": {"lone_builder": "expansion"},
    "sections": {"lone_builder": {}},
    "words": {"lone_builder": "one dwarf called to a building nobody builds"},
    "themes": {"lone_builder": "finish what was ordered"},
}
