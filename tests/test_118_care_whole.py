"""(0.118 care) The care of the citizens read whole (Codex, Gemini): the weather's shelter, the burrows' members, the guard at
the hospital, the last resort, the trinkets, idle crafting. Each was red before.

    python3 tests/test_118_care_whole.py
"""

from __future__ import annotations

import ast
import copy
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, skip, test  # noqa: E402

import planner_society as PS  # noqa: E402
import planner_tantrums as PT  # noqa: E402
from planner import Memory, PLANNER_CONFIG, Proposal, plan, select  # noqa: E402
from planner_core import abs_tick  # noqa: E402

CFG = dict(PLANNER_CONFIG)


def parts(name: str):
    """Another test file's fakes and helpers, its tests and its finish() left out."""
    path = ROOT / "tests" / f"{name}.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "_")
                 and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and getattr(n.value.func, "id", "") == "finish")]
    m = types.ModuleType(name)
    m.__file__ = str(path)
    exec(compile(tree, name, "exec"), m.__dict__)
    return m


F3 = parts("test_r9_f3")


def lua_only():
    if not have_lua():
        skip("no lua here")


@test("evil weather: a member since found a killer, drafted or in a mood is out at the next look and at the next keep-in")
def _():
    lua_only()
    from test_117_inbox_weather import society
    for field, value, how in (("killer", "true", "status"), ("squad", "3", "status"), ("mood", "2", "status"),
                              ("killer", "true", "keep"), ("squad", "3", "keep")):
        lua, env, assigned, g = society()
        n = env.weather_keep_in(True, False).members
        assert assigned[1]
        lua.execute("""local env, f, v = ...
            local u = env.df.unit.find(1)
            local S = env.reqscript('ai-society-burrows')
            if f == 'killer' then S.killer_held = function(x) return x.id == 1 end
            elseif f == 'squad' then u.military = {squad_id = 3}
            else S.in_mood = function(x) return x.id == 1 end end""", env, field, value)
        r = env.weather_keep_in_status() if how == "status" else env.weather_keep_in(True, False)
        assert r.members == n - 1 and not assigned[1], (field, how, r.members, n)


@test("the weather's shelter is drawn as the alarm's: a dry pick gives way to the whole fort; all dry, the one before stays, its stamp too")
def _():
    lua_only()
    lua, env, got = F3.shelter()
    lua.execute("""local env = ...
        STORE = {}
        env.dfhack.persistent.getSiteData = function(k, d) return STORE[k] or d end
        env.dfhack.persistent.saveSiteData = function(k, v) STORE[k] = v end
        env.df.global.cur_year, env.df.global.cur_year_tick = 100, 5000
        CALLS = 0
        env.picked_levels = function() return {[162] = true} end
        env.fill_shelter = function(b, only)
            CALLS = CALLS + 1
            for x = 96, 99 do env.dfhack.burrows.setAssignedBlockTile(b, {map_pos = {x = 96, y = 144, z = only and 162 or 164}}, x - 96, 0, true) end
            return 4, {drink_units = (only or ALLDRY) and 0 or 50, well_tiles = 0, no_water = (only or ALLDRY) and true or nil, civs = 2}
        end""", env)
    r = env.shelter_for_keep_in(True)
    assert not r.no_water and got["96,144,164"] and not got["96,144,162"], dict(r)
    stamp = dict(lua.eval("STORE")[env.SHELTER_DRAWN_KEY])
    lua.execute("ALLDRY = true")
    lua.execute("local env = ...; env.df.global.cur_year_tick = 9000", env)
    before = sorted(k for k in got.keys() if got[k])
    r = env.shelter_for_keep_in(False)
    now = dict(lua.eval("STORE")[env.SHELTER_DRAWN_KEY])
    assert r.no_water and sorted(k for k in got.keys() if got[k]) == before and now["tick"] == stamp["tick"], (dict(r), now, stamp)


@test("a part of the fort cut off with shelter tiles but no drink gets its way to one; all in one part: nothing")
def _():
    lua_only()
    K = parts("test_k52_dry_shelter")
    for split in (True, False):
        lua, env = K._cut_world(drink=(80, 50, 167))[:2]
        lua.execute("""local env, split = ...
            env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
            local a, b = {map_pos = {x = 0, y = 0, z = 152}}, {map_pos = {x = 48, y = 48, z = 167}}
            env.dfhack.burrows.listBlocks = function() return {a, b} end
            env.dfhack.burrows.isAssignedBlockTile = function(_, k, x, y) return x <= 2 and y <= 2 end
            env.dfhack.burrows.isAssignedTile = function(_, p) return p.z == 152 and p.x < 3 and p.y < 3 or p.z == 167 and p.x >= 48 and p.x <= 50 and p.y >= 48 and p.y <= 50 end
            env.dfhack.units.getCitizens = function()
                local out = {{id = 1, pos = {x = 50, y = 50, z = 167}}}
                if split then out[2] = {id = 2, pos = {x = 1, y = 1, z = 152}} end
                return out end""", env, split)
        tiles, people, how = env.cover_cut_off({})
        st = lua.eval("SET")
        assert bool(st["80,50,167"]) is split and people == 0 and (dict(how).get("drink") == 1) is split, (split, tiles, dict(how))


@test("a raised bridge with a titan before it is shut; a lowered one is not")
def _():
    lua_only()
    src = (ROOT / "lua" / "ai-society.lua").read_text(encoding="utf-8")
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    i, j = src.index("local function gate_shut("), src.index("-- The stair columns going on from an entrance")
    cut = "local env = ...\nlocal _ENV = env\n" + src[i:j] + "\nreturn entrance_shut"
    env = lua.eval("setmetatable({}, {__index = _G})")
    lua.execute("""local env = ...
        env.B = {id = 7, z = 5, x1 = 1, x2 = 3, y1 = 1, y2 = 1, gate_flags = {raised = true}, getType = function() return 1 end}
        env.df = {building = {find = function() return env.B end}, building_type = {Hatch = 2}}
        env.report_units = function() return {} end
        env.dfhack = {maps = {getWalkableGroup = function() return 4 end}}""", env)
    shut = lua.execute(cut, env)
    e = lua.eval("{sealed = true, equipment = {{id = 7, kind = 'bridge'}}}")
    groups = lua.eval("{[4] = true}")
    assert shut(e, None, groups) is True
    env.B.gate_flags.raised = False
    assert shut(e, None, groups) is False


@test("a patient with the diagnosis labour is no doctor: the healthy one stays out of the burrow, and comes out of it")
def _():
    lua_only()
    src = (ROOT / "lua" / "ai-society-burrows.lua").read_text(encoding="utf-8")
    body = src[src.index("local function rec_doctor_short("):]
    assert "and not rec_sick(u)" in body[:body.index("\nend\n")]
    keep = src[src.index("local function rec_keep_soldier("):]
    assert "rec_noble(u)" in keep[:keep.index("\nend\n")]


@test("idle crafting that did not start is not on record as started; a workshop taken down holds no place; switched off, it starts again")
def _():
    lua_only()
    IC = parts("test_idle_crafting")
    lua = IC.LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(IC.FAKE, IC.SRC)
    lua.execute("""local env = ...
        env.df.building = {find = function(id) for _, b in ipairs(env.df.global.world.buildings.other.WORKSHOP_ANY) do if b.id == id then return b end end end}
        HANDLER = env.dfhack.onStateChange['idle-crafting']
        env.dfhack.onStateChange['idle-crafting'] = function() error('boom') end""", env)
    assert not env.idle_crafting(False).ok and env.idle_crafting_status().workshops == 0 and not env.idle_crafting_status().enabled
    lua.execute("local env = ...; env.dfhack.onStateChange['idle-crafting'] = HANDLER", env)
    assert env.idle_crafting(False).ok and env.idle_crafting_status().workshops == 2
    lua.execute("local env = ...; table.remove(env.df.global.world.buildings.other.WORKSHOP_ANY)", env)
    assert env.idle_crafting_status().workshops == 1
    env.SAVED["idle-crafting"].enabled = False
    assert env.idle_crafting(False).ok and env.idle_crafting_status().enabled
    assert not env.idle_crafting(False).ok


@test("a trinket asked for one dwarf goes to him first, and the answer says to whom")
def _():
    lua_only()
    IC = parts("test_idle_crafting")
    lua = IC.LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(IC.TRINKET_FAKE, IC.SRC)
    r = env.give_trinkets(1, False, 1)
    assert r.ok and list(r.to.values()) == [1] and env.OWNED[3] == 1, dict(env.OWNED)
    acts = PT.chronic_need_actions({"needs": {"trinkets": 4}}, CFG, {"id": 9, "unmet": ["AcquireObject"]})
    assert acts[0][1]["unit_id"] == 9


def guard_state(**q):
    s = F3.fort()
    t = abs_tick(s)
    s["others_on_map"] = {"threats": [], "threats_that_can_reach_dwarves": 0}
    s["tantrums"] = {"loose": 1, "dwarves": [], "hospitals": [{"zone_id": 4, "x": 1, "y": 1, "z": 1}],
                     "squads": [{"id": 1, "members": 5, "calm": True, "ai_orders": 1, "player_orders": 0, **q}],
                     "guards": [{"squad_id": 1, "zone_id": 4, "since": t - 1200}]}
    return s


@test("the hospital's guard goes once one of them rages, is very unhappy or wounded; calm and whole it stays")
def _():
    for q, want in (({}, False), ({"calm": None}, True), ({"wounded": 1}, True), ({"members": 0, "calm": None}, False)):
        out: list = []
        PT._hospital_guard_rule(guard_state(**q), Memory(), CFG, out, [])
        assert any(p.action.get("release") for p in out) is want, (q, out)


@test("the last resort: not with the fight watcher unread, nor for one who threw none for four weeks")
def _():
    good = {"armed": True, "spare_beatings": True}
    for fights, last, want in ((good, 2, True), ({"error": "x"}, 2, False), ({"on": True}, 2, False), (good, 29, False)):
        s = F3.chronic_ready()
        s["fights"] = fights
        r, t = s["tantrums"]["dwarves"][0], abs_tick(s)
        r["ticks"] = [t - d * 1200 for d in (150, 120, 90, 60, last)]
        got = bool(F3.by_rule(plan(s, Memory())[0], "chronic_convict"))
        assert got is want, (fights, last, got)


@test("the chronic case's turns: no crafting asked where each workshop has it, one turn for the chairs whatever needs they serve")
def _():
    s = {"buildings": {"workshops": {"Craftsdwarfs": 1}}, "needs": {"idle_crafting": {"enabled": True, "workshops": 1}, "craft_shops": 1},
         "locations": {"list": [{"type": "INN_TAVERN", "zones": [3], "chairs": {"3": 4}}]}}
    r = {"id": 9, "unmet": ["CraftObject", "BeWithFriends", "Socialize", "MakeMerry"]}
    import planner_locations
    old, planner_locations.zone_has_chairs = planner_locations.zone_has_chairs, lambda e, z: True
    try:
        acts = [a[1]["type"] for a in PT.chronic_need_actions(s, CFG, r)]
        assert acts.count("idle_crafting") == 0 and acts.count("pair_chairs") == 1, acts
        if PT._has_shop(s["buildings"], "Craftsdwarfs"):
            s["needs"]["craft_shops"] = 2
            assert "idle_crafting" in [a[1]["type"] for a in PT.chronic_need_actions(s, CFG, r)]
    finally:
        planner_locations.zone_has_chairs = old


@test("the same old booze is counted though fifteen other thoughts are worse")
def _():
    s = F3.fort()
    s["needs"] = {"stress_causes": {"causes": [{"thought": f"T{i}", "citizens": 5, "stress": 99} for i in range(15)], "same_booze": 40}}
    s["supplies"] = {**(s.get("supplies") or {}), "drink_kinds": 1}
    notes: list = []
    PS._booze_variety_rule(s, Memory(), CFG, [], notes)
    a = list(notes)
    s["needs"]["stress_causes"]["same_booze"] = 0
    notes.clear()
    PS._booze_variety_rule(s, Memory(), CFG, [], notes)
    assert any("40 citizens" in n for n in a) and not notes, (a, notes)


@test("the recreation burrow is emptied for a threat at once, not a week after it was filled")
def _():
    s = F3.fort()
    s["society"] = {**(s.get("society") or {}), "recreation": {"members": 3}}
    m, now = Memory(), abs_tick(s)
    m.last_fired["recreation"] = now - 600
    p = Proposal("recreation", {"type": "recreation", "release": True, "max": 1, "days": 28}, "x", 4)
    ok, held = select([copy.copy(p)], s, m)
    assert [q.rule for q in ok] == ["recreation"], held
    ok, held = select([Proposal("recreation", {"type": "recreation", "max": 3, "days": 28}, "x", 4)], s, m)
    assert not ok


if __name__ == "__main__":
    finish()
