"""(0.118o defence) Who gets on a squad's full kill list: those inside first, then the living on it, then the new ones, and those the
game refused last (brain/planner_military.py); a party outlives only an order that truly names its enemy (lua/ai-military-duty.lua).

    python tests/test_118o_defence_kill_list.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
_finish, harness.finish = harness.finish, (lambda: None)
import test_106_muster as M6  # noqa: E402
import test_113_armies_together as T  # noqa: E402
import test_110_first_game as G  # noqa: E402
harness.test, harness.finish = _test, _finish
from harness import finish, make_test, need_lua, test  # noqa: E402

import planner  # noqa: E402
import planner_military as PM  # noqa: E402

lua_test = make_test(before=need_lua)
harness.RESULTS.clear()
CFG, F = T.CFG, T.F


def orders(foes, known, sent=None, inside=()):
    """The kill orders of squad 203, out on `known`, last sent at `sent`."""
    rows = [dict(F.goblins()[0], id=i) for i in foes]
    s = G.night()
    s["others_on_map"].update(threats=rows, threats_that_can_reach_dwarves=len(rows))
    s.setdefault("entrances", {})["intruders_inside"] = list(inside)
    qs = [F.squad(*r) for r in F.SQUADS]
    for q in qs:
        if q["id"] == 203:
            q.update(ai_orders=1, orders=1, kill_ids=list(known), kill_dead=[])
    s["military"].update(squads=qs, soldiers=66)
    m = planner.Memory()
    m.kill_sent = {"203": list(sent or known)}
    planner.note_cycle(s, m, CFG)
    props = []
    PM._military_rules(s, m, CFG, planner._traits(s), s["dwarves"]["total"], props, [], gate_rules=False)
    return [p.action["kill"] for p in props if p.action["type"] == "squad_orders" and p.action.get("squad_id") == 203
            and "goes after them too" in p.reason]


FIFTY = list(range(1000, 1050))


@test("fifty living on the list and one more INSIDE the fort: he goes on it, first; once on it, no order anew")
def _():
    foes = FIFTY + [2000]
    assert orders(foes, FIFTY) == [], "outside: the list is full"
    got = orders(foes, FIFTY, inside=[2000])
    assert len(got) == 1 and got[0][0] == 2000 and got[0][1:] == FIFTY[:49], got
    assert orders(foes, got[0], inside=[2000]) == []
    assert orders(foes, FIFTY, sent=FIFTY[:49] + [2000], inside=[2000]) == [], "refused once: not every cycle"


@test("one the game refused does not take the last place from a new enemy, and stays known as refused while there is room")
def _():
    known = FIFTY[:49]
    got = orders([1500] + known + [2000], known, sent=known + [1500])
    assert got == [known + [2000]], got
    got = orders([1500] + known[:20] + [2000], known[:20], sent=known[:20] + [1500])
    assert got == [known[:20] + [2000, 1500]], got


@lua_test("the party is asked with the enemies the new order names, not with those refused")
def _():
    lua, env, f, sq7, count, members = M6.lua_side()
    lua.execute(M6.KILL_FAKES, env)
    lua.execute("""local env = ...
        env.UNITS[901] = {id = 901}
        env.kill_target_ok = function(u) return u.id ~= 900 end
        local old = env.reqscript
        env.reqscript = function(n)
            if n == 'ai-feat-muster' then return {others_let_go = function(_, kill) env.TOLD = table.concat(kill, ' ') end} end
            return old(n)
        end""", env)
    r = env.orders(7, lua.table_from([900, 901]), False)
    assert r.ok and r.targets == 1 and env.TOLD == "901", (dict(r), env.TOLD)


if __name__ == "__main__":
    finish()
