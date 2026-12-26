"""(0.114 speed) The game's side: the room for a food pile asked once a tile, a barrel's kind once a barrel, Lua's sweeps.

    python tests/test_114_speed_lua.py
"""

from __future__ import annotations

import random
import re
import sys

from harness import ROOT, finish, need_lua, test

sys.path.insert(0, str(ROOT / "brain"))
from types import SimpleNamespace  # noqa: E402


def world_of(name):
    """That test file's fake world, none of its tests."""
    p = ROOT / "tests" / f"{name}.py"
    src = p.read_text(encoding="utf-8")
    ns = {"__file__": str(p), "__name__": "x"}
    exec(compile(src[:src.index("@test(")], name, "exec"), ns)  # noqa: S102
    return SimpleNamespace(**ns)


F = world_of("test_r41_food")

MAP = """
local env, W, rows = ...
N = {full = 0}
local B = env.builder()
local names = {'WALL', 'FLOOR', 'STAIR_UPDOWN', 'BOULDER'}
local attrs = {}
for i in ipairs(names) do attrs[i] = {shape = i} end
env.df.tiletype, env.df.tiletype_shape = {attrs = attrs}, names
function tt(x, y, z) if z ~= 100 then return 1 end local r = rows[y + 1] if not r or x < 0 or x > 59 then return 1 end return tonumber(r:sub(x + 1, x + 1)) end
QUICK = function(x, y, z) return tt(x, y, z) end
env.dfhack.maps.getTileType = QUICK
B.tile_info = function(x, y, z)
    N.full = N.full + 1
    local s = names[tt(x, y, z)]
    return {shape = s, track = (x * 7 + y) % 31 == 0, building = false, hidden = (x + y * 5) % 37 == 0}
end
B.tile_taken = function(x, y) return (x * 3 + y * 11) % 41 == 0 end
"""


def brute(rows, box, w, h, reach):
    """The rule itself: the nearest ring first, rows then columns."""
    def free(x, y):
        s = int(rows[y][x]) if 0 <= y < 60 and 0 <= x < 60 else 1
        return s == 2 and (x * 7 + y) % 31 != 0 and (x + y * 5) % 37 != 0
    for d in range(2, reach + 1):
        for ry in range(box["y1"] - d - h + 1, box["y2"] + d + 1):
            for rx in range(box["x1"] - d - w + 1, box["x2"] + d + 1):
                gx, gy = max(box["x1"] - (rx + w - 1), rx - box["x2"], 0), max(box["y1"] - (ry + h - 1), ry - box["y2"], 0)
                if max(gx, gy) != d:
                    continue
                tiles = [(x, y) for y in range(ry, ry + h) for x in range(rx, rx + w)]
                if all(free(x, y) for x, y in tiles) and not any((x * 3 + y * 11) % 41 == 0 for x, y in tiles):
                    return {"x": rx, "y": ry, "z": 100, "w": w, "h": h}
    return None


@test("the same place for a pile as by the rule, on 24 made-up levels; a fifth of the full reads or fewer")
def _():
    need_lua()
    rng, found, full, plain = random.Random(4), 0, 0, 0
    for n in range(24):
        share = (0.05, 0.6, 0.85, 0.97)[n % 4]
        rows = ["".join("2" if rng.random() < share else rng.choice("134") for _x in range(60)) for _y in range(60)]
        lua, env, w = F.world()
        lua.execute(MAP, env, w, F.T(lua, rows))
        known = lua.table()
        for x, y in ((25, 25), (31, 25)):
            box = {"x1": x, "y1": y, "x2": x + 2, "y2": y + 2, "z": 100}
            want = brute(rows, box, 3, 3, 20)
            got = F.py(env.inside_rect(F.T(lua, box), 3, 3, 20, known))
            assert got == want == F.py(env.inside_rect(F.T(lua, box), 3, 3, 20)), (n, got, want)
            found += got is not None
        g = lua.globals()
        g.N.full = 0
        for x in (25, 31):
            w.shop(F.T(lua, {"type": "Still", "x1": x, "y1": 25}))
        if n % 4 == 0:
            env.report()
            full += g.N.full
            env.dfhack.maps.getTileType = None          # not known by type: every tile asked in full, once
            g.N.full = 0
            env.report()
            plain += g.N.full
    assert 8 <= found < 48 and full * 5 < plain, (found, full, plain)


@test("the kinds of the barrels: the same counts, each barrel asked once")
def _():
    need_lua()
    lua, env, w = F.world()
    lua.execute("""local env, W = ...
        ASKED = 0
        local function box(id, kind) return {id = id, getType = function() ASKED = ASKED + 1 return kind end} end
        local barrel, bag, odd = box(1, 'BARREL'), box(2, 'COFFIN'), {getType = function() return 'BARREL' end}
        for i = 1, 50 do W.item{kind = 'DRINK', flags = {in_inventory = true}, container = barrel} end
        for i = 1, 20 do W.item{kind = 'PLANT', flags = {in_inventory = true}, container = bag} end
        W.item{kind = 'MEAT', flags = {in_inventory = true}, container = odd}
        W.item{kind = 'MEAT', flags = {in_inventory = true}}""", env, w)
    it = F.py(env.item_counts())
    assert it["total"] == 72 and it["in_containers"] == 51 and lua.globals().ASKED == 2, (it, lua.globals().ASKED)


def pacer():
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-bridge-state.lua").read_text(encoding="utf-8")
    part = re.search(r"^GC_ON = true.*?^end$", src, re.M | re.S).group(0)
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute("U = {SPEED_ON = true} PAUSE = 200 "
                "function reqscript() return U end "
                "function collectgarbage(what, v) assert(what == 'setpause') local was = PAUSE PAUSE = v return was end")
    lua.execute(part)
    return lua, lua.globals()


@test("Lua's sweeps wait for 250 MB of new memory over what is held; never sooner than before; switched off: as before")
def _():
    need_lua()
    lua, g = pacer()
    for mb in (190, 140, 260, 210, 105):
        g.gc_pace(mb)
    assert g.PAUSE == 200                                       # too few looks
    g.gc_pace(230)
    assert g.PAUSE == 338 and 105 * g.PAUSE / 100 <= 105 + 250  # held 105: at 355, not at 210
    for _i in range(30):
        g.gc_pace(700)
    assert g.PAUSE == 200                                       # much held: DFHack's own
    for _i in range(30):
        g.gc_pace(40)
    assert g.PAUSE == 400
    lua.execute("U.SPEED_ON = false")
    g.gc_pace(40)
    assert g.PAUSE == 200 and g.GC_WAS is None


finish()
