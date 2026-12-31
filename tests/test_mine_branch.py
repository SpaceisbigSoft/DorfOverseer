"""D2 guard geometry and staging."""
from harness import finish, need_lua, test
from lua_modules_util import LUA_DIR


def run(body):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime()
    lua.execute((LUA_DIR / "ai-mine-branch.lua").read_text(encoding="utf-8"))
    lua.execute("""
        landing = {x = 10, y = 10, z = 10}
        path = {{x = 11, y = 10, z = 10}, {x = 12, y = 10, z = 10}, {x = 13, y = 10, z = 10}}
        plan = {home = landing, tiles = path, site = {x = 11, y = 10, z = 10, who = 'mine'}}
        calls, state = {}, 'ready'
        local function called(s) calls[#calls + 1] = s end
        game = {
            save = function() called('save'); return true end,
            mark = function(tiles, dry) called('mark' .. #tiles .. (dry and 'dry' or '')); return true end,
            approach_ready = function() return true end,
            ask = function(site, dry) assert(site.who == 'mine'); called('ask'); return {ok = true, id = 9} end,
            bridge_state = function() return state end,
            still_safe = function() return true end,
        }
    """ + body)


@test("mine branch: switches, 30 citizens, both slider thresholds and the first poor-fort ore")
def _():
    run("""
        assert(not enabled(false, 80, 80, 80, true))
        assert(not enabled(true, 29, 80, 80, true))
        assert(not enabled(true, 30, 39, 39, true))
        assert(not enabled(true, 30, 40, 0, false))
        assert(enabled(true, 30, 40, 0, true))
        assert(enabled(true, 30, 0, 40, true))
    """)


@test("mine branch: a one-wide mouth goes sideways from the landing")
def _():
    run("""
        local s = site(landing, path, {})
        assert(s and s.dx == 1 and s.dy == 0 and s.half == 0 and s.home == 'near')
        path[2].y = 11
        assert(not site(landing, path, {}))
    """)


@test("mine branch: keep nine tiles from beds on every axis")
def _():
    run("""
        assert(not site(landing, path, {{x=11,y=10,z=18}}))
        assert(not site(landing, path, {{x=18,y=18,z=18}}))
        assert(site(landing, path, {{x=11,y=10,z=19}}))
    """)


@test("mine branch: start saves the plan before marking just the approach")
def _():
    run("assert(start(plan, game, false).ok and table.concat(calls, ',') == 'mark2dry,save,mark2')")


@test("mine branch: dry start and bridge request leave no site or dig writes")
def _():
    run("""
        assert(start(plan, game, true).ok and table.concat(calls, ',') == 'mark2dry')
        calls = {}
        assert(advance(plan, game, true).ok and table.concat(calls, ',') == 'ask' and not plan.bridge)
    """)


@test("mine branch: bridge testing holds the ore and a failed test never releases it")
def _():
    run("""
        assert(advance(plan, game, false).ok and plan.bridge == 9)
        calls, state = {}, 'testing'
        assert(not advance(plan, game, false).ok and #calls == 0)
        state = 'given_up'
        assert(not advance(plan, game, false).ok and #calls == 0)
    """)


@test("mine branch: release once down and tested, or hold if the rock gains a bypass")
def _():
    run("""
        plan.bridge = 9
        game.still_safe = function() return false end
        assert(not advance(plan, game, false).ok and #calls == 0)
        game.still_safe = function() return true end
        assert(advance(plan, game, false).ok and plan.released)
        assert(table.concat(calls, ',') == 'mark1dry,mark1,save')
    """)


@test("mine bridge: commissioning holds for a dwarf well past the span")
def _():
    from inner_world import Inner

    w = Inner()
    w.W.set(66, 70, 49, 51, 100, "FLOOR")
    bridge = w.ask(who="mine")
    for _ in range(12):
        result = w.do("step", bridge)
        assert result["ok"], result
        w.W.work()
        if result["stage"] == "link":
            break
    w.W.dwarf(68, 50, 100)
    assert w.do("step", bridge).get("stage") == "test"
    w.pass_(100)
    assert w.up() is False and w.W.pulls == 0
    w.lua.execute("local w = ...; w.folk[#w.folk] = nil", w.W)
    w.pass_(500)
    assert w.do("state", bridge) == "ready" and w.W.pulls == 2
    assert w.W.IW.LOOK_ERROR is None


@test("mine branch: grade is read from the shared weapons metals catalog")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime()
    lua.execute("""
        local M = {
            ['ai-util'] = {citizens = function() local t = {}; for i=1,30 do t[i] = i end; return t end},
            ['ai-mine-branch'] = {enabled = function() return true end},
            ['ai-overseer-settings'] = {load_settings = function() return {} end, effective = function() return 40 end},
            ['ai-military-gear'] = {GEAR_METALS = {'IRON'}, gear_report = function() return {bars = bars} end},
        }
        reqscript = function(n) return assert(M[n], n) end
    """)
    lua.execute((LUA_DIR / "ai-mine-branch-game.lua").read_text(encoding="utf-8"))
    lua.execute("bars = {GOLD = 4, TIN = 2}; assert(not enabled('IRON')); bars.IRON = 1; assert(enabled('IRON'))")


if __name__ == "__main__":
    finish()
