"""(0.118v bench) A gauntlet goes on after what broke: a command that broke costs its own part, a game that broke while a building
was waited for or that hangs is opened again from the last save, and so is one whose first new start failed.

    python tests/test_118v_bench_goes_on.py
"""
from __future__ import annotations

import sys

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import scenario_bench as SB  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402


def gauntlet(slot, **kw):
    g = SG.Gauntlet(SB, slot, clock=slot.clock, sleep=slot.sleep, log=lambda *_a: None, **kw)
    return g, g.run()


def outcomes(r) -> dict:
    return {p["name"]: p["outcome"] for p in r["parts"]}


class Slot(SF.LongFake):
    """`breaks`: {op: how many askings of it raise}; `gone`: the game is away until it is opened again."""
    breaks: dict = {}
    gone = False
    bad_starts = 0

    def begin_part(self, name):
        keep = {k: getattr(self, k) for k in ("breaks", "gone", "bad_starts")}
        super().begin_part(name)
        self.__dict__.update(keep)

    def ask(self, op, **q):
        if not q.get("dry") and self.breaks.get(op):
            self.breaks[op] -= 1
            raise TimeoutError(f"{op}: no answer in 10 s")
        if self.gone:
            raise ConnectionError("nobody answers")
        return super().ask(op, **q)

    def game_ok(self):
        return not self.gone

    def reload(self, folder, step=None):
        super().reload(folder, step)
        if self.bad_starts:
            self.bad_starts -= 1
            raise SB.Void("the game did not reach its title screen in 300 s")
        self.gone = False


@test("a staging that gets no answer in time is that part's void, not the end of the gauntlet; it has its second go")
def _():
    s = Slot()
    s.breaks = {"ambush": 1}
    _g, r = gauntlet(s, names=["goblins", "ambush", "were_inside"])
    assert outcomes(r) == {"goblins": "pass", "ambush": "pass", "were_inside": "pass"}, (r["reasons"], outcomes(r))
    row = next(p for p in r["parts"] if p["name"] == "ambush")
    assert row["first_go"]["outcome"] == "void" and "TimeoutError" in row["first_go"]["reasons"][0], row["first_go"]


@test("a save that breaks before a part costs that part's go alone")
def _():
    s = Slot()
    real, bad = s.save_now, [1]

    def save_now(label):
        if "ambush" in label and bad:
            bad.pop()
            raise OSError("the disk is full")
        return real(label)
    s.save_now = save_now
    _g, r = gauntlet(s, names=["goblins", "ambush"])
    assert outcomes(r) == {"goblins": "pass", "ambush": "pass"}, (r["reasons"], outcomes(r))


@test("the game breaks between two parts, while a building is waited for: opened again from the last save, the rest is played")
def _():
    s = Slot()
    g = SG.Gauntlet(SB, s, clock=s.clock, sleep=s.sleep, log=lambda *_a: None, names=["goblins", "ambush"])
    real, bad = g.pick, [1]

    def pick(todo):
        if g.rows and bad:
            bad.pop()
            s.gone = True
            g.away = [1]
            raise SB.Void("no facts from the game for 240 s")
        return real(todo)
    g.pick = pick
    r = g.run()
    assert outcomes(r) == {"goblins": "pass", "ambush": "pass"} and len(s.reloaded) == 1, (r["reasons"], outcomes(r), s.reloaded)


@test("what breaks between two parts again and again ends the game: never for ever")
def _():
    s = Slot()
    g = SG.Gauntlet(SB, s, clock=s.clock, sleep=s.sleep, log=lambda *_a: None, names=["goblins"])
    n = []

    def pick(_todo):
        n.append(1)
        raise SB.Void("no cycle")
    g.pick = pick
    r = g.run()
    assert r["outcome"] == "void" and "no cycle" in r["reasons"][0] and len(n) == SG.BETWEEN_MAX + 1, (r["reasons"], n)


@test("a game that hangs is opened again: the parts after it are played in a game that runs")
def _():
    for stuck in ("the game stood still for 720 s", "no facts from the game for 900 s (no answer)"):
        s, hung = Slot(), [1]
        real = s.ask

        def ask(op, _real=real, _hung=hung, _s=s, _why=stuck, **q):
            if op == "ambush" and not q.get("dry") and _hung:
                _hung.pop()
                raise SB.Stuck(_why)
            return _real(op, **q)
        s.ask = ask
        _g, r = gauntlet(s, names=["goblins", "ambush", "were_inside"])
        assert len(s.reloaded) == 1 and set(outcomes(r).values()) == {"pass"}, (s.reloaded, r["reasons"], outcomes(r))


@test("the bench's own look calls it so: no facts, or a date that stands")
def _():
    for script in ("blind", "still"):
        s = SF.LongFake()
        p = SG.Gauntlet(SB, s, clock=s.clock, sleep=s.sleep, log=lambda *_a: None, names=["goblins"]).Part("smoke")
        f = s.ask("watch", units=[])
        p.slot = type("S", (), {"ai_alive": lambda _s: True, "rundir": None,
                                "ask": lambda _s, op, **q: {"ok": False, "error": "away"} if script == "blind" else f})()
        try:
            for _i in range(1000):
                p.facts()
                s.sleep(3)
            raise AssertionError("never told")
        except SB.Stuck:
            pass


@test("a new start that fails is tried again, and no more often than the game may be opened again")
def _():
    for bad, played in ((1, True), (9, False)):
        s = Slot()
        s.bad_starts = bad
        real, broke = s.ask, [1]

        def ask(op, _s=s, _real=real, _broke=broke, **q):
            if op == "ambush" and not q.get("dry") and _broke:
                _broke.pop()
                _s.gone = True
            return _real(op, **q)
        s.ask = ask
        _g, r = gauntlet(s, names=["goblins", "ambush"])
        assert (outcomes(r).get("ambush") == "pass") is played, (bad, r["reasons"], outcomes(r))
        assert len(s.reloaded) == (2 if played else 3), s.reloaded
        assert played or "could not be opened again" in r["reasons"][0], r["reasons"]


@test("one whose building was not ready in all its days waits a third of them on its second go, not all of them again")
def _():
    s = SF.LongFake(plays={"line": "void"})
    seen, real = [], SB.Play.moment

    def moment(self, f):
        seen.append(self.sc["when"].get("days"))
        raise SB.Void(f"the line was not ready in {seen[-1]} days (none): nothing was tested")
    SB.Play.moment = moment
    try:
        gauntlet(s, names=["line"])
    finally:
        SB.Play.moment = real
    assert seen == [168, 56], seen


finish()
