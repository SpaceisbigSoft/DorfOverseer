"""A rooted branch crossing, with live felling guards and a resumable sweep."""
import json
import sys
from pathlib import Path

from harness import finish, test
from lupa.lua53 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))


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


@test("a reloaded wide tree keeps its off-root felling job under the alarm and switch stop")
def _():
    lua = LuaRuntime()
    source = (ROOT / "lua/ai-apron-canopy.lua").read_text(encoding="utf-8")
    lua.execute(r"""
        local tree = {pos = {x = 8, y = 9, z = 3}, material = 5, tree_info = {body_height = 4, dim_x = 3, dim_y = 3}}
        local other = {pos = {x = 10, y = 9, z = 3}}
        local a = {id = 21, job_type = 1, pos = {x = 9, y = 9, z = 3}}
        local b = {id = 22, job_type = 1, pos = other.pos}
        local link = {item = b, next = {item = a}}
        local env = setmetatable({df = {job_type = {FellTree = 1}, global = {world = {jobs = {list = {next = link}}}}}},
                                 {__index = _G})
        local removed, beat = {}, nil
        env.dfhack = {
            maps = {getPlantAtTile = function(x) return x == 10 and other or tree end},
            designations = {isPlantMarked = function() return false end},
            job = {removeJob = function(j)
                removed[#removed + 1] = j.id
                if j == a then link.next = nil end
                return true
            end},
            timeout = function(_, _, fn) beat = fn; return 1 end,
        }
        assert(load(..., 'ai-apron-canopy', 't', env))()
        local root, calm = env.GAME.live(tree.pos), true
        local now = 100
        local state = {pending = root, next_at = now + 3600}
        env.GAME.tick = function() return now end
        env.GAME.load = function() return state end
        env.GAME.save = function(r) state = r; return true end
        env.GAME.quiet = function() return calm end
        env.GAME.clear = function() return true end
        env.GAME.watch()
        assert(beat and state.pending and #removed == 0, 'the quiet reload must still own the wide-tree job')
        calm = false
        beat()
        assert(not state.pending and #removed == 1 and removed[1] == a.id and link.item == b)

        state.pending, calm, link.next = root, true, {item = a}
        assert(env.step{stop = true, dry_run = true}.ok and state.pending and #removed == 1)
        assert(env.step{stop = true}.ok and not state.pending and #removed == 2 and removed[2] == a.id)

        state.pending, link.next = root, {item = a}
        tree.tree_info.dim_x, a.pos.x = 5, 6
        assert(not env.guard() and not state.pending, 'growth invalidates the saved footprint')
        assert(#removed == 3 and removed[3] == a.id and link.item == b, 'use the live footprint to cancel')
    """, source)


@test("switching the canopy sweep off sends its stop through crisis, cooldown and refusal backoff")
def _():
    import crisis
    import features
    from planner import Memory, PLANNER_CONFIG, Proposal
    from planner_core_refusals import refusal_key
    from planner_select import select

    s = json.loads((ROOT / "tests/fixtures/test_fort.json").read_text(encoding="utf-8"))
    s["apron_canopy"] = {"pending": True}
    memory = Memory()
    cfg = {**PLANNER_CONFIG, "apron_canopy_on": False}
    ctx = features.context(s, memory, cfg, {}, 20, {})
    proposals, notes = [], []

    def apron_only(fn, *args):
        if fn.__name__ == "feature_apron_canopy_off":
            fn(*args)

    features.run("safety", s, ctx, proposals, notes, apron_only)
    stop, = proposals
    assert stop.action == {"type": "apron_canopy", "stop": True}
    memory.last_fired.update(apron_canopy=ctx.now, apron_canopy_off=ctx.now)
    memory.refusals[refusal_key(stop)] = {"until": ctx.now + 2400, "at": ctx.now}
    sweep = Proposal("apron_canopy", {"type": "apron_canopy", "count": 1}, "sweep", 7)
    kept = crisis.apply([sweep, stop], ["low drink"], notes, cfg)
    assert kept == [stop]
    assert select(kept, s, memory, cfg)[0] == [stop]

    s["apron_canopy"]["pending"] = False
    proposals.clear()
    features.run("safety", s, ctx, proposals, notes, apron_only)
    assert not proposals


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


@test("only the assigned cutter doing this job at ground level may occupy the pending footprint")
def _():
    lua = LuaRuntime()
    source = (ROOT / "lua/ai-apron-canopy.lua").read_text(encoding="utf-8")
    lua.execute(r"""
        local root = {x = 8, y = 9, z = 3, rx = 1, ry = 1, height = 4}
        local cut = {id = 21, job_type = 1, pos = root}
        local worker = {id = 7, pos = {x = 9, y = 9, z = 3}, job = {current_job = cut}}
        local active = {worker}
        local world = {jobs = {list = {next = {item = cut}}}, units = {active = active}}
        local scripts = {
            ['ai-forestry'] = {grove_rect = function() end},
            ['ai-wagon-way'] = {claim_reader = function() return function() return false end end},
            ['ai-dry-front-claims'] = {load = function() return nil, true end},
        }
        local env = setmetatable({
            df = {global = {world = world}, job_type = {FellTree = 1, Sleep = 2}},
            dfhack = {units = {isDead = function() return false end},
                      job = {getWorker = function(j) assert(j == cut); return worker end}},
            reqscript = function(n) return assert(scripts[n], n) end,
        }, {__index = _G})
        assert(load(..., 'ai-apron-canopy', 't', env))()
        assert(not env.GAME.clear(root), 'no exception before designation')
        assert(env.GAME.clear(root, true))
        active[2] = {id = 8, pos = worker.pos, job = {current_job = cut}}
        assert(not env.GAME.clear(root, true), 'bystander at the trunk')
        active[2] = nil
        worker.job.current_job = {id = 22, job_type = 1}
        assert(not env.GAME.clear(root, true), 'different job')
        worker.job.current_job, worker.pos.z = cut, 4
        assert(not env.GAME.clear(root, true), 'cutter above the trunk')
    """, source)


@test("pending canopy work expires and an unreadable clock cannot keep a mark alive")
def _():
    lua = LuaRuntime()
    source = (ROOT / "lua/ai-apron-canopy.lua").read_text(encoding="utf-8")
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ai-apron-canopy', 't', env))()
        local root = {x = 8, y = 9, z = 3, mat = 5, rx = 1, ry = 1, height = 4}
        local state, now, marked = {}, 100, false
        local g = env.GAME
        g.load = function() return state end
        g.save = function(s) state = s; return true end
        g.tick = function() return now end
        g.live = function() return root end
        g.marked = function() return marked end
        g.unmark = function(p) assert(p == root); marked = false; return true end
        g.quiet = function() return true end
        g.clear = function() return true end
        g.walls = function() return {} end
        g.count = function() return 0 end
        local function arm(deadline)
            state.pending, state.next_at, marked = root, deadline, true
        end
        local function canceled()
            assert(not env.guard() and not state.pending and not marked)
        end
        arm(now + 3600)
        assert(env.guard() and state.pending and marked)
        now = state.next_at
        canceled()
        arm(now + 3601)
        canceled()
        arm(nil)
        canceled()
        arm('unreadable')
        canceled()
        assert(env.step{count = 1}.error == 'no saved gate wall flanks', 'ordinary sweeps resume')
        arm(now + 100)
        g.tick = function() error('clock read failed') end
        canceled()
        arm(now + 100)
        assert(env.step{stop = true}.ok and not state.pending and not marked)
    """, source)


if __name__ == "__main__":
    finish()
