"""(R37 item 1b) Stuck dig jobs on a project are renewed, not "freed 0".

F (5 Dec): the urgent were_cells level (project 43) sat 47+ game days at 0 of
32 dug on "Dig, no worker" jobs. free_dig_jobs let go of workers only, so it
answered freed 0; the brain booked rec["freed"] anyway and never asked again;
the progress report counted the workerless jobs as `digging` ("taken").

- lua: free_dig_jobs takes away the jobs nobody holds and designates their
  tiles again (renew_dig_jobs, shared with prioritize_project), lets go of
  the held ones, and counts the two apart; a channel level is never renewed;
- lua: dig_progress counts only held jobs as `digging`, the rest `queued`;
  an unreadable worker (an older fake) counts as held, as before;
- brain: a free that freed and renewed nothing is not booked as freed: it is
  tried again only dig_raise_again_days on (free_tried), never every cycle,
  and the attempt ledger books it "done, nothing changed".

    python tests/test_r37_dig_jobs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import make_test, finish  # noqa: E402

import planner  # noqa: E402
from planner import Memory, record  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime  # noqa: F401
    import test_r32_wayin as R32  # noqa: E402  (its fake map; its own tests run only when it is run)
    LUA, B, W = R32.LUA, R32.B, R32.W
except ImportError:
    LUA = B = W = None

KEY = "ai-overseer/projects"

# a fake job list (df.global.world.jobs.list) and dfhack.job over it
FAKE_JOBS = r"""
local W = ...
JOBS = {}
local function relink()
  local head = {}
  local prev = head
  for _, j in ipairs(JOBS) do
    local l = {item = j}
    prev.next = l
    prev = l
  end
  df = {global = {world = {jobs = {list = head}}, cur_year = 1, cur_year_tick = 1}, job_type = {}}
end
function set_jobs(list) JOBS = list; relink() end
dfhack.job = {
  getWorker = function(j) return j.worker end,
  removeWorker = function(j, _) j.worker = nil; return true end,
  removeJob = function(j)
    for i, k in ipairs(JOBS) do
      if k == j then table.remove(JOBS, i); break end
    end
    local t = W.get(j.pos.x, j.pos.y, j.pos.z)
    if t then t.designated = false; t.dig_text = nil end     -- DF drops the designation with its job
    relink()
    return true
  end,
}
set_jobs({})
"""


def lua_setup():
    LUA.execute(FAKE_JOBS, W)
    return LUA.globals()


def job(x, y, z, worker=None):
    t = {"pos": LUA.table_from({"x": x, "y": y, "z": z})}
    if worker:
        t["worker"] = LUA.table_from({"id": worker})
    return LUA.table_from(t)


def level(pid=1, pri="", dig_done=None, dig_pri=None):
    """A 3-tile bedrooms level at z 20, x 50-52 y 50 (rock), being dug."""
    p = {"id": pid, "kind": "bedrooms", "phase": "dig", "z": 20, "anchor": LUA.table_from({"x": 50, "y": 50}),
         "cells": LUA.table_from({"dig": LUA.table_from({1: LUA.table_from({"x": 0, "y": 0, "text": "d(3x1)"})})}),
         "params": LUA.table_from({"pri": pri})}
    if dig_done:
        p["dig_done"] = dig_done
    if dig_pri:
        p["dig_pri"] = dig_pri
    p = LUA.table_from(p)
    W.persist[KEY] = LUA.table_from({"next_id": pid + 1, "list": LUA.table_from({1: p})})
    for x in (50, 51, 52):
        W.set(x, 50, 20, LUA.table_from({"designated": True, "dig_text": "d" + str(pri)}))
    return p


def reset():
    if W is not None:
        W.reset()
        lua_setup()


test = make_test(before=reset)


def need():
    if LUA is None:
        raise AssertionError("lupa is not installed")


@test("lua free_dig_jobs: a held job's worker let go, a job nobody holds taken away and its tile designated "
      "again; counted apart")
def _():
    need()
    g = lua_setup()
    level(pri="", dig_pri=2)
    held, free = job(50, 50, 20, worker=11), job(51, 50, 20)
    other = job(70, 50, 20)                        # another level's job: left alone
    g.set_jobs(LUA.table_from({1: held, 2: free, 3: other}))
    r = B.free_dig_jobs(1)
    assert r.ok and r.freed == 1 and r.renewed == 1, dict(r)
    assert held.worker is None
    left = sorted(g.JOBS[i].pos.x for i in range(1, len(g.JOBS) + 1))
    assert left == [50, 70], left                  # the free one (x51) taken away
    t = W.get(51, 50, 20)
    assert t.designated and t.dig_text == "d2", dict(t)     # at the level's raised priority


@test("lua free_dig_jobs: only jobs nobody holds (F's were_cells) -> renewed, not 'freed 0'; the level's own "
      "priority when never raised")
def _():
    need()
    g = lua_setup()
    level(pri="")
    g.set_jobs(LUA.table_from({1: job(50, 50, 20), 2: job(52, 50, 20)}))
    r = B.free_dig_jobs(1)
    assert r.ok and r.freed == 0 and r.renewed == 2, dict(r)
    assert len(g.JOBS) == 0
    assert W.get(50, 50, 20).dig_text == "d" and W.get(52, 50, 20).designated


@test("(0.109) lua free_dig_jobs: a dig has no building, DFHack's removeWorker answers false: cancelled whole and marked "
      "again; one the game keeps is not counted")
def _():
    need()
    g = lua_setup()
    level(pri="", dig_pri=2)
    LUA.execute("""dfhack.job.removeWorker = function() return false end
        xyz2pos = xyz2pos or function(x, y, z) return {x = x, y = y, z = z} end
        df.job_type[7], df.tile_dig_designation = 'Dig', {No = 0, Default = 1}
        DES = {dig = 0}; BLK = {flags = {}}
        KEPT = dfhack.maps
        dfhack.maps = setmetatable({getTileFlags = function() return DES end, getTileBlock = function() return BLK end},
                                   {__index = KEPT})""")
    held = job(50, 50, 20, worker=11)
    held.id, held.job_type = 5, 7
    held.worker.job = LUA.table_from({"current_job": held})
    types = g.df
    g.set_jobs(LUA.table_from({1: held}))
    g.df.job_type, g.df.tile_dig_designation = types.job_type, types.tile_dig_designation
    LUA.execute("""local rm = dfhack.job.removeJob
        dfhack.job.removeJob = function(j) local d = df; rm(j); df.job_type, df.tile_dig_designation = d.job_type, d.tile_dig_designation
            return true end""")
    try:
        r = B.free_dig_jobs(1)
        assert r.ok and r.freed == 1 and len(g.JOBS) == 0, dict(r)
        assert g.DES.dig == 1 and g.BLK.flags.designated is True
        g.set_jobs(LUA.table_from({1: job(50, 50, 20, worker=12)}))       # (its worker reads as at no job)
        assert B.free_dig_jobs(1).freed == 0
    finally:
        LUA.execute("dfhack.maps = KEPT")


@test("(0.109) lua renew_dig_at: the kept job map is walked anew once a job is removed (freed by the game), and only then")
def _():
    need()
    g = lua_setup()
    level(pri="")
    kept, asked = B.job_tiles, []
    B.job_tiles = lambda fresh=None: (asked.append(fresh), kept())[1]
    try:
        g.set_jobs(LUA.table_from({1: job(50, 50, 20)}))
        assert B.renew_dig_at(LUA.table_from({"70,70,20": "d"}), 1) == 0 and True not in asked, asked
        assert B.renew_dig_at(LUA.table_from({"50,50,20": "d"}), 1) == 1 and asked.count(True) == 1, asked
    finally:
        B.job_tiles = kept


@test("lua free_dig_jobs: a channel level (dig_done open) is never renewed; nothing on it -> 0 and 0")
def _():
    need()
    g = lua_setup()
    level(dig_done="open")
    g.set_jobs(LUA.table_from({1: job(50, 50, 20)}))
    r = B.free_dig_jobs(1)
    assert r.ok and r.freed == 0 and r.renewed == 0 and len(g.JOBS) == 1, dict(r)


@test("lua free_dig_jobs: a worker that can't be read leaves the job alone (fails open)")
def _():
    need()
    g = lua_setup()
    level()
    LUA.execute("dfhack.job.getWorker = function(j) error('no such field') end")
    g.set_jobs(LUA.table_from({1: job(50, 50, 20)}))
    r = B.free_dig_jobs(1)
    assert r.ok and r.freed == 0 and r.renewed == 0 and len(g.JOBS) == 1, dict(r)


@test("lua dig_progress: a held job counts as digging, one nobody holds as queued; its waiting line says "
      "'no worker'")
def _():
    need()
    lua_setup()
    p = level()
    held, free = job(50, 50, 20, worker=11), job(51, 50, 20)
    W.jobs = LUA.table_from({"50,50,20": held, "51,50,20": free})
    d = B.dig_progress(p)
    assert d.digging == 1 and d.queued == 1 and d.total == 3 and d.dug == 0, dict(d)
    lines = [d.waiting[i] for i in range(1, len(d.waiting) + 1)]
    assert len(lines) == 2 and sum("no worker" in str(x) for x in lines) == 1, lines


@test("lua dig_progress: no job held -> digging 0; an older fake (no dfhack.job) counts every job as digging, "
      "no queued")
def _():
    need()
    lua_setup()
    p = level()
    W.jobs = LUA.table_from({"50,50,20": job(50, 50, 20)})
    d = B.dig_progress(p)
    assert d.digging == 0 and d.queued == 1, dict(d)
    LUA.execute("dfhack.job = nil")
    d = B.dig_progress(p)
    assert d.digging == 1 and d.queued is None, dict(d)
    W.jobs = LUA.table_from({"50,50,20": True})                 # the oldest fakes: a bare true
    d = B.dig_progress(p)
    assert d.digging == 1 and d.queued is None, dict(d)


# --- the brain -----------------------------------------------------------------------------

CFG = PLANNER_CONFIG
RULE = planner._dig_stall_rule


def stalled(m, dig, day):
    proj = {"id": 43, "kind": "were_cells", "phase": "dig", "dig": dig}
    if "43" not in m.dig_seen:
        RULE({"date": {"year": 250, "tick": 0}}, m, CFG, [proj], [], [])
    s = {"date": {"year": 250, "tick": day * TICKS_PER_DAY}}
    got = []
    RULE(s, m, CFG, [proj], got, [])
    return s, [p for p in got if p.rule == "dig_jobs"]


@test("brain: jobs nobody holds (queued, digging 0) still ask free_dig_jobs, said as waiting for a miner")
def _():
    m = Memory()
    _, got = stalled(m, {"dug": 0, "total": 32, "digging": 0, "queued": 3,
                         "waiting": ["x109 y136 z166: Dig, no worker (priority 2)"]}, CFG["dig_stall_days"] + 1)
    assert len(got) == 1 and got[0].action == {"type": "free_dig_jobs", "project_id": 43}, got
    assert "3 wait for a miner" in got[0].reason and "taken" not in got[0].reason, got[0].reason


@test("brain: freed 0 renewed 0 is not booked as freed: free_tried, asked again only dig_raise_again_days on, "
      "never every cycle")
def _():
    m = Memory()
    day = CFG["dig_stall_days"] + 1
    dig = {"dug": 0, "total": 32, "digging": 0, "queued": 1}
    s, got = stalled(m, dig, day)
    assert got
    record([(got[0], {"ok": True, "freed": 0, "renewed": 0})], s, m)
    rec = m.dig_seen["43"]
    assert "freed" not in rec and rec.get("free_tried") == planner.abs_tick(s), rec
    for d in (day, day + 1, day + CFG["dig_raise_again_days"] - 1):     # the hold: not every cycle
        assert stalled(m, dig, d)[1] == [], d
    s2, again = stalled(m, dig, day + CFG["dig_raise_again_days"])
    assert len(again) == 1, "tried again after the hold"
    # the attempt ledger counted it "done, nothing changed"
    book = m.repeat_book.get("attempts") or {}
    assert any(isinstance(v, dict) and v.get("type") == "free_dig_jobs" and v.get("o") == "none"
               for v in book.values()), book
    # something renewed: booked as freed, not asked again while nothing is dug
    record([(again[0], {"ok": True, "freed": 0, "renewed": 1})], s2, m)
    assert m.dig_seen["43"].get("freed")
    assert stalled(m, dig, day + 3 * CFG["dig_raise_again_days"])[1] == []


@test("brain: an older bridge's answer {freed: 2} is still booked as freed; an answer without counts is not")
def _():
    m = Memory()
    s, got = stalled(m, {"dug": 5, "total": 32, "digging": 2}, CFG["dig_stall_days"] + 1)
    record([(got[0], {"ok": True})], s, m)
    assert "freed" not in m.dig_seen["43"] and m.dig_seen["43"].get("free_tried")
    record([(got[0], {"ok": True, "freed": 2})], s, m)
    assert m.dig_seen["43"].get("freed")


if __name__ == "__main__":
    finish()
