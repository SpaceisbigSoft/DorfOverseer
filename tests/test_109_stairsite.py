"""(0.109 stairsite) The first staircase's place chosen from the whole embark
(lua/ai-builder-stairsite.lua, brain/stairsite.py). The six forts of 5 Dec, one save, all began at
x108 y149. Synthetic embarks in the real Lua engine, on the fake world of tests/test_builder.py.

    python tests/test_109_stairsite.py
    python tests/test_109_stairsite.py --draw <folder>     # where 12 seeds put the stair, two maps, as PNGs
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import make_test, finish  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import stairsite  # noqa: E402
import test_builder as TB  # noqa: E402

LUA, B, W = TB.LUA, TB.B, TB.W

WORLDS = r"""
local W, B = ...
local AIR = {shape = 'EMPTY', material = 'AIR', outside = true}
local function wall(m, extra)
  local t = {shape = 'WALL', material = m}
  for k, v in pairs(extra or {}) do t[k] = v end
  return t
end
local SOIL, STONE = wall('SOIL'), wall('STONE')
local WET, WETSTONE = wall('SOIL', {aquifer = true}), wall('STONE', {aquifer = true})
local ORE = wall('MINERAL')
local CAVE = {shape = 'FLOOR', material = 'STONE', feature = true, hidden = true}
local GRASS = {shape = 'FLOOR', material = 'GRASS_LIGHT', outside = true}
local BARE = {shape = 'FLOOR', material = 'STONE', outside = true}
local TRUNK = {shape = 'WALL', material = 'TREE', outside = true}
local BROOK = {shape = 'BROOK_TOP', material = 'BROOK', outside = true}
local RIVER = {shape = 'FLOOR', material = 'RIVER', liquid = true, outside = true}
-- a column: h (the ground's level), k (grass, bare, tree, brook, river), soil, aq (aquifer level), ore, cave
local MAPS = {}
function MAPS.hills(x, y)          -- 3x3: rolling ground, a mesa north-east, a brook, an aquifer south-west
  local h = 40 + math.floor(1.6 * math.sin(x / 19) + 1.4 * math.cos(y / 23))
  local c = {soil = 2, k = 'grass', cave = 12, group = 1}
  local mesa = (x - 104) ^ 2 / 900 + (y - 34) ^ 2 / 500
  if mesa < 1 then h, c.soil, c.k, c.ore = 47, 0, 'bare', (x + y) % 9 == 0 end
  local by = 58 + 9 * math.sin(y / 17)
  if mesa >= 1.3 and math.abs(x - by) < 2 then c.k = 'brook' end
  if x < 48 and y < 90 and (x * 7 + y * 13) % 11 == 0 then c.k = 'tree' end
  if x < 70 and y > 92 then c.aq = 38 end
  c.h = h
  return c
end
function MAPS.river(x, y)          -- 4x4: a river nobody crosses, a cliff in the south, wood in the east
  local c = {h = 30, soil = 1, k = 'grass', cave = 6, group = 1}
  local ry = 70 + math.floor(8 * math.sin(x / 30))
  if y < ry - 4 then c.group = 2
  elseif y < ry + 4 then c.k = 'river'
  elseif y > 150 + 6 * math.sin(x / 15) then c.h, c.soil, c.k = 35, 0, 'bare' end
  if x > 130 and y > ry + 6 and y < 140 and (x * 5 + y * 3) % 13 == 0 then c.k = 'tree' end
  if x < 60 and y > ry + 4 and y < 120 then c.aq = 28 end
  return c
end
function MAPS.swamp(x, y)          -- an aquifer everywhere
  return {h = 30, soil = 2, k = 'grass', aq = 28, cave = 6, group = 1}
end
function MAPS.plain(x, y)          -- featureless
  return {h = 30, soil = 2, k = 'grass', cave = 6, group = 1}
end
function MAPS.coast(x, y)          -- the sea in the west, a brook in the east
  return {h = 30, soil = 2, k = x < 20 and 'sea' or x > 110 and x < 114 and 'brook' or 'grass', cave = 6, group = 1}
end
local FLOORS = {sea = {shape = 'FLOOR', material = 'POOL', liquid = true, salt = true, outside = true}, grass = GRASS, bare = BARE, tree = TRUNK, brook = BROOK, river = RIVER}
function W.world(name, w, h, wx, wy)
  W.tiles, W.idx, W.persist, W.placed, W.calls, W.jobs = {}, {}, {}, {}, {}, {}
  W.size = {w, h, 60}
  W.soil_levels = {}
  local cols, make = {}, MAPS[name]
  local function col(x, y)
    local k = y * w + x
    local c = cols[k]
    if not c then c = make(x, y); cols[k] = c end
    return c
  end
  W.col = col
  local function base(x, y, z)
    local c = col(x, y)
    if z > c.h then return (c.k == 'tree' and z <= c.h + 3) and TRUNK or AIR end
    if z == c.h then return FLOORS[c.k] end
    if c.k == 'river' and z >= c.h - 2 then return RIVER end
    if z == c.cave or z == c.cave + 1 then return CAVE end
    local soil = c.h - z <= c.soil
    if c.aq and z <= c.aq and z > c.aq - 3 then return soil and WET or WETSTONE end
    return soil and SOIL or c.ore and ORE or STONE
  end
  W.reads = 0
  W.peek = function(x, y, z)
    W.reads = W.reads + 1
    if x < 0 or y < 0 or z < 0 or x >= w or y >= h or z >= 60 then return nil end
    return W.idx[(z * h + y) * w + x] or base(x, y, z)
  end
  W.get = function(x, y, z)
    if x < 0 or y < 0 or z < 0 or x >= w or y >= h or z >= 60 then return nil end
    local n = (z * h + y) * w + x
    if not W.idx[n] then
      local t = {}
      for k, v in pairs(base(x, y, z)) do t[k] = v end
      W.idx[n] = t; W.tiles[W.key(x, y, z)] = t
    end
    return W.idx[n]
  end
  B.tile_info = function(x, y, z) return W.peek(x, y, z) end
  B.stair_shape = function(x, y, z) local t = W.peek(x, y, z)
    return t and (t.shape:find('^STAIR') and t.shape) or nil end
  B.walk_group = function(x, y, z)
    if x < 0 or y < 0 or x >= w or y >= h then return 0 end
    local t = W.peek(x, y, z)
    return t and t.shape ~= 'WALL' and t.shape ~= 'EMPTY' and not t.liquid and col(x, y).group or 0
  end
  W.citizens = {}
  for i = 0, 6 do table.insert(W.citizens, {x = wx - 3 + i, y = wy, z = col(wx - 3 + i, wy).h}) end
  B.SITE_JOB = nil
  B.SITE_CALL_S = 60
end
"""
LUA.execute(WORLDS, W, B)
MAPS = {"hills": (144, 144, 72, 72), "river": (192, 192, 96, 110), "swamp": (144, 144, 72, 72),
        "plain": (144, 144, 72, 72), "coast": (144, 144, 72, 72)}


def test(name):
    return make_test()(name)


def world(name):
    W.world(name, *MAPS[name])


def table(d):
    return LUA.table_from({k: table(v) if isinstance(v, dict) else v for k, v in d.items()})


def ask(seed=None, want=None, **sliders):
    a = {"want": want or stairsite.want(sliders)}
    if seed is not None:
        a["seed"] = seed
    return table(a)


def found(name, seed, dry=True, **kw):
    world(name)
    return B.found_fort(dry, False, ask(seed, **kw))


def spots(name, seeds=12, **kw):
    return [found(name, i, **kw) for i in range(1, seeds + 1)]


@test("the fault: without the survey every founding digs the same tile; with it twelve seeds find at least five places")
def _():
    old = set()
    for _i in range(3):
        world("hills")
        r = B.found_fort(True)
        old.add((r.x, r.y))
    assert len(old) == 1, old
    for name in ("hills", "river"):
        rs = spots(name)
        assert all(r.ok for r in rs), [r.error for r in rs]
        far = []
        for r in rs:
            if all(max(abs(r.x - x), abs(r.y - y)) >= 12 for x, y in far):
                far.append((r.x, r.y))
        assert len(far) >= 5, (name, [(r.x, r.y) for r in rs])


@test("never worse than the minimum: dry rock, flat room, a 3-wide way out, reachable, off the map's edge")
def _():
    for name in ("hills", "river"):
        w, h, wx, wy = MAPS[name]
        for r in spots(name):
            c, f = W.col(r.x, r.y), r.site
            assert r.rock and 1 <= r.levels <= 8 and c.group == 1 and not c.aq, (name, r.x, r.y)
            assert f.dry >= 3 and f.flat >= 45 and f.gate.len >= 5 and f.walk <= 90, dict(f)
            assert min(r.x, r.y, w - 1 - r.x, h - 1 - r.y) >= 24, (r.x, r.y)
            for i in range(2, 2 + f.gate.len):            # the way out is what it says: 3 wide, flat
                for side in (-1, 0, 1):
                    t = B.tile_info(r.x + f.gate.dx * i + f.gate.dy * side, r.y + f.gate.dy * i + f.gate.dx * side, r.z)
                    # (0.109 u4) a trunk to fell may stand on it, and is counted
                    assert (t.shape == "FLOOR" or t.material == "TREE" and f.gate.trees) and not t.liquid, (name, r.x, r.y, dict(f.gate))
            assert f.chosen.startswith("chosen: ") and "the dwarves" in f.chosen, f.chosen


@test("one fort never changes its mind: seed and wants are saved; a fresh start from the same save draws anew")
def _():
    world("hills")
    a = B.found_fort(True, False, ask())
    assert W.persist["ai-overseer/found_seed"] is None and TB.designated_count() == 0, "a dry run saves nothing"
    b = B.found_fort(False, False, ask())
    assert (a.x, a.y) == (b.x, b.y) and b.ok and not b.dry_run
    assert [W.get(b.x, b.y, b.z - d).dig_text for d in range(b.levels + 1)] == ["j"] + ["i"] * (b.levels - 1) + ["u"]
    kept = W.persist["ai-overseer/found_seed"]
    assert W.persist["ai-overseer/founded"].site.chosen == b.chosen == B.stair_facts().chosen
    again = B.found_fort(False, False, ask())
    assert again.waiting, dict(again)
    # the game started again before the dig was saved: the same seed, other sliders meanwhile
    world("hills")
    W.persist["ai-overseer/found_seed"] = kept
    c = B.found_fort(True, False, ask(trade=100, surface=100))
    assert (c.x, c.y) == (b.x, b.y), (c.x, c.y, b.x, b.y)
    seen = set()
    for _i in range(8):
        world("hills")
        r = B.found_fort(False, False, ask())
        seen.add((r.x, r.y))
    assert len(seen) >= 3, seen


@test("the wants count: a hiding hold sits further from the edge and closer in than a merchant's by the road")
def _():
    hide = stairsite.want({"caution": 80, "outsiders": -60}, ["hermit_kingdom"], {"danger": "hides"})
    sell = stairsite.want({"trade": 100, "outsiders": 60}, ["merchant_princes"])
    assert hide["hide"] > 2 and hide["road"] == 0 and sell["road"] > 3 and sell["hide"] == 0, (hide, sell)
    for name in ("hills", "river"):
        a = [r.site for r in spots(name, want=hide)]
        b = [r.site for r in spots(name, want=sell)]
        def mean(l, k):
            return sum(f[k] or 0 for f in l) / len(l)
        assert mean(a, "edge") > mean(b, "edge") + 5, (name, mean(a, "edge"), mean(b, "edge"))
        assert mean(a, "ways") < mean(b, "ways") and mean(b, "road") < mean(a, "road") or name == "river", name
    assert all(0 <= v <= 4 for v in stairsite.want({k: 1e9 for k in stairsite.SLIDERS}, list(stairsite.QUIRKS)).values())
    assert stairsite.want(None, None, None) == stairsite.WANT == {k: v for k, v in B.SITE_WANT.items()}


@test("bounded: a slice at a time, the frames between go on with it; the answer meanwhile is 'searching'")
def _():
    world("river")
    whole = B.found_fort(True, False, ask(5))
    B.SITE_JOB, B.SITE_CALL_S, B.SITE_FRAME_S = None, 0.0, 0.0
    LUA.execute("dfhack.queue = {}; dfhack.isMapLoaded = function() return true end\n"
                "dfhack.timeout = function(n, u, f) assert(n == 1 and u == 'frames'); table.insert(dfhack.queue, f) end")
    try:
        W.reads = 0
        r = B.found_fort(False, False, ask(5))
        assert r.searching and r.rejected and "looked over" in r.error, dict(r)
        first, most, beats = W.reads, 0, 0
        assert first < 1500 and W.persist["ai-overseer/founded"] is None, first
        beat = LUA.eval("function() local f = table.remove(dfhack.queue, 1); if f then f() return true end end")
        while True:
            W.reads = 0
            if not beat():
                break
            beats, most = beats + 1, max(most, W.reads)
        assert beats > 100 and most < 1500, (beats, most)
        r = B.found_fort(True, False, ask(5))
        assert r.ok and (r.x, r.y) == (whole.x, whole.y), (dict(r), whole.x, whole.y)
        # another map loaded meanwhile: the frames stop by themselves
        B.SITE_JOB = None
        B.found_fort(True, False, ask(6))
        B.SITE_JOB = None
        assert beat() and not beat()
    finally:
        LUA.execute("dfhack.timeout = nil; dfhack.queue = nil")
        B.SITE_CALL_S, B.SITE_FRAME_S = 60, 0.012


@test("no place good enough (an aquifer everywhere): the old search near the wagon answers, and says why")
def _():
    r = found("swamp", 1)
    assert r.ok is False and "no good place on the embark" in r.error and "aquifer" in r.error and not r.searching, dict(r)
    r = found("plain", 1)                                     # nothing to tell the places apart: still one, still off the edge
    assert r.ok and r.site.good >= 5, dict(r)


@test("a site the game won't dig, or nobody can walk to for a week, is dropped and the next one taken")
def _():
    world("hills")
    TB.LUA.globals().found_ticks = 1000
    keep = B.now_tick
    B.now_tick = LUA.eval("function() return found_ticks end")
    try:
        a = B.found_fort(False, False, ask(3))
        LUA.eval("function(W, B) local g = B.walk_group; local f = W.persist['ai-overseer/founded']; "
                 "B.walk_group = function(x, y, z) if math.abs(x - f.x) < 3 and math.abs(y - f.y) < 3 then return 9 end "
                 "return g(x, y, z) end end")(W, B)
        B.found_fort(False, False, ask(3))
        assert W.get(a.x, a.y, a.z).designated, "not before the week is over"
        LUA.globals().found_ticks = 1000 + 8 * 1200
        b = B.found_fort(False, False, ask(3))
        assert b.ok and (b.x, b.y) != (a.x, a.y) and not W.get(a.x, a.y, a.z).designated, dict(b)
    finally:
        B.now_tick = keep


@test("(review) a dry run first (the selftest, with no wants) never fixes the real founding's wants or its set seed")
def _():
    world("hills")
    B.found_fort(True, False, table({}))
    want = stairsite.want({"trade": 100, "outsiders": 60})
    B.found_fort(False, False, ask(77, want=want))
    rec = W.persist["ai-overseer/found_seed"]
    assert rec.seed == 77 and dict(rec.want) == want, (rec.seed, dict(rec.want))


@test("(review) the next site is one the dwarves can walk to now, not when the land was looked over")
def _():
    world("hills")
    B.found_fort(True, False, ask(3))
    first = B.SITE_JOB.result.order[1]
    LUA.eval("function(W, B, x0, y0) local g = B.walk_group; B.walk_group = function(x, y, z) "
             "if math.abs(x - x0) < 3 and math.abs(y - y0) < 3 then return 9 end return g(x, y, z) end end")(
        W, B, first.x, first.y)
    r = B.found_fort(True, False, ask(3))
    assert r.ok and (r.x, r.y) != (first.x, first.y), (r.x, r.y)


@test("(review) the top tile being dug has no designation (DF takes it off): the shaft is waited for, never undone")
def _():
    world("hills")
    a = B.found_fort(False, False, ask(3))
    W.get(a.x, a.y, a.z).designated = False
    W.jobs[f"{a.x},{a.y},{a.z}"] = True
    r = B.found_fort(False, False, ask(3))
    assert r.waiting and W.get(a.x, a.y, a.z - 1).designated, dict(r)
    assert W.persist["ai-overseer/found_seed"].banned is None


@test("(review) an autosave renames the save folder: the survey goes on; salt water never names the fresh water's way")
def _():
    keep = B.util_module
    LUA.execute("df = {global = {world = {cur_savegame = {save_dir = 'region4'}}, plotinfo = {site_id = 7}}}\n"
                "local B = ...; B.util_module = function() return {fort_id = function() return 'Usnus#7' end} end", B)
    try:
        world("hills")
        B.found_fort(True, False, ask(3))
        LUA.execute("df.global.world.cur_savegame.save_dir = 'autosave 1'; job_was = ...", B.SITE_JOB)
        B.found_fort(True, False, ask(3))
        assert LUA.eval("function(B) return rawequal(B.SITE_JOB, job_was) end")(B)
    finally:
        LUA.execute("df = nil")
        B.util_module = keep
    world("coast")
    B.found_fort(True, False, ask(3))
    near = [s for s in B.SITE_JOB.result.order.values() if s.x < 45]
    assert near and all(s.water_kind == "brook" for s in near), [(s.x, s.water, s.water_kind) for s in near]


@test("(review 2) the search by the wagon never takes a banned site again, and the report never shows a failed site")
def _():
    world("hills")
    B.found_fort(False, False, ask(3))
    W.persist["ai-overseer/founded"] = None
    for t in W.tiles.values():
        t.designated = False
    near = B.found_site()
    B.site_ban(near.x, near.y)
    again = B.found_site()
    assert (again.x, again.y) != (near.x, near.y)
    s = B.SITE_JOB.site
    assert B.stair_facts() is not None
    B.site_ban(s.x, s.y)                                     # the game would not dig it
    assert B.stair_facts() is None
    B.found_fort(True, False, ask(3))                       # the survey's next pick, a dry run
    W.persist["ai-overseer/founded"] = table({"x": again.x, "y": again.y, "z": again.z})      # founded by the wagon
    assert B.stair_facts() is None, "another place's facts"


@test("(review 2) the columns are read inside the frame's budget too")
def _():
    world("hills")
    B.SITE_JOB, seen = None, LUA.eval("{n = 0}")
    LUA.eval("function(B, seen) local f = B.found_column; B.found_column = function(x, y, z, read) "
             "if read then seen.n = seen.n + 1 end return f(x, y, z, read) end; seen.was = f end")(B, seen)
    try:
        B.found_fort(True, False, ask(3))
        assert seen.n > 60, seen.n
    finally:
        B.found_column = seen.was


@test("the brain: the founding asks with the fort's wants, goes on asking while the land is looked over, off = as before")
def _():
    import test_planner as TPL
    from planner_core import Memory, PLANNER_CONFIG
    s = TPL.fort()
    s["founding"] = {"stairs": False, "near": "the wagon"}
    m = Memory()
    p = TPL.by_rule(TPL.plan(s, m)[0], "found")[0]
    assert p.action["type"] == "found_fort" and set(p.action["site"]["want"]) == set(stairsite.WANT), p.action
    planner.record([(p, {"ok": False, "rejected": True, "searching": True, "error": "looked over"})], s, m)
    assert not m.found_failure and not m.found_wide_failure
    s["date"]["tick"] = s["date"].get("tick", 0) + 1300
    assert TPL.by_rule(TPL.plan(s, m)[0], "found")
    off = TPL.by_rule(planner.plan(s, Memory(), cfg=dict(PLANNER_CONFIG, stairsite_on=False, stairsite_shaft_on=False, stairs_wide_on=False))[0], "found")[0]
    assert off.action == {"type": "found_fort"}, off.action


def draw(folder: str) -> None:
    from PIL import Image, ImageDraw, ImageFont
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    font = ImageFont.load_default(size=15)
    names = {"hills": "Hills, 144 x 144: brook, mesa in the north-east, aquifer in the south-west",
             "river": "River, 192 x 192: nobody crosses it, cliff in the south, aquifer in the west"}
    for name, title in names.items():
        w, h, wx, wy = MAPS[name]
        rs = spots(name)
        world(name)
        old = B.found_fort(True)
        k = 1000 // w
        im = Image.new("RGB", (w * k, h * k + 520), "white")
        dr = ImageDraw.Draw(im)
        hs = [W.col(x, y).h for x in range(0, w, 3) for y in range(0, h, 3)]
        lo, hi = min(hs), max(hs)
        for x in range(w):
            for y in range(h):
                c = W.col(x, y)
                f = 0.72 + 0.28 * (c.h - lo) / max(1, hi - lo)
                rgb = {"grass": (165, 196, 130), "bare": (190, 184, 174), "tree": (62, 110, 62),
                       "brook": (92, 150, 214), "river": (62, 112, 190)}[c.k]
                if c.aq and c.k == "grass":
                    rgb = (150, 178, 172)
                dr.rectangle([x * k, y * k, x * k + k - 1, y * k + k - 1], fill=tuple(int(v * f) for v in rgb))
        dr.rectangle([wx * k - 9, wy * k - 9, wx * k + 9, wy * k + 9], fill="white", outline="black", width=2)
        dr.text((wx * k, wy * k), "W", fill="black", font=font, anchor="mm")
        ox, oy = old.x * k, old.y * k
        dr.line([ox - 8, oy - 8, ox + 8, oy + 8], fill=(200, 0, 0), width=4)
        dr.line([ox - 8, oy + 8, ox + 8, oy - 8], fill=(200, 0, 0), width=4)
        spots_, lines = {}, []
        for i, r in enumerate(rs, 1):
            spots_.setdefault((r.x, r.y), []).append(i)
            lines.append(f"{i}: x{r.x} y{r.y}  {r.chosen[8:]}")
        for (x, y), who in spots_.items():
            t = ",".join(map(str, who))
            half = 6 + 5 * len(t)
            dr.rounded_rectangle([x * k - half, y * k - 11, x * k + half, y * k + 11], 9, fill=(255, 214, 64), outline="black", width=2)
            dr.text((x * k, y * k), t, fill="black", font=font, anchor="mm")
        dr.text((10, h * k + 8), title, fill="black", font=ImageFont.load_default(size=18))
        dr.text((10, h * k + 32), "Yellow: where seeds 1 to 12 dig. Red cross: where every fort dug before. W: wagon. Grey-green: aquifer.",
                fill=(60, 60, 60), font=font)
        small = ImageFont.load_default(size=13)
        row = 0
        for t in lines:
            words, line = t.split(" "), ""
            for word in words + [None]:
                if word is None or dr.textlength(line + word, font=small) > w * k - 20:
                    dr.text((10, h * k + 60 + 18 * row), line, fill="black", font=small)
                    row, line = row + 1, "        "
                line += (word or "") + " "
        im.save(out / f"stairs-{name}.png")
        print(name, W.reads, len(spots_), "places")


@test("(review 3) a survey longer than a minute goes on where it was; only one that failed is begun again")
def _():
    world("river")
    whole = B.found_fort(True, False, ask(5))
    B.SITE_JOB, B.SITE_CALL_S = None, 0.0
    try:
        for i in range(4000):
            r = B.found_fort(False, False, ask(5))
            if not r.searching:
                break
            B.SITE_JOB.at = B.SITE_JOB.at - 61            # (each call a minute after the last)
        assert r.ok and (r.x, r.y) == (whole.x, whole.y), (i, r.error)
    finally:
        B.SITE_CALL_S = 60
    world("hills")
    B.found_fort(True, False, ask(5))
    B.SITE_JOB.result, B.SITE_JOB.err, B.SITE_JOB.at = None, "x", B.SITE_JOB.at - 61
    assert B.found_fort(True, False, ask(5)).ok and B.SITE_JOB.err is None


@test("(review 3) a preview without the fort's share never fixes the real founding's")
def _():
    world("hills")
    B.found_fort(True, False, ask(77))
    a = ask(77)
    a["share"] = LUA.table_from([2, 6])
    B.found_fort(False, False, a)
    assert list(W.persist["ai-overseer/found_seed"].share.values()) == [2, 6]
    world("hills")
    B.found_fort(True, False, ask(77))
    B.found_fort(False, False, table({"want": stairsite.want({}), "seed": 77, "rough": False}))
    assert W.persist["ai-overseer/found_seed"].rough is False


@test("(review 3) its best site banned, a fort takes its own next one before a sister's better one")
def _():
    order = LUA.eval("""function(B) return B.site_order({{x = 5, y = 5, score = 85}, {x = 149, y = 5, score = 70},
        {x = 30, y = 5, score = 90}, {x = 5, y = 77, score = 40}}, 7, {0, 6}) end""")(B)[0]
    assert [s.score for s in order.values()] == [85, 70, 90, 40], [s.score for s in order.values()]


@test("(review 3) one great lake is walked in slices too")
def _():
    n = LUA.eval("""function(B)
        local nodes, list, n = {}, {}, 0
        for i = 1, 40 do for j = 1, 40 do
            local a = {i = i, j = j, x = i * 4, y = j * 4, z = 9, k = 'water', wet = 'pool'}
            nodes[i * 1000 + j] = a; table.insert(list, a)
        end end
        local most, last = 0, 0
        local f = B.land_features(nodes, list, function() n = n + 1 end)
        assert(#f == 1 and #f[1].nodes == 1600)
        return n
    end""")(B)
    assert n >= 3200, n


@test("(review 3) a way out long enough, with a tree on it, is kept before a bare one that is too short")
def _():
    gate = LUA.eval("""function(B)
        local function find(f, name, seen)
            if seen[f] then return end
            seen[f] = true
            for i = 1, 60 do
                local n, v = debug.getupvalue(f, i)
                if not n then return end
                if n == name then return v end
                local got = type(v) == 'function' and find(v, name, seen)
                if got then return got end
            end
        end
        local close = find(B.stair_site, 'look_close', {})
        local function read(x, y, z)
            if z < 9 then return {shape = 'WALL', material = 'STONE'} end
            local dx, dy = x - 50, y - 50
            local east = dx >= 0 and dx <= 6 and math.abs(dy) <= 1
            local north = dy <= 0 and dy >= -5 and math.abs(dx) <= 1
            if dx == 4 and dy == 0 then return {shape = 'WALL', material = 'TREE', outside = true} end
            if east or north then return {shape = 'FLOOR', material = 'GRASS_LIGHT', outside = true} end
            return {shape = 'WALL', material = 'STONE'}
        end
        local s = {x = 50, y = 50, z = 9, reached = function() return true end}
        close(s, read, true)
        return s.gate
    end""")(B)
    assert gate and gate.len == 5 and gate.trees == 1, gate and dict(gate)


if __name__ == "__main__":
    if "--draw" in sys.argv:
        draw(sys.argv[sys.argv.index("--draw") + 1])
        sys.exit(0)
    finish()
