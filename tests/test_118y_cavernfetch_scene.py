"""0.118y cavernfetch: the bench's scenes cavern_fetch, cavern_fetch_one and cavern_fetch_both (lua/ai-scenario-fetch.lua,
brain/scenario_fetch.py), staged on the drawn world of the AI's own ai-far-rescue, which then runs its lock there; and the
verdicts, pass, fail and void told apart.

    python tests/test_118y_cavernfetch_scene.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import features  # noqa: E402
features.load()
import scenario_defs as SD  # noqa: E402
import scenario_fetch as SF  # noqa: E402
import test_106_caverns as C6  # noqa: E402
import test_115_lostfar_rescue as LF  # noqa: E402

DAY = 1200
OF = {"none": "cavern_fetch", "low": "cavern_fetch_one", "top": "cavern_fetch_one", "both": "cavern_fetch_both"}
SRC = (ROOT / "lua/ai-scenario-fetch.lua").read_text(encoding="utf-8")
LOAD = r"""
local src, w, far = ...
local e = setmetatable({}, {__index = _G})
assert(load(src, 'ai-scenario-fetch', 't', e))()
local G, X = e.GAME, {greats = {}, vanished = 0}
local function row(id) for _, c in ipairs(w.cits) do if c.id == id then return c end end end
local function unit(c) return {id = c.id, name = c.name, pos = {x = c.x, y = c.y, z = c.z}, military = {squad_id = -1}} end
G.now = function() return w.now end
G.unit = function(id) local c = row(id); return c and unit(c) end
G.folk = function() local out = {}; for _, c in ipairs(w.cits) do out[#out + 1] = unit(c) end return out end
G.digs = function(u) return u.id == 2 end
G.put = function(u, p) local c = row(u.id); c.x, c.y, c.z = p.x, p.y, p.z; u.pos = {x = p.x, y = p.y, z = p.z} return true end
G.stand = function(p) return w.get(p.x, p.y, p.z).shape ~= 'WALL' end
G.shape = function(p) return w.get(p.x, p.y, p.z).shape end
G.seen = function() return {Cavern1 = {{x = 125, y = 131, z = 137}, {x = 157, y = 131, z = 137}, {x = 180, y = 131, z = 137}}} end
G.far = function() return far end
G.safety = function() return w.WS end
G.greats = function() return X.greats end
G.vanish = function() X.greats, X.vanished, w.beasts = {}, X.vanished + 1, {} end
G.take = function(p) if X.stuck then return false end; w.bld[w.k(p.x, p.y, p.z)] = nil return true end
G.begin = function(scene, fn, T)
    X.run = {scene = scene, start = w.now, T = T}
    X.look = function() fn(X.run, scene); X.run.looked = w.now end
    return X.run
end
local T = {interior_group = function() return 1 end, group = function(p) return w.groups[w.k(p.x, p.y, p.z)] or 0 end,
           may_go_out = function() return function(u) return (w.groups[w.k(u.pos.x, u.pos.y, u.pos.z)] or 0) == 1 end end,
           drop_job = function() return true end, plain_name = function(u) return u.name end}
X.stage = function(a, dry) return e.stage(a, dry == true, T) end
return X
"""
FORT = (100, 131, 166)


def py(v):
    return {k: py(x) for k, x in v.items()} if hasattr(v, "items") else v


class Scene(LF.Lock):
    """test_115's lock: Fikod, the miner Momuz and Inod at home in the fort; the cavern's floor 45 tiles off."""

    def __init__(self, on=True, wells=1):
        super().__init__(on=on)
        self.w.stub["ai-gates"] = self.L.eval("{fort_interior = function() return {group = 1} end}")
        for i in range(3):
            self.tile(100 + i, 131, 166, "FLOOR", 1)
        self.at(("Fikod", *FORT), ("Momuz, Miner", 101, 131, 166), ("Inod", 102, 131, 166))
        if wells == 2:
            self.second_well()
        self.X = self.L.execute(LOAD, SRC, self.w, self.far)

    def second_well(self):
        """Another over the same cavern, 40 tiles off (as in test_118y_farrescue_lock)."""
        for z in range(143, 167):
            self.tile(174, 131, z, "STAIR_UPDOWN" if z > 143 else "STAIR_UP", 1)
            self.tile(175, 131, z, "EMPTY", 0)
        for x in range(150, 200):
            for y in range(128, 135):
                if x not in (171, 172, 173, 174):
                    self.tile(x, y, 137, "FLOOR", 5, True)
                else:
                    self.w.tiles[f"{x},{y},137"] = None
        self.w.list[2] = C6.T(self.L, {
            "id": 19, "kind": "well", "phase": "done", "z": 166, "anchor": {"x": 175, "y": 131}, "shaft": list(range(165, 142, -1)),
            "open_shaft": True, "shaft_stairs": [{"x": 174, "y": 131, "z": z} for z in range(166, 142, -1)],
            "gallery": [{"x": x, "y": 131} for x in range(167, 174)], "fort_door": {"x": 167, "y": 131, "z": 166, "kind": "door"}})
        for x in range(166, 174):
            self.tile(x, 131, 166, "FLOOR", 1)
        self.w.bld["167,131,166"] = C6.T(self.L, {"type": "Door", "id": 501, "built": True, "locked": False})

    def put(self, i, x, y, z):
        c = self.w.cits[i]
        c.x, c.y, c.z = x, y, z

    def stage(self, take="none", dry=False, **a):
        return self.X.stage(self.L.table_from({"take": take, **a}), dry)

    def ask(self):
        """What the overseer asks for: the way up to where he stands now."""
        c = self.w.cits[1]
        return self.far.start(c.x, c.y, c.z, False)

    def tick(self, ticks=10):
        r = self.beat(ticks)
        self.X.look()
        return r

    @property
    def s(self):
        return py(self.X.run.scene)

    def verdict(self, final=False):
        name = OF[self.X.run.scene.take]
        tr = SD.Track(SD.SCENARIOS[name], {"units": [], "what": "fetch", "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
        tr.start, tr.now, tr.last = self.X.run.start, self.w.now, {"scene": {"op": "fetch", "scene": self.s}}
        return SD.judge(tr, {"cycles": 5}, final)

    def to_open(self):
        """The AI's part and the dwarves': asked for, dug, both hatches built, the miner on the stair, the last steps dug."""
        r = self.ask()
        assert r.ok, dict(r)
        self.p = next(p for p in self.w.list.values() if p.id == r.project_id)      # (the nearest well's)
        self.door, self.col = self.w.WS.door_state(self.p)[2], self.p.shaft_stairs[1].x
        self.X.look()
        self.dig_new()
        assert self.tick().stage == "hatch"
        self.upper = self.hatch()
        assert self.tick().stage == "break"
        self.put(2, *self.seen[1][:3])
        self.tick()
        self.dig_new()
        assert self.tick().stage == "open"


def staged(take="none", **kw):
    f = Scene(wells=2 if take == "both" else 1, **kw)
    r = f.stage(take)
    assert r.ok, dict(r)
    return f


@test("staged: a dry run touches nothing; the floor nearest 40 tiles from the well, one who is no miner, nothing within 15 tiles")
def _():
    need_lua()
    f = Scene()
    f.X.greats = C6.T(f.L, [{"name": "Alu"}])
    r = f.stage(dry=True)
    assert r.ok and r.dry_run and (r.spot.x, r.spot.tiles) == (180, 45) and f.X.vanished == 0 and f.w.cits[1].z == 166, py(r)
    f.w.beasts = C6.T(f.L, [{"name": "Alu", "cavern": True, "x": 1, "y": 1, "z": 100}])
    r = f.stage()
    assert r.ok and r.what == "fetch" and list(r.men.values()) == [1] and f.X.vanished == 1, py(r)
    assert (f.w.cits[1].x, f.w.cits[1].z) == (180, 137) and list(f.s["removed"].values()) == ["Alu"]


@test("not staged, and he is back where he was: the switch not in the game, no way down from any well, one well where two are needed, a "
      "danger near, a breaker of buildings within 60 tiles, nobody free")
def _():
    def no(word, take="none", on=True, change=None):
        f = Scene(on=on)
        if change:
            change(f)
        r = f.stage(take)
        assert r.rejected and word in r.error and f.X.run is None and f.w.cits[1].z == 166, (word, py(r))
    no("has not reached", on=False)
    no("take is", take="all")
    no("locked already", change=lambda f: setattr(f.door, "locked", True))
    no("2 are needed", take="both")
    no("danger near", change=lambda f: setattr(f.w, "dangers", C6.T(f.L, [{"name": "Olm", "x": 170, "y": 131, "z": 137}])))
    no("breaks buildings", change=lambda f: setattr(f.w, "dangers", C6.T(f.L, [{"name": "Troll", "x": 180, "y": 181, "z": 137, "breaks": True}])))
    no("no grown civilian", change=lambda f: [f.w.groups.__setitem__(f"{100 + i},131,166", 2) for i in range(3)])


@test("cavern_fetch whole: the AI's own lock; he and the miner home, the corridor walled: pass")
def _():
    f = staged()
    f.tick()
    assert f.verdict() is None
    f.to_open()
    f.tick()
    f.put(1, 134, 131, 143)
    f.put(2, 134, 131, 150)
    assert f.tick().stage == "over"
    assert f.s["home"] == 0 and f.verdict() is None              # (in the lock is not home yet)
    f.put(1, *FORT)
    f.put(2, 101, 131, 166)
    f.tick()
    s = f.s
    assert s["men"] == s["home"] == 2 and s["over_at"] and not s.get("walled_at") and f.verdict() is None, s
    f.wall("{},{},{}".format(*f.seen[0][:3]))
    f.tick(DAY)
    got = f.verdict()
    assert got[0] == "pass" and set(f.s["stages"]) == {"dig", "hatch", "break", "open"}, (got, f.s)


@test("cavern_fetch: not home in ten days, or the corridor not walled in three: fails; held up by a danger for a day, dead where he was "
      "set, or home by another way: void; dead on the stair, or both sides open: fails")
def _():
    f = staged()
    f.tick(10 * DAY)
    assert f.verdict() is None
    f.tick()
    got = f.verdict()
    assert got[0] == "fail" and "no way up was begun" in got[1][0], got
    f = staged()
    f.w.dangers = C6.T(f.L, [{"name": "Olm", "x": 170, "y": 131, "z": 137}])
    for _i in range(21):
        f.tick(DAY // 2)
    got = f.verdict()
    assert got[0] == "void" and "Olm" in got[1][0], got

    f = staged()
    f.to_open()
    f.put(1, 134, 131, 143)
    f.put(2, 134, 131, 150)
    f.tick()
    f.put(1, *FORT)
    f.put(2, 101, 131, 166)
    f.tick()
    f.tick(3 * DAY + 10)
    got = f.verdict()
    assert got[0] == "fail" and "corridor" in got[1][0], got

    def without(f, i):
        f.w.cits = C6.T(f.L, [dict(c) for c in f.w.cits.values() if c.id != i])
    f = staged()
    f.tick()
    without(f, 1)
    f.tick()
    assert f.verdict()[0] == "void" and "died down there" in f.verdict()[1][0]
    f = staged()
    f.to_open()
    f.put(1, *f.seen[3][:3])
    f.tick()
    without(f, 1)
    f.tick()
    assert f.verdict()[0] == "fail" and "on its stair died" in f.verdict()[1][0], f.verdict()
    f = staged()
    f.tick()
    f.put(1, *FORT)
    f.tick()
    assert f.verdict()[0] == "void" and "not by the lock" in f.verdict()[1][0]
    f = staged()
    f.X.run.scene.both_at = f.w.now
    assert f.verdict()[0] == "fail"


@test("cavern_fetch with the switch off (args off=true): nobody comes: a fail; tidy sets him home")
def _():
    f = Scene(on=False)
    r = f.stage(off=True)
    assert r.ok, py(r)
    f.tick(10 * DAY + 10)
    got = f.verdict()
    assert got[0] == "fail" and "switched off" in got[1][0], got
    f.X.run.unmake()
    assert f.w.cits[1].z == 166


@test("cavern_fetch_one whole: the lower hatch (or the upper one) gone with the miner in the lock; the AI shuts the other and opens the door: out: pass")
def _():
    for take in ("low", "top"):
        f = staged(take)
        f.to_open()
        f.X.look()
        assert not f.s.get("taken_at")                            # (he is on the stair still)
        f.put(2, 134, 131, 150)
        f.tick()
        assert f.s["taken_at"] and f.s["inside"] == 1 and "set_in" not in f.s, f.s
        f.tick()
        assert not f.door.locked and f.verdict() is None
        f.put(2, 101, 131, 166)
        f.tick()
        assert f.s["out_at"] and f.verdict() is None
        f.tick(300)
        got = f.verdict()
        assert got[0] == "pass" and f.w.cits[1].z == 137, (take, got, f.s)


@test("cavern_fetch_one: nobody in the lock: another civilian is set there; not out in a day, or the other hatch loose: fails; the hatch "
      "not to be taken away, or `open` never come to: void")
def _():
    f = staged("low")
    f.to_open()
    f.X.look()
    f.tick(110)
    assert f.s["set_in"] == 3 and f.far.in_lock(f.w.cits[3].x, f.w.cits[3].y, f.w.cits[3].z), f.s
    f.tick(DAY + 10)
    got = f.verdict()
    assert got[0] == "fail" and "0 of 1 out" in got[1][0], got

    f = staged("low")
    f.to_open()
    f.put(2, 134, 131, 150)
    f.tick()
    f.tick()
    f.put(2, 101, 131, 166)
    f.tick()
    f.upper.locked = False
    f.X.look()
    f.w.now += 60
    f.X.look()
    got = f.verdict()
    assert got[0] == "fail" and "upper hatch was not shut" in got[1][0], got

    f = staged("low")
    f.X.stuck = True
    f.to_open()
    f.put(2, 134, 131, 150)
    f.tick()
    got = f.verdict()
    assert got[0] == "void" and "could not be taken away" in got[1][0], got
    f = staged("low")
    f.tick(14 * DAY)
    assert f.verdict() is None and f.verdict(True)[0] == "void"


@test("cavern_fetch_both whole: both hatches gone: the AI keeps the door locked and calls the lock damaged, the other well's rescue begins: pass")
def _():
    f = staged("both")
    f.to_open()
    f.put(2, f.col, 131, 150)
    f.tick()
    first = f.s["well"]
    assert f.s["taken_at"], f.s
    f.w.groups[f"{f.col},131,150"] = 5                                  # (the stair is open: the lock's walk is the cavern's)
    f.tick()
    assert f.s["damaged_at"] and f.verdict() is None
    r = f.ask()
    assert r.ok and r.project_id != first, py(r)
    f.tick()
    f.tick(300)
    got, s = f.verdict(), f.s
    assert got[0] == "pass" and s["second_well"] == r.project_id and s["well"] == first and "door_open_at" not in s, (got, s)


@test("cavern_fetch_both: no second rescue in three days, or the door let go: fails; a danger held the second one up: void")
def _():
    def taken():
        f = staged("both")
        f.to_open()
        f.put(2, f.col, 131, 150)
        f.tick()
        assert f.s["taken_at"]
        return f
    f = taken()
    f.tick()
    f.tick(3 * DAY)
    got = f.verdict()
    assert got[0] == "fail" and "no other well's rescue began" in got[1][0], got
    f = taken()
    f.door.locked = False
    f.X.look()
    assert f.verdict()[0] == "fail" and "unlocked" in f.verdict()[1][0]
    f = taken()
    f.w.dangers = C6.T(f.L, [{"name": "Olm", "x": 170, "y": 131, "z": 137}])
    for _i in range(8):
        f.tick(DAY // 2)
    assert f.verdict()[0] == "void", (f.verdict(), f.s)


@test("the bench plays each: the switch on for the copy alone and off as shipped, its op on a marked copy only, a made-up game of each verdict")
def _():
    from planner_core import PLANNER_CONFIG
    from test_106_scenario import lua_world
    import scenario_bench as SB
    import scenario_fake as FK
    import scenario_switches as SX
    assert "'ai-scenario-fetch'" in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    assert PLANNER_CONFIG["caverns_far_rescue_on"] is False
    ask, _w, _env, _back = lua_world(None)
    r = ask("fetch", args={})
    assert r["ok"] is False and "no scenario mark" in r["error"], r
    for name in SF.SCENARIOS:
        assert SD.SCENARIOS[name]["config"]["caverns_far_rescue_on"] is True and SX.unknown([], [], SD.SCENARIOS[name]["config"]) == []
        for play in ("pass", "fail", "void"):
            slot = FK.FakeSlot(name, play)
            r = SB.Play(slot, name, clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
            assert r["outcome"] == play and not r.get("trouble"), (name, play, r["reasons"], r.get("trouble"))


if __name__ == "__main__":
    raise SystemExit(finish())
