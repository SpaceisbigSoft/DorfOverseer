"""(0.118, scenes2) lua/ai-scenario-brook.lua whole, on test_r2_h1's fort without its river: the brook laid by the scene, the cistern planned
and stepped by the AI's own ai-builder-cistern, the masons' and the water's part drawn here; the verdict of brain/scenario_brook.py.

    python tests/test_118_scenes2_brook.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_r2_h1 as R  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

import scenario_brook as SK  # noqa: E402
import scenario_defs as SD  # noqa: E402

DAY = 1200
BL, B, BW = R.BL, R.B, R.BW
T = BL.table_from

LOAD = r"""
local src, B, W, now = ...
local e = setmetatable({}, {__index = _G})
assert(load(src, 'ai-scenario-brook', 't', e))()
local G, X = e.GAME, {e = e, brook = true, survey = 0}
X.G = G
G.now = now
G.tile = function(x, y, z) return B.tile_info(x, y, z) end
G.folk = function() return W.citizens end
G.data = function() return B.cistern_data() end
G.status = function() return B.cistern_status() end
G.bed = function(c) W.set(c.x, c.y, c.z, {shape = 'BROOK_BED', material = 'BROOK'}) end
G.water = function(c) W.set(c.x, c.y, c.z, {liquid = true, depth = 7}) end
-- the bridge's actions as far as the switch goes: the survey names the brook's nearest tile, the plan is the builder's own
local function ask(a) B.CISTERN_RIVER_GOAL = a.brook == true; B.CISTERN_FAR_REACH = a.far_reach end
G.survey = function(a)
    ask(a)
    X.survey = X.survey + 1
    if X.survey < 4 then return {ok = true, done = false} end
    local best
    for _, c in ipairs(X.run.bed) do
        local d = math.max(math.abs(c.x - 55), math.abs(c.y - 60))
        if not best or d < best.d then best = {x = c.x, y = c.y, z = c.z, d = d} end
    end
    FAKEW = {ok = true, map = {w = 120}, bodies = {}, waters = {{kind = 'brook', flow = 'flowing', salt_share = 0, tiles = 30, nearest = best, d = best.d, reach = best.d, z1 = best.z, z2 = best.z}}}
    local p, why = B.plan_cistern(1, 6, {seconds = 600, tunnel = a.tunnel})
    FAKEW.cistern = p or {none = true, why = why}
    if X.other then FAKEW.cistern = {source = X.other} end
    return {ok = true, done = true, cistern = FAKEW.cistern}
end
G.step = function(a) ask(a) return B.cistern_step(false, a.prefs, a.tunnel) end
G.dig = function(c)
    local t = B.tile_info(c.x, c.y, c.z)
    if t.designated and t.shape ~= 'EMPTY' then W.set(c.x, c.y, c.z, {shape = t.dig_text:sub(1, 1) == 'h' and 'EMPTY' or t.dig_text:sub(1, 1) == 'j' and 'STAIR_DOWN' or t.dig_text:sub(1, 1) == 'i' and 'STAIR_UPDOWN' or t.dig_text:sub(1, 1) == 'u' and 'STAIR_UP' or 'FLOOR', designated = false}) end
end
G.begin = function(scene, fn) X.run = {start = now(), scene = scene}; X.look = function() fn(X.run, scene) end return X.run end
X.T = {danger_about = function() end, plain_name = function() return 'x' end}
X.stage = function(dry) return e.stage({}, dry == true, X.T) end
return X
"""


class Fort:
    def __init__(self):
        R.river_fort(with_survey=False)
        BL.execute("""local W = ...
            for y = 0, 119 do for x = 104, 107 do W.set(x, y, 81, {shape = 'WALL', material = 'STONE', liquid = false, depth = 0, outside = false, feature = false, feature_local = false})
                W.set(x, y, 82, {shape = 'WALL', material = 'STONE', outside = false}) end end""", BW)
        BW.persist = T({})
        BL.execute(R.CISTERN_GAME, BW)
        BL.execute(R.WRAP)
        BL.execute("df = df or {}; df.global = {cur_year = 0, cur_year_tick = 5000}")
        self.g = BL.globals()
        self.X = BL.execute(LOAD, (ROOT / "lua/ai-scenario-brook.lua").read_text(encoding="utf-8"), B, BW, lambda: int(self.g.df["global"].cur_year_tick))
        self.seen = 0

    def now(self):
        return int(self.g.df["global"].cur_year_tick)

    def end(self):
        BL.execute("df.global = nil; FAKEW = nil")
        B.CISTERN_RIVER_GOAL, B.CISTERN_FAR_REACH = False, None

    def day(self, n=1, leak=None):
        """A look every 50 ticks; the brain's step every quarter day; what is placed is built; the water comes when gate and plug are open."""
        for _ in range(n * 24):
            self.g.df["global"].cur_year_tick += 50
            self.X.look()
            d = B.cistern_data()
            if d is None or not self.X.run.scene.begun_at:
                continue
            p, z = d.plan, d.plan.cistern.z
            zi = p.intake_z
            placed = list(BW.placed.values()) if BW.placed else []
            for q in placed[self.seen:]:
                kind = {"x": 1, "Tl": 2, "l": 3}.get(q.text)
                if kind:
                    b = self.g.MKB(q.x, q.y, q.z, kind, T({"gate_flags": T({"closed": True})}) if kind == 1 else T({}))
                    b.built = True
            self.seen = len(placed)
            if d.stage == "linking" and d.gate_id:
                self.g.LINKS[d.gate_id] = T([d.lever_id])
            gate = self.g.BLD[f"{p.floodgate.x},{p.floodgate.y},{zi}"]
            if gate and not gate.gate_flags.closed and BW.peek(p.plug.x, p.plug.y, zi).shape != "WALL":
                for x in range(p.cistern.x1, p.cistern.x2 + 1):
                    for y in range(p.cistern.y1, p.cistern.y2 + 1):
                        BW.set(x, y, z, T({"liquid": True, "depth": min(7, (BW.peek(x, y, z).depth or 0) + 1)}))
                if leak:
                    BW.set(p.well.x + 1, p.well.y, p.well.z, T({"liquid": True, "depth": 3}))
                for c in self.X.run.bed.values():                      # (what flowed out of the brook: the bench fills it up again)
                    BW.set(c.x, c.y, c.z, T({"depth": 4}))
            if d.stage == "filling" and BW.peek(p.well.x, p.well.y, p.well.z).shape == "STAIR_DOWN":
                BW.set(p.well.x, p.well.y, p.well.z, T({"shape": "FLOOR"}))      # (this rig's quickfort channels no stair; test_builder does the same)
            if _ % 6 == 0:
                B.cistern_step(False, T({}), 40)
        return self.X.run.scene


def py(v):
    return {k: py(x) for k, x in v.items()} if hasattr(v, "items") else v


def judged(f, final=False, day=None):
    tr = SD.Track(SD.SCENARIOS["cistern_brook"], {"units": [], "what": "brook", "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
    tr.start = f.X.run.start
    tr.now = f.now() if day is None else tr.start + day * DAY
    tr.last = {"scene": {"op": "brook", "scene": py(f.X.run.scene)}}
    return SK.KINDS["brook"](tr, tr.rule, final)


@test("whole: a bed in whole rock, the plan takes the brook down the shaft way, dug, linked, filled, its gate shut, the well over it: pass")
def _():
    f = Fort()
    try:
        r = f.X.stage(True)
        assert r.ok and r.dry_run and BW.peek(r.spot.x, r.spot.y, r.spot.z).shape == "WALL", dict(r)
        r = f.X.stage()
        assert r.ok and r.what == "brook", dict(r)
        assert "under way" not in str(r.error)
        s = f.day(30)
        s = py(s)
        assert s["phase"] == "build" and s["source"] == "brook" and s["rise"] >= 1 and s["done_at"], s
        assert {"digging", "building", "linking", "filling", "hole", "well", "done"} <= set(s["stages"]) | {"opening"}, s["stages"]
        assert s["topped"] > 0 and s["hurt"] == 0 and "high_at" not in s and not s.get("leak"), s
        got = judged(f)
        assert got[0] == "pass" and "from the brook" in got[1][0], (got, s)
        assert "under way already" in f.X.stage().error
    finally:
        f.end()


@test("water on the well's level: a fail; no plan from the brook, or one from another water: void with the reason; no rock: refused, nothing laid")
def _():
    f = Fort()
    try:
        assert f.X.stage().ok
        f.day(30, leak=True)
        assert judged(f)[0] == "fail" and ("got out" in judged(f)[1][0] or "own level" in judged(f)[1][0]), judged(f)
    finally:
        f.end()
    f = Fort()
    try:
        assert f.X.stage().ok
        f.X.other = "cavern lake"
        f.day(1)
        got = judged(f)
        assert got[0] == "void" and "another water: cavern lake" in got[1][0], got
    finally:
        f.end()
    f = Fort()
    try:
        BL.execute("local W = ...; for y = 0, 119 do for x = 0, 119, 3 do for z = 78, 86 do W.set(x, y, z, {aquifer = true}) end end end", BW)
        r = f.X.stage()
        assert r.rejected and "no whole rock" in r.error and f.X.run is None, dict(r)
    finally:
        f.end()


@test("the judge: nothing planned in twelve days: void; given up: fail; done with its gate open: waited for, a fail at the end")
def _():
    f = Fort()
    try:
        assert f.X.stage().ok
        assert judged(f) is None and judged(f, day=13)[0] == "void"
        s = f.X.run.scene
        s.phase, s.done_at, s.most, s.gate = "build", f.now(), 6, "open"
        assert judged(f) is None and judged(f, True)[0] == "fail"
        s.done_at, s.gone_at = None, f.now()
        assert judged(f)[0] == "fail"
    finally:
        f.end()


@test("the bench plays it: the switch is the AI's, a marked copy only, pass, fail and void")
def _():
    from test_106_scenario import lua_world
    import scenario_bench as SB
    import scenario_fake as SF
    import scenario_switches as SX
    assert "'ai-scenario-brook'" in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    assert SX.unknown([], [], SD.SCENARIOS["cistern_brook"]["config"]) == []
    ask, w, env, back = lua_world(None)
    r = ask("brook", args={})
    assert r["ok"] is False and "no scenario mark" in r["error"], r
    for play in ("pass", "fail", "void"):
        slot = SF.FakeSlot("cistern_brook", play)
        r = SB.Play(slot, "cistern_brook", clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
        assert r["outcome"] == play, (play, r["reasons"])


if __name__ == "__main__":
    finish()
