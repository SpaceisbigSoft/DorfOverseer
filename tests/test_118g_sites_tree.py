"""(0.118, g9 sites) The place tree_stair looks for: none was found on fort B in the ninth game or the night after it, and no
refusal said how far it had looked.

    python tests/test_118g_sites_tree.py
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
import test_118_scenes2_waited as WB  # noqa: E402


@test("tree_stair: the search goes on at the next ask where its looks ran out, and begins anew once all were looked at")
def _():
    o = WB.orchard()
    t = o.t
    near = [t({"pos": t({"x": 10 + i, "y": 10, "z": 170}), "dx": 1, "dy": 1, "high": 5}) for i in range(3)]
    far = t({"pos": t({"x": 60, "y": 60, "z": 170}), "dx": 1, "dy": 1, "high": 5})
    o.X.G.folk = lambda: o.ns["LUA"].table_from([t({"pos": t({"x": 10, "y": 10, "z": 170}), "military": t({"squad_id": -1})})])
    o.X.G.trees = lambda: o.ns["LUA"].table_from(near + [far])
    o.X.e.TILES = 45                                 # (two trees of 18 tiles an ask)
    r = o.X.stage("tree_up", None, True)
    assert r.rejected and "2 of 4 trees" in r.error and "the rest at the next ask" in r.error, WB.py(r)
    r = o.X.stage("tree_up", None, True)
    assert r.ok and (r.spot.x, r.spot.z) == (60, 173), WB.py(r)
    o.G.shapes["60,60,173"] = "EMPTY"
    assert o.X.stage("tree_up", None, True).rejected and len(list(o.X.e.LOOKED.keys())) == 0


@test("tree_stair: leaves alone beside the branch: the bench cuts them, on a dry run it does not; a branch with open air goes first")
def _():
    o = WB.orchard()
    for n in ("60,59", "60,61", "59,59", "59,60", "59,61", "61,59", "61,61"):
        o.G.shapes[n + ",172"] = "WALL"
    o.G.shapes["61,60,172"] = "TWIG"
    cut = []

    def snip(x, y, z):
        cut.append((x, y, z))
        o.G.shapes[f"{x},{y},{z}"] = "EMPTY"
    o.X.G.cut = snip
    assert o.X.stage("tree_up", None, True).ok and not cut
    r = o.X.stage("tree_up")
    assert r.ok and cut == [(61, 60, 172)] and o.X.run.scene.cut == 1, (cut, WB.py(r))
    asks = WB.climb(o, 6)
    assert asks[0] == "gates_tree_stair" and WB.judged(o.X, "tree_stair", int(o.now()))[0] == "pass", asks
    o = WB.orchard()
    o.X.G.cut = snip
    assert o.X.stage("tree_up").ok and o.X.run.scene.cut is None and len(cut) == 1


@test("tree_stair: the caverns' trees are none of the bench's: by `subterranean`, as ai-forestry tells them apart")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime()
    n = lua.execute("""local src = ...
        local function tree(z) return {pos = {x = 5, y = 5, z = z}, tree_info = {body_height = 6, dim_x = 3, dim_y = 3}} end
        df = {global = {world = {plants = {all = {tree(130), tree(171)}}}}}
        local real = ipairs
        dfhack = {maps = {getTileFlags = function(x, y, z) return {subterranean = z < 150, outside = false} end}}
        local e = setmetatable({}, {__index = _G}); assert(load(src, 'w', 't', e))()
        local out = e.GAME.trees() return #out * 1000 + out[1].pos.z""", WB.SRC)
    assert n == 1171, n

if __name__ == "__main__":
    finish()
