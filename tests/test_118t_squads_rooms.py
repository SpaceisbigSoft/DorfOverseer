"""(0.118 t-squads, 1.7) What two outside readers found in the squads' code and what held: a refused room that keeps every later squad
waiting, a training ground hidden by a barracks nobody can walk to, a range that never comes up the ladder, a beast too strong left on
a kill list beside goblins, the keen before the skilled in a crossbow squad.

    python tests/test_118t_squads_rooms.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_110_army_train as AT  # noqa: E402
import test_k48_threat_followups as K  # noqa: E402
harness.test = _test
from harness import finish, have_lua, skip, test  # noqa: E402

import planner_growth as G  # noqa: E402
import planner_squads_train as ST  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_core import PLANNER_CONFIG as C, abs_tick  # noqa: E402


@test("two squads without a barracks, the first refused by the game each time: another room for it, and the second is housed too")
def _():
    s, m = AT.fort(rooms={k: v for k, v in AT.ALL.items() if k not in (211, 214)}), Memory()
    asked = []
    for _i in range(9):
        for a in AT.given(s, m)[:1]:
            asked.append((a["squad_id"], a["zone_id"]))
            ST.book_room(a, {"ok": False}, m, abs_tick(s))
    assert len(asked) == len(set(asked)) and {i for i, _z in asked} >= {211, 214}, asked


@test("the barracks stands where the squad cannot walk: the training ground it can reach is its room")
def _():
    s = AT.fort(rooms={k: v for k, v in AT.ALL.items() if k != 211}, no_walk={211: [234, 256, 392, 718, 1148]})
    s["military"]["barracks"].append({"id": 999, "squads": [], "drill": True})
    assert [a["zone_id"] for a in AT.given(s) if a["squad_id"] == 211] == [999]
    s["army"]["squads"] = [dict(r, no_walk=[]) for r in s["army"]["squads"]]
    assert 999 not in [a["zone_id"] for a in AT.given(s)]


@test("a crossbow squad a season without a range: the first range goes before a peaceful, devout fort's next temple; not before, not a second")
def _():
    s, m, t = AT.fort(), Memory(), {"piety": 150, "militarism": -60}
    q = next(q for q in s["military"]["squads"] if ST.is_ranged(q))
    score = lambda a: G.ladder_score(a, s, t, C, m)  # noqa: E731
    temple, lanes = {"kind": "temple", "size": "shrine"}, {"kind": "archery"}
    m.ext["gear"] = {"bare": {str(q["id"]): abs_tick(s) - 40 * 1200}}
    assert score(lanes) < score(temple)
    m.ext["gear"]["bare"][str(q["id"])] -= 60 * 1200
    assert score(lanes) > score(temple) + 2 and score(dict(lanes, growth=True)) < score(temple) and score({"kind": "barracks"}) < score(temple)


@test("the squads too weak for the titan now, a goblin in reach as well: the titan comes off their list, the goblin stays")
def _():
    out = K.sq(10, 30, ai_orders=1, orders=1, kill_ids=[6001, 8000])
    s = K.fort([K.titan(distance_to_nearest_dwarf=20), K.goblin()], [out], alert=True)
    got = [p.action for p in plan(s, Memory(ai_alert_raised=True))[0] if p.action.get("type") == "squad_orders"]
    assert got == [{"type": "squad_orders", "squad_id": 10, "kill": [8000]}], got
    s["military"]["squads"] = [K.sq(10, 30, ai_orders=1, orders=1, kill_ids=[8000])]
    assert not [p.action for p in plan(s, Memory(ai_alert_raised=True))[0] if p.action.get("type") == "squad_orders"]


@test("lua: among those who long to fight the skilled shot goes first into a crossbow squad; a melee squad as before")
def _():
    if not have_lua():
        skip("no lupa")
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute("local src = ... local env = setmetatable({}, {__index = _G}) "
                      "env.dfhack = {persistent = {getSiteData = function(k, d) return d end}} "
                      "assert(load(src, 'ai-military', 't', env))() return env", module_src("ai-military.lua"))
    c = lua.eval("""function() return {{id = 1, rskill = 0, fight_focus = -10500}, {id = 2, rskill = 9, fight_focus = -10400},
        {id = 3, rskill = 12}} end""")()
    ids = lambda out: [out[i].id for i in range(1, len(out) + 1)]  # noqa: E731
    assert ids(env.pick_soldiers(c, 3, None, True)) == [2, 1, 3] and ids(env.pick_soldiers(c, 3)) == [1, 2, 3]


if __name__ == "__main__":
    raise SystemExit(finish())
