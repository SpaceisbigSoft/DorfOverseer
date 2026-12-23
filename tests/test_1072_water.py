"""(0.107.2 y2) Water in winter and the first hospital, from the forts of 5 and 23 Dec 2026.

Six forts of one map over a year (night) and up to five (5 Dec), the 0.107.0
scenario forts (b2-b4, one save): the winter cistern was begun on 2 Limestone,
its well waited for a mechanism, its 3x3 chamber never filled (0-2/7 for five
years in five forts of six), its water zone was taken down 58 days before the
ice, and no fort had a hospital in its first year.

    python tests/test_1072_water.py
"""

from __future__ import annotations

import ast
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import make_test, test as plain_test, finish, need_lua, skip  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory, TICKS_PER_DAY  # noqa: E402
import planner_hospital_beds as HB  # noqa: E402
import planner_ice  # noqa: E402
import planner_wells  # noqa: E402
import planner_wells_water  # noqa: E402
import planner_wells_winter as W2  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except Exception:  # noqa: BLE001
    LuaRuntime = None

SMALL = {"type": "place_well", "filled": True, "tiles": 3, "fill_first": True}


def fixture(name: str) -> dict:
    return json.loads((ROOT / "tests" / "fixtures" / "f1072" / f"{name}.json").read_text(encoding="utf-8"))


def on(s, season, month, tick, temp=None):
    s["date"] = dict(s["date"], season=season, month=month, tick=tick)
    if temp is not None:
        s["env_hazards"]["frost"]["surface_temp"] = 10000 + temp
    return s


def winter(s, m=None, cfg=CFG):
    p, n = [], []
    planner_wells._winter_water_rule(s, m or Memory(), cfg, p, n, {})
    return p, n


def by(p, kind):
    return [x for x in p if x.action.get("type") == kind]


@plain_test("A's own autumn, put back to Slate (6 over freezing) and summer (24): the small cistern then, not on 2 Limestone")
def _():
    for season, month, tick, temp in (("spring", "Slate", 40000, 6), ("summer", "Hematite", 110000, 24)):
        s = on(fixture("a_250_autumn"), season, month, tick, temp)
        s["projects"]["open"] = []
        p, n = winter(s)
        c = by(p, "place_well")
        assert len(c) == 1 and {k: c[0].action[k] for k in SMALL} == SMALL, (season, [x.action for x in p], n)
        assert not c[0].action.get("cavern")
        # as before: nothing in summer
        old = dict(CFG, water_early_on=False)
        if season == "summer":
            assert winter(s, cfg=old) == ([], [])


@plain_test("a climate once read near freezing is remembered; a warm map (60 over) asks nothing")
def _():
    s, m = on(fixture("a_250_autumn"), "spring", "Slate", 40000, 6), Memory()
    s["projects"]["open"] = []
    assert winter(s, m)[0] and m.ext["water"]["cold"] is True
    s["env_hazards"]["frost"]["surface_temp"] = None             # nobody outside to read it by
    assert by(winter(s, m)[0], "place_well")
    assert winter(on(s, "summer", "Hematite", 110000, 60), Memory()) == ([], [])


@plain_test("no fort floor yet (refused): asked again in 7 days, not 28")
def _():
    s, m = on(fixture("a_250_autumn"), "spring", "Slate", 40000, 6), Memory()
    s["projects"]["open"] = []
    m.filled_well_failure, now = "no floor inside the fort", planner_wells.abs_tick(s)
    m.filled_well_failure_at = now - 3 * TICKS_PER_DAY
    assert not by(winter(s, m)[0], "place_well")
    m.filled_well_failure_at = now - 8 * TICKS_PER_DAY
    assert by(winter(s, m)[0], "place_well")


@plain_test("where the surface water freezes no shore well is asked for, in spring neither; a warm map gets one")
def _():
    s = on(fixture("a_250_autumn"), "summer", "Hematite", 110000, 24)
    s["projects"]["open"] = []
    for temp, inside in ((24, True), (60, None)):
        s["env_hazards"]["frost"]["surface_temp"] = 10000 + temp
        p, n = [], []
        planner_wells._well_rule(s, Memory(), {}, CFG, p, n)
        assert by(p, "place_well")[0].action.get("inside_only") is inside, (temp, [x.action for x in p])


def filling(depth, days=20):
    return {"id": 9, "kind": "well", "phase": "dig", "need": "well", "next": False, "summary": {"filled": True, "well": 1},
            "dig": {"total": 3, "dug": 3}, "filling": {"depth": depth, "days": days, "tiles": 3, "x": 108, "y": 157, "z": 167}}


@plain_test("while it fills with no well and no zone: a water source zone at the pond (b2 stood at 2/7 for 48 days without one)")
def _():
    s = on(fixture("a_250_autumn"), "summer", "Galena", 170000, 24)
    s["projects"]["open"] = [filling(1)]
    s["buildings"]["zones"].pop("WaterSource", None)
    p, n = winter(s)
    z = by(p, "water_zone")
    assert z and (z[0].action["points"][0]["x"], z[0].action["points"][0]["y"]) == (64, 124), ([x.action for x in p], n)
    assert not by(p, "furnish_project")
    # a threat about, or the ice near: nobody is sent to the pond
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
    assert not by(winter(s)[0], "water_zone")
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 0
    assert not by(winter(on(s, "autumn", "Timber", 290000, 4))[0], "water_zone")


@plain_test("the well goes over it at 3/7 when somebody needs water or the ice comes; under 3/7 the chamber itself is the source")
def _():
    s = on(fixture("a_250_autumn"), "summer", "Galena", 170000, 24)
    s["projects"]["open"] = [filling(4)]
    s["buildings"]["zones"]["WaterSource"] = 1
    assert not by(winter(s)[0], "furnish_project")
    s["dwarves"]["needs_medical_care"] = 1
    f = by(winter(s)[0], "furnish_project")
    assert f and f[0].action == {"type": "furnish_project", "project_id": 9, "now": True} and f[0].priority == 1
    s["dwarves"]["needs_medical_care"] = 0
    assert by(winter(on(s, "winter", "Moonstone", 310000, 1))[0], "furnish_project")
    s["buildings"]["zones"].pop("WaterSource")
    s["dwarves"]["needs_medical_care"] = 1
    s["projects"]["open"] = [filling(2)]
    p, n = winter(s)
    assert by(p, "water_zone")[0].action["points"] == [{"x": 108, "y": 157, "z": 167}], [x.action for x in p]


@plain_test("the ice rule: the zone the cistern is filled from stays at 15 over freezing, goes at 5 (F lost it on 5 Sandstone)")
def _():
    s = on(fixture("f_250_winter"), "autumn", "Sandstone", 230000, 15)
    s["env_hazards"]["frost"]["zones"] = [{"x": 66, "y": 123, "z": 170, "outside": True, "water": "water"}]

    def ice(cfg=CFG):
        p, n = [], []
        planner_ice._ice_rule(s, Memory(), cfg, p, n)
        return by(p, "retire_water_zones")
    assert W2.cistern_filling(s) and not ice()
    assert ice(dict(CFG, water_fill_zone=False))           # as before
    s["env_hazards"]["frost"]["surface_temp"] = 10005
    assert ice()
    # the only water there is: goes too, but not from somebody hurt
    s["env_hazards"]["frost"]["wells"], s["buildings"]["other"]["Well"] = [], 0
    s["projects"]["open"] = [filling(1)]
    assert ice() and not ice(dict(CFG, water_fill_zone=False))
    s["dwarves"]["needs_medical_care"] = 1
    assert not ice()


@plain_test("b2's old 3x3 cistern at 2/7: a zone for it, and after 21 days of liquid water a small one instead")
def _():
    s, m = on(fixture("b2_251_spring"), "spring", "Slate", 40000, 16), Memory()
    s["projects"]["open"] = []
    p, n = winter(s, m)
    assert by(p, "water_zone") and not by(p, "place_well"), ([x.action for x in p], n)
    s["date"]["tick"] += 22 * TICKS_PER_DAY
    c = by(winter(s, m)[0], "place_well")
    assert c and c[0].action.get("replace") is True and c[0].action["tiles"] == 3, [x.action for x in winter(s, m)[0]]
    # it reached 3/7 after all: enough
    s["env_hazards"]["frost"]["wells"][0]["depth"] = 3
    assert winter(s, m) == ([], [])


@plain_test("a well on order brings the mechanic's shop with the first basics")
def _():
    from planner_firstyear import missing_basics
    s = fixture("a_250_autumn")
    s["buildings"]["workshops"] = {k: v for k, v in s["buildings"]["workshops"].items() if k != "Mechanics"}
    s["projects"]["open"] = []
    assert "Mechanics" not in missing_basics(s)
    s["projects"]["open"] = [filling(0)]
    assert "Mechanics" in missing_basics(s)


@plain_test("a cavern shaft broken through gets its hatch at once, whatever the mechanisms (23 Dec: open for five weeks)")
def _():
    def ask(**k):
        x = {"project_id": 19, "x": 134, "y": 131, "elevation": 37, "gate": "no_hatch", "gate_mechanisms": 0,
             "hatch_covers": 1, **k}
        p, n = [], []
        planner_wells_water._well_lid_rule({"projects": {"well_lids": [x]}, "stocks": {"mechanisms": 0}, "orders": [],
                                            "settings": {}, "others_on_map": {}, "date": {"year": 1, "tick": 0}}, p, n)
        return by(p, "well_shaft")
    assert ask() and not ask(held=True) and not ask(breaking=True)


@plain_test("the first hospital: 16 dwarves with a bed each and drink; not with fewer beds, unless somebody is hurt")
def _():
    s = fixture("b2_251_spring")
    assert s["dwarves"]["total"] == 11 and HB.first_hospital_due(s, CFG) == 4
    assert HB.first_hospital_due(s, dict(CFG, first_hospital_on=False)) == 0
    few = copy.deepcopy(s)
    few["buildings"]["other"]["Bed"] = 5
    assert HB.first_hospital_due(few, CFG) == 0
    few["dwarves"]["needs_medical_care"] = 1
    assert HB.first_hospital_due(few, CFG) == 4
    s["locations"]["count"]["HOSPITAL"] = 1
    assert HB.first_hospital_due(s, CFG) == 0


@plain_test("a were-cursed doctor gives the post back")
def _():
    import planner_health
    p = []
    planner_health._doctor_patient_rule({"health": {"patients": [], "hospital": [{"id": 4, "staff": [
        {"unit_id": 7, "post": "DOCTOR"}, {"unit_id": 8, "post": "SURGEON"}]}]},
        "threats": {"were": {"list": [{"id": 7, "name": "Zasit"}]}}}, p)
    assert [x.action for x in p] == [{"type": "vacate_post", "location_id": 4, "unit_id": 7}] and "curse" in p[0].reason


# ---- the bridge ------------------------------------------------------------------------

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


def _reset():
    need_lua()
    W.reset()
    B.well_miners = lambda: W.citizens
    B.CAVERN_NO_SPOT = None
    LUA.execute("df.global.cur_year_tick = 100")


test = make_test(before=_reset)


def rock(x1, x2, y1, y2):
    """Whole rock on z70 (and z69) under the hall of z71: as test_r2_h2's, any size."""
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            for z in (69, 70):
                W.set(x, y, z, T({"shape": "WALL"}))


if LuaRuntime is not None:
    @test("bridge: three tiles where no 3x3 fits; the digger's way out kept; dug at priority 2; every side of it rock")
    def _():
        rock(43, 47, 56, 59)                         # 5x4: too narrow for a 3x3 and its ring
        now = T({"year": 148, "tick": 100})
        r = B.place_well(T({"filled": True}), now, True)
        assert not r.ok and "3x3" in r.error, r.error
        r = B.place_well(T({"filled": True, "tiles": 3, "fill_first": True}), now, False)
        assert r.ok and r.chamber == 3, (r.ok, r.error)
        p = B.load_projects().list[1]
        cells = {(r.x, r.y)} | {(p.chamber[i].x, p.chamber[i].y) for i in range(1, len(p.chamber) + 1)}
        assert len(cells) == 3 and (r.exit.x, r.exit.y) not in cells
        assert W.get(r.x, r.y, 71).dig_text == "h2"
        for x, y in cells - {(r.x, r.y)}:
            assert W.get(x, y, 70).designated and W.get(x, y, 70).dig_text == "d2"
            assert abs(x - r.x) + abs(y - r.y) == 1
        for x, y in cells:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    assert W.get(x + dx, y + dy, 70).shape == "WALL", (x + dx, y + dy)

    @test("bridge: the pond zone alone first, the well at 6/7, or at 3/7 when asked for now; it holds no slot meanwhile")
    def _():
        rock(42, 50, 55, 61)
        r = B.place_well(T({"filled": True, "tiles": 3, "fill_first": True}), T({"year": 148, "tick": 100}), False)
        assert r.ok, r.error
        p = B.load_projects().list[1]
        W.set(r.x, r.y, 71, T({"shape": "RAMP_TOP", "designated": False}))
        W.set(r.x, r.y, 70, T({"shape": "RAMP", "designated": False}))
        for i in range(1, len(p.chamber) + 1):
            W.set(p.chamber[i].x, p.chamber[i].y, 70, T({"shape": "FLOOR", "designated": False}))
        assert B.projects_report().open[1].next == "furnish"
        W.citizens = T({})
        f = B.furnish_project(r.project_id, True, False)
        assert f.ok and f.filling and [W.placed[i].mode for i in range(1, len(W.placed) + 1)] == ["zone"], f.error
        rep = B.projects_report().open[1]
        assert rep.next is False and rep.filling.depth == 0 and rep.phase == "dig", dict(rep)
        assert B.is_parked(B.load_projects().list[1])
        W.set(r.x, r.y, 70, T({"liquid": True, "depth": 3}))
        assert B.projects_report().open[1].next is False
        f = B.furnish_project(r.project_id, True, False)
        assert not f.ok and f.rejected and "filling (3/7" in f.error, f.error
        W.set(r.x, r.y, 70, T({"depth": 6}))
        assert B.projects_report().open[1].next == "furnish"
        W.set(r.x, r.y, 70, T({"depth": 3}))
        f = B.furnish_project(r.project_id, True, False, True)
        assert f.ok and [W.placed[i].mode for i in range(1, len(W.placed) + 1)] == ["zone", "build"], f.error
        assert B.load_projects().list[1].phase == "furnish"

    @test("bridge: chief medical dwarf: never the cursed while anybody else is there; a soldier only when nobody free")
    def _():
        src = (ROOT / "lua" / "ai-nobles.lua").read_text(encoding="utf-8")
        i = src.index("function pick_holder(")
        pick = LUA.execute(src[i:src.index("\nend\n", i) + 5] + "\nreturn pick_holder")
        def c(i, lvl, **k):
            return T({"id": i, "skills": T([lvl]), "offices": 0, "healer_post": True, **k})
        assert pick(T([c(1, 9, cursed=True), c(2, 0)])).id == 2
        assert pick(T([c(1, 9, soldier=True), c(2, 1)])).id == 2
        assert pick(T([c(1, 9, soldier=True), c(2, 1, offices=1)])).id == 1
else:
    @plain_test("the 3 Lua tests of the bridge block: not run")
    def _():
        skip("needs the lupa package (pip install lupa)")


finish()
