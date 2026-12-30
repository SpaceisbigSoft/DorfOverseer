from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402


SOURCE = (ROOT / "lua" / "ai-builder-stages.lua").read_text(encoding="utf-8")

STUBS = r"""
local w = {
    state = {}, tick = 100, clock = 0, clock_step = 0, reads = 0,
    begins = 0, steps = 0, pending = 0, saves = 0,
    tiles = {}, groups = {}, citizens = {}, projects = {list = {}, next_id = 1},
    shafts = {}, found = {},
    refused = {}, book_refused = {}, notes = {}, sites = {}, extensions = {},
    cut = {{x = 10, y = 20, z = 7, op = 'd'}},
}
local env = setmetatable({PART_VERSIONS = {}, w = w}, {__index = _G})
local function touch()
    w.reads = w.reads + 1
end
local function key(x, y, z)
    return x .. ',' .. y .. ',' .. z
end
local checker = {}
function checker.begin(cells, read, opts)
    w.begins = w.begins + 1
    w.opts = opts
    w.started_cells = cells
    w.read = read
    local state = {calls = 0}
    w.started = state
    return state
end
function checker.step(state, budget)
    assert(budget == 4000)
    state.calls = state.calls + 1
    w.steps = w.steps + 1
    if w.step_error then error(w.step_error, 0) end
    if w.pending > 0 then
        w.pending = w.pending - 1
        return nil
    end
    return w.result or {ok = true}
end
function checker.verdict(result, cells)
    assert(#cells > 0)
    return result.ok == true, result.words
end
function checker.refused(kind, code)
    w.refused[#w.refused + 1] = {kind = kind, code = code}
end
local book = {}
function book.note(row)
    w.notes[#w.notes + 1] = row
end
function book.refused(kind, reason)
    w.book_refused[#w.book_refused + 1] = {kind = kind, reason = reason}
end
function env.reqscript(name)
    touch()
    if name == 'ai-stages' then return checker end
    if name == 'ai-stages-book' then return book end
    error(name)
end
function env.site_get(name)
    assert(name == 'ai-overseer/stages')
    return w.state
end
function env.now_tick()
    touch()
    return w.tick
end
env.os = {clock = function()
    w.clock = w.clock + w.clock_step
    return w.clock
end}
function env.ez(z)
    return z - 10
end
function env.info(x, y, z)
    touch()
    return w.tiles[key(x, y, z)]
end
env.tile_info = env.info
function env.citizen_positions()
    touch()
    return w.citizens
end
function env.walk_group(x, y, z)
    touch()
    return w.groups[key(x, y, z)] or 0
end
function env.shafts()
    touch()
    return {
        load = function() return {list = w.shafts} end,
        steps_of = function(s) return s.steps end,
    }
end
function env.find_stairs(n)
    touch()
    assert(n == 5)
    return w.found
end
function env.mark_refused_site(area)
    w.sites[#w.sites + 1] = area
end
function env.mark_bad_extension(x, y, words)
    w.extensions[#w.extensions + 1] = {x = x, y = y, words = words}
end
function env.projects_read_only()
    touch()
    return w.projects
end
function env.load_projects()
    touch()
    local data = {list = {}, next_id = w.projects.next_id}
    for i, project in ipairs(w.projects.list) do
        local copy = {}
        for k, v in pairs(project) do copy[k] = v end
        data.list[i] = copy
    end
    return data
end
function env.save_projects(data, immediate)
    assert(immediate == true)
    w.saves = w.saves + 1
    w.projects = data
    return true
end
function env.anchor_of(p) return p.anchor end
function env.cells_of(p, kind) return p.cells[kind] end
env.layouts = {tiles_from_dig = function(cells)
    local tiles = {}
    for _, c in ipairs(cells) do
        tiles[c.x] = tiles[c.x] or {}
        tiles[c.x][c.y] = true
    end
    return tiles
end}
function w.level()
    w.projects.list[1] = {
        id = 4, kind = 'rooms', phase = 'dig', z = 7, anchor = {x = 10, y = 20},
        cells = {dig = {{x = 0, y = 0, text = 'd'}, {x = 1, y = 0, text = 'd'}}},
    }
    return env.load_projects().list[1]
end
return env
"""


def check(chunk: str) -> None:
    lua = LuaRuntime()
    env = lua.execute(STUBS)
    run = lua.eval("function(src, name, env) assert(load(src, name, 't', env))() end")
    run(SOURCE, "@lua/ai-builder-stages.lua", env)
    run(chunk, "@test_120_stages_gate", env)


@test("the disabled check reads no game or checker state")
def _():
    check("""
        assert(PART_VERSIONS['ai-builder-stages'] == '0.110.0')
        assert(w.reads == 0 and stages_on('check') and stages_on('reload'))
        w.state = {check_off = true, reload_off = true}
        assert(stages_state() == w.state)
        assert(not stages_on('reload'))
        assert(stage_refusal('rooms', nil) == nil)
        assert(stage_handover({kind = 'rooms'}) == nil)
        stage_note('rooms', {id = 1})
        assert(not stages_row().check and w.reads == 0 and w.begins == 0)
    """)


@test("a checker fault marks the site and appears in the session row")
def _():
    check("""
        local area, proved = {z = 7}, {WATER = true}
        w.result = {ok = false, code = 'SUPPORT', words = 'the roof will fall', x = 10, y = 20, z = 7}
        local r = stage_refusal('rooms', w.cut, {area = area, proved = proved})
        assert(r.ok == false and r.stage == 'SUPPORT')
        assert(r.at.x == 10 and r.at.y == 20 and r.at.z == 7)
        assert(r.error == 'not safe to dig there: the roof will fall at x10 y20 z-3')
        assert(w.sites[1] == area and w.refused[1].kind == 'rooms' and w.refused[1].code == 'SUPPORT')
        assert(w.started_cells == w.cut and w.read == info and w.opts.proved == proved)
        assert(w.opts.starts == stage_starts and w.opts.max_reads == 120000)
        local row = stages_row()
        assert(row.check and row.refusals == 1 and row.last.tick == w.tick)
        assert(row.last.kind == 'rooms' and row.last.code == 'SUPPORT' and row.last.words == w.result.words)
        assert(row.last.x == 10 and row.last.y == 20 and row.last.z == 7)
    """)


@test("a dry run skips the book and marks while a quiet check still marks")
def _():
    check("""
        w.result = {words = 'the checker cannot prove the cut'}
        local area = {z = 7}
        local r = stage_refusal('rooms', w.cut, {area = area, dry_run = true})
        assert(r.ok == false and r.stage == 'WATER' and r.at == nil)
        assert(r.error == 'not safe to dig there: the checker cannot prove the cut')
        assert(#w.sites == 0 and #w.extensions == 0 and #w.refused == 0)
        assert(stage_refusal('rooms', w.cut, {area = area, quiet = true}).stage == 'WATER')
        assert(w.sites[1] == area and #w.refused == 0)
    """)


@test("a fault in the stair footprint marks the extension")
def _():
    check("""
        local how = {area = {z = 7}, stair = {x = 10, y = 20}, stair_cells = true}
        w.result = {ok = false, code = 'AIR', words = 'the stair would open into air', x = 11, y = 19, z = 7}
        assert(stage_refusal('rooms', w.cut, how).stage == 'AIR')
        assert(#w.sites == 0 and #w.extensions == 1)
        assert(w.extensions[1].x == 10 and w.extensions[1].y == 20 and w.extensions[1].words == w.result.words)
        w.result.x = 12
        assert(stage_refusal('rooms', w.cut, how).stage == 'AIR')
        assert(#w.extensions == 1 and w.sites[1] == how.area)
    """)


@test("a slow check resumes its original state and expired searches start over")
def _():
    check("""
        w.clock_step, w.pending = 1, 1
        local r = stage_refusal('rooms', w.cut)
        local state = w.started
        assert(r.ok == false and r.searching and not r.stage)
        assert(r.error == 'the plan is still being checked for safe stages')
        assert(stages_row().refusals == 0 and #w.refused == 0)
        assert(stage_refusal('rooms', {{x = 10, y = 20, z = 7, op = 'd'}}) == nil)
        assert(w.begins == 1 and state.calls == 2)
        w.pending = 1
        assert(stage_refusal('rooms', w.cut).searching)
        w.tick = w.tick + STAGE_KEEP + 1
        assert(stage_refusal('rooms', w.cut) == nil and w.begins == 3)
    """)


@test("a checker exception leaves the cut orderable and records a bounded error")
def _():
    check("""
        w.step_error = ('x'):rep(190)
        assert(stage_refusal('rooms', w.cut, {area = {z = 7}}) == nil)
        local row = stages_row()
        assert(row.error == ('x'):rep(160) and row.refusals == 0 and row.last == nil)
        assert(#w.refused == 0 and #w.sites == 0)
    """)


@test("recorded shafts keep all their steps and discovered anchors fill gaps")
def _():
    check("""
        local steps = {{0, 0}, {1, 0}, {1, 1}}
        local more = {x = 8, y = 9, z_top = 7, z_bottom = 5}
        w.shafts = {
            {x = 1, y = 2, state = 'marked', z_top = 9, z_bottom = 7, steps = steps},
            {x = 3, y = 4, state = 'open', z_top = 8, z_bottom = 6, steps = steps},
            {x = 5, y = 6, state = 'kept', steps = steps},
        }
        w.found = {{x = 1, y = 2}, {x = 5, y = 6, z_top = 9, z_bottom = 8}}
        assert(stage_refusal('rooms', w.cut, {more_stairs = {more}}) == nil)
        local stairs = w.opts.stairs
        assert(#stairs == 3 and stairs[1].steps == steps and stairs[2].steps == steps)
        assert(stairs[1].steps[3][2] == 1 and stairs[1].z_bottom == 7 and stairs[2].z_top == 8)
        assert(stairs[3] == more)                       -- (the stair it digs from is named: no search over the map)
        stairs = stage_stairs()
        assert(#stairs == 3 and stairs[3] == w.found[2])
        shafts = function() error('could not read shafts') end
        stairs = stage_stairs()
        assert(#stairs == 2 and stairs[1] == w.found[1])
    """)


@test("starts include at most 200 citizens and search finished areas from the middle")
def _():
    check("""
        for i = 1, 201 do w.citizens[i] = {x = i, y = 0, z = 7} end
        local phases = {'furnish', 'decorate', 'done'}
        for i = 1, 151 do
            local x = i * 100
            local phase = phases[(i - 1) % #phases + 1]
            w.projects.list[i] = {phase = phase, area = {x1 = x - 5, y1 = 15, x2 = x + 5, y2 = 25, z = 7}}
        end
        table.insert(w.projects.list, 1, {phase = 'dig', area = {x1 = 0, x2 = 0, y1 = 0, y2 = 0, z = 7}})
        local calls = {}
        walk_group = function(x, y, z)
            assert(z == 7)
            local center = ((x + 5) // 100) * 100
            calls[center] = (calls[center] or 0) + 1
            if center ~= 200 and x == center and y == 19 then return 4 end
            return 0
        end
        local starts = stage_starts()
        assert(#starts == 349 and starts[200] == w.citizens[200])
        assert(starts[201].x == 100 and starts[201].y == 19 and starts[202].x == 300)
        assert(calls[100] == 2 and calls[200] == 25 and calls[15000] == 2)
        assert(calls[0] == nil and calls[15100] == nil)
    """)


@test("a level's successful answer records the need, ground and project location")
def _():
    check("""
        local params = {kind = 'rooms', urgent = true, need = 'beds', name = 'North', plan = {district = 'Housing'}}
        local r = {ok = true, project_id = 4, elevation = -3, in_district = true, anchor = {x = 10, y = 20}, z = 7, replaces = 2}
        note_level(params, r, true)
        assert(#w.notes == 0)
        note_level(params, r)
        local row = w.notes[1]
        assert(row.kind == 'rooms' and row.need == 'urgent, beds, North, Housing')
        assert(row.ground == 'elevation -3, in its district' and row.id == 4 and row.replaces == 2)
        assert(row.x == 10 and row.y == 20 and row.z == 7)
        note_level({kind = 'rooms', why = 'assigned by the council'}, {ok = true, project_id = 5})
        assert(w.notes[2].need == 'assigned by the council' and w.notes[2].ground == nil)
    """)


@test("answers that name no site and already handled refusals skip the book")
def _():
    check("""
        local params = {kind = 'rooms'}
        for _, message in ipairs({
            'there are unfinished building projects', 'could not save the project', 'the plan could not be saved',
        }) do
            note_level(params, {ok = false, error = message})
        end
        for _, flag in ipairs({'searching', 'waiting', 'stage', 'timed_out'}) do
            note_level(params, {ok = false, [flag] = true, error = 'the site is blocked'})
        end
        note_level(params, {ok = false, error = 'the site is blocked'}, true)
        note_level(params, nil)
        assert(#w.book_refused == 0)
        note_level(params, {ok = false, error = 'the site is blocked'})
        assert(w.book_refused[1].kind == 'rooms' and w.book_refused[1].reason == 'the site is blocked')
    """)


@test("handover waits for deep water or magma on its dug tiles")
def _():
    check("""
        local p = w.level()
        w.tiles['10,20,7'] = {liquid = true, depth = 3}
        w.tiles['12,20,7'] = {liquid = true, depth = 7}
        assert(stage_handover(p) == nil)
        w.tiles['11,20,7'] = {liquid = true, depth = 4}
        local r = stage_handover(p)
        assert(r.ok == false and r.rejected and r.waiting and r.stage == 'WATER')
        assert(r.error == "the level isn't handed over yet: water stands in it")
        w.tiles['11,20,7'] = {magma = true, depth = 1}
        assert(stage_handover(p).error == "the level isn't handed over yet: magma stands in it")
        for _, kind in ipairs({'well', 'way_in', 'were_cells'}) do
            p.kind = kind
            assert(stage_handover(p) == nil)
        end
        p.kind, p.dig_done = 'rooms', 'open'
        assert(stage_handover(p) == nil)
    """)


@test("handover needs a known citizen group and accepts diagonal access")
def _():
    check("""
        local p = w.level()
        w.groups['10,20,7'] = 8
        assert(stage_handover(p) == nil)
        w.citizens[1] = {x = 50, y = 50, z = 8}
        w.groups['50,50,8'] = 2
        w.groups['10,20,7'] = 0
        assert(stage_handover(p) == nil)
        w.groups['10,20,7'] = 8
        local r = stage_handover(p)
        assert(r.waiting and r.stage == 'WAY')
        assert(r.error == "the level isn't handed over yet: no dwarf can reach it over finished stairs and floors")
        w.groups['12,21,7'] = 2
        assert(stage_handover(p) == nil)
    """)


@test("handover keeps its original saved deadline and releases at 28 days")
def _():
    check("""
        local p = w.level()
        w.tiles['10,20,7'] = {magma = true}
        local start = w.tick
        assert(stage_handover(p).stage == 'WATER')
        assert(p ~= w.projects.list[1] and p.stage_hold.tick == start and w.saves == 1)
        p = load_projects().list[1]
        assert(p.stage_hold.code == 'WATER' and p.stage_hold.tick == start)
        w.tick = start + 28 * 1200 - 1
        assert(stage_handover(p).waiting and w.saves == 1)
        w.tick = w.tick + 1
        assert(stage_handover(p) == nil and stages_row().note:find('28 days', 1, true))
        assert(stage_handover(load_projects().list[1]) == nil and w.saves == 1)
    """)


@test("clearing the fault clears the saved hold and a new fault gets a new deadline")
def _():
    check("""
        local p = w.level()
        w.tiles['10,20,7'] = {liquid = true, depth = 4}
        assert(stage_handover(p).waiting)
        w.tiles['10,20,7'] = nil
        assert(stage_handover(p) == nil and p.stage_hold == nil)
        assert(w.projects.list[1].stage_hold == nil and w.saves == 2)
        w.tick = w.tick + 1
        w.tiles['10,20,7'] = {magma = true}
        assert(stage_handover(p).waiting and p.stage_hold.tick == w.tick and w.saves == 3)
    """)


@test("forget clears session records and suspended checks")
def _():
    check("""
        w.result = {ok = false, code = 'AIR', words = 'falls into air'}
        assert(stage_refusal('rooms', w.cut).stage == 'AIR')
        w.result = {ok = true, words = 'the cut is proved'}
        assert(stage_refusal('rooms', w.cut) == nil and stages_row().note == 'the cut is proved')
        w.step_error = 'checker failed'
        assert(stage_refusal('rooms', w.cut) == nil and stages_row().error == w.step_error)
        w.step_error, w.clock_step, w.pending = nil, 1, 1
        assert(stage_refusal('rooms', w.cut).searching)
        local begins = w.begins
        stage_forget()
        local row = stages_row()
        assert(row.check and row.refusals == 0 and row.last == nil and row.note == nil and row.error == nil)
        assert(stage_refusal('rooms', w.cut) == nil and w.begins == begins + 1)
    """)


if __name__ == "__main__":
    sys.exit(finish())
