"""(0.117, waterscenes) The reserve and the works on drawn maps: what could flood, burn or shut somebody in, and the bench's digging.

    python tests/test_117_waterscenes_works.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tools", ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
sys.argv = sys.argv[:1]
import test_110_water_reserve as WR  # noqa: E402
import test_111_brook_bench as BB  # noqa: E402
import test_111_reserve_seal as RS  # noqa: E402
import planner_lake_cistern as PL  # noqa: E402

UNDO = r"""
local R, G = ...
local old = R.reqscript
R.reqscript = function(n)
  if n ~= 'ai-waterworks' then return old(n) end
  return {undesignate = function(l) for _, c in ipairs(l) do G.orders[c.x .. ',' .. c.y .. ',' .. c.z] = nil end end, cancel_dig_jobs = function() end,
          wake_flow = function(x, y, z) G.woken = x .. ',' .. y .. ',' .. z end}
end
"""


def rig(until):
    R, G, bed, U, p = WR.rig()
    bed.lua.execute(UNDO, R, G)
    WR.on(R, G, bed, until)
    return R, G, bed, U, p


@test("the reserve's tunnel is dug at once with nobody behind its gate: the gate shut at the first water would hold a miner there")
def _():
    R, G, bed, U, p = rig("tunnel")
    far = list(p.tunnel.values())[1:-1]
    G.units = bed.lua.table_from([bed.lua.table_from({"x": far[0].x, "y": far[0].y, "z": p.zr})])
    r = WR.step(R, bed)
    assert "behind its gate" in r.error and all(WR.shape(bed, c, p.zr) == "WALL" for c in far), dict(r)
    G.units = bed.lua.table_from([])
    WR.step(R, bed)
    assert all(WR.shape(bed, c, p.zr) == "FLOOR" for c in far) and not list(G.orders.keys())
    assert WR.shape(bed, p.plug, p.zr) == "WALL"


@test("a plug DFHack does not dig is never left marked for a miner; dug, the lake's own block is woken")
def _():
    R, G, bed, U, p = rig("plug")
    G.nodignow = True
    r = WR.step(R, bed)
    assert "did not dig its plug" in r.error and not list(G.orders.keys()), (dict(r), list(G.orders.keys()))
    G.nodignow = None
    WR.step(R, bed)
    assert WR.stat(R).stage == "filling" and G.woken == f"{p.plug.x},{p.plug.y},{p.zr}"


@test("switched off with its gate gone and no wall up: its well is closed, not 'its gate is shut'; the brain asks for it")
def _():
    R, G, bed, U, p = rig("filling")
    G.blds[f"{p.gate.x},{p.gate.y},{p.zr}"] = None
    r = WR.step(R, bed, close=True)
    assert r.ok and r.stage == "capping", dict(r)

    def asked(**row):
        out = []
        PL.reserve_off({"lake_cistern": row}, None, out, [])
        return [q.action for q in out]
    close = [{"type": "lake_cistern", "close": True}]
    assert asked(stage="done", gate="none", depth=6) == close and asked(stage="done", gate="none", depth=6, sealed=True) == []
    assert asked(stage="done", gate="shut", depth=6) == []


@test("the bench's hurry digs what the reserve has marked, over its own keep-off, and leaves its plug and buildings alone")
def _():
    R, G, bed, U, p = WR.rig()
    lua = bed.lua
    env = lua.eval("setmetatable({}, {__index = _G})")
    lua.execute("""local e, R, U, G = ...
      U.dig_forbidden = function(x, y, z) for _, q in pairs(U.KEEP_OFF) do if q.tiles[x .. ',' .. y .. ',' .. z] then return q.why end end end
      e.reqscript = function(n) return n == 'ai-lake-cistern' and R or U end""", env, R, U, G)
    lua.execute("local s, e = ...; assert(load(s, 'h', 't', e))()", (ROOT / "lua/ai-scenario-hurry.lua").read_text(encoding="utf-8"), env)
    lua.execute("""local H, G, W = ...
      H.jobs = function() return {} end
      H.folk = function() return {} end
      H.info = function(p) return W.peek(p.x, p.y, p.z) end
      H.marked = function(p) return G.orders[p.x .. ',' .. p.y .. ',' .. p.z] ~= nil end
      H.run = function(n, p) local o = G.orders[p.x .. ',' .. p.y .. ',' .. p.z]; if o then G.dig(o) end end""", env.GAME, G, bed.W)
    n = len(list(G.orders.keys()))
    r = env.stage(lua.table_from({"what": "reserve", "clear": True}), False, None)
    assert n > 50 and r.dug >= n - 1 and not list(G.orders.keys()) and U.KEEP_OFF["lake_cistern"], (n, dict(r))
    assert WR.shape(bed, p.plug, p.zr) == "WALL" and not list(G.blds.keys())
    WR.stat(R).stage = "filling"
    assert not list(env.tiles("reserve").keys())


@test("the works' bench digs a tile whose mark DF has made a job of, and no hole under somebody")
def _():
    b = BB.Bench()
    lua, W = b.g.lua, b.W
    dug = []
    w = lua.table_from({"T": lambda *a: lua.table_from({"shape": "WALL"}), "job_on": lambda x, y, z: x == 1, "dig_now": lambda x, y, z: dug.append((x, y, z)),
                        "citizens": lambda: lua.table_from([lua.table_from({"x": 1, "y": 9, "z": 5})])})
    for x, y, text in ((1, 1, "d"), (2, 1, "d"), (1, 9, "h"), (1, 8, "h")):
        b.b.dig_quick(w, lua.table_from({"x": x, "y": y, "z": 5, "text": text}))
    assert dug == [(1, 1, 5), (1, 8, 5)], dug


@test("a leak while the workshops are built over the magma: the watcher shuts the gate (it looked at nothing then)")
def _():
    b, _start = BB.hall()
    BB.play_hall(b, 60, lambda f: f.stage == "finishing")
    w = b.g.wk("")
    assert w.stage == "finishing" and b.W.gate()[0].closed is False, w.stage
    gx, gy = w.plan.gate.x, w.plan.gate.y
    c = b.b.leak_tile(b.g.env, w.plan)
    b.g.set(c.x, c.y, c.z, shape="FLOOR")
    b.W.advance(600)
    assert w.stage == "held" and "liquid got out" in w.why and b.W.gate()[0].closed is True, (gx, gy, w.stage, w.why)


@test("the gate test never opens the gate again onto a leak")
def _():
    b = BB.Bench("moat")
    assert b.stage(kind="moat").ok
    b.play("moat", 40, lambda f: b.g.wk("moat").gate_test and b.g.wk("moat").stage == "done" and f.gate == "closed", watch=False)
    w = b.g.wk("moat")
    assert w.gate_test and b.W.gate()[0].closed, (w.stage, w.gate_test)
    old = b.g.env.T
    c = b.b.leak_tile(b.g.env, w.plan)
    b.g.set(c.x, c.y, c.z, shape="FLOOR")
    b.W.advance(400)
    assert old(c.x, c.y, c.z).liquid
    r = b.g.step("moat", watch=False)
    assert not r.opening and "liquid got out" in r.error, dict(r)
    b.W.advance(400)
    assert w.stage == "held" and b.W.gate()[0].closed is True, (w.stage, w.why)


@test("a boulder on the open gate before the plug is dug is moved off, and a gate that never shuts gives the work up")
def _():
    for stuck in (False, True):
        g = BB.B.pond()
        g.run("irrigation", days=60, until=("filling",))
        w, gate = g.wk("irrigation"), g.W.gate()[0]
        cleared = []
        g.env.gate_clear = lambda p: cleared.append(1) or 1
        real = g.env.gate_state
        g.env.gate_state = lambda x: "open" if stuck or not cleared else real(x)
        g.step("irrigation")
        assert not cleared and w.jam_from
        g.W.advance(1200)
        g.step("irrigation")
        assert cleared and gate is not None
        for _ in range(20 if stuck else 2):
            g.W.advance(1200)
            g.step("irrigation")
        assert (w.stage == "held" and "did not shut" in w.why) if stuck else w.jam_from is None, (stuck, w.stage, w.why)


@test("a magma work's piece called off is placed again; an emergency stop of the pump stack lets its power go too")
def _():
    src = (ROOT / "lua/ai-waterworks-steps.lua").read_text(encoding="utf-8")
    b, _start = BB.hall()
    BB.play_hall(b, 60, lambda f: f.stage == "building")
    w = b.g.wk("")
    assert w.stage == "building"
    k = f"{w.plan.gate.x},{w.plan.gate.y},{w.plan.gate.z}"
    for q in list(b.W.buildings.keys()):
        if b.W.buildings[q].x == w.plan.gate.x and b.W.buildings[q].y == w.plan.gate.y and b.W.buildings[q].z == w.plan.gate.z:
            b.W.buildings[q] = None
    assert not b.W.gate() or not b.W.gate()[0], k
    r = b.g.step("magma")
    assert "placed again" in r.error and b.W.gate()[0], dict(r)
    assert src.count("pumps_stop(st)") == 2


@test("a water too big to look at whole gives no pressure: refused, never taken for the highest level met so far")
def _():
    g = BB.B.pond()
    p = g.step("irrigation") and g.wk("irrigation").plan
    top, whole = g.env.water_top(p.src)
    assert whole is True
    g.env.HEAD_TILES = 10
    assert g.env.water_top(p.src)[1] is False
    why = g.env.works_trial(p)
    assert "too big" in (why[0] if isinstance(why, tuple) else why)


if __name__ == "__main__":
    finish()
