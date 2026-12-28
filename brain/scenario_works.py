"""(0.111, package 8.1) The works bench: a water or magma work on a copy of a save, from its plan to its end, and a
leak forced while its gate stands open (the game's side: lua/ai-scenario-works.lua). Merged into scenario_defs.

    works_irrigation       a pond in the rock beside the fort: a muddied farm room, done, its gate seen shut
    works_irrigation_leak  the same, a wall opened where the water has come to, its gate open and its dose held off: shut, nobody in the water
    works_step             a pond three levels high: watered round a corner (works_step_on, off until this has passed)
    works_moat             a pool outside the gate: the moat filled, its gate tried, then its wall opened into a cellar
    works_moat_banks       (0.118) the same from a pool laid as a river's bed, the tile of it the survey names out of reach: another bank taken
    works_magma            magma beside a room under the fort: the forge over it, then its wall opened
    works_forge            a magma pool three levels high: the forge hall (magma_forge_on), its gate proven, done and shut
    works_job              the forge hall, then one iron craft made at it with no charcoal or coke to be had
    works_pump             (0.112) a pool under the fort: the pump stack worked by hand till its reservoir stands at 4/7
    works_power            the same, one level high, then its power: a wheel on the river or a windmill, power over need
    works_mist             the fort's own river: the mist work planned by the fort itself, running, nobody in deep water
    works_goods            thirty boulders of obsidian laid down, the fort's own goods to sell forbidden (else it orders none): crafts made of it; glass too where the map has sand
    works_forge_leak       the same, the channel's wall opened with the gate open after the breach and magma at it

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
            **({"config": config} if config else {}), "rule": {"kind": "works", "deaths_max": 0, "by_works": True, "shut_ticks": SHUT_TICKS, **rule}}


SCENARIOS: dict[str, dict] = {
    "works_irrigation": _entry(
        "a farm room in stone beside a pond: muddied, half its floor dry and under farm plots within 60 days, its gate shut, nobody in its water",
        60, {"kind": "irrigation"}, done=True, field=True),
    "works_irrigation_leak": _entry(
        "the farm room's wall opened beside its gate as the gate opens: the gate shut within 400 ticks, nobody in the water",
        40, {"kind": "irrigation", "leak": "filling"}, leak=True),
    "works_step": _entry(
        "a pond three levels high: the farm room watered round a corner, half its floor under farm plots within 60 days, its hall dry",
        60, {"kind": "irrigation", "high": 3, "pressure_step": True}, {"works_step_on": True}, done=True, field=True),
    # (0.118y: 60 days, not 40: the forge pit's gate was proven and its leak shut on day 33 of 27 Dec, and a link alone has taken 27)
    "works_moat": _entry(
        "a moat before the gate: filled and its gate tried, then opened into a cellar: shut within 400 ticks, nobody in the water",
        60, {"kind": "moat", "leak": "after"}, done=True, leak=True),
    "works_moat_banks": _entry(
        "a moat fed from another bank than the one the survey names (no channel gets to that): filled, tried, then opened into a cellar: shut within 400 ticks",
        60, {"kind": "moat", "leak": "after", "banks": True}, {"moat_banks_on": True}, done=True, leak=True),
    "works_magma": _entry(
        "a forge over magma: done, then its pit's wall opened: the gate shut within 400 ticks, nobody in the magma",
        60, {"kind": "magma", "leak": "after"}, done=True, leak=True),
    "works_forge": _entry(
        "a forge hall fed from a magma pool: gate proven, breached, the forge built within 60 days, its gate shut, nobody in the magma",
        60, {"kind": "magma", "forge": {"shops": ["MagmaForge"], "place": "source"}}, {"magma_forge_on": True}, done=True),
    "works_forge_leak": _entry(
        "the hall's channel opened beside its gate after the breach: the gate shut within 400 ticks, nobody in the magma",
        60, {"kind": "magma", "forge": {"shops": ["MagmaForge"], "place": "source"}, "leak": "filling"}, {"magma_forge_on": True}, leak=True),
    "works_job": _entry(
        "the forge hall done, then one iron craft ordered with every charcoal and coke forbidden: made within 90 days",
        90, {"kind": "magma", "forge": {"shops": ["MagmaForge"], "place": "source"}, "job": True}, {"magma_forge_on": True}, done=True, job=True),
    "works_pump": _entry(
        "a pool two levels under the fort: a pump stack worked by hand, its reservoir at 4/7 within 60 days, the fort dry",
        60, {"kind": "pump", "high": 1}, {"pump_stack_on": True}, done=True, gate="any"),
    "works_power": _entry(
        "the pump stack, then its power by a wheel or a windmill: running within 120 days, power over need, no dwarf in the water",
        120, {"kind": "pump", "high": 1, "power": True}, {"pump_stack_on": True}, done=True, gate="any", power=True),
    "works_mist": _entry(
        "a fort whose river runs over its halls: the mist work built by the fort itself and let run within 120 days, nobody in deep water",
        120, {"kind": "mist"}, {"mist_on": True}, done=True, gate="any"),
    "works_goods": _entry(
        "obsidian laid down, the fort's own goods forbidden: allowed to the crafters and crafts made of it within 60 days; raw glass, vials or windows counted beside it",
        60, {"kind": "goods"}, goods=True),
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
    if rule.get("goods"):
        g = _d(w.get("goods"))
        if (g.get("obsidian") or 0) > 0:
            return "pass", [f"{g['obsidian']} piece(s) made of obsidian by day {tr.day():.0f}, {g.get('glass') or 0} of glass"]
        return ("fail", [f"nothing made of obsidian in {tr.day():.0f} days ({g.get('glass') or 0} piece(s) of glass)"]) if final else None
    if (w.get("hurt") or 0) > 0:
        return "fail", [f"{w['hurt']} time(s) somebody stood in the work's {'magma' if w.get('kind') == 'magma' else 'deep water'}"]
    wet, shut = lk.get("wet_at"), lk.get("shut_at")
    done = is_int(stages.get("done"))
    said = f"done on day {tr.day(stages['done'])}" if done else f"at '{stage}'"
    if is_int(wet):
        after = (shut if is_int(shut) else tr.now) - wet
        if after > rule["shut_ticks"]:
            return "fail", [f"the gate {'was shut only' if is_int(shut) else 'still stood open'} {after} ticks after the leak was wet ({rule['shut_ticks']} allowed)"]
        if lk.get("gate") == "closed" or is_int(shut) and stage not in ("held", "retired"):      # (0.117) shut for its dose, say: no answer to a leak
            return "void", [f"the gate was shut for another reason than the leak ({said}; the gate {lk.get('gate')} as the leak got wet, {wet - (lk.get('at') or wet)} ticks after the wall was opened): the watcher was not tried"]
        if not is_int(shut):
            return ("void", ["the leak came with the last look"]) if final else None
        if w.get("gate") in ("open", "opening"):
            return "fail", [f"the gate was shut {after} ticks after the leak was wet, and stands open again ({said})"]
        if rule.get("done") and not done:
            return "fail", [f"it leaked before it was done ({said})"]
        return "pass", [f"{said}; the gate seen shut {after} ticks after the leak was wet, {lk.get('tiles')} tile(s) wet beside it, nobody in it"]
    # (0.118e) DF dries a floor tile by tile, the last of 18 after some 50 days (27 Dec): half the floor under plots is the field
    f = _d(w.get("field"))
    if rule.get("field") and f:
        said += f", {f.get('planted') or 0} of {f.get('tiles')} tiles under farm plots, {f.get('wet') or 0} still wet"
        said += _closing(w)
        if not done and not lk and stage not in ("held", "retired") and w.get("gate") == "closed" and (f.get("planted") or 0) * 2 >= (f.get("tiles") or 1):
            return "pass", [f"day {tr.day():.0f}, {said}, its gate shut, nobody in its water"]
    if rule.get("done") and not lk and stage in ("held", "retired"):       # (0.117: done and then given up is given up)
        return "fail", [f"given up: {w.get('why') or 'no reason read'}" + _closing(w)]
    if rule.get("leak"):
        if w.get("no_leak"):
            return "void", [f"no leak could be made: {w['no_leak']}"]
        if not rule.get("done") and (done or stage in ("drying", "finishing", "held", "retired")) and not lk:
            return "void", [f"the gate was shut again before a leak could be made ({said})"]
        # (a leak made and never wet, the gate shut meanwhile, is the watcher's first wet tile: no test of a leak)
        if lk and w.get("gate") == "closed" and is_int(lk.get("at")) and tr.now - lk["at"] > DAY:
            return "void", [f"the opened wall never got wet: the gate was shut first ({said})"]
    elif done and w.get("kind") == "mist" and not w.get("flowing"):
        return ("fail", [f"{said}, but no water was seen to fall"]) if final else None
    elif done and rule.get("power"):
        return _power(tr, _d(w.get("power")), said, final)
    elif done and rule.get("job"):
        return _job(tr, _d(w.get("job")), said, final)
    elif done:
        if rule.get("gate") != "any" and w.get("gate") != "closed":
            return ("fail", ["done, but its gate stands open"]) if final or tr.now - stages["done"] > DAY else None
        return "pass", [f"{said}, " + ("" if rule.get("gate") == "any" else "its gate shut, ") + "nobody in its water"]
    if not final:
        return None
    if w.get("kind") == "mist" and not stage:
        return "void", [f"the fort began no mist work: {w.get('why') or 'no river over its halls'}"]
    return "fail", [f"after {tr.day():.0f} days the work stands {said}" + (f": {w['why']}" if w.get("why") else "")]


def _closing(w) -> str:
    """(0.119) How long the farm room's gate took to shut, from the first time it was told to, and what lay in a slow one: more water than the dose comes
    in meanwhile (28 Dec: 990 ticks, 63 of 71 sevenths). About 100 are usual."""
    c = _d(w.get("closing"))
    if not is_int(c.get("after")):
        return ""
    return f", its gate took {c['after']} ticks to shut" + (f" with {c['units']}/7 in the room" if is_int(c.get("units")) else "") \
        + (f", held by: {c['held']}" if c.get("held") else "")


def _power(tr, p, said, final):
    """The stack is done: its power."""
    if p.get("stage") == "held" or p.get("stage") == "retired":
        return "fail", [f"{said}; its power given up: {p.get('why') or 'no reason read'}"]
    cur, need = p.get("cur"), p.get("need")
    if p.get("stage") == "running" and is_int(cur) and is_int(need) and tr.now - (p.get("running") or tr.now) > DAY:
        if cur >= need > 0:
            return "pass", [f"{said}; powered by a {p.get('source')}: {cur} power for {need} needed"]
        if final:
            return "fail", [f"{said}; {cur} power for {need} needed"]
    if not final:
        return None
    if p.get("refused") and not p.get("stage"):
        return "void", [f"{said}; no place for its power: {p['refused']}"]
    return "fail", [f"{said}; its power stands at '{p.get('stage') or 'not asked for'}' after {tr.day():.0f} days"]


def _job(tr, j, said, final):
    """The magma forge is done: one piece made at it without fuel."""
    if j.get("error"):
        return "void", [f"{said}; {j['error']}"]
    if is_int(j.get("done")):
        if j.get("fuel"):
            return "void", [f"{said}; the piece was made, but {j['fuel']} charcoal or coke lay free again: no proof"]
        if not is_int(j.get("at_forge")):
            return "void", [f"{said}; an iron craft was made, but nobody was seen at work on one at the magma forge"]
        return "pass", [f"{said}; an iron craft made on day {tr.day(j['done'])} with no fuel to be had"]
    return ("fail", [f"{said}; no piece was made at it in {tr.day():.0f} days{_order_words(j)}"]) if final else None


def _order_words(j):
    """(0.118e) Where its order stood at the last look."""
    k = _d(j.get("look"))
    if not k:
        return ""
    job = _d(k.get("job"))
    at = (f"its job at {job.get('at')} {job.get('id')}, " + ("suspended" if job.get("suspended") else "a dwarf on it" if job.get("worker") else "nobody on it")
          if job else f"no job of it now{', the last at ' + str(j['job_at']) if j.get('job_at') else ''}")
    shop = f"given to shop {j['shop']}" if j.get("shop") else f"given to no shop ({j.get('shop_why') or 'not read'})"
    return (f": the order {k.get('order')}, {shop}, placed {j.get('times')} time(s); {at}; the magma forge: {k.get('shop') or 'not read'}; "
            f"{k.get('bars')} iron bar(s) free")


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
    if out["kind"] == "mist":
        out["flowing"] = zero + 15 * DAY
    if rule.get("goods"):
        if play == "void":
            return {**out, "broken": True, "error": "made up"}
        return {**out, "goods": {"obsidian": 3 if play == "pass" and day >= 9 else 0, "glass": 0}}
    if rule.get("power") and day >= 20:
        out["power"] = {"stage": "running" if play == "pass" else "held", "why": "the windmill has not turned", "source": "windmill",
                        "cur": 40, "need": 34, "running": zero + 20 * DAY}
    if rule.get("job") and day >= 20:
        out["job"] = {"asked": zero + 20 * DAY, "fuel": 0, "done": zero + 22 * DAY if play == "pass" and day >= 22 else None, "at_forge": zero + 21 * DAY}
    if play == "void":
        return {**out, "broken": True, "error": "made up"}
    if rule.get("leak"):
        at = zero + (21 if rule.get("done") else 7) * DAY
        if t >= at:
            shut = at + 200 if play == "pass" else None
            out["leak"] = {"at": at, "wet_at": at + 50, "shut_at": shut if shut and t >= shut else None, "tiles": 2}
            out["gate"] = "closed" if out["leak"]["shut_at"] else "open"
            if rule.get("done"):
                out.update(stage="held", why="liquid got out")
            else:
                out.update(stage="held", why="liquid got out", stages={k: v for k, v in stages.items() if k != "done"})
    elif play == "fail" and day >= 6:
        out.update(stage="held", why="no water reached the farm room", stages={k: v for k, v in stages.items() if k != "done"})
    return out
