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


if __name__ == "__main__":
    finish()
