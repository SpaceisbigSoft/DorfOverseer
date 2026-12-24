"""0.109 against the real definitions of DFHack 53.17-r1: dfhack.job.removeWorker answers false for every job
without a building (library/modules/Job.cpp, removeWorker: no BUILDING_HOLDER). The bench's Cyclops, 23 Dec: 4
outside, called_in 0 or 1. The fakes answered true for all.

    python tests/test_109_fields2.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

FAKE = r"""
local helpers, gate, arrivals = ...
R = {removed = {}, block = {flags = {designated = false}}, des = {dig = 0}, freed = false}
local env = setmetatable({PARTS = {}}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {job_type = {[1] = 'Fish', [2] = 'FellTree', [3] = 'DigChannel', [4] = 'SmoothWall', [5] = 'PlantSeeds', [6] = 'Rest'},
          tile_dig_designation = {No = 0, Default = 1, Channel = 3}}
local at
env.dfhack = {maps = {getTileFlags = function(p) at = p.x; return R.des, {} end, getTileBlock = function() return R.block end},
  units = {}, job = {
  removeWorker = function(j)                       -- as Job.cpp
    if j.special or not j.holder then return false end
    j.unit.job.current_job = nil
    return true
  end,
  removeJob = function(j)
    table.insert(R.removed, j.job_type)
    j.unit.job.current_job = nil
    j.pos = nil                                    -- (freed: nothing of it may be read after)
    R.des.dig = 0
    return true
  end}}
assert(load(helpers, 'ai-util-helpers', 't', env))()
function R.unit(kind, holder)
  local u = {id = 1, mood = -1, military = {squad_id = 7}, pos = {x = 1, y = 1, z = 1}, job = {}}
  u.job.current_job = {job_type = kind, holder = holder, unit = u, pos = {x = 5, y = 6, z = 7}}
  return u
end
R.drop = env.drop_job
-- ai-gate-call's send_home and ai-feat-arrivals' call_in over it
local genv = setmetatable({}, {__index = env})
genv.reqscript = function(n)
  if n == 'ai-util' then return env end
  if n == 'ai-gates' then return {GATES = {inside = {}}, key = function() return 1 end} end
  if n == 'ai-feat-gates' then return {SWITCH = {}} end
end
assert(load(gate, 'ai-gate-call', 't', genv))()
function R.send(u) env.dfhack.units.getCitizens = function() return {u} end; return genv.send_home({7}) end
local cut = arrivals:match('(local KEEP_JOBS = .-)\nlocal function sound')
env.U = env
R.call = assert(load(cut .. '\nreturn call_in', 'call_in', 't', env))()
return R
"""


def rig():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / n).read_text(encoding="utf-8") for n in ("ai-util-helpers.lua", "ai-gate-call.lua", "ai-feat-arrivals.lua")]
    return lua, lua.execute(FAKE, *src)


FISH, FELL, CHANNEL, SMOOTH, PLANT, REST = range(1, 7)


@test("a job with no building is cancelled whole, one of a building only let go; a tree's and a channel's mark is put back")
def _():
    _lua, R = rig()
    u = R.unit(PLANT, True)
    assert R.drop(u) is True and u.job.current_job is None and list(R.removed.values()) == []
    u = R.unit(FISH)
    assert R.drop(u) is True and u.job.current_job is None and list(R.removed.values()) == [FISH]
    assert R.block.flags.designated is False
    for kind, mark in ((FELL, 1), (CHANNEL, 3)):
        R.block.flags.designated = False
        assert R.drop(R.unit(kind)) is True and R.des.dig == mark and R.block.flags.designated is True
    u = R.unit(SMOOTH)
    assert R.drop(u) is False and u.job.current_job is not None, "its order would be lost"
    u.job.current_job = None
    assert R.drop(u) is False


@test("the soldier sent home and those outside when a danger comes let go of the fishing; a patient does not; the curfew's too")
def _():
    lua, R = rig()
    assert R.send(R.unit(FISH)) == 1 and R.send(R.unit(REST)) == 0
    out = lambda u: lua.table_from([lua.table_from({"u": u, "d": 9, "soldier": True, "recruit": True})])  # noqa: E731
    u = R.unit(FISH)
    assert R.call(out(u), 0, True) == 1 and u.job.current_job is None
    u = R.unit(FISH)
    civ = lua.table_from([lua.table_from({"u": u, "d": 9})])
    assert R.call(civ, 0, None) == 1 and u.job.current_job is None


if __name__ == "__main__":
    finish()
