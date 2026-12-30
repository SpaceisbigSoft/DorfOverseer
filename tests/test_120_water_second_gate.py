from __future__ import annotations

from pathlib import Path

from test_120_water_safe_join import B, LUA
from harness import finish, test


ROOT = Path(__file__).resolve().parents[1]


def run(code):
    LUA.execute("""
        local src = ...
        G = setmetatable({}, {__index = _G})
        assert(load(src, '@ai-water-second-gate', 't', G))()
        function line(n)
            local path = {}
            for x = 1, n do path[x] = {x = x, y = 50} end
            return path
        end
    """, (ROOT / "lua" / "ai-water-second-gate.lua").read_text(encoding="utf-8"))
    LUA.execute(code)


@test("the second gate has three tiles of separation and never occupies the plug")
def _():
    run("""
        local p = line(6)
        local at = assert(G.site(p, p[1], 10, function(i) return i ~= 4 end))
        assert(at.x == 5 and at.z == 10)
        assert(G.site(line(4), p[1], 10, function() return true end) == nil)
    """)


@test("an urgent shortage may keep the original gate before hardware is placed")
def _():
    run("""
        local state = {}
        local ctx = {
            eligible = function() return true end,
            count = function() return 3 end,
            choose = function() return {x = 4}, {x = 1} end,
            urgent = function() return false end,
        }
        assert(G.prepare(ctx, state, false):match('4'))
        assert(state.phase == 'parts' and state.gate == nil)
        ctx.urgent = function() return true end
        assert(G.prepare(ctx, state, false) == nil)
        assert(state.phase == 'single')
    """)


@test("a short high intake can keep one gate only with a stuck-open check")
def _():
    run("""
        local p = {
            cistern = {z = 7}, well = {x = 0, y = 50, z = 8},
            floodgate = {x = 1, y = 50}, lever = {x = 0, y = 52},
            tunnel_path = line(4), plug = {x = 4, y = 50}, water = {x = 5, y = 50},
        }
        G.reqscript = function(name)
            if name == 'ai-water-safe-works' then return {body = function() return {top = 9} end} end
            if name == 'ai-gates' then return {free_mechanisms = function() return {} end} end
            return {urgent = function() return false end}
        end
        local B = {
            citizen_positions = function() return {} end,
            citizen_groups = function() return {} end,
            load_floors = function() return {} end,
            cistern_lever_spot = function() return {x = 1, y = 52} end,
        }
        local d = {plan = p, second = {}}
        assert(G.before_plug('cistern', B, d, true) == nil)
        assert(not p.check_stuck and not next(d.second))
        assert(G.before_plug('cistern', B, d, false) == nil)
        assert(d.second.phase == 'single' and p.check_stuck and not p.gate2)
    """)


@test("each gate must open and then shut under its own lever before the intake is ready")
def _():
    run("""
        local gates = {{id = 1, closed = true}, {id = 2, closed = true}}
        local state, pulls = {}, {}
        local ctx = {
            read = function(index) return gates[index], index + 10 end,
            linked = function(id, lever) return id + 10 == lever end,
            set = function(id, shut)
                pulls[#pulls + 1] = {id, shut}
                gates[id - 10].closed = shut
                return true
            end,
        }
        assert(G.prove(ctx, state, true))
        assert(#pulls == 0 and next(state) == nil)
        for _ = 1, 10 do
            if not G.prove(ctx, state, false) then break end
        end
        assert(state.proven and gates[1].closed and gates[2].closed and #pulls == 4)
        for i = 1, 2 do
            assert(pulls[i * 2 - 1][1] == i + 10 and not pulls[i * 2 - 1][2])
            assert(pulls[i * 2][1] == i + 10 and pulls[i * 2][2])
        end
    """)


@test("shutting tries the remaining gate even when the first fails")
def _():
    run("""
        local calls = {}
        local ctx = {
            read = function(index) return {id = index, closed = false}, index + 10 end,
            linked = function() return true end,
            set = function(id, shut)
                calls[#calls + 1] = id
                assert(shut)
                return id == 12
            end,
        }
        assert(G.move(ctx, true) == false)
        assert(#calls == 2 and calls[1] == 11 and calls[2] == 12)
    """)





@test("both water works build and independently prove the extra gate on a high feed")
def _():
    run("""
        for _, kind in ipairs({'cistern', 'reserve'}) do
            local buildings, links, started = {}, {[1] = {11}}, {}
            local p = {
                x = 0, y = 50, zw = 11, zr = 10,
                cistern = {x1 = -2, x2 = 0, y1 = 48, y2 = 52, z = 10},
                well = {x = 0, y = 50, z = 11},
                gate = {x = 3, y = 50}, floodgate = {x = 3, y = 50}, lever = {x = 0, y = 52, z = 11},
                tunnel = line(10), tunnel_path = line(10), plug = {x = 10, y = 50}, water = {x = 11, y = 50},
            }
            local function key(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
            buildings[key(3, 50, 10)] = {id = 1, built = true, closed = true}
            local available, dry, occupied = 3, true, true
            G.reqscript = function(name)
                if name == 'ai-water-safe-works' then return {body = function() return {top = 11} end} end
                if name == 'ai-cistern-drain' then return {urgent = function() return false end} end
                if name == 'ai-waterworks' then
                    return {gate_moving = function() end, building = function(x, y, z) return buildings[key(x, y, z)] end}
                end
                assert(name == 'ai-gates')
                return {
                    lever_links = function() return links end,
                    link_lever = function(lever, gate) links[gate] = {lever}; return {ok = true} end,
                    free_mechanisms = function()
                        local out = {}; for i = 1, available do out[i] = i end; return out
                    end,
                }
            end
            local B = {
                citizen_positions = function() return {{x = 0, y = 50, z = 12}} end,
                citizen_groups = function() return {[1] = true} end,
                load_floors = function() return {floors = {{stair = {x = 0, y = 50}, z = 8}}} end,
                walk_group = function(x, y, z) return x == 0 and y == 50 and z == 8 and 1 or 0 end,
                cistern_gate_holds = function(_, i) return i > 2 end,
                cistern_lever_spot = function(_, _, z, used)
                    assert(used.x == 0 and used.y == 52)
                    return {x = 0, y = 53, z = z}
                end,
                tile_info = function(x) return x == 10 and {shape = 'WALL'} or {shape = 'FLOOR'} end,
                units_on_tiles = function() return occupied and 1 or 0 end,
                designate = function(tiles, z)
                    assert(not dry and not buildings[key(3, 50, 10)].closed)
                    local at = tiles[1]
                    if at.text == 'x' then
                        buildings[key(at.x, at.y, z)] = {id = 2, built = true, closed = true}
                    else
                        buildings[key(at.x, at.y, z)] = {id = 12, built = true}
                    end
                    return true
                end,
                cancel_lever_pulls = function() end,
                pull = function(lever)
                    assert(not dry)
                    local g = lever == 11 and buildings[key(3, 50, 10)] or buildings[key(6, 50, 10)]
                    g.closed = not g.closed
                    started[#started + 1] = {lever, g.closed}
                    return true
                end,
            }
            local d = {plan = p, second = {}, lever_id = 11}
            assert(G.before_plug(kind, B, d, true) and next(d.second) == nil)
            dry = false
            assert(G.before_plug(kind, B, d, false):match('4') and d.second.need == 1)
            available = 4
            for _ = 1, 20 do
                local wait = G.before_plug(kind, B, d, false)
                if not wait then break end
                if wait:match('everyone to leave') then
                    assert(#started == 1 and links[2][1] == 12)
                    occupied = false
                end
            end
            assert(not occupied and p.gate2.x == 6 and p.lever2.y == 53 and d.second.proven and #started == 6)
            assert(G.operate(kind, B, d, false, true) and #started == 8)
            assert(started[7][1] == 12 and started[8][1] == 11)
            assert(G.operate(kind, B, d, true, true) and #started == 10)
            assert(started[9][2] and started[10][2])
        end
    """)


@test("a cistern with only one gate open needs a shutoff and still cannot fill")
def _():
    run("""
        local g = {id = 2, closed = false, built = true}
        local motion
        G.reqscript = function()
            return {
                building = function() return g end,
                gate_moving = function() return motion end,
            }
        end
        second_test_gate = g
        second_test_motion = function(value) motion = value end
    """)
    LUA.execute("""
        local B = ...
        local old = B.reqscript
        B.reqscript = function(name)
            if name == 'ai-water-second-gate' then return G end
            if name == 'ai-waterworks' then return {gate_moving = function() end} end
            return old(name)
        end
        local ok, why = pcall(function()
            local p = {gate2 = {x = 6, y = 50, z = 10}}
            local first = {id = 1, closed = true, built = true}
            local any, blocked = B.cistern_gate_states(p, first)
            assert(any and blocked)
            first.closed = false
            any, blocked = B.cistern_gate_states(p, first)
            assert(any and not blocked)
            second_test_motion('closing')
            any, blocked = B.cistern_gate_states(p, first)
            assert(any and blocked)
            second_test_motion(nil)
            second_test_gate.closed = true
            any, blocked = B.cistern_gate_states(p, first)
            assert(any and blocked)
        end)
        B.reqscript = old
        assert(ok, why)
    """, B)


@test("the simulator refuses one stuck gate and accepts either stuck gate in a pair")
def _():
    def read_lua(name):
        return (ROOT / "lua" / (name + ".lua")).read_text(encoding="utf-8")

    LUA.execute("""
        local core, sim = ...
        local function module(src)
            local env = setmetatable({}, {__index = _G})
            assert(load(src, 'module', 't', env))()
            return env
        end
        core, sim = module(core), module(sim)
        local o = {sim = sim, open = {}, gates = {{x = 52, y = 50, z = 10, name = 'first gate'}},
                   sources = {{x = 50, y = 50, z = 10, top = 9, rate = 0.25}}, grace = 100, steps = 1600}
        for x = 50, 80 do o.open[#o.open + 1] = {x = x, y = 50, z = 10, shape = 'floor'} end
        function o.tile(x, y, z)
            return x == 81 and y == 50 and z == 10 and sim.FLOOR or sim.SOLID
        end
        function o.dwarf(x, y, z)
            return x == 81 and y == 50 and z == 10 and 'in' or nil
        end
        local r = core.check(o)
        assert(not r.ok and r.case == 'stuck first gate', r.why)
        o.gates[2] = {x = 55, y = 50, z = 10, name = 'second gate'}
        r = core.check(o)
        assert(r.ok and r.cases[3].name == 'stuck first gate' and r.cases[4].name == 'stuck second gate', r.why)
    """, read_lua("ai-water-safe"), read_lua("ai-watersim"))





@test("the cistern and reserve map readers pass two gates and a separate dry lever to the check")
def _():
    from test_120_water_safe_works import run_lua

    run_lua("""
        for _, kind in ipairs({'cistern', 'reserve'}) do
            local p = kind == 'cistern' and cistern(true) or reserve()
            p.check_stuck = true
            local one = assert(work.read_work(kind, p))
            assert(#one.gates == 1 and one.grace == 100)
            local first = one.gates[1]
            p.gate2 = {x = first.x + 3, y = first.y, z = first.z}
            p.lever2 = {x = one.lever.x, y = one.lever.y + 1, z = one.lever.z}
            local two = assert(work.read_work(kind, p))
            assert(#two.gates == 2 and two.grace == 100)
            assert(two.gates[1].name == 'first gate' and two.gates[2].name == 'second gate')
            assert(two.gates[2].x - two.gates[1].x == 3 and two.lever2.y == two.lever.y + 1)
        end
    """)


@test("the default leaves the new control enabled and an explicit off reaches the cistern action")
def _():
    from planner_config import PLANNER_CONFIG
    from planner_wells_winter import _survey_cistern
    from planner_lake_cistern import second_gate_parts

    assert PLANNER_CONFIG["water_second_gate_on"] is True
    for enabled in (True, False):
        proposals = []
        cfg = {**PLANNER_CONFIG, "water_second_gate_on": enabled}
        _survey_cistern({}, cfg, proposals, {"source": "pool", "elevation": 40, "tunnel": 8}, "winter", 4)
        assert proposals[0].action.get("second_gate", True) is enabled
    orders = []
    second_gate_parts({"orders": []}, {"second_need": 3, "second_floodgate": True}, orders, "cistern_parts")
    assert [(p.action["recipe"], p.action["amount"]) for p in orders] == [("mechanisms", 3), ("stone_floodgate", 1)]


if __name__ == "__main__":
    finish()
