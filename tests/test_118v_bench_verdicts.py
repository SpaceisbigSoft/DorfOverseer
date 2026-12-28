"""(0.118v bench) No verdict on what was not seen, and no days waited for one that can't come: a siege that broke off, a bite before
the next moon, cycles from before the staging, scenes a gauntlet can't set up, the haulers' refuge filled by hand, the source save.

    python tests/test_118v_bench_verdicts.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402
import scenario_ground as SGR  # noqa: E402
import scenario_long as SL  # noqa: E402
import scenario_scenes as SS  # noqa: E402
import scenario_staging as ST  # noqa: E402

DAY = 1200


def gauntlet(slot, **kw):
    return SG.Gauntlet(SB, slot, clock=slot.clock, sleep=slot.sleep, log=lambda *_a: None, **kw)


@test("a siege 30 days before the gate and then the game broke: void; at the end of its own days: held; the army gone first: held")
def _():
    real = SGR.missing_evidence
    SGR.missing_evidence = lambda *_a: []
    try:
        g = {"state": "here", "inside": 0, "arrived": 0, "last_seen": 30 * DAY, "sieges": 1}
        kind = lambda broke, g: SGR.Ground.kind(NS(gate=None, parley=None, track=None, ai={}, broke=broke), g, "void")
        assert kind(False, g) == "held"
        assert kind(True, g) == "void"
        assert kind(True, {**g, "state": "over"}) == "held"
    finally:
        SGR.missing_evidence = real


@test("a watching that breaks marks its army as broken off")
def _():
    s = SF.LongFake()
    g = SGR.Ground(SB, s, clock=s.clock, sleep=s.sleep, log=lambda *_a: None, armies=1)
    seen, real = [], g.line

    def line(p, *a):
        seen.append(p.broke)
        return real(p, *a)
    g.line = line
    ask = s.ask

    def broken(op, **q):
        if op == "watch" and s.begun and not seen:
            raise SB.Void("the game this run started has ended")
        return ask(op, **q)
    s.ask = broken
    g.run()
    assert seen and seen[0] is True, seen


@test("the moon one bitten has to be watched through: the next, and one more if he was bitten in a full one")
def _():
    f = {"year": 1, "tick": 0, "phase": 27, "cursed": [], "changed": [], "staged": []}
    tr = SD.Track(SD.SCENARIOS["were_visitor"], {"units": [1]}, f)
    tr.update({**f, "tick": 100, "cursed": [7]})
    tr.update({**f, "tick": 3 * DAY, "phase": 3, "cursed": [7, 8]})
    assert tr.moons == 1 and tr.turns_by == {7: 2, 8: 2}, (tr.moons, tr.turns_by)


def were(moons, full, turns_by, day, dead=()):
    return NS(new_turned=set(), base_cursed=set(), steps={"turned": 1}, day=lambda: day, sc={"days": 12}, deaths=[{"id": i} for i in dead],
              gone=set(), moons=moons, _full=full, turns_by=turns_by, new_cursed=set(turns_by))


@test("were_visitor: one bitten is watched through the next full moon; nobody bitten, or the bitten dead: over in its 12 days")
def _():
    rule = SD.SCENARIOS["were_visitor"]["rule"]
    assert SD._were(were(1, False, {}, 12), rule, True)[0] == "pass"
    assert SD._were(were(1, False, {7: 2}, 12), rule, True) is None
    assert SD._were(were(1, False, {7: 2}, 12, dead=[7]), rule, True)[0] == "pass"
    assert SD._were(were(2, False, {7: 2}, 27), rule, True)[0] == "pass"
    assert SD._were(were(1, False, {7: 2}, 12 + SD.BITTEN_DAYS), rule, True) is not None, "never for ever"


@test("cycles are counted from the staging that took, not from the first one refused")
def _():
    s = SF.LongFake()
    p = gauntlet(s, names=["goblins"]).Part("goblins")
    n, real = [0], p.place

    def place(op, args):
        n[0] += 1
        return (None, "a siege is under way", True) if n[0] < 4 else real(op, args)
    p.place = place
    seen, evidence = [], p.evidence

    def look(base):
        seen.append(base["cycles"])
        return evidence(base)
    p.evidence = look
    first = []
    stage = p.stage

    def staged(f):
        first.append(s.cycles())
        return stage(f)
    p.stage = staged
    p.watch()
    assert n[0] == 4 and seen[0] > first[0], (n, first, seen[:1])


@test("a gauntlet refuses at once what only a run of its own sets up, and a second way back")
def _():
    for names in (["first_depot"], ["own_order"], ["hatch"], ["ruler_live"], ["way_back:2"]):
        try:
            SG.checked(names)
        except ValueError:
            continue
        raise AssertionError(names)
    for names in (None, *([k] for k in SG.SETS), ["beast_bait", "beast_prey"], ["beast_drop"], ["beast_choke"], ["cistern_brook"], ["thrower", "archers"]):
        SG.checked(names)


@test("a drill named a second time is a drill, and siege:2 keeps the siege's arguments")
def _():
    s = SF.LongFake()
    g = gauntlet(s, names=["overseer_killed", "overseer_killed:2"])
    done = []
    g.drill = lambda name: done.append(name) or {"name": name, "outcome": "pass", "reasons": ["back"]}
    r = g.run()
    assert done == ["overseer_killed", "overseer_killed:2"] and r["outcome"] == "pass", (done, r["reasons"])
    s = SF.LongFake()
    r = gauntlet(s, names=["siege", "siege:2"]).run()
    assert [a.get("hold") for a in s.siege_args] == ["inside", "inside"], s.siege_args


@test("while the haulers' refuge waits for its second go nothing is carried in by hand")
def _():
    s = SF.LongFake()
    g = gauntlet(s, names=["refuge", "refuge_stocked", "line"])
    g.haulers, asked = True, []

    class Part:
        tick = 0

        def __init__(self, *_a, **_k):
            pass

        def facts(self):
            Part.tick += DAY
            return {"line": {"state": "ready"} if Part.tick > 20 * DAY else {}, "refuge": {}, "year": 1, "tick": Part.tick}

        def hurry(self, what, _day):
            asked.append(what)
    g.Part = Part
    name = g.pick(["refuge_stocked", "line"])
    assert name == "line" and "refuge_stores" not in asked, (name, asked)


@test("an autosave named as the source is never this run's to write or delete")
def _():
    slot = object.__new__(SL.slot_class(SB))
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "autosave 1"
        d.mkdir()
        slot._mark = lambda f: {"copy": f.name, "run_id": "scn-1", "sav": 5}
        slot._stamp = lambda _f: 5
        slot.source = None
        assert slot.writable(d) is True
        slot.source = d
        assert slot.writable(d) is False


@test("the sealed reserve: a beast that is no swimming breaker is void at once, not after 30 days")
def _():
    s = {"swims": True, "breaks": True, "in_lake": True}
    tr = NS(start=0, now=DAY, day=lambda *_a: 1.0, deaths=[], steps={})
    rule = SS.SCENARIOS["reserve_destroyer"]["rule"]
    assert SS._sealed(tr, rule, False, s) is None
    got = SS._sealed(tr, rule, False, {**s, "breaks": False})
    assert got and got[0] == "void", got


@test("the staging check asks for siege:2 with the siege's arguments")
def _():
    asked = []
    slot = NS(ask=lambda op, args=None, dry=False, **_q: asked.append(args) or {"ok": True})
    c = ST.Check(slot, ["siege:2"], {"siege": {"hold": "inside"}}, lambda: 0, lambda _s: None, lambda *_a: None)
    fn = next(getattr(c, n) for n in dir(type(c)) if n in ("ask", "one", "look", "asked"))
    fn("siege:2")
    assert asked and asked[-1].get("hold") == "inside", asked


finish()
