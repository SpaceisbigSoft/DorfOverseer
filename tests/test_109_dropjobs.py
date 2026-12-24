"""0.109: a dwarf moved or put to bed lets go of his old job whatever it was (DFHack 53.17-r1 Job.cpp: removeWorker
is false for a job with no building), but never of a rest, a drink or a patient's care; and jobs freed by
removeJob are not read again from ai-builder's kept map.

    python tests/test_109_dropjobs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402


def src(name: str) -> str:
    return (ROOT / "lua" / name).read_text(encoding="utf-8")


KINDS = ["Fish", "StoreItemInStockpile", "Dig", "SmoothWall", "Rest", "Sleep", "Drink", "DrinkItem", "Eat", "Surgery",
         "DressWound", "DiagnosePatient", "GiveWater", "RecoverWounded", "StrangeMoodFell", "PullLever"]

WORLD = r"""
local helpers, kinds = ...
R = {removed = {}, DES = {dig = 0}}
JT = {}
for i, k in ipairs(kinds) do JT[i] = k; JT[k] = i end
xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
df = {job_type = JT, tile_dig_designation = {No = 0, Default = 1}, mood_type = {Berserk = 1}, unit_path_goal = {None = -1}}
dfhack = {maps = {getTileFlags = function() return R.DES end, getTileBlock = function() return {flags = {}} end},
  units = {teleport = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z} return true end},
  job = {removeWorker = function(j) if not j.holder then return false end j.unit.job.current_job = nil return true end,
         removeJob = function(j) table.insert(R.removed, j.job_type) j.unit.job.current_job = nil j.pos, j.job_type = nil, nil return true end}}
PARTS = {}
assert(load(helpers))()
U = {drop_job = drop_job}
reqscript = function(n) return n == 'ai-util' and U or {drop_path = function() end, cell_spot = function() return R.spot end} end
function R.unit(kind, holder)
  local u = {id = 1, mood = 1, pos = {x = 1, y = 1, z = 1}, job = {}, flags1 = {}, opponent = {unit_id = -1}, path = {path = {}, dest = {}}}
  u.job.current_job = {id = 3, job_type = JT[kind], holder = holder, unit = u, pos = {x = 5, y = 6, z = 7}}
  return u
end
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD, src("ai-util-helpers.lua"), lua.table_from(KINDS))
    return lua, lua.globals().R


def cut(text: str, start: str) -> str:
    i = text.index(start)
    return text[i:text.index("\nend\n", i) + 5]


def movers(lua):
    """The four moves, each as f(unit)."""
    out = {}
    out["vault"] = lua.execute("local U0 = U; local U = function() return U0 end; GAME = {teleport = dfhack.units.teleport}\n"
                               "local function T() return reqscript('x') end\nlocal function at(u, p) return u.pos.x == p.x end\n"
                               + cut(src("ai-feat-weres.lua"), "local function move(u, p, keep_job)")
                               + "return function(u) return move(u, {x = 9, y = 9, z = 1}) end")
    out["rescue"] = lua.execute("VAULT_DO = {teleport = dfhack.units.teleport}; shape_at = function() return 'FLOOR' end\n"
                                "walk_group = function() return 1 end\n"
                                "local function vault_at(u, v) return u.pos.x == v.x and u.pos.y == v.y end\n"
                                + cut(src("ai-werecells.lua"), "local function vault_move(u, v, t)")
                                + "return function(u) return vault_move(u, {x = 1, y = 1, z = 1, out = {x = 3, y = 1}, door = {x = 2, y = 1}}, 0) end")
    out["cell"] = lua.execute("changed = function() return false end; other_in_zone = changed; drop_path = changed\n"
                              "cell_spot = function() return {x = 9, y = 9, z = 1} end\n"
                              + cut(src("ai-threats-actions.lua"), "local function move_in(u, z, uid)")
                              + "return function(u) return move_in(u, {}, 1) end")
    out["killer"] = lua.execute("mood_name = function() return 'Berserk' end; dead = function() return false end\n"
                                "R.spot = {x = 9, y = 9, z = 1}; other_in_zone = dead; in_zone = function(_, x) return x == 9 end\n"
                                "local c = {zone = 1}; state = function() return {cells = {['1'] = c}} end; zone_by_id = function() return {} end\n"
                                "cell = function() c.locked = true end; save = function() end\n"
                                + cut(src("ai-killers-cell.lua"), "function hold_mad(u)") + "return hold_mad")
    return out


@test("moved into a cell or out of it: fishing, a haul and a dig are let go; a rest, a drink, a mood and a patient's care never cancelled")
def _():
    lua, R = world()
    for who, move in movers(lua).items():
        for kind in ("Fish", "StoreItemInStockpile", "Dig"):
            R.DES.dig = 0
            n = len(R.removed)
            u = R.unit(kind)
            assert move(u) and u.pos.x != 1, (who, kind)
            assert u.job.current_job is None and len(R.removed) == n + 1, (who, kind)
            assert R.DES.dig == (1 if kind == "Dig" else 0), "the miner's tile is marked again"
        for kind in ("SmoothWall", "Rest", "Sleep", "Drink", "DrinkItem", "Eat", "Surgery", "DressWound", "DiagnosePatient",
                     "GiveWater", "RecoverWounded", "StrangeMoodFell"):
            n = len(R.removed)
            u = R.unit(kind)
            assert move(u) and u.pos.x != 1, (who, kind)
            assert u.job.current_job is not None and len(R.removed) == n, (who, kind)
        u = R.unit("PullLever", True)                    # a building's job: back in its queue for another
        n = len(R.removed)
        assert move(u) and u.job.current_job is None and len(R.removed) == n, who


@test("ai-health: a heavily infected hauler goes to bed, his haul cancelled; one at a drink or no bed in reach keeps his job")
def _():
    need_lua()
    import test_care as TC
    for walls, kind, sent in ((False, "StoreItemInStockpile", True), (False, "Drink", False), (True, "StoreItemInStockpile", False)):
        one = [{"id": 3, "infected": True, "load": 900, "x": 50, "busy": True}]
        env, units, made, _loc, removed = TC.health(one, beds=((1, 1, 1), (2, 1, 1), (3, 1, 1)) if walls else TC.BEDS4, walls=walls)
        env.dfhack.job.removeWorker = env.load("return function() return false end")()
        env.df.job_type[1] = kind
        j = units[1].job.current_job
        r = env.rest_infected(3, False, None, 3, 2)
        now = units[1].job.current_job
        assert (len(made) == 1 and len(removed) == 1 and now.job_type == 7) if sent else \
            (len(made) == 0 and len(removed) == 0 and now.id == j.id and now.job_type == 1), (walls, kind, dict(r))


@test("bed_rest asks the shared helper once a bed is found, and leaves him up while he holds a job")
def _():
    body = src("ai-health.lua")
    body = body[body.index("function bed_rest("):]
    bed, drop = body.index("if bed then"), body.index("pcall(U.drop_job, u, true)")
    assert bed < drop < body.index("trial_start") and "goto next_pick" in body[drop:drop + 120]


CACHE = r"""
local builder, plug, water, nobles = ...
local head = {}
FREED = 0
local function put(...)
  local prev = head
  head.next = nil
  for _, j in ipairs({...}) do prev.next = {item = j} prev = prev.next end
end
local function dead(j) setmetatable(j, {__index = function() error('a freed job read') end}) j.pos, j.job_type = nil, nil end
df.global = {cur_year = 1, cur_year_tick = 5, world = {jobs = {list = head}}}
dfhack.job.removeJob = function(j) head.next = nil; FREED = FREED + 1; dead(j) return true end
require = function() return {listpairs = function(l) local n = l.next return function() if n then local i = n.item n = n.next return 1, i end end end} end
assert(load(builder))()
reqscript = function() return {job_tiles = job_tiles} end
key = function(x, y, z) return x .. ',' .. y .. ',' .. z end
assert(load(plug))(); assert(load(water))(); assert(load(nobles))()
function R.go(what)
  put({job_type = JT.Dig, pos = {x = 5, y = 6, z = 7}})
  job_tiles(true)
  if what == 'plug' then unmark({x = 5, y = 6, z = 7})
  elseif what == 'water' then cancel_dig_jobs({{x = 5, y = 6, z = 7}})
  else dfhack.job.removeJob(head.next.item) return pcall(function() for _ in pairs(polish_jobs()) do end end), true end
  return next(job_tiles()) == nil, FREED
end
"""


@test("a job freed by removeJob is not handed out again by ai-builder's kept map (paused: the moment stays the same)")
def _():
    lua, R = world()
    b = src("ai-builder.lua")
    w = src("ai-waterworks.lua")
    n = src("ai-noble-demands.lua")
    lua.execute(CACHE, b[b.index("local JOB_TILES = "):b.index("\nend\n", b.index("function job_tiles(")) + 5],
                cut(src("ai-cavern-plug.lua"), "function unmark(p, dry_run)"),
                w[w.index("local DIG_JOBS = "):w.index("\nend\n", w.index("function cancel_dig_jobs(")) + 5],
                cut(n, "function polish_jobs()").join(["local POLISH_JOBS = {}\n", ""]))
    assert R.go("plug") == (True, 1)
    assert R.go("water") == (True, 2)
    assert "job_tiles(true)" in cut(n, "function polish_jobs()")
    assert R.go("nobles")[0] is True
    p, f = src("ai-builder-projects-progress.lua"), src("ai-builder-projects-finish.lua")
    for text, fn in ((p, "function projects_report()"), (p, "function redig_projects("), (f, "function furnish_project(")):
        body = cut(text, fn)
        assert body.index("pcall(job_tiles, true)") < body.index("dig_progress(p"), fn


if __name__ == "__main__":
    finish()
