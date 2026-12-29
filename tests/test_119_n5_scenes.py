"""0.119 n5 scenes: five jobs of the night of 29 Dec gave no verdict.

short_siege, twice, and its counter-run: the AI drew the emptied shelter again three to five times and counted 86 to 120 food in it: the
sown seeds of the farm plots, which DF's ANY_GOOD_FOOD list holds (df-structures, items_other_id: SEEDS, and BAG). A farming fort's shelter
never read as without food, in play as little as in the scene.
cavern_fetch, _one, _both: never staged on fort B. The refusal gave the words of a well given up or just begun, not those of the two that
count; no finished well has cavern floor beside its stairs. The scene leads an arm of the floor to one.

    python tests/test_119_n5_scenes.py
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
    import test_119_short_siege as SH  # noqa: E402
    import test_r33_society as SO  # noqa: E402
harness.test = _test
import scenario_short as SS  # noqa: E402

DAY, C6 = 1200, CF.C6
SEEDS = """local env = ...
    local other, seeds = env.df.global.world.items.other, {}
    for i = 1, 40 do seeds[i] = {flags = {in_building = true}, pos = {x = 116 + i % 8, y = 150, z = 166}, stack_size = 1} end
    other.SEEDS, other.ANY_GOOD_FOOD, other.FOOD = seeds, seeds, {}"""


@test("the shelter holds sown seeds alone: no food; a meal, a raw plant or a raw fish in it is food, whatever DF's own list of good food says")
def _():
    lua, env, _got, w = SO.shelter_world()
    lua.execute(SEEDS, env)
    r = env.refresh_shelter()
    assert r.food_units == 0 and r.no_food, (r.food_units, r.food_tiles, r.no_food)
    for name in ("FOOD", "MEAT", "FISH", "CHEESE", "EGG", "PLANT", "PLANT_GROWTH", "FISH_RAW"):
        lua.execute(f"local env = ...; env.df.global.world.items.other.{name} = {{{{flags = {{}}, pos = {{x = 121, y = 150, z = 166}}, stack_size = 5}}}}", env)
        r = env.refresh_shelter()
        assert r.food_units == 5 and not r.no_food, (name, r.food_units)
        lua.execute(f"local env = ...; env.df.global.world.items.other.{name} = {{}}", env)


@test("the scene counts and takes away what the fill counts, no more: the lists are the same, and the seeds are left")
def _():
    f = SH.Fort()
    lists = sorted(f.lua("return w.mods['ai-scenario-short'].LISTS").values())
    _lua, env, _got, _w = SO.shelter_world()
    assert lists == sorted(env.SHELTER_FOOD_LISTS.values()), lists


@test("food under a tree outside is taken away like the food inside: the fill takes such ground back when it is short of food")
def _():
    f = SH.Fort()
    f.stage()
    f.w.run(300)
    f.lua("""local old = w.env.dfhack.maps.getTileFlags
        w.env.dfhack.maps.getTileFlags = function(x, y, z) if x == 70 then return {outside = false, subterranean = false} end return old(x, y, z) end
        w.mods['ai-scenario-beyond'] = {open_air = function() return true end}      -- (as in the game: out in the open all the same)
        w.bring(3, 70)""")
    f.alarm()
    f.w.run(100)
    assert f.scene["phase"] == "short" and all(i.pos.x != 70 for i in f.w["items"].values()), f.scene


@test("void: what the AI's drawings counted is said")
def _():
    f = SH.short(told=False)
    g = f.env.df["global"]
    f.rows.append({"kind": "decision", "date": {"year": g.cur_year, "tick": g.cur_year_tick}, "action": {"type": "refresh_shelter"},
                   "result": {"ok": True, "tiles": 8890, "food_units": 86, "food_tiles": 66}})
    f.w.run(8 * DAY)
    got = f.judge()
    assert got[0] == "void" and "drew it 1 time(s)" in got[1][0] and "86 food counted" in got[1][0], got
    f = SH.short(told=False)
    f.w.run(8 * DAY)
    assert "did not draw it again" in f.judge()[1][0], f.judge()
    assert SS.from_journal([])["shelter_short"] == []


class Rock(CF.Scene):
    """Whole rock round the well's stairs as at B's wells: the cavern's floor begins at x150, fifteen tiles off and farther."""

    def __init__(self, wells=1, **kw):
        super().__init__(wells=wells, **kw)
        for x in range(120, 200 if wells == 2 else 150):
            for y in range(120, 145):
                if x < 150 or 160 <= x < 185 or y != 131:
                    self.w.tiles[f"{x},{y},137"] = None
                    self.w.groups[f"{x},{y},137"] = None
        self.X.arms = self.L.table()
        self.L.execute("""local X, w, src = ...
            local e = X.env
            e.GAME.side = function(b, g, d) return w.F.reqscript('ai-stair-plug').side(b, g, d) end
            e.GAME.open_tile = function(c) X.arms[#X.arms + 1] = c; w.set(c.x, c.y, c.z, 'FLOOR', false, {}); return true end
            e.GAME.stair = function(c, n) X.arms[#X.arms + 1] = c; w.set(c.x, c.y, c.z, ({D = 'STAIR_DOWN', U = 'STAIR_UP', UD = 'STAIR_UPDOWN'})[n:sub(11)], false, {}); return true end""", self.X, self.w)
        if wells == 2:                                       # (his floor lies between the two)
            self.L.execute("local X = ...; X.env.GAME.seen = function() return {Cavern1 = {{x = 152, y = 131, z = 137}, {x = 155, y = 131, z = 137}}} end", self.X)

    def settle(self):
        """The game's next look at who can walk where."""
        for c in self.X.arms.values():
            self.w.groups[f"{c.x},{c.y},{c.z}"] = 5


CF.LOAD = CF.LOAD.replace("return X\n", "X.env = e\nreturn X\n")


@test("no cavern floor beside the well's stairs: an arm of it is led there through whole rock, the staging asked again; then the whole scene: pass")
def _():
    f = Rock()
    r = f.stage(dry=True)
    assert r.rejected and "well 18: more than 25 levels" in r.error and "can be led to well 18" in r.error and not len(f.X.arms), r.error
    r = f.stage()
    assert r.rejected and "led to well 18" in r.error and f.X.run is None and f.w.cits[1].z == 166, r.error
    arm = [(c.x, c.y, c.z) for c in f.X.arms.values()]
    assert arm and all(z == 137 for *_xy, z in arm) and len(arm) <= 60, arm
    n = len(arm)
    r = f.stage()                                            # (not walked by the game yet: not laid twice)
    assert r.rejected and "the arm to well 18 is laid" in r.error and len(f.X.arms) == n, r.error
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
    got = f.verdict()
    assert got[0] == "pass", (got, f.s)


@test("the arm keeps to whole dry rock: round water, never beside another hollow; none where the well can hold no lock, and that is said")
def _():
    f = Rock()
    for y in range(126, 137):
        f.tile(142, y, 137, "FLOOR", 0, liquid=True)
    f.stage()
    arm = [(c.x, c.y, c.z) for c in f.X.arms.values()]          # (0.119 fetch: over it, with a level of rock between, is no way beside it)
    assert arm and all(max(abs(x - 142), 0) > 1 or y < 125 or y > 137 or z > 138 for x, y, z in arm), arm
    f = Rock()
    f.tile(133, 131, 150, "FLOOR", 1)                        # (a room dug to the well's stairs since)
    r = f.stage()
    assert not len(f.X.arms) and "no arm to well 18: ground at x133 y131 z150 leads past its door into the lock" in r.error, r.error
    f = Rock()
    f.w.bld["127,131,166"] = None
    r = f.stage()
    assert not len(f.X.arms) and "well 18: its well has no door or hatch" in r.error and "no arm to well 18: its own door or hatch is gone" in r.error, r.error


@test("both hatches: an arm to each of the two wells, at one staging")
def _():
    f = Rock(wells=2)
    r = f.stage("both")
    assert r.rejected and "to well 18" in r.error and "to well 19" in r.error, r.error
    f.settle()
    r = f.stage("both")
    assert r.ok and r.spot.wells == 2, CF.py(r)


@test("a well given up or just begun is not asked, and does not have the last word; two wells wanted are two finished ones")
def _():
    f = CF.Scene()
    f.w.list[2] = C6.T(f.L, {"id": 7, "kind": "well", "phase": "cancelled", "z": 166, "anchor": {"x": 60, "y": 60}, "shaft": [165, 164],
                             "shaft_stairs": [{"x": 61, "y": 60, "z": 166}, {"x": 61, "y": 60, "z": 165}]})
    f.door.locked = True
    r = f.stage()
    assert "well 18: its well's own door is locked" in r.error and "well 7" not in r.error, r.error
    r = f.stage("both")
    assert "1 cavern well(s), 2 are needed" in r.error, r.error


@test("the three play with the cavern way's last tile left undug: else he walks home by it and the wells' hatches are locked for it")
def _():
    for name in ("cavern_fetch", "cavern_fetch_one", "cavern_fetch_both"):
        c = CF.SD.SCENARIOS[name]["config"]
        assert c["caverns_breach_lids_on"] is False and c["caverns_far_rescue_on"] is True, c
        assert CF.features and not __import__("scenario_switches").unknown([], [], c)



FOOD = """local env, w, n, flag, z, kind = ...
    local list = {}
    for i = 1, n do list[i] = {flags = {[flag or 'none'] = true}, pos = {x = 121, y = 150, z = z or 166}, stack_size = 5} end
    env.df.building_type = {TradeDepot = 7}
    env.dfhack.items.getHolderBuilding = function() return {getType = function() return kind end} end
    env.df.global.world.items.other.FOOD = list"""


def shelter(n=0, flag=None, z=None, kind=1, more=""):
    lua, env, _got, w = SO.shelter_world()
    lua.execute(FOOD, env, w, n, flag, z, kind)
    lua.execute("local env, w = ...; " + more, env, w)
    return env.refresh_shelter()


@test("no food is said of a whole reading alone: not of a scan cut short, a list or an item that can't be read, or no list at all")
def _():
    other = "local o = env.df.global.world.items.other; "
    assert shelter().no_food
    # (thousands of forbidden meals, then the plants the shelter lives on: found all the same)
    r = shelter(4500, "forbid", more=other + "o.PLANT = {{flags = {}, pos = {x = 121, y = 150, z = 166}, stack_size = 7}}")
    assert r.food_units == 7 and not r.no_food, (r.food_units, r.no_food)
    for more in ("env.SHELTER_FOOD_SCAN = 3; ", other + "o.MEAT = {{pos = {}}}; ", other + "o.MEAT = 5; ", other + "o.FOOD = nil; "):
        r = shelter(10, "forbid", more=more)
        assert r.food_units == 0 and not r.no_food and r.food_unread, (more, r.food_units, r.no_food)


@test("what nobody may eat is no food (for the dump, a trader's, burning, a nest box's), as in the report; an owned meal and our goods at the depot are")
def _():
    for flag in ("dump", "trader", "hostile", "on_fire", "encased", "in_building"):
        r = shelter(2, flag)
        assert r.food_units == 0 and r.no_food, (flag, r.food_units)
    assert shelter(2, "owned").food_units == 10 and shelter(2, "in_building", kind=7).food_units == 10


@test("a picked level without food while the fort's other floors hold some: not said to be without food; nor is food out in the open the fort's")
def _():
    pick = "env.PICK = true; local old = env.reqscript; env.reqscript = function(n) if n == 'ai-shelter-plan' then return {pick_levels = function() return {[166] = true} end} end return old(n) end; "
    r = shelter(2, z=169, more=pick)
    assert r.food_units == 0 and not r.no_food and r.food_elsewhere == 10, CF.py(r)
    r = shelter(2, z=169, more=pick + "env.dfhack.maps.getTileFlags = function() return {outside = true} end")
    assert r.no_food, CF.py(r)


@test("our food at the depot can't be taken away there: short_siege is not staged, and says so")
def _():
    f = SH.Fort()
    f.lua("local old = w.mods['ai-scenario-short'].GAME.food; w.mods['ai-scenario-short'].GAME.food = function() local o = old() o[1].depot = true return o end")
    r = f.stage()
    assert r["rejected"] and "at the depot" in r["error"], r


@test("an arm not opened whole is opened on, not taken for laid; one the game never walks makes room for the next search, and that is said")
def _():
    f = Rock()
    f.X.env.LAID = f.L.table()
    f.L.execute("local X = ...; local old, n = X.env.GAME.open_tile, 0; X.env.GAME.open_tile = function(c) n = n + 1; if n == 3 then return false end return old(c) end", f.X)
    r = f.stage()
    assert "not all of it could be opened" in r.error, r.error
    n = len(f.X.arms)
    r = f.stage()
    assert "an arm of 1 tiles led to well 18" in r.error and len(f.X.arms) == n + 1, r.error
    f.w.now += 700                                           # (walked by nobody: another is looked for)
    r = f.stage()
    assert "is laid" not in r.error, r.error


@test("a side of the stairs with a way past the door, or beside another hollow, is left for the next one; its reason is not the last word")
def _():
    f = Rock()
    f.L.execute("""local X = ...; local far, first = X.env.GAME.far(), nil
        X.env.GAME.far = function() return setmetatable({way_round = function(p, plug, cells) first = first or plug
            if plug.x == first.x and plug.y == first.y then return 'a leak on this side' end return far.way_round(p, plug, cells) end}, {__index = far}) end""", f.X)
    r = f.stage()
    assert "led to well 18" in r.error and "leak" not in r.error, r.error
    f = Rock()
    f.stage()
    c = f.X.arms[1]
    f = Rock()                                               # (a hollow beside the foot of the stair the first arm went to)
    col = next(q for q in ((132, 131), (134, 133), (134, 129)) if abs(c.x - q[0]) + abs(c.y - q[1]) == 1)
    f.tile(2 * col[0] - c.x, 2 * col[1] - c.y, c.z, "FLOOR", 9)
    r = f.stage()
    arm = [(q.x, q.y) for q in f.X.arms.values()]
    assert arm and (arm[0] != (c.x, c.y) or f.X.arms[1].z > c.z), (arm[:2], (c.x, c.y), col, r.error)


@test("a wider ground no well can reach is passed over for the narrower one; nothing is opened when too few wells can be served")
def _():
    f = Rock()
    f.L.execute("""local X, w = ...
        for i = 1, 9 do w.set(300 + i, 131, 120, 'FLOOR', true, {}); w.groups[w.k(300 + i, 131, 120)] = 8 end
        local old = X.env.GAME.seen
        X.env.GAME.seen = function() local o = old(); o.Cavern2 = {}; for i = 1, 9 do o.Cavern2[i] = {x = 300 + i, y = 131, z = 120} end return o end""", f.X, f.w)
    r = f.stage()
    assert "led to well 18" in r.error and len(f.X.arms), r.error
    f = Rock(wells=2)
    f.w.bld["167,131,166"] = None
    r = f.stage("both")
    assert "can be led to well 18" in r.error and "no arm to well 19" in r.error and not len(f.X.arms), r.error


finish()
