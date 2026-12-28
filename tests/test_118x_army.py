"""(0.118x) Whether squads go out at an army over 50 is judged by the whole of it, not by the 50 the kill order names (the owner,
27 Dec 21:49). Army 7 of that night: 1.1x the 50 listed, 137 there, four squads out, six dead.

    python tests/test_118x_army.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import test_111_muster_fight as F  # noqa: E402
import planner_holdfast as H  # noqa: E402
import planner_siege_hold as SH  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY as DAY, abs_tick  # noqa: E402

CFG, ALL = F.CFG, [r[0] for r in F.SQUADS]


def foes(n, first=1000, at=(140, 40, 165), size=20000, **kw):
    g = F.goblins()[0]
    return [dict(g, id=first + i, size=size, pos={"x": at[0] + i % 12, "y": at[1] + i // 12, "z": at[2]}, **kw) for i in range(n)]


class Fight:
    """One memory over several looks; `out`: {squad: ids} the squads out already."""
    def __init__(self):
        self.m, self.tick = Memory(), 0

    def look(self, army, out=None, inside=(), after=100, listed=None, sent=None, prep=None, power=None):
        self.tick += after
        s = F.scene(army)
        s["date"]["tick"] += self.tick
        s["entrances"]["intruders_inside"] = list(inside)
        for q in s["military"]["squads"]:
            if power:
                q["power"] = dict(q["power"], power=q["power"]["power"] * power, melee_power=q["power"]["melee_power"] * power)
            if q["id"] in (out or {}):
                q.update(ai_orders=1, orders=1, kill_ids=list(out[q["id"]]))
        if prep:
            prep(s, self.m)
        H.note_siege(s, self.m)
        ids = listed or [t["id"] for t in army][:50]
        props = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": i, "kill": ids}, "x", 0)
                 for i in (sent if sent is not None else [i for i in ALL if i not in (out or {})])]
        self.notes = []
        got = H._squad_matchup_filter(s, self.m, CFG, props, self.notes)
        self.s = s
        self.kills = {p.action["squad_id"]: set(p.action["kill"]) for p in got if p.action.get("kill")}
        self.back = {i for p in got if p.rule == "squad_recall" for i in [p.action.get("squad_id"), *(p.action.get("squads") or [])] if i}
        self.gate = {i for p in got if p.action.get("type") == "guard_gate" for i in p.action["squads"]}
        return self


def strength(army, power=1.0):
    s = F.scene(army)
    return power * H._ratio(army, s["military"]["squads"], None)


HORDE = foes(160)
print(f"      every squad: {strength(HORDE[:50]):.2f}x the first 50, {strength(HORDE):.2f}x all 160")


@test("160 outside, the squads beat the 50 named and not the 160: nobody goes out, they hold the gate")
def _():
    assert strength(HORDE[:50]) > 1.2 and strength(HORDE) < 0.75
    f = Fight().look(HORDE)
    assert f.kills == {} and f.gate, (f.kills, f.notes)
    assert "too weak" in " ".join(f.notes), f.notes


@test("they beat all 160: they go, and the order still names 50; an army of fifty is judged as before")
def _():
    f = Fight().look(HORDE, power=1.3 / strength(HORDE))
    assert f.kills and all(len(k) == 50 for k in f.kills.values()), (f.kills, f.notes)
    f = Fight().look(HORDE[:50])
    assert f.kills, f.notes


@test("some of the army inside the fort: they are fought, nobody goes out at the others")
def _():
    ins = [t["id"] for t in HORDE[:6]]
    f = Fight().look(HORDE, inside=ins)
    assert f.kills and all(k == set(ins) for k in f.kills.values()), (f.kills, f.notes)


@test("a group truly apart is struck at; with others of the army round it who are on no list, not")
def _():
    body, apart = foes(149), foes(8, 2000, (140, 120, 165))
    f = Fight().look(apart + body)
    assert f.kills and all(k == {t["id"] for t in apart} for k in f.kills.values()), (f.kills, f.notes)
    f = Fight().look(apart + body[:42] + foes(107, 3000, (140, 122, 165)))
    assert not any(k & {t["id"] for t in apart} for k in f.kills.values()), (f.kills, f.notes)


@test("the fort without food: every squad goes, at bad odds too")
def _():
    def hungry(s, m):
        from planner_core_fort import ALL_FOOD
        s["stocks"].update({k: 0 for k in ALL_FOOD})
        s["_errors"] = {}
    army, w = HORDE, 0.5 / strength(HORDE)
    f = Fight().look(army, power=w, prep=hungry)
    assert len(f.kills) >= 6 and "all-out" in " ".join(f.notes), (f.kills, f.notes)
    f = Fight().look(army, power=w)
    assert f.kills == {}, f.kills


@test("squads out while the odds fall: they fight on at 0.9x, come back under 0.75x, and don't go again for half a day")
def _():
    base, f = strength(HORDE), Fight()
    f.look(HORDE, power=1.3 / base)
    out = {i: [t["id"] for t in HORDE[:50]] for i in f.kills}
    assert out
    f.look(HORDE, power=0.9 / base, out=out)
    assert not f.back, (f.back, f.notes)
    f.look(HORDE, power=0.6 / base, out=out)
    assert f.back == set(out) and not f.kills, (f.back, f.kills, f.notes)
    f.look(HORDE, power=1.3 / base)
    assert f.kills == {}, "one look at 1.3x, and out again"
    f.look(HORDE, power=1.2 / base, after=DAY // 2)
    assert f.kills == {}, "(0.119) the owner: from 1.25x"
    f.look(HORDE, power=1.3 / base)
    assert f.kills, f.notes


@test("the odds waver round the bar, more of them in each second look: sent once, never in turns")
def _():
    f, out, turns = Fight(), {}, 0
    base = strength(HORDE)
    for k in range(10):
        was = set(out)
        f.look(HORDE if k % 2 else HORDE[:140], power=1.3 / base, out=out)
        if k % 2:
            f.look(HORDE + foes(20, 5000, (140, 54, 165)), power=1.3 / base, out=out)
        out.update({i: [t["id"] for t in HORDE[:50]] for i in f.kills})
        for i in f.back:
            out.pop(i, None)
        turns += bool(was - set(out))
    assert out and turns == 0, (out, turns)


@test("the main body too strong and a group apart struck at: those losing to the main body come back all the same")
def _():
    body, apart = foes(149), foes(8, 2000, (140, 120, 165))
    f = Fight().look(body[:42] + apart + body[42:], out={214: [t["id"] for t in body[:42]]}, sent=[203, 206])
    assert 214 in f.back and f.kills and 214 not in f.kills, (f.back, f.kills, f.notes)


@test("a great beast the squads can take leads the army: that is no word on the army")
def _():
    beast = dict(foes(1, 900, size=100000)[0], great_danger=True, kinds=["NightCreature"])
    f = Fight().look([beast] + HORDE)
    assert f.kills == {}, (f.kills, f.notes)
    f = Fight().look([beast] + HORDE[:20])
    assert set(f.kills) == set(ALL), "a beast with twenty: the beast's own judgement, as before"


@test("the army that waits to talk is not counted in the one that attacks")
def _():
    import planner_parley as PP
    old = PP.held_ids
    PP.held_ids = lambda s, m, c: {t["id"] for t in HORDE[60:]}
    try:
        f = Fight().look(HORDE)
        assert f.kills, f.notes
    finally:
        PP.held_ids = old


@test("died down before the gate: the squads that hold it are asked for at good odds, not after four days")
def _():
    f = Fight().look(HORDE)
    assert f.gate
    few = HORDE[:20]
    s = F.scene(few)
    s["date"]["tick"] += f.tick + 700
    for q in s["military"]["squads"]:
        q.update(ai_orders=1, orders=1, guarding=True)
    H.note_siege(s, f.m)
    props, ids = [], [t["id"] for t in few]
    SH.gate_goes(s, f.m, CFG, s["military"]["squads"], ids, {t["id"]: t for t in few}, props)
    assert props and "down to 20" in props[0].reason, props
    fresh, none = Memory(), []
    H.note_siege(s, fresh)
    SH.gate_goes(s, fresh, CFG, s["military"]["squads"], ids, {t["id"]: t for t in few}, none)
    assert none == [], "no army over fifty was held off: as before"


if __name__ == "__main__":
    finish()
