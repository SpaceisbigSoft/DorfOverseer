"""(0.111, package 8.1) The works bench: a water or magma work on a copy of a save, from its plan to its end, and a
leak forced while its gate stands open (the game's side: lua/ai-scenario-works.lua). Merged into scenario_defs.

    works_irrigation       a pond in the rock beside the fort: a muddied farm room, done, its gate seen shut
    works_irrigation_leak  the same, a wall opened beside its gate as the gate first opens: shut, nobody in the water
    works_step             a pond three levels high: watered round a corner (works_step_on, off until this has passed)
    works_moat             a pool outside the gate: the moat filled, its gate tried, then its wall opened into a cellar
    works_magma            magma beside a room under the fort: the forge over it, then its wall opened
    works_forge            a magma pool three levels high: the forge hall (magma_forge_on), its gate proven, done and shut
    works_forge_leak       the same, the channel's wall opened as the gate opens after the breach

The pool, the parts and the digging are the bench's (the digging has been seen in games); the plan, every step, the
levers, the watcher and the building are the fort's own. `all` leaves them out: they need a grown fort with spare rock.
Until works_irrigation_leak and works_moat have passed in a game, nothing new that opens water is switched on.
"""

from __future__ import annotations

from util import as_dict as _d, as_list as _l, is_int

DAY = 1200
SHUT_TICKS = 400          # a gate takes about 100 ticks, the watcher looks every 10 to 100


def _entry(about, days, args, config=None, **rule):
    return {"about": about, "stage": ("works", args), "when": {"day": 1}, "days": days, "ask": {"works": True},
            **({"config": config} if config else {}), "rule": {"kind": "works", "deaths_max": 0, "shut_ticks": SHUT_TICKS, **rule}}


SCENARIOS: dict[str, dict] = {
    "works_irrigation": _entry(
        "a farm room in stone beside a pond: muddied, dried and planted within 60 days, its gate shut, nobody in its water",
        60, {"kind": "irrigation"}, done=True),
    "works_irrigation_leak": _entry(
        "the farm room's wall opened beside its gate as the gate opens: the gate shut within 400 ticks, nobody in the water",
        40, {"kind": "irrigation", "leak": "filling"}, leak=True),
    "works_step": _entry(
        "a pond three levels high: the farm room watered round a corner, done within 60 days, its hall dry",
        60, {"kind": "irrigation", "high": 3, "pressure_step": True}, {"works_step_on": True}, done=True),
    "works_moat": _entry(
        "a moat before the gate: filled and its gate tried, then opened into a cellar: shut within 400 ticks, nobody in the water",
        40, {"kind": "moat", "leak": "after"}, done=True, leak=True),
    "works_magma": _entry(
        "a forge over magma: done, then its pit's wall opened: the gate shut within 400 ticks, nobody in the magma",
        60, {"kind": "magma", "leak": "after"}, done=True, leak=True),
    "works_forge": _entry(
        "a forge hall fed from a magma pool: gate proven, breached, the forge built within 60 days, its gate shut, nobody in the magma",
        60, {"kind": "magma", "forge": {"shops": ["MagmaForge"], "place": "source"}}, {"magma_forge_on": True}, done=True),
    "works_forge_leak": _entry(
        "the hall's channel opened beside its gate after the breach: the gate shut within 400 ticks, nobody in the magma",
        40, {"kind": "magma", "forge": {"shops": ["MagmaForge"], "place": "source"}, "leak": "filling"}, {"magma_forge_on": True}, leak=True),
}
GROUP = tuple(SCENARIOS)


def grouped(name: str) -> bool:
    return name in SCENARIOS


def judged(tr, rule, final):
    w = _d(tr.last.get("works_told"))
    if not w:
        return ("void", ["the work could not be read"]) if final or tr.day() > 2 else None
    if w.get("broken"):
        return "void", [f"the look at the work in the game broke: {w.get('error') or 'it stood still'}"]
    stage, stages, lk = w.get("stage"), _d(w.get("stages")), _d(w.get("leak"))
    if (w.get("hurt") or 0) > 0:
        return "fail", [f"{w['hurt']} time(s) somebody stood in the work's {'magma' if w.get('kind') == 'magma' else 'deep water'}"]
    wet, shut = lk.get("wet_at"), lk.get("shut_at")
    done = is_int(stages.get("done"))
    said = f"done on day {tr.day(stages['done'])}" if done else f"at '{stage}'"
    if is_int(wet):
        after = (shut if is_int(shut) else tr.now) - wet
        if after > rule["shut_ticks"]:
            return "fail", [f"the gate {'was shut only' if is_int(shut) else 'still stood open'} {after} ticks after the leak was wet ({rule['shut_ticks']} allowed)"]
        if not is_int(shut):
            return ("void", ["the leak came with the last look"]) if final else None
        if rule.get("done") and not done:
            return "fail", [f"it leaked before it was done ({said})"]
        return "pass", [f"{said}; the gate seen shut {after} ticks after the leak was wet, {lk.get('tiles')} tile(s) wet beside it, nobody in it"]
    if rule.get("done") and not done and stage in ("held", "retired"):
        return "fail", [f"given up: {w.get('why') or 'no reason read'}"]
    if rule.get("leak"):
        if w.get("no_leak"):
            return "void", [f"no leak could be made: {w['no_leak']}"]
        if not rule.get("done") and (done or stage in ("drying", "finishing", "held", "retired")) and not lk:
            return "void", [f"the gate was shut again before a leak could be made ({said})"]
        # (a leak made and never wet, the gate shut meanwhile, is the watcher's first wet tile: no test of a leak)
        if lk and w.get("gate") == "closed" and is_int(lk.get("at")) and tr.now - lk["at"] > DAY:
            return "void", [f"the opened wall never got wet: the gate was shut first ({said})"]
    elif done:
        if w.get("gate") != "closed":
            return ("fail", ["done, but its gate stands open"]) if final or tr.now - stages["done"] > DAY else None
        return "pass", [f"{said}, its gate shut, nobody in its water"]
    if not final:
        return None
    return "fail", [f"after {tr.day():.0f} days the work stands {said}" + (f": {w['why']}" if w.get("why") else "")]


KINDS = {"works": judged}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    """The facts' `works_told` at tick t of a run staged at `zero`."""
    if zero is None:
        return None
    rule, day = SCENARIOS[name]["rule"], (t - zero) / DAY
    order = {"planned": 0, "digging": 1, "building": 2, "linking": 4, "filling": 6, "done": 20}
    stages = {s: zero + d * DAY for s, d in order.items() if day >= d}
    out = {"kind": SCENARIOS[name]["stage"][1]["kind"], "stage": list(stages)[-1], "stages": stages, "gate": "closed", "hurt": 0}
    if play == "void":
        return {**out, "broken": True, "error": "made up"}
    if rule.get("leak"):
        at = zero + (21 if rule.get("done") else 7) * DAY
        if t >= at:
            shut = at + 200 if play == "pass" else None
            out["leak"] = {"at": at, "wet_at": at + 50, "shut_at": shut if shut and t >= shut else None, "tiles": 2}
            out["gate"] = "closed" if out["leak"]["shut_at"] else "open"
            if not rule.get("done"):
                out.update(stage="held", why="liquid got out", stages={k: v for k, v in stages.items() if k != "done"})
    elif play == "fail" and day >= 6:
        out.update(stage="held", why="no water reached the farm room", stages={k: v for k, v in stages.items() if k != "done"})
    return out
