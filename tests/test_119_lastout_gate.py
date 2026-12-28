"""(0.119) The gates opened for the last way out: with every civilian in the shelter nobody would walk to the lever, so it is pulled
at once; an ordinary opening leaves it to a dwarf as before, and so does the next one after the watcher is armed again.

    python tests/test_119_lastout_gate.py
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
    import test_1063_gate as R  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)


def rig():
    """The gate shut by the AI, every dwarf inside; act_open_gates as the bridge has it."""
    E, G, _f = R.rig(armed=True)
    G.citizens[1] = None
    G.citizens[1], G.citizens[2] = G.citizens[2], None
    src = (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    at = src.index("function act_open_gates(a)")
    R.LUA.globals().reqscript_was = R.LUA.globals().reqscript
    act = R.LUA.eval("function(src, E) local env = {reqscript = function() return E end} "
                     "assert(load(src, 'act', 't', env))() return env.act_open_gates end")(src[at:src.index("\nend", at) + 4], E)
    return E, G, act


@test("at_once: the bridge's lever pulled with nobody walking to it; it comes down")
def _():
    E, G, act = rig()
    act(R.t({"type": "open_gates", "at_once": True}))
    now, queued = R.pulls(G)
    assert 105 in now and 105 not in queued, (now, queued)
    assert E.GATES.out_now is True


@test("an ordinary opening: a dwarf's pull as before; armed again, the word is forgotten")
def _():
    E, G, act = rig()
    act(R.t({"type": "open_gates"}))
    now, queued = R.pulls(G)
    assert 105 not in now and 105 in queued, (now, queued)
    E, G, act = rig()
    act(R.t({"type": "open_gates", "at_once": True}))
    E.arm()
    assert not E.GATES.out_now


finish()
