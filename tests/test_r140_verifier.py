"""(0.105.140) The independent verifier's findings on 0.105.140, each a test.

1. BLOCKER: a through stair on open cavern floor got a wall on every tile
   beside it and no door; a fort level whose only way out is the cavern was
   walled in with it (lua/ai-cavern-junctions.lua cavern_side, gate_spot);
   the brain asked for walls with citizens down in the caverns.
2. The seal's door guard outlived a map unload (an earlier save loaded).
3. Opening the seal lowered a raised drawbridge with no bridge_hold check.
4. A building destroyer's alarm ignored every alarm cap, stripped every
   alarm-off, and alarm_held didn't know it (it flapped).
5. Trait factors multiplied (one bad fight x1.5 a trait, compounding).
6. Minor: a negative lesson count, an endless attack count, a None row.

    python tests/test_r140_verifier.py
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish  # noqa: E402

import planner  # noqa: E402,F401
import planner_threats as pt  # noqa: E402
from planner_core import Memory, Proposal  # noqa: E402
from planner_core_base import TICKS_PER_DAY  # noqa: E402


def _quiet(name):
    """Another test file's fixtures, its own tests not run."""
    spec = importlib.util.spec_from_file_location(f"_{name}", ROOT / "tests" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    real = harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


g5 = _quiet("test_r140_g5")
g7 = _quiet("test_r140_g7")
T, py = g5.T, g5.py


# --- 1. the cavern side of a through stair ----------------------------------------------

@test("p_side: a fort level (z128) whose only way out is a stair up to the cavern floor: no wall, door or hatch "
      "(left an open way, said why)")
def _():
    lua, w = g5.world()
    w.cavern(110, 126, 120, 132, 137, 145)
    for z in range(128, 138):
        w.set(118, 126, z, "STAIR_UPDOWN", False, 1)
    w.set(118, 126, 128, "STAIR_UP", False, 1)
    w.set(118, 126, 138, "EMPTY", True, 0)
    w.floor(114, 122, 120, 124, 128)
    w.set(118, 125, 128, "FLOOR", False, 1)
    jt = T(lua, {"x": 118, "y": 126, "z": 137, "kind": "stair", "shape": "STAIR_UPDOWN",
                 "cave": {"x": 117, "y": 126, "z": 137, "shape": "FLOOR"}})
    spot, why, _ = w.env.gate_spot(w.read, w.bldg, jt, True, T(lua, [132, 145]))
    assert spot is None and "only through the cavern" in why, why
    assert py(jt.gates) == [] and jt.uncovered >= 1, py(jt.gates)


def open_floor(w):
    """A stair x50 y50 from z100 up to z130 (fort floors at both ends) through Cavern2 (z110-120), its floor at
    z115 open all round (x40-60 y40-60)."""
    for x in range(40, 61):
        for y in range(40, 61):
            w.set(x, y, 115, "FLOOR", True, 1)
            for z in range(116, 121):
                w.set(x, y, z, "EMPTY", True, 0)
    for z in range(100, 131):
        w.set(50, 50, z, "STAIR_UPDOWN", False, 1)
    w.set(50, 50, 100, "STAIR_UP", False, 1)
    w.set(50, 50, 130, "STAIR_DOWN", False, 1)
    w.floor(45, 49, 45, 55, 100)
    w.floor(51, 55, 45, 55, 130)
    return {"name": "Cavern2", "z_top": 120, "z_bottom": 110, "open_at": {"x": 49, "y": 50, "z": 115}}


CITS = [{"x": 53, "y": 50, "z": 130}, {"x": 54, "y": 51, "z": 130}, {"x": 46, "y": 50, "z": 100}]


@test("open cavern floor round a through stair: 7 walls and one orthogonal door (its side walls first, the door "
      "waits for one); the brain asks the walls first, then the door")
def _():
    lua, w = g5.world()
    w.env.SIDE_DOOR = True        # 0.105.140's door a level (off since the forgotten-beast round)
    row = open_floor(w)
    js, _ = g5.find(lua, w, row, CITS)
    j = [j for j in js if j["kind"] == "stair"][0]
    assert j["through"] is True, j
    gs = j["gates"]
    doors = [g for g in gs if g["build"] == "door"]
    assert len(gs) == 8 and len(doors) == 1, gs
    d = doors[0]
    assert (d["x"] == 50) != (d["y"] == 50), d                     # orthogonal to the stair
    assert gs[-1] is d or gs[-1] == d, gs                          # after the walls
    assert d.get("waits") is True, d
    st = py(lua.eval("function(e) return e.JSTATE['Cavern2'].found[1].gates end")(w.env))
    needs = [g for g in st if g["build"] == "door"][0]["needs"]
    assert needs and all((n["x"], n["y"]) != (50, 50) for n in needs), needs
    import planner_cavern_junctions as PCJ
    s = {"deep": {"caverns": [{"name": "Cavern2", "open": True, "junctions": js}]},
         "entrances": {"parts": {"doors": 2}}, "stocks": {"blocks": 30}, "orders": []}
    asked = []
    for i in range(12):
        props = []
        if not PCJ.junction_gates(s, props, []):
            break
        a = props[0].action
        asked.append(a["build"])
        if a["build"] == "wall":
            w.set(a["x"], a["y"], a["z"], "WALL", True, 0)
        else:
            w.builds[w.k(a["x"], a["y"], a["z"])] = "Door"
        js, _ = g5.find(lua, w, row, CITS, now=1001 + i)
        s["deep"]["caverns"][0]["junctions"] = js
    assert asked.count("door") == 1 and asked.count("wall") == 7, asked
    first_door = asked.index("door")
    assert first_door > 0, asked
    # the door came once a wall it stands on was up
    walled = {(n["x"], n["y"]) for n in needs}
    assert any(w.read(x, y, 115).tt == "WALL" for x, y in walled)


@test("a level with no orthogonal tile that can take a door: no walls on that level at all (left open, said why)")
def _():
    lua, w = g5.world()
    w.env.SIDE_DOOR = True        # 0.105.140's door a level (off since the forgotten-beast round)
    row = open_floor(w)
    for x, y in ((50, 49), (50, 51), (49, 50), (51, 50)):
        w.set(x, y, 115, "RAMP", True, 1)         # the orthogonal tiles take nothing
    js, _ = g5.find(lua, w, row, CITS)
    j = [j for j in js if j["kind"] == "stair"][0]
    assert not [g for g in j["gates"] if g["z"] == 115], j["gates"]
    assert j["uncovered"] >= 8, j


@test("a fort hall under the cavern's stair reached ONLY through the cavern: no hatch on the two-step stair; "
      "with its own way up past the cavern: the hatch, as before")
def _():
    lua, w = g5.world()
    w.floor(110, 126, 120, 132, 136)
    w.set(118, 126, 136, "STAIR_UP", False, 1)
    w.cavern(110, 126, 120, 132, 137, 145)
    w.set(118, 126, 137, "STAIR_DOWN", True, 1)
    row = {"name": "Cavern1", "z_top": 145, "z_bottom": 132, "open_at": {"x": 118, "y": 126, "z": 137}}
    js, _ = g5.find(lua, w, row, g5.CITS_HIGH)
    st = [j for j in js if j["kind"] == "stair"][0]
    assert st.get("gate") is None and "only through the" in st["why"], st
    lua, w = g5.world()
    row = g5.fort_a_hall(w)
    js, _ = g5.find(lua, w, row, g5.CITS_HIGH)
    st = [j for j in js if j["kind"] == "stair"][0]
    assert st["gate"] == {"x": 118, "y": 126, "z": 137, "build": "hatch"}, st


@test("the brain builds no wall, door or hatch at a junction while citizens are in the caverns (parts still "
      "ordered); once they are up, it does")
def _():
    lua, w = g5.world()
    row = g5.through(w)
    js, _ = g5.find(lua, w, row, g5.CITS_T)
    import planner_cavern_junctions as PCJ
    s = {"deep": {"caverns": [{"name": "Cavern2", "open": True, "junctions": js}]},
         "entrances": {"parts": {"doors": 2}}, "stocks": {"blocks": 30}, "orders": [],
         "threats": {"cavern_citizens": {"n": 2, "list": [{"id": 1}, {"id": 2}]}}}
    props, notes = [], []
    assert PCJ.junction_gates(s, props, notes) is False and not props, props
    assert any("in the caverns" in n for n in notes), notes
    s["threats"]["cavern_citizens"] = {"n": 0, "list": [{"id": 4}]}       # the list says one
    props = []
    assert PCJ.junction_gates(s, props, []) is False and not props
    s["threats"]["cavern_citizens"] = {"n": 0, "list": []}
    props = []
    assert PCJ.junction_gates(s, props, []) and props[0].action["type"] == "build_gate_doors"
    # no parts: ordered all the same while they are down
    s["threats"]["cavern_citizens"] = {"n": 1, "list": []}
    s["stocks"] = {"blocks": 0, "boulders": 0}
    props = []
    assert PCJ.junction_gates(s, props, []) and props[0].action["type"] == "work_order"


# --- 2, 3. the seal's doors and bridges -------------------------------------------------------

@test("p_door 1: a map unloaded (an earlier save next): the seal's door guard is let go; the watcher's beat with "
      "no seal on record empties it too; the gate may unlock the door")
def _():
    L, E = g7.lua_rig()
    g7.place(L, E, [g7.HOME, g7.BEAST])
    door = E.G.tiles["111,154,134"]
    r = g7.seal(L, E)
    assert r.ok and r.locked == 1
    U = E.reqscript("ai-util")
    assert U.seal_door_guard().held == 1
    for _k, fn in E.dfhack.onStateChange.items():
        fn("unloaded")
    assert U.seal_door_guard().held == 0
    # the beat alone (no unload seen): the guard set from the save's record, none
    r = g7.seal(L, E)
    assert U.seal_door_guard().held == 1
    E.G.saved = L.table_from({})
    beat = E.seal_watch_beat()
    assert beat.skipped == "no seal on record", dict(beat)
    assert U.seal_door_guard().held == 0
    door.door_flags.forbidden = True
    changed, ok = U.lock_door(door, False, "gate")
    assert changed is True and ok is True


@test("p_door 2: the seal opened with a dwarf where its raised drawbridge comes down: not lowered (bridge_hold "
      "asked), kept on record, lowered at the next open once clear")
def _():
    L, E = g7.lua_rig()
    g7.place(L, E, [g7.HOME, g7.BEAST])
    br = L.table_from({"id": 700, "lever": 118, "jobs": L.table_from([]),
                       "gate_flags": L.table_from({"raised": False, "raising": False})})
    E.G.tiles["113,154,134"] = br
    E.G.entrances[1] = g7.T(L, {"id": 1, "kind": "cavern", "equipment": [{"id": 609, "kind": "door"}],
                                "outer": [{"id": 700, "kind": "bridge", "lever_id": 118}]})
    g7.seal(L, E, {"destroyer": "Crawledace"})
    assert br.gate_flags.raised is True
    calls = []
    E.G.mods["ai-gates"].bridge_hold = lambda b, close: (calls.append(close), True)[1]
    r = E.seal_cavern("all caverns", T(L, []), True, False)
    assert r.ok and br.gate_flags.raised is True and calls == [False], (dict(r), calls)
    assert r.bridges_held is True
    rec = E.G.saved  # the record keeps the bridge
    d = E.load_state()
    assert d.sealed["all caverns"] is not None and d.sealed["all caverns"].raised["700"] == 118
    assert E.reqscript("ai-util").seal_door_guard().held == 0        # its doors let go
    E.G.mods["ai-gates"].bridge_hold = lambda b, close: False
    r = E.seal_cavern("all caverns", T(L, []), True, False)
    assert r.ok and br.gate_flags.raised is False and not r.bridges_held, dict(r)
    assert E.load_state().sealed["all caverns"] is None
    del rec


# --- 4. the destroyer's alarm -----------------------------------------------------------------

def _alarm_fort(day, alert):
    s = copy.deepcopy(g7.BASE)
    s["map"]["elevation_offset"] = -100
    s["others_on_map"] = {"threats": [{"id": 1, "name": "Beast", "destroyer": True, "distance_to_nearest_dwarf": 35,
                                       "layer": "Cavern1", "kinds": ["ForgottenBeast"]}],
                          "threats_that_can_reach_dwarves": 0}
    sealed = {k: {"doors": 1, "days": 60, "holds": False, "destroyer": "Beast"} for k in ("Cavern1", "all caverns")}
    s["threats"] = {"sealed": sealed, "openings": {"list": [dict(g7.DOOR, locked=True, sealed=True)], "n": 1},
                    "cavern_citizens": {"n": 0, "list": []}}
    s["deep"] = {"caverns": [dict(g7.C1)], "dangers": [{"id": 1, "name": "Beast", "kind": "forgotten beast",
                                                         "layer": "Cavern1"}], "unseen": [], "cursed": []}
    s["civ_alert"], s["civ_alert_ready"] = alert, True
    s["date"]["year"], s["date"]["tick"] = 100 + day // 336, (day % 336) * TICKS_PER_DAY
    return s


@test("p_alarm: a building destroyer holds the alarm seal_destroyer_alarm_days (3) at most: then the usual "
      "let-down stands; alarm_held says it within the cap, not after; gone, the count goes")
def _():
    m = Memory()
    out = {}
    for day in (0, 1, 3, 10, 60):
        s = _alarm_fort(day, True)
        props = [Proposal("x", {"type": "civ_alert", "on": False}, "lift", 0)]
        notes = []
        pt._cavern_beasts(s, pt.PLANNER_CONFIG, m, s["threats"], pt.threat_rules_of(s), props, notes)
        out[day] = [p.action for p in props if p.action.get("type") == "civ_alert"]
        held = pt.alarm_held(s, m, dict(pt.PLANNER_CONFIG))
        if day < 3:
            assert out[day] == [] and "breaks buildings" in held, (day, out[day], held)
        else:
            assert out[day] == [{"type": "civ_alert", "on": False}], (day, out[day])
            assert "breaks buildings" not in held, (day, held)
            assert any("no longer holds the alarm" in n for n in notes), notes
    assert isinstance(m.cavern_alarm.get("wrecker"), int)
    s = _alarm_fort(61, True)
    s["others_on_map"]["threats"] = []
    s["deep"]["dangers"] = []
    pt._cavern_beasts(s, pt.PLANNER_CONFIG, m, s["threats"], pt.threat_rules_of(s), [], [])
    assert "wrecker" not in m.cavern_alarm, m.cavern_alarm
    # a fresh one: the alarm sounded at once again
    s = _alarm_fort(62, False)
    props = []
    pt._cavern_beasts(s, pt.PLANNER_CONFIG, m, s["threats"], pt.threat_rules_of(s), props, [])
    assert {"type": "civ_alert", "on": True} in [p.action for p in props], props


# --- 5, 6. the learned factor and the matchup ------------------------------------------------

@test("learned_factor: four traits after one bad fight about x1.17 (was 1.85), after fifty at most 4 (was 50); "
      "after many good ones floored at 0.5; a called-off kind lesson above 4 kept")
def _():
    import planner_beast_factor as bf
    t = {"facts": True, "strength": 1000, "webs": True, "attacks": {"venom": "kill"}, "breath": ["fire"],
         "kinds": ["ForgottenBeast"]}
    assert len(bf.fight_traits(t)) == 4
    f = {"beasts": [["ForgottenBeast", bf.fight_traits(t)]]}
    ff = {}
    bf.learn_fight(ff, f, True)
    assert 1.1 < bf.learned_factor(ff, t) < 1.2, bf.learned_factor(ff, t)
    for _i in range(49):
        bf.learn_fight(ff, f, True)
    assert 3.5 < bf.learned_factor(ff, t) <= 4.0, bf.learned_factor(ff, t)
    for _i in range(300):
        bf.learn_fight(ff, f, False)
    assert bf.learned_factor(ff, t) >= 0.5
    # one bad trait among weak ones: the worst lesson counts (not cancelled out)
    ff = {"ForgottenBeast|venom:kill": 2.25, "ForgottenBeast|venom:kill#n": 2.0,
          "ForgottenBeast|str:mid": 0.5, "ForgottenBeast|str:mid#n": 10.0}
    t2 = {"facts": True, "strength": 1000, "attacks": {"venom": "kill"}, "kinds": ["ForgottenBeast"]}
    assert abs(bf.learned_factor(ff, t2) - 1.625) < 0.01, bf.learned_factor(ff, t2)
    # a called-off fight's kind lesson (up to FIGHT_FACTOR_MAX) is not cut to 4
    ff = {"ForgottenBeast": 9.0}
    assert bf.learned_factor(ff, t2) == 9.0
    assert bf.learned_factor(ff, {"kinds": ["ForgottenBeast"]}) == 9.0


@test("minor: a negative lesson count, a None row, an endless or nan attack count or strength: no crash")
def _():
    import planner_beast_factor as bf
    import planner_matchup as pm
    t = {"facts": True, "strength": 1000, "kinds": ["ForgottenBeast"]}
    assert bf.learned_factor({"ForgottenBeast": 0.4, "ForgottenBeast#n": -2}, t) == 1.0
    assert bf.learned_factor({"ForgottenBeast|str:mid": 3, "ForgottenBeast|str:mid#n": -2}, t) == 1.0
    assert bf.learned_factor({}, None) == 1.0
    assert bf.learned_factor(None, None) == 1.0
    for att in ({"main": float("inf")}, {"main": 1e308, "edge": 1e308}, {"main": float("nan"), "edge": float("inf")}):
        m, _why = pm.facts_mult({"facts": True, "facts_v": 2, "attacks": att})
        assert m == m and m < 100, (att, m)
    for st in (float("inf"), float("nan")):
        m, _why = pm.facts_mult({"facts": True, "facts_v": 2, "strength": st})
        assert m == 1.0, (st, m)
    assert pm.MAIN_MAX >= 1


@test("files compile under Lua 5.3, under 60 KB")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime()
    chk = L.eval('function(s) local f, e = load(s, "b", "t", {}) return e end')
    for f in ("ai-cavern-junctions.lua", "ai-util-doors.lua", "ai-threats-seal.lua"):
        s = (ROOT / "lua" / f).read_text(encoding="utf-8")
        assert chk(s) is None, f
        assert len(s.encode("utf-8")) < 60 * 1024, (f, len(s))


if __name__ == "__main__":
    finish()
