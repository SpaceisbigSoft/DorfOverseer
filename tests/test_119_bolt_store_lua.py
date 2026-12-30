from pathlib import Path

from lupa.lua53 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]


def test_bolt_store_watch_and_release():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua" / "ai-bolt-store.lua").read_text(encoding="utf-8"))
    lua.execute(r"""
        local saved, writes, timer, now = {}, 0, nil, 0
        local invader, alarm, excluded = false, false, {[3] = true}
        local demand = {{id = 10, want = 25, have = 25}}
        local items = {
            [1] = {id = 1, units = 25, metal = true},
            [2] = {id = 2, units = 5, metal = false},
            [3] = {id = 3, units = 25, metal = true},
            [4] = {id = 4, units = 5, metal = true},
            [5] = {id = 5, units = 25, metal = true},
        }
        items[5].in_job = true
        GAME.now = function() return now end
        GAME.load = function() return saved end
        GAME.save = function(s) saved = s; writes = writes + 1; return true end
        GAME.engines = function() return {{}, {}} end
        GAME.invaders = function() return invader end
        GAME.alarm = function() return alarm end
        GAME.excluded = function() return excluded end
        GAME.item = function(id) return items[id] end
        GAME.ammo = function()
            local out = {}
            for _, it in pairs(items) do out[#out + 1] = it end
            return out
        end
        GAME.units = function(it) return it and not it.in_job and it.units end
        GAME.metal = function(it) return it.metal end
        GAME.reachable = function() return function(it) return it.id ~= 4 end end
        GAME.demands = function() return demand end
        dfhack = {
            ai_watched = function(fn, name)
                assert(name == 'bolt_store')
                return pcall(fn)
            end,
            timeout = function(n, unit, fn)
                assert(n == 100 and unit == 'ticks')
                timer = fn
                return fn
            end,
            timeout_active = function(fn) return timer == fn end,
        }

        assert(set({want = 30, dry_run = true}).dry_run and writes == 0)
        assert(not set({want = 1.5}).ok)
        assert(set({want = 30}).ok)
        local r = report()
        assert(r.want == 30 and r.units == 30 and r.throwers == 2)
        local h = held()
        assert(h[1] and h[2] and not h[3] and not h[4] and not h[5])

        assert(take(2) and saved.ids['2'] == nil and not held()[2])
        assert(not take(2) and report().units == 25)
        now = 100
        timer()
        assert(report().units == 25)
        now = 1200
        timer()
        assert(report().units == 30)

        excluded[2] = true
        assert(not held()[2] and report().units == 25)
        excluded[2] = nil
        demand = {{id = 10, want = 20, have = 14}, {id = 11, want = 20, have = 3}}
        now = 2400
        timer()
        assert(not held()[1] and held()[2])
        assert(priority()[1] == 11 and priority()[2] == 10)

        invader, now = true, 2500
        timer()
        assert(report().units == 0 and priority()[1] == 11)
        demand = {}
        now = 2600
        timer()
        assert(report().units == 0)
        invader, alarm, now = false, true, 2700
        timer()
        assert(report().units == 0)
        alarm, now = false, 3900
        timer()
        assert(report().units == 30)

        assert(set({want = 25}).ok)
        now = 5100
        timer()
        assert(held()[1] and not held()[2] and report().units == 25)
        items[1] = nil
        now = 6300
        timer()
        assert(saved.ids['1'] == nil and held()[2])

        local stale = timer
        unload()
        local before = writes
        stale()
        assert(writes == before)
        ensure()
        assert(report().want == 25 and report().units == 5)
        assert(set({want = 0}).ok and not next(held()))
    """)


if __name__ == "__main__":
    test_bolt_store_watch_and_release()
    print("1 passed, 0 failed")
