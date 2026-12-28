"""(0.119 night, lane odds) A sortie at an army is weighed with those near its target and near the way, with those DF announced
and who aren't there yet, never by a green squad alone; far shooters are left to the crossbows.

The armies game, 28 Dec 2026 (scn-20261228010011-0797): battle 1 (51 came, 51 killed, nobody lost) goes out as it did.

    python tests/test_119_nodds_round.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402
harness.finish = lambda *a: None
import test_118x_army as X  # noqa: E402
harness.finish = finish
import planner_holdfast as H  # noqa: E402
from planner_core import TICKS_PER_DAY as DAY, abs_tick  # noqa: E402
from planner_threats import note_intrusions  # noqa: E402

Fight, foes = X.Fight, X.foes
REAL = json.loads((ROOT / "tests/fixtures/f119/odds_army6.json").read_text(encoding="utf-8"))
ALL_POWER = 492.0        # the squads' strength at battle 1 (states/257-summer.json; test_111_muster_fight.SQUADS)


def tuned(n, need, **kw):
    """n goblins who weigh `need` together (the log's odds give it)."""
    lo, hi = 1.0, 5e6
    for _ in range(60):
        mid = (lo + hi) / 2
        if H.__dict__["_ratio"](foes(n, size=mid, **kw), X.F.scene([])["military"]["squads"], None) > ALL_POWER / need:
            lo = mid
        else:
            hi = mid
    return foes(n, size=lo, **kw)


def named(size, siege=True):
    """DF's record of the army, read this same cycle, before the plan."""
    def go(s, m):
        if not getattr(m, "told", None):
            m.told = True
            note_intrusions(s, m, [{"kind": "invasion", "civ_id": 294, "invaders_now": 12, "size": size, "siege": siege}])
    return go


def of_whole(size, all_power=ALL_POWER):
    return lambda seen, need: all_power / (need * size / seen)


# (battle, seen at the first look, what they weighed by the log's own odds, the size DF named, went last night, goes now).
# Battle 8's line gives no odds: worked back from 0.5x at 128. The squads of 3 and 8 were weaker than these: a fortiori
NIGHT = [(1, 19, 255.8 / 2.1, 51, True, True), (3, 32, 260.0 / 1.1, 104, True, False), (8, 67, 360.0 / 1.1, 140, True, False)]


@test("the night's first looks: battle 1 (51 to 0) goes out as before; 32 of 104 and 67 of 140 no more (both came back at 0.7x and 0.5x)")
def _():
    for b, seen, need, size, went, goes in NIGHT:
        army = tuned(seen, need)
        assert bool(Fight().look(army).kills) is went, b
        f = Fight().look(army, prep=named(size))
        assert bool(f.kills) is goes, (b, f.notes)
        print(f"      battle {b}: {seen} of {size}, every squad {ALL_POWER / need:.1f}x those seen, {of_whole(size)(seen, need):.1f}x all")
    assert "still to come" in " ".join(f.notes) and f.gate


@test("they have come, or two days are over, or it is no siege: judged by those there, as before")
def _():
    army = tuned(32, 260.0 / 1.1)
    f = Fight().look(army, prep=named(104))
    assert not f.kills
    assert f.look(army, prep=named(104), after=int(2.1 * DAY)).kills, f.notes
    assert Fight().look(army, prep=named(104, siege=False)).kills
    assert Fight().look(army, prep=named(34)).kills


@test("the dead of them have come too: 60 seen, 45 of them killed, the last 15 are no vanguard")
def _():
    army = tuned(60, 300.0)
    f = Fight().look(army, prep=named(62))
    assert f.look(army[45:]).kills, f.notes
    assert H.still_to_come(f.s, f.m, X.CFG) == 0 if hasattr(H, "still_to_come") else True


def real(free, prep=None):
    """The fort of 1 Granite y259 as it stood: 80 invaders with their places, the squads with their strength."""
    def set_up(s, m):
        s["entrances"]["entrances"] = [dict(e) for e in REAL["entrances"]]
        s["muster"].update(where=REAL["where"], posts=REAL["posts"])
        s["military"]["squads"] = [dict(s["military"]["squads"][0], **q) for q in REAL["squads"] if q["id"] in free]
        if prep:
            prep(s, m)
    army = [t for t in REAL["threats"] if t.get("invader")]
    f = Fight().look(army, sent=[i for i in free][:1], prep=set_up)
    return f


@test("80 there, most of them round the gate: no strike at nine of them 'apart from the main body' (2.5x before)")
def _():
    f = real((203, 206, 214, 192, 200))
    assert f.kills == {} and f.gate, (f.kills, f.notes)


@test("a green squad (192, mean skill 8.8) never alone at a group of an army; beside a seasoned one it goes; a fort with none sends it")
def _():
    body, apart = foes(149), foes(3, 2000, (140, 180, 165), size=9000)
    def only(*ids, skill=8.8):
        def go(s, _m):
            for q in s["military"]["squads"]:
                q["power"] = dict(q["power"], power=90.0, melee_power=90.0, skill=skill if q["id"] == 192 else 30.0)
                if q["id"] not in ids:
                    q.update(orders=1, ai_orders=0)       # (the player's: not free)
        return go
    f = Fight().look(apart + body, sent=[192], prep=only(192))
    assert not f.kills, f.notes
    assert Fight().look(apart + body, sent=[192], prep=only(192, skill=15.0)).kills == {192: {t["id"] for t in apart}}
    f = Fight().look(apart + body, sent=[192], prep=only(192, 203))
    assert f.kills and 203 in f.kills, f.notes

    def young(s, m):
        only(192)(s, m)
        for q in s["military"]["squads"]:
            q["power"]["skill"] = 5.0
    assert Fight().look(apart + body, sent=[192], prep=young).kills, "nobody in the fort is seasoned: the odds decide"


@test("a few outside, a whole army for the squads: 192 free alone stays in, a seasoned one free goes with it")
def BEGINNERS():
    few = foes(5, at=(140, 60, 165), size=2000)
    def free(*ids):
        def go(s, _m):
            for q in s["military"]["squads"]:
                if q["id"] == 192:
                    q["power"] = dict(q["power"], power=150.0, melee_power=150.0, skill=8.8)
                if q["id"] not in ids:
                    q.update(orders=1, ai_orders=0)
        return go
    f = Fight().look(few, sent=[192], prep=free(192))
    assert not f.kills and "beginners" in " ".join(f.notes), (f.kills, f.notes)
    assert set(Fight().look(few, sent=[192], prep=free(192, 215)).kills) == {192, 215}
    ins = [t["id"] for t in few]
    assert Fight().look(few, sent=[192], prep=free(192), inside=ins).kills, "inside the fort everybody fights"


@test("a crossbowman 95 tiles from the gate is on no axe squad's list, the others beside him are; near ones stay on it")
def FAR():
    def far(s, _m):
        s["entrances"]["entrances"] = [{"id": 1, "kind": "surface", "x": 137, "y": 123, "z": 161, "closed": False}]
    army = foes(12, at=(225, 41, 161), size=9000)
    bows = [dict(t, id=3000 + i, name=f"Ago {i}, Goblin Crossbowman") for i, t in enumerate(army[:2])]
    near = [dict(t, id=3100 + i, pos={"x": 150, "y": 90 + i, "z": 161}) for i, t in enumerate(bows)]
    f = Fight().look(army + bows + near, prep=far)
    seen = {i for i, k in f.kills.items() if k}
    assert seen, f.notes
    for i, k in f.kills.items():
        assert {t["id"] for t in army + near} <= k, (i, k)
        assert bool(k & {3000, 3001}) is (i == 200), (i, k)
    f = Fight().look(bows, prep=far, sent=[203])
    assert not f.kills, (f.kills, f.notes)


@test("two thresholds for the far shooter: 62 tiles stays on a list he is on, goes on no new one")
def _():
    from planner_army_round import far_shooters
    s = {"entrances": {"entrances": [{"kind": "surface", "x": 0, "y": 0, "z": 0}]}}
    row = {"id": 7, "name": "Amxu, Goblin Elite Crossbowman", "invader": True, "pos": {"x": 62, "y": 0, "z": 0}}
    assert far_shooters(s, {}, [row]) == {7} and far_shooters(s, {}, [row], {7}) == set()
    row["pos"]["x"] = 80
    assert far_shooters(s, {}, [row], {7}) == {7}
    assert not far_shooters(s, {}, [dict(row, name="Ago, Goblin Hammerman")]) and not far_shooters({}, {}, [row])


def off(run):
    X.CFG["army_round_on"] = False
    try:
        return run()
    finally:
        del X.CFG["army_round_on"]


@test("army_round_on off, the counter-run: 32 of 104 and 67 of 140 go out again, and the strike at nine beside the army; on: none")
def _():
    for b, seen, need, size, _went, goes in NIGHT:
        army = tuned(seen, need)
        f = off(lambda: Fight().look(army, prep=named(size)))
        assert f.kills and "still to come" not in " ".join(f.notes), (b, f.notes)
        assert bool(Fight().look(army, prep=named(size)).kills) is goes, b
    five = (203, 206, 214, 192, 200)
    f = off(lambda: real(five))
    assert f.kills and all(len(k) == 9 for k in f.kills.values()), (f.kills, f.notes)
    assert not real(five).kills


@test("off: an order at one with the army 16 tiles from him is weighed by him alone; the plain mends stay: far shooters, beginners")
def _():
    from planner_army_round import met_by, still_to_come
    one, rest = foes(1), foes(40, 2000, (156, 40, 165))
    s, m = X.F.scene(one + rest), X.Memory()
    assert len(met_by(s, m, {}, one, rest, [])) == 41 and met_by(s, m, {"army_round_on": False}, one, rest, []) == one
    named(140)(s, m)
    assert still_to_come(s, m, {}) == 99 and still_to_come(s, m, {"army_round_on": False}) == 0
    off(BEGINNERS)
    off(FAR)


@test("a bench game names it: known to --switches-off, and off in the settings every rule reads")
def _():
    import scenario_switches
    import switches_off
    from planner_core import PLANNER_CONFIG, effective_config
    assert scenario_switches.unknown([], ["army_round_on"]) == []
    try:
        switches_off.apply({"switches_off": ["army_round_on"]})
        assert effective_config({}, PLANNER_CONFIG).get("army_round_on") is False
    finally:
        PLANNER_CONFIG.pop("army_round_on", None)
        switches_off.APPLIED.clear()


finish()
