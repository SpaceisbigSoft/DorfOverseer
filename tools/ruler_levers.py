"""Throwaway probe for docs/ruler-catalog.md: which lever moves the plan?

    python tools/ruler_levers.py --reports <folder with */states/*.json> --out out.json [--only a,b] [--jobs 2]

Every saved report is planned with nothing pushed (the base) and once more per
lever, over CYCLES cycles (the report as saved; a day later; a week later; a month
later), each time from the same cold memory that holds only the fort's own culture and
map plan (its last memory.json, without the season's choice and the dated records).
Every selected action is answered "ok"; the fort itself never changes in between.
So this shows what the PLANNER would propose and send, not what the dwarves would do.

Per lever: in how many reports the proposed set changes, the selected set changes,
other building work (start_project / build_blueprint) is selected, the thing the lever
is for is selected where the base did not select it, and in how many a survival or
defence step the base selected is no longer selected (LOST: must stay near 0).
Reads only; no game. Not imported by anything in brain/.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
STEPS = [(0, 0), (1, 15), (7, 400), (28, 400)]
DROP = ("season_choice", "season_done", "season_past", "season_retry", "growth_levels", "design")

PRESETS = {     # lua/ai-overseer-settings.lua BUILTIN_PRESETS and their level switches
    "War-hold": (dict(militarism=124, fortification=120, caution=60, engineering=60, justice=80, deference=40,
                      outsiders=-80, grandeur=-40, welfare=-40, piety=-30, spacing=-60, mining=40, wonder=-30), {"garden": False}),
    "Monastery": (dict(piety=150, welfare=80, outsiders=60, grandeur=60, craftsmanship=40, militarism=-60, justice=-60,
                       greed=-60, trade=-30, industriousness=-20, size=-50, wonder=20),
                  {"barracks": False, "archery": False, "jail": False}),
    "Merchant city": (dict(trade=120, greed=80, outsiders=100, craftsmanship=60, stockpile=40, growth=60, surface=40,
                           deference=40, size=50, militarism=25, wonder=50), {}),
    "Hermit hold": (dict(outsiders=-150, trade=-100, growth=-60, caution=60, surface=-60, fortification=100,
                         deference=-60, greed=40, stockpile=60, wonder=10), {}),
    "Deep mine": (dict(mining=150, verticality=120, surface=-100, engineering=60, industriousness=60, caution=-40,
                       spacing=-30, agriculture=-20, militarism=45, wonder=-20), {"garden": False}),
    "Garden fort": (dict(agriculture=120, husbandry=80, surface=80, welfare=40, grandeur=40, piety=20, mining=-60,
                         militarism=-30, wonder=40), {"archery": False}),
}
HALLS = ("tavern", "library", "temple", "garden", "great hall", "memorial", "barracks", "archery", "jail")
QUIRKS = ("mead_hall", "scholars_hold", "ancestor_halls", "legend_proud", "communal", "forge_born")
STEER = {       # an undertaking's own rules, raised together
    "build": ("build", "homes_dig", "homes_temple", "homes_tavern"),
    "arms": ("arms", "arms_kit", "arms_forge", "smelt", "steel", "gear_fix", "anvil"),
    "bolts": ("bolts", "quivers", "quivers_order", "bolts_order", "crossbow_shop", "arms_bolts"),
    "clothes": ("comfort", "minds_cloth", "cloth", "clothes", "wool", "leather", "fibre", "tan"),
    "display": ("artifact_show", "artifact_display", "artifact_furniture", "artifact_pedestals"),
    "nobles": ("noble_rooms", "noble_value", "noble_demands"),
    "benches": ("bottleneck", "needs_shops", "industry", "bench", "benches", "capacity"),
    "hospital": ("hospital_stock", "hospital", "kiln", "plaster", "soap", "powder"),
    "links": ("feeder", "barrows", "feeder_link", "feeder_pile", "pile_barrows", "hauling", "bins"),
    "engrave": ("polish", "engrave", "noble_value"),
    "trade": ("goods", "idle_crafts", "encrust", "gem_cutting", "needs_trinkets", "trade_goods"),
    "contact": ("contact", "mission", "messenger"),
}


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def fort_of(path) -> str:
    """The nearest folder so named: the code (and the tests' temp folder beside it) may itself lie in a DF-AI folder."""
    return next((x for x in reversed(Path(path).parts) if x.startswith("DF-AI")), "?")


def own_culture(path) -> dict:
    """{culture, atlas} from the fort's last memory.json beside the states."""
    f = Path(path).parent.parent / "memory.json"
    try:
        d = {}
        for v in read(f)["kinds"].values():
            d.update(json.loads(v)["data"])
        c = {k: v for k, v in (d.get("culture") or {}).items() if k not in DROP}
        return {"culture": c, "atlas": d.get("atlas") or {}}
    except Exception:  # noqa: BLE001
        return {"culture": {}, "atlas": {}}


def levers() -> dict:
    """name -> {"mem"|"state"|"cfg"|"props": fn, "target": fn(action) or None}"""
    import season
    from planner_core_base import ADJUST_BOUNDS
    from planner_core import PLANNER_CONFIG, Proposal, abs_tick
    out = {"base": {}}

    def kind_is(k):
        def f(rule, a):
            if a.get("type") != "start_project":
                return False
            return (a.get("set_piece") or a.get("kind")) == k
        return f

    for k in HALLS:
        def mem(m, s, k=k):
            season.apply({"choice": f"raise:{k}"}, s, m)
        out[f"raise:{k}"] = {"mem": mem, "target": kind_is(k)}
    for k, (lo, hi) in ADJUST_BOUNDS.items():
        for word, v in (("low", lo), ("high", hi)):
            out[f"adjust:{k}={word}"] = {"mem": lambda m, s, k=k, v=v: m.adjust.update({k: v})}
    for k in season.FOCUS:
        out[f"focus:{k}"] = {"mem": lambda m, s, k=k: season.apply({"choice": f"focus:{k}"}, s, m)}
    for name, rules in STEER.items():
        def mem(m, s, rules=rules):
            until = abs_tick(s) + 84 * 1200
            m.steer = {r: {"mode": "raise", "until": until, "why": "probe"} for r in rules}
        out[f"steer:{name}"] = {"mem": mem, "target": lambda rule, a, rules=rules: rule in rules}
    out["steer:hold build"] = {"mem": lambda m, s: m.steer.update(
        {"build": {"mode": "hold", "until": abs_tick(s) + 14 * 1200, "why": "probe"}})}
    out["slots:+1 action"] = {"cfg": lambda c: dict(c, max_actions_per_cycle=c["max_actions_per_cycle"] + 1)}
    out["slots:+3 actions"] = {"cfg": lambda c: dict(c, max_actions_per_cycle=c["max_actions_per_cycle"] + 3)}

    def more_open(s):
        pr = s.get("projects")
        if isinstance(pr, dict):
            pr["max_open"] = (pr.get("max_open") or 2) + 1
    out["slots:+1 building project"] = {"state": more_open}
    for q in QUIRKS:
        def mem(m, s, q=q):
            m.culture["quirks"] = dict(m.culture.get("quirks") or {}, **{q: {"year": 250, "why": "probe"}})
        out[f"quirk:{q}"] = {"mem": mem}
    for name, (traits, levels) in PRESETS.items():
        def st(s, traits=traits, levels=levels):
            se = s.setdefault("settings", {})
            se["traits"] = dict(traits)
            se["preset"] = "probe"
            se["levels"] = dict({k: True for k in (se.get("levels") or {})}, **levels)
            se["extreme"] = [k for k, v in traits.items() if abs(v) > 100]
        out[f"preset:{name}"] = {"state": st}

    def one_slider(k, v):
        def st(s):
            se = s.setdefault("settings", {})
            se["traits"] = dict(se.get("traits") or {}, **{k: v})
        return st
    for k in ("grandeur", "piety", "craftsmanship", "trade", "welfare", "size", "spacing", "verticality", "mining"):
        out[f"slider:{k}=100"] = {"state": one_slider(k, 100)}

    def lang(m, s):
        from culture import apply_style, check_style
        ok, _ = check_style({"hall": "rounded", "palette": "light", "statues": 3, "smooth": 2})
        apply_style(m.culture, ok, dict((s.get("settings") or {}).get("traits") or {}))
    out["style:other language"] = {"mem": lang}
    for w in ("great_hall", "necropolis", "god_hall", "descent"):
        def mem(m, s, w=w):
            m.culture["_probe_landmark"] = w
        out[f"landmark:{w}"] = {"mem": mem, "landmark": w,
                                "target": lambda rule, a: rule == "landmark" or a.get("type") in
                                ("blueprint_sites", "build_blueprint")}
    # a lease's own push: the wanted hall itself proposed (not left to the ladder), priority 1
    sizes = {"tavern": {"tables": 8}, "library": {"bookcases": 6}, "temple": {"size": "shrine"},
             "garden": {"name": "Probe"}, "barracks": {"beds": 10}, "archery": {"lanes": 2, "length": 12},
             "jail": {"cells": 3}, "dining": {"tables": 20}}
    for k, extra in sizes.items():
        def push(props, s, k=k, extra=extra):
            pr = s.get("projects") or {}
            op = [p for p in pr.get("open") or [] if isinstance(p, dict)]
            if len(op) >= (pr.get("max_open") or 2) or any(p.get("kind") == k for p in op):
                return props             # the game's own limit: "already 2 unfinished building projects"
            keep = [p for p in props if not (p.rule == "build" and p.action.get("type") == "start_project"
                                             and not p.action.get("urgent"))]
            return keep + [Proposal("build", dict({"type": "start_project", "kind": k}, **extra), "probe: a lease", 1)]
        out[f"lease:{k}"] = {"props": push, "target": kind_is(k)}
    # the same push with a building place and an action slot of its own (beside the fort's, nothing dropped)
    for k in ("library", "jail", "barracks"):
        def push(props, s, k=k):
            op = [p for p in (s.get("projects") or {}).get("open") or [] if isinstance(p, dict)]
            if any(p.get("kind") == k for p in op):
                return props
            return props + [Proposal("build", dict({"type": "start_project", "kind": k, "urgent": True}, **sizes[k]),
                                     "probe: a lease with its own place", 9)]
        out[f"lease own place:{k}"] = {"props": push, "target": kind_is(k)}
        out[f"lease own place + 1 action:{k}"] = {"props": push, "target": kind_is(k), "cfg": lambda c: dict(
            c, max_actions_per_cycle=c["max_actions_per_cycle"] + 1)}
    # five stances of a season, each only sliders (+-60 on top of the fort's own), numbers and a hall first
    stances = {
        "build": (dict(grandeur=60, craftsmanship=40, mining=30), {"blocks_per_dwarf": 10}, None),
        "arm": (dict(militarism=60, fortification=40), {}, "barracks"),
        "craft": (dict(craftsmanship=60, trade=60, industriousness=40), {"idle_share": 0.2}, None),
        "comfort": (dict(welfare=80, militarism=-40), {"meals_per_dwarf": 12, "drink_per_dwarf": 15}, "tavern"),
        "grow": (dict(growth=80, agriculture=60), {"meals_per_dwarf": 12}, None),
    }
    for name, (move, adj, hall) in stances.items():
        def st(s, move=move):
            se = s.setdefault("settings", {})
            t = dict(se.get("traits") or {})
            for k, v in move.items():
                t[k] = max(-200, min(200, (t.get(k) or 0) + v))
            se["traits"] = t

        def mem(m, s, adj=adj, hall=hall):
            m.adjust.update(adj)
            if hall:
                season.apply({"choice": f"raise:{hall}"}, s, m)
        out[f"stance:{name}"] = {"state": st, "mem": mem}
        out[f"stance:{name} (sliders only)"] = {"state": st}
    del PLANNER_CONFIG
    return out


def plain(a: dict) -> str:
    """The action without its looks and numbers that only follow from the report's clock."""
    return json.dumps({k: v for k, v in a.items() if k not in ("style", "reason")}, sort_keys=True, default=str)


def worker(listing, names, out):
    clock = [1_800_000_000.0]
    time.time = lambda: clock[0]
    time.monotonic = time.perf_counter = lambda: clock[0] - 1_799_000_000.0
    time.sleep = lambda s=0: None
    import random

    import hold_classes
    import planner
    import planner_design
    from planner_core import PLANNER_CONFIG, Memory
    from planner_core_base import effective_config
    from replay_states import later
    lv = levers()
    names = names or list(lv)
    real_wish = planner_design._wish
    res = {}
    for path in read(listing):
        own = own_culture(path)
        for name in names:
            L = lv[name]
            random.seed(0)
            clock[0] = 1_800_000_000.0
            m = Memory()
            m.culture = copy.deepcopy(own["culture"])
            m.atlas = copy.deepcopy(own["atlas"])
            planner_design._wish = ((lambda *a, w=L["landmark"], **k: {"kind": w, "for": None, "words": None})
                                    if L.get("landmark") else real_wish)
            rows, days = [], 0
            for c, (dd, ds) in enumerate(STEPS):
                days += dd
                clock[0] += ds
                s = later(read(path), days)
                if L.get("state"):
                    L["state"](s)
                if c == 0 and L.get("mem"):
                    L["mem"](m, s)
                try:
                    planner.note_cycle(s, m)
                except Exception as e:  # noqa: BLE001
                    rows.append({"crash": f"note_cycle {type(e).__name__}: {e}"[:160]})
                cfg = effective_config(m.adjust, PLANNER_CONFIG)
                if L.get("cfg"):
                    cfg = L["cfg"](cfg)
                props, notes = planner.plan(s, m, cfg)
                if L.get("props"):
                    props = L["props"](props, s)
                pro = [[p.rule, p.action.get("type"), plain(p.action), json.dumps(p.action.get("style"), sort_keys=True),
                        hold_classes.step_class(p) or "?"] for p in props]
                allowed, held = planner.select(props, s, m, cfg)
                sel = [[p.rule, p.action.get("type"), plain(p.action), json.dumps(p.action.get("style"), sort_keys=True),
                        hold_classes.step_class(p) or "?"] for p in allowed]
                planner.record([(p, {"ok": True}) for p in allowed], s, m)
                hit = None
                if L.get("target"):
                    hit = [bool(any(L["target"](p[0], json.loads(p[2])) for p in pro)),
                           bool(any(L["target"](p[0], json.loads(p[2])) for p in sel))]
                lad = [n for n in notes if isinstance(n, str) and n.startswith("next level by the fort's temperament")]
                rows.append({"pro": pro, "sel": sel, "hit": hit, "ladder": lad[:1],
                             "limit": sum("action limit" in str(h) for h in held), "held": [str(h)[:90] for h in held],
                             "style": None})
            res.setdefault(name, {})[path] = rows
    planner_design._wish = real_wish
    Path(out).write_text(json.dumps(res), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports")
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--worker")
    a = ap.parse_args()
    names = [x for x in a.only.split(",") if x]
    if a.worker:
        return worker(a.worker, names, a.out)
    files = sorted(str(p) for p in Path(a.reports).rglob("states/*.json"))
    tmp = Path(tempfile.mkdtemp(prefix="ruler-levers-"))
    procs = []
    for i in range(a.jobs):
        (tmp / f"l{i}.json").write_text(json.dumps(files[i::a.jobs]))
        (tmp / f"logs{i}").mkdir()
        env = dict(os.environ, PYTHONHASHSEED="0", DFAI_LOG_DIR=str(tmp / f"logs{i}"), DFAI_STRATEGIST_SHADOW="0")
        procs.append(subprocess.Popen([sys.executable, __file__, "--worker", str(tmp / f"l{i}.json"), "--only", a.only,
                                       "--out", str(tmp / f"o{i}.json")], env=env, cwd=tmp))
    if any(p.wait() for p in procs):
        raise SystemExit("a worker failed")
    res = defaultdict(dict)
    for i in range(a.jobs):
        for k, v in read(tmp / f"o{i}.json").items():
            res[k].update(v)
    Path(a.out).write_text(json.dumps(res))
    table(res)


def _set(rows, what, i=2):
    return {(r[0], r[i]) for c in rows if what in c for r in c[what]}


def table(res):
    base = res["base"]
    n = len(base)
    print(f"{n} reports, {len(STEPS)} cycles each")
    print("lever | proposed changes | selected changes | other building work selected | style only | "
          "target selected (base) -> (lever) | LOST survival/defence")
    works = ("start_project", "build_blueprint")
    for name, by in res.items():
        if name == "base":
            continue
        c = Counter()
        for path, rows in by.items():
            b = base[path]
            bp, lp, bs, ls = _set(b, "pro"), _set(rows, "pro"), _set(b, "sel"), _set(rows, "sel")
            c["pro"] += bp != lp
            c["sel"] += bs != ls

            def bw(x):
                return {(json.loads(j).get("kind"), json.loads(j).get("set_piece")) for r, j in x
                        if json.loads(j).get("type") in works}
            c["work"] += bw(bs) != bw(ls)
            st = [[r[3] for cy in rr if "pro" in cy for r in cy["pro"] if r[1] == "start_project"] for rr in (b, rows)]
            c["style"] += st[0] != st[1] and bp == lp
            c["hit"] += any((cy.get("hit") or [0, 0])[1] for cy in rows)
            surv = {(r[0], r[1]) for cy in b if "sel" in cy for r in cy["sel"] if r[4] in ("survival", "defence")}
            now = {(r[0], r[1]) for cy in rows if "sel" in cy for r in cy["sel"]}
            c["lost"] += bool(surv - now)
        L = levers()[name]
        bh = "-"
        if L.get("target"):
            bh = sum(any(L["target"](r, json.loads(j)) for r, j in _set(b, "sel")) for b in base.values())
        print(f"{name} | {c['pro']} | {c['sel']} | {c['work']} | {c['style']} | {bh} -> "
              f"{c['hit'] if L.get('target') else '-'} | {c['lost']}")
    print(Counter(re.sub(r"\d+", "#", x["crash"]) for by in res.values() for rows in by.values() for x in rows
                  if "crash" in x).most_common(5))


if __name__ == "__main__":
    main()
