"""(0.111) `seal_keep` by its facts: asked for 25 times in 32 days in the game of 25 Dec, each time to hear the same.

    python tests/test_111_cavern_seal_keep.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402

DAY = 1200


@test("planner: 32 days of one unchanged seal are one call; a door found open, another beast, a plan the game dropped: one more each")
def _():
    from test_110_beasts_seal import Ctx, ask, fort
    import planner_seal_proof as S
    ctx, calls = Ctx(), []

    def day(n, kept=True, state="built", more=()):
        sec = {"on": True, "sealed": True, "walls": 0, "built": 0, "kept": kept or None,
               "rows": [{"door": 848, "state": state, "why": "a building stands beside it"}]}
        s = fort(sec, tick=n * DAY)
        s["deep"]["unseen"] += list(more)
        got, _n = ask(S.keep_rule, s, ctx)
        for a in got:
            S.record(a, {"ok": True}, ctx.memory, n * DAY)
        calls.append(len(got))

    day(0, kept=False)
    for n in range(1, 32):
        day(n)
    assert sum(calls) == 1, calls
    day(32, state="open")
    day(33, state="open")                                        # (open: until it is shut)
    day(34)
    assert calls[32:] == [1, 1, 1], calls[32:]
    other = {"id": 9, "name": "Kol", "kind": "forgotten beast", "layer": "Cavern1"}
    day(35, more=[other])
    day(36, more=[other])
    day(37, more=[other], kept=False)
    assert calls[35:] == [1, 0, 1], calls[35:]


@test("planner: a seal_keep the game did not do is asked for again")
def _():
    from test_110_beasts_seal import Ctx, ask, fort
    import planner_seal_proof as S
    ctx = Ctx()
    sec = {"on": True, "sealed": True, "walls": 0, "built": 0, "kept": True, "rows": []}
    for reply in ({"ok": False}, {"ok": None}, {"ok": True}):
        got, _n = ask(S.keep_rule, fort(sec), ctx)
        assert got, reply
        S.record(got[0], reply, ctx.memory, 1)
    assert not ask(S.keep_rule, fort(sec), ctx)[0]


@test("lua: the report keeps the plan seal_keep gave fresh and the watcher running; no report for three days, or another's plan: not kept")
def _():
    need_lua()
    from test_110_beasts_seal import World
    w = World()
    assert w.F.report().kept is None
    w.F.act_keep(w.lua.table_from({"on": True, "z1": 1, "z2": 9}))
    t0 = w.G.t
    for n in range(1, 40):
        w.G.t = t0 + n * DAY
        assert w.F.report().kept is True, n
        assert w.G.td.seal_plan.tick == w.G.t
    assert w.G.starts == 40
    w.G.t = w.G.t + 3 * DAY + 1                                    # (no brain: stale, as before)
    assert w.F.report().kept is None and w.G.td.seal_plan.tick < w.G.t - 3 * DAY
    w.F.act_keep(w.lua.table_from({"on": True}))
    assert w.F.report().kept is True
    w.G.td.seal_plan.kept = None                                   # (a new seal call's plan: seal_keep gives it its fields)
    assert w.F.report().kept is None


if __name__ == "__main__":
    finish()
