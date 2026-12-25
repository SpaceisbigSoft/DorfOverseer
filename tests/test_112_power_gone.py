"""(0.112, 8.1 to 8.3) The overseer gone at any stage of a water work, and a step broken off in the middle: each ends safe
(what safe is: tests/test_112_power_harm.py).

    python tests/test_112_power_gone.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
import power_world as P  # noqa: E402
from test_112_power_harm import MAKE, gate_state, go, unsafe  # noqa: E402


@test("the overseer killed at any stage and gone for forty days: the game goes on without it, nothing gets out; back again, the work ends")
def _():
    for kind, make in MAKE.items():
        for gone_at in (("filling", "done") if kind != "irrigation" else ("filling",)):
            g = make()
            away = {}

            def note(d, stage, away=away, gone_at=gone_at):
                if stage == gone_at:
                    away.setdefault("from", d)
            seen = go(g, kind, 110, note, lambda d, away=away: "from" not in away or d - away["from"] in (0,) or d - away["from"] > 40)
            assert "from" in away and seen[-1] in ("done", "held"), (kind, gone_at, seen)


@test("a step broken off at any of the game's hands: the next steps end the work, or give it up with its gate shut")
def _():
    for kind, make in MAKE.items():
        g = make()
        g.W.arm()
        go(g, kind, 60, linger=0)
        total = g.W.calls
        assert total > 10, (kind, total)
        for n in range(2, total + 1, max(1, total // 4)):
            g = make()
            g.W.arm()
            g.W.kill = n
            seen = go(g, kind, 90, linger=0)
            assert g.W.killed, (kind, n)
            assert seen[-1] in ("done", "held"), (kind, n, g.W.killed, seen, g.wk(kind).stage)
            assert seen[-1] == "done" or gate_state(g, kind) in ("closed", None), (kind, n, g.W.killed, g.wk(kind).why)


@test("the power's steps broken off or left alone for forty days with its gear engaged: the reservoir full, no drop over it")
def _():
    g = P.stack(3)
    g.run("pump", days=60)
    g.W.arm()
    g.W.kill = g.W.calls + 14
    for _ in range(90):
        try:
            r = g.step("power", source="wheel")
        except Exception as e:  # noqa: BLE001
            assert "killed in" in str(e), e
        g.W.work()
        g.W.advance(300)
        if g.wk("power") is not None and g.wk("power").stage in ("running", "held"):
            break
    assert g.W.killed and g.wk("power").stage == "running", (g.W.killed, g.wk("power").stage, dict(r))
    for _ in range(10):
        g.W.advance(4800)
        assert not unsafe(g, "pump")


if __name__ == "__main__":
    finish()
