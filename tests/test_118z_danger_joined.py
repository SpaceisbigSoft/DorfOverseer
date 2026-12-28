"""(0.118z danger) Tonight's mends on alarms, gates and squads against each other: an attack out of a starved fort and the odds
of the whole army; the practice stacks lent and an army at the shut gates.

    python tests/test_118z_danger_joined.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import harness  # noqa: E402
_keep = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in vars(harness).items() if isinstance(v, (int, list, dict))}
with contextlib.redirect_stdout(io.StringIO()):
    import importlib
    W = importlib.import_module("test_118y_r-army_whole")
    import test_118y_skill_quiver as Q  # noqa: E402
    import test_118y_alarm_length as A  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)

ALL, foes, strength, Fight, ids, DAY = W.ALL, W.foes, W.strength, W.Fight, W.ids, W.DAY


@test("no food, all go at 0.15x; the next look finds one meal in store: they are not called back half way, nor the last kept home")
def _():
    army = foes(160)
    w = 0.15 / strength(army)
    f = Fight().look(army, power=w, prep=W.dry)
    assert len(f.kills) >= 6, (f.kills, f.notes)
    late, out = ALL[-1], {i: ids(army[:50]) for i in ALL[:-1]}
    f.look(army, out=out, sent=[late], power=w)
    assert not f.back and set(f.kills) == {late}, (f.back, f.kills, f.notes)
    f.look(army, out={i: ids(army[:50]) for i in ALL}, sent=[], power=w)
    assert not f.back, f.notes
    f.look(army, out=out, sent=[late], power=w, after=DAY + 200)
    assert f.back and f.kills == {}, "a day after, with food in store: the odds count again"


@test("an army at the shut gates with the alarm down: no practice stack is lent; those in the caverns don't count")
def _():
    s, g = Q.winter()
    assert Q.sorts(s, g, Q.Memory())
    s["others_on_map"] = {"threats": [{"id": 9, "invader": True, "can_reach_dwarves": False, "layer": "upper_levels"}]}
    assert Q.sorts(s, g, Q.Memory()) == []
    s["others_on_map"] = {"threats": [{"id": 9, "invader": True, "layer": "Cavern1"}]}
    assert Q.sorts(s, g, Q.Memory())


@test("a beast with thirty called off: not out again within half a day though the odds come back")
def _():
    army = [W.beast()] + foes(30)
    f = Fight().look(army, power=0.6 / strength(army))
    assert f.kills == {}, f.notes
    assert f.look(army, power=1.3 / strength(army)).kills == {}, f.notes
    assert set(f.look(army, power=1.3 / strength(army), after=DAY // 2 + 100).kills) == set(ALL), f.notes


@test("forty, all on the list, and strays apart: who loses at the main body is called back though another squad takes the strays")
def _():
    body, apart = foes(37), foes(3, 2000, W.FAR)
    f = Fight().look(body + apart, out={ALL[0]: ids(body)}, power=0.6 / strength(body + apart))
    assert f.kills and all(k == set(ids(apart)) for k in f.kills.values()), (f.kills, f.notes)
    assert f.back == {ALL[0]}, (f.back, f.notes)


@test("every squad out at a beast and the army it leads, and losing to it: back, and no day's hold; a beast with two: fight_or_hide's")
def _():
    army = [W.beast()] + foes(160)
    out = {i: ids(army[:50]) for i in ALL}
    f = Fight().look(army, power=1.1 / strength(army))
    def sent(s, m):
        m.kill_sent_at = {str(i): W.abs_tick(s) - 100 for i in ALL}
    f.look(army, out=out, sent=[], power=0.5 / strength(army), prep=sent)
    assert f.back == set(ALL), (f.back, f.notes)
    assert W.WH.recall_hold(f.s, f.m, W.CFG, f.s["military"]["squads"][0], army[:50]) == ""
    few = [W.beast()] + foes(2)
    f = Fight().look(few, out={i: ids(few) for i in ALL}, sent=[], power=0.1)
    assert not f.back, f.notes


@test("the sortie: one weak squad out, one strong enough at home: it is sent; short of everything, whoever is missing goes")
def _():
    def squad(i, power, **kw):
        return dict({"id": i, "name": f"Squad {i}", "members": 10, "kill_ids": [], "ai_orders": 0,
                     "power": {"power": power, "armed": 10, "in_hand": 10, "weapons": 10}}, **kw)

    def ordered(weak, short=False):
        s, m = A.siege(40, squads=[squad(1, weak, ai_orders=1, kill_ids=[200 + i for i in range(9)]), squad(2, 400.0)])
        m.alarm_gov["sortie"] = {"since": A.R.abs_tick(s), "ids": [200 + i for i in range(9)], **({"short": True} if short else {})}
        props = []
        A.H.sortie_rule(s, m, A.CFG, props, [])
        return [p.action["squad_id"] for p in props]
    assert ordered(1.0) == [2] and ordered(300.0, short=True) == [2]


@test("the fort without food behind shut gates, its shelter not told of it yet: the alarm comes down as without drink")
def _():
    from planner_core_fort import ALL_FOOD
    s, m = A.siege(40)
    s["stocks"].update({k: 5 for k in ALL_FOOD})
    assert A.H.held_over(s, m, A.CFG) == ""
    s["stocks"].update({k: 0 for k in ALL_FOOD})
    assert A.H.held_over(s, m, A.CFG).startswith(A.H.HELD_WHY)


if __name__ == "__main__":
    finish()
