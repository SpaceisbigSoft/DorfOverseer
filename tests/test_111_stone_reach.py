"""(0.111, lane stone) Only goods in reach count; a quarry with room; a way to a cut-off pocket.
Numbers of forts A and B (probes and first game of 25 Dec 2026).

    python tests/test_111_stone_reach.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, need_lua, test  # noqa: E402

import planner_stock_word as W  # noqa: E402
import planner_stone_way as way  # noqa: E402
from order_check import order_feasible  # noqa: E402
from planner import note_cycle  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402
from planner_industry_stone import _stone_rule, note_quarry, note_quarry_dug  # noqa: E402
from planner_mechanisms import _stone_for_mechanisms  # noqa: E402

DAY = 1200
OFF = {**PLANNER_CONFIG, "orders_reach_on": False}
WHY = "Needs non-economic hard stone boulders"


def fort(day=100, usable=14, reach=0, econ=None, refused=None, **more):
    s = {"date": {"year": 257, "tick": day * DAY}, "bridge_version": "0.111.0",
         "stone_use": {"usable": usable, "reach": reach, "in_job": 0, "forbidden": 0, "economic": econ or {}},
         "stocks": {"boulders": 90}, "labor": {"dig": 5, "miners": 4}, "orders": [], "mood_help": {},
         "buildings": {"workshops": {"Masons": 3}}, "dwarves": {"total": 100}, **more}
    if refused is not None:
        s["mood_help"]["cancels"] = [{"job": "Make rock coffin", "n": 5, "why": WHY, "tick": refused * DAY + 257 * 403200}]
    return s


def rule(s, m, cfg=PLANNER_CONFIG):
    out = []
    _stone_rule(s, m, cfg, out, [])
    return [p.action["type"] for p in out]


@test("fort B, 14 boulders none in reach, no refusal yet: none counts for orders and mechanisms, a quarry comes; off: 14")
def _():
    s, m = fort(), Memory()
    notes = note_cycle(s, m)
    assert s["stone_use"]["usable"] == 0 and s["stone_use"]["counted"] == 14, s["stone_use"]
    assert any("no dwarf can walk to" in n for n in notes), notes
    assert order_feasible("stone_table", s)["missing"] == "inputs" and _stone_for_mechanisms(s) == 0
    assert "quarry" in rule(s, m), rule(s, m)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 0 and s["stone_use"]["counted"] == 14
    note_cycle(s, m, OFF)
    assert s["stone_use"]["usable"] == 14 and "counted" not in s["stone_use"], s["stone_use"]


@test("the game of 25 Dec: a quarry brings 6 in reach after days of refusals: all 6 count (were 2)")
def _():
    m = Memory()
    note_cycle(fort(day=141, refused=140), m)
    s = fort(day=164, usable=21, reach=6, refused=163)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 6, s["stone_use"]
    # they stand there for days and are refused all the same: left out for a week
    s = fort(day=168, usable=21, reach=6, refused=167)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 0, s["stone_use"]
    s = fort(day=169, usable=25, reach=10)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 4, s["stone_use"]
    s = fort(day=176, usable=25, reach=10)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 10, s["stone_use"]


@test("economic stone, coal, flux, ore and rough gems by reach; given back with the switch off")
def _():
    s = fort(econ={"KAOLINITE": {"n": 112, "reach": 0}, "COAL_BITUMINOUS": {"n": 4, "reach": 1, "fuel": "coke_bituminous"}},
             industry={"flux_stock": 12, "ore_stock": 44, "ore_stock_by": {"MAGNETITE": {"n": 24, "metals": ["IRON"]},
                                                                           "HEMATITE": {"n": 20, "metals": ["IRON"]}}},
             stock_word={"ore": {"MAGNETITE": {"n": 24, "reach": 0}, "HEMATITE": {"n": 20, "reach": 18}},
                         "rough": {"INORGANIC:PICTURE JASPER": {"n": 7, "reach": 0}, "INORGANIC:ONYX": {"n": 5, "reach": 5}},
                         "flux": {"n": 2, "reach": 0}},
             trade={"rough_gem": {"token": "INORGANIC:PICTURE JASPER", "n": 7, "total": 12}})
    s["stocks"]["rough_gems"] = 12
    m = Memory()
    for _ in range(2):
        note_cycle(s, m)
        assert s["stone_use"]["economic"] == {"COAL_BITUMINOUS": {"n": 1, "reach": 1, "fuel": "coke_bituminous"}}, s["stone_use"]
        ind = s["industry"]
        assert ind["flux_stock"] == 0 and ind["ore_stock"] == 18 and list(ind["ore_stock_by"]) == ["HEMATITE"], ind
        assert s["stocks"]["rough_gems"] == 5 and s["trade"]["rough_gem"]["token"] == "INORGANIC:ONYX", (s["stocks"], s["trade"])
        assert W.counted("coal:COAL_BITUMINOUS", s) == 1
    note_cycle(s, m, OFF)
    assert s["industry"]["flux_stock"] == 12 and s["stocks"]["rough_gems"] == 12 and s["industry"]["ore_stock"] == 44
    assert s["stone_use"]["economic"]["KAOLINITE"]["n"] == 112 and s["stone_use"]["economic"]["COAL_BITUMINOUS"]["n"] == 4


@test("thread a suture was cut from is none for the loom (B, 25 Dec: 3 of 3)")
def _():
    s, m = fort(supplies={"thread_kinds": {"plant": 3, "yarn": 2}, "thread_short": {"plant": 3, "yarn": 0}}), Memory()
    s["buildings"]["workshops"]["Loom"] = 1
    note_cycle(s, m)
    note_cycle(s, m)
    assert s["supplies"]["thread_kinds"] == {"plant": 0, "yarn": 2}, s["supplies"]
    assert order_feasible("weave_plant_cloth", s).get("missing") == "inputs" and order_feasible("weave_yarn_cloth", s)["ok"]
    note_cycle(s, m, OFF)
    assert s["supplies"]["thread_kinds"]["plant"] == 3


@test("the outside reader: ore and gems in a forbidden bin are none; what came to a dead heap can be turned down too")
def _():
    s, m = fort(industry={"ore_stock": 24, "ore_stock_by": {"MAGNETITE": {"n": 24, "metals": ["IRON"]}, "HEMATITE": {"n": 2, "metals": ["IRON"]}}},
                stock_word={"ore": {"HEMATITE": {"n": 2, "reach": 2}}, "rough": {"INORGANIC:SARD": {"n": 3, "reach": 3}}},
                trade={"rough_gem": {"token": "INORGANIC:ONYX", "n": 20}}), Memory()
    assert W.counted("rough:INORGANIC:ONYX", s) == 20 and W.counted("rough:INORGANIC:OPAL", s) == 0
    note_cycle(s, m)
    assert list(s["industry"]["ore_stock_by"]) == ["HEMATITE"] and s["trade"]["rough_gem"]["token"] == "INORGANIC:SARD", s["trade"]
    o = {"id": 7, "recipe": "smelt_ore", "material": "INORGANIC:MAGNETITE", "by_ai": True, "amount_left": 5, "amount_total": 5}
    m = Memory()
    def look(day, n, tick=None):
        s = fort(day=day, orders=[o], industry={"ore_stock": n, "ore_stock_by": {"MAGNETITE": {"n": n, "metals": ["IRON"]}}},
                 stock_word={"ore": {"MAGNETITE": {"n": n, "reach": n}}})
        if tick:
            s["mood_help"]["cancels"] = [{"job": "Smelt magnetite ore", "why": "Needs magnetite", "n": 3, "tick": abs_tick(s) - DAY}]
        note_cycle(s, m)
        return s
    look(98, 20)
    assert not look(100, 20, True)["industry"]["ore_stock_by"]
    assert look(104, 25)["industry"]["ore_stock_by"]["MAGNETITE"]["n"] == 5
    assert not look(106, 25, True)["industry"]["ore_stock_by"]


def quarried(out_before, su, cfg=PLANNER_CONFIG):
    m = Memory()
    note_quarry_dug(NS(action={"type": "quarry"}), {"ok": True, "tiles": 30, "x": 1, "y": 2, "z": 3},
                    {"stone_use": {"usable": 0, "counted": 14, "reach": 14 - out_before}}, m, abs_tick(fort()))
    s = fort(day=106)
    s["stone_use"] = {"in_job": 0, "forbidden": 0, "quarry": {"x": 1, "y": 2, "z": 3, "tiles": 30, "pending": 0, "dug": 30}, **su}
    note_quarry(s, m, cfg)
    return m.quarry_seen


@test("a quarry whose stone was used at once is no failure; one whose stone fell out of reach is")
def _():
    q = quarried(14, {"usable": 0, "counted": 14, "reach": 0})
    assert q["strikes"] == 0, q
    assert quarried(14, {"usable": 0, "counted": 14, "reach": 0}, OFF)["strikes"] == 1
    q = quarried(14, {"usable": 0, "counted": 21, "reach": 0})
    assert q["strikes"] == 1 and "walk" in q["why"], q
    q = quarried(14, {"usable": 6, "counted": 21, "reach": 6})
    assert (q["strikes"], q["pauses"]) == (0, 0), q


def ask(s, m, cfg=PLANNER_CONFIG):
    out = []
    way.way_rule(s, NS(memory=m, cfg=cfg), out, [])
    return [p.action for p in out]


@test("the way: the fullest pocket, once; not under the alarm, without miners, or switched off")
def _():
    pk = [{"group": 2825, "n": 40, "ore": 24, "rough": 7, "x": 119, "y": 160, "z": 168},
          {"group": 9, "n": 9, "ore": 0, "rough": 0, "x": 20, "y": 20, "z": 150}, {"group": 5, "n": 5, "x": 1, "y": 1, "z": 1}]
    s, m = fort(stock_word={"pockets": pk}), Memory()
    a = ask(s, m)
    assert a == [{"type": "stone_way", "x": 119, "y": 160, "z": 168}], a
    assert not ask(dict(s, civ_alert=True), m) and not ask(dict(s, labor={"dig": 0, "miners": 0}), m)
    assert not ask(s, m, {**PLANNER_CONFIG, "orders_way_on": False})
    way.record(a[0], {"ok": False, "error": "x"}, m, abs_tick(s))
    assert ask(s, m) == a
    way.record(a[0], {"ok": False, "rejected": True}, m, abs_tick(s))
    b = ask(s, m)
    assert b == [{"type": "stone_way", "x": 20, "y": 20, "z": 150}], b
    way.record(b[0], {"ok": True}, m, abs_tick(s))
    assert not ask(s, m) and not ask(fort(day=130, stock_word={"pockets": pk}), m)


# --- the bridge ------------------------------------------------------------------------------

# a room x6-9 y6-9; two walls east of it a gem ('m'), then the rock; or a pocket (',' rock, '.' floor)
def game(rows):
    import test_r34a_miners as T
    return T.lua_game(rows)


@test("lua quarry: never a gem's tile; past a chamber of a few tiles the one with room is taken")
def _():
    need_lua()
    import test_r34a_miners as T
    rows = ["," * 16] * 5 + [",,,,,SSSSSS,,,,,"] + [",,,,,S....m,,,,,"] + [",,,,,S....S,,,,,"] * 3 + [",,,,,SSSSSS,,,,,"] + ["," * 16] * 5
    T.run_lua(rows, """function(env, dig)
        env.METALS_OF[2] = {}; env.GEM_OF[2] = true
        local r = env.quarry(30, false)
        assert(not r.ok and r.rejected, 'a gem quarried: ' .. tostring(r.stone))
    end""")
    # the near wall (x5) has a single tile of rock behind smoothed ones; the far one has the rock
    rows = ["," * 16] * 5 + ["SSSSSSSSSSSSSSSS"] + ["SS#.......#,,,,,"] + ["SSS.......#,,,,,"] * 3 + ["SSSSSSSSSSSSSSSS"] + ["," * 16] * 5
    T.run_lua(rows, """function(env, dig)
        local req = env.reqscript
        env.reqscript = function(n) local r = req(n)
            if n ~= 'ai-util' and n ~= 'ai-industry' then r.citizen_positions = function() return {{x = 4, y = 7, z = 10}} end end
            return r end
        local r = env.quarry(16, false)
        assert(r.ok and r.tiles >= 12 and r.x == 10, tostring(r.x) .. ' tiles ' .. tostring(r.tiles) .. ' ' .. tostring(r.error))
    end""")


WAY = r"""
local env, src, rows, unit = ...
local I = env
local E = setmetatable({}, {__index = _G})
local function ch(x, y, z) return z == 10 and x >= 0 and x < 16 and y >= 0 and y < 16 and rows[y + 1]:sub(x + 1, x + 1) or '#' end
E.df = env.df
E.df.tile_building_occ = {None = 0}
E.df.tiletype.attrs[4] = {shape = 1, material = 9}
E.df.tiletype_material[9] = 'CONSTRUCTION'
E.df.global.world.units = {active = unit and {{id = 1}} or {}}
E.dfhack = env.dfhack
E.dfhack.units = {isDead = function() return false end, getPosition = function() return unit, 7, 10 end}
E.dfhack.maps.getWalkableGroup = function(p) local c = ch(p.x, p.y, p.z)
    return (c == '.' or c == 'B') and 1 or (c == 'p' or c == 'o') and 2 or 0 end
local tt = E.dfhack.maps.getTileType
E.dfhack.maps.getTileType = function(x, y, z) local c = ch(x, y, z)
    if c == 'p' or c == 'o' then return 2 end
    if c == 'C' then return 4 end
    return tt(x, y, z) end
local flags = E.dfhack.maps.getTileFlags
E.dfhack.maps.getTileFlags = function(x, y, z) local d, o = flags(x, y, z)
    if ch(x, y, z) == 'o' then d.outside = true end
    return d, o end
E.xyz2pos = env.xyz2pos
local real = env.reqscript
E.reqscript = function(n)
    if n == 'ai-bridge' then return {main_walk_groups = function() return {[1] = true} end} end
    if n == 'ai-industry' then return env end
    return real(n)
end
assert(load(src, 'ai-stone-way', 't', E))()
return E
"""


def dig_way(rows, unit=None, dry=False, most=8):
    L, env, dig, _ = game(rows)
    E = L.execute(WAY, env, (ROOT / "lua" / "ai-stone-way.lua").read_text(encoding="utf-8"), L.table_from(rows), unit)
    E.WAY_MAX = most            # (the made-up map is rock beyond its edge: no way round it)
    r = E.dig(L.table_from({"x": 12, "y": 7, "z": 10, "dry_run": dry}))
    return r, [(x, y) for x in range(16) for y in range(16) if dig(x, y) == 1]


POCKET = ["," * 16] * 6 + [",,,...,,,,,ppp,,"] * 3 + ["," * 16] * 7


@test("lua stone_way: the shortest rock between the room and the pocket; a dry run marks nothing")
def _():
    need_lua()
    r, marked = dig_way(POCKET, dry=True)
    assert r.ok and r.tiles == 5 and not marked, (dict(r), marked)
    r, marked = dig_way(POCKET)
    assert r.ok and len(marked) == 5 and {x for x, _ in marked} == {6, 7, 8, 9, 10} and len({y for _, y in marked}) == 1, (dict(r), marked)


@test("lua stone_way: left alone with water on the way, the sky in it, a wall built or a door beside it, somebody in it, or too far")
def _():
    need_lua()
    def row(i, new):
        rows = list(POCKET)
        for k in (i if isinstance(i, tuple) else (i,)):
            rows[k] = new
        return rows
    for rows, unit, word in ((row(tuple(range(16)), ",,,...,,w,,ppp,,"), None, "no safe way"),
                             (row(7, ",,,...,,,,,pop,,"), None, "sky"),
                             (row(7, ",,,...,,,,Cppp,,"), None, "built wall"),
                             (row(7, ",,,...,,,,Bppp,,"), None, "building"),
                             (POCKET, 12, "somebody")):
        r, marked = dig_way(rows, unit)
        assert not r.ok and r.rejected and word in r.error and not marked, (word, dict(r), marked)
    L, env, dig, _ = game(POCKET)
    E = L.execute(WAY, env, (ROOT / "lua" / "ai-stone-way.lua").read_text(encoding="utf-8"), L.table_from(POCKET), None)
    E.WAY_MAX = 4
    assert "no safe way" in E.dig(L.table_from({"x": 12, "y": 7, "z": 10})).error


@test("lua report: flux built into walls is none, a pocket is named, a lone dwarf in it brings nothing into reach")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    import test_110_orders_stock_word as S
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(S.GAME, (ROOT / "lua" / "ai-stock-word.lua").read_text(encoding="utf-8"))
    lua.execute("""local env = ...
        local other = env.df.global.world.items.other
        local b = other.BOULDER
        for i = 1, 5 do b[#b + 1] = setmetatable({id = 20 + i, x = i < 4 and 99 or 5, flags = i == 5 and {forbid = true} or {}},
            {__index = other.ROUGH[1]}); b[#b].getMaterialIndex = function() return 7 end end
        local real = env.dfhack.matinfo.decode
        env.dfhack.matinfo.decode = function(t, i)
            if i == 7 then return {inorganic = {id = 'CHALK', metal_ore = {mat_index = {}}, material = {reaction_class = {'FLUX'}}}} end
            return real(t, i) end
    """, env)
    r = env.report()
    assert (r.flux.n, r.flux.reach) == (4, 1), dict(r.flux)
    most, env.WALK_MAX = env.WALK_MAX, 3
    cut = env.report()
    assert cut.ore is None and cut.flux is None and cut.rough is not None, dict(cut)       # a list not read to its end says nothing
    env.WALK_MAX = most
    p = r.pockets[1]
    assert (p.n, p.ore, p.group, len(r.pockets)) == (4, 1, 9, 1), dict(p)
    import test_r33_bridge as R
    got = R.LUA.execute("""local env, H = ...
        local list = {}
        for i = 1, 30 do list[i] = {g = i == 30 and 5 or 7} end
        env.report_citizens = function() return list end
        env.xyz2pos = function(x) return {x = x} end
        H.dfhack.units = H.dfhack.units or {}
        H.dfhack.units.getPosition = function(u) return u.g, 1, 1 end
        H.dfhack.maps = H.dfhack.maps or {}
        H.dfhack.maps.getWalkableGroup = function(p) return p.x end
        local g = env.main_walk_groups()
        list = {{g = 5}}
        return g[7], g[5], env.main_walk_groups()[5]""", R.H.module(), R.H)
    assert tuple(got) == (True, None, True), got


@test("the probe: what DF said of the free ones, how lately; a pile that gives to other benches; the summary's verdict")
def _():
    need_lua()
    import probe_copies as P
    import test_110_probes as T
    said = "'Urist cancels Smelt magnetite ore: Needs magnetite.'"
    w = T.World(T.HEAPS.replace("G.reports = {", f"G.reports = {{{said}, {said}, "))
    d = w.run("probe-refused-heaps.lua")
    assert not d["errors"] and d["refusals"]["Needs magnetite"] == {"n": 2, "job": "Smelt magnetite ore", "first": 2, "last": 2}, d
    assert any("Truly refused" in x and "2 times, last 2 days" in x for x in P.head_heaps(d)), P.head_heaps(d)
    d["refusals"] = {}
    assert any("only unused" in x for x in P.head_heaps(d)), P.head_heaps(d)
    w = T.World(T.HEAPS.replace("links = {give_to_workshop = vec{}}", "links = {give_to_workshop = vec{S('building_workshopst', {id = 50})}}"))
    d = w.run("probe-refused-heaps.lua")
    assert not d["errors"] and d["heaps"]["MAGNETITE"]["why"] == {"given": 1, "linked": 1}, (d["errors"], d["heaps"]["MAGNETITE"])


if __name__ == "__main__":
    finish()
