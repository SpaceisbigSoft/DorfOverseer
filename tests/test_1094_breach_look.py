"""(0.109.4) The bench's `siege`, hold=inside, after its first two runs (24 Dec 2026): an army that asks for a
parley waits at the map's edge; a breach over between two of the AI's reports is not one it overlooked.

    python tests/test_1094_breach_look.py
"""
from __future__ import annotations

from harness import finish, need_lua, test

import test_1092_real_siege as RS

DAY = RS.DAY


def held(breach=None, **more):
    """The made-up siege with the hold; `breach`: what the game's side adds to its breach."""
    def f(g, day):
        if not g:
            return
        g["hold"] = {"what": "inside", "refused": 41}
        g.update({k: v(g, day) if callable(v) else v for k, v in more.items()})
        if breach is None:
            g.pop("breach", None)
        elif g.get("breach"):
            g["breach"].update(ordered=None, cleared=g["breach"]["tick"] + 96, most=3, **breach)
            g["inside"] = 0
    return f


@test("a breach of 96 ticks with no report of the AI's in it: void, told as untested, not 'did not see', and only at the siege's end")
def _():
    got = RS.run(30, told=(), change=held({"longest": 96}))
    assert got[0] == "void" and "BREACHED on day 9.0" in got[1][0] and "untested" in got[1][0] and "96 ticks" in got[1][0], got
    assert "variant hold=inside" in got[1][0]
    assert RS.run(30, told=(9.3,), change=held({"longest": 96}))[0] == "pass", "told all the same: seen"


@test("a report while one was inside, and nothing told: a fail as before; so is a breach of days with no report, or an older copy's facts")
def _():
    zero = {}

    def looked(g, day):
        held({"longest": 400})(g, day)
        if g.get("breach"):
            zero["at"] = g["breach"]["looked"] = g["breach"]["tick"] + 200
    got = RS.run(30, told=(), change=looked)
    assert got[0] == "fail" and "did not see" in got[1][0] and "look at the fort on day 9.17" in got[1][0], got
    assert RS.run(30, told=(9.3,), change=looked)[0] == "pass"
    for b in ({"longest": 1300}, {}):
        got = RS.run(30, told=(), change=held(b))
        assert got[0] == "fail" and "did not see" in got[1][0], (b, got)


@test("an army that asks for a parley: void after two days, named; not in the plain siege, nor once one is inside or it stops asking")
def _():
    talk = lambda g, day: g["since"] + 6 * DAY if day >= 6 else None  # noqa: E731
    got = RS.run(8.5, change=held(parley=talk))
    assert got and got[0] == "void" and "asks for a parley" in got[1][0] and got[1][0].startswith("variant hold=inside"), got
    got = RS.run(30, change=held({"longest": 96}, parley=lambda g, day: talk(g, day) if day < 7 else None))
    assert "parley" not in got[1][0], got

    def plain(g, day):
        g.pop("breach", None)
        if day >= 6:
            g["parley"] = talk(g, day)
    got = RS.run(30, change=plain)
    assert "the fort HELD" in got[1][0], got


@test("Lua: the parley is DF's own flag while it stands; `looked` only for a report between two looks with one inside; the longest stretch")
def _():
    need_lua()
    lua, W, stage, _kill, _held = RS.hold_world()
    assert stage(hold="inside")["ok"]
    W.invade(True)
    v = W.plot.invasions.list[0]
    u = W.unit(1, 2, 1)
    W.run(100)
    assert "parley" not in RS.py(W.env.facts())
    v.flags.want_parley = True
    W.run(200)
    at = RS.py(W.env.facts())["parley"]
    W.run(200)
    assert RS.py(W.env.facts())["parley"] == at, "since when, kept"
    v.flags.want_parley = False
    W.run(100)
    assert "parley" not in RS.py(W.env.facts())

    G = W.gates.GATES
    G.brain_tick = W.tick                       # (a report before anybody was in)
    u.pos.x = 500
    W.run(100)
    u.pos.x = 1
    W.run(100)
    b = RS.py(W.env.facts())["breach"]
    assert "looked" not in b and b["longest"] == 0 and b["cleared"], b
    G.brain_tick = W.tick                       # (nobody in: nor does this one count)
    W.run(100)
    u.pos.x = 500
    W.run(200)
    b = RS.py(W.env.facts())["breach"]
    assert "looked" not in b and b["longest"] == 100, b
    G.brain_tick = W.tick + 50
    W.run(100)
    b = RS.py(W.env.facts())["breach"]
    assert b["looked"] == G.brain_tick and b["longest"] == 200, b


if __name__ == "__main__":
    finish()
