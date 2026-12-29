"""0.119 fetch: cavern_fetch, _one and _both on ground like the wells of A and B (29 Dec, void each time: "no whole rock for an arm of
the cavern's floor to its stairs"): the cavern's hollow right under the stairs, its floor on other levels. The bench fills what the
rescue's stair wants of rock and leads the arm over the levels; the AI's own search then finds its way, and its own lock does the
fetching. Ground that can carry none ends the scene after a day, each side of each well with its reason.

    python tests/test_119_fetch_stage.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
with contextlib.redirect_stdout(io.StringIO()):
    import test_118y_cavernfetch_scene as CF  # noqa: E402
harness.test = _test

DAY, C6 = 1200, CF.C6
CF.LOAD = CF.LOAD.replace("return X\n", "X.env = e\nreturn X\n")
MAKE = """local X, w = ...
    local G, n = X.env.GAME, 0
    local function made(c, shape) n = n + 1; X.made[n] = {x = c.x, y = c.y, z = c.z, shape = shape, was = w.get(c.x, c.y, c.z).shape}
        w.set(c.x, c.y, c.z, shape, false, {}); w.groups[w.k(c.x, c.y, c.z)] = nil return true end
    G.side = nil
    G.open_tile = function(c) return made(c, 'FLOOR') end
    G.fill = function(c, like) assert(w.get(like.x, like.y, like.z).shape == 'WALL') return made(c, 'WALL') end
    G.stair = function(c, name) return made(c, ({StoneStairD = 'STAIR_DOWN', StoneStairU = 'STAIR_UP', StoneStairUD = 'STAIR_UPDOWN'})[name]) end
    G.standers = function() local out = {}; for _, c in ipairs(w.cits) do out[w.k(c.x, c.y, c.z)] = true end return out end"""


class Hollow(CF.Scene):
    """The well over a lake: air from right under the stairs' last step (z143) down to the water at z130; the cavern's floor from x150 on,
    at z137, a cliff. `top`: the highest level of the air."""

    def __init__(self, top=142, wells=1, **kw):
        super().__init__(wells=wells, **kw)
        for x in range(120, 200 if wells == 2 else 150):
            for y in range(120, 145):
                if 150 <= x < 160:
                    continue
                self.w.tiles[f"{x},{y},137"] = None
                self.w.groups[f"{x},{y},137"] = None
                for z in range(131, top + 1):
                    if self.w.tiles[f"{x},{y},{z}"] is None:
                        self.tile(x, y, z, "EMPTY", 0, True)
                self.tile(x, y, 130, "FLOOR", 0, True, liquid=True)
        self.X.made = self.L.table()
        self.L.execute(MAKE, self.X, self.w)
        if wells == 2:
            self.L.execute("local X = ...; X.env.GAME.seen = function() return {Cavern1 = {{x = 152, y = 131, z = 137}, {x = 155, y = 131, z = 137}}} end", self.X)
            for y in range(120, 145):
                for x in range(150, 160):
                    self.tile(x, y, 137, "FLOOR", 5, True)

    @property
    def made(self):
        return [(c.x, c.y, c.z, c.shape, c.was) for c in self.X.made.values()]

    def settle(self):
        for x, y, z, shape, _was in self.made:
            if shape != "WALL":
                self.w.groups[f"{x},{y},{z}"] = 5

    def rock(self, x, y, z, **kw):
        self.tile(x, y, z, "WALL", 0, **kw)


def joined(cells):
    """Each tile of the arm is walked to from the one before: beside it, or over or under it by stairs that meet."""
    down, up = ("STAIR_DOWN", "STAIR_UPDOWN"), ("STAIR_UP", "STAIR_UPDOWN")
    for (x, y, z, s, _), (a, b, c, t, _) in zip(cells, cells[1:]):
        if z == c:
            assert abs(x - a) + abs(y - b) == 1, cells
        else:
            assert (x, y) == (a, b) and abs(z - c) == 1 and (s in down and t in up if c < z else s in up and t in down), cells


@test("air right under the stairs and a floor on another level: rock laid for the rescue's stair, an arm over the levels; the AI's own rescue "
      "then does the whole scene: pass")
def _():
    f = Hollow()
    r = f.stage(dry=True)
    assert r.rejected and "can be led to well 18" in r.error and "filled with rock" in r.error and not f.made, r.error
    r = f.stage()
    assert r.rejected and "led to well 18" in r.error and f.X.run is None and f.w.cits[1].z == 166, r.error
    made = f.made
    arm = [c for c in made if c[3] != "WALL"]
    joined(arm)
    assert arm and abs(arm[-1][0] - 150) <= 1 and any(c[3].startswith("STAIR") for c in arm), arm
    assert not any((x, y) == (135, 131) for x, y, *_ in made), "the well's shaft is touched"
    assert all(was == "EMPTY" for *_c, s, was in made if s == "WALL") and len(made) - len(arm) <= 120, len(made)
    r = f.stage()
    assert "the arm to well 18 is laid" in r.error and f.made == made, r.error
    f.settle()
    r = f.stage()
    assert r.ok and r.spot.tiles > 15 and f.w.cits[1].z == 137, CF.py(r)
    f.tick()
    f.to_open()
    f.tick()
    f.put(1, 134, 131, 143)
    f.put(2, 134, 131, 150)
    assert f.tick().stage == "over"
    f.put(1, *CF.FORT)
    f.put(2, 101, 131, 166)
    f.tick()
    f.wall("{},{},{}".format(*f.seen[0][:3]))
    f.tick(DAY)
    assert f.verdict()[0] == "pass", (f.verdict(), f.s)


@test("the hollow reaches up beside the stairs (a hole in the lock's own skin): filled too, and the rescue finds the lock whole")
def _():
    f = Hollow(top=145)
    r = f.stage()
    assert "led to well 18" in r.error, r.error
    f.settle()
    r = f.stage()
    assert r.ok, CF.py(r)


@test("whole rock, the floor three levels too high to be led on one level: nothing is filled, the arm has a stair")
def _():
    f = Hollow()
    for x in range(120, 150):
        for y in range(120, 145):
            for z in range(130, 143):
                f.w.tiles[f"{x},{y},{z}"] = None
    for x in range(150, 185):
        f.tile(x, 131, 141, "FLOOR", 5, True)
        f.w.tiles[f"{x},131,137"] = None
    f.L.execute("local X = ...; X.env.GAME.seen = function() return {Cavern1 = {{x = 157, y = 131, z = 141}, {x = 180, y = 131, z = 141}}} end", f.X)
    r = f.stage()
    assert "led to well 18" in r.error and "filled" not in r.error, r.error
    assert all(c[3] != "WALL" for c in f.made) and any(c[3].startswith("STAIR") for c in f.made), f.made
    joined(f.made)
    f.settle()
    assert f.stage().ok


@test("both hatches: each of the two wells over the lake gets its own rock and its own arm")
def _():
    f = Hollow(wells=2)
    r = f.stage("both")
    assert "to well 18" in r.error and "to well 19" in r.error and "no arm" not in r.error, r.error
    f.settle()
    r = f.stage("both")
    assert r.ok and r.spot.wells == 2, CF.py(r)


@test("the ground can carry none (an aquifer round the stairs, or a room of the fort's beside them): the reason of each side, `never` only after "
      "a day of the same answer, not on a dry asking; nothing is touched")
def _():
    f = Hollow()
    for x in range(128, 142):
        for y in range(126, 137):
            for z in range(138, 143):
                f.rock(x, y, z, aquifer=True)
    r = f.stage()
    assert "no arm to well 18" in r.error and "aquifer at x" in r.error and not r.never, r.error
    f.w.now += DAY // 2
    assert not f.stage().never
    f.w.now += DAY // 2
    assert not f.stage(dry=True).never
    r = f.stage()
    assert r.never and r.rejected and "aquifer at x" in r.error and not f.made and f.w.cits[1].z == 166, CF.py(r)

    f = Hollow()
    f.tile(133, 130, 143, "FLOOR", 1)
    f.stage()
    f.w.now += DAY
    r = f.stage()
    assert r.never and "ground at x133 y130 z143 leads past its door into the lock" in r.error and not f.made, r.error


@test("what may pass is waited for: the well's door locked, somebody in the hollow, or more of the caverns read meanwhile")
def _():
    f = Hollow()
    f.door.locked = True
    for _i in range(3):
        assert not f.stage().never
        f.w.now += DAY
    f = Hollow()
    f.L.execute("local X = ...; X.env.GAME.standers = function() return nil end", f.X)
    for _i in range(3):
        r = f.stage()
        assert "something in the hollow" in r.error and not r.never and not f.made, r.error
        f.w.now += DAY
    f = Hollow()
    f.tile(133, 130, 143, "FLOOR", 1)
    f.stage()
    f.w.now += DAY
    f.L.execute("local X = ...; local old = X.env.GAME.seen; X.env.GAME.seen = function() local o = old(); table.insert(o.Cavern1, {x = 181, y = 131, z = 137}) return o end", f.X)
    assert not f.stage().never


@test("an arm the rescue will not take is not led again and again: its own words, and after a day the scene is over")
def _():
    f = Hollow()
    f.L.execute("""local X = ...; local far = X.env.GAME.far()
        X.env.GAME.far = function() return setmetatable({plan_at = function() return nil, 'not this one' end}, {__index = far}) end""", f.X)
    f.stage()
    made = f.made
    f.settle()
    for _i in range(6):
        r = f.stage()
        f.w.now += 700
    assert "the rescue still says: not this one" in r.error and f.made == made, r.error
    f.w.now += DAY
    assert f.stage().never


@test("the bench ends the scene at once on `never`, with the reason; any other refusal is asked again")
def _():
    import scenario_bench as SB
    import scenario_fake as FK
    for never in (True, False):
        slot = FK.FakeSlot("cavern_fetch", "pass")
        old, asked = slot.ask, []

        def ask(op, _old=old, _asked=asked, _never=never, **kw):
            if op == "fetch" and not kw.get("dry"):
                _asked.append(op)
                if len(_asked) < 4:
                    return {"ok": False, "rejected": True, "error": "no arm to well 18: water", **({"never": True} if _never else {})}
            return _old(op, **kw)
        slot.ask = ask
        r = SB.Play(slot, "cavern_fetch", clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
        if never:
            assert r["outcome"] == "void" and len(asked) == 1 and "no arm to well 18: water" in r["reasons"][0], (r["reasons"], asked)
        else:
            assert r["outcome"] == "pass" and len(asked) == 4, (r["reasons"], asked)


@test("only helpers and tile names the bench has already: the stairs' names, ai-scenario-hatch's set, ai-stair-cut's bars; the file under 60,000 bytes")
def _():
    lua = ROOT / "lua"
    src = (lua / "ai-scenario-fetch.lua").read_text(encoding="utf-8")
    hatch = (lua / "ai-scenario-hatch.lua").read_text(encoding="utf-8")
    scenes = (lua / "ai-scenario-scenes.lua").read_text(encoding="utf-8")
    for name in ("StoneStairD", "StoneStairU", "StoneStairUD"):
        assert f"'{name}'" in src and f"'{name}'" in hatch + scenes, name
    assert "function GAME.set(p, name)" in hatch and "function bars(p)" in (lua / "ai-stair-cut.lua").read_text(encoding="utf-8")
    assert len(src.encode()) < 60000


if __name__ == "__main__":
    raise SystemExit(finish())
