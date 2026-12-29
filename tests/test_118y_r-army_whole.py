"""(0.118y) The outside readers' findings on "a sortie is judged by the whole army" (w126/army): the step at fifty, who is
never let off the gate or never called back, a fort without drink behind its gate.

    python tests/test_118y_r-army_whole.py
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
    import test_118x_army as X  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)
import test_111_muster_fight as F  # noqa: E402
import planner_holdfast as H  # noqa: E402
import planner_siege_hold as SH  # noqa: E402
import planner_war_hold as WH  # noqa: E402
from planner_core import TICKS_PER_DAY as DAY, abs_tick  # noqa: E402

CFG, ALL, foes, strength, Fight = X.CFG, X.ALL, X.foes, X.strength, X.Fight
ids = lambda rows: [t["id"] for t in rows]  # noqa: E731
FAR = (140, 120, 165)


def beast(**kw):
    return dict(foes(1, 900, size=100000)[0], great_danger=True, kinds=["NightCreature"], **kw)


@test("fifty outside and fifteen of them on the list: judged whole as fifty-one are; at good odds they go")
def _():
    army = foes(50)
    f = Fight().look(army, listed=ids(army[:15]), power=0.6 / strength(army))
    assert strength(army[:15], 0.6 / strength(army)) > 1.2
    assert f.kills == {} and f.gate, (f.kills, f.notes)
    f = Fight().look(army, listed=ids(army[:15]), power=1.3 / strength(army))
    assert f.kills, f.notes


@test("fifty wounded in front, a hundred fresh behind: the wounded lower no bar for the others")
def _():
    army = foes(50, blood_lost=0.5) + foes(100, 3000, (140, 46, 165))
    f = Fight().look(army, power=0.88 / strength(army))
    assert f.kills == {}, (f.kills, f.notes)


@test("a beast with forty: their odds too, not the beast's alone; at good odds every squad goes")
def _():
    army = [beast()] + foes(40)
    assert Fight().look(army, power=0.6 / strength(army)).kills == {}
    assert set(Fight().look(army, power=1.27 / strength(army)).kills) == set(ALL)


@test("a beast inside, an army outside: they go at the beast alone, and an order that is so already isn't given again")
def _():
    army = [beast()] + foes(160)
    f = Fight().look(army, inside=[900])
    assert set(f.kills) == set(ALL) and all(k == {900} for k in f.kills.values()), (f.kills, f.notes)
    f.look(army, inside=[900], out={i: [900] for i in ALL}, sent=ALL)
    assert f.kills == {} and not f.back, (f.kills, f.back)


def at_gate(f, army, prep=None):
    s = F.scene(army)
    s["date"]["tick"] += f.tick + 700
    for q in s["military"]["squads"]:
        q.update(ai_orders=1, orders=1, guarding=True)
    if prep:
        prep(s, f.m)
    H.note_siege(s, f.m)
    props = []
    SH.gate_goes(s, f.m, CFG, s["military"]["squads"], ids(army)[:50], {t["id"]: t for t in army}, props)
    return props


def dry(s, m=None):
    from planner_core_fort import ALL_FOOD
    s["stocks"].update({k: 0 for k in ALL_FOOD})
    s["_errors"] = {}


@test("held at the gate from an army a beast leads: let off when it has died down, and when the fort has no food")
def _():
    army = [beast()] + foes(160)
    f = Fight().look(army)
    assert f.gate and f.kills == {}
    assert at_gate(f, army) == []
    few = army[:3]
    assert strength(few) > 1.25 and at_gate(f, few), "nobody was ever asked again"
    assert at_gate(f, army, dry), "starved behind the gate"


@test("no food left: every squad goes, under 0.25x too; so they do for a short shelter (0.119, the owner, 28 Dec)")
def _():
    army = foes(160)
    w = 0.15 / strength(army)
    f = Fight().look(army, power=w, prep=dry)
    assert len(f.kills) >= 6, (f.kills, f.notes)
    from planner_matchup import all_out
    f = Fight().look(army, power=w, prep=lambda s, m: s.update(civ_alert=True) or setattr(m, "shelter_supply", {"no_food": "no food in it"}))
    assert all_out(f.s, f.m, CFG, 0.15, ids(army)) and len(f.kills) >= 6, (f.kills, f.notes)


@test("every squad out and more come: no order is asked for, and those who lose are called back; not in an all-out attack")
def _():
    army = foes(160)
    out = {i: ids(army[:50]) for i in ALL}
    f = Fight().look(army, out=out, sent=[], power=0.9 / strength(army))
    assert not f.back, f.notes
    f.look(army, out=out, sent=[], power=0.5 / strength(army))
    assert f.back == set(ALL), (f.back, f.notes)
    f.look(army, power=1.05 / strength(army))
    assert f.kills == {}, "back, and out again at the next look"
    f = Fight().look(army, out=out, sent=[], power=0.5 / strength(army), prep=dry)
    assert not f.back, "the all-out attack called back half way"


@test("the last at home kept for the gate only while those out hold their own without it")
def _():
    army = foes(160)
    f, home = Fight(), ALL[-1]
    f.look(army, power=1.1 / strength(army))
    out = {i: ids(army[:50]) for i in ALL if i != home}
    for w in (0.76, 0.78, 0.8):
        f.look(army, out=out, sent=[home], power=w / strength(army))
        mine = [q for q in f.s["military"]["squads"] if q["id"] in out]
        assert f.kills or f.back or H._ratio(army, mine, None) >= 0.75, (w, H._ratio(army, mine, None), f.notes)


@test("an attack agreed to that nobody is out on: a new army is judged from the full bar (0.119: 1.25x), not from 0.75x")
def _():
    army = foes(160)
    f = Fight().look(army, power=1.3 / strength(army))
    assert f.kills
    f.look(army, power=1.1 / strength(army))
    assert f.kills == {}, f.notes


@test("a list with a group apart and the main body on it is no squad on that group: losing, it comes back")
def _():
    body, apart = foes(149), foes(8, 2000, FAR)
    f = Fight().look(body[:42] + apart + body[42:], out={214: ids(body[:42] + apart)}, sent=[203, 206])
    assert 214 in f.back, (f.back, f.kills, f.notes)


@test("two fights apart are judged each by itself: the one lost is called back, the one won goes on")
def _():
    body, apart = foes(60), foes(3, 2000, FAR)
    f = Fight().look(body + apart, out={ALL[0]: ids(apart), ALL[1]: ids(body[:50])}, sent=[])
    assert f.back == {ALL[1]}, (f.back, f.notes)


@test("the recall of a fight lost to the whole army isn't held a day for the odds against the fifty named")
def _():
    army = foes(160)
    f = Fight().look(army, power=1.1 / strength(army))
    out = {i: ids(army[:50]) for i in ALL}
    def sent(s, m):
        m.kill_sent_at = {str(i): abs_tick(s) - 100 for i in ALL}
    f.look(army, out=out, sent=[], power=0.6 / strength(army), prep=sent)
    assert f.back == set(ALL)
    q, rows = f.s["military"]["squads"][0], army[:50]
    assert WH.recall_hold(f.s, f.m, CFG, q, rows) == ""
    f.m.holdfast["siege"]["army"] = {"on": True, "t": abs_tick(f.s)}
    assert WH.recall_hold(f.s, f.m, CFG, q, rows), "no army judged too strong: held as before"


@test("ten days, the odds between 0.6x and 1.3x: never out again within half a day of coming back; nobody left out or in for good")
def _():
    army, f, out, last, went = foes(120), Fight(), {}, None, 0
    for k in range(80):
        w = (1.3, 1.1, 0.95, 0.8, 0.7, 0.6, 0.8, 1.05)[k // 2 % 8] / strength(army)
        f.look(army, out=out, power=w, after=DAY // 8)
        if f.kills:
            assert out or last is None or f.tick - last >= DAY // 2, (k, last, f.tick)
            went += not out
            out.update({i: ids(army[:50]) for i in f.kills})
        if f.back:
            last = f.tick
            for i in f.back:
                out.pop(i, None)
    assert 3 <= went <= 6 and last, (went, last, out)


if __name__ == "__main__":
    finish()
