"""(0.113) DFHack's own repairs (lua/ai-feat-repairs.lua): which run in this fort, and two of them at once when they matter.

DFHack's control panel runs thirteen repairs by itself in every fort: emptied buckets once a week, lost squads, seeds, rooms and
more once a day (registry.lua, 53.17-r1, all on by default). They touch nothing our rules hold: read one by one in
rep113/shorewell.md. Said once a season, with any that is off here.

  dry-buckets   a patient waits for water and buckets lie about with water left in them: DF uses such a bucket no more, and one
                hanging in a well clogs it. Emptied now, not at the end of the week; DF then looks anew at who needs help.
  stuck-squad   a squad of ours is lost on the world map (its army has no goal any more): brought home by the next one on its way
                home. With nobody out: said, so that the next mission is not taken for a whim.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY
from util import int_or_none as _int

CONFIG = {
    "repairs_on": True,
    "repairs_thirst": 25000,                    # a patient this thirsty waits (DF: thirsty)
    "repairs_buckets_days": 1,                  # emptied again so soon at most
    "repairs_squad_days": 1,
    "dfhack_repair_cooldown_ticks": 100,
}


def _sec(s: dict) -> dict:
    x = _d(s.get("repairs"))
    return {} if x.get("error") or "repairs" in _d(s.get("_errors")) else x


def waiting(s: dict, bar: int) -> int:
    """Patients thirsty past `bar`, conscious or not (two sections, one dwarf counted once)."""
    ids = {r.get("id") for r in _l(_d(s.get("thirst")).get("list")) if isinstance(r, dict) and (_int(r.get("timer")) or 0) >= bar
           and (r.get("patient") is True or r.get("reason") == "injured") and not r.get("drinking")}
    ids |= {r.get("id") for r in _l(_d(s.get("patient_water")).get("list")) if isinstance(r, dict) and (_int(r.get("thirst")) or 0) >= bar}
    return len(ids - {None})


def _rested(ctx, key: str, days) -> bool:
    at = _int(_d(ctx.memory.ext["repairs"].get("at")).get(key))
    return at is None or not 0 <= ctx.now - at < days * TICKS_PER_DAY


def repairs_rule(s, ctx, proposals, notes) -> None:
    x, cfg = _sec(s), {k: ctx.cfg.get(k, v) for k, v in CONFIG.items()}
    if not x:
        return
    w, n = _d(x.get("water")), waiting(s, cfg["repairs_thirst"])
    left = _int(w.get("left")) or 0
    if n and left and _rested(ctx, "dry-buckets", cfg["repairs_buckets_days"]):
        proposals.append(Proposal("dfhack_repair", {"type": "dfhack_repair", "fix": "dry-buckets"},
                                  f"{n} patient(s) wait for water and {left} bucket(s) nobody carries have water left in them ({_int(w.get('clogged')) or 0} "
                                  "of them in a well): DF uses such a bucket no more; emptied now by DFHack's fix/dry-buckets, not at the end of its week", 0))
    lost = [r for r in _l(x.get("lost")) if isinstance(r, dict)]
    if not lost:
        return
    who = ", ".join(str(r.get("name") or f"squad {r.get('id')}") for r in lost[:3])
    if x.get("home") == "returning":
        if _rested(ctx, "stuck-squad", cfg["repairs_squad_days"]) and not any(_d(p.action).get("type") == "dfhack_repair" for p in proposals):
            proposals.append(Proposal("dfhack_repair", {"type": "dfhack_repair", "fix": "stuck-squad"},
                                      f"{who} lost on the world map, and others are on their way home: brought along (DFHack's fix/stuck-squad)", 3))
    else:
        notes.append(f"{who} lost on the world map (the army has no goal any more): " + (
            "they come home with the squad or messenger that is out, once that turns home" if x.get("home") == "out" else
            "only another squad or the messenger, sent out and coming home, can bring them"))


def record(action, reply, memory, now) -> None:
    a = _d(action)
    if a.get("type") == "dfhack_repair" and not a.get("dry_run") and isinstance(getattr(memory, "ext", None), dict):
        memory.ext.setdefault("repairs", {}).setdefault("at", {})[str(a.get("fix"))] = now


def journal(s, memory) -> list:
    """Once a season, and when it changes: which run here, which are off."""
    x, d = _sec(s), _d(s.get("date"))
    if x.get("known") is not True or not isinstance(getattr(memory, "ext", None), dict):
        return []
    on, off = sorted(map(str, _l(x.get("on")))), sorted(map(str, _l(x.get("off"))))
    said = [d.get("year"), d.get("season"), off]
    e = memory.ext.setdefault("repairs", {})
    if e.get("said") == said:
        return []
    e["said"] = said
    return [{"kind": "dfhack_repairs", "on": on, "off": off, "custom": _int(x.get("custom")) or 0,
             "text": f"DFHack's own repairs: {len(on)} run here ({', '.join(on) or 'none'})"
                     + (f"; off though DFHack starts them by default: {', '.join(off)}" if off else "")}]


FEATURE = {
    "name": "repairs",
    "config": CONFIG,
    "rules": [("safety", repairs_rule)],
    "record": record,
    "journal": journal,
    "classes": {"dfhack_repair": "survival"},
    "sections": {"repairs": {}},
    "words": {"dfhack_repair": "run one of DFHack's own repairs now"},
}
