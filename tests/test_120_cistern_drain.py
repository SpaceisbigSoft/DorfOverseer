from __future__ import annotations

from pathlib import Path

from test_120_water_safe_join import B, KEY, LUA, TB, W, opening, plug_shape
from harness import finish, test

DRAIN = """
local B, W, work, safe = ...
local d = W.persist['ai-overseer/cistern']
d.drain = {state = 'pending'}
local z = work.cistern.z
local x, y = work.cistern.x2, work.cistern.y2
local mouth = {x = x, y = y + 1, z = z, shape = 'floor'}
local channel = {x = x + 1, y = y + 2, z = z, shape = 'fall'}
local basin = {x = channel.x, y = channel.y, z = z - 1, shape = 'floor'}
local design = {kind = 'below', overflow = {mouth}, plugs = {mouth}, drain = {channel}, basin = {basin}}
local old = B.reqscript
local tools = setmetatable({}, {__index = _G})
assert(load(SOURCE, '@ai-cistern-drain', 't', tools))()
tools.plan = function() return design end
tools.urgent = function() return false end
local digs = {}
tools.cut = function(_, cell)
    digs[#digs + 1] = cell
    W.set(cell.x, cell.y, cell.z, {shape = cell.shape == 'fall' and 'EMPTY' or 'FLOOR'})
    return true
end
B.reqscript = function(n)
    if n == 'ai-cistern-drain' then return tools end
    return old(n)
end
tools.reqscript = B.reqscript
for dy = -1, 1 do
    for dx = -1, 1 do
        W.set(basin.x + dx, basin.y + dy, basin.z, {shape = 'WALL', material = 'STONE'})
    end
end
for _, p in ipairs({mouth, channel, basin}) do W.set(p.x, p.y, p.z, {shape = 'WALL', material = 'STONE'}) end
return tools, digs, design
"""


def setup(plan, safe):
    path = Path(__file__).resolve().parents[1] / "lua" / "ai-cistern-drain.lua"
    LUA.globals().SOURCE = path.read_text(encoding="utf-8")
    return LUA.execute(DRAIN, B, W, plan, safe)


@test("a new cistern finishes basin and drain, then opens the mouth before asking about its intake")
def _():
    plan = TB._shaft_plan()[0]
    with opening(plan) as safe:
        tools, digs, design = setup(plan, safe)
        for _ in range(5):
            reply = B.cistern_step(False)
            if plug_shape(plan) != "WALL":
                break
        assert [digs[i].z for i in range(1, 4)] == [design.basin[1].z, design.drain[1].z, design.plugs[1].z]
        assert plan.drain.kind == "below" and plug_shape(plan) == "FLOOR", dict(reply)
        work = safe.read_work("cistern", plan)
        assert len(work.overflow) == 1 and work.grace is not None


@test("low drink postpones all extra digging until after filling and the switch disables it")
def _():
    plan = TB._shaft_plan()[0]
    with opening(plan) as safe:
        tools, digs, _ = setup(plan, safe)
        tools.urgent = LUA.eval("function() return true end")
        result = B.cistern_step(False)
        assert plug_shape(plan) == "FLOOR" and len(digs) == 0, dict(result)
        assert W.persist[KEY].drain.state == "deferred"
        assert plan.drain is None
    plan = TB._shaft_plan()[0]
    with opening(plan) as safe:
        _, digs, _ = setup(plan, safe)
        result = B.cistern_step(False, None, None, False, False)
        assert plug_shape(plan) == "FLOOR" and len(digs) == 0, dict(result)





@test("the builder defers above 50,000 thirst or below five accessible drinks per citizen")
def _():
    source = (Path(__file__).resolve().parents[1] / "lua" / "ai-cistern-drain.lua").read_text(encoding="utf-8")
    LUA.execute("""
        local src = ...
        local dwarf = {counters2 = {thirst_timer = 50000}}
        local keg = {getStackSize = function() return 5 end}
        local env = setmetatable({
            dfhack = {units = {getCitizens = function() return {dwarf} end}},
            df = {global = {world = {items = {other = {DRINK = {keg}}}}}},
        }, {__index = _G})
        assert(load(src, '@ai-cistern-drain', 't', env))()
        local B = {item_held = function() return false end}
        assert(not env.urgent(B))
        dwarf.counters2.thirst_timer = 50001
        assert(env.urgent(B))
        dwarf.counters2.thirst_timer = 50000
        keg.getStackSize = function() return 4 end
        assert(env.urgent(B))
        keg.getStackSize = function() return 6 end
        B.item_held = function() return true end
        assert(env.urgent(B))
    """, source)


@test("a prepared drain stays plugged if the real cut or the simulated check fails")
def _():
    for refuse_cut in (True, False):
        plan = TB._shaft_plan()[0]
        with opening(plan) as safe:
            tools, digs, design = setup(plan, safe)
            if refuse_cut:
                tools.cut = LUA.eval("function() return false end")
            else:
                tools.approve = LUA.eval("function() return false end")
            B.cistern_step(False)
            mouth = design.plugs[1]
            assert W.get(mouth.x, mouth.y, mouth.z).shape == "WALL"
            assert plan.drain is None and W.persist[KEY].drain.state == "unavailable"
            assert len(digs) == (0 if refuse_cut else 2)


@test("a deferred drain is dug when the filled cistern's gate is shut")
def _():
    plan = TB._shaft_plan()[0]
    with opening(plan) as safe:
        tools, digs, _ = setup(plan, safe)
        state = W.persist[KEY]
        state.drain.state = "deferred"
        B.cistern_step(False)
        assert len(digs) == 0
        state.stage = "done"
        gate = LUA.eval("function(p, z) return dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, z)) end")(
            plan.floodgate, plan.intake_z)
        gate.gate_flags.closed = True
        W.set(plan.well.x, plan.well.y, plan.cistern.z,
              LUA.table_from({"shape": "FLOOR", "liquid": True, "depth": 6}))
        tools.urgent = LUA.eval("function() return true end")
        assert not B.cistern_status().drain_pending
        tools.urgent = LUA.eval("function() return false end")
        assert B.cistern_status().drain_pending
        for _ in range(4):
            result = B.cistern_step(False)
            if plan.drain:
                break
        assert plan.drain and len(digs) == 3 and gate.gate_flags.closed
        assert result.ok and result.drain == "built"


@test("the deferred drain stays plugged while the source is frozen")
def _():
    plan = TB._shaft_plan()[0]
    with opening(plan) as safe:
        _, digs, _ = setup(plan, safe)
        state = W.persist[KEY]
        state.stage, state.drain.state = "done", "deferred"
        W.set(plan.well.x, plan.well.y, plan.cistern.z,
              LUA.table_from({"shape": "FLOOR", "liquid": True, "depth": 6}))
        W.set(plan.water.x, plan.water.y, plan.intake_z,
              LUA.table_from({"shape": "WALL", "material": "FROZEN_LIQUID", "liquid": False}))
        assert not B.cistern_status().drain_pending
        B.cistern_step(False)
        assert len(digs) == 0 and plan.drain is None


@test("the real planner and water check agree on a cistern in the works_dry rock")
def _():
    from works_dry import LAY
    from test_120_water_safe_join import water_works

    root = Path(__file__).resolve().parents[1]
    plain = LUA.execute(LAY, W, B)
    plain.plain(70, 70, 16)
    plain.box(47, 23, 58, 43, 6, LUA.table_from({
        "shape": "FLOOR", "material": "STONE", "liquid": True, "depth": 7,
    }))
    plain.put(33, 33, 7, LUA.table_from({"shape": "FLOOR", "material": "STONE"}))
    plain.put(34, 33, 7, LUA.table_from({"shape": "FLOOR", "material": "STONE"}))
    body = LUA.execute("""
        local W, B = ...
        return {
            T = W.peek,
            size = function() return table.unpack(W.size) end,
            group = function(x, y, z) return z == 7 and y == 33 and (x == 33 or x == 34) and 1 or 0 end,
        }
    """, W, B)
    safe = water_works(body)
    plan, state = LUA.execute("""
        local plain, safe, src, pure_src, core_src = ...
        local function module(source)
            local env = setmetatable({}, {__index = _G})
            assert(load(source, 'module', 't', env))()
            return env
        end
        local tools, pure, core = module(src), module(pure_src), module(core_src)
        local marked, order = {}, {}
        local work = {
            v = 2,
            cistern = {x1 = 31, x2 = 35, y1 = 31, y2 = 35, z = 6},
            well = {x = 33, y = 33, z = 7}, lever = {x = 34, y = 33, z = 7},
            floodgate = {x = 36, y = 33}, plug = {x = 46, y = 33}, water = {x = 47, y = 33},
            tunnel_path = {},
        }
        for x = 36, 46 do work.tunnel_path[#work.tunnel_path + 1] = {x = x, y = 33} end
        local function key(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
        tools.reqscript = function(name)
            if name == 'ai-water-drain' then return pure end
            if name == 'ai-water-safe' then return core end
            if name == 'ai-water-safe-works' then return safe end
            assert(name == 'ai-waterworks')
            return {
                dig_now = function(x, y, z)
                    local k = key(x, y, z)
                    order[#order + 1] = k
                    plain.put(x, y, z, {shape = marked[k] == 'h' and 'EMPTY' or 'FLOOR', material = 'STONE'})
                end,
            }
        end
        tools.urgent = function() return false end
        local map = {
            tile_info = safe.GAME.T,
            walk_group = safe.GAME.group,
            citizen_groups = function() return {[1] = true} end,
            CISTERN_LEVEL_MIN = 4,
            dig_check_tiles = function() end,
            designate = function(cells, z)
                local cell = cells[1]
                marked[key(cell.x, cell.y, z)] = cell.text
                return true
            end,
        }
        local state = {state = 'pending'}
        tools.prepare(map, work, state)
        assert(state.state == 'planned', state.why)
        for _ = 1, 8 do
            tools.step(map, work, state, false)
            if state.state ~= 'planned' then break end
        end
        assert(state.state == 'built', state.why)
        local mouth = work.drain.plugs[1]
        assert(order[#order] == key(mouth.x, mouth.y, mouth.z))
        return work, state
    """, plain, safe, *[(root / "lua" / filename).read_text(encoding="utf-8")
                       for filename in ("ai-cistern-drain.lua", "ai-water-drain.lua", "ai-water-safe.lua")])
    assert state.state == "built" and plan.drain.kind == "below" and len(plan.drain.basin) == 37
    why, checked = safe.ask("cistern", plan, LUA.table_from({"dry_run": True}))
    assert why is None and checked.result.ok, why
    assert [c.name for c in checked.result.cases.values()] == ["shut", "open", "stuck its gate", "overflow blocked"]


if __name__ == "__main__":
    finish()
