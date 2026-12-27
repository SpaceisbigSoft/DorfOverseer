"""(0.118, g9 sites) The place cistern_brook looks for: none was found on fort B in the ninth game or the night after it, and no
refusal said how far it had looked.

    python tests/test_118g_sites_brook.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
import test_118_scenes2_brook as KB  # noqa: E402


@test("cistern_brook: no rock by the busiest level: the bed is laid by another level of the fort's")
def _():
    f = KB.Fort()
    try:
        seen = KB.BL.execute("""local W = ...; local n = {}; for _, c in ipairs(W.citizens) do n[c.z] = (n[c.z] or 0) + 1 end
            local z, m; for k, v in pairs(n) do if not m or v > m then z, m = k, v end end return z""", KB.BW)
        G = f.X.G
        old, up = G.tile, int(seen) + 20
        G.folk = lambda: KB.BL.execute("""local W, up = ...; local o = {}; for _, c in ipairs(W.citizens) do o[#o+1] = c end
            for i = 1, #W.citizens + 3 do o[#o+1] = {x = o[1].x, y = o[1].y, z = up} end return o""", KB.BW, up)
        G.tile = lambda x, y, z: KB.T({"shape": "EMPTY", "material": "AIR"}) if z >= up - 1 else old(x, y, z)
        r = f.X.stage(True)
        assert r.ok and r.spot.z < up - 1, dict(r)
    finally:
        f.end()


@test("cistern_brook: a cistern the fort began itself, still being dug, is set aside on the copy; one that holds or lets in water is not")
def _():
    f = KB.Fort()
    try:
        G, gone, marks = f.X.G, [], []
        plan = KB.BL.execute("""return {source = 'cavern lake', well = {x = 5, y = 5, z = 80}, cistern = {x1 = 3, x2 = 7, y1 = 3, y2 = 7, z = 79}, intake_z = 79,
            tunnel_path = {{x = 8, y = 5}, {x = 9, y = 5}, {x = 10, y = 5}}}""")
        G.data = lambda: None if gone else KB.T({"stage": stage, "plan": plan})
        G.retire = lambda why: gone.append(why) or KB.T({"ok": True})
        G.unmark = lambda l: marks.extend((c.x, c.y, c.z) for c in l.values())
        for stage in ("filling", "done", "building"):
            r = f.X.stage()
            assert r.rejected and f"under way already ({stage})" in r.error and not gone, dict(r)
        stage = "digging"
        assert f.X.stage(True).ok and not gone
        assert f.X.stage().ok and gone == ["set aside by the bench"] and (9, 5, 79) in marks and (10, 5, 79) not in marks, (gone, marks)
    finally:
        f.end()

if __name__ == "__main__":
    finish()
