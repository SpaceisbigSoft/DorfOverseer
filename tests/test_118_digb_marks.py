"""(0.118 digb) Digging and building read whole: a level in marker mode is not "dug out", the last redesignations,
another's job on a tile to dig, the stair of an extension in reach, a way in while the gates are watched.

    python tests/test_118_digb_marks.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, make_test, skip  # noqa: E402

E = None
if have_lua():
    import test_b16_floors_end_to_end as E  # noqa: E402
    LUA, B, W = E.LUA, E.B, E.W
    LUA.execute("""
      df = df or {}
      df.job_type = df.job_type or {}
      df.job_type.Dig, df.job_type[3] = 3, 'Dig'
      df.job_type.SmoothWall, df.job_type[70] = 70, 'SmoothWall'
    """)


def _reset():
    if E is None:
        skip("needs the lupa package (pip install lupa)")
    E._reset()


test = make_test(before=_reset)


def level():
    r = E.start(kind="bedrooms", rooms=4, room_size=3)
    assert r.ok, r.error
    p = E.project(r.project_id)
    return r.project_id, p, sorted((t[0], t[1]) for t in E.proj_tiles(p))


def shown():
    return B.projects_report().open[1]


@test("one tile cancelled and the rest in marker mode: made real first, never 'dug out: furnish it'")
def _():
    id_, p, tiles = level()
    d = B.dig_progress(p)
    assert d.dug == 0 and d.total > 20, dict(d)
    LUA.eval("""function(W)
      local first = true
      for _, t in pairs(W.tiles) do
        if t.designated then
          t.designated = false
          if first then first = false else t.marked = true end
        end
      end end""")(W)
    o = shown()
    assert o.dig.stuck == 1 and o.dig.marked == o.dig.total - 1, dict(o.dig)
    assert o.next is False, o.next
    r = B.furnish_project(id_, True)
    assert not r.ok and "not finished" in r.error, dict(r)
    # none of them could be made real: they are rock like the other, and the level ends
    p.unmark_failed = True
    assert shown().next == "cancel", shown().next


@test("the dig jobs renewed: a smoothing on a tile still to be dug is another's and stays")
def _():
    gone = LUA.eval("""function(B, W)
      local seen = {}
      local function job(id, kind, x) return {id = id, job_type = kind, pos = {x = x, y = 90, z = 63}} end
      local a, b = job(1, 3, 90), job(2, 70, 91)
      local old, rem = df.global, dfhack.job
      df.global = setmetatable({world = {jobs = {list = {next = {item = a, next = {item = b}}}}}}, {__index = old})
      dfhack.job = setmetatable({getWorker = function() return nil end,
                                 removeJob = function(j) seen[#seen + 1] = j.id return true end}, {__index = rem})
      local ok, n = pcall(B.renew_dig_at, {['90,90,63'] = 'd', ['91,90,63'] = 'd'}, 2)
      df.global, dfhack.job = old, rem
      assert(ok, n)
      return n .. ':' .. table.concat(seen, ',')
    end""")(B, W)
    assert gone == "1:1", gone


@test("the first step under a staircase that ends in an up/down stair is in reach from above; without the stair it is not")
def _():
    id_, p, tiles = level()
    p.cells.dig = LUA.table()
    p.stair = LUA.table_from({"x": 90, "y": 90})
    p.stairs = LUA.table_from({1: LUA.table_from({"z": 60, "text": "i"}), 2: LUA.table_from({"z": 59, "text": "u"})})
    for z in (60, 59):
        W.set(90, 90, z, LUA.table_from({"shape": "WALL", "designated": True}))
    LUA.eval("""function(W, B) W.set(90, 90, 61, {shape = 'STAIR_UPDOWN'})
      dfhack.maps = dfhack.maps or {}
      SAVED = {dfhack.maps.getWalkableGroup, B.citizen_positions}
      dfhack.maps.getWalkableGroup = function(q) return (q.x == 90 and q.y == 90 and q.z == 61) and 7 or 0 end
      B.citizen_positions = function() return {{x = 90, y = 90, z = 61}} end end""")(W, B)
    try:
        d = B.dig_progress(p)
        assert d.reach.reachable == 1, dict(d.reach)
        W.set(90, 90, 61, LUA.table_from({"shape": "FLOOR"}))
        d = B.dig_progress(p)
        assert d.reach.reachable == 0 and not d.reach.partial, dict(d.reach)
    finally:
        LUA.eval("function(B) dfhack.maps.getWalkableGroup, B.citizen_positions = SAVED[1], SAVED[2] end")(B)


@test("a level whose up stair was taken further down for the next one is dug out whole: no spot of rock")
def _():
    id_, p, tiles = level()
    E.dig_all()
    p.stair = LUA.table_from({"x": 90, "y": 90})
    p.stairs = LUA.table_from({1: LUA.table_from({"z": 60, "text": "u"})})
    for shape, stuck in (("STAIR_UP", 0), ("STAIR_UPDOWN", 0), ("FLOOR", 1)):
        W.set(90, 90, 60, LUA.table_from({"shape": shape}))
        d = B.dig_progress(p)
        assert d.stuck == stuck and d.dug == d.total - stuck, (shape, dict(d))


def way(pocket=None):
    id_, p, tiles = level()
    p.kind, p.pocket, p.cells.dig = "way_in", pocket, LUA.table()
    p.stairs = LUA.table()
    p.shaft_stairs = LUA.table_from({1: LUA.table_from({"x": 90, "y": 90, "z": 60, "key": "i"}),
                                     2: LUA.table_from({"x": 90, "y": 90, "z": 59, "key": "u"})})
    W.set(90, 90, 60, LUA.table_from({"shape": "WALL"}))                       # its mark is lost
    W.set(90, 90, 59, LUA.table_from({"shape": "WALL", "designated": True}))
    return p


def armed(on):
    LUA.eval("""function(B, on) B.way_in_gates = function() return {GATES = {armed = on}} end end""")(B, on)


@test("a lost step of a way in is not marked again while the gates are watched, keeps its tries, and comes back after")
def _():
    old = B.way_in_gates
    try:
        p = way()
        armed(True)
        d = B.dig_progress(p)
        assert d.redig_due is None and d.shut == 1 and d.stuck == 0, dict(d)
        r = B.redig_projects()
        assert not r.ok and not W.get(90, 90, 60).designated and p.redug is None, dict(r)
        assert shown().next is False, shown().next
        armed(False)
        assert B.redig_projects().ok and W.get(90, 90, 60).designated
        # a pocket's way out joins inside to inside: put back at any time
        _reset()
        p = way(True)
        armed(True)
        assert B.redig_projects().ok and W.get(90, 90, 60).designated
    finally:
        B.way_in_gates = old


@test("the game takes none of the lost tiles: said so, not 'ok' with 0 tiles")
def _():
    p = way()
    LUA.eval("""function(B) KEPT_QF = B.quickfort_apply
      B.quickfort_apply = function() return {dig_designated = {value = 0}} end end""")(B)
    old = B.way_in_gates
    try:
        armed(False)
        r = B.redig_projects()
        assert r.ok is False and r.rejected and "took none" in r.error, dict(r)
        assert p.redug["90,90,60"] == 1
    finally:
        B.way_in_gates = old
        LUA.eval("function(B) B.quickfort_apply = KEPT_QF end")(B)


@test("a full winter cistern whose landing is still to be dug digs it first, and has its well then")
def _():
    r = LUA.eval("""function(B)
      local keep = {B.load_projects, B.dig_progress, B.filled_well_filling, B.filled_well_ready}
      local dig = {total = 10, dug = 9, stuck = 0, marked = 0}
      B.load_projects = function() return {next_id = 2, list = {{id = 1, kind = 'well', phase = 'dig', z = 63, filling = {}, params = {},
          cells = {dig = {}}, anchor = {x = 90, y = 90}}}} end
      B.dig_progress = function() return dig end
      B.filled_well_filling = function() return {depth = 6, days = 9} end
      local ready = true
      B.filled_well_ready = function() return ready end
      local out = {}
      out[1] = tostring(B.projects_report().open[1].next)
      dig.dug = 10
      out[2] = tostring(B.projects_report().open[1].next)
      ready = false
      out[3] = tostring(B.projects_report().open[1].next)
      B.load_projects, B.dig_progress, B.filled_well_filling, B.filled_well_ready = keep[1], keep[2], keep[3], keep[4]
      return table.concat(out, ' ')
    end""")(B)
    assert r == "false furnish false", r


if __name__ == "__main__":
    sys.exit(finish())
