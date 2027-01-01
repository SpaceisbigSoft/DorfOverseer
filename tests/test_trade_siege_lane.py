"""Travel role checks read native mechanism and pending-job targets."""
from pathlib import Path

from harness import finish, test
from lupa.lua53 import LuaRuntime


@test("a travel lever must have its intended live target and no unrelated native refs")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-trade-siege-lane.lua"
    lua = LuaRuntime()
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'trade-siege-lane', 't', env))()
        assert(env.check, 'missing travel preflight')
        local function ref(t, id) return {getType = function() return t end, building_id = id} end
        local buildings = {}
        local lv = {id = 1, trap_type = 4, linked_mechanisms = {}, jobs = {}, getType = function() return 3 end}
        local br = {id = 2, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
        buildings[1], buildings[2], buildings[3] = lv, br, {id = 3}
        env.df = {general_ref_type = {BUILDING_HOLDER = 0, BUILDING_TRIGGERTARGET = 1},
                  job_type = {LinkBuildingToTrigger = 2}, building_type = {Trap = 3}, trap_type = {Lever = 4},
                  building = {find = function(id) return buildings[id] end}}
        env.on = function() return true end
        assert(env.check(1, 2, 'link', nil, true))
        local h, t = ref(0, 2), ref(1, 3)
        lv.linked_mechanisms = {{general_refs = {h, t}}}
        assert(not env.check(1, 2, 'pull', nil, true), 'mixed native refs')
        lv.linked_mechanisms = {{general_refs = {ref(1, 2)}}}
        assert(env.check(1, 2, 'pull', nil, true))
        lv.linked_mechanisms[1].general_refs[2] = ref(1, 99)
        assert(not env.check(1, 2, 'pull', nil, true), 'missing target')
        lv.linked_mechanisms = {}
        local j = {job_type = 2, general_refs = {ref(0, 1), ref(1, 2)}}
        lv.jobs[1] = j
        assert(env.check(1, 2, 'resume', nil, true))
        assert(not env.check(1, 2, 'link', nil, true))
        j.general_refs[3] = ref(1, 3)
        assert(not env.check(1, 2, 'resume', nil, true), 'mixed pending refs')
        env.on = function() return false end
        assert(env.check(1, 2, 'pull', nil, true), 'switch off')
    """, path.read_text(encoding="utf-8"))


@test("stale mechanisms and refs leave each readable trigger-linked travel span visible to the guard")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-trade-siege-lane.lua"
    LuaRuntime().execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'trade-siege-lane', 't', env))()
        local function ref(id) return {getType = function() return 1 end, building_id = id} end
        local a, b, ordinary = {id = 2}, {id = 3}, {id = 4}
        a.getType, b.getType, ordinary.getType = function() return 4 end, function() return 4 end, function() return 4 end
        local lever = {id = 1, linked_mechanisms = {
            setmetatable({}, {__index = function() error('unreadable mechanism') end}),
            {general_refs = {ref(99), {getType = function() error('unreadable ref') end}, ref(2), ref(3), ref(4), ref(3)}},
        }}
        local buildings = {[1] = lever, [2] = a, [3] = b, [4] = ordinary}
        env.df = {general_ref_type = {BUILDING_HOLDER = 0, BUILDING_TRIGGERTARGET = 1}, building_type = {Bridge = 4},
                  building = {find = function(id) return buildings[id] end}}
        env.on = function() return true end
        env.travel_target = function(target) return target ~= ordinary end
        local spans = {a}
        env.add_span_targets(1, spans)
        assert(#spans == 2 and spans[1] == a and spans[2] == b, 'a bad ref hid the span or added a duplicate')
        env.on = function() return false end
        spans = {}
        env.add_span_targets(1, spans)
        assert(#spans == 0, 'switch off')
    """, path.read_text(encoding="utf-8"))


@test("linking an ordinary gate preserves a travel lever's live and pending exclusive target")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-trade-siege-lane.lua"
    LuaRuntime().execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'trade-siege-lane', 't', env))()
        local function ref(id) return {getType = function() return 1 end, building_id = id} end
        local lever = {id = 1, trap_type = 4, linked_mechanisms = {}, jobs = {}, getType = function() return 3 end}
        local buildings = {lever, {id = 2}, {id = 3}, {id = 4}}
        env.df = {general_ref_type = {BUILDING_HOLDER = 0, BUILDING_TRIGGERTARGET = 1},
                  job_type = {LinkBuildingToTrigger = 2}, building_type = {Trap = 3}, trap_type = {Lever = 4},
                  building = {find = function(id) return buildings[id] end}}
        env.on = function() return true end
        env.travel_target = function(b) return b.id == 2 end
        lever.linked_mechanisms = {{general_refs = {ref(2)}}}
        assert(not env.check(1, 3, 'link'), 'live travel target')
        assert(env.check(1, 3, 'pull'), 'ordinary pull uses the existing checks')
        lever.linked_mechanisms[1].general_refs = {ref(4)}
        assert(env.check(1, 3, 'link'), 'ordinary targets may share a lever')
        lever.jobs[1] = {job_type = 2, general_refs = {ref(2)}}
        assert(not env.check(1, 3, 'link'), 'pending travel target')
        assert(not env.check(1, 3, 'resume'), 'cannot resume a mixed link')
        lever.jobs[1].general_refs = {ref(99)}
        assert(not env.check(1, 3, 'link'), 'unreadable pending target')
        env.on = function() return false end
        assert(env.check(1, 3, 'link'), 'switch off')
    """, path.read_text(encoding="utf-8"))


@test("the saved deep depot bridge is a travel target before the entrance scan or wagon route")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-trade-siege-lane.lua"
    LuaRuntime().execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'trade-siege-lane', 't', env))()
        local function ref(t, id) return {getType = function() return t end, building_id = id} end
        local bridge = {id = 2, x1 = 10, x2 = 12, y1 = 20, y2 = 20, z = 3, getType = function() return 5 end}
        local door = {id = 3, x1 = 16, x2 = 16, y1 = 20, y2 = 20, z = 3, getType = function() return 6 end}
        local lever = {id = 1, trap_type = 4, linked_mechanisms = {{general_refs = {ref(1, 2)}}},
                       jobs = {}, getType = function() return 3 end}
        local buildings = {lever, bridge, door}
        local record = {stage = 'placed', gate = {x = 10, y = 20, z = 3, w = 3, h = 1}}
        env.df = {general_ref_type = {BUILDING_HOLDER = 0, BUILDING_TRIGGERTARGET = 1},
                  job_type = {LinkBuildingToTrigger = 2}, building_type = {Trap = 3, Bridge = 5}, trap_type = {Lever = 4},
                  building = {find = function(id) return buildings[id] end}}
        local modules = {
            ['ai-gates'] = {entrance_of_piece = function() return nil end},
            ['ai-builder'] = {deep_depot_data = function() return record end},
            ['ai-wagon-way'] = {forget = function() end, claimed = function() return false end},
        }
        env.on = function() return true end
        env.reqscript = function(name) return assert(modules[name], name) end
        assert(not env.check(1, 3, 'link'), 'the saved depot gate needs its own lever even before the scan')
        local spans = {}
        env.add_span_targets(1, spans)
        assert(#spans == 1 and spans[1] == bridge)
        record.gate.w = 2
        assert(env.check(1, 3, 'link'), 'the changed footprint does not match the saved gate')
    """, path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    finish()
