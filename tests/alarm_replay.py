"""(0.106 alarm) The 30 alarms of the 5 Dec run played through plan() and record().

tests/fixtures/f106/alarms_5dec.json, trimmed from the six forts' journals: each
alarm's own planner cycles ([game ticks, real seconds] since the raise), the
enemies on record in it ([id, name, enemy | own, first seen, killed or null]),
and `quiet`: how many cycles in a row the run itself counted with no enemy in
reach when it lowered the alarm (so when the last one could reach a dwarf).

An enemy with no death on record is never "gone" here: it is alive somewhere
once out of reach. An alarm whose raiser the run never named gets one such
enemy. Not a test file itself; run it for the table:  python tests/alarm_replay.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402,F401  (its own logs folder)
sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan, record  # noqa: E402
from planner_core import TICKS_PER_DAY, abs_tick  # noqa: E402
import features  # noqa: E402
from features import f_alarm as F  # noqa: E402
from types import SimpleNamespace  # noqa: E402

ALARMS = json.loads((ROOT / "tests/fixtures/f106/alarms_5dec.json").read_text(encoding="utf-8"))
BASE = json.loads((ROOT / "tests/fixtures/test_fort.json").read_text(encoding="utf-8"))
LOADED = "alarm" in getattr(features, "FEATURES", {})      # the loader runs note_cycle itself then
PHANTOM = 900001
T0, W0 = 100_000, 1_000_000.0


def last_reach(a: dict):
    """Ticks since the raise when the run last had an enemy in reach (None: not on record)."""
    q, c = a["quiet"], a["cycles"]
    return None if q is None else c[max(0, len(c) - 1 - q)][0]


def foes_of(a: dict) -> list:
    """[id, name, own, from, reachable until, killed at or None]"""
    end, out = a["off"], []
    for i, name, side, t0, dead in a["foes"]:
        until = dead if dead is not None else (last_reach(a) if last_reach(a) is not None else end)
        out.append([i, name, side == "own", t0, until, dead])
    if not any(f[3] < TICKS_PER_DAY for f in out):
        lr = last_reach(a)
        out.append([PHANTOM, "an enemy the run never named", False, 0, end if lr is None and not a["why"][:1].isdigit() else (lr or 0), None])
    return out


def state(a: dict, t: int, w: float, up: bool, watch: list) -> dict:
    s = copy.deepcopy(BASE)
    s["date"] = {"year": 260, "tick": T0 + t}
    s["wall_time"] = W0 + w
    s["civ_alert"], s["civ_alert_ready"], s["civ_alert_shelter"] = up, True, "ai"
    foes = foes_of(a)
    rows, mad, fate = [], [], {}
    for i, name, own, t0, until, dead in foes:
        about = t0 <= t <= until and not (dead is not None and t >= dead)
        fate[str(i)] = "dead" if dead is not None and t >= dead else "here"
        if about and own:
            mad.append({"id": i, "name": name, "changed": True})
        elif about:
            rows.append({"id": i, "name": name, "can_reach_dwarves": True, "distance_to_nearest_dwarf": 50,
                         "layer": "upper_levels", "hostile": True, "kinds": ["NightCreature"] if "Were" in name else ["Titan"] if "Titan" in name else [],
                         "great_danger": "Titan" in name or None})
    s["others_on_map"] = {"threats": rows, "threats_that_can_reach_dwarves": len(rows), "merchants": 0, "visitors": 0}
    s["hazards"] = {"fires": 0, "berserk": mad}
    s["threats"] = {}
    s["alarm_foes"] = {"watch": {str(i): fate.get(str(i), "unknown") for i in watch}, "n": len(watch), "lurk": 0}
    s.pop("_errors", None)
    return s


def play(a: dict, on: bool) -> dict:
    """The alarm played: {days up, raises, drops: [ticks], near: enemies about at a drop}."""
    cfg = {**PLANNER_CONFIG, **F.CONFIG, "alarm_on": on}
    m, up, watch = Memory(), False, []
    out = {"days": 0.0, "raises": 0, "drops": [], "alive": [], "journal": [], "ext": 0}
    last = 0
    for t, w in a["cycles"]:
        if up:
            out["days"] += (t - last) / TICKS_PER_DAY
        last = t
        s = state(a, t, w, up, watch)
        planner.note_cycle(s, m, cfg)
        if not LOADED:
            F.note_cycle(s, m, cfg)
        out["ext"] = max(out["ext"], len(json.dumps((getattr(m, "ext", None) or {}).get("alarm", {}))))
        if up and t == a["cycles"][-1][0]:
            break                               # the run lowered it here (for the thirsty, its cap or its hold)
        props, _ = plan(s, m, cfg)
        mine = []
        F.watch_rule(s, SimpleNamespace(memory=m, cfg=cfg), mine, [])
        for p in mine:
            watch = p.action["ids"]
        for p in props:
            if p.action.get("type") != "civ_alert" or p.action["on"] is up:
                continue
            record([(p, {"ok": True, "on": p.action["on"]})], s, m)
            up = p.action["on"]
            if up:
                out["raises"] += 1
            else:
                out["drops"].append(t)
                out["alive"] += [f[1] for f in foes_of(a) if f[3] <= t and f[5] is None or f[3] <= t < (f[5] or 0)]
            break
        out["journal"] += F.journal(s, m)
    return out


def main() -> None:
    tot = [0.0, 0.0, 0, 0]
    for a in ALARMS:
        o, n = play(a, False), play(a, True)
        lr = last_reach(a)
        print(f"{a['fort']} {a['date']:18} run {a['off'] / 1200:5.1f} d | old {o['days']:5.1f} d, {o['raises']} raise(s) | "
              f"new {n['days']:5.1f} d, {n['raises']} raise(s), down at {[round(x / 1200, 1) for x in n['drops']]} | last in "
              f"reach {'?' if lr is None else round(lr / 1200, 1)} | alive then: {n['alive']} | ext {n['ext']}")
        tot = [tot[0] + o["days"], tot[1] + n["days"], tot[2] + o["raises"], tot[3] + n["raises"]]
    print(f"days under alarm {tot[0]:.0f} -> {tot[1]:.0f}; raises {tot[2]} -> {tot[3]}")


if __name__ == "__main__":
    main()
