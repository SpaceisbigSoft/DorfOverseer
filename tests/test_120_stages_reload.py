from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from lupa.lua53 import LuaRuntime  # noqa: E402


PART = ROOT / "lua" / "ai-builder-stages-reload.lua"

STUBS = r"""
local ops = {d = 'dig', h = 'channel', r = 'ramp', u = 'up', j = 'down', i = 'updown'}
local marks = {d = 'Default', h = 'Channel', r = 'Ramp', u = 'UpStair', j = 'DownStair', i = 'UpDownStair'}

local function copy(value)
    if type(value) ~= 'table' then return value end
    local result = {}
    for k, v in pairs(value) do result[k] = copy(v) end
    return result
end

function key(x, y, z)
    return x .. ',' .. y .. ',' .. z
end

map, jobs, work, refusals, read_errors, water_results = {}, {}, {}, {}, {}, {}
calls, reads = {}, {}
data, shaft_data = {list = {}, next_id = 10}, {list = {}}
project_loads, project_saves, shaft_loads, shaft_saves, water_checks = 0, 0, 0, 0, 0
tick, enabled = 600000, true

function seed(x, y, z, shape, dig, marked)
    dig = dig or 'No'
    local t = {shape = shape or 'WALL', dig = dig, marked = marked or false, designated = dig ~= 'No'}
    map[key(x, y, z)] = t
    return t
end

function mark_is(x, y, z, mark)
    local k = key(x, y, z)
    local t = assert(map[k], k)
    assert(t.dig == mark, k .. ' has ' .. t.dig .. ', expected ' .. mark)
    assert(t.designated == (mark ~= 'No'), k)
end

function cell(x, text, y)
    return {x = x, y = y or 0, text = text or 'd'}
end

function project(id, cells, p)
    p = p or {}
    p.id, p.cells = id, {dig = cells}
    p.kind, p.phase = p.kind or 'room', p.phase or 'dig'
    p.z, p.anchor = p.z or 10, p.anchor or {x = 20, y = 30}
    data.list[#data.list + 1] = p
    return p
end

function shaft(id, x, y, top, bottom, steps, state)
    local s = {id = id, x = x, y = y, z_top = top, z_bottom = bottom,
        steps = steps or {{0, 0}}, state = state or 'marked'}
    shaft_data.list[#shaft_data.list + 1] = s
    return s
end

function tile_info(x, y, z)
    local k = key(x, y, z)
    reads[k] = (reads[k] or 0) + 1
    if read_errors[k] then error('unavailable tile ' .. k) end
    return map[k]
end

function job_tiles() return jobs end
function dig_job(job) return job.dig end
function work_at(x, y, z) return work[key(x, y, z)] end
function now_tick() return tick end
function stages_on(name) assert(name == 'reload'); return enabled end
function anchor_of(p) return p.anchor end
function cells_of(p, kind) return p.cells[kind] or {} end

function stair_keys(p)
    local result = {}
    for _, c in ipairs(cells_of(p, 'dig')) do
        local text = c.text:sub(1, 1)
        if text == 'u' or text == 'j' or text == 'i' then
            result[c.x .. ',' .. c.y] = text
        end
    end
    return result
end

function load_projects()
    project_loads = project_loads + 1
    return copy(data)
end

function projects_read_only() return data end

function save_projects(record, quiet)
    assert(quiet == true)
    project_saves = project_saves + 1
    data = record
end

function shafts()
    return {
        load = function() shaft_loads = shaft_loads + 1; return copy(shaft_data) end,
        steps_of = function(s) return s.steps end,
        save = function(record) shaft_saves = shaft_saves + 1; shaft_data = record end,
    }
end

function quickfort_apply(mode, cells, z, ax, ay, command, dry_run)
    assert(mode == 'dig' and #cells == 1 and not dry_run)
    assert(command == nil or command == 'run' or command == 'undo')
    local c = cells[1]
    assert(c.x == 0 and c.y == 0)
    local k = key(ax, ay, z)
    local t = assert(map[k], k)
    local mark = assert(marks[c.text:sub(1, 1)], c.text)
    calls[#calls + 1] = {key = k, text = c.text, command = command or 'run'}
    if command == 'undo' then
        t.dig, t.designated = 'No', false
        return {}
    end
    if refusals[k] then return {} end
    t.dig, t.designated = mark, true
    return {dig_designated = 1}
end

function stat(result, name) return result[name] or 0 end

local stages = {
    cells_of = function(list, z, ax, ay)
        local result = {}
        for _, c in ipairs(list) do
            result[#result + 1] = {x = ax + c.x, y = ay + c.y, z = z, op = assert(ops[c.text:sub(1, 1)])}
        end
        return result
    end,
    check = function(cells, read, opts)
        assert(#cells == 1 and read == tile_info)
        assert(opts.proved.SUPPORT and opts.proved.AIR and opts.proved.WAY and not opts.proved.WATER)
        water_checks = water_checks + 1
        local c = cells[1]
        assert(read(c.x, c.y, c.z))
        local neighbor = read(c.x + 1, c.y, c.z)
        if neighbor and neighbor.liquid == 'water' then
            return {ok = false, code = 'WATER', words = 'Water next to the tile'}
        end
        return water_results[key(c.x, c.y, c.z)] or {ok = true}
    end,
}

function reqscript(name)
    assert(name == 'ai-stages' and ready)
    return stages
end

function run_pass(ms)
    local slices = 0
    while reload_step(ms) do
        slices = slices + 1
        assert(slices < 100, 'reload pass did not finish')
    end
    return reload_row()
end

function assert_same(a, b)
    assert(type(a) == type(b))
    if type(a) ~= 'table' then
        assert(a == b, tostring(a) .. ' differs from ' .. tostring(b))
        return
    end
    for k, v in pairs(a) do assert_same(v, b[k]) end
    for k in pairs(b) do assert(a[k] ~= nil, tostring(k) .. ' is missing') end
end
"""


def run(case: str) -> None:
    lua = LuaRuntime()
    env = lua.eval("setmetatable({PART_VERSIONS = {}}, {__index = _G})")
    load = lua.eval("function(src, name, env) return assert(load(src, name, 't', env))() end")
    load(STUBS, "=reload stubs", env)
    load(PART.read_text(encoding="utf-8"), "@" + str(PART), env)
    load(
        """
        assert(PART_VERSIONS['ai-builder-stages-reload'] == '0.110.0')
        assert(project_loads == 0 and shaft_loads == 0 and next(reads) == nil and #calls == 0)
        ready = true
        """,
        "=part load checks",
        env,
    )
    load(case, "=reload test", env)


@test("an agreeing map leaves every outcome counter at zero")
def _():
    run("""
        project(1, {cell(0), cell(1, 'u'), cell(2, 'h'), cell(3, 'r'), cell(4, 'j')})
        project(2, {cell(1, 'j')})
        seed(20, 30, 10, 'WALL', 'Default')
        seed(21, 30, 10, 'STAIR_UPDOWN')
        seed(22, 30, 10, 'OPEN')
        seed(23, 30, 10, 'RAMP')
        seed(24, 30, 10, 'WALL', 'DownStair')
        local r = run_pass()
        assert_same(r, {
            tick = tick, looked = 5, projects = 2, shafts = 0, missing = 0, wrong = 0,
            doubled = 0, orphan = 0, wet = 0, lost = 0, waiting = 0, refused = 0,
            unread = 0, conflict_n = 0, conflicts = {}, opened = 0, errors = 0,
        })
        assert(#calls == 0 and project_saves == 0 and shaft_saves == 0)
    """)


@test("five missing marks are restored with their stair keys and urgent priority")
def _():
    run("""
        project(1, {cell(0)})
        project(2, {cell(1, 'u'), cell(2, 'j'), cell(3, 'i')}, {
            urgent = true, stair = {x = 20, y = 30}, stairs = {{z = 9, dx = 4, dy = 1, text = 'i'}},
        })
        for x = 20, 23 do seed(x, 30, 10) end
        seed(24, 31, 9)
        local r = run_pass()
        assert(r.missing == 5 and r.errors == 0 and water_checks == 5 and #calls == 5)
        for i, text in ipairs({'d', 'u2', 'j2', 'i2', 'i2'}) do
            assert(calls[i].text == text and calls[i].command == 'run')
        end
        mark_is(20, 30, 10, 'Default')
        mark_is(21, 30, 10, 'UpStair')
        mark_is(22, 30, 10, 'DownStair')
        mark_is(23, 30, 10, 'UpDownStair')
        mark_is(24, 31, 9, 'UpDownStair')
    """)


@test("a wrong mark is replaced and an up-down mark satisfies an up stair")
def _():
    run("""
        project(1, {cell(0, 'h'), cell(1, 'u'), cell(2, 'r')})
        seed(20, 30, 10, 'WALL', 'Default')
        seed(21, 30, 10, 'WALL', 'UpDownStair')
        seed(22, 30, 10, 'FLOOR')
        local r = run_pass()
        assert(r.wrong == 1 and r.lost == 1 and r.errors == 0 and #calls == 2)
        assert(calls[1].command == 'undo' and calls[1].text == 'd')
        assert(calls[2].command == 'run' and calls[2].text == 'h')
        mark_is(20, 30, 10, 'Channel')
        mark_is(21, 30, 10, 'UpDownStair')
        mark_is(22, 30, 10, 'No')
    """)


@test("a three-step shaft regains marks along its partly dug column")
def _():
    run("""
        shaft(1, 40, 50, 12, 10, {{0, 0}, {1, 0}, {1, 1}})
        for _, pos in ipairs({{40, 50}, {41, 51}}) do
            seed(pos[1], pos[2], 12, 'WALL', 'DownStair')
            seed(pos[1], pos[2], 11, 'WALL', 'UpDownStair')
            seed(pos[1], pos[2], 10, 'WALL', 'UpStair')
        end
        seed(41, 50, 12)
        seed(41, 50, 11, 'STAIR_UPDOWN')
        seed(41, 50, 10)

        shaft(2, 45, 50, 12, 10)
        for z = 10, 12 do seed(45, 50, z) end
        local r = run_pass()
        assert(r.shafts == 2 and r.missing == 2 and r.opened == 0 and r.errors == 0)
        assert(water_checks == 2 and #calls == 2)
        mark_is(41, 50, 12, 'DownStair')
        mark_is(41, 50, 10, 'UpStair')
        for z = 10, 12 do mark_is(45, 50, z, 'No') end
    """)


@test("water beside a missing mark and an unknown water check are reported")
def _():
    run("""
        project(1, {cell(0), cell(4, 'u')})
        seed(20, 30, 10)
        seed(21, 30, 10).liquid = 'water'
        seed(24, 30, 10)
        water_results[key(24, 30, 10)] = {code = 'WATER', words = 'Water unknown'}
        local r = run_pass()
        assert(r.wet == 2 and r.missing == 0 and r.errors == 0 and #calls == 0)
        assert(r.conflict_n == 2)
        assert_same(r.conflicts, {
            {x = 20, y = 30, z = 10, first = 1, why = 'Water next to the tile'},
            {x = 24, y = 30, z = 10, first = 1, why = 'Water unknown'},
        })
        mark_is(20, 30, 10, 'No')
        mark_is(24, 30, 10, 'No')
    """)


@test("only recent unclaimed cancelled marks of the recorded kind are removed")
def _():
    run("""
        project(1, {cell(0), cell(1), cell(2), cell(3), cell(4), cell(5), cell(6), cell(9)},
            {phase = 'cancelled', cancelled_tick = tick - 403200})
        project(2, {cell(1)})
        project(3, {cell(7)}, {phase = 'cancelled', cancelled_tick = tick - 403201})
        shaft(1, 29, 30, 10, 9, nil, 'open')
        for x = 20, 29 do seed(x, 30, 10, 'WALL', 'Default') end
        work[key(22, 30, 10)] = 99
        seed(23, 30, 10, 'WALL', 'Default', true)
        jobs[key(24, 30, 10)] = {dig = false}
        seed(25, 30, 10, 'WALL', 'Channel')
        seed(26, 30, 10, 'FLOOR', 'Default')
        local r = run_pass()
        assert(r.orphan == 1 and r.errors == 0 and #calls == 1 and calls[1].command == 'undo')
        mark_is(20, 30, 10, 'No')
        mark_is(25, 30, 10, 'Channel')
        for _, x in ipairs({21, 22, 23, 24, 26, 27, 28, 29}) do mark_is(x, 30, 10, 'Default') end
        for _, x in ipairs({27, 28}) do assert(reads[key(x, 30, 10)] == nil) end
        assert(reads[key(29, 30, 9)] == nil)
    """)


@test("a marker-only tile waits and an active dig job covers its tile")
def _():
    run("""
        project(1, {cell(0, 'h'), cell(1), cell(2)})
        seed(20, 30, 10, 'WALL', 'Default', true)
        seed(21, 30, 10)
        seed(22, 30, 10)
        jobs[key(21, 30, 10)] = {dig = true}
        jobs[key(22, 30, 10)] = {dig = false}
        local r = run_pass()
        assert(r.waiting == 1 and r.missing == 1 and r.errors == 0 and #calls == 1)
        assert(map[key(20, 30, 10)].marked)
        mark_is(20, 30, 10, 'Default')
        mark_is(21, 30, 10, 'No')
        mark_is(22, 30, 10, 'Default')
    """)


@test("a well and a finished project protect their tiles from the reload pass")
def _():
    run("""
        project(1, {cell(0)}, {kind = 'well', stair = {x = 21, y = 31}, stairs = {{z = 9, text = 'u'}}})
        project(2, {cell(2)}, {phase = 'done'})
        project(3, {cell(0), cell(2)})
        seed(20, 30, 10)
        seed(21, 31, 9)
        seed(22, 30, 10, 'WALL', 'Channel')
        local r = run_pass()
        assert(r.looked == 2 and r.conflict_n == 0 and r.errors == 0 and #calls == 0)
        assert(reads[key(21, 31, 9)] == nil)
        mark_is(20, 30, 10, 'No')
        mark_is(22, 30, 10, 'Channel')
    """)


@test("the smallest project ID keeps the conflicting tile and both projects continue")
def _():
    run("""
        project(9, {cell(0, 'u'), cell(1)})
        project(4, {cell(0)})
        project(2, {cell(0), cell(2)})
        seed(20, 30, 10, 'WALL', 'UpStair')
        seed(21, 30, 10)
        seed(22, 30, 10)
        local r = run_pass()
        assert(r.conflict_n == 1 and r.missing == 2 and r.errors == 0 and project_saves == 1)
        assert_same(r.conflicts, {{x = 20, y = 30, z = 10, first = 2, held = 9, why = 'dig over a stair'}})
        local later, compatible, first = table.unpack(data.list)
        assert_same(later.stage_held, {[key(20, 30, 10)] = 2})
        assert(compatible.stage_held == nil and first.stage_held == nil)
        assert(stage_held(later, 20, 30, 10))
        assert(not stage_held(later, 21, 30, 10))
        for x = 20, 22 do mark_is(x, 30, 10, 'Default') end
        first.phase = 'done'
        assert(not stage_held(later, 20, 30, 10))
    """)


@test("double default marks are undone with the claim key when there is no job")
def _():
    run("""
        project(1, {cell(0), cell(1, 'u'), cell(2), cell(3)})
        seed(20, 30, 10, 'FLOOR', 'Default')
        seed(21, 30, 10, 'STAIR_UP', 'Default')
        seed(22, 30, 10, 'FLOOR', 'Channel')
        seed(23, 30, 10, 'FLOOR', 'Default')
        jobs[key(23, 30, 10)] = {dig = false}
        local r = run_pass()
        assert(r.doubled == 2 and r.errors == 0 and #calls == 2)
        assert(calls[1].command == 'undo' and calls[1].text == 'd')
        assert(calls[2].command == 'undo' and calls[2].text == 'u')
        mark_is(20, 30, 10, 'No')
        mark_is(21, 30, 10, 'No')
        mark_is(22, 30, 10, 'Channel')
        mark_is(23, 30, 10, 'Default')
    """)


@test("a zero budget looks at one tile per slice and produces the same row")
def _():
    run("""
        project(1, {cell(0), cell(1), cell(2)})
        for x = 20, 22 do seed(x, 30, 10) end
        assert(next(reload_row()) == nil)
        assert(reload_step(0))
        assert_same(reload_row(), {running = true, looked = 1, of = 3})
        assert(#calls == 1)
        assert(reload_step(0))
        assert_same(reload_row(), {running = true, looked = 2, of = 3})
        assert(#calls == 2)
        assert(not reload_step(0))
        assert(#calls == 3)
        local sliced = reload_row()
        assert(sliced.looked == 3 and sliced.missing == 3 and sliced.errors == 0)
        reload_forget()
        for x = 20, 22 do seed(x, 30, 10) end
        assert_same(sliced, run_pass(10000))
    """)


@test("the reload pass runs once and reload_forget permits another pass")
def _():
    run("""
        project(1, {cell(0)})
        seed(20, 30, 10)
        assert(run_pass().missing == 1)
        seed(20, 30, 10)
        assert(not reload_step())
        assert(#calls == 1 and reload_row().missing == 1)
        mark_is(20, 30, 10, 'No')
        reload_forget()
        assert(next(reload_row()) == nil)
        assert(run_pass().missing == 1 and #calls == 2)
        mark_is(20, 30, 10, 'Default')
    """)


@test("a disabled pass performs no reads or writes and checks the switch again")
def _():
    run("""
        enabled = false
        project(1, {cell(0)})
        seed(20, 30, 10)
        assert(not reload_step())
        assert(next(reload_row()) == nil and next(reads) == nil and #calls == 0)
        assert(project_loads == 0 and shaft_loads == 0 and project_saves == 0 and shaft_saves == 0)
        enabled = true
        assert(run_pass().missing == 1)
        mark_is(20, 30, 10, 'Default')
    """)


@test("item errors, unread tiles, and refused marks allow the pass to continue")
def _():
    run("""
        project(1, {cell(0), cell(1), cell(2), cell(3)})
        read_errors[key(20, 30, 10)] = true
        seed(22, 30, 10)
        refusals[key(22, 30, 10)] = true
        seed(23, 30, 10)
        local r = run_pass()
        assert(r.looked == 4 and r.errors == 1 and r.unread == 1 and r.refused == 1 and r.missing == 1)
        mark_is(22, 30, 10, 'No')
        mark_is(23, 30, 10, 'Default')
    """)


@test("only a fully dug marked shaft is opened and the record is saved once")
def _():
    run("""
        shaft(1, 40, 50, 12, 10, {{0, 0}, {1, 1}})
        for _, pos in ipairs({{40, 50}, {41, 51}}) do
            seed(pos[1], pos[2], 12, 'STAIR_DOWN')
            seed(pos[1], pos[2], 11, 'STAIR_UPDOWN')
            seed(pos[1], pos[2], 10, 'STAIR_UP')
        end
        shaft(2, 45, 50, 11, 10)
        seed(45, 50, 11, 'STAIR_DOWN')
        seed(45, 50, 10, 'FLOOR')
        shaft(3, 46, 50, 11, 10, nil, 'open')
        local r = run_pass()
        assert(r.opened == 1 and r.lost == 1 and r.looked == 8 and r.errors == 0)
        assert(shaft_data.list[1].state == 'open' and shaft_data.list[2].state == 'marked')
        assert(reads[key(46, 50, 11)] == nil and shaft_saves == 1 and #calls == 0)
    """)


@test("holds are merged into fresh projects and entries naming finished projects are cleared")
def _():
    run("""
        project(1, {cell(0), cell(1)}, {stage_held = {old = 3}})
        project(2, {cell(0, 'u')})
        project(3, {}, {phase = 'done', stage_held = {old = 99}})
        seed(20, 30, 10, 'WALL', 'UpStair')
        seed(21, 30, 10, 'WALL', 'Default')
        assert(reload_step(0) and project_saves == 0)
        data.list[1].stage_held.keep = 2
        data.list[2].params = {name = 'changed during reload'}
        data.next_id = 88
        assert(not reload_step(0))
        assert(project_saves == 1 and reload_row().errors == 0 and data.next_id == 88)
        assert_same(data.list[1].stage_held, {keep = 2})
        assert_same(data.list[2].stage_held, {[key(20, 30, 10)] = 1})
        assert(data.list[2].params.name == 'changed during reload')
        assert(data.list[3].stage_held == nil)
    """)


@test("a stair work's steps and landing are nobody's orphans: a cancelled level under them takes no mark off, nor does one begun mid-pass")
def _():
    run("""
        project(1, {cell(0, 'd'), cell(1, 'd')}, {phase = 'cancelled', cancelled_tick = now_tick()})
        project(2, {}, {kind = 'way_in', stair_work = 'sides', shaft_stairs = {{x = 20, y = 30, z = 10, key = 'i'}}, gallery = {{x = 21, y = 30, z = 10}}})
        seed(20, 30, 10, 'WALL', 'Default')
        seed(21, 30, 10, 'WALL', 'Default')
        local r = run_pass()
        assert(r.orphan == 0 and r.errors == 0 and #calls == 0, r.orphan)
        mark_is(21, 30, 10, 'Default')
    """)


@test("another kind of mark on a claimed tile, one the AI never puts there, is the player's and stays")
def _():
    run("""
        project(1, {cell(0, 'd')})
        seed(20, 30, 10, 'WALL', 'Channel')
        local r = run_pass()
        assert(r.wrong == 0 and r.waiting == 1 and #calls == 0)
        mark_is(20, 30, 10, 'Channel')
    """)


@test("a level centred on the staircase: its own floor cell over the stair neither quarrels with the next level's stair nor is marked")
def _():
    run("""
        shaft(1, 20, 30, 12, 9, {{0, 0}})
        project(1, {cell(0, 'd'), cell(1, 'd')})
        seed(20, 30, 12, 'STAIR_DOWN')
        seed(20, 30, 11, 'STAIR_UPDOWN')
        seed(20, 30, 10, 'WALL')
        seed(20, 30, 9, 'WALL', 'UpStair')
        seed(21, 30, 10, 'WALL', 'Default')
        local r = run_pass()
        assert(r.conflict_n == 0 and r.errors == 0 and r.missing == 1, r.missing)
        mark_is(20, 30, 10, 'UpDownStair')
    """)


if __name__ == "__main__":
    sys.exit(finish())
