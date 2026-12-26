"""(0.118, scenes2) The works' bench: a moat from another bank than the survey's.

    python tests/test_118_scenes2_works.py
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
import test_111_brook_bench as BB  # noqa: E402


@test("works_moat_banks: the pool lies as a river's bed; without the switch the moat is refused there, with it dug from another bank, filled, leaked, shut")
def _():
    b = BB.Bench("moat")
    b.g.lua.execute("""local env = ...; env.W.b.df.tiletype.RiverN = 'RiverN'
        local set = env.W.set
        env.W.set = function(x, y, z, t) if t.shape == nil and t.depth == nil then t.shape, t.material = 'FLOOR', 'RIVER' end set(x, y, z, t) end""", b.g.env)
    start = b.W.tick
    r = b.stage(kind="moat", leak="after", banks=True)
    assert r.ok, dict(r)
    w = b.g.wk("moat")
    river = w.plan.river
    assert b.g.env.T(river.x, river.y, river.z).material == "RIVER"
    f = b.play("moat", 40, lambda f: f.leak and f.leak.shut_at, banks=True)
    assert f.stages.done and f.leak and f.leak.shut_at, BB.plain(f)
    out, why = BB.verdict("works_moat_banks", b, start)
    assert out == "pass", why


@test("a survey that names a tile the channel gets to is no test of the banks: such a place is passed over")
def _():
    b = BB.Bench("moat")
    seen = []
    real = b.g.env.step

    def step(kind, opts):
        seen.append(opts.banks)
        return real(kind, opts)
    b.g.env.step = step
    b.stage(True, kind="moat", banks=True)
    assert True in seen and None in seen, seen
    b.g.env.step = lambda kind, opts: b.g.t(ok=True, plan=b.g.t(dig=b.g.rows([])))
    r = b.stage(True, kind="moat", banks=True)
    assert r.rejected and "will do there" in r.error, dict(r)


if __name__ == "__main__":
    finish()
