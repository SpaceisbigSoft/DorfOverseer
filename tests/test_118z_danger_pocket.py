"""(0.118z danger) Between the hatch and the raised bridge with an ordinary enemy near: in the hatch's rest the whole way in stays shut.

    python tests/test_118z_danger_pocket.py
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


@test("a goblin 35 tiles off, he does not come in: at the next try the bridge isn't let down for him; the hatch alone, once a day")
def _():
    E, G, F = pocket(147)
    plain = TR.LUA.eval("function(f) return function() local v, w = f(); for _, d in ipairs(v or {}) do d.great = nil end; return v, w end end")
    F.read_dangers = plain(F.read_dangers)
    assert E.open_entrance(1).ok and TB.up(G)
    G.advance(400)
    assert F.ST.pulse is None and TB._g["shut"](G)
    r = E.open_entrance(1)
    assert not r.ok and r.waiting, dict(r)
    for _ in range(60):                 # (its waiter goes on by itself: the hatch once a day, the bridge never)
        G.advance(50)
        assert TB.up(G), [x.text for x in F.ST.log.values()]
    n = sum("only the hatch" in str(x.text) for x in F.ST.log.values())
    assert 2 <= n <= 4, n


finish()
