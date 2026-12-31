"""Write boundaries for the live paving stage, without starting a game."""
from pathlib import Path

from harness import finish, need_lua, test

need_lua()
from lupa.lua53 import LuaRuntime


@test("dry run writes nothing, live paving claims first, and reload reconciles one owned job")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-dry-front.lua"
    lua = LuaRuntime()
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'dry-front', 't', env))()
        assert(env.step, 'missing live apron step')
        local p = {x = 4, y = 5, z = 6, kind = 'pave', stands = {{x = 4, y = 6, z = 6}}}
        local plan = {front = {}, pave = {p}, cut = {}}
        local state, calls, status, calm, save_ok = {}, {}, 'none', true, true
        env.GAME = {
            load = function() return state, true end,
            save = function(r)
                table.insert(calls, 'save')
                if not save_ok then return false end
                state = r
                return true
            end,
            quiet = function() return calm end,
            front = function() return {} end,
            context = function() return {} end,
            planner = function() return {
                plan_apron = function() return plan end,
                validate_apron = function() return true end,
            } end,
            ready = function() return true end,
            pending = function() return status end,
            stone = function() return {item = 19} end,
            check = function() table.insert(calls, 'dry'); return true end,
            make = function()
                assert(state.plan == plan and state.pending and state.pending.item == 19, 'unclaimed placement')
                table.insert(calls, 'make'); status = 'pending'; return 12
            end,
            pause = function() table.insert(calls, 'pause'); status = 'paused'; return true end,
            resume = function() table.insert(calls, 'resume'); status = 'pending'; return true end,
            watch = function() end,
        }
        assert(env.step{dry_run = true}.ok and #calls == 1 and calls[1] == 'dry' and not state.plan)
        calls, save_ok = {}, false
        assert(not env.step{}.ok and table.concat(calls, ',') == 'dry,save' and status == 'none')
        calls, save_ok = {}, true
        assert(env.step{}.ok and table.concat(calls, ',') == 'dry,save,make,save')
        calls = {}
        assert(env.step{}.waiting and #calls == 0, 'reload duplicated a construction')
        calm = false
        assert(env.follow() and status == 'paused' and table.concat(calls, ',') == 'pause')
        assert(not env.step{}.ok and state.plan == plan)
        calm, calls = true, {}
        assert(env.step{}.ok and status == 'pending' and table.concat(calls, ',') == 'resume')
        status, calls = 'done', {}
        assert(env.step{}.done and state.done == 1 and not state.pending and state.plan == plan)
        assert(env.step{enabled = false}.ok and state.enabled == false and state.plan == plan)
    """, path.read_text(encoding="utf-8") if path.exists() else "")


@test("the native apron survey follows an open hatch and bridge and uses the fresh wagon footprint")
def _():
    root = Path(__file__).resolve().parents[1]
    lua = LuaRuntime()
    lua.execute(r"""
        local native, pure = ...
        assert(load(pure))()
        local env = setmetatable({}, {__index = _G})
        assert(load(native, 'dry-front-game', 't', env))()
        local function p(x, y, z) return {x = x, y = y, z = z or 10} end
        local function key(x, y, z) return z * 4096 * 4096 + y * 4096 + x end
        local bridge, hatch = p(20, 20), p(18, 20)
        hatch.id = 1
        local function build(kind, id)
            return {id = id, getType = function() return kind end, getBuildStage = function() return 1 end,
                    getMaxBuildStage = function() return 1 end, door_flags = {forbidden = false},
                    gate_flags = {raised = false, raising = false, lowering = false, collapsing = false}}
        end
        local br, lid = build(1, 2), build(2, 1)
        local entry = {kind = 'surface', gatehouse = 'standing', gatehouse_bridge = bridge}
        local wing = {'20,16,10', '20,17,10', '20,18,10', '20,22,10', '20,23,10', '20,24,10'}
        local function tile(x, y, z)
            local shape = z > 10 and 'EMPTY' or z < 10 and 'WALL' or 'FLOOR'
            local mat, busy = 'STONE', false
            if x == 18 and y == 20 then
                if z == 9 then shape = 'STAIR_UP' end
                if z == 10 then shape, busy = 'STAIR_DOWN', true end
            elseif x == 20 and z == 10 then
                if y == 20 then busy = true end
                if math.abs(y - 20) >= 2 and math.abs(y - 20) <= 4 then shape, mat = 'WALL', 'CONSTRUCTION' end
            end
            return {shape = shape, material = mat, outside = z >= 10, hidden = false, liquid = false, aquifer = false,
                    feature = false, warm = false, designated = false, building = busy}
        end
        local gates = {GATES = {scanned = true, entrances = {entry}}, key = key,
                       lid_hatch = function() return hatch end, door_shut = function() return false end,
                       wing_pieces_of = function() return wing end, deep_road_keys = function() return {} end}
        local way, bounds = {}, {}
        function way.checked_route() return {p(24, 20)}, bounds end
        local builder = {tile_info = tile, add_work_boxes = function() return {} end, projects_read_only = function() return {list = {}} end,
                         job_tiles = function() return {} end, zone_types = function() return {} end, work_at = function() end}
        local none = function() return {} end
        local bay, canopy, bolts
        local modules = {
            ['ai-gates'] = gates, ['ai-wagon-way'] = way, ['ai-builder'] = builder, ['ai-fire-deck'] = {dry_front_boxes = none},
            ['ai-feat-siege'] = {records = none},
            ['ai-receiving'] = {boxes = none, wagon_blocker = function() return bay end},
            ['ai-apron-canopy'] = {pending_blocker = function() return canopy end},
            ['ai-ready-bolts'] = {boxes = function() return bolts or {} end},
        }
        env.reqscript = function(name) return modules[name] or {boxes = none} end
        env.xyz2pos = p
        env.df = {building_type = {Bridge = 1, Hatch = 2}, global = {world = {units = {active = {}}}}}
        env.dfhack = {maps = {getTileSize = function() return 40, 40, 13 end},
                      buildings = {findAtTile = function(q)
                          if q.z == 10 and q.y == 20 then return (q.x == 18 and lid) or (q.x == 20 and br) or nil end
                      end}}
        local front = assert(env.GAME.front())
        local snap = assert(env.GAME.context(front, 0))
        local apron, why = plan_apron(front, snap)
        assert(apron and #apron.pave == 12, why)
        bounds[key(21, 18, 10)] = true
        snap = assert(env.GAME.context(front, 0))
        apron, why = plan_apron(front, snap)
        assert(not apron and why:find('wagon envelope'), why)
        bounds[key(21, 18, 10)] = nil
        bay = function(x, y, z) return x == 21 and y == 18 and z == 10 end
        apron, why = plan_apron(front, assert(env.GAME.context(front, 0)))
        assert(not apron and why:find('depot transfer bay'), why)
        bay = nil
        canopy = function(x, y, z) return x == 21 and y == 18 and z == 10 end
        apron, why = plan_apron(front, assert(env.GAME.context(front, 0)))
        assert(not apron and why:find('tree is being felled'), why)
        canopy = nil
        bolts = {{x1 = 21, x2 = 21, y1 = 18, y2 = 18, z = 9}}
        apron, why = plan_apron(front, assert(env.GAME.context(front, 0)))
        assert(not apron and why:find('competing work'), why)
        br.gate_flags.raised = true
        assert(not env.GAME.front(), 'a raised bridge is unavailable')
    """, (root / "lua/ai-dry-front-game.lua").read_text(encoding="utf-8"),
        (root / "lua/ai-dry-front-plan.lua").read_text(encoding="utf-8"))


if __name__ == "__main__":
    finish()
