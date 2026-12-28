"""(0.118y, gates) Shut in between the hatch and the raised bridge: the hatch alone opens for them.

Bench 26 Dec (scn-20261226154429-00aa, scn-20261226040509-1b55): the mayor and an armorer at x110 y149, between the hatch
(x108) and the gatehouse's raised bridge (x112), for five days: "a great danger is 47 tiles from this entrance".

    python tests/test_118y_gates_pocket.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
need = need_lua
import test_109_shutout_replay as TR  # noqa: E402
harness.finish = finish
t, TB = TR.t, TR.TB


def pocket(beast_x=159, x=110):
    E, G, F, env = TR.stage()
    G.citizens[1].pos = t({"x": x, "y": 149, "z": 171})
    G.units[1].pos = t({"x": beast_x, "y": 149, "z": 171})
    return E, G, F


@test("a great danger 47 tiles off: the hatch opens, the bridge stays up; he is in, the hatch shuts")
def _():
    E, G, F = pocket()
    r = E.open_entrance(1)
    assert r.ok and r.brief, dict(r)
    assert TB.up(G) and not TB._g["shut"](G)
    G.advance(20)
    assert F.ST.pulse and F.ST.pulse.phase == "open" and TB.up(G), [x.text for x in F.ST.log.values()]
    G.citizens[1].pos = t({"x": 100, "y": 100, "z": 170})
    G.advance(60)
    assert F.ST.pulse is None and TB.up(G) and TB._g["shut"](G)
    assert "1 came in" in list(F.ST.log.values())[-1].text and E.GATES.closed[1]


@test("he does not come: shut after its time, and the old rule stands for a day")
def _():
    E, G, F = pocket()
    assert E.open_entrance(1).ok
    G.advance(700)
    assert F.ST.pulse is None and TB.up(G) and TB._g["shut"](G)
    r = E.open_entrance(1)
    assert not r.ok and r.great_needs, dict(r)


@test("one before the bridge, or the danger 10 tiles off: refused as before")
def _():
    for bx, x in ((159, 115), (122, 110)):
        E, G, F = pocket(bx, x)
        r = E.open_entrance(1)
        assert not r.ok and TB.up(G) and TB._g["shut"](G), (bx, x, dict(r))


@test("a flier may come down into it: refused as before")
def _():
    E, G, F = pocket()
    G.units[1].enemy.caste_flags.FLIER = True
    r = E.open_entrance(1)
    assert not r.ok and TB._g["shut"](G), dict(r)


@test("the danger comes to the hatch's 12 tiles while it is open: shut at the next look")
def _():
    E, G, F = pocket()
    assert E.open_entrance(1).ok
    G.units[1].pos.x = 121
    G.advance(30)
    assert TB._g["shut"](G) and TB.up(G)


finish()
