from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

# Exercise hall widening against an in-memory fort.
from lupa.lua53 import LuaRuntime  # noqa: E402


FIXTURE = """
PART_VERSIONS = {}
state = {
    tick = 100, searches = 0, marks = 0, undos = 0, project_saves = 0, floor_saves = 0,
    writable = true, projects = {list = {}, next_id = 21},
    tiles = {}, jobs = {}, blocked = {}, refused = {{name = 'refused'}}, work_box = {name = 'work'},
    store = {floors = {{
        id = 7, z = 30, stair = {x = 40, y = 50}, slots = {},
        runs = {
            {id = 1, what = 'shoulder', first = 1, last = 2, tiles = {{x = 1, y = 3}, {x = 2, y = 3}}},
            {id = 2, what = 'court', first = 3, last = 4, tiles = {{x = 3, y = 3}, {x = 4, y = 3}}},
        },
    }}},
}

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
for x = 41, 44 do state.tiles[key(x, 53, 30)] = {shape = 'WALL'} end

function load_floors()
    if state.floor_error then error('floors unavailable') end
    return state.store, state.writable
end

function save_floors(store)
    state.floor_saves = state.floor_saves + 1
    state.store = store
    return true
end

function load_projects() return state.projects end

function save_projects(data)
    assert(data == state.projects)
    state.project_saves = state.project_saves + 1
    if state.project_save_error then error('project save failed') end
    return not state.project_save_fails
end

function stair_work_open(data)
    for _, p in ipairs(data.list) do
        if p.stair_work and p.phase == 'dig' then return p end
    end
end

function stair_project(data, what, z, x, y, cells, gallery, extra)
    if state.project_creation_fails then return nil end
    local p = {
        id = data.next_id, stair_work = what, phase = 'dig',
        z = z, stair = {x = x, y = y}, shaft_stairs = cells, gallery = gallery,
    }
    for k, v in pairs(extra) do p[k] = v end
    data.list[#data.list + 1] = p
    data.next_id = data.next_id + 1
    return p
end

function mark_stair_cells(cells, gallery)
    assert(#cells == 0)
    for _, c in ipairs(gallery) do
        local tile = state.tiles[key(c.x, c.y, c.z)]
        assert(tile and tile.shape == 'WALL' and not tile.designated)
    end
    for _, c in ipairs(gallery) do
        state.tiles[key(c.x, c.y, c.z)].designated = true
        state.marks = state.marks + 1
    end
    return true
end

function quickfort_apply(mode, cells, z, x, y, command, dry_run)
    assert(mode == 'dig' and command == 'undo' and dry_run == false)
    assert(#cells == 1 and cells[1].x == 0 and cells[1].y == 0 and cells[1].text == 'd4')
    local tile = state.tiles[key(x, y, z)]
    assert(tile.designated)
    tile.designated = nil
    state.undos = state.undos + 1
end

function refused_sites() return state.refused end
function add_work_boxes(reserved) reserved[#reserved + 1] = state.work_box end
function tile_info(x, y, z) return state.tiles[key(x, y, z)] end
function job_tiles() return state.jobs end
function dig_job(job) return job ~= nil and job.kind == 'dig' end
function elevation_offset() return 10 end
function ez(z) return z - OFFSET end
function now_tick() return state.tick end

function natural_wall(tile)
    if tile and tile.shape == 'WALL' and not tile.designated then return true end
    return false, 'not bare rock'
end

function floor_env(floor, stair, z, data, reserved, claims, deadline)
    assert(stair.x == floor.stair.x and stair.y == floor.stair.y and z == floor.z)
    assert(data == state.projects and claims[0][0] and deadline >= os.clock())
    state.reserved = reserved
    return {probe = function(tiles, known, kind)
        assert(kind == 'hall' and known[0][0])
        for _, c in ipairs(tiles) do
            local x, y = stair.x + c.x, stair.y + c.y
            local reason = state.blocked[key(x, y, z)]
            if reason then return false, #tiles > 1 and 'group refused' or reason end
            local ok, why = natural_wall(tile_info(x, y, z))
            if not ok then return false, why end
        end
        return true
    end}
end

function stage_cells(into, cells, z, ax, ay)
    assert(#into == 0 and z == 30 and ax == 40 and ay == 50)
    for _, c in ipairs(cells) do
        assert(c.text == 'd' and c.x >= 1 and c.x <= 4 and c.y == 3)
        into[#into + 1] = {x = ax + c.x, y = ay + c.y, z = z, text = c.text}
    end
    return into
end

function stage_refusal(kind, cells, how)
    assert(kind == 'widen_hall' and how.proved.WATER and how.area == nil)
    for _, c in ipairs(cells) do
        assert(c.text == 'd' and tile_info(c.x, c.y, c.z).shape == 'WALL')
    end
    state.stage_dry_run = how.dry_run
    return state.refusal
end

local HF, FP = {}, {}
function HF.work(floor, options)
    assert(floor ~= state.store.floors[1])
    assert(options.most and options.pillar)
    state.searches = state.searches + 1
    for i, run in ipairs(floor.runs) do
        if not run.to then
            return {run = i, what = run.what, from = run.first, to = run.last, tiles = run.tiles, pillars = {}}
        end
    end
end

function HF.widened(floor, piece)
    local run = floor.runs[piece.run]
    assert(run.what == piece.what and run.last == piece.to)
    run.to = piece.to
    return true
end

function FP.claims(floor)
    return {[0] = {[0] = true}}
end

function reqscript(name)
    if name == 'ai-hallforms' then return HF end
    if name == 'ai-floorplan' then return FP end
    if name == 'ai-builder' then return _ENV end
    error('unexpected script ' .. name)
end
"""


def setup():
    lua = LuaRuntime(unpack_returned_tuples=True)
    new_env = lua.eval("function() return setmetatable({}, {__index = _G}) end")
    load_chunk = lua.eval("function(src, name, env) return assert(load(src, name, 't', env))() end")
    builder, feature = new_env(), new_env()
    load_chunk(FIXTURE, "hall fixture", builder)
    feature.reqscript = builder.reqscript
    for env, name in ((builder, "ai-builder-halls-wide.lua"), (feature, "ai-feat-halls_forms.lua")):
        path = ROOT / "lua" / name
        load_chunk(path.read_text(encoding="utf-8"), f"@{path}", env)
    return lua, builder, feature.FEATURE


@test("bare hall rock is due in map coordinates with the required reservations")
def due_in_rock():
    lua, b, _ = setup()
    projects = b.state.projects.list
    for i, phase in enumerate(("dig", "done", "cancelled"), 1):
        projects[i] = lua.table_from({"phase": phase, "area": lua.table_from({"name": phase})})
    projects[4] = lua.table_from({"phase": "dig", "area": "no box"})

    work, why = b.halls_wide_due(7)
    assert why is None
    assert (work.floor, work.z, work.x, work.y) == (7, 30, 40, 50)
    assert (work.run, work.what, work["from"], work.to) == (1, "shoulder", 1, 2)
    assert [(c.x, c.y, c.z) for c in work.tiles.values()] == [(41, 53, 30), (42, 53, 30)]
    assert work.left == work.waiting == len(work.skipped) == 0
    assert [area.name for area in b.state.reserved.values()] == ["dig", "refused", "work"]
    assert b.halls_wide_due(8) == (None, "no hall is left to widen")


@test("a refused tile stays rock while its neighbour is due")
def partly_refused():
    _, b, _ = setup()
    b.state.blocked["41,53,30"] = "water beside the shoulder"

    work, _ = b.halls_wide_due()
    assert (len(work.tiles), work.tiles[1].x, work.left) == (1, 42, 1)
    assert work.why == "water beside the shoulder"
    assert b.state.tiles["41,53,30"].designated is None


@test("an open shoulder is skipped using a copy of the floor")
def open_piece_skipped():
    _, b, _ = setup()
    for x in (41, 42):
        b.state.tiles[f"{x},53,30"].shape = "FLOOR"

    work, _ = b.halls_wide_due()
    assert (work.run, work.what, len(work.tiles)) == (2, "court", 2)
    skipped = work.skipped[1]
    assert len(work.skipped) == 1
    assert (skipped.run, skipped.what, skipped.to) == (1, "shoulder", 2)
    assert b.state.store.floors[1].runs[1].to is None


@test("a designation and an unmarked digging job both count as waiting")
def waiting_piece():
    lua, b, _ = setup()
    b.state.tiles["41,53,30"].designated = True
    work, _ = b.halls_wide_due()
    assert (work.waiting, len(work.tiles), work.tiles[1].x) == (1, 1, 42)

    b.state.jobs["42,53,30"] = lua.table_from({"kind": "dig"})
    assert b.halls_wide_due() == (None, "no hall is left to widen")
    assert b.state.store.floors[1].runs[1].to is None


@test("dry run stages the cut without marking or saving it")
def dry_run():
    lua, b, _ = setup()
    answer = b.widen_hall(lua.table_from({"floor": 7}), True)

    assert answer.ok and answer.dry_run and b.state.stage_dry_run
    assert (answer.tiles, answer.floor, answer.run, answer.what, answer.elevation, answer.left) == (2, 7, 1, "shoulder", 20, 0)
    assert answer.project_id is None
    assert b.state.marks == b.state.project_saves == b.state.floor_saves == 0
    assert len(b.state.projects.list) == 0 and b.state.projects.next_id == 21
    assert b.state.store.floors[1].runs[1].to is None


@test("a hall project records its gallery, stair and piece")
def project_keys():
    lua, b, _ = setup()
    answer = b.widen_hall(lua.table(), False)
    p = b.state.projects.list[1]

    assert answer.ok and answer.project_id == p.id == 21
    assert (p.stair_work, p.phase, p.z, p.stair.x, p.stair.y) == ("hall", "dig", 30, 40, 50)
    assert len(p.shaft_stairs) == 0 and len(p.gallery) == 2
    assert (p.gallery[1].x, p.gallery[1].y, p.gallery[1].z) == (41, 53, 30)
    assert (p.hall_work.floor, p.hall_work.run, p.hall_work.what, p.hall_work.to) == (7, 1, "shoulder", 2)
    assert len(p.hall_work.skipped) == 0
    assert b.state.projects.next_id == 22 and b.state.project_saves == 1
    assert b.state.tiles["41,53,30"].designated and b.state.tiles["42,53,30"].designated


@test("an open stair or hall work rejects a second work before surveying")
def only_one_work():
    lua, b, _ = setup()
    assert b.widen_hall(lua.table(), False).ok
    b.state.floor_error = True

    for kind in ("hall", "sides"):
        b.state.projects.list[1].stair_work = kind
        answer = b.widen_hall(lua.table(), False)
        assert answer.ok is False and answer.rejected and answer.waiting
        assert answer.error == "a stair or a hall is being worked on already"
    assert b.state.project_saves == 1


@test("a stage refusal is returned unchanged without any marks")
def stage_refuses():
    lua, b, _ = setup()
    b.state.refusal = lua.table_from({"ok": False, "searching": True, "error": "water search in progress"})
    answer = b.widen_hall(lua.table(), False)

    assert b.rawequal(answer, b.state.refusal)
    assert b.state.marks == b.state.project_saves == 0
    assert len(b.state.projects.list) == 0


@test("failed project creation or saving restores the marks, list and next id")
def project_rollback():
    for failure in ("project_creation_fails", "project_save_fails", "project_save_error"):
        lua, b, _ = setup()
        earlier = lua.table_from({"id": 20, "phase": "done"})
        b.state.projects.list[1] = earlier
        b.state[failure] = True

        answer = b.widen_hall(lua.table(), False)
        assert answer.ok is False and answer.error == "the hall work could not be saved"
        assert b.state.marks == b.state.undos == 2
        assert len(b.state.projects.list) == 1 and b.rawequal(b.state.projects.list[1], earlier)
        assert b.state.projects.next_id == 21
        for x in (41, 42):
            assert b.state.tiles[f"{x},53,30"].designated is None


@test("a partly dug gallery records its piece and the skipped shoulder")
def ended_dug():
    lua, b, _ = setup()
    for x in (41, 42):
        b.state.tiles[f"{x},53,30"].shape = "FLOOR"
    assert b.widen_hall(lua.table(), False).ok
    p = b.state.projects.list[1]
    assert p.hall_work.skipped[1].run == 1
    b.state.tiles["43,53,30"].shape = "FLOOR"

    assert b.hall_work_ended(p) is True
    runs = b.state.store.floors[1].runs
    assert (runs[1].to, runs[2].to) == (2, 4)
    assert runs[2].wide_tries is None and b.state.floor_saves == 1


@test("an empty gallery is retried once and recorded on the second failure")
def ended_empty():
    lua, b, _ = setup()
    for attempt in (1, 2):
        assert b.widen_hall(lua.table(), False).ok
        p = b.state.projects.list[attempt]
        p.phase = "cancelled"
        for c in p.gallery.values():
            b.state.tiles[f"{c.x},{c.y},{c.z}"].designated = None

        assert b.hall_work_ended(p) is True
        run = b.state.store.floors[1].runs[1]
        assert b.hall_work_ended(p) is True      # told twice of one project: counted once
        assert run.wide_tries == (1 if attempt == 1 else None)
        assert run.to == (None if attempt == 1 else 2)
    work, _ = b.halls_wide_due()
    assert (work.run, work.what) == (2, "court")


@test("the row caches due work for 1200 ticks and refreshes on rewind, action and completion")
def report_cache():
    lua, b, _ = setup()
    state = b.state
    row = b.halls_wide_row()
    assert (row.due, row.floor, row.run, row.what, row.elevation, row.waiting) == (2, 7, 1, "shoulder", 20, 0)
    assert not row.under_way and state.searches == 1

    p = lua.table_from({"phase": "dig", "stair_work": "hall"})
    state.projects.list[1] = p
    state.tick = 1299
    row = b.halls_wide_row()
    assert row.due == 2 and row.under_way and state.searches == 1
    p.phase = "done"
    state.tick = 1300
    assert not b.halls_wide_row().under_way and state.searches == 2
    state.tick = 1301
    b.halls_wide_row()
    state.tick = 1300
    assert b.halls_wide_row().due == 2 and state.searches == 3

    assert b.widen_hall(lua.table(), False).ok
    row = b.halls_wide_row()
    assert row.due == 0 and row.under_way and row.why == "no hall is left to widen"
    p = state.projects.list[2]
    p.phase = "done"
    state.tiles["41,53,30"].shape = "FLOOR"
    assert b.hall_work_ended(p) is True
    row = b.halls_wide_row()
    assert row.due == 2 and row.what == "court" and not row.under_way


@test("the feature forwards its action and reports the hall section")
def feature_action():
    lua, b, feature = setup()
    assert feature.name == "halls_forms" and feature.dry_ok[1] == "widen_hall"
    answer = feature.actions.widen_hall(lua.table_from({"floor": 7, "dry_run": True}))
    assert answer.ok and answer.dry_run and answer.floor == 7 and b.state.marks == 0
    assert feature.sections.halls_forms().due == 2


@test("the feature rejects a floor that is not a positive whole number")
def bad_floor():
    lua, b, feature = setup()
    for value in (0, -1, 1.5, "7", True, float("inf")):
        answer = feature.actions.widen_hall(lua.table_from({"floor": value}))
        assert answer.ok is False and answer.rejected
        assert answer.error == "widen_hall: floor must be a whole number"
    assert b.state.searches == b.state.marks == 0


@test("a floor loading error is contained in the survey, action, completion and report")
def floor_load_error():
    lua, b, feature = setup()
    b.state.floor_error = True

    work, why = b.halls_wide_due()
    assert work is None and why
    answer = feature.actions.widen_hall(lua.table())
    assert answer.ok is False and answer.error == "the hall could not be widened"
    assert b.hall_work_ended(lua.table()) is False
    row = feature.sections.halls_forms()
    assert row.due == 0 and list(row.keys()) == ["due"]


if __name__ == "__main__":
    sys.exit(finish())
