#!/usr/bin/env python3
"""0.118y building: dining halls. 26 and 27 Dec, 18 of 20 first years: a hall of four tables for seven dwarves, and the
day after it stood a second one, urgent, 110 to 180 tiles more; one for a single table short; one given to the sheriff.

    python tests/test_118y_building_dining.py
"""
from __future__ import annotations
import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, need_lua, test  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
import planner_building as PB  # noqa: E402
from planner_level_needed import level_needed  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))


def fort(cit, hall, coming=None, upset=0):
    s = copy.deepcopy(BASE)
    s["dwarves"].update(total=cit, adults=cit, children=0)
    s["buildings"]["zones"] = {"DiningHall": 2}
    s["buildings"]["dining"] = {"hall": hall, **({} if coming is None else {"coming": coming})}
    s.setdefault("needs", {})["stress_causes"] = {"days": 28, "causes": [{"thought": "LackTables", "citizens": upset}]}
    return s


@test("one or two tables short: no new hall (27 Dec: 12 of 13, 8 of 9, 4 of 5); three short, or upset citizens: one")
def _():
    for cit, hall in ((25, 12), (17, 8), (9, 4), (12, 4)):
        assert PB.dining_shortfall(fort(cit, hall), CFG) is None, (cit, hall)
    assert PB.dining_shortfall(fort(36, 15), CFG)["tables"] == 8
    assert PB.dining_shortfall(fort(25, 12, upset=5), CFG) is not None


@test("tables placed in the hall and not built yet count (26 Dec: another hall dug the day after, 0 of 4 standing)")
def _():
    assert PB.dining_shortfall(fort(13, 0, coming=0), CFG) is not None
    assert PB.dining_shortfall(fort(13, 0, coming=4), CFG) is None or PB.dining_shortfall(fort(13, 0, coming=4), CFG)["have"] == 4
    assert PB.dining_shortfall(fort(13, 0, coming=5), CFG) is None


@test("upset citizens: the tables that end it, not eight at a time (27 Dec: 24 for 46, then 32 for 52)")
def _():
    dn = PB.dining_shortfall(fort(46, 24, upset=19), CFG)
    assert dn["want"] == 35 and dn["tables"] == 11, dn
    assert PB.dining_shortfall(fort(46, 35, upset=19), CFG) is None


def first_hall(cit, growth=None):
    s = copy.deepcopy(BASE)
    s["dwarves"].update(total=cit, adults=cit, children=0)
    if growth:
        s.setdefault("settings", {}).update(growth)
    b = s["buildings"]
    shops = {w: 1 for w in PB.BASIC_WORKSHOPS}
    a, _ = level_needed(s, {}, CFG, Memory(), [], {"tombs": True, "hospital": True}, set(), dict(b, stockpiles=3), shops,
                        {}, {}, cit, True, 200, 0, cit)
    return a


@test("the first hall is for the fort of a year on: ten tables for seven dwarves, not four")
def _():
    a = first_hall(7)
    assert a["kind"] == "dining" and a["tables"] == 10, a
    assert first_hall(60)["tables"] == 20                           # a grown fort: as before


@test("the bridge counts the tables placed in a public dining hall and not built")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    hyg = (ROOT / "tests" / "test_hygiene_bridge.py").read_text(encoding="utf-8")
    L = LuaRuntime(unpack_returned_tuples=True)
    H = L.execute(re.search(r'HARNESS = r"""(.*?)"""', hyg, re.S).group(1),
                  (ROOT / "lua" / "ai-bridge.lua").read_text(encoding="utf-8"), str(ROOT / "lua"))
    H.scripts = L.table()
    M = H.module()
    L.eval(r"""function(H, M)
      local df, dfhack = H.df, H.dfhack
      df.building_type = {Stockpile = 1, Civzone = 2, Workshop = 3, Furnace = 4, Table = 5, Trap = 7, [5] = 'Table'}
      df.civzone_type = {[0] = 'DiningHall', [1] = 'MeetingHall', DiningHall = 0}
      local function zone(id, typ, owner) return {id = id, type = typ, assigned_unit_id = owner or -1, getType = function() return 2 end} end
      local function tbl(x, stage) return {x1 = x, y1 = 0, z = 0, getType = function() return 5 end,
        getBuildStage = function() return stage end, getMaxBuildStage = function() return 1 end} end
      local hall, noble, tav = zone(1, 0), zone(2, 0, 77), zone(3, 1)
      local at = {[1] = {hall}, [2] = {hall, tav}, [3] = {noble}, [4] = {tav}, [5] = {}}
      df.global.world.buildings = {all = {hall, noble, tav, tbl(1, 1), tbl(1, 0), tbl(2, 0), tbl(3, 0), tbl(4, 0), tbl(5, 0)}}
      dfhack.buildings = {findCivzonesAt = function(p) return at[p.x] end}
      M.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
      H.scripts['ai-builder'] = {}
    end""")(H, M)
    d = M.get_buildings().dining
    assert (d.hall, d.coming) == (1, 2), (d.hall, d.coming)


if __name__ == "__main__":
    finish()
