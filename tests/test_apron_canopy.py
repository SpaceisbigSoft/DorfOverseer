"""A rooted branch crossing, with live felling guards and a resumable sweep."""
from pathlib import Path

from harness import finish, test
from lupa.lua53 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


@test("canopy work requires a connected live crossing and brings its own mark back on alarm")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    path = ROOT / "lua/ai-apron-canopy.lua"
    source = path.read_text(encoding="utf-8") if path.exists() else ""
    lua.execute(r"""
        local source = ...
        local env = setmetatable({}, {__index = _G})
        assert(load(source, 'ai-apron-canopy', 't', env))()
        assert(env.step, 'missing apron canopy sweep')
        local root = {x = 8, y = 10, z = 3, mat = 5, height = 4, rx = 2, ry = 2}
        local wall = {x = 10, y = 10, z = 4}
        local crossed, quiet, sleeper, marked = false, true, false, false
        local state, now = {}, 1
        env.GAME = {
            tick = function() return now end,
            load = function() return state end,
            save = function(r) state = r; return true end,
            walls = function() return {wall} end,
            count = function() return 1 end,
            root = function() return root end,
            live = function() return root end,
            wall = function(w) return w.x == wall.x and w.y == wall.y and w.z == wall.z end,
            branch = function(_, x, y, z)
                return z == 5 and y == 10 and (x == 9 or x == 10 or (x == 11 and crossed))
            end,
            quiet = function() return quiet end,
            clear = function() return not sleeper end,
            ready = function() return not marked end,
            marked = function() return marked end,
            mark = function() marked = true end,
            unmark = function() marked = false; return true end,
            watch = function() end,
        }
        assert(not env.step{count = 0}.ok and not marked)
        assert(not env.step{count = 1}.ok and not marked, 'away-facing branches')
        crossed = true
        now = 5000
        assert(env.step{count = 1, dry_run = true}.ok and not marked)
        sleeper = true
        assert(not env.step{count = 1, dry_run = true}.ok and not marked, 'sleeper')
        sleeper, quiet = false, false
        assert(not env.step{count = 1}.ok and not marked, 'danger')
        quiet = true
        assert(env.step{count = 1}.ok and marked, 'live crossing')
        quiet = false
        assert(not env.guard() and not marked, 'alarm lifted the owned mark')
        assert(env.step{stop = true}.ok and not marked, 'off')
    """, source)


@test("the fall footprint checks a newly claimed wagon level before a canopy cut")
def _():
    lua = LuaRuntime()
    source = (ROOT / "lua/ai-apron-canopy.lua").read_text(encoding="utf-8")
    lua.execute(r"""
        local source = ...
        local fresh, reads = false, 0
        local route = {claimed = function() return false end, claim_reader = function()
            reads = reads + 1
            return function(x, y, z) return fresh and x == 9 and y == 8 and z == 4 end
        end}
        local scripts = {['ai-wagon-way'] = route, ['ai-forestry'] = {grove_rect = function() end},
            ['ai-dry-front-claims'] = {load = function() return nil, true end}}
        local env = setmetatable({reqscript = function(n) return assert(scripts[n], n) end,
            df = {global = {world = {units = {active = {}}}}}}, {__index = _G})
        assert(load(source, 'ai-apron-canopy', 't', env))()
        local root = {x = 8, y = 8, z = 3, rx = 2, ry = 2, height = 3}
        assert(env.GAME.clear(root) and reads == 1)
        fresh = true
        assert(not env.GAME.clear(root) and reads == 2)
    """, source)


if __name__ == "__main__":
    finish()
