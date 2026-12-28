"""(0.119 cross-check) The passage's door behind the depot's gate, locked at an alarm while the bridge is not up yet: it was
unlocked when the gates' map went (a load in a siege, a gate broken down), and stood open till the brain asked for a new scan.

    python tests/test_119_cdanger_depot_door.py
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
    import test_109_depot as D  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)


def alarmed():
    lua, B, W, P = D.world()
    D.until("lower")
    D.act()
    P.work()
    d = B.deep_depot_data()
    P.dangers = lua.eval("{{id = 9, invader = true, pos = {x = 1, y = 1, z = 80}}}")
    e = next(e for e in P.G.GATES.entrances.values() if e.deep_road)
    P.G.GATES.closed = lua.table_from({e.id: True})          # shut for the watcher, the bridge still down
    P.env.guard()
    assert P.breach()[0] is False
    return lua, P, d


def locked(P, d):
    return bool(P.env.look_at(d.door).b.door_flags.forbidden)


@test("the map gone in the siege: the door stays locked, but for a dwarf in the hall; mapped or the siege over: open again")
def _():
    lua, P, d = alarmed()
    P.G.GATES.scanned = False
    P.env.guard()
    assert locked(P, d) and P.breach()[0] is False, "nobody walks in while the map is unread"
    was = P.citizens[1].pos
    P.citizens[1].pos = d.depot
    P.env.guard()
    assert not locked(P, d), "one of ours in the hall is let in"
    P.citizens[1].pos = was
    P.G.GATES.closed = lua.table()
    P.G.GATES.scanned = True
    P.env.guard()
    assert not locked(P, d), "mapped, and its gate not shut: open"


@test("the map gone and the siege over: nobody is shut out for good")
def _():
    lua, P, d = alarmed()
    P.G.GATES.scanned = False
    P.G.GATES.armed = False
    P.env.guard()
    assert locked(P, d)
    P.dangers = lua.table()
    P.env.guard()
    assert not locked(P, d)


finish()
