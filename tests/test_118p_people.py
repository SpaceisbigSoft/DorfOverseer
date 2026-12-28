"""(0.118p) What two outside readers found in the joined code of 27 Dec: pets' burials, visitors' petitions, a small pool's sum.

    python tests/test_118p_people.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
_finish, harness.finish = harness.finish, (lambda *a: None)
import test_118_four_petition_rest as V  # noqa: E402
import test_118f_dead_whole as D  # noqa: E402
harness.test, harness.finish = _test, _finish
from harness import finish, test  # noqa: E402

from effects import health_bodies as EB  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG  # noqa: E402
from planner_visitors import _residency_rule  # noqa: E402


def pet(it):
    it.side, it.pet = "other", True
    return it


@test("lua: more things than one look takes: the look that finds a waiting pet stays there till its tomb is opened")
def _():
    env, w, add, clear, _b = D.world()
    pet(add(1, "CORPSE", 5, own=True))
    for i in range(2, 5):
        add(i, "CORPSE", 150)
    zones = [w.tomb(i) for i in range(4)]
    env.READ_MAX = 2
    for _i in range(4):
        env.report()
    w.now += 4 * 1200
    asked = 0
    for _i in range(6):
        if env.report().own.pets.want:
            asked += 1
            clear(pets=True)
        w.now += 10
    assert asked == 1 and sum(not z.zone_settings.tomb.flags.no_pets for z in zones) == 1, asked


@test("lua: the fort's own dwarf is carried before a pet that has lain longer")
def _():
    env, w, add, clear, bury = D.world()
    bury(11, pet(add(1, "CORPSE", 5, own=True)))
    env.report()
    w.now += 5 * 1200
    bury(12, add(2, "CORPSE", 6, own=True))
    clear(own=True)
    assert list(w.first.values()) == [12, 11], list(w.first.values())


@test("lua: a pet that has its tomb asks for no other")
def _():
    env, w, add, clear, _b = D.world()
    pet(add(1, "CORPSE", 5, own=True)).unit_id = 77
    zones = [w.tomb(i) for i in range(5)]
    env.report()
    w.now += 4 * 1200
    p = env.report().own.pets
    assert (p.indoors3, p.want) == (1, 0), dict(p)
    clear(pets=True)
    assert all(z.zone_settings.tomb.flags.no_pets for z in zones)


@test("the effect: a tomb opened for a pet is judged by the pets; with dump work beside it, by both")
def _():
    def rep(pets, bodies=0):
        return {"bodies": {"indoors3": bodies, "over14": 0, "own": {"indoors3": 0, "pets": {"indoors3": pets}}}}
    a, alone, both = {"pets": True}, {"pet_tombs": 1, "marked": 0}, {"pet_tombs": 1, "marked": 2}
    f = EB._cleared
    assert f(rep(1), rep(1), a, alone) is False and f(rep(1), rep(0), a, alone) is True and f(rep(3), rep(2), a, alone) is True
    assert f(rep(1, 1), rep(0, 1), a, alone) is True, "a stranger's body is not this action's"
    assert f(rep(1, 1), rep(0, 1), a, both) is False and f(rep(1, 1), rep(1, 0), a, both) is False and f(rep(1, 1), rep(0, 0), a, both) is True
    old = {"bodies": {"indoors3": 0, "over14": 0}}
    assert f(old, old, a, alone) is None and f(old, old, {}, {}) is True


@test("a visitor told no whom the fort would take now is not held back; a refusal still waits")
def _():
    def went(outsiders, days):
        s = {"date": {"year": 251, "tick": 50000}, "settings": {"traits": {"outsiders": outsiders, "militarism": 0}}, "stocks": {}, "military": {},
             "dwarves": {"total": 36, "adults": 36}, "petitions": {"pending": [dict(V.ask(6, 40), reason="seek_sanctuary", days=days)],
                                                                    "answered": [V.no(40, 1)], "residents": []}}
        p, n = [], []
        _residency_rule(s, Memory(), dict(PLANNER_CONFIG, residency_accept_by_flag=True), p, n)
        return [q.action["accept"] for q in p if q.rule == "residency"], n
    assert went(60, 0)[0] == [True]
    got, notes = went(-60, 0)
    assert got == [] and any("told no" in n for n in notes), notes


@test("lua: the survey keeps a small pool's sum through a later error or a search cut short, which stands first")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    import re
    survey = re.search(r'SURVEY = r"""(.*?)"""', (ROOT / "tests" / "test_106_built.py").read_text(encoding="utf-8"), re.S).group(1)
    src = (ROOT / "lua" / "ai-bridge-actions-trade.lua").read_text(encoding="utf-8")

    def why(second):
        env = lua.execute(survey, src, lua.eval("function(i) if i == 1 then return nil, '34 tiles hold 238 sevenths' end " + second + " end"))
        for _i in range(60):
            if env.act_survey_water(lua.table_from({"cistern": True})).done:
                return env.SAVED.cistern.why
        raise AssertionError("never done")
    assert why("return nil, 'no tunnel'") == "34 tiles hold 238 sevenths"
    got = why("error('boom')")
    assert "boom" in got and "238 sevenths" in got, got
    got = why("return nil, 'search cut short: x', true")
    assert got.startswith("search cut short") and "238 sevenths" in got, got


if __name__ == "__main__":
    finish()
