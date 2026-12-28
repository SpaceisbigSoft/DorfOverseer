"""(0.118t) What Codex and Gemini found in the digging, and two waits the logs name.

The Deep mine of 27 Dec 2026 (scn-20261227163719-99de): the hospital of a man down since 13 Sandstone stood at 12 to 14 of
112 tiles for 21 days at priority 2, behind a dining level at 1; raised to 1 on 9 Timber, 92 tiles fell in 11 days. And
ai-dig-stale marked "do now" tiles of the levels, which it took for nobody's: 2,125 steps in all the logs, none refused as a
level's. The forge's level of 14 new forts was dug by one: the second digger went home about the day it was asked for.

    python tests/test_118t_dig.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, make_test, skip  # noqa: E402
import planner  # noqa: E402,F401
from features import f_dig_crew as F  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402

CFG = dict(PLANNER_CONFIG)
K = None
if have_lua():
    import test_k54_shop_levels as K  # noqa: E402
    import test_109_stairsite as ST  # noqa: E402
    LUA, B, W = K.LUA, K.B, K.W


def _reset():
    if K is not None:
        K._reset()


test = make_test(before=_reset)


def need():
    if K is None:
        skip("needs the lupa package (pip install lupa)")


# --- whose digging it is ----------------------------------------------------------------

@test("ai-dig-stale: the tiles of a level being dug, and of the stair down to it, are that level's; a finished level's are not")
def _():
    need()
    r = K.start(kind="workshops", shops=["Smelter"], style=K.STYLE_CORRIDOR)
    assert r.ok, dict(r)
    src = (ROOT / "lua" / "ai-dig-stale.lua").read_text(encoding="utf-8")
    E_ = LUA.eval("""function(src, B)
        local env = setmetatable({}, {__index = _G})
        env.reqscript = function(n)
            if n == 'ai-builder' then return B end
            if n == 'ai-util' then return {} end
            error(n)
        end
        assert(load(src, 'stale', 't', env))()
        return env end""")(src, B)
    owners, unread = E_.GAME.owners()
    p = K.project(1)
    marked = [k for k, t in W.tiles.items() if t.designated]
    assert not unread and marked and all(owners[k] == "project:1" for k in marked), (unread, len(marked), dict(owners))
    p.phase = "done"
    assert len(dict(E_.GAME.owners()[0])) == 0


# --- the hospital before the rest -------------------------------------------------------

def raised(kind="hospital", urgent=True, dug=12, rec=None, **kw):
    from planner_building_rooms import _dig_stall_rule
    m, ps = Memory(), []
    s = {"date": {"year": 250, "tick": 253_000}, "dwarves": {"total": 17}, "stocks": {"drink": 200, "prepared_meals": 100},
         "labor": {"adults": 15, "miners": 3, "picks": 3}, "dig_crew": {"size": 2, "n": 2}, **kw}
    p = {"id": 12, "kind": kind, "phase": "dig", "dig": {"dug": dug, "total": 112, "digging": 0, "queued": 5, "waiting": []}}
    if urgent:
        p["urgent"] = True
    m.dig_seen = {"12": dict({"dug": dug, "tick": 250 * 403200 + 253_000 - TICKS_PER_DAY}, **(rec or {}))}
    _dig_stall_rule(s, m, CFG, [p], ps, [])
    return [q.action["priority"] for q in ps if q.action["type"] == "prioritize_dig"]


@test("an urgent hospital (the wounded wait) is raised to 1 at once; a planned one, a temple, one beside a walled cell to 2")
def _():
    assert raised() == [1]
    assert raised(urgent=False) == [2] and raised(kind="temple") == [2]
    cells = {"werewatch": {"on": True, "digging": 9}, "threats": {"were": {"list": [{"id": 1}]}}}
    assert raised(**cells) == [2]


# --- two at the first forge's level -----------------------------------------------------

def fort(was, shops=None, furniture=("WoodFurnace", "Smelter", "MetalsmithsForge"), adults=7, meals=60, drink=130, phase="dig"):
    return {"projects": {"open": [{"id": 7, "kind": "workshops", "phase": phase, "furniture": {k: 1 for k in furniture},
                                   "dig": {"dug": 0, "total": 198}}]},
            "labor": {"adults": adults, "picks": 3, "dig": 285}, "dwarves": {"total": 7},
            "buildings": {"workshops": shops or {"Still": 1, "Kitchen": 1}}, "homes": {"rooms_wanted": 0},
            "stocks": {"drink": drink, "prepared_meals": meals}, "dig_crew": {"size": was, "n": was}}


@test("day 78: 7 hands, 285 tiles, the first forge's level being dug: two dig, not one")
def _():
    assert F.size(fort(2), CFG, 2) == 2 and F.size(fort(1), CFG, 1) == 2


@test("one, as before: a forge stands, no forge in the level, it is dug, shops unread, under 7 hands; meals short")
def _():
    for kw in ({"shops": {"Still": 1, "MetalsmithsForge": 1}}, {"shops": {"Still": 1, "MagmaForge": 1}}, {"furniture": ("Loom",)},
               {"phase": "furnish"}, {"adults": 6}):
        assert F.size(fort(1, **kw), CFG, 1) == 1, kw
    s = fort(1)
    s["_errors"] = {"buildings": "x"}
    assert F.size(s, CFG, 1) == 1
    assert F.size(fort(2, meals=1, drink=5), CFG, 2) in (0, 1)


# --- a workshops level grown, and joined in haste ---------------------------------------

def grown():
    assert K.start(kind="workshops", shops=["Millstone"], spare=0, style=K.STYLE_CORRIDOR).ok
    K.dig_all()
    K.set_phase(1, "done")
    p = K.project(1)
    was = (p.params.spare, p.free_left or 0, len(K.lua_list(p.ext_tiles)), dict(p.taken or {}))
    return was


def stands():
    p = K.project(1)
    return (p.params.spare, p.free_left or 0, len(K.lua_list(p.ext_tiles)), dict(p.taken or {}))


@test("an extension given up is taken off its level again: the next one begins at the dug rooms, not behind solid rock")
def _():
    need()
    was = grown()
    r = K.start(kind="workshops", shops=["Quern"], style=K.STYLE_CORRIDOR)
    assert r.ok and r.how == "extension" and stands() != was, dict(r)
    first = sorted(k for k, t in W.tiles.items() if t.designated)
    assert B.cancel_project(r.project_id).ok and stands() == was, (was, stands())
    r = K.start(kind="workshops", shops=["Quern"], style=K.STYLE_CORRIDOR)
    assert r.ok and r.how == "extension" and sorted(k for k, t in W.tiles.items() if t.designated) == first, dict(r)


@test("an extension given up under a later one stays on record: the later one's rooms were reckoned from it")
def _():
    need()
    grown()
    a = K.start(kind="workshops", shops=["Quern"], spare=0, style=K.STYLE_CORRIDOR)
    b = K.start(kind="workshops", shops=["Still"], spare=0, style=K.STYLE_CORRIDOR)
    assert a.how == b.how == "extension", (dict(a), dict(b))
    was = stands()
    assert B.cancel_project(a.project_id).ok and stands() == was


@test("an urgent shop put into a level still being dug: that level is dug as an urgent one; an ordinary shop changes nothing")
def _():
    need()
    assert K.start(kind="workshops", shops=["Smelter"], style=K.STYLE_CORRIDOR).ok
    assert K.start(kind="workshops", shops=["WoodFurnace"], style=K.STYLE_CORRIDOR).how == "free_room" and K.project(1).dig_pri is None
    r = K.start(kind="workshops", shops=["MetalsmithsForge"], urgent=True, style=K.STYLE_CORRIDOR)
    assert r.ok and r.how == "free_room" and K.project(1).dig_pri == 2, (dict(r), K.project(1).dig_pri)


# --- the first staircase ----------------------------------------------------------------

@test("the first staircase out of reach for a week is dropped too when DF has made a job of it and taken its mark off")
def _():
    need()
    ST.world("hills")
    LUA.globals().found_ticks = 1000
    keep, group = B.now_tick, B.walk_group
    LUA.execute("OLD_JOB = dfhack.job GONE = {} dfhack.job = {getWorker = function(j) return j.w end, removeJob = function(j) table.insert(GONE, j) return true end}")
    B.now_tick = LUA.eval("function() return found_ticks end")
    try:
        a = B.found_fort(False, False, ST.ask(3))
        LUA.eval("function(W, B, x, y, z) local g = B.walk_group "
                 "B.walk_group = function(px, py, pz) if math.abs(px - x) < 3 and math.abs(py - y) < 3 then return 9 end return g(px, py, pz) end "
                 "W.get(x, y, z).designated = false W.jobs[x .. ',' .. y .. ',' .. z] = {pos = {x = x, y = y, z = z}} end")(W, B, a.x, a.y, a.z)
        assert B.found_fort(False, False, ST.ask(3)).waiting, "not before the week is over"
        LUA.globals().found_ticks = 1000 + 8 * 1200
        b = B.found_fort(False, False, ST.ask(3))
        assert b.ok and (b.x, b.y) != (a.x, a.y) and len(LUA.globals().GONE) == 1, dict(b)
    finally:
        B.now_tick, B.walk_group = keep, group
        LUA.execute("dfhack.job = OLD_JOB W = nil")


if __name__ == "__main__":
    finish()
