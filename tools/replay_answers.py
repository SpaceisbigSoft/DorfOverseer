"""(0.110, 2.6) A replay that answers back: which rules go on ordering what never happens, or is undone again.

    python tools/replay_answers.py [--tree <checkout>] [--states <glob> ...] [--weeks 26] [--jobs 2]
                                   [--known tests/fixtures/f110/known-loops.json] [--json out.json] [--md out.md] [--top 20]

The replay gate (tools/replay_states.py) shows that two trees plan the same. This one plays one tree for half a year on
saved reports (tests/fixtures/f110/states; an empty Memory, a look every second game day) and answers its actions as
the game did, in the words of real replies (tests/fixtures/f110/answers.json.gz). The report stands still but for its
date and what the answers do to it. Each action type meets each of four games, one a play:

    works     the effect is in the next report and stays (WRITERS; a type without a writer: as idle)
    undone    the effect is in the next report, and gone again in the one after
    idle      "ok", and nothing changes, ever
    refused   the game's own refusal, every time

A fifth play is the healthy fort: everything works. There the rules meet each other's work, so three things are read
from it (and from all plays with --base, side by side with an older tree):
    to and fro  an object set back to what it was before within 28 days, FLIPS times a year or more (`setting`)
    no turn     a rule asked look after look and never came under the action limit (`slots`)
    note        a sentence that comes through the tree's own quiet notes to the night's log NOTES_MAX times and more

A loop: a rule that asks for the same thing on the same target more than TARGET_MAX times and still does at the end, or
the same action over many targets more than ACTION_MAX times. A good rule asks a few times, then rests for a season
and says so: "says so" marks a loop whose rule is named in a note or a held line after its tries.
Worst first: class (survival, defence 3, works 2) x game x log2(1 + times a year). The effect ledger plays along: what it tells the
attempt ledger rests a rule here as in a fort. What is done daily by design
(morning_report.ROUTINE), work orders among it, stands apart.

--known: loops listed there are shown but don't fail; --write-known writes the list.
Exit: 0 no new loop; 1 a new loop or a crash; 2 the replay did not run.

What it can't show: other rules' work, dwarves, enemies, events, time in which something is built (works = at once).
A rule that is right to ask daily in a report that stands still (somebody is thirsty) is in the list too: read it.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import pickle
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
F110 = HERE.parent / "tests" / "fixtures" / "f110"
MODES = ("idle", "undone", "refused", "works")
MODE_WEIGHT = {"works": 3, "undone": 2.5, "idle": 2, "refused": 1.5}
CLASS_WEIGHT = {"survival": 3, "defence": 3}
STEP_DAYS, DAY_SECONDS = 2, 14
TARGET_MAX, TARGET_LATE = 6, 2          # over so many asks at one target, so many of them in the last quarter
ACTION_MAX, ACTION_LATE = 12, 3         # over so many of one action over all targets


def mode_of(kind: str, play: int) -> str:
    """Which game this action type meets in this play: each of the four once in four plays; the fifth is the healthy fort."""
    return "works" if play == 4 else MODES[(sum(map(ord, kind)) + play) % 4]


# ---- what an action does to the report (WRITERS) -------------------------------------------------------------

def _at(w, way, make=True):
    v = w
    for k in way.split("."):
        if not isinstance(v, dict):
            return None
        if not isinstance(v.get(k), (dict, list)):
            if not make or v.get(k) is not None:
                return None
            v[k] = {}
        v = v[k]
    return v


def _rows(w, way):
    v = _at(w, way, False)
    return [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []


def _row(w, way, key, value):
    return next((r for r in _rows(w, way) if r.get(key) == value), None)


def _add(w, way, n=1, least=0):
    head, _, last = way.rpartition(".")
    d = _at(w, head)
    if isinstance(d, dict):
        v = d.get(last)
        d[last] = max(least, (v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0) + n)


def _set(way, value=True):
    def do(w, a, r):
        head, _, last = way.rpartition(".")
        d = _at(w, head) if head else w
        if isinstance(d, dict):
            d[last] = value(a) if callable(value) else value
    return do


def _more(way, n=1):
    return lambda w, a, r: _add(w, way, n)


def _squad(w, i):
    return _row(w, "military.squads", "id", i) or {}


def _barracks(w, a, r):
    """In the new room, out of the one it leaves (squad_barracks and the drill floor: added)."""
    to, squad = a.get("to") or a.get("zone_id") or r.get("zone_id"), a.get("squad_id")
    at_range = _row(w, "military.ranges", "id", to)
    if at_range is not None:                                 # (0.115) a crossbow squad's range
        at_range["squads"] = [*(x for x in at_range.get("squads") or [] if x != squad), squad]
        return
    new = _row(w, "military.barracks", "id", to)
    if new is None and a.get("type") == "gear_drill_zone" and isinstance(_at(w, "military", False), dict):
        new = {"id": to, "drill": True, "squads": []}
        w["military"]["barracks"] = [*_rows(w, "military.barracks"), new]
        _add(w, "buildings.zones.Barracks", 1)              # (the planner takes the drill grounds off this count)
    if new is None:
        return
    new["squads"] = [*(x for x in new.get("squads") or [] if x != squad), squad]
    old = _row(w, "military.barracks", "id", a.get("from"))
    if old is not None:
        old["squads"] = [x for x in old.get("squads") or [] if x != squad]


def _members(sign):
    def do(w, a, r):
        n = int(a.get("count") or 1)
        q = _squad(w, a.get("squad_id")) or max((q for q in _rows(w, "military.squads") if not q.get("training")), key=lambda q: q.get("members") or 0, default={})
        q["members"] = max(0, min(q.get("size") or 10, (q.get("members") or 0) + sign * n))
        for way in ("dwarves.in_squads", "military.soldiers", "military.gear.soldiers", "military.gear.on_duty"):
            _add(w, way, sign * n)
    return do


def _new_squad(w, a, r):
    m = _at(w, "military")
    if isinstance(m, dict):
        old = _rows(w, "military.squads")
        i = max([q.get("id") for q in old if isinstance(q.get("id"), int)] or [900]) + 1
        r["squad_id"] = i
        m["squads"] = [*old, {"id": i, "name": "", "leader": True, "members": 2, "size": 10, "orders": 0, "ai_orders": 0, "uniform": True, "routine": "Off duty"}]
        _add(w, "dwarves.in_squads", 2)


def _orders_of(w, a, r):
    n = 0 if a.get("clear") else 1
    for i in [a.get("squad_id"), *(a.get("squad_ids") or [])]:
        _squad(w, i).update(orders=n, ai_orders=n)


def _routine(w, a, r):
    _squad(w, a.get("squad_id"))["routine"] = str(a.get("routine"))


def _sheltered(w, a, r):
    for i in a.get("squads") or []:
        for way in ("hunt.squads", "military.squads"):
            q = _row(w, way, "id", i)
            if q:
                q["sheltering"] = True
                if q.get("kill_ids"):                    # the shelter order takes the kill order's place
                    q["kill_ids"], q["kill_dead"] = [], []


def _hunts(w, a, r):
    h = _at(w, "hunt")
    if isinstance(h, dict):
        h["hunts"] = [*_rows(w, "hunt.hunts"), {"target_id": a.get("target_id"), "squads": a.get("squad_ids") or []}]


def _worn(*keys):
    """Everybody has it."""
    def do(w, a, r):
        g = _at(w, "military.gear")
        if isinstance(g, dict):
            for k in keys:
                top = g.get("ranged_places") if k in ("ranged_armed", "quivers_carried", "quivers_assigned") else g.get("on_duty")
                for d in (g, g.get("held")):
                    if isinstance(d, dict) and k in d:
                        d[k] = max(d[k] or 0, top or 0)
            for k in ("weapon_gaps", "weapon_gaps_fillable", "quivers_free"):
                if isinstance(g.get(k), int):
                    g[k] = 0
            if "armed" in keys:
                g["weapon_gaps_why"], g["weapon_gaps_wanted"] = {}, {}
            if "armored" in keys and isinstance(g.get("kit"), dict):
                g["kit"]["fillable"] = 0
                for q in g["kit"].values():
                    if isinstance(q, dict) and "entries" in q:
                        q.update(given=q["entries"], why={}, detail=[])
    return do


def _bolts(w, a, r):
    for q in _rows(w, "military.squads"):
        if isinstance(q.get("ammo"), dict):
            q["ammo"]["units"] = max((q["ammo"].get("units") or 0) + 25, q["ammo"].get("wanted") or 100)
    g = _at(w, "military.gear")
    if isinstance(g, dict) and isinstance(g.get("bolts_free"), int):
        g["bolts_free"] = 0


def _entrance(w, a, way):
    spot, rs = a.get("entrance_spot"), _rows(w, way)
    if isinstance(spot, str):
        return next((q for q in rs if f"{q.get('x')},{q.get('y')},{q.get('z')}" == spot), {})
    return next((q for q in rs if q.get("id") == (a.get("entrance_id") or a.get("id"))), {})


def _slits(w, a, r):
    """One step of dig, smooth, carve."""
    q = _entrance(w, a, "siege.entrances")
    for step, then in (("carve", "fortifications"), ("smooth", "carve"), ("dig", "smooth")):
        n = q.get(step) or 0
        if n:
            q[step] = 0
            q[then] = (q.get(then) or 0) + n
            return


def _gate_piece(w, a, r):
    q = _entrance(w, a, "entrances.entrances")
    if q:
        have = q.get("equipment") or []
        q["equipment"] = [*have, {"id": 90000 + len(have), "kind": "hatch", "shut": False, "lever_driven": True}]
        q["gatehouse" if a.get("type") == "build_gatehouse" else "wings"] = "standing"


def _open(w, a, r):
    for q in _rows(w, "entrances.entrances") if a.get("type") == "open_gates" else [_entrance(w, a, "entrances.entrances")]:
        q.update(closed=False, closing=False)


def _linked(w, a, r):
    e = _at(w, "entrances")
    if isinstance(e, dict) and isinstance(e.get("unlinked_levers"), list):
        e["unlinked_levers"] = [q for q in e["unlinked_levers"] if (q.get("id") if isinstance(q, dict) else q) != a.get("lever_id")]


WAY = ("dig", "hatch", "lever", "breach", "ready")


def _way(w, a, r):
    """The cavern way one step on, whatever step the old reply named."""
    c = _at(w, "cavern_way")
    if isinstance(c, dict) and a.get("step") in (None, "build"):
        k = next((i for i, x in enumerate(WAY) if str(c.get("state") or "").startswith(x)), -1)
        c["state"] = WAY[min(k + 1, len(WAY) - 1)]
        if c["state"] == "ready":
            c.update(breached=True, guard="bridge", gate="open")
    elif isinstance(c, dict) and a.get("step") in ("shut", "open"):
        c["gate"] = "closed" if a["step"] == "shut" else "open"


def _watered(w, a, r):
    ids = a.get("units") if isinstance(a.get("units"), list) else [a.get("unit_id")]
    t = _at(w, "thirst")
    if isinstance(t, dict):
        rs = _rows(w, "thirst.list")
        t["list"] = [q for q in rs if q.get("id") not in ids]
        t["thirsty"] = max(0, (t.get("thirsty") or 0) - (len(rs) - len(t["list"])))


def _patients(w, a, r):
    h = _at(w, "society.hospital_burrow")
    if isinstance(h, dict):
        h["members"], h["outside"] = max(1, h.get("patients") or 0), 0


def _abed(w, a, r):
    if r.get("sent"):
        _add(w, "infection.bed.sleeping", 1)


def _lids(w, a, r):
    for q in _rows(w, "projects.well_lids"):
        if q.get("gate") in ("open", "closed"):
            q["gate"] = "closed" if a.get("close") else "open"


def _water_zone(w, a, r):
    _add(w, "thirst.water_zones", 1)
    _add(w, "buildings.zones.WaterSource", 1)


def _carried(w, a, r):
    """The marked things go to the dump, the rot with them."""
    d, m = _at(w, "disposal", False), _at(w, "miasma", False)
    if isinstance(d, dict):
        d["marked_dump"] = 0
        for z in _rows(w, "disposal.dump_zones"):
            z.update(near_items=0, near_unmarked=0, near_dumped=0)
    if isinstance(m, dict):
        for k, v in m.items():
            if isinstance(v, int) and not isinstance(v, bool):
                m[k] = 0
            elif isinstance(v, list):
                m[k] = []


def _tomb(w, a, r):
    _add(w, "dead.unburied", -1)
    _add(w, "dead.free_tombs", -1)


def _coffin(w, a, r):
    for way in ("buildings.other.Coffin", "dead.free_tombs", "dead.tomb_coffins"):
        _add(w, way, 1)


def _housed(w, a, r):
    h = _at(w, "homes", False)
    if isinstance(h, dict):
        n = max(1, len(r.get("lines") or []))
        for k in ("adults_roomless", "children_roomless", "lack_room", "rough_housed", "rough"):
            if isinstance(h.get(k), int):
                h[k] = max(0, h[k] - n)


def _plots(w, a, r):
    for way in ("farms.built", "farms.plots", "buildings.other.FarmPlot"):
        _add(w, way, 1)
    if isinstance(a.get("tiles"), int):
        _add(w, "farms.tiles", a["tiles"])
        if isinstance(_at(w, "farms.plot_list", False), list):
            up = bool(a.get("surface") or a.get("outside"))
            w["farms"]["plot_list"].append({"id": 70000 + len(w["farms"]["plot_list"]), "tiles": a["tiles"], "underground": not up,
                                            "dead": False, "fallow": False, "options": 1, "options_any": 1, "brew_options": 1, "crops": ["", "", "", ""]})


def _shop(w, a, r):
    k = str(a.get("kind") or "")
    if k:
        way = "furnaces" if k in ("Smelter", "Kiln", "WoodFurnace", "GlassFurnace", "MagmaSmelter", "MagmaKiln", "MagmaGlassFurnace") else "workshops"
        _add(w, f"buildings.{way}.{k}", 1)


def _feeder(w, a, r):
    q = _row(w, "logistics.feeders", "id", a.get("building_id"))
    if q:
        q["has"] = True


def _hands(w, a, r):
    j = _at(w, "labor.jobs")
    if isinstance(j, dict) and a.get("job"):
        q = j.setdefault(str(a["job"]), {})
        q["doing"] = (q.get("doing") or 0) + int(a.get("count") or 1)


def _dug(w, a, r):
    q = _row(w, "projects.open", "id", a.get("project_id"))
    d = q.get("dig") if q else None
    if isinstance(d, dict):
        d["dug"] = min(d.get("total") or 10 ** 6, (d.get("dug") or 0) + 60)
        d["queued"], d["marked"] = max(0, (d.get("total") or 0) - d["dug"]), 0      # (marked: blueprint tiles, which nobody digs)
        d["digging"] = min(4, d["queued"])
        if d.get("total") and d["dug"] >= d["total"]:
            q["phase"] = "furnish"


def _ended(phase):
    def do(w, a, r):
        p = _at(w, "projects")
        if isinstance(p, dict) and isinstance(p.get("open"), list):
            p["open"] = [q for q in p["open"] if q.get("id") != a.get("project_id")]
        for q in _rows(w, "registry"):
            if q.get("id") == a.get("project_id"):
                q["phase"] = phase
        if phase == "done":
            _add(w, "projects.done_total", 1)
    return do


def _started(w, a, r):
    """A new level, on both lists."""
    p, d = _at(w, "projects"), w.get("date") or {}
    if isinstance(p, dict):
        i = 1 + max([q.get("id") or 0 for q in _rows(w, "projects.open") + _rows(w, "registry")] or [0])
        r["project_id"] = i
        row = {"id": i, "kind": a.get("kind"), "phase": "dig", "started": {k: d.get(k) for k in ("year", "tick", "day", "month", "season")}, "elevation": 20, "z": 100}
        p["open"] = [*_rows(w, "projects.open"), {**row, "next": False, "furniture": {}, "summary": {},
                                                 "dig": {"total": 120, "dug": 20, "queued": 100, "marked": 0, "digging": 4, "stuck": 0}}]
        if isinstance(w.get("registry"), list):
            w["registry"] = [*w["registry"], dict(row)]


def _furnished(w, a, r):
    q = _row(w, "projects.open", "id", a.get("project_id"))
    if q:
        q["phase"], q["furnish"] = "furnish", {"days": 1, "done": 1, "placed": 0, "sig": "", "waiting": []}


def _ordered(w, a, r):
    """On the list; worked and gone within a week (play: `_replay_day`)."""
    if isinstance(w.get("orders"), list):
        w["orders"].append({"id": r.get("order_id"), "job": str(a.get("recipe")), "amount_left": a.get("amount") or 1, "amount_total": a.get("amount") or 1,
                            "by_ai": True, "recipe": a.get("recipe"), "validated": True, "_replay_day": w.get("_day")})


def _unordered(w, a, r):
    if isinstance(w.get("orders"), list):
        w["orders"] = [o for o in w["orders"] if o.get("id") != a.get("order_id")]


def _sent(w, a, r):
    m = _at(w, "missions")
    if isinstance(m, dict) and isinstance(_at(w, "missions.send"), dict):
        m["send"]["last"] = {"site_id": a.get("site_id"), "result": "sent"}


def _freed(w, a, r):
    j = _at(w, "justice", False)
    if isinstance(j, dict):
        j["prisoners"] = []


def _vault(w, a, r):
    c = _at(w, "threats.were.were_cells")
    if isinstance(c, dict):
        for k in ("built", "ready", "linked", "raised", "n", "free"):
            c[k] = (c.get(k) or 0) + 1


def _felled(w, a, r):
    n = int(r.get("marked") or 1)
    _add(w, "wood.trees_removed", n)
    for way in ("wood.near_trees", "wood.near_all", "mood_stock.trees.near"):
        _add(w, way, -n)
    for way in ("supplies.wood_reach", "stocks.wood", "mood_stock.logs", "mood_stock.logs_reach"):
        _add(w, way, 5 * n)


def _parked(w, a, r):
    q = _row(w, "projects.open", "id", a.get("project_id"))
    if q:
        q["parked"], q["parked_days"] = True, 0


def _water_work(w, a, r):
    """In the book of works by its name; asked again: a step on."""
    x = _at(w, "waterworks")
    if isinstance(x, dict):
        if not isinstance(x.get("works"), dict):
            x["works"] = {}
        name = next((k for k in x["works"] if k.split(":")[0] == a.get("kind")), str(a.get("kind")) + (f":{a['shop']}" if a.get("shop") else ""))
        if name in x["works"]:
            x["works"][name] = {"kind": a.get("kind"), "stage": "done"}
        else:                                       # (the brain waits for the dig: dug in a fortnight, `play`)
            x["works"][name] = {"kind": a.get("kind"), "stage": "digging", "dig_left": 20, "_replay_day": w.get("_day")}


def _hurried(w, a, r):
    for o in _rows(w, "orders"):
        if o.get("id") in (a.get("orders") or []):
            o["amount_left"] = max(0, (o.get("amount_left") or 1) - 1)


def _sender(w, a, r):
    """The World-screen sender's switches as asked (those the report has)."""
    q = _at(w, "missions.send", False)
    if isinstance(q, dict):
        q.update({k: v for k, v in a.items() if isinstance(v, bool) and k in q})


def _leashed(w, a, r):
    """The standing work burrow drawn, or let go."""
    q, n = _at(w, "arrivals.leash", False), _at(w, "near_gates", False)
    if isinstance(q, dict) and isinstance(n, dict):
        on, d = a.get("on") is not False, w.get("date") or {}
        for k in ("failed", "on", "birds", "radius", "guard", "soldiers"):
            q.pop(k, None)
        q.update({"birds" if on and a.get("birds") else "on": on, "wood": on and a.get("wood") is True,
                  "tick": (d.get("year") or 0) * 403200 + (d.get("tick") or 0)})
        if on:
            q.update({k: a[k] for k in ("radius", "guard", "soldiers") if k in a})
            n["radius"] = a.get("radius")
        n["on"] = on


def _trimmed(w, a, r):
    """Men home; a squad given up is gone, its men home too or (`join`) in the others, as many soldiers as before."""
    if a.get("disband") is None:
        return _members(-1)(w, a, r)
    q, m = _squad(w, a["disband"]), _at(w, "military", False)
    n = q.get("members") or 0
    if not q or not isinstance(m, dict):
        return
    m["squads"] = [x for x in _rows(w, "military.squads") if x is not q]
    if a.get("join"):
        for x in m["squads"]:
            k = min(n, (x.get("size") or 10) - (x.get("members") or 0)) if x.get("id") in (a.get("into") or []) else 0
            x["members"] = (x.get("members") or 0) + k
            n -= k
    for way in ("dwarves.in_squads", "military.soldiers", "military.gear.soldiers", "military.gear.on_duty"):
        _add(w, way, -n)


def _capped(w, a, r):
    q = _at(w, "society", False)
    if isinstance(q, dict):
        q["pop_cap"] = a.get("cap") if a.get("cap") is not None else a.get("population_cap")
        if a.get("strict") is not None:
            q["strict_pop_cap"] = a["strict"]


def _merged(way, *skip):
    """The switches the bridge keeps, as they were sent (those its report has a place for)."""
    def do(w, a, r):
        q = _at(w, way, False)
        if isinstance(q, dict):
            new = a.get("switches") if isinstance(a.get("switches"), dict) else a
            q.update({k: v for k, v in new.items() if k != "type" and k not in skip})
    return do


def _arrivals(w, a, r):
    _merged("arrivals")(w, a, r)
    if isinstance(_at(w, "arrivals", False), dict):
        w["arrivals"]["on"] = True


def _wells_watched(w, a, r):
    q = _at(w, "well_safety", False)
    if isinstance(q, dict):
        q.update(todo=[], watching=True)


def _shaft(w, a, r):
    if a.get("close") is not None:
        _lids(w, a, r)
    for q in _rows(w, "projects.well_lids"):
        if "watching" in q:
            q["watching"] = True
        if "reach" in a and isinstance(q.get("reach"), dict):
            q["reach"]["on"] = a["reach"]


def _works_mode(w, a, r):
    q = _at(w, "works_finish", False)
    if isinstance(q, dict):
        q.update(mode=a.get("on"), first=a.get("first") or [])


def _dig_crew(w, a, r):
    q = _at(w, "dig_crew", False)
    if isinstance(q, dict):
        q["size"] = q["n"] = a.get("size")


def _bench_crew(w, a, r):
    q = _at(w, "bench_crew", False)
    if isinstance(q, dict):
        q["want"] = {k: v for k, v in a.items() if k != "type"}


def _standing(w, a, r):
    q = _at(w, "dead.standing", False)
    if isinstance(q, dict):
        for k, v in (a.get("orders") or {}).items():
            k = next((x for x in q if x == k or x.endswith(k)), k)
            q[k] = bool(v) if isinstance(q.get(k), bool) else v


def _minds(w, a, r):
    q = _at(w, "minds", False)
    if isinstance(q, dict) and isinstance(q.get("list"), list):
        q["list"] = [x for x in q["list"] if x.get("id") != a.get("unit_id")] if a.get("unit_id") else []
        if not a.get("release"):
            q["list"].append({"id": a.get("unit_id"), "days": 0, "cat": 1, "cat0": 1, "lt": 0, "lt0": 0, "name": "?"})


def _food_pile(w, a, r):
    rs, q = _rows(w, "food_store.piles"), _at(w, "food_store", False)
    near = next((x for x in rs if x.get("shop_id") == a.get("building_id")), None)
    if near:
        i = 1 + max(x.get("id") or 0 for x in rs)
        used = min(a.get("tiles") or 9, _d_int(q, "items", "loose") + _d_int(q, "items", "in_shops"))
        q["piles"] = [*rs, {**near, "id": i, "ai": True, "tiles": a.get("tiles") or 9, "barrels": a.get("barrels") or 9, "used": used}]
        for k in ("loose", "in_shops"):
            if isinstance(q.get("items"), dict) and k in q["items"]:
                q["items"][k] = 0


def _d_int(q, *way):
    for k in way:
        q = q.get(k) if isinstance(q, dict) else None
    return q if isinstance(q, int) else 0


def _fire(w, a, r):
    """Its paths shut; a grass fire is out by itself (`play`)."""
    q = _at(w, "threats.fire", False)
    if isinstance(q, dict):
        q["guarded_tiles"] = 0 if a.get("lift") else 100


def _smooth(w, a, r):
    q = _at(w, "smoothing", False)
    if isinstance(q, dict):
        q.update(mode=not a.get("all"), open=min(q.get("open") or 0, a.get("cap") or 0), ready=0, spare=0)
        if a.get("drop"):
            q["later"] = 0


def _brought(w, a, r):
    c, t = _at(w, "carry", False), _at(w, "paper.to_carry", False)
    if a.get("type") == "carry_first" and isinstance(c, dict):
        c.update(waiting=0, by={}, show=0, fresh_show=0, held=0, plain=0)
    if a.get("type") == "library_first" and isinstance(t, dict):
        t.update(books=0, paper=0)


def _redug(w, a, r):
    for q in _rows(w, "projects.open"):
        if isinstance(q.get("dig"), dict) and q["dig"].get("redig_due"):
            q["dig"].update(queued=(q["dig"].get("queued") or 0) + q["dig"]["redig_due"], redig_due=0)


def _unmarked(w, a, r):
    d = (_row(w, "projects.open", "id", a.get("project_id")) or {}).get("dig")
    if isinstance(d, dict):
        d.update(queued=(d.get("queued") or 0) + (d.get("marked") or 0), marked=0)


def _hall_crew(w, a, r):
    q, n = _at(w, "show_halls", False), int(a.get("want") or 0)
    if isinstance(q, dict):
        q["crew"] = [{"id": 900000 + i, "days": 0, "job": "none", "name": "?"} for i in range(n)]


def _quarry(w, a, r):
    q, n = _at(w, "stone_use", False), int(a.get("count") or r.get("designated") or 20)
    if isinstance(q, dict):
        q["usable"], q["reach"] = (q.get("usable") or 0) + n // 2, (q.get("reach") or 0) + n // 2


def _polished(w, a, r):
    for q in _rows(w, "noble_demands.nobles"):
        for x in q.get("rooms") or [] if isinstance(q.get("rooms"), list) else []:
            if isinstance(x, dict) and x.get("zone_id") == a.get("zone_id"):
                k = "smooth_left" if x.get("smooth_left") else "engrave_left"
                x["value"] = (x.get("value") or 0) + 5 * ((x.get(k) or 0) + (x.get("polish_pending") or 0))
                x[k] = x["polish_pending"] = 0


def _bolts_split(w, a, r):
    q = _squad(w, a.get("squad_id")).get("ammo")
    if isinstance(q, dict):
        q["reserve"] = a.get("reserve")


def _bodies(w, a, r):
    q = _at(w, "bodies", False)
    if isinstance(q, dict):
        q.update(mark=0, unmark=0, first=0, rot=0, over14=0, marked=0, jobs=0)


def _fields(w, a, r):
    """The plots stand as planned; its reply counts those left fallow, as the next report does."""
    plots = [q for q in _rows(w, "farms.plot_list") if not q.get("dead") and q.get("fallow") and q.get("options")]
    r["fallow"] = len(plots)


def _defence_work(w, a, r):
    """One step on, a stage a call; ready after three."""
    q = _at(w, "defence", False)
    if not isinstance(q, dict):
        return
    rs = q["works"] = [x for x in q.get("works") or [] if isinstance(x, dict)]
    x = next((x for x in rs if x.get("kind") == a.get("kind") and x.get("spot") == a.get("spot")), None)
    if x is None:
        rs.append({"id": f"{a.get('kind')}:{a.get('spot')}", "kind": a.get("kind"), "spot": a.get("spot"), "state": "dig", "_n": 1})
    else:
        x["_n"] = (x.get("_n") or 1) + 1
        x["state"] = "ready" if x["_n"] >= 3 else x.get("state")


def _detail(w, a, r):
    """The work detail goes to so many (labor.narrowed), or back to everybody."""
    lb = _at(w, "labor", False)
    q = _at(w, f"labor.jobs.{a.get('job')}", False)
    if isinstance(lb, dict) and isinstance(q, dict):
        n = lb["narrowed"] = dict(lb["narrowed"]) if isinstance(lb.get("narrowed"), dict) else {}
        if a.get("widen"):
            n.pop(a["job"], None)
        else:
            n[a["job"]] = {"keep": a.get("keep")}
        q["mode"] = "EverybodyDoesThis" if a.get("widen") else "OnlySelectedDoesThis"


def _display(w, a, r):
    q = _at(w, "artifacts", False)
    if isinstance(q, dict) and isinstance(q.get("displays"), list):
        i = 1 + max([x.get("id") or 0 for x in _rows(w, "artifacts.displays")] or [0])
        q["displays"].append({"id": i, "ai": True, "ai_room": True, "built": True, "cap": 1, "items": 0, "kind": a.get("kind"), "zone_id": a.get("zone_id")})
        _add(w, f"artifacts.free.{a.get('kind')}", -1)


def _zoo(w, a, r):
    q = _at(w, "zoo_watch", False)
    if isinstance(q, dict):
        q.update({k: v for k, v, on in (("grounds", 1, a.get("zone")), ("stale", 0, a.get("tidy"))) if on})


def _depot(w, a, r):
    q = _at(w, "inner_depot", False)
    if isinstance(q, dict):
        q.update(step="done", why="", inside=True, waiting=True)


WRITERS = {
    "arrivals_set": _arrivals, "caverns_switches": _merged("caverns.switches"), "defence_switch": _merged("defence.switches"),
    "well_safety": _wells_watched, "works_mode": _works_mode, "dig_crew": _dig_crew, "bench_crew": _bench_crew,
    "finished_mode": _set("finished.mode", lambda a: a.get("on")), "set_standing_orders": _standing, "mind_quiet": _minds,
    "food_pile": _food_pile, "kitchen_skill": _set("supplies.cooks.kitchen_min", lambda a: a.get("min_level") or 0), "fire_guard": _fire,
    "smooth_tidy": _smooth, "carry_first": _brought, "library_first": _brought, "redig_projects": _redug, "unmark_project_dig": _unmarked,
    "hall_crew": _hall_crew, "quarry": _quarry, "polish_room": _polished, "split_bolts": _bolts_split, "bodies_clear": _bodies,
    "stores_fields": _fields, "defence_work": _defence_work, "zoo_training": _zoo, "inner_depot": _depot,
    "adopt_uniform": lambda w, a, r: _squad(w, a.get("squad_id")).update(ai_uniform="Melee, metal armor"),
    "set_uniform": lambda w, a, r: _squad(w, a.get("squad_id")).update(
        uniform=True, ai_uniform=f"{'Crossbows' if a.get('ranged') else 'Melee'}, {a.get('kind') or 'metal'} armor"),
    "narrow_detail": _detail, "trim_labor": _detail, "place_display": _display,
    "mission_opts": _sender, "arrivals_leash": _leashed,
    "squad_barracks": _barracks, "gear_barracks_move": _barracks, "gear_drill_zone": _barracks, "make_squad": _new_squad,
    "squad_fill": _members(1), "squad_trim": _trimmed, "squad_release": _members(-1), "squad_routine": _routine,
    "squad_orders": _orders_of, "squad_station": _orders_of, "shelter_squads": _sheltered, "hunt_send": _hunts,
    "assign_kit": _worn("armored", "helmed", "booted", "gloved", "legged", "shielded"), "assign_weapons": _worn("armed", "ranged_armed"),
    "fix_gear_gaps": _worn("armed", "shielded", "ranged_armed"), "assign_quivers": _worn("quivers_carried", "quivers_assigned"),
    "assign_bolts": _bolts, "gear_now": _hurried,
    "fortify_post": _slits, "place_traps": lambda w, a, r: _add(w, "buildings.other.Trap", int(a.get("count") or 1)),
    "place_gate_lever": _more("buildings.trap_kinds.Lever"), "link_lever": _linked, "fortify_entrance": _gate_piece,
    "build_gatehouse": _gate_piece, "place_siege_shop": _more("siege.shops"), "arm_gates": _set("entrances.armed"),
    "open_gates": _open, "open_entrance": _open, "cavern_way": _way,
    "civ_alert": _set("civ_alert", lambda a: bool(a.get("on"))), "fight_watch": _set("fights.on", lambda a: bool(a.get("on"))),
    "weather_burrow": _set("society.weather_keep_in", lambda a: {"members": 9 if a.get("on") else 0}),
    "thirst_patient": _watered, "insane_water": _watered, "hospital_burrow": _patients, "bed_rest": _abed,
    "place_well": lambda w, a, r: (_add(w, "buildings.other.Well", 1), _add(w, "thirst.wells", 1)), "well_shaft": _shaft,
    "water_zone": _water_zone, "clear_miasma": _carried, "mark_dump": _carried, "entomb_dead": _tomb, "coffins_anywhere": _coffin,
    "were_vault": _vault, "release_prisoners": _freed, "house_dwarves": _housed, "make_pasture": _set("society.grazers_unpastured", 0),
    "pasture": _set("society.grazers_unpastured", 0), "farm_plots": _plots, "place_mood_shop": _shop, "feeder_pile": _feeder,
    "assign_labor": _hands, "prioritize_dig": _dug, "start_project": _started, "finish_project": _ended("done"),
    "cancel_project": _ended("cancelled"), "furnish_project": _furnished,
    "set_population_cap": _capped,
    "fell_near": _felled, "mood_fell": _felled, "park_project": _parked, "water_work": _water_work,
    "work_order": _ordered, "cancel_work_order": _unordered, "send_mission": _sent,
    "call_migrants": lambda w, a, r: (_add(w, "dwarves.total", 5), _add(w, "dwarves.adults", 5)),
}


# ---- what an action sets, for the to and fro ---------------------------------------------------------------------

OBJECT = ("name", "id", "squad_id", "unit_id", "entrance_spot", "zone_id", "location_id", "kind")   # (planner_flips.OBJECT)
FLIPS, BACK_DAYS, NOTES_MAX = 5, 28, 5


def setting(a: dict, w: dict) -> list:
    """[(object, value)] an action sets: two rules may set the same one (a squad out and home, an order made and cancelled)."""
    t, on = a.get("type"), a.get("on") if isinstance(a.get("on"), bool) else a.get("enabled")
    ids = [x for x in [a.get("squad_id"), *(a.get("squad_ids") or []), *(a.get("squads") or [])] if isinstance(x, int)]
    if t in ("arm_gates", "open_gates"):
        return [("gates", t)]
    if t in ("squad_orders", "hunt_send", "hunt_recall", "shelter_squads"):
        return [(f"squad {i} out", t == "hunt_send" or bool(a.get("kill"))) for i in ids]
    if t == "squad_routine":
        return [(f"squad {i} routine", a.get("routine")) for i in ids]
    if t in ("squad_barracks", "gear_barracks_move"):
        return [(f"squad {i} barracks", a.get("to") or a.get("zone_id")) for i in ids]
    if t == "set_population_cap":
        return [("population cap", a.get("cap") if a.get("cap") is not None else a.get("population_cap"))]
    if t in ("make_squad", "squad_fill", "squad_trim", "squad_release"):
        return [("soldiers", "more" if t in ("make_squad", "squad_fill") else "fewer")]
    if t in ("start_project", "cancel_project"):
        kind = a.get("kind") or (_row(w, "projects.open", "id", a.get("project_id")) or {}).get("kind")
        return [(f"level {kind}", t)]
    if t == "work_order":
        return [(f"order {a.get('recipe')} {a.get('material') or ''}".strip(), "ordered")]
    if t == "cancel_work_order":
        o = _row(w, "orders", "id", a.get("order_id")) or {}
        return [(f"order {o.get('recipe') or o.get('job')} {o.get('material') or ''}".strip(), "cancelled")]
    if t == "seed_reserve":
        return [(f"kitchen {x}", k) for k in ("ban", "lift") for x in a.get(k) or []]
    if t in ("show_artifact", "unshow_artifact"):
        return [(f"artifact {a.get('item_id')} shown", t == "show_artifact")]
    if t in ("add_haulers", "relieve_haulers"):
        return [("haulers", t)]
    if t in ("trim_gathering", "gather_plants"):
        return [("gathering", t)]
    if t in ("assign_labor", "trim_labor", "narrow_detail"):
        less = t == "trim_labor" or (t == "narrow_detail" and not a.get("widen"))
        return [(f"labour {a.get('job')}", "fewer" if less else "more")]
    if t == "water_work":
        return [(f"water work {a.get('kind')} {a.get('shop') or ''}".strip(), "retire" if a.get("retire") else "build")]
    if isinstance(on, bool):
        return [(":".join([str(t)] + [str(a[k]) for k in OBJECT if isinstance(a.get(k), (int, str))]), on)]
    return []


def to_and_fro(sets: list, days: int) -> list[dict]:
    """[(day, rule, object, value)] -> the objects set back within BACK_DAYS, FLIPS times a year or more."""
    by: dict = defaultdict(list)
    for day, rule, thing, value in sets:
        by[thing].append((day, rule, str(value)))
    out = []
    for thing, rows in by.items():
        back, rules, last = 0, Counter(), rows[0]
        for q in rows[1:]:
            if q[2] != last[2]:
                if q[0] - last[0] < BACK_DAYS and not {q[1], last[1]} <= ROTA:
                    back += 1
                    rules[f"{last[1]} {last[2]} -> {q[1]} {q[2]}"] += 1
            last = q
        n = round(back * 336 / days, 1)
        if back >= 2 and n >= FLIPS:
            out.append({"object": thing, "a_year": n, "who": [k for k, _ in rules.most_common(3)]})
    return sorted(out, key=lambda x: -x["a_year"])


def shape(note: str) -> str:
    """A note without its numbers and names of dwarves: two of one shape are one sentence."""
    return re.sub(r"\d[\d,.]*", "#", re.sub(r"[^\x00-\x7f\"]+", "~", note))[:90]


def daily_notes(told: list) -> list[dict]:
    """[(day, note printed)] -> the sentences the night's log prints NOTES_MAX times and more in half a year."""
    by: dict = defaultdict(list)
    for day, words in told:
        by[shape(words)].append(words)
    return sorted(({"note": v[-1][:200], "times": len(v)} for v in by.values() if len(v) >= NOTES_MAX), key=lambda x: -x["times"])


def answer(action: dict, mode: str, answers: dict, ids: list) -> dict:
    """The game's words for this type; the action's own numbers in place of the old ones."""
    kind = str(action.get("type"))
    real = answers.get(kind) or {}
    if mode == "refused":
        no = str(real.get("no") or "")                   # "wait for a slot" is asked again by design: no refusal to learn from
        return {"ok": False, "action": kind, "error": no if no and not re.match(r"already \d+ unfinished", no) else "refused (replay)"}
    r = json.loads(json.dumps(real.get("ok") or {"action": kind}))
    r = {k: v for k, v in r.items() if k not in ("waiting", "nothing_to_do", "already", "dry_run")}
    r.update({k: action[k] for k in r if k in action and k != "action"})
    r["ok"] = True
    if "order_id" in r and "order_id" not in action:
        ids[0] += 1
        r["order_id"] = ids[0]
    if kind == "squad_trim" and r.get("removed"):            # (0.115) new names each time: the same two sent home for ever counted as two
        ids[0] += 10
        r["removed"] = [{"unit_id": ids[0] + i} for i in range(int(action.get("count") or 1))]
    return r


# ---- one play: one tree, one report, one share of the games (a process of its own) -----------------------------

def play(tree: str, path: str, number: int, weeks: int, answers_file: str, out: str) -> int:
    clock = [1_800_000_000.0]
    time.time = lambda: clock[0]
    time.monotonic = time.perf_counter = lambda: clock[0] - 1_799_000_000.0
    time.sleep = lambda s=0: None
    from replay_states import FAILED, QUEUE, act, later, read_state
    brain = str(Path(tree).resolve() / "brain")
    sys.path[:] = [brain] + [p for p in sys.path if p and Path(p).resolve() != HERE]
    import planner
    from planner_attempts import attempt_text
    from planner_core import Memory
    if not str(Path(planner.__file__).resolve()).startswith(brain):
        raise SystemExit(f"planner came from {planner.__file__}, not from {brain}")
    import hold_classes
    from planner_never import gate
    try:
        import effect_ledger                 # (0.110) since it tells the attempt ledger what never came, it is part of the play
        from planner_config import PLANNER_CONFIG
    except ImportError:
        effect_ledger = PLANNER_CONFIG = None
    try:
        import quiet_notes as quiet
    except ImportError:
        quiet = None
    try:
        from digest import normalize
    except ImportError:
        normalize = None
    random.seed(0)
    answers = json.loads(gzip.decompress(Path(answers_file).read_bytes()))
    w, m, ids = read_state(path), Memory(), [90000]
    w = {k: v for k, v in w.items() if not str(k).startswith("_") or k == "_errors"}
    switches = _at(w, "caverns.switches", False)
    if isinstance(switches, dict):           # a report older than a switch: the bridge of today names it (off till told on)
        switches.setdefault("apart", False)
    asked: dict = defaultdict(list)          # (rule, type, target) -> days
    about: dict = {}
    said: dict = defaultdict(list)           # rule -> [day, words]
    crashes, undone, looks = [], [], weeks * 7 // STEP_DAYS
    slots: dict = {}                         # rule -> {asked, went, full, run, worst} in looks
    sets: list = []
    told: list = []                          # [day, note as the night's log prints it]
    before: set = set()
    for i in range(looks):
        day = i * STEP_DAYS
        if i:
            clock[0] += STEP_DAYS * DAY_SECONDS
            later(w, STEP_DAYS)
        w["_day"] = day
        if isinstance(w.get("orders"), list):       # an order of ours is worked within the week
            w["orders"] = [o for o in w["orders"] if not (isinstance(o, dict) and isinstance(o.get("_replay_day"), int) and day - o["_replay_day"] >= 7)]
        for q in (_at(w, "waterworks.works", False) or {}).values() if isinstance(_at(w, "waterworks.works", False), dict) else ():
            if isinstance(q, dict) and isinstance(q.get("_replay_day"), int) and day - q["_replay_day"] >= 14:
                q["dig_left"] = 0
        f = _at(w, "threats.fire", False)
        if isinstance(f, dict) and f.get("fires") and day >= 14:
            f.update(fires=0, spots=[], jobs_near=0)     # a grass fire burns out
        s = pickle.loads(pickle.dumps(w, -1))
        for fn, a, r in undone:
            _write(fn, s, a, r, crashes, day)
        undone = []
        s.pop("_day", None)
        if normalize:                               # (r3) as overseer_cycle does before the ledger looks: a section the old
            normalize(s)                            # report lacks is an empty one, not "can't tell"
        if effect_ledger:
            try:
                effect_ledger.cycle(s, "replay", PLANNER_CONFIG, m)
            except Exception as e:  # noqa: BLE001
                crashes.append([day, "effect_ledger", f"{type(e).__name__}: {str(e)[:200]}"])
        try:
            notes = list(planner.note_cycle(s, m) or [])
            props, more = planner.plan(s, m)
            notes += more
            allowed, held = planner.select(props, s, m)
            errs: list = []
            allowed, _ = gate(allowed, s, m, errs)
            crashes += [[day, "never gate", str(e)[:200]] for e in errs]
        except Exception as e:  # noqa: BLE001  (a crash is a result here)
            crashes.append([day, "cycle", f"{type(e).__name__}: {str(e)[:200]}"])
            continue
        for h in held:
            rule, _, words = str(h).partition(": ")
            if not QUEUE.search(words):               # waiting for a slot is no word about the thing itself
                said[rule].append([day, words[:160]])
        went = {str(p.rule) for p in allowed}
        full = {str(h).partition(": ")[0] for h in held if "action limit" in str(h)}
        for rule in {str(p.rule) for p in props}:
            q = slots.setdefault(rule, {"asked": 0, "went": 0, "full": 0, "run": 0, "worst": 0})
            q["asked"] += 1
            q["went"] += rule in went
            if rule in went or rule not in full:
                q["run"] = 0
            else:
                q["full"] += 1
                q["run"] += 1
                q["worst"] = max(q["worst"], q["run"])
        words = [n for n in notes if isinstance(n, str)]
        if quiet:                                    # a standing matter once; a failing rule each time its words (not numbers) change
            loud = {re.sub(r"\d+", "#", n): n for n in words if quiet.loud(n)}
            told += [[day, n] for n in quiet.fresh("replay", words, day) if not getattr(quiet, "OWN_WORK", FAILED).search(n)]
            told += [[day, n] for k, n in loud.items() if k not in before]
            before = set(loud)
        for n in notes:
            if isinstance(n, str):
                hit = FAILED.match(n)
                if hit and hit[2].endswith(("Error", "Exception", "Iteration")):
                    crashes.append([day, hit[1], n[:200]])
                said["*"].append([day, n[:200]])
        results = []
        for p in allowed:
            a = act(p)
            kind = str(a.get("type"))
            mode = mode_of(kind, number)
            r = answer(a, mode, answers, ids)
            fn = WRITERS.get(kind)
            if mode == "works":
                sets += [[day, str(p.rule), *x] for x in setting(a, w)]
            key = (str(p.rule), kind, attempt_text(a)[:300])
            asked[key].append(day)
            if key not in about:
                try:
                    c = hold_classes.step_class(p)
                except Exception:  # noqa: BLE001
                    c = "?"
                about[key] = {"class": c, "mode": mode if fn or mode == "refused" else "idle", "reason": str(p.reason)[:200]}
            results.append((p, r))
            if fn and mode == "works":
                _write(fn, w, a, r, crashes, day)
            elif fn and mode == "undone":
                undone.append((fn, json.loads(json.dumps(a, default=str)), r))
        try:
            planner.record(results, s, m)
            if effect_ledger:
                effect_ledger.note_actions(results, s, "replay", PLANNER_CONFIG)
        except Exception as e:  # noqa: BLE001
            crashes.append([day, "record", f"{type(e).__name__}: {str(e)[:200]}"])
    rows = [{"rule": k[0], "type": k[1], "target": k[2], "days": v, **about[k]} for k, v in asked.items()]
    Path(out).write_text(json.dumps({"rows": rows, "said": said, "crashes": crashes, "days": looks * STEP_DAYS,
                                     "slots": slots, "sets": sets, "told": told}, ensure_ascii=False), encoding="utf-8")
    return 0


def _write(fn, w, a, r, crashes, day) -> None:
    try:
        fn(w, a, r)
    except Exception as e:  # noqa: BLE001
        crashes.append([day, f"writer {a.get('type')}", f"{type(e).__name__}: {str(e)[:160]}"])


# ---- the loops -------------------------------------------------------------------------------------------------

def loops_of(res: dict, label: str, routine) -> list[dict]:
    """The loops of one play: at one target, else over the targets of one rule's action."""
    days, late = res["days"], res["days"] * 3 // 4
    groups: dict = defaultdict(list)
    for q in res["rows"]:
        groups[(q["rule"], q["type"])].append(q)
    out = []
    for (rule, kind), rows in groups.items():
        worst = max(rows, key=lambda q: len(q["days"]))
        every = sorted(d for q in rows for d in q["days"])
        one = worst["days"]
        if len(one) > TARGET_MAX and sum(d >= late for d in one) >= TARGET_LATE:
            n, what = len(one), "same target"
        elif len(every) > ACTION_MAX and sum(d >= late for d in every) >= ACTION_LATE:
            n, what = len(every), f"{len(rows)} targets"
        else:
            continue
        after = one[min(len(one) - 1, 2)]
        lines = [x for d, x in res["said"].get(rule, []) if d > after] \
            + [x for d, x in res["said"].get("*", []) if d > after and rule.replace("_", " ") in x.replace("_", " ")]
        out.append({"rule": rule, "type": kind, "class": worst["class"], "mode": worst["mode"], "written": kind in WRITERS, "state": label,
                    "n": n, "what": what, "a_year": round(n * 336 / days), "target": worst["target"], "reason": worst["reason"],
                    "says": Counter(lines).most_common(1)[0][0] if lines else None, "routine": kind in routine})
    return out


def harm(x: dict) -> float:
    return round(CLASS_WEIGHT.get(x["class"], 2) * MODE_WEIGHT[x["mode"]] * math.log2(1 + x["a_year"]), 1)


def gather(loops: list[dict]) -> list[dict]:
    """One row a rule and action: its worst play, and how many plays show it in which game."""
    by: dict = defaultdict(list)
    for x in loops:
        by[(x["rule"], x["type"])].append({**x, "harm": harm(x)})
    out = []
    for rows in by.values():
        top = max(rows, key=lambda x: (x["harm"], x["state"]))
        modes = Counter(x["mode"] for x in rows)
        out.append({**top, "plays": len(rows), "modes": dict(sorted(modes.items())), "states": sorted({x["state"] for x in rows}),
                    "harm": round(top["harm"] * (1 + 0.1 * (len(modes) - 1)), 1)})
    return sorted(out, key=lambda x: (x["routine"], -x["harm"], x["rule"], x["type"]))


def key_of(x: dict) -> str:
    return f"{x['rule']}/{x['type']}"


DESIGN = {"hall_crew", "stores_fields"}         # held for a week, planned for a fortnight: asked again on time by design
ROTA = {"train", "war_leisure"}                  # a squad's month of rest and its return


def _routine_types() -> set:
    brain = str(HERE.parent / "brain")
    sys.path.append(brain)
    try:
        from morning_report import ROUTINE
        return set(ROUTINE) | DESIGN
    finally:
        sys.path.remove(brain)


def replay(tree, states=None, weeks: int = 26, jobs: int = 2, plays=range(5), answers=None) -> dict:
    """All plays of all states of one tree: {"loops": [...], "crashes": [...], "plays"}. RuntimeError when one did not run."""
    if str(HERE) not in sys.path:
        sys.path.append(str(HERE))
    from replay_states import find_states
    if not (Path(tree) / "brain" / "planner.py").is_file():
        raise RuntimeError(f"{tree}: no brain/planner.py there")
    found = find_states([str(x) for x in (states or [F110 / "states"])])
    if not found:
        raise RuntimeError("no reports found")
    todo = [(label if len(found) > 1 else Path(path).name.split(".")[0], path, n) for label, path in found for n in plays]
    tmp, running, loops, crashes, bad, done = Path(tempfile.mkdtemp(prefix="dfai-answers-")), [], [], Counter(), [], 0
    slots, fro, notes = {}, {}, {}
    routine = _routine_types()
    env = {k: v for k, v in os.environ.items() if not k.startswith("DFAI_") and k not in ("APPDATA", "PYTHONPATH")}
    env.update(PYTHONHASHSEED="0", PYTHONUTF8="1", DFAI_STRATEGIST_SHADOW="0")
    try:
        while todo or running:
            while todo and len(running) < max(1, jobs):
                label, path, n = todo.pop(0)
                work = tmp / f"p{len(todo)}"
                (work / "logs").mkdir(parents=True)
                log = open(work / "out.txt", "w+", encoding="utf-8", errors="replace")
                running.append((label, n, work, log, subprocess.Popen(
                    [sys.executable, str(Path(__file__).resolve()), "--play", str(Path(tree).resolve()), path, str(n), str(weeks),
                     str(answers or F110 / "answers.json.gz"), str(work / "out.json")],
                    cwd=work, env={**env, "DFAI_LOG_DIR": str(work / "logs")}, stdout=log, stderr=subprocess.STDOUT)))
            label, n, work, log, proc = running.pop(0)
            code = proc.wait()
            log.seek(0)
            text = log.read()
            log.close()
            done += 1
            if code or not (work / "out.json").is_file():
                bad.append(f"{label} play {n}: exit {code}\n{text[-1500:]}")
                continue
            res = json.loads((work / "out.json").read_text(encoding="utf-8"))
            loops += loops_of(res, label, routine)
            crashes.update((who, words) for _, who, words in res["crashes"])
            for rule, q in res["slots"].items():
                if n == 4:
                    slots.setdefault(rule, {})[label] = {k: q[k] for k in ("asked", "went", "full", "worst")}
            for q in to_and_fro([x for x in res["sets"]], res["days"]) if n == 4 else ():
                fro.setdefault(q["object"], {**q, "states": []})["states"].append(label)
            for q in daily_notes(res["told"]) if n == 4 else ():
                notes.setdefault(shape(q["note"]), {**q, "states": []})["states"].append(label)
            shutil.rmtree(work, ignore_errors=True)
    finally:
        for *_, proc in running:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    if bad:
        raise RuntimeError("\n".join(bad))
    return {"loops": gather(loops), "crashes": [{"who": a, "error": b, "n": n} for (a, b), n in crashes.most_common()], "plays": done, "weeks": weeks,
            "slots": slots, "to_and_fro": list(fro.values()), "notes": sorted(notes.values(), key=lambda x: -len(x["states"]))}


def line(x: dict) -> str:
    how = ", ".join(f"{k} {n}" for k, n in x["modes"].items())
    return (f"{x['rule']} / {x['type']} ({x['class']}): {x['n']} times in half a year ({x['what']}) when the game answers \"{x['mode']}\""
            + ("" if x["written"] or x["mode"] == "refused" else " (no writer: the report can't show its effect)")
            + f"; {x['plays']} plays ({how}), e.g. {x['state']}; {x['target'][:160]}; why: {x['reason'][:120]}"
            + (f"; says so: {x['says'][:110]}" if x["says"] else ""))


def no_turn(got: dict) -> list[tuple]:
    """[(rule, state, row)]: over 14 looks (four weeks) on end without a slot, the longest first."""
    rows = [(rule, state, q) for rule, by in got["slots"].items() for state, q in by.items() if q["worst"] > 14]
    return sorted(rows, key=lambda x: (-x[2]["worst"], x[0], x[1]))


def against(old: dict, new: dict) -> str:
    """What the newer tree changed: loops, what is set to and fro, daily notes, and the old rules that lost their turn."""
    out = ["# Against the older tree", ""]
    a, b = ({key_of(x): x for x in g["loops"] if not x["routine"]} for g in (old, new))
    out += [f"new loop {x['harm']}: {line(x)}" for k, x in b.items() if k not in a]
    out += [f"worse loop {k}: {a[k]['n']} -> {x['n']}, {a[k]['plays']} -> {x['plays']} plays" for k, x in b.items() if k in a and x["harm"] > a[k]["harm"] + 2]
    out += ["loops gone: " + ", ".join(k for k in a if k not in b), ""]
    seen = {x["object"] for x in old["to_and_fro"]}
    out += [f"new to and fro: {x['object']} {x['a_year']} a year: {'; '.join(x['who'])}" for x in new["to_and_fro"] if x["object"] not in seen]
    seen = {shape(x["note"]) for x in old["notes"]}
    out += [f"new note again and again ({len(x['states'])} states): {x['note']}" for x in new["notes"] if shape(x["note"]) not in seen]
    for rule, by in sorted(old["slots"].items()):
        lost = []
        for state, q in by.items():
            now = new["slots"].get(rule, {}).get(state)
            if now and q["went"] and now["worst"] > max(7, 2 * q["worst"]) and now["went"] < q["went"]:
                lost.append(f"{state} went {q['went']} -> {now['went']} of {now['asked']}, waited {q['worst']} -> {now['worst']} looks")
        if lost:
            out.append(f"lost its turn: {rule}: {'; '.join(lost[:4])}" + (f" and {len(lost) - 4} more" if lost[4:] else ""))
    return "\n".join(out) + "\n"


def markdown(got: dict, top: int = 20, known=()) -> str:
    real, daily = [x for x in got["loops"] if not x["routine"]], [x for x in got["loops"] if x["routine"]]
    out = [f"# Loops of half a year: {len(real)} ({got['plays']} plays)", ""]
    out += [f"{i}. **{x['harm']}**{' (known)' if key_of(x) in known else ''} {line(x)}" for i, x in enumerate(real[:top], 1)]
    if real[top:]:
        out += ["", "Further: " + ", ".join(f"{key_of(x)} {x['harm']} ({x['mode']} {x['n']})" for x in real[top:])]
    out += ["", "Daily by design: " + ", ".join(f"{key_of(x)} {x['n']}" for x in daily)]
    out += ["", *(f"TO AND FRO {x['object']}: {x['a_year']} times a year ({len(x['states'])} states): {'; '.join(x['who'])}" for x in got["to_and_fro"])]
    out += [f"NO TURN {rule}: {q['worst']} looks on end, went {q['went']} of {q['asked']} ({state})" for rule, state, q in no_turn(got)[:40]]
    out += [f"NOTE {x['times']} times in half a year ({len(x['states'])} states): {x['note']}" for x in got["notes"]]
    out += ["", *(f"CRASH {c['who']}: {c['error']} x{c['n']}" for c in got["crashes"])]
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    if argv[:1] == ["--play"]:
        sys.path.insert(0, str(HERE))
        tree, path, number, weeks, answers, out = argv[1:]
        return play(tree, path, int(number), int(weeks), answers, out)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--tree", default=str(HERE.parent))
    ap.add_argument("--states", nargs="+")
    ap.add_argument("--weeks", type=int, default=26)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--known")
    ap.add_argument("--base", help="an older checkout, played beside this one: what the newer one changed")
    ap.add_argument("--plays", default="0,1,2,3,4")
    ap.add_argument("--write-known", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--md")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        plays = [int(x) for x in a.plays.split(",")]
        got = replay(a.tree, a.states, a.weeks, a.jobs, plays)
        old = replay(a.base, a.states, a.weeks, a.jobs, plays) if a.base else None
    except RuntimeError as e:
        print(f"REPLAY FAILED: {e}")
        return 2
    known = {}
    if a.known and Path(a.known).is_file():
        known = json.loads(Path(a.known).read_text(encoding="utf-8"))
    real = [x for x in got["loops"] if not x["routine"]]
    if a.known and a.write_known:
        Path(a.known).write_text(json.dumps({key_of(x): known.get(key_of(x), "") for x in sorted(real, key=key_of)}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    text = markdown(got, a.top, known) + ("\n" + against(old, got) if old else "")
    print(text)
    for path, body in ((a.md, text), (a.json, json.dumps(got, indent=1, ensure_ascii=False))):
        if path:
            Path(path).write_text(body, encoding="utf-8")
    fresh = [key_of(x) for x in real if key_of(x) not in known]
    print(f"{len(fresh)} loops not in the known list" + (": " + ", ".join(fresh[:30]) if a.known and fresh else ""))
    return 1 if got["crashes"] or (fresh and not a.write_known) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
