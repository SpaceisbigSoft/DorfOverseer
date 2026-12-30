"""Join the water safety check, map adapter, and simulator on fake maps.

    python tests/test_120_water_safe_join.py
"""
from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import harness  # noqa: E402
import test_builder as TB  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

harness.RESULTS.clear()
LUA, W, B = TB.LUA, TB.W, TB.B
KEY = "ai-overseer/cistern"
CORE_SRC = module_src("ai-water-safe.lua")
WORKS_SRC = module_src("ai-water-safe-works.lua")
SIM_SRC = module_src("ai-watersim.lua")

LOAD_WORKS = r"""
local core_src, works_src, sim_src, game = ...
local function module(src, name, env)
    setmetatable(env, {__index = _G})
    assert(load(src, name, 't', env))()
    return env
end
local core = module(core_src, '@ai-water-safe.lua', {})
local sim = module(sim_src, '@ai-watersim.lua', {})
local saved = {}
game.core = function() return core end
game.sim = function() return sim end
game.now = function() return 1 end
game.homes = function() return {[1] = true} end
game.building = function() return nil end
game.load = function() return saved end
game.save = function(data) saved = data end
game.log = function() end
return module(works_src, '@ai-water-safe-works.lua', {GAME = game})
"""

BUILDER_GAME = r"""
local B, W, plan = ...
local walkable = {
    FLOOR = true, RAMP = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true,
    SHRUB = true, SAPLING = true, PEBBLES = true, BOULDER = true, BROOK_TOP = true,
}
return {
    B = function() return B end,
    T = B.tile_info,
    size = function() return W.size[1], W.size[2], W.size[3] end,
    group = function(x, y, z)
        if z ~= plan.well.z then return 0 end
        local t = B.tile_info(x, y, z)
        return t and walkable[t.shape] and 1 or 0
    end,
}
"""

STRAY_DIG = r"""
local W, plan = ...
local path = plan.tunnel_path
local intake, well = plan.intake_z or plan.cistern.z, plan.well.z
local low, high = math.min(intake, well), math.max(intake, well)
local function key(x, y) return x .. ',' .. y end
local reserved = {}
for _, p in ipairs(path) do reserved[key(p.x, p.y)] = true end
for _, p in ipairs({plan.water, plan.plug, plan.floodgate, plan.well, plan.lever, plan.shaft}) do
    reserved[key(p.x, p.y)] = true
end

local function branch(p, dx, dy)
    local cells = {}
    local function add(distance, across, z, shape)
        cells[#cells + 1] = {
            x = p.x + distance * dx - across * dy,
            y = p.y + distance * dy + across * dx,
            z = z, shape = shape,
        }
    end
    add(1, 0, intake, 'FLOOR')
    add(2, 0, low, 'FLOOR')
    for z = low + 1, high do add(2, 0, z, 'STAIR_UPDOWN') end
    for distance = 3, 5 do
        for across = -1, 1 do add(distance, across, well, 'FLOOR') end
    end

    local room = plan.cistern
    for i, c in ipairs(cells) do
        local x, y, z = c.x, c.y, c.z
        if x <= 0 or x >= W.size[1] - 1 or y <= 0 or y >= W.size[2] - 1 or reserved[key(x, y)] then
            return false
        end
        if z == room.z and x >= room.x1 and x <= room.x2 and y >= room.y1 and y <= room.y2 then
            return false
        end
        local t = W.get(x, y, z)
        if (i == 1 and t.shape ~= 'WALL') or (t.liquid and t.liquid ~= 0) then return false end
    end
    for _, c in ipairs(cells) do
        W.set(c.x, c.y, c.z, {shape = c.shape, material = 'STONE', outside = false})
    end
    return true
end

local directions = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local function try_branch(i)
    if i <= 1 or i >= #path then return false end
    for _, d in ipairs(directions) do
        if branch(path[i], d[1], d[2]) then return true end
    end
    return false
end

local middle = (#path + 1) // 2
for offset = 0, #path // 2 do
    if try_branch(middle - offset) or (offset > 0 and try_branch(middle + offset)) then return end
end
error('no room for a stray dig beside the tunnel')
"""

SMALL_GAME = r"""
local kind = ...
local hall_z = 1
local tiles, home = {}, {}
local wall = {shape = 'WALL', material = 'STONE'}
local floor = {shape = 'FLOOR', material = 'STONE', outside = false}
local function at(x, y, z) return {x = x, y = y, z = z or hall_z} end
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
local game = {
    B = function() return nil end,
    T = function(x, y, z) return tiles[key(x, y, z)] or wall end,
    size = function() return 14, 10, 6 end,
    group = function(x, y, z) return home[key(x, y, z)] and 1 or 0 end,
}
for z = hall_z, hall_z + 3 do
    tiles[key(2, 4, z)] = {shape = 'FLOOR', material = 'RIVER', liquid = true, depth = 7}
end
for x = 9, 11 do
    for y = 3, 5 do
        local k = key(x, y, hall_z)
        tiles[k], home[k] = floor, true
    end
end

local mouth = key(8, 4, hall_z)
if kind == 'pump' then tiles[mouth], home[mouth] = floor, true end
if kind == 'irrigation' then tiles[key(4, 3, hall_z)] = floor end
local function wall_hall()
    tiles[mouth], home[mouth] = nil, nil
end
local function works_trial_bad(p)
    if p.kind == 'pump' then return nil end
end

local p = {
    kind = kind, tiles = {at(4, 4), at(5, 4), at(6, 4), at(7, 4)},
    dig = {{x = 3, y = 4, z = hall_z, text = 'd'}},
    src = at(2, 4), plug = at(3, 4), gate = at(5, 4), lever = at(10, 4),
}
return game, p, wall_hall, works_trial_bad
"""


def water_works(game):
    return LUA.execute(LOAD_WORKS, CORE_SRC, WORKS_SRC, SIM_SRC, game)


def plug_shape(plan):
    return W.get(plan.plug.x, plan.plug.y, plan.intake_z or plan.cistern.z).shape


@contextmanager
def opening(plan):
    TB._cistern_game()
    fg, lv = plan.floodgate, plan.lever
    g = LUA.globals()
    gate_flags = LUA.table_from({"closed": True})
    gate = g.MKB(fg.x, fg.y, plan.intake_z, 1, LUA.table_from({"gate_flags": gate_flags, "built": True}))
    lever = g.MKB(lv.x, lv.y, plan.well.z, 2, LUA.table_from({"built": True}))
    g.LINKS[gate.id] = LUA.table_from([lever.id])

    safe = water_works(LUA.execute(BUILDER_GAME, B, W, plan))
    old_reqscript, old_command, old_state = B.reqscript, g.dfhack.run_command_silent, W.persist[KEY]
    try:
        W.persist[KEY] = LUA.table_from({"stage": "opening", "plan": plan, "lever_id": lever.id, "gate_id": gate.id})
        LUA.execute(r"""
            local B, W, plan, safe = ...
            local old = B.reqscript
            B.reqscript = function(n)
                if n == 'ai-water-safe-works' then return safe end
                return old(n)
            end
            dfhack.run_command_silent = function(cmd, a, b, id)
                W.set(plan.plug.x, plan.plug.y, plan.intake_z or plan.cistern.z, {shape = 'FLOOR'})
                return '', CR_OK
            end
        """, B, W, plan, safe)
        yield safe
    finally:
        B.reqscript = old_reqscript
        g.dfhack.run_command_silent = old_command
        W.persist[KEY] = old_state


@test("the water check passes the shaft cistern and opening digs the plug")
def _():
    plan = TB._shaft_plan()[0]
    with opening(plan) as safe:
        why, checked = safe.ask("cistern", plan, LUA.table_from({"dry_run": True}))
        assert why is None and checked is not None and checked.result.ok is True, why
        assert plug_shape(plan) == "WALL"
        r = B.cistern_step(False)
        assert plug_shape(plan) == "FLOOR", dict(r)


@test("a stray dig to the fort floor holds the cistern plug until the water check is off")
def _():
    plan = TB._shaft_plan()[0]
    with opening(plan) as safe:
        LUA.execute(STRAY_DIG, W, plan)
        old_sealed = B.cistern_sealed
        try:
            B.cistern_sealed = LUA.eval("function() return true end")
            assert plug_shape(plan) == "WALL"
            r = B.cistern_step(False)
            assert r.waiting and "the water check" in (r.error or ""), dict(r)
            assert plug_shape(plan) == "WALL"

            safe.set(LUA.table_from({"on": False}))
            r = B.cistern_step(False)
            assert "the water check" not in (r.error or ""), dict(r)
            assert plug_shape(plan) == "FLOOR", dict(r)
        finally:
            B.cistern_sealed = old_sealed


@test("the old trial skips a pump whose open gate would flood the hall")
def _():
    game, plan, wall_hall, works_trial_bad = LUA.execute(SMALL_GAME, "pump")
    safe = water_works(game)
    assert safe.body(plan.src).top == plan.src.z + 3
    assert works_trial_bad(plan) is None

    why, checked = safe.ask("pump", plan, LUA.table())
    assert why and ("stuck open" in why or "every gate open" in why), why
    assert checked.result.ok is False

    wall_hall()
    safe.begin()
    why, checked = safe.ask("pump", plan, LUA.table())
    assert why is None and checked is not None and checked.result.ok is True, why


@test("an irrigation tunnel can wet a stray dead end without flooding the hall")
def _():
    game, plan, _, _ = LUA.execute(SMALL_GAME, "irrigation")
    safe = water_works(game)
    why, checked = safe.ask("irrigation", plan, LUA.table())
    assert why is None and checked is not None and checked.result.ok is True, why
    stray = game.sim().key(4, 3, plan.src.z)
    assert (checked.result.deepest[stray] or 0) > 0


if __name__ == "__main__":
    sys.exit(finish())
