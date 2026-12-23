"""(0.107.4) The outside review of 23 Dec 2026 on the merged water code: a cavern well
placed without a safety verdict, a cistern filled over a miner nobody could look for, a
winter cistern caught by the ice at 0-2/7 that held every other source back, a drained
cistern with no lever counted as water, a brook reaching past the 60 tiles, a hospital
whose zone was not taken, a stalled chamber job, a replacement that was never saved; and
the winter water rule digging into the caverns while enemies shut the fort in.

    python tests/test_1074_review_water.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import make_test, test as plain_test, finish, need_lua, skip  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
import planner_ice  # noqa: E402
import planner_wells  # noqa: E402
import planner_wells_caverns as WC  # noqa: E402
import planner_wells_water as WW  # noqa: E402
import planner_wells_winter as W2  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except Exception:  # noqa: BLE001
    LuaRuntime = None


def fort(**over):
    """A grown fort of 60 with soldiers, a brook that freezes, Cavern1 found, no well: moonstone."""
    s = {"date": {"year": 250, "tick": 310000, "season": "winter", "month": "Moonstone"}, "_errors": {},
         "settings": {"traits": {}, "rules": {}}, "dwarves": {"total": 60, "needs_medical_care": 0},
         "society": {}, "stocks": {"drink": 900, "wood": 50}, "supplies": {"buckets": 3},
         "buildings": {"other": {}, "zones": {}}, "projects": {"open": [], "max_open": 3},
         "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
         "env_hazards": {"frost": {"surface_temp": 9990, "freezing": True, "wells": [], "zones": []}},
         "deep": {"dangers": []},
         "water": {"middle": {"x": 100, "y": 100, "z_low": 90, "z_high": 100},
                   "bodies": [{"kind": "surface", "z2": 100, "nearest": {"x": 120, "y": 100, "z": 100, "d": 20}},
                              {"kind": "cavern", "z2": 60, "nearest": {"x": 100, "y": 105, "z": 60, "d": 5}}]}}
    s.update(over)
    return s


def winter(s, m=None):
    p, n = [], []
    planner_wells._winter_water_rule(s, m or Memory(), CFG, p, n, {})
    return [x.action for x in p], n


def filling(depth):
    return {"id": 9, "kind": "well", "phase": "dig", "summary": {"filled": True, "well": 1},
            "filling": {"depth": depth, "days": 20, "tiles": 3, "x": 108, "y": 157, "z": 90}}


SHUT = {"known": True, "open": False}
GOBLIN = {"id": 5, "name": "a goblin", "invader": True, "can_reach_dwarves": False, "layer": "upper_levels"}


def shut_in(s):
    s["way_out"] = dict(SHUT)
    s["others_on_map"]["threats"] = [dict(GOBLIN)]
    return s


# --- sealed in ---------------------------------------------------------------------------

@plain_test("shut in by goblins held off at the gates: no cavern well for the winter; with them gone it is dug")
def _():
    acts, n = winter(fort())
    assert [a for a in acts if a.get("cavern")], (acts, n)
    acts, n = winter(shut_in(fort()))
    assert not [a for a in acts if a.get("cavern")], acts                        # (old code: a shaft into Cavern1)
    assert [a for a in acts if a.get("filled")], (acts, n)                       # the cistern that opens nothing instead


@plain_test("the walk map unread: held-off invaders and a siege still count; open to the map edge: neither does")
def _():
    from planner_way_out import shut_in_by_enemies as shut
    s = shut_in(fort())
    assert shut(s, CFG)
    s["way_out"] = {}
    assert shut(s, CFG)
    s["way_out"] = {"known": True, "open": True}
    assert not shut(s, CFG)
    s = fort(way_out={}, world={"sieges": [{"active": True}]})
    assert shut(s, CFG) == "a siege"
    assert not shut(fort(way_out=dict(SHUT)), CFG)               # shut in by nobody: the way-out rule's matter


@plain_test("nor a survey's cistern fed from the cavern lake; from the brook it may be")
def _():
    for source, want in (("cavern lake", False), ("brook", True)):
        s = shut_in(fort())
        s["water"]["cistern"] = {"source": source, "elevation": 3, "tunnel": 9}
        acts, _n = winter(s)
        assert any(a["type"] == "cistern_step" for a in acts) is want, (source, acts)


@plain_test("dwarves dying of thirst with no well at all: the ordinary well rule still may; an extra well may not")
def _():
    s = shut_in(fort())
    assert WC.cavern_well_safe(s, CFG, urgent=True) is True
    assert "shut in" in str(WC.cavern_well_safe(s, CFG))
    assert "shut in" in str(WC.cavern_well_safe(s, CFG, urgent=True, winter="winter"))


@plain_test("a shaft begun before the siege is not opened into its cavern during it, but when dwarves thirst")
def _():
    def ask(s):
        s["stocks"]["mechanisms"] = 5
        s["projects"]["well_lids"] = [
            {"project_id": 19, "x": 1, "y": 1, "elevation": 3, "gate": "no_hatch", "held": True, "gate_mechanisms": 4,
             "hatch_covers": 1, "watching": True, "watch_rule": 2},
            {"project_id": 20, "x": 9, "y": 9, "elevation": 3, "gate": "no_lever", "gate_mechanisms": 4, "watching": True}]
        p, n = [], []
        WW._well_lid_rule(s, p, n, Memory())
        return [x.action for x in p if x.action["type"] == "well_shaft"], n
    a, _n = ask(fort())
    assert a and not a[0].get("hold_break"), a
    a, n = ask(shut_in(fort()))
    assert a and all(x.get("hold_break") is True for x in a) and any("not opened" in x for x in n), (a, n)
    s = shut_in(fort())
    s["society"]["parched"] = 2
    a, _n = ask(s)
    assert a and not a[0].get("hold_break"), a


# --- the brain's findings ----------------------------------------------------------------

@plain_test("the ice caught the cistern at 1/7: the other sources are looked at; at 3/7, or still liquid: it is waited for")
def _():
    s = fort()
    s["projects"]["open"] = [filling(1)]
    acts, n = winter(s)
    assert [a for a in acts if a.get("cavern")], (acts, n)                        # (old code: only a note)
    assert not [a for a in acts if a.get("filled")], acts                         # never a second one beside it
    s["projects"]["open"] = [filling(3)]
    acts, _n = winter(s)
    assert [a["type"] for a in acts if a["type"] != "water_zone"] == ["furnish_project"], acts
    s["projects"]["open"] = [filling(1)]
    s["env_hazards"]["frost"].update(surface_temp=10024, freezing=False)
    s["date"].update(season="summer", tick=110000)
    assert not [a for a in winter(s, Memory())[0] if a["type"] == "place_well"]


@plain_test("a drained cistern, its floodgate shut and no lever on it, is no winter water; with a lever, open or full it is")
def _():
    def works(**k):
        return W2._cistern_works({"water": {"cistern_status": dict({"stage": "done", "gate": "shut", "depth": 1,
                                                                    "lever_linked": False}, **k)}})
    assert not works() and not works(depth=None)
    assert works(lever_linked=True) and works(depth=3) and works(gate="open") and not works(leak=True)
    assert works(lever_linked=None)                                               # an older bridge says nothing
    s = fort()
    s["water"]["cistern_status"] = {"stage": "done", "gate": "shut", "depth": 1, "lever_linked": False}
    assert winter(s)[0]


@plain_test("a brook 40 tiles off that runs past 60 is restricted out to 120; a small pool there is not")
def _():
    s = fort()
    s["water"]["waters"] = [{"kind": "brook", "z1": 99, "z2": 99, "tiles": 400, "nearest": {"x": 140, "y": 100, "z": 99}}]
    far = planner_ice.far_water(s, CFG)
    assert far and far["levels"] == [99] and far["radius"] == 120, far            # (old code: None)
    s["water"]["waters"][0].update(kind="pool", tiles=7)
    assert planner_ice.far_water(s, CFG) is None


# --- the bridge --------------------------------------------------------------------------

def _const(path: str, name: str) -> str:
    tree = ast.parse((ROOT / "tests" / path).read_text(encoding="utf-8"))
    return next(n.value.value for n in tree.body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == name)


if LuaRuntime is not None:
    LUA = LuaRuntime(unpack_returned_tuples=True)
    LUA.globals().LUA_DIR = str(ROOT / "lua")
    B, W = LUA.execute(_const("test_builder.py", "HARNESS"), (ROOT / "lua" / "ai-layouts.lua").read_text(encoding="utf-8"),
                       (ROOT / "lua" / "ai-builder.lua").read_text(encoding="utf-8"))
    LUA.execute("df = {global = {cur_year = 148, cur_year_tick = 100}}")
    T = LUA.table_from


def rock():
    for x in range(42, 51):
        for y in range(55, 62):
            for z in (69, 70):
                W.set(x, y, z, T({"shape": "WALL"}))


def _reset():
    need_lua()
    W.reset()
    B.CAVERN_NO_SPOT = None
    B.well_miners = lambda: W.citizens


test = make_test(before=_reset)
NOW = {"year": 148, "tick": 100}


def cistern(dug=True):
    rock()
    r = B.place_well(T({"filled": True, "tiles": 3, "fill_first": True}), T(NOW), False)
    assert r.ok, r.error
    p = B.load_projects().list[1]
    W.set(r.x, r.y, 71, T({"shape": "RAMP_TOP", "designated": False}))
    W.set(r.x, r.y, 70, T({"shape": "RAMP", "designated": False}))
    if dug:
        for i in range(1, len(p.chamber) + 1):
            W.set(p.chamber[i].x, p.chamber[i].y, 70, T({"shape": "FLOOR", "designated": False}))
    return r, p


if LuaRuntime is not None:
    @test("bridge: no cavern well without a verdict: the safety module gone, throwing, or answering nothing")
    def _():
        look = LUA.eval("""function(B) local real = B.find_cavern_well_spot; SEEN = 0
            B.find_cavern_well_spot = function() SEEN = SEEN + 1; return nil, 'none' end
            REVIVED = 0; OLD_REVIVE = B.revive_cavern_well
            B.revive_cavern_well = function() REVIVED = REVIVED + 1 end
            return function() B.find_cavern_well_spot, B.revive_cavern_well = real, OLD_REVIVE end end""")(B)
        real = B.well_safety_call
        try:
            for bad in ("function() return nil, false end", "function() return nil, true end"):
                B.well_safety_call = LUA.eval(bad)
                r = B.place_well(T({"cavern": True}), T(NOW), False)
                assert not r.ok and r.rejected and r.no_verdict, dict(r)
            assert LUA.eval("SEEN") == 0 and LUA.eval("REVIVED") == 0            # (old code: a shaft searched for and dug)
            B.well_safety_call = real
            r = B.place_well(T({"cavern": True, "gallery": 0}), T(NOW), False)
            assert LUA.eval("SEEN") == 1 and not r.no_verdict
        finally:
            B.well_safety_call = real
            look()
        a, asked = B.well_safety_call("no_such_function")
        assert a is None and asked is False

    @test("bridge: the chamber's people unread: no water and no well; an insane or resident dwarf in it counts too")
    def _():
        r, p = cistern()
        W.citizens = T({})
        real = B.filled_well_occupant
        try:
            for bad in (LUA.eval("function() error('unread') end"), None):
                B.filled_well_occupant = bad
                f = B.furnish_project(r.project_id, True, False)
                assert not f.ok and f.occupied_unknown and len(W.placed) == 0, dict(f)
        finally:
            B.filled_well_occupant = real
        LUA.eval("""function(x, y) dfhack.units = {
            getCitizens = function(noresidents, insane) return (insane and not noresidents) and {{x = x, y = y, z = 70}} or {} end,
            getPosition = function(u) return u.x, u.y, u.z end} end""")(r.x, r.y)
        try:
            f = B.furnish_project(r.project_id, True, False)
            assert not f.ok and f.occupied and len(W.placed) == 0, dict(f)
        finally:
            LUA.execute("dfhack.units = nil")
        assert B.furnish_project(r.project_id, True, False).filling

    @test("bridge: a chamber tile still to dig is among the tiles whose stalled jobs are renewed; a dug one is not")
    def _():
        _r, p = cistern(dug=False)
        c = p.chamber[1]
        W.set(c.x, c.y, 70, T({"shape": "FLOOR", "designated": False}))
        way = B.way_tiles(p)
        got = {(way[i].x, way[i].y, way[i].z, way[i].key) for i in range(1, len(way) + 1)}
        assert got == {(p.chamber[2].x, p.chamber[2].y, 70, "d")}, got            # (old code: none)

    @test("bridge: the old cistern's pond goes on being filled when the new one could not be saved")
    def _():
        rock()
        LUA.eval("""function(B) STOPPED = 0; R_SAVE, R_STOP = B.save_projects, B.filled_well_stop_old
            B.filled_well_stop_old = function() STOPPED = STOPPED + 1; return 1 end
            B.save_projects = function() return false end end""")(B)
        act = {"filled": True, "tiles": 3, "fill_first": True, "replace": True}
        try:
            r = B.place_well(T(act), T(NOW), False)
            assert not r.ok and LUA.eval("STOPPED") == 0, (r.error, LUA.eval("STOPPED"))
            LUA.eval("function(B) B.save_projects = R_SAVE end")(B)
            W.reset()
            rock()
            r = B.place_well(T(act), T(NOW), False)
            assert r.ok and r.stopped == 1, r.error
        finally:
            LUA.eval("function(B) B.save_projects, B.filled_well_stop_old = R_SAVE, R_STOP end")(B)

    @test("bridge: a hospital's zone not taken: the zone alone asked again, three times in all, then finished as before")
    def _():
        def level():
            W.reset()
            r = B.start_project(T({"kind": "hospital", "beds": 4}), T(NOW), False)
            assert r.ok, r.error
            LUA.eval("""function(W) for _, t in pairs(W.tiles) do
                if t.designated then t.designated = false; t.shape = 'FLOOR' end end end""")(W)
            return r.project_id
        LUA.eval("""function(B) MODES, ZONE_OK = {}, false; R_QF = B.quickfort_apply
            B.quickfort_apply = function(mode, ...)
                table.insert(MODES, mode)
                if mode == 'zone' and not ZONE_OK then error('no zone') end
                return R_QF(mode, ...) end end""")(B)
        try:
            pid = level()
            LUA.execute("MODES = {}")
            f = B.furnish_project(pid, True, False)
            assert not f.ok and f.retry and B.load_projects().list[1].phase == "dig", dict(f)   # (old code: furnished)
            LUA.execute("MODES, ZONE_OK = {}, true")
            f = B.furnish_project(pid, True, False)
            assert f.ok and "build" not in list(LUA.eval("MODES").values()), dict(f)
            assert B.load_projects().list[1].phase == "furnish"
            LUA.execute("ZONE_OK = false")
            pid = level()
            assert [B.furnish_project(pid, True, False).ok for _ in range(3)] == [False, False, True]
        finally:
            LUA.eval("function(B) B.quickfort_apply = R_QF end")(B)
else:
    @plain_test("the Lua tests of the bridge block: not run")
    def _():
        skip("needs the lupa package (pip install lupa)")


finish()
