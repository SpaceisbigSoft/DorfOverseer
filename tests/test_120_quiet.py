from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402


SOURCE = (ROOT / "lua" / "ai-quiet.lua").read_text(encoding="utf-8")


def run(check: str) -> None:
    lua = LuaRuntime()
    load_test = lua.execute("""
        return function(src, check)
            local env = setmetatable({}, {__index = _G})
            local state = {}
            local util = {
                site_get = function(key, default) return state[key] or default end,
                site_put = function(key, value) state[key] = value end,
            }
            env.state = state
            env.reqscript = function(name)
                if name == 'ai-util' then return util end
                error('no script ' .. name)
            end
            env.df = {
                global = {world = {buildings = {other = {BED = {}}}}},
                civzone_type = {Dormitory = 1, Bedroom = 2},
            }
            env.dfhack = {buildings = {findCivzonesAt = function() return {} end}}
            env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
            env.tile = function(x, y, z) return {x1 = x, y1 = y, x2 = x, y2 = y, z = z} end
            assert(load(src, 'ai-quiet', 't', env))()
            assert(load(check, 'quiet test', 't', env))()
        end
    """)
    load_test(SOURCE, check)


@test("Eight tiles on every axis wakes a sleeper, and nine on any axis is quiet")
def _() -> None:
    run("""
        assert(near(0, 0, 0, 0, 0, 0, 8, -8, 8, -8, 8, 8))
        assert(not near(0, 0, 0, 0, 0, 0, 9, 0, 9, 0, 0, 0))
        assert(not near(0, 0, 0, 0, 0, 0, 0, -9, 0, -9, 0, 0))
        assert(not near(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 9, 9))
        assert(near(4, 4, 0, 0, 3, 1, '12', 2, '12', 2, 11, 11))
        assert(not near())
    """)


@test("Quiet orders clean junk, clamp numbers, and keep at most twelve elevations")
def _() -> None:
    run("""
        assert(ask(nil) == nil and ask('on') == nil and ask({on = 1}) == nil)
        local q = ask({on = true, plan = '2', piece = 6.5, mining = 'bad', bedless = 1})
        assert(q.piece == PIECE and q.mining == 0 and next(q.plan) == nil and not q.bedless and not q.need)
        q = ask({on = true, bedless = true, need = true, piece = 90, mining = -110,
                 plan = {'bad', '1', 1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13}})
        assert(q.bedless and q.need and q.piece == 40 and q.mining == -100)
        for i = 1, 12 do assert(q.plan[i]) end
        assert(not q.plan[13] and not q.plan[1.5])
        q = ask({on = true, piece = 2, mining = 200})
        assert(q.piece == 5 and q.mining == 150)
    """)


@test("Every free reason applies with the specified precedence")
def _() -> None:
    run("""
        assert(free({urgent = true, need = 'water', ruler = true}) == 'urgent')
        assert(free({need = 'water', ruler = true}) == 'a need')
        assert(free({ruler = true, grand = true}) == "the ruler's own place")
        assert(free({grand = true, kind = 'well'}) == "the fort's plan")
        local kinds = {'hospital', 'jail', 'barracks', 'archery', 'were_cells',
                       'well', 'cistern', 'way_in', 'farms', 'landmark'}
        for _, kind in ipairs(kinds) do assert(free({kind = kind}) == kind) end
        for _, shop in ipairs({'Still', 'Kitchen', 'Butchers', 'Fishery'}) do
            assert(free({kind = 'workshops', shops = {'Masons', shop}}) == 'food and drink')
        end
        assert(free({kind = 'bedrooms', quiet = {bedless = true}}) == 'dwarves without a bed')
        assert(free({kind = 'suites', quiet = {bedless = true}}) == nil)
        assert(free({kind = 'workshops', shops = {'Masons'}}) == nil)
        assert(free({kind = 'storage', need = ''}) == nil and free('junk') == nil)
    """)


@test("Overlapping boxes count a bed or a cut only once")
def _() -> None:
    run("""
        local boxes = {tile(0, 0, 0), {x1 = 1, y1 = 0, x2 = 2, y2 = 0, z1 = '-1', z2 = '1'}}
        local beds = {{x = '1', y = 0, z = 0}, {x = 0, y = 0, z = 9, w = 0.5},
                      {x = 0, y = 0, z = 10}, {x = 0.5, y = 0, z = 0}, 'junk'}
        assert(bed_count(beds, boxes) == 1.5)
        assert(bed_count(beds, {tile(0, 0, 'bad')}) == 0)
        local a, b, far = tile(1, 0, 0), tile(1, 0, 8), tile(1, 0, 10)
        a.why, b.w, b.why, far.w = 'light cut', 4, 'heavy cut', 20
        local sum, why = stirred({a, b, far}, boxes)
        assert(sum == 5 and why == 'heavy cut')
    """)


@test("Finished bedroom drawings supply beds from cells and whole squares, with built beds first")
def _() -> None:
    run("""
        local drawn = project_beds({
            {kind = 'bedrooms', phase = 'furnish', z = '7', anchor = {x = '10', y = 20},
             cells = {build = {{x = 2, y = -1, text = 'b: bed'}, {x = 1, y = 0, text = 'bed'},
                               {x = 'bad', y = 0, text = 'b'}, {x = 0, y = 0, text = 'B'}}}},
            {kind = 'suites', phase = 'done', z = 8, area = {x1 = 10, y1 = 20, x2 = 18, y2 = 24, z = 8}},
            {kind = 'bedrooms', phase = 'dig', z = 2, area = {x1 = 0, y1 = 0, x2 = 9, y2 = 9, z = 2}},
            {kind = 'storage', phase = 'decorate', z = 8, area = {x1 = 0, y1 = 0, x2 = 9, y2 = 9, z = 8}},
        })
        assert(#drawn == 3)
        assert(drawn[1].x == 12 and drawn[1].y == 19 and drawn[1].z == 7 and drawn[1].w == EMPTY_BED)
        assert(drawn[2].x == 12 and drawn[2].y == 22 and drawn[2].z == 8)
        assert(drawn[3].x == 16 and drawn[3].y == 22 and drawn[3].w == EMPTY_BED)
        local merged = merge_beds({{x = '12', y = 19, z = 7, w = 1}}, drawn)
        assert(#merged == 3 and merged[1].x == 12 and merged[1].w == 1)
        assert(merged[2].z == 8 and merged[3].x == 16)
    """)


@test("Digging projects and reserved shafts supply weighted cuts")
def _() -> None:
    run("""
        local cuts = project_cuts({
            {id = 1, phase = 'dig', kind = 'storage', area = tile(1, 2, 3), areas = {tile(2, 3, 4)}},
            {id = 2, phase = 'dig', kind = 'suites', area = tile(2, 3, 4)},
            {id = 3, phase = 'done', kind = 'storage', area = tile(1, 2, 3)},
            {id = 4, phase = 'dig', kind = 'suites'},
        }, 2)
        assert(#cuts == 2 and cuts[1].w == 6 and cuts[2].w == 2)
        assert(cuts[1].x1 == 1 and cuts[2].z == 4 and cuts[2].why == 'the storage level being dug')
        local a, b, c, d = tile(4, 5, 9), tile(4, 5, 2), tile(4, 5, 1), tile(7, 8, 3)
        a.shaft_kept, b.shaft_kept, d.shaft_kept = 'west', 'west', 'east'
        cuts = kept_cuts({a, b, c, d})
        assert(#cuts == 2 and cuts[1].z1 == 2 and cuts[1].z2 == 9 and cuts[1].w == 4)
        assert(cuts[1].why == 'the ground of a second staircase')
        assert(cuts[2].x1 == 7 and cuts[2].z1 == 3 and cuts[2].z2 == 3)
    """)


@test("East and north runs project exact bounds, and ore has a minimum and a cap")
def _() -> None:
    run("""
        local cuts = next_cuts({
            {z = '2', stair = {x = 10, y = 20}, tag = 'industry', runs = {
                {ox = 2, oy = -1, dx = 1, dy = 0, len = 4, node = 3},
                {ox = 2, oy = -1, dx = 1, dy = 0, len = 4, closed = true},
                {ox = 2, oy = -1, dx = 1, dy = 0, len = 4, tag = 'bedrooms'},
            }},
            {z = 3, stair = {x = 30, y = 40}, runs = {
                {ox = -2, oy = 3, dx = 0, dy = -1, len = 2, node = 5, tag = 'storage'},
                {ox = -2, oy = 3, dx = 0, dy = -1, len = 0, tag = 'storage'},
            }},
        })
        assert(#cuts == 2)
        local east, north = cuts[1], cuts[2]
        assert(east.x1 == 18 and east.y1 == 11 and east.x2 == 27 and east.y2 == 27 and east.z == 2)
        assert(north.x1 == 20 and north.y1 == 29 and north.x2 == 36 and north.y2 == 38 and north.z == 3)
        assert(north.w == 3 and east.why == 'where the workshops or stores grow next')
        local a, b, c, d = tile(1, 0, 0), tile(2, 0, 0), tile(3, 0, 0), tile(4, 0, 'bad')
        a.n, b.n, c.n, d.n = 7, 23, 100, 8
        cuts = ore_cuts({a, b, c, d})
        assert(#cuts == 2 and cuts[1].x1 == 2 and cuts[1].w == 2 and cuts[2].w == 10)
        assert(cuts[2].why == 'ore still to be mined')
    """)


@test("Work weighs beds, bedrooms weigh both sources, and points are capped")
def _() -> None:
    run("""
        local room = {tile(0, 0, 0)}
        local beds = {{x = 0, y = 0, z = 0, w = 10}}
        local cut = tile(0, 0, 8)
        cut.w, cut.why = 6, 'nearby digging'
        local p, why = points({role = 'work', beds = beds, cuts = {cut}}, room)
        assert(p == 10 and why == '10 bed(s) within 8 tiles')
        p, why = points({role = 'beds', beds = beds, cuts = {cut}}, room)
        assert(p == 11 and why == 'nearby digging')
        cut.w = 50
        assert(points({role = 'beds', beds = beds, cuts = {cut}}, room) == POINTS_TOP)
        beds[1].w = 50
        assert(points({role = 'work', beds = beds}, room) == POINTS_TOP)
        p, why = points({role = 'beds', beds = beds}, {tile(0, 0, 9)})
        assert(p == 0 and why == nil)
    """)


@test("Walking and noise trade off, with ties going to the earlier place")
def _() -> None:
    run("""
        local noisy = {points = 6, steps = 2, levels = 0}
        local quiet = {points = 0, steps = 1, levels = 2}
        assert(score(noisy.points, noisy.steps, noisy.levels) == 8)
        assert(best({noisy, quiet}) == 1)
        quiet.levels = 1
        assert(best({noisy, quiet}) == 2)
        quiet.steps = 4
        assert(best({noisy, quiet}) == 1)
        assert(best({}) == nil and best(nil) == nil)
    """)


@test("Strict placement keeps the old blocks and lets halls and quiet rooms through")
def _() -> None:
    run("""
        local env = {blocked = function(x1) return type(x1) == 'table' and x1.x1 == -99 end}
        local ctx = {role = 'work', beds = {{x = 30, y = 40, z = 5, w = 3}}}
        assert(strict(ctx, env, '30', 40, 5) == env)
        assert(env.blocked({x1 = -99}))
        assert(not env.blocked(0, 0, 0, 2))
        assert(env.blocked({x1 = 3, y1 = 3, x2 = 0, y2 = 0}))
        assert(not env.blocked(9, 0, 12, 3))
        assert(not env.blocked('junk'))
        local failing = {blocked = function() error('missing map') end}
        assert(strict(ctx, failing, 30, 40, 5).blocked(0, 0, 3, 3))
    """)


@test("Site boxes translate placements and fall back to the area")
def _() -> None:
    run("""
        local site = {z = '3', anchor = {x = 100, y = '200'}, area = tile(0, 0, 4)}
        site._commit = {placement = {puts = {
            {rect = {x1 = 6, y1 = -2, x2 = 3, y2 = -5}},
            {rect = {x1 = 'bad', y1 = 0, x2 = 1, y2 = 1}},
            {rect = {x1 = 0, y1 = 1, x2 = 2, y2 = 2}},
        }}}
        local boxes = site_boxes(site)
        assert(#boxes == 2 and boxes[1].x1 == 103 and boxes[1].x2 == 106)
        assert(boxes[1].y1 == 195 and boxes[1].y2 == 198 and boxes[1].z == 3)
        assert(boxes[2].x1 == 100 and boxes[2].y2 == 202)
        site._commit = nil
        assert(site_boxes(site)[1].z == 4)
        site.area.z = nil
        assert(site_boxes(site)[1].z == 3)
        assert(#site_boxes('junk') == 0)
    """)


@test("Weigh uses the nearest room centre and the distance between levels")
def _() -> None:
    run("""
        local site = {z = 11, anchor = {x = 10, y = 20}, stair = {x = 13, y = 21}}
        site._commit = {placement = {puts = {
            {rect = {x1 = 25, y1 = 0, x2 = 28, y2 = 3}},
            {rect = {x1 = 2, y1 = 4, x2 = 5, y2 = 7}},
        }}}
        local ctx = {role = 'work', beds = {{x = 12, y = 24, z = 11}}, cands = {}}
        local cand = weigh(ctx, site, 9)
        assert(cand == ctx.cands[1] and cand.site == site and cand.extra == nil)
        assert(cand.points == 1 and cand.steps == 4.5 and cand.levels == 2)
        assert(cand.why == '1 bed(s) within 8 tiles')
        site.stair = nil
        cand = weigh(ctx, site)
        assert(cand == ctx.cands[2] and cand.steps == 5.5 and cand.levels == 0)
    """)


@test("The log counts choices, keeps the newest rows, and calls stages when available")
def _() -> None:
    run("""
        assert(section().n == 0 and #section().last == 0)
        gave_way('storage', 3, 'beds', 0)
        local original_reqscript, calls = reqscript, 0
        reqscript = function(name)
            if name == 'ai-stages' then
                return {refused = function(reason, kind)
                    if reason == 'noise' and kind == 'storage' and state[KEY].n == calls + 2 then
                        calls = calls + 1
                    end
                end}
            end
            return original_reqscript(name)
        end
        for i = 1, 44 do log_choice({kind = 'storage'}, {points = 4, why = 'beds'}, i) end
        log_choice({kind = 'storage'}, {points = TOLERATE}, 45)
        local rec = state[KEY]
        assert(calls == 44 and rec.n == 45 and #rec.list == 40)
        assert(rec.list[1].tick == 5 and rec.list[40].tick == 44)
        local report = section()
        assert(report.n == 45 and #report.last == 5 and report.last[1].tick == 40)
        local newest = report.last[5]
        assert(newest.tick == 44 and newest.kind == 'storage' and newest.points == 4 and newest.why == 'beds')
        local future = {v = 2, n = 300, list = {}}
        state[KEY] = future
        gave_way('storage', 5, 'beds', 46)
        assert(state[KEY] == future and future.n == 300 and #future.list == 0)
        local util = original_reqscript('ai-util')
        util.site_get = function() error('unreadable') end
        gave_way(nil, nil, nil, nil)
        assert(section().n == 0)
    """)


@test("A noisy vein gets one piece, and quiet tiles keep going")
def _() -> None:
    run("""
        assert(miner('on') == nil)
        local m = miner({on = true, piece = 5}, {}, {list = {
            {kind = 'bedrooms', phase = 'done', z = 4, area = {x1 = 0, y1 = 0, x2 = 11, y2 = 7, z = 4}},
        }})
        assert(m.noise(4, 4, 4) == 3 and m.away(4, 4, 4) == 3)
        for x = 2, 6 do assert(m.take(x, 4, 4)) end
        assert(not m.take(7, 4, 4) and m.noisy == 5)
        for x = 30, 100 do assert(m.take(x, 4, 4)) end
        assert(m.noisy == 5 and m.noise('junk') == 0)
        m.beds = {{x = 4, y = 4, z = 4, w = 90}}
        assert(m.noise('4', 4, 4) == 3 and m.away(4, 5, 4) == POINTS_TOP)
        m.close('mining', 12)
        local row = section().last[1]
        assert(row.points == 5 and row.kind == 'mining' and row.tick == 12)
        assert(row.why == 'mined beside beds, a piece at a time')
    """)


@test("Planned ground uses a cave reading per square, with need and Mining allowances")
def _() -> None:
    run("""
        local calls = 0
        local extra = {offset = 100, stairs = {{x = 0, y = 0}}, cave = function()
            calls = calls + 1
            return 90
        end}
        local m = miner({on = true, plan = {104}}, {}, nil, extra)
        assert(not m.stop(0, 0, 3) and calls == 0)
        assert(m.stop(0, 0, 4) and m.stop(3, 3, 4) and calls == 1 and m.kept == 2)
        assert(m.stop(45, 0, 4) and not m.stop(46, 0, 4) and calls == 2 and m.kept == 3)
        assert(not m.stop(nil, 0, 4))
        local need = miner({on = true, plan = {104}, need = true}, {}, nil, extra)
        assert(body_max(need.q) == math.huge and not need.stop(0, 0, 4) and need.kept == 0)
        local mining = miner({on = true, plan = {104}, mining = 150}, {}, nil, extra)
        assert(body_max(mining.q) == 315 and not mining.stop(0, 0, 4))
        assert(body_max({mining = 1}) == 91 and body_max({mining = -50}) == 90)
        extra.cave = function() return 315 end
        assert(mining.stop(4, 0, 4))
        extra.cave = function() error('unreadable cave') end
        assert(not mining.stop(8, 0, 4))
        extra.cave = nil
        assert(not mining.stop(12, 0, 4))
    """)


@test("Context skips free work and reads built beds and the bedroom cut sources")
def _() -> None:
    run("""
        assert(context(nil) == nil)
        assert(context({kind = 'storage'}, {}, {}, {}) == nil)
        assert(context({kind = 'storage', urgent = true, quiet = {on = true}}, {}, {}) == nil)
        assert(context({kind = 'workshops', quiet = {on = true}}, {}, {}) == nil)
        df.global.world.buildings.other.BED = {
            {centerx = '1', x1 = 99, centery = 0, z = 4},
            {x1 = 2, y1 = '0', z = 4}, {x1 = 3, y1 = 0, z = 4},
            {x1 = 4, y1 = 0, z = 4}, {x1 = 5, y1 = 0, z = 4},
            {x1 = 6, y1 = 0, z = 4}, {x1 = 'bad', y1 = 0, z = 4},
        }
        dfhack.buildings.findCivzonesAt = function(pos)
            assert(pos.y == 0 and pos.z == 4)
            if pos.x == 1 then return {{type = df.civzone_type.Dormitory}} end
            if pos.x == 2 then return {{type = df.civzone_type.Bedroom, assigned_unit_id = 0}} end
            if pos.x == 3 then return {{type = df.civzone_type.Bedroom, assigned_unit_id = -1}} end
            if pos.x == 4 then error('unreadable zones') end
            if pos.x == 5 then return {{type = df.civzone_type.Bedroom, assigned_unit_id = '7'}} end
            return {}
        end
        local beds = read_beds()
        assert(#beds == 6 and beds[1].x == 1 and beds[2].y == 0)
        assert(beds[1].w == 1 and beds[2].w == 1 and beds[3].w == EMPTY_BED)
        assert(beds[4].w == 1 and beds[5].w == EMPTY_BED and beds[6].w == EMPTY_BED)
        local list = {{id = 1, kind = 'storage', phase = 'dig', area = tile(2, 3, 4)}}
        local rec = {x1 = 3, y1 = 3, x2 = 3, y2 = 3, z = 5, shaft_kept = 'west'}
        local ctx = context({kind = 'suites', quiet = {on = true}}, {}, {list = list}, {
            kept = function() return {rec} end,
            floors = function() error('unreadable floors') end,
            ore = {{x1 = 4, y1 = 4, x2 = 4, y2 = 4, z = 4, n = 16}},
        })
        assert(ctx.role == 'beds' and ctx.kind == 'suites' and ctx.tries == 0 and #ctx.cands == 0)
        assert(#ctx.beds == 6 and #ctx.cuts == 3)
        assert(ctx.cuts[1].w == 6 and ctx.cuts[2].w == 4 and ctx.cuts[3].w == 2)
        ctx = context({kind = 'workshops', quiet = {on = true}}, {}, {list = list})
        assert(ctx.role == 'work' and #ctx.beds == 6 and #ctx.cuts == 0)
        df.global.world = nil
        assert(#read_beds() == 0)
    """)


if __name__ == "__main__":
    sys.exit(finish())
