"""(inbox2) The suggestion inbox's alarm, siege workshop and cavern way entries.

  * the alarm: an enemy still in reach that comes near and goes again no longer has it
    down and up every ten game days (threat_alert's civ_alert, 789);
  * the siege workshop: "no free 5x5" and "still looking" in turns are held, and a
    room is dug for it (siege_shop, 365 and 116);
  * the cavern way: a tile a miner is at is not marked again at each report
    (cavern_way_build, 1060).

    python3 tests/test_inbox2_military.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import alarm_replay as AR  # noqa: E402
from harness import finish, have_lua, skip, test  # noqa: E402

import planner  # noqa: E402
import planner_siege as PS  # noqa: E402
import planner_siege_search as SS  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan, record  # noqa: E402
from planner_core import TICKS_PER_DAY, abs_tick  # noqa: E402
from planner_core_outcomes import _record_any_outcome  # noqa: E402

CFG = dict(PLANNER_CONFIG)


# --- the alarm ---------------------------------------------------------------------------

def alarms(dist, n, days=60, cfg=None, dry=False):
    """[(day, up)]: n goblins in reach, dist(day) tiles from a dwarf; a cycle a game day of 12 s."""
    cfg = cfg or CFG
    m, up, flips = Memory(), False, []
    for d in range(days):
        s = copy.deepcopy(AR.BASE)
        s["date"], s["wall_time"] = {"year": 260, "tick": 100_000 + d * 1200}, 1e6 + d * 12.0
        s["civ_alert"], s["civ_alert_ready"], s["civ_alert_shelter"] = up, True, "ai"
        s["perf"] = {"fps": 100}
        s["others_on_map"] = {"threats": [
            {"id": 9000 + i, "name": "Goblin", "invader": True, "can_reach_dwarves": True,
             "distance_to_nearest_dwarf": dist(d), "levels_from_nearest_dwarf": 0} for i in range(n)]}
        s["alarm_foes"] = {"n": n, "watch": {str(9000 + i): "here" for i in range(n)}, "lurk": 0}
        if dry:
            m.shelter_supply = {"tick": abs_tick(s), "tiles": 500, "no_water": "the shelter holds no drink and no well"}
        planner.note_cycle(s, m, cfg)
        for p in plan(s, m, cfg)[0]:
            if p.action.get("type") == "civ_alert":
                record([(p, {"ok": True, "on": p.action["on"]})], s, m)
                up = p.action["on"]
                flips.append((d, up))
    return flips


def in_and_out(d):
    return 22 if d // 2 % 2 == 0 else 45


@test("five goblins, two days near and two away: the alarm stays up till a month after it went up; switched off: "
      "down and up every ten days, as before")
def _():
    got = alarms(in_and_out, 5, days=45)
    assert got[0] == (0, True) and [f for f in got if f[0] < 28] == [(0, True)] and len(got) <= 3, got
    assert len(alarms(in_and_out, 5, days=45, cfg=dict(CFG, alarm_near_quiet_on=False))) >= 5


@test("gone far for good: it comes down once none was near for alarm_near_quiet_ticks; five far ones: "
      "after three days (0.109.1; switched off: ten)")
def _():
    got = alarms(lambda d: 22 if d < 9 else 60, 5, days=30)
    assert got == [(0, True), (8 + CFG["alarm_near_quiet_ticks"] // TICKS_PER_DAY, False)], got
    assert alarms(lambda d: 60, 5, days=20) == [(0, True), (3, False)]
    assert alarms(lambda d: 60, 5, days=20, cfg=dict(CFG, alarm_far_on=False)) == [(0, True), (10, False)]


@test("the shelter dry: no longer than before")
def _():
    assert alarms(lambda d: 22 if d < 9 else 60, 5, days=14, dry=True) == [(0, True), (10, False)]


# --- the siege workshop ------------------------------------------------------------------

LOOKING = {"ok": False, "rejected": True, "searching": True,
           "error": "still looking for a free 5x5 room for a siege workshop (the search goes on next time)"}
NONE = {"ok": False, "rejected": True, "error": "no free 5x5 of roofed floor in the fort for a siege workshop (none "
                                                "by the gate, no empty room or hall elsewhere)"}
ASK = {"type": "place_siege_shop", "entrance_id": 1}


def fort(**kw):
    s = {"date": {"year": 260, "tick": 50_000}, "dwarves": {"total": 90},
         "settings": {"traits": {"fortification": 120}}, "buildings": {"workshops": {}}, "projects": {"open": []}, "others_on_map": {"threats": []},
         "siege": {"shops": 0, "ai_engines": 9, "planned": 0, "built": 0,
                   "entrances": [{"id": 1, "x": 5, "y": 5, "sealed": True, "kind": "surface"}]}}
    s.update(kw)
    return s


def asks(s, m, cfg=None):
    props, notes = [], []
    PS._engine_rule(s, m, cfg or CFG, props, notes)
    return [p.action for p in props if p.rule == "siege_shop"], notes


@test("5 Dec's turns (still looking, no such room, still looking...): the no holds it for NONE_DAYS, doubling")
def _():
    m, s = Memory(), fort()
    now = abs_tick(s)
    assert asks(s, m)[0] == [ASK]
    _record_any_outcome(ASK, LOOKING, s, m, now)
    assert asks(s, m)[0] == [ASK]
    _record_any_outcome(ASK, NONE, s, m, now)
    assert SS.siege_search_held(m, now) == SS.NONE_DAYS
    later = now + SS.NONE_DAYS * TICKS_PER_DAY
    assert SS.siege_search_held(m, later) is None
    for i in range(3):                              # the next search: a few calls, never a new wait of its own
        _record_any_outcome(ASK, LOOKING, s, m, later)
        assert SS.siege_search_held(m, later) is None
    _record_any_outcome(ASK, NONE, s, m, later)
    assert SS.siege_search_held(m, later) == 2 * SS.NONE_DAYS
    _record_any_outcome(ASK, {"ok": True}, s, m, later)
    assert SS.siege_search_held(m, later) is None


@test("no such room: one is dug for it on a workshops level; not while one is under way, nor when switched off, nor "
      "while the search goes on")
def _():
    m, s = Memory(), fort()
    room = {"type": "start_project", "kind": "workshops", "shops": ["Siege"]}
    for _i in range(3):
        _record_any_outcome(ASK, LOOKING, s, m, abs_tick(s))
    assert asks(s, m)[0] == []
    m = Memory()
    _record_any_outcome(ASK, NONE, s, m, abs_tick(s))
    assert asks(s, m)[0] == [room]
    assert asks(s, m, dict(CFG, siege_shop_room_on=False))[0] == []
    busy = fort(projects={"open": [{"kind": "workshops", "summary": {"workshops": ["Siege"]}}]})
    assert asks(busy, m)[0] == []


@test("the bridge: a siege workshop on a workshops level, alone in the middle of its 5x5 room, put in a free room of a "
      "standing level only when the whole room is empty")
def _():
    if not have_lua():
        skip("needs lupa")
    import test_k54_shop_levels as K
    K.TB._reset(False)
    r1 = K.start(kind="workshops", shops=["Masons"], spare=2, style=K.STYLE_CORRIDOR)
    assert r1.ok, dict(r1)
    K.dig_all()
    K.set_phase(1, "done")
    r2 = K.start(kind="workshops", shops=["Siege"], spare=0, style=K.STYLE_CORRIDOR)
    assert r2.ok and r2.joined == 1 and r2.how == "free_room", dict(r2)
    (x, y, text), = K.builds(K.project(2))
    assert text == "ws"
    a, z = K.project(1).anchor, K.project(1).z
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            assert K.B.tile_info(a.x + x + dx, a.y + y + dy, z).shape == "FLOOR", (dx, dy)
    # by itself: a new level, the shop in the middle of a 5x5 room; the same with a ruler's work halls
    for style in ({}, {"rooms": "court"}):
        L = K.B.layouts.make("workshops", K.tbl({"shops": ["Siege", "Masons"], "style": style}))
        c = next(c for c in K.lua_list(L.build) if c.text == "ws")
        assert all(L.tiles[c.x + dx] and L.tiles[c.x + dx][c.y + dy] for dx in range(-2, 3) for dy in range(-2, 3))
    assert K.B.layouts.WORKSHOPS.Siege is None


# --- the cavern way's dig ----------------------------------------------------------------

JOBS = r"""
local src = ...
local E = {now = 5000, clock = 0, worker = {}}
local head = {}
df = {job_type = {Dig = 3, CarveUpDownStaircase = 5, Haul = 9}, global = {world = {jobs = {list = head}}}}
dfhack = {job = {getWorker = function(j) return E.worker[j.id] end}}
os = {clock = function() return E.clock end}
function reqscript(n) return {abs_tick = function() return E.now end, site_get = function(_, d) return d end} end
function E.job(id, t, x, y, z) head.next = {item = {id = id, job_type = t, pos = {x = x, y = y, z = z}}, next = head.next} end
E.M = setmetatable({}, {__index = _G})
assert(load(src, 'ai-cavern-dig', 't', E.M))()
function E.read(x) E.clock = E.clock + 1; return E.M.jobbed({shape = 'WALL'}, x, 1, 1).designated end
return E
"""


@test("a tile a miner is at counts as marked (5 Dec: marked again at every report), three days at most; not one whose "
      "job nobody has, nor another kind of job; the way reads its tiles so")
def _():
    if not have_lua():
        skip("needs lupa")
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    E = L.execute(JOBS, (ROOT / "lua/ai-cavern-dig.lua").read_text(encoding="utf-8"))
    E.job(1, 5, 10, 1, 1)
    E.job(2, 3, 11, 1, 1)
    E.job(3, 9, 12, 1, 1)
    E.worker[1] = E.worker[3] = True
    assert E.read(10) is True and not E.read(11) and not E.read(12) and not E.read(13)
    E.now = 5000 + 3 * 1200
    assert not E.read(10)
    way = ((ROOT / "lua/ai-cavern-way.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua/ai-cavern-way-build.lua").read_text(encoding="utf-8"))
    body = way[way.index("local function read(x, y, z)"):way.index("local function forbid(")]
    assert "reqscript('ai-cavern-dig').jobbed(t, x, y, z)" in body


if __name__ == "__main__":
    finish()
