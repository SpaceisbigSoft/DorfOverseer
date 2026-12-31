"""Fresh cistern ground and the live wagon envelope through freeze and thaw."""
import ast
import sys
from pathlib import Path

from harness import finish, test
from lupa.lua53 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'brain'))


def lua_source(name):
    return (ROOT / 'lua' / f'{name}.lua').read_text(encoding='utf-8')


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().LUA_DIR = str(ROOT / 'lua')
    fixture = ast.parse((ROOT / 'tests/test_builder.py').read_text(encoding='utf-8'))
    harness = next(n.value.value for n in fixture.body if isinstance(n, ast.Assign) and n.targets[0].id == 'HARNESS')
    builder, ground = lua.execute(harness, lua_source('ai-layouts'), lua_source('ai-builder'))
    way, feature = lua.execute('''local B, W, way_src, ice_src, feature_src = ...
      local old_require = reqscript
      local scripts = {['ai-builder'] = B, ['ai-util'] = B.util_module()}
      reqscript = function(name) return scripts[name] or old_require(name) end
      local function module(src, name)
        local env = setmetatable({}, {__index = _G})
        assert(load(src, name, 't', env))()
        scripts[name] = env
        return env
      end
      df = {global = {world = {cur_savegame = {save_dir = 'fort'}, buildings = {other = {TRADE_DEPOT = {}}}}},
            biome_type = {[1] = 'GLACIER', [2] = 'TUNDRA'}}
      dfhack.maps = {getTileBiomeRgn = function(x, y, z) return x, 0 end,
                     getBiomeType = function(x, y) return x == 51 and 1 or x == 52 and 2 or nil end}
      B.now_tick = function() return W.tick or 0 end
      B.wagon_building = function() return W.wagon_building end
      module(ice_src, 'ai-ice')
      return module(way_src, 'ai-wagon-way'), module(feature_src, 'ai-feat-receiving').FEATURE
    ''', builder, ground, lua_source('ai-wagon-way'), lua_source('ai-ice'), lua_source('ai-feat-receiving'))
    return lua, builder, ground, way, feature


def cistern_ground(lua, ground, underground):
    lua.execute('''local W, under = ...
      W.citizens = {{x = 56, y = 60, z = 80}}
      for x = 30, 90 do for y = 45, 75 do
          if x ~= 60 or y ~= 60 then W.set(x, y, 79, {shape = 'WALL'}) end
          W.get(x, y, 80).subterranean = under
      end end
      for x = 74, 78 do for y = 55, 65 do W.set(x, y, 79, {shape = 'EMPTY', liquid = true, depth = 7}) end end
    ''', ground, underground)


@test('a roofed draw with no subterranean designation fails the fresh cistern survey')
def _():
    lua, builder, ground, _, feature = world()
    cistern_ground(lua, ground, False)
    answer = builder.plan_cistern(1, 1, lua.table_from({'seconds': 10}))
    assert isinstance(answer, tuple) and answer[0] is None
    assert feature.actions.receiving_switch(lua.table_from({'winter': False})).changed
    assert builder.plan_cistern(1, 1, lua.table_from({'seconds': 10})).cistern is not None


@test('a flooded or frozen shoulder breaks a normally walkable wagon envelope')
def _():
    lua, builder, ground, way, _ = world()
    for props in ({'material': 'FROZEN_LIQUID'}, {'material': 'POOL'}, {'material': 'STONE', 'liquid': True, 'depth': 1}):
        ground.set(52, 61, 80, lua.table_from(props))
        assert builder.wagon_fits_at(51, 60, 80)[0] is False
    ground.wagon_building = lua.table_from({'occ': 'Floored', 'kind': 'Bridge'})
    assert builder.wagon_fits_at(51, 60, 80)[0] is False
    assert way.set_winter(False).changed
    assert builder.wagon_fits_at(51, 60, 80)[0] is True


@test('native biome evidence is per tile, accepting glacier footing and holding on unknown ice')
def _():
    lua, builder, ground, _, _ = world()
    for x, expected in ((51, None), (52, 'seasonal ice'), (53, 'ice of unknown footing')):
        ground.set(x, 61, 80, lua.table_from({'material': 'FROZEN_LIQUID'}))
        fit, details = builder.wagon_fits_at(x, 60, 80)
        assert fit is (expected is None)
        if expected:
            assert details[1].what == expected
        ground.get(x, 61, 80).material = 'STONE'


@test('rechecking a dry cistern vessel and draw requires both to read as underground')
def _():
    lua, builder, ground, _, _ = world()
    cistern_ground(lua, ground, True)
    plan = builder.plan_cistern(1, 1, lua.table_from({'seconds': 10}))
    assert builder.cistern_plan_valid(plan) is True
    vessel = ground.get(plan.cistern.x1, plan.cistern.y1, plan.cistern.z)
    vessel.subterranean = False
    assert 'vessel is not underground' in builder.cistern_plan_valid(plan)[1]
    vessel.subterranean = True
    draw = ground.get(plan.well.x, plan.well.y, plan.well.z)
    draw.subterranean = None
    assert 'floor is not underground' in builder.cistern_plan_valid(plan)[1]


@test('a loaded wagon claim survives an unreadable shoulder, then is checked or blocked by fresh ground')
def _():
    lua, builder, ground, way, _ = world()
    lua.execute('''local B, W = ...
      local start, path = {x = 50, y = 50, z = 80, why = 'depot'}, {}
      for x = 0, 51 do for y = 49, 51 do W.set(x, y, 80, {shape = 'FLOOR'}) end end
      for x = start.x, 1, -1 do path[#path + 1] = {x = x, y = 50, z = 80} end
      df.global.world.buildings.other.TRADE_DEPOT = {{centerx = start.x, centery = start.y, z = start.z}}
      B.site_put('ai-overseer/wagon_way', {from = start, path = path, state = 'clear', looked = 0})
      local tile = B.tile_info
      B.tile_info = function(x, y, z)
        if W.unreadable and x == 30 and y == 49 and z == 80 then return nil end
        return tile(x, y, z)
      end
    ''', builder, ground)
    ground.tick = 1
    ground.unreadable = True
    assert way.report().state == 'checking' and way.report().eligible
    assert way.step(None, False).waiting and way.claimed(30, 49, 80)
    assert way.report().looked == 0 and way.report().state == 'checking'
    ground.unreadable = False
    assert way.step(None, False).clear and way.report().state == 'clear'
    ground.tick = 100800
    ground.set(30, 49, 80, lua.table_from({'liquid': True, 'depth': 1}))
    assert way.report().eligible and way.report().state == 'checking'
    assert way.step(None, False).rejected and way.report().state == 'blocked'
    assert way.claimed(30, 49, 80)
    ground.tick = 100800 + 1200
    ground.get(30, 49, 80).liquid = False
    ground.get(30, 49, 80).depth = 0
    ground.get(49, 49, 80).material = 'POOL'
    result = way.step(None, False)
    assert result.rejected and 'pool' in result.error and way.report().state == 'blocked'
    assert way.claimed(49, 49, 80)


@test('a winter-blocked origin cannot be used to seed a new permanent route')
def _():
    lua, builder, ground, way, _ = world()
    for x in range(0, 54):
        for y in range(49, 52):
            ground.set(x, y, 80, lua.table_from({'shape': 'FLOOR'}))
    ground.get(52, 51, 80).material = 'FROZEN_LIQUID'
    origin = lua.table_from({'x': 51, 'y': 50, 'z': 80, 'why': 'depot'})
    assert way.search(origin, True) == (None, 'seasonal ice')
    assert way.set_winter(False).changed
    assert way.search(origin, True)[0] is not None


@test('the shipped planner switch reaches the action and can be turned off per fort')
def _():
    from types import SimpleNamespace
    from planner_receiving import CONFIG, switch_rule

    assert CONFIG['winter_wells_roads_on'] is True
    ctx = SimpleNamespace(cfg={'winter_wells_roads_on': False})
    actions = []
    switch_rule({'wagons_way': {'winter_on': True}}, ctx, actions, [])
    assert [p.action for p in actions] == [{'type': 'receiving_switch', 'winter': False}]


@test('a native wagon access flag cannot commission an indoor depot over rejected winter ground')
def _():
    lua, builder, _, way, _ = world()
    feature = lua.execute('''local B, source = ...
      local e = setmetatable({}, {__index = _G})
      assert(load(source, 'ai-feat-depot', 't', e))()
      B.deep_depot_status = function() return {depot = 'built', wagon_access = true} end
      B.deep_wagon_check = function() return {state = 'blocked', block = {text = 'seasonal ice at x1 y2'}} end
      return e.proven
    ''', builder, lua_source('ai-feat-depot'))
    depot = lua.table_from({'depot': lua.table_from({'x': 50, 'y': 50, 'z': 80})})
    assert feature(depot, True) == (False, 'seasonal ice at x1 y2')
    assert way.set_winter(False).changed
    assert feature(depot, True) == (True, 'the game')


if __name__ == '__main__':
    finish()
