"""(0.118, ninth game) works_magma stood 60 days at 'linking': the hatch over the stair to its floodgate was locked before the
mechanic had linked it, and that stair is the only way down.

    python tests/test_118g_lever_hatch.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, test  # noqa: E402

sys.argv = sys.argv[:1]
import test_waterworks as W0  # noqa: E402  (its fake map; its own tests run with it)


def linking():
    env, W = W0.magma_world()
    free = []
    env.unlock_hatch = free.append
    linked = env.is_linked
    env.is_linked = lambda *a: False
    env.link_pending = lambda *a: True
    W0.step(env, "magma", shop="MagmaForge")
    p = W.saved["ai-overseer/waterworks"].works["magma:MagmaForge"].plan
    W0.step(env, "magma", shop="MagmaForge")
    W.dig_all(p.dig)
    W0.step(env, "magma", shop="MagmaForge")
    W.build_all()
    assert W0.step(env, "magma", shop="MagmaForge").stage == "linking"
    return env, W, p, free, linked


@test("the pit's hatch stays open while its floodgate waits for the mechanic, and is locked once it is linked and he is out")
def _():
    env, W, p, free, linked = linking()
    assert W.locked is None and free, (W.locked, free)
    r = W0.step(env, "magma", shop="MagmaForge")
    assert r.waiting and W.locked is None, dict(r)
    env.is_linked = linked
    home = W.citizens
    W.citizens = W0.L(W0.T(x=p.gate.x, y=p.gate.y, z=p.gate.z))
    r = W0.step(env, "magma", shop="MagmaForge")
    assert r.waiting and "under its hatch" in r.error and W.locked is None, dict(r)
    W.citizens = home
    assert W0.step(env, "magma", shop="MagmaForge").stage == "filling" and W.locked is not None


@test("a hatch an older bridge locked at this stage is opened again, once")
def _():
    env, W, p, free, linked = linking()
    free.clear()
    W0.step(env, "magma", shop="MagmaForge")
    assert len(free) == 1, free
    W0.step(env, "magma", shop="MagmaForge")
    assert len(free) == 1, free


finish()
