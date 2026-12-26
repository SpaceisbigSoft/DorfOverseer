"""(0.113 nobles) No work for wagons that can't come (brain/planner_wagon_right.py, lua wagons_seen).
The block is fort F's of the night of 24 Dec: a tree at x92 y157, asked for three times, no baron there. (F's own depot outside
still stood, so there the felling goes on: the move waits for a clear way.)

    python tests/test_113_nobles_wagons.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, PLANNER_CONFIG, _deep_depot_watch, plan  # noqa: E402
from planner_wagon_right import note, right  # noqa: E402
from effects import nobles_wagons as E  # noqa: E402

TREE = {"x": 92, "y": 157, "elevation": 40, "what": "a tree", "fix": "fell", "text": "a tree at x92 y157 elevation 40"}


def fort(capital=False, holders=(), check="blocked", old=0, wagons=None, **kw):
    s = {"date": {"year": 252, "tick": 1200}, "dwarves": {"total": 60},
         "buildings": {"deep_depot": {"stage": "placed", "depot": "built", "x": 83, "y": 159, "elevation": 38,
                                      "wagon_access": False, "wagon_check": check, "wagon_block": TREE if check == "blocked" else None}},
         "inner_depot": {"step": "done", "waiting": True, "inside": True, "old": old},
         "noble_demands": {"nobles": [], "land_holders": list(holders), "capital": capital}}
    if wagons:
        s["trade"] = {"wagons": wagons}
    s.update(kw)
    return s


def look(s, memory=None, **cfg):
    notes, props = [], []
    _deep_depot_watch(s, notes, props, memory or Memory(), dict(PLANNER_CONFIG, **cfg))
    return notes, [p.action for p in props]


FELL = [{"type": "deep_depot"}]


@test("no baron: nothing is felled for wagons, and why is said; a baron or the monarch: as before")
def _():
    notes, props = look(fort())
    assert props == [] and len(notes) == 1 and "baron" in notes[0] and "x92 y157" in notes[0], (notes, props)
    assert "the AI takes it" in notes[0]
    assert "proposed" in look(fort(), mandates_on=False)[0][0]
    assert look(fort(capital=True))[1] == FELL == look(fort(holders=[{"name": "Bim", "title": "baron"}]))[1]
    assert "in their way" not in look(fort(check="clear"))[0][0]


@test("the whole plan passes the memory and the settings on")
def _():
    import test_1091_drafts as D

    def acts(f):
        s = D.at(124, [D.squad(200, 10)], total=99, adults=95)
        s["buildings"] = {**(s.get("buildings") or {}), **f["buildings"]}
        s.setdefault("projects", [])
        s.update({k: f[k] for k in ("inner_depot", "noble_demands")})
        return [p.action for p in plan(s, Memory())[0] if p.action.get("type") == "deep_depot"]
    assert acts(fort()) == [] and acts(fort(capital=True)) == FELL


@test("as before: switched off, titles not read, or the depot outside still waiting for a clear way")
def _():
    assert look(fort(), depot_wagon_right_on=False)[1] == FELL
    assert look(fort(noble_demands={}))[1] == FELL == look(fort(_errors={"noble_demands": "x"}))[1]
    assert look(fort(old=1))[1] == FELL
    notes, props = look(fort(old=1, check="clear"))                 # fort B, 25 Dec: the road is clear, and why none comes is said
    assert props == [] and len(notes) == 1 and "baron" in notes[0], notes


@test("a wagon seen, or turned back, outweighs the wiki for a year")
def _():
    for w in ({"here": 1}, {"here": 0, "bypassed": True}):
        m, s = Memory(), fort(wagons=w)
        note(s, m, PLANNER_CONFIG)
        assert right(s, m) is True and look(fort(), m)[1] == FELL
        assert right(fort(date={"year": 253, "tick": 1200}), m) is False
        assert right(fort(date={"year": 251, "tick": 1200}), m) is False      # a save gone back
    m = Memory()
    note(fort(wagons={"here": 0, "accessible": False}), m, PLANNER_CONFIG)
    assert right(fort(), m) is False


@test("the effect: the tile gone, or still there")
def _():
    a, clear = fort(capital=True), fort(capital=True, check="clear")
    assert E.cleared(a, clear, FELL[0], {}) is True and E.cleared(a, a, FELL[0], {}) is False
    assert E.cleared(clear, clear, FELL[0], {}) is None and E.cleared({}, {}, FELL[0], {}) is None
    assert E.titled(a) == 1 and E.titled(fort()) == 0 and E.titled({}) is None and E.wagons({}) is None
    assert E.wagons(fort(wagons={"here": 2})) == 2


LUA = r"""
local reports_src, depot_src = ...
local world = {status = {reports = {}}}
df = {global = {world = world}, announcement_type = {[1] = 'MERCHANT_WAGONS_BYPASSED', [2] = 'CARAVAN_ARRIVAL'},
      creature_raw = {find = function(r) return {creature_id = r} end}}
dfhack = {units = {isDead = function(u) return u.dead end}}
reqscript = function() return {} end
local D = setmetatable({}, {__index = _G})
assert(load(depot_src, 'depot', 't', D))()
D.now = function() return 252 * 403200 + 50000 end
-- 0-based, as DF's vectors
local function vec(...) local t, n = {}, select('#', ...); for i = 1, n do t[i - 1] = (select(i, ...)) end
    return setmetatable({}, {__len = function() return n end, __index = t}) end
local function u(race, dead, merchant) return {race = race, dead = dead, flags1 = {merchant = merchant ~= false}} end
world.status.reports = vec({type = 1, year = 251, time = 50000}, {type = 2, year = 252, time = 49000})
local a = D.wagons_seen({u('WAGON'), u('WAGON', true), u('WAGON', false, false), u('DWARF')}, {accessible = false})
world.status.reports = vec({type = 1, year = 252, time = 48000}, {type = 2, year = 252, time = 49000})
local b = D.wagons_seen({}, nil)
local R = setmetatable({}, {__index = _G})
assert(load(reports_src, 'reports', 't', R))()
return a.here, tostring(a.bypassed), tostring(a.accessible), b.here, tostring(b.bypassed),
    R.classify('MERCHANT_WAGONS_BYPASSED', 'Their wagons have bypassed your inaccessible site.')
"""


@test("(Lua) wagons counted, DF's word that they turned back read for a month, and it reaches the journal")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = lambda n: (ROOT / "lua" / n).read_text(encoding="utf-8")      # noqa: E731
    got = LuaRuntime(unpack_returned_tuples=True).execute(LUA, src("ai-reports.lua"), src("ai-feat-depot.lua"))
    assert got == (1, "nil", "false", 0, "true", "caravan"), got


if __name__ == "__main__":
    finish()
