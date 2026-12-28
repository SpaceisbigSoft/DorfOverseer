"""(0.118v bridge) Bridge commands that answered "ok" and had no effect, or the wrong one (bench logs of 27 Dec):

- cross_cavern marked the same stair tile fifteen times in 37 days: DF takes a tile's dig mark off when its job goes on the
  list, and the crossing read such a tile as not begun;
- a planned piece buildingplan still seeks the parts of was let go: a builder comes, finds none, and DF takes the plan away
  (seen on the bench's own hand, mended there in 0.118d; free_gate_jobs, free_slabs, the rooms' walls and the breach's walls did the same);
- one serving a sentence was not known as busy: the punishment holds the unit, the crimes are looked up by number;
- the place everything is judged "in reach" from was the first citizen's, a dwarf walled in for good too.

    python tests/test_118v_bridge_effect.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402
from lupa.lua53 import LuaRuntime  # noqa: E402


def load(path):
    """Another test file's rig, its tests not run."""
    import harness
    g = {"__file__": str(ROOT / "tests" / path), "__name__": "rig"}
    real, harness.test = harness.test, lambda name, *_a, **_k: lambda fn: fn
    try:
        exec(compile((ROOT / "tests" / path).read_text(encoding="utf-8"), path, "exec"), g)
    finally:
        harness.test = real
    return g


def fn(file, name):
    """One top-level function's text."""
    text = (ROOT / "lua" / file).read_text(encoding="utf-8")
    return re.search(r"^function " + re.escape(name) + r"\(.*?^end$", text, re.S | re.M).group(0)


D = load("test_r47_descent_reserves.py")
R36 = load("test_r36_gates.py")


@test("cross_cavern: a tile whose dig job is on the list is marked already, not marked again")
def _():
    lua, env, w = D["world"]()
    a = D["T"](lua, {"x": 50, "y": 50, "elev": -10, "layer": "Cavern1"})
    r = env.cross_cavern(a, False, w.layers())
    assert r.ok and r.placed == 9, dict(r)                       # z 90 to 82
    n = len(list(w.qf.values()))
    # DF: the marks off, the jobs on the list
    lua.execute("""local env = ...
      local old = env.reqscript
      env.reqscript = function(name)
          if name == 'ai-cavern-dig' then
              return {jobbed = function(t, x, y, z)
                  if t and x == 50 and y == 50 and z >= 82 and z <= 90 then t.designated, t.job = true, 'queued' end
                  return t
              end}
          end
          return old(name)
      end""", env)
    r = env.cross_cavern(a, False, w.layers())
    assert not r.ok and r.waiting and len(list(w.qf.values())) == n, dict(r)
    assert env.report(w.layers()).state == "working"


def gate(planned):
    E, G = R36["_ns"]["rig"]()
    t, lua = R36["t"], R36["LUA"]
    job = t({"flags": t({"suspend": True})})
    G.blds[50] = t({"id": 50, "x1": 30, "y1": 31, "x2": 30, "y2": 31, "z": 170, "jobs": t([job]),
                    "getBuildStage": lua.eval("function() return 0 end"),
                    "getMaxBuildStage": lua.eval("function() return 1 end")})
    E.GATES.entrances[1].pending_ids = t([50])
    E.df["global"].building_next_id = 60
    lua.execute("""local E, planned = ...
      local old = E.reqscript
      E.reqscript = function(n)
          if n == 'ai-builder' then
              return setmetatable({is_planned = function() return planned end}, {__index = function(_, k) return old(n)[k] end})
          end
          return old(n)
      end""", E, planned)
    return E.free_gate_jobs(1, False, True), job


@test("free_gate_jobs: a piece whose parts are still sought stays held, and the answer says so")
def _():
    r, job = gate(True)
    assert not r.ok and job.flags.suspend and "till its parts are found" in r.error, dict(r)
    r, job = gate(False)
    assert r.ok and r.unsuspended == 1 and not job.flags.suspend, dict(r)


@test("the rooms' and the breach's walls: held while their stone is sought, let go once it is there")
def _():
    for planned in (True, False):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""planned = ...
          job = {flags = {suspend = true}}
          wall = {id = 5, jobs = {job}}
          function reqscript(n) return {is_planned = function(b) return planned end, want = function() end} end
          function planned_walls() return {{x = 1, y = 1, z = 1, b = wall}} end
          function smooth_marked() return true end
          function clear_smooth() end
          function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
          function planned_at() return wall, job end
          function construction_at() return wall end
          dfhack = {job = {getWorker = function() return nil end}}
          GAME = {}""", planned)
        lua.execute(fn("ai-builder-rooms-walls.lua", "stalled_walls"))
        assert lua.eval("stalled_walls(true)") == 1 and lua.eval("job.flags.suspend") is planned
        lua.execute("job.flags.suspend = true")
        lua.execute(fn("ai-defence-breach.lua", "GAME.first"))
        assert lua.eval("GAME.first({{}})") == ("no stone yet" if planned else "suspended")
        assert lua.eval("job.flags.suspend") is planned


@test("free_slabs: a memorial whose slab is still sought is not let go")
def _():
    for planned in (True, False):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""planned = ...
          local h = {centerx = 1, centery = 1, z = 1, getType = function() return 'Slab' end}
          job = {flags = {suspend = true}, items = {}}
          local slab = {engraving_type = 'M', flags = {in_job = true}, specific_refs = {{type = 'JOB', data = {job = job}}}}
          df = {global = {world = {items = {other = {SLAB = {slab}}}}}, slab_engraving_type = {Memorial = 'M'},
                specific_ref_type = {JOB = 'JOB'}, building_type = {Slab = 'Slab'}, item = {find = function() end}}
          dfhack = {job = {getHolder = function() return h end}, maps = {getTileBlock = function() return {items = {}} end}}
          function citizen_anchor() return nil end
          function reqscript() return {is_planned = function() return planned end} end
          function reject(e) return {ok = false, error = e} end""", planned)
        lua.execute(fn("ai-bridge-actions-civic.lua", "act_free_slabs"))
        r = lua.eval("act_free_slabs({})")
        assert bool(r.ok) is (not planned) and lua.eval("job.flags.suspend") is planned, dict(r)


@test("convict: one serving a sentence is busy, whether the punishment holds the unit or its number")
def _():
    for held in ("{id = 7}", "7"):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""df = {unit = {find = function(id) return {id = id} end},
            global = {plotinfo = {punishments = {{criminal = %s}}}}}""" % held)
        lua.execute(fn("ai-bridge-report-fort.lua", "punished_unit"))
        lua.execute(fn("ai-bridge-report-fort.lua", "convict_busy"))
        assert lua.eval("convict_busy({})[7]") is True, held


@test("the fort's reach is judged from where most live, not from a dwarf walled in who heads the list")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""units = {{x = 1}, {x = 2}, {x = 3}, {x = 4}}
      groups = {[1] = 9, [2] = 5, [3] = 5, [4] = 5}
      function report_citizens() return units end
      function xyz2pos(x, y, z) return {x = x, y = y, z = z} end
      dfhack = {units = {getPosition = function(u) return u.x, 0, 0 end},
                maps = {getWalkableGroup = function(p) return groups[p.x] end}}""")
    for name in ("main_walk_groups", "citizen_anchor"):
        lua.execute(fn("ai-bridge-report-supplies.lua", name))
    assert lua.eval("citizen_anchor().x") == 2
    lua.execute("dfhack.maps.getWalkableGroup = nil")
    assert lua.eval("citizen_anchor().x") == 1, "no groups to be read: the first, as before"
    assert lua.eval("(function() units = {} return citizen_anchor() end)()") is None


finish()
