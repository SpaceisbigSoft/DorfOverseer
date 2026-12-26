"""(0.118) The few soldiers one fight broke, or whom the squad's life wears down, go home early (brain/planner_minds_worn.py).
Numbers of the seventh and eighth games.

    python3 tests/test_118_care_worn.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, skip, test  # noqa: E402

import planner_minds_worn as W  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_comfort import danger_release  # noqa: E402
from features import f_health as FH  # noqa: E402

CFG = {**PLANNER_CONFIG, **FH.CONFIG}
NEEDS = [{"t": "NeedsUnfulfilled", "n": 4, "v": 0}]


def state(day, up, alarm=False, soldiers=51, stressed=(), **kw):
    return {"date": {"year": 0, "tick": 0}, "minds_moves": {"day": day, "up": up}, "civ_alert": alarm, "military": {"soldiers": soldiers},
            "needs": {"stressed": list(stressed)}, "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
            "settings": {"fill_squads": True}, "dwarves": {"in_squads": soldiers}, **kw}


def row(uid, stress, moved, bad=NEEDS, who="soldier", **kw):
    return {"id": uid, "who": who, "stress": stress, "moved": moved, "bad": bad, **kw}


def at(s, day):
    from planner_core import TICKS_PER_DAY, abs_tick
    s["date"] = {"year": day // 336, "tick": day % 336 * TICKS_PER_DAY}
    assert abs_tick(s) == day * TICKS_PER_DAY
    return s


@test("game 8, 8 Galena: four rose by 17 to 57,000 in one alarm; the three it left unhappy go home, the heaviest first, one a day, once it is quiet")
def _():
    m = Memory()
    up = [row(1, 39031, 56720), row(2, 24060, 41590), row(3, 17400, 34760), row(4, -308, 17440)]
    s = at(state(1000, up, alarm=True), 1000)
    W.note(s, m, CFG)
    out: list = []
    danger_release(s, m, CFG, out)
    assert not out                                        # (the alarm is still up)
    gone = []
    for day in range(1001, 1006):
        s = at(state(1000, up), day)
        out = []
        danger_release(s, m, CFG, out)
        for p in out:
            assert p.action["type"] == "stress_release" and p.action["worn"] == "fight" and "None" not in p.reason, p
            gone.append(p.action["unit_id"])
            W.record(p.action, m, day * 1200)
    assert gone == [1, 2, 3]


@test("game 7: needs alone, week after week: home once his content is used up; two weeks, a memory, a worker, an alarm's weeks: not")
def _():
    m = Memory()
    for k, stress in enumerate((-9903, -5973, -1973, 2097, 9387)):
        s = at(state(1000 + 7 * k, [row(5, stress, 4000), row(6, 5000, 4000, bad=NEEDS + [{"t": "WitnessDeath", "n": 1, "v": 0}]),
                                    row(7, 5000, 4000, who="worker"), *([row(8, 5000, 4000)] if k > 2 else [])]), 1000 + 7 * k)
        W.note(s, m, CFG)
        got = [(x["id"], x["worn"]) for x in W.soldiers(s, m, CFG, (1000 + 7 * k) * 1200)]
        assert got == ([(5, "needs")] if k >= 3 else []), (k, got)
    m = Memory()
    for k in range(5):
        s = at(state(1000 + 7 * k, [row(5, 5000, 4000)], alarm=True), 1000 + 7 * k)
        W.note(s, m, CFG)
    assert not W.soldiers(s, m, CFG, 1028 * 1200)
    sums = [{"t": "NeedsUnfulfilled", "v": 900}, {"t": "WitnessDeath", "v": 5000}]
    assert not W._by_needs(row(5, 1, 1, sums=sums)) and W._by_needs(row(5, 1, 1, sums=sums[:1]))


@test("never a leader, one no longer in a squad, below the guard, a tenth of them in four weeks; the switch; an older save")
def _():
    def after(stressed=(), cfg=CFG, soldiers=51, sent=0):
        m = Memory()
        s = at(state(1000, [row(1, 39031, 30000)], stressed=stressed, soldiers=soldiers), 1000)
        W.note(s, m, cfg)
        if sent:
            m.ext["health"]["worn"]["sent"] = [1000 * 1200 - k for k in range(sent)]
        out: list = []
        danger_release(s, m, cfg, out)
        return [p.action["unit_id"] for p in out]
    who = {"id": 1, "name": "Aban", "stress": "very_unhappy", "stress_now": 39031}
    assert after([{**who, "squad": True}]) == [1]
    assert not after([{**who, "squad": True, "leader": True}]) and not after([who]) and not after(soldiers=3)
    assert after(sent=4) == [1] and not after(sent=5) and not after(cfg={**CFG, "health_worn_on": False})
    m = Memory()
    W.note(at(state(1000, [row(1, 39031, 30000)]), 1000), m, CFG)
    W.note(at(state(900, []), 900), m, CFG)
    assert m.ext["health"]["worn"] == {"day": 900, "f": {}, "n": {}}


@test("lua: the game takes 'worn' only from one who is unhappy since a fight, or no longer content; a leader stays")
def _():
    if not have_lua():
        skip("no lua here")
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    F = lua.execute("""local src = ...
        local env = setmetatable({}, {__index = _G})
        U = {id = 5, cat = 2, military = {squad_id = 1, squad_position = 3}, status = {current_soul = {personality = {longterm_stress = 0}}}}
        env.df = {unit = {find = function() return U end}, squad = {find = function() return {id = 1, orders = {}} end}, global = {plotinfo = {alerts = {civ_alert_idx = 0}}}}
        env.dfhack = {military = {removeFromSquad = function() GONE = (GONE or 0) + 1 return true end}, df2utf = tostring,
            units = {isCitizen = function() return true end, isAdult = function() return true end, isSane = function() return true end,
                     getStressCategory = function(u) return u.cat end, getReadableName = function() return 'Aban' end,
                     getCitizens = function() return {U, U, U, U} end}}
        env.reqscript = function() return {get_others_on_map = function() return {threats_that_can_reach_dwarves = 0} end} end
        assert(load(src, 'ai-feat-homes', 't', env))()
        return env""", (ROOT / "lua" / "ai-feat-homes.lua").read_text(encoding="utf-8"))
    ask = lambda **a: F.stress_release(lua.table_from({"unit_id": 5, **a}))
    u = lua.eval("U")
    assert not ask().ok and ask(worn="fight").ok
    u.cat = 3
    assert not ask(worn="fight").ok and ask(worn="needs").ok
    u.cat = 4
    assert not ask(worn="needs").ok
    u.cat, u.military.squad_position = 2, 0
    assert not ask(worn="fight").ok


if __name__ == "__main__":
    finish()
