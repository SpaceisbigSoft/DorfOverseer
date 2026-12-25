"""(0.109.5 trim) A warlike fort's trim finds the recruits who long to train once nobody else
is left, and says so when only veterans are (runs of 24 Dec 21:20-22:04: 69 soldiers for 55 and
64 for 51, "no soldier who could go back to work" up to 7 times in a row).

    python tests/test_1095_trim.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, plan  # noqa: E402
import test_1091_drafts as D  # noqa: E402

GOBLIN = D.GOBLIN


def fort_a(skilled, militarism=124, **kw):
    """Fort A, 1 Granite 258: 105 citizens, 69 soldiers in 8 squads."""
    s = D.at(militarism, [D.squad(200 + i, 10) for i in range(6)] + [D.squad(206, 9)], total=105, adults=101, **kw)
    if skilled is not None:
        s["military"]["skilled_ids"] = list(range(1000, 1000 + skilled))
    return s


def trims(s):
    from planner_squad_trim import note_slider
    m = Memory()
    note_slider(s, m)          # (the slider lowered from 150 to 124 lately, as in the runs)
    p, notes = plan(s, m)[:2]
    return D.by(p, "squad_trim"), [n for n in notes if "the fort wants" in n]


@test("fort A: 44 veterans of 69: two asked for, the recruits who long to train allowed; a peaceful fort as before")
def _():
    t, _n = trims(fort_a(44))
    assert t and t[0].action == {"type": "squad_trim", "count": 2, "veterans_stay": True, "longing_too": True}, t
    t, _n = trims(fort_a(44, militarism=0))
    assert t and t[0].action == {"type": "squad_trim", "count": 2}, t


@test("only veterans left: not asked, said plainly; one recruit left: one asked for; the list unread: asked as before")
def _():
    t, notes = trims(fort_a(69))
    assert not t and any("veterans or squad leaders" in n for n in notes), (t, notes)
    t, _n = trims(fort_a(68))
    assert t and t[0].action["count"] == 1 and "(1 of at most 4 this season)" in t[0].reason, t
    t, _n = trims(fort_a(None))
    assert t and t[0].action["count"] == 2, t


@test("review: the training squad's skilled are not taken off the fort's own soldiers")
def _():
    from planner_config import PLANNER_CONFIG
    from planner_squad_trim import green_left
    mil = {"soldiers": 50, "soldiers_all": 60, "skilled_ids": list(range(52))}      # 42 of them its own, 10 apart
    assert green_left(mil, PLANNER_CONFIG, 50) == 8
    assert green_left({"soldiers": 50, "skilled_ids": list(range(50))}, PLANNER_CONFIG, 50) == 0


@test("an enemy in reach: nobody goes home, longing or not")
def _():
    assert not trims(fort_a(44, threats=[GOBLIN]))[0]


@test("switch off: the action as in 0.109.4")
def _():
    D.PLANNER_CONFIG["trim_longing_on"] = False
    try:
        t, _n = trims(fort_a(69))
    finally:
        D.PLANNER_CONFIG["trim_longing_on"] = True
    assert t and t[0].action == {"type": "squad_trim", "count": 2, "veterans_stay": True}, t


def lua_trims():
    """Each case's answer: unit ids, or the refusal."""
    try:
        from lupa.lua53 import LuaRuntime
    except ImportError:
        return None
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua.execute(r"""
    local src = ...
    local env = setmetatable({}, {__index = _G})
    assert(load(src, 'ai-military', 't', env))()
    local function zl(...) local t = {}; for i, v in ipairs({...}) do t[i - 1] = v end
        return setmetatable(t, {__len = function(v) local n = 0
            while rawget(v, n) ~= nil do n = n + 1 end return n end}) end
    env.ipairs = function(t)
        if getmetatable(t) then return function(v, i) i = i + 1; if rawget(v, i) ~= nil then return i, v[i] end end, t, -1 end
        return ipairs(t)
    end
    local units = {}
    local function man(id, axe, stress, focus)
        units[id] = {id = id, stress = stress, axe = axe, status = {current_soul = {personality = {needs = focus and zl({id = 7, focus_level = focus}) or zl()},
            skills = axe > 0 and zl({id = 1, rating = axe}) or zl()}}}
        return {occupant = id}
    end
    -- squad 1: leader 10, 11 a veteran; 12-14 recruits who long to train (13 the least, 14 has some skill);
    -- squad 2: crossbows, 21 longs to train; squad 3 out on orders, 31 a content recruit
    local sq = {[1] = {id = 1, orders = zl(), positions = zl(man(10, 9, 5), man(11, 12, 0), man(12, 0, 5, -20000),
                       man(13, 0, 5, -2000), man(14, 3, 0, -1500))},
                [2] = {id = 2, orders = zl(), positions = zl(man(20, 0, 5), man(21, 0, 0, -20000))},
                [3] = {id = 3, orders = zl({}), positions = zl(man(30, 9, 5), man(31, 0, 5))}}
    env.df = {squad = {find = function(i) return sq[i] end}, unit = {find = function(i) return units[i] end},
        historical_figure = {find = function(i) return units[i] and {unit_id = i} end},
        job_skill = {[1] = 'AXE', AXE = 1}, need_type = {[7] = 'MartialTraining'},
        global = {plotinfo = {group_id = 1}}, historical_entity = {find = function() return {squads = zl(1, 2, 3)} end}}
    env.dfhack = {units = {isCitizen = function() return true end, isDead = function() return false end,
            getNominalSkill = function(u) return u.axe end,
            getStressCategory = function(u) return u.stress end, getReadableName = function(u) return 'd' .. u.id end},
        military = {removeFromSquad = function() return true end}}
    env.skilled_soldiers = function() return {10, 11, 30} end
    env.squad_is_ranged = function(s) return s.id == 2 end
    env.ai_uniforms = function() return {} end
    local function ask(n, veterans, longing)
        local r, out = env.trim(n, true, tostring, veterans, longing), {}
        for _, x in ipairs(r.removed or {}) do table.insert(out, tostring(x.unit_id)) end
        return r.ok and table.concat(out, ',') or r.error
    end
    local res = {all = ask(5, true, true), two = ask(2, true, true), before = ask(5, true, false)}
    units[31].status.current_soul.personality.needs = zl({id = 7, focus_level = -30000})
    sq[3].orders = zl()
    units[13].status.current_soul.personality.needs = zl()
    res.content_first = ask(1, true, true)
    env.skilled_soldiers = function() return {10, 11, 12, 13, 14, 30, 31} end
    res.veterans = ask(5, true, true)
    return res
    """, module_src("ai-military.lua"))


@test("Lua trim: the recruits who long to train, least skilled then least longing first; never a leader, a veteran, a crossbow squad, one on orders")
def _():
    r = lua_trims()
    if r is None:
        from harness import skip
        return skip("needs lupa")
    assert r["all"] == "13,12,14" and r["two"] == "13,12", (r["all"], r["two"])
    assert r["content_first"] == "13", r["content_first"]
    assert r["before"].startswith("no soldier who could go back to work (the rest: ") and "longing to train" in r["before"], r["before"]
    assert r["veterans"] == "no soldier who could go back to work (the rest: in a crossbow squad, veterans)", r["veterans"]


if __name__ == "__main__":
    raise SystemExit(finish())
