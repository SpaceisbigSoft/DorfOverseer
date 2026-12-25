"""(0.111 openfort) The recreation burrow's places for friends: also for those who have none.

Game 1, 25 Dec (year 257, 32 days): 17 civilians badly missed friends, 9 of them had no close friend at all. Of the four
places kept for them 0, 0, 2 and 1 were taken in four rounds; those nine could never have one.

    python tests/test_111_openfort_friends.py
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402


def world(friends=()):
    from lupa.lua53 import LuaRuntime
    tree = ast.parse((ROOT / "tests" / "test_society.py").read_text(encoding="utf-8"))
    fake = next(n.value.value for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "FAKE" for t in n.targets))
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, units, inside, _n, g = lua.execute(fake, module_src("ai-society.lua"))
    lua.execute("""local env, units = ...
      env.df.unit_labor = {[0] = 'MINE', MINE = 0, DIAGNOSE = 1, _last_item = 0}
      env.df.need_type = {[9] = 'BeWithFriends'}
      HF = {}
      for id, u in pairs(units) do
        u.status = {labors = {[0] = true}, current_soul = {personality = {needs = {[0] = {id = 9, focus_level = -20000}}}}}
        u.hist_figure_id, u.cat = 100 + id, 4
        HF[100 + id] = {info = {relationships = {hf_visual = {}}}}
      end
      env.df.historical_figure = {find = function(id) return HF[id] end}
      befriend = function(a, b)
        table.insert(HF[100 + a].info.relationships.hf_visual, {histfig_id = 100 + b, core = {love = 60}})
      end
    """, env, units)
    for a, b in friends:
        lua.globals().befriend(a, b)
    return lua, env, units, inside, g


def who(inside) -> set:
    return {k for k, v in inside.items() if v}


def tick(env, friends, circle, soldiers=0):
    return env.recreation_tick(8, 28, False, None, friends, 7, False, False, soldiers, 5, circle)


@test("nobody has a close friend: before, no place was ever taken; now the four places are, two together at least")
def _():
    need_lua()
    _l, env, _u, inside, _g = world()
    r = tick(env, 4, False)
    assert not who(inside) and r.no_close_friend >= 3, (who(inside), dict(r))
    _l, env, _u, inside, _g = world()
    r = tick(env, 4, True)
    n = r.no_close_friend
    assert len(who(inside)) == min(4, n) and r.members == len(who(inside)), (who(inside), dict(r))
    _l, env, _u, inside, _g = world()
    tick(env, 1, True)
    assert not who(inside), "one alone among nobody makes no friend"


@test("those with a close friend go first, and the friendless stay twice as long, then not again for four weeks")
def _():
    need_lua()
    _l, env, _u, inside, g = world(friends=[(6, 1)])
    tick(env, 4, True)
    assert inside[6] and inside[1] and len(who(inside)) == 4, who(inside)
    alone = who(inside) - {6, 1}
    g.cur_year_tick = g.cur_year_tick + 8 * 1200
    tick(env, 4, True)
    assert not inside[6] and all(inside[i] for i in alone), who(inside)
    g.cur_year_tick = g.cur_year_tick + 7 * 1200
    r = env.recreation_tick(8, 28, False, None, 4, 7, False, False, 0, 5, True)
    assert not any(inside[i] for i in alone), who(inside)
    assert r.left_out["in lately"] >= len(alone), dict(r.left_out or {})


@test("the rule asks for it with the switch on, and is what it was with it off")
def _():
    import copy
    import json
    import digest
    from planner import PLANNER_CONFIG as CFG, Memory
    from planner_society import _recreation_rule
    s = digest.normalize(json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8")))
    s["dwarves"]["total"] = 60
    s["needs"] = {"needs": {"BeWithFriends": {"badly": 30, "badly_soldiers": 0}}}
    got = []
    for on in (True, False):
        p: list = []
        _recreation_rule(copy.deepcopy(s), {**CFG, "taverns_company_on": on}, [], p, Memory())
        got.append(p[0].action)
    assert got[0].pop("circle") is True and got[0] == got[1], got



@test("care judged by heads too: game 1's \"helped\" (51.5% to 38.3%, 17 heads to 18) is none; nobody let in is no trial; soldiers apart")
def _():
    import planner_care_effect as CE

    def rep(total, soldiers, badly, badly_soldiers):
        return {"dwarves": {"total": total, "in_squads": soldiers},
                "needs": {"needs": {"BeWithFriends": {"badly": badly, "badly_soldiers": badly_soldiers}}}}
    a, day = {"type": "recreation", "max": 8}, 1200
    for after, says in ((rep(97, 50, 42, 24), "none"), (rep(99, 66, 33, 24), "helped"), (rep(99, 66, 54, 24), "hurt")):
        book: dict = {}
        CE.judge(book, rep(99, 66, 50, 33), 0)
        assert not CE.opened(book, a, 0, "recreation", {"ok": True, "added": [], "members": 0}), "nobody went in"
        assert CE.opened(book, a, 0, "recreation", {"ok": True, "added": ["Kol, Surgeon (for friends)"]})
        rows = CE.judge(book, after, 28 * day)
        assert [r["verdict"] for r in rows] == [says] and rows[0]["heads"][0] == 17, (says, rows)
    book = {}
    CE.judge(book, rep(99, 66, 50, 33), 0)
    CE.opened(book, a, 0, "recreation", {"ok": True, "added": ["Lokum, Fish Dissector (soldier off duty)"]})
    assert list(book["open"]) == ["recreation_soldiers"]
    assert CE.opened({"now": {"BeWithFriends/civilians": 30.0}}, a, 5), "an older bridge's answer: as before"


finish()
