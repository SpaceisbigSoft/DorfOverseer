"""(0.119) A great beast at the shut gate: gone out at when the squads can beat it, waited for with a word when not, the traps when they
take it (planner_beast_gate; the owner, 28 Dec 18:02). The numbers are the bench's of 28 Dec, 16:41 and 16:44: Mountain Titan TITAN_7,
size 1000000, strength 1396 and 463, the squads at 480 against 38 (12.6x) and 477 against 23 (21.0x).
Game days through the real planner, orders persisting (test_119_lastout_beast's fort).

    python tests/test_119_ebeast_gate.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402
_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
_finish, harness.finish = harness.finish, (lambda *a, **k: None)
with contextlib.redirect_stdout(io.StringIO()):
    import test_119_lastout_beast as T  # noqa: E402
harness.test, harness.finish = _test, _finish
import planner_beast_gate as BG  # noqa: E402
import planner_lastout as LO  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_military_threats import threat_power  # noqa: E402

CFG, DAY, W = T.CFG, T.DAY, T.W
CFG["beastgate_on"] = True
TITAN = dict(kinds=["Titan"], size=1000000, facts=1, facts_v=2, no_pain=True, no_exert=True, no_stun=True, trap_avoid=True, name="Mountain Titan")


def titan(strength=1396, **kw):
    return T.beast(**{**TITAN, "strength": strength, **kw})


def play(f, a, b, foe, dead=99.0, told=None):
    """The game's side: it can walk to the dwarves once a gate stands open."""
    for d in W.quarters(a, b):
        f.look(d, [] if d >= dead else [dict(foe, can_reach_dwarves=not f.shut and not foe.get("flier"))])
        for j in BG.journal(f.s, f.m):
            (told if told is not None else []).append(j)
    return f


def fort(total=480.0):
    return T.Fort(power=total / 4)


@test("tonight's two titans, food and drink in store: the alarm, then every squad together within a day, the gates open; no hiding")
def _():
    assert round(threat_power(titan(1396, speed=0.76))) == 38 and round(threat_power(titan(463))) == 23
    for foe, total, x in ((titan(1396, speed=0.76), 480.0, 12.6), (titan(463), 477.0, 21.0)):
        f, told = fort(total), []
        f.alert = f.m.ai_alert_raised = False
        play(f, 0, 3, foe, dead=2.0, told=told)
        d = T.went(f)
        assert d is not None and d <= 1, (d, f.log, f.notes[-4:])
        assert next(d2 for d2, _n, al, _s in f.log if al) < d, "the alarm first"
        assert next(d2 for d2, _n, _a, s in f.log if not s) >= d, "the gates open for the squads only"
        assert told[0]["decision"] == "go" and abs(told[0]["odds"] - x) < 0.5 and "go out at it" in told[0]["text"], told
        assert f.out() == 0 and told[-1]["decision"] == "over", told[-1]


@test("a beast at the bar's edge: 1.3x goes, 1.2x stays; the bar is for going, not for staying out")
def _():
    need = threat_power(titan())
    assert T.went(play(fort(need * 1.3), 0, 4, titan())) is not None
    f = play(fort(need * 1.2), 0, 20, titan())
    assert T.went(f) is None and f.shut, f.log[-1]
    f = play(fort(need * 1.3), 0, 0.5, titan())
    assert BG.record(f.m)["mode"] == "go"
    for q in f.sq:
        q["power"].update(power=need * 1.1 / 4, melee_power=need * 1.1 / 4)
    play(f, 0.5, 2, titan())
    assert BG.record(f.m)["mode"] == "go" and f.out() == 4, (BG.record(f.m), f.now())


@test("too strong: nobody goes while there is food and drink, it is told once what is waited for; stronger squads later: they go; dry: all go")
def _():
    told = []
    f = play(fort(30.0), 0, 12, titan(), told=told)
    assert T.went(f) is None and [j["decision"] for j in told] == ["hold"], told
    assert "better armed squads" in told[0]["text"] and any("looked at again each day" in n for n in f.notes), (told, f.notes)
    for q in f.sq:
        q["power"].update(power=40.0, melee_power=40.0)
    assert T.went(play(f, 12, 15, titan(), told=told)) >= 12 and told[-1]["decision"] == "go", told
    f = play(fort(30.0), 0, 2, titan())
    f.store.update(T.DRY)
    assert play(f, 2, 5, titan()).out() == 4 and LO.targets(f.m) and not BG.record(f.m).get("mode"), f.now()


@test("the scene dry_gate's own bars (99x): tonight's weak titan is too strong, before a bridge and with a way in alike; dry: all go at it")
def _():
    from scenario_dry import SCENARIOS
    own = {k: v for k, v in SCENARIOS["dry_gate"]["config"].items() if k in ("parley_go_ratio", "fight_ratio")}
    was = {k: CFG[k] for k in own}
    CFG.update(own)
    try:
        for reach in (False, True):
            f = T.Fort(power=120.0)
            for d in W.quarters(0, 3):
                f.look(d, [titan(reach=reach)])
            assert T.went(f) is None, (reach, f.log[-1], f.notes[-4:])
            f.store.update(T.DRY)
            f.shut = True
            for d in W.quarters(3, 5):
                f.look(d, [titan(reach=reach)])
            assert f.out() == 4, (reach, f.now(), f.notes[-4:])
    finally:
        CFG.update(was)


@test("a third of them lost: home, the gates shut again, not out again that day, and then only at a higher bar")
def _():
    need = threat_power(titan())
    f = play(fort(need * 3), 0, 1.5, titan())
    assert f.out() == 4 and not f.shut
    for q in f.sq:
        q["members"] = 5
        q["power"] = dict(q["power"], armed=5, weapons={"iron": 5}, wounded=1, power=need * 1.5 / 4, melee_power=need * 1.5 / 4)
    f.log = []
    play(f, 1.5, 3.5, titan())
    assert f.out() == 0 and f.shut and T.went(f) is None, f.log
    r = BG.record(f.m)
    assert r["mode"] == "hold" and r["n"] == 1 and r["bar"] > 1.5, r


@test("a week's chase of one nobody reaches: home, and three days of rest before the next")
def _():
    f = T.Fort(power=60.0)
    for d in W.quarters(0, 9):
        f.look(d, [titan()])                    # (never in reach though the gate stands open)
    outs = [d for d, now, _a, _s in f.log if "kill" in now]
    assert max(outs) <= 6.75 and "rest" in BG.record(f.m)["waits"] and f.shut, (outs, f.log[-1], BG.record(f.m))
    f.log = []
    for d in W.quarters(9, 12):
        f.look(d, [titan()])
    assert T.went(f) is not None, f.log


@test("webs, dust or a flier: only those who shoot count and go; none that shoot: hold, and archers are asked for")
def _():
    for kw in ({"webs": True}, {"breath": ["dust"], "breath_fx": "kill"}, {"flier": True}):
        f = play(fort(), 0, 3, titan(**kw))
        assert T.went(f) is None and "archers" in BG.record(f.m)["waits"] and "archers" in f.m.ranged_need["why"], (kw, BG.record(f.m))
        f = fort()
        f.sq[3]["ai_uniform"] = "crossbow"
        f.sq[3]["power"] = dict(f.sq[3]["power"], power=400.0, melee_power=0.0, ranged_power=400.0, ranged=10)
        f = play(f, 0, 0.75, titan(**kw))
        assert f.now()[3] == "kill" and "kill" not in f.now()[:3], (kw, f.now(), f.notes[-4:])
    qs, r, bar, why = BG.party(f.s, f.m, CFG, [titan(webs=True)])
    assert bar == 2.0 and "webs" in why, (bar, why)


@test("not into a siege, not with 'never attack' set by hand, not one in the caverns; the Monastery's own 'never' gives way")
def _():
    f = T.Fort(power=120.0)
    for d in W.quarters(0, 3):
        f.look(d, [titan()] + T.SC.army(6, 20, reach=False))
    assert BG.record(f.m) == {}, BG.record(f.m)
    f = fort()
    f.base["settings"]["attack_policy"] = "never"
    assert T.went(play(f, 0, 6, titan())) is None and "Rules tab" in BG.record(f.m)["waits"]
    f = fort()
    for d in W.quarters(0, 6):
        f.look(d, [titan(layer="Cavern1")])
    assert T.went(f) is None and BG.record(f.m) == {}
    f = fort()
    f.base["settings"].update(attack_policy="never", preset="Monastery")
    assert T.went(play(f, 0, 4, titan())) is not None, f.log[-1]


@test("a report that can't be read, or it is out of sight a moment: nothing decided anew; a troll at the gate the same as a titan")
def _():
    f = play(fort(), 0, 0.5, titan())
    was = dict(BG.record(f.m))
    BG.note(dict(f.s, _errors={"military": "x"}), f.m, CFG)
    assert BG.record(f.m) == was and was["mode"] == "go"
    f.m.holdfast[BG.KEY].update(n=2)
    s = dict(f.s, others_on_map={"threats": []})
    BG.note(s, f.m, CFG)
    assert BG.record(f.m)["n"] == 2 and "mode" not in BG.record(f.m)
    troll = T.beast(great_danger=False, kinds=[], destroyer=True, invader=True, name="troll", size=200000, distance_to_nearest_dwarf=90)
    assert T.went(play(fort(), 0, 3, troll)) is not None


ETTIN = dict(great_danger=False, kinds=["SemiMegabeast"], destroyer=True, name="Ettin", size=7000000, facts=1, facts_v=2,
             distance_to_nearest_dwarf=90)


def trapped(s, cages=3, empty=0):
    s["killzones"] = {"scanned": True, "threats": [{"id": 8000, "trapavoid": False}],
                      "entrances": [{"id": 1, "kind": "surface", "state": "standing", "traps": {"built": cages, "kinds": {"cage": cages}}}]}
    s["siege_lane"] = {"scanned": True, "lanes": [], "cages": {"traps": cages, "empty": empty, "free": 0}}
    return s


@test("too strong and it springs traps: a zone of cage traps is asked for; loaded ones: the gate is opened for it, on trial alone")
def _():
    from types import SimpleNamespace
    from planner_killzone import zone_reasons
    foe = T.beast(**ETTIN)
    f = play(fort(20.0), 0, 3, foe)
    r = BG.record(f.m)
    assert r["mode"] == "hold" and "two loaded cage traps" in r["waits"], r
    row = {"id": 1, "kind": "surface", "x": 31, "y": 140, "z": 173, "state": "possible"}
    assert any("can't beat" in w for _d, _e, why in zone_reasons(f.s, f.m, CFG, [row]) for w in why)

    def ask(s, **cfg):
        c, got = dict(CFG, **cfg), []
        BG.note(s, f.m, c)
        BG.lure(s, SimpleNamespace(memory=f.m, cfg=c, now=BG.abs_tick(s)), got, [])
        return BG.record(f.m)["mode"], [p.action for p in got]
    s = trapped(dict(f.s, civ_alert=True))
    assert ask(s) == ("hold", []), "off as shipped"
    mode, got = ask(s, beastgate_lure_on=True)
    assert mode == "trap" and got and got[0]["type"] == "lure_gate" and got[0]["id"] == 1 and got[0]["beast"] == 8000, (mode, got)
    assert ask(s, beastgate_lure_on=True)[1] == [], "asked once in half a day"
    f.m.holdfast[BG.KEY].pop("asked")
    for bad in (trapped(dict(s), cages=1), trapped(dict(s), empty=1), dict(s, killzones=dict(s["killzones"], threats=[{"id": 8000, "trapavoid": True}]))):
        assert ask(bad, beastgate_lure_on=True) == ("hold", []), bad["killzones"]
    s2 = dict(s, lure_gate={"open": True})
    assert ask(s2)[1] == [{"type": "lure_gate", "on": False}], "switched off with it open: shut"
    b = dict(s, bait={"state": "ready", "bait": True, "traps": {"built": 3, "loaded": 3}})
    assert ask(b)[0] == "trap" and BG.record(f.m)["waits"] == "the bait room"


@test("switched off: nobody goes at a titan twelve times weaker, as before (red before)")
def _():
    CFG["beastgate_on"] = False
    try:
        f = play(fort(), 0, 20, titan())
        assert T.went(f) is None and f.alert, f.log[-1]
    finally:
        CFG["beastgate_on"] = True


if __name__ == "__main__":
    finish()
