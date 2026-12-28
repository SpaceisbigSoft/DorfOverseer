"""(0.118 halls, 6.3) The finishing crew keeps its work, and the hall in hand goes before every other mark (lua/ai-feat-showhalls.lua).

Game 7, fort B: the tavern stood at 67 of 82 smooth tiles from day 173 to 238 and at no engraving for three weeks, two dwarves
"kept to it"; the mayor's dining room beside it went from 281 to 451 meanwhile.

    python tests/test_118_halls_crew.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from features import f_showhalls as F  # noqa: E402
from test_110_halls_show import DAY, mem, rules, state, world  # noqa: E402


def crew_world(jobs="{}"):
    """Two engravers whose two labours come from lists that stand on "everybody does this"; the hall's jobs as given."""
    lua, g = world()
    g.asked = lua.eval("{}")
    lua.execute("""local g, jobs = ...
        g.H.GAME.hall_jobs = function(at) g.at = at local o = {} for _, j in ipairs(jobs) do
            table.insert(o, {id = j.id, job = j, smooth = j.smooth, worked = j.worked, by = j.by, held = j.held}) end return o end
        g.H.GAME.first = function(l) local ids = {} for _, j in ipairs(l) do table.insert(ids, j.id) end g.last = table.concat(ids, ' ')
            g.calls = (g.calls or 0) + 1 end
        g.H.GAME.reach = function(u, j) return not j.far end
        -- DF's reckoning: one marked "only assigned work" gets nothing from the lists for everybody
        g.E.dfhack.units.setAutomaticProfessions = function(u) for l, on in pairs(u.details) do
            u.status.labors[l] = on and not u.flags4.only_do_assigned_jobs end end""", g, lua.eval(jobs))
    for i in (1, 2):
        g.W.unit(i, lua.eval("{'STONECUTTER', 'ENGRAVER', 'HAUL_STONE'}"), lua.eval("{skill = %d}" % (9 - i)))
    return lua, g


def begin(lua, g, first=True):
    assert g.H.hall_work(lua.eval("{zone_id = 933, step = 'smooth'}")).ok
    r = g.H.hall_crew(lua.eval("{want = 2, days = 7, first = %s}" % str(first).lower()))
    assert r.ok and r.crew == 2


@test("a reckoning of DF's takes the crew's two labours (lists for everybody): given back at the next look, and counted")
def _():
    lua, g = crew_world()
    begin(lua, g)
    one = g.W.units[1]
    assert g.W.on(one) == "ENGRAVER STONECUTTER"
    g.E.dfhack.units.setAutomaticProfessions(one)
    assert g.W.on(one) == "", "no work at all: the fault"
    g.H.settle()
    assert g.W.on(one) == "ENGRAVER STONECUTTER" and one.flags4.only_do_assigned_jobs
    assert g.H.section().rebound == 1
    g.H.settle()
    assert g.H.section().rebound == 1, "in order: nothing done"


@test("the hall's next tiles first, one a dwarf, the rough before the smooth; none beside those they are at; the crew gone: none")
def _():
    lua, g = crew_world("{{id = 9}, {id = 5, smooth = true}, {id = 3, held = true, smooth = true}, {id = 7, smooth = true}, {id = 8, smooth = true}}")
    begin(lua, g)
    assert g.at == 933 and g.last == "5 7", g.last
    lua, g = crew_world("{{id = 5, smooth = true, worked = true, by = 1}, {id = 7, smooth = true}, {id = 8, smooth = true}}")
    begin(lua, g)
    assert g.last == "7", g.last
    g.H.hall_crew(lua.eval("{want = 0}"))
    assert g.last == ""
    n = g.calls
    g.H.settle()
    assert g.calls == n, "nothing left to take off: not asked over and over"
    lua, g = crew_world("{{id = 5, smooth = true}}")
    begin(lua, g, first=False)
    assert not g.calls, "the switch off"


@test("a tile nobody comes to for two days goes to the end: it holds no other up")
def _():
    lua, g = crew_world("{{id = 1, smooth = true}, {id = 2, smooth = true}, {id = 3}, {id = 4}, {id = 5}}")
    begin(lua, g)
    assert g.last == "1 2"
    g.W.tick += DAY
    g.H.settle()
    assert g.last == "1 2"
    g.W.tick += DAY
    g.H.settle()
    assert g.last == "3 4", g.last


@test("what the marks of the hall in hand wait for is told")
def _():
    lua, g = crew_world("{{id = 1, smooth = true, far = true}, {id = 2, worked = true}, {id = 3, held = true}, {id = 4}}")
    begin(lua, g)
    w = g.H.section().waits
    assert (w.jobs, w.taken, w.held, w.far) == (4, 1, 1, 1), dict(w)


@test("'do now' knows the class: behind all that others ask for")
def _():
    need_lua()
    from test_109_donow import Fort, on
    f = Fort(8)                                       # two places for what is not vital
    tiles, order = f.jobs(2), f.jobs(1)
    f.ask("halls", tiles, whole=True)
    assert on(tiles) == 2
    f.ask("orders", order)
    assert on(order) == 1 and on(tiles) == 1, "an order takes a place of theirs"
    f.ask("halls", [], whole=True)
    assert on(tiles) == 0 and on(order) == 1


@test("the brain asks for it by its switch; days in which the fort is young again are no standstill")
def _():
    m, s = mem(), state()
    F.note(s, m, PLANNER_CONFIG)
    assert rules(s, m)["showhalls_crew"]["first"] is True
    assert "first" not in rules(s, m, showhalls_first_on=False)["showhalls_crew"]
    young = {"dwarves": {"total": 14}, "stocks": {"drink": 60, "prepared_meals": 100}}
    m = mem()
    F.note(state(0), m, PLANNER_CONFIG)
    zone = m.ext["showhalls"]["zone"]
    for day in range(5, 40, 5):
        F.note(state(day, **young), m, PLANNER_CONFIG)
    assert m.ext["showhalls"]["zone"] == zone and not m.ext["showhalls"]["rest"]
    F.note(state(64), m, PLANNER_CONFIG)
    assert m.ext["showhalls"]["rest"], "grown, and still nothing for 28 days: it rests as before"


if __name__ == "__main__":
    finish()
