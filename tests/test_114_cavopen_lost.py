"""0.114 cavopen: a cavern is open when it joins the fort's ground, not that of a dwarf lost on its floor.

Game 4 (28 Galena and 3 Limestone 257): "Cavern1 is open to the fort's ground" with every way shut, one messenger below.

    python tests/test_114_cavopen_lost.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("tests", "brain"):
    sys.path.insert(0, str(ROOT / d))

from lupa.lua53 import LuaRuntime  # noqa: E402

import test_i6_speed as I6  # noqa: E402
from features.f_caverns import FEATURE  # noqa: E402
from planner_cavern_ways import LUA_SWITCHES  # noqa: E402

TESTS = []
FORT, CAVE, OTHER = 1, 7, 9          # walk groups: the fort's, the cavern floor's, another


def test(name):
    def deco(fn):
        TESTS.append((name, fn))
        return fn
    return deco


# A small map. Tiles: {group, cave, block feature}; the fort at z 60, Cavern1 at z 40, a river (a feature, no cavern) at z 61.
WORLD = r"""
local scan, report, base = ...
local W = {group = {}, inside = 1, switch = true, buildings = {}, lookups = 0, calls = {}}
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
local dfh = setmetatable({}, {__index = base and base.dfhack or nil})
dfh.maps = setmetatable({
    getWalkableGroup = function(p) W.lookups = W.lookups + 1; return W.group[key(p.x, p.y, p.z)] or 0 end,
    getTileFlags = function(x, y, z) return {feature_global = z <= 45 and not W.dug[key(x, y, z)], feature_local = z == 61} end,
    getTileBlock = function(x, y, z)
        if type(x) == 'table' then x, y, z = x.x, x.y, x.z end
        local des = {}
        for lx = 0, 15 do
            des[lx] = setmetatable({}, {__index = function(_, ly)
                return {hidden = not W.group[key(x // 16 * 16 + lx, y // 16 * 16 + ly, z)]} end})
        end
        return {global_feature = z <= 45 and 5 or -1, designation = des} end,
}, {__index = base and base.dfhack.maps or nil})
W.dug = {}
local env = setmetatable({dfhack = dfh, df = {global = {world = {buildings = {all = W.buildings}}}}}, {__index = _G})
env.reqscript = function(n)
    if n == 'ai-gates' then return {fort_interior = function()
        if W.inside == 'throws' then error('boom') end
        return W.inside and {group = W.inside} or nil end} end
    if n == 'ai-cavern-ways' then return {switch = function(k) W.asked = k; return W.switch end} end
    error('no ' .. n)
end
assert(load(scan, 'ai-cavern-scan', 't', env))()
function W.put(x, y, z, g, dug) W.group[key(x, y, z)] = g; if dug then W.dug[key(x, y, z)] = true end end
function W.build(x, y, z, locked, plain)
    local b = {centerx = x, centery = y, z = z}
    if not plain then b.door_flags = {forbidden = locked} end
    W.buildings[#W.buildings + 1] = b
end
-- the reading as the deep section makes it: {open, open_at, lost}
function W.read(cits, old)
    local groups = {}
    for _, p in ipairs(cits) do
        local g = dfh.maps.getWalkableGroup(p)
        if g ~= 0 then groups[g] = true end
    end
    local fort, lost = groups, nil
    if not old then fort, lost = env.fort_groups(cits, groups, {[5] = 'Cavern1'}) end
    env.CAVERN_SCAN = nil
    local out = env.scan({{name = 'Cavern1', blocks = {{0, 0, 40}, {16, 0, 40}, {32, 0, 40}}}}, fort, cits, 'm', 0)
    return out.Cavern1.open, lost and lost.Cavern1 or 0
end
return W
"""


class Map:
    def __init__(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.W = self.lua.execute(WORLD, I6.SCAN_SRC, None, None)
        for x in range(0, 48):                      # the cavern's floor, all seen, one walk
            for y in range(0, 16):
                self.W.put(x, y, 40, CAVE)
        for x in range(0, 20):
            self.W.put(x, 5, 60, FORT)
        self.cits = [(x, 5, 60) for x in range(5)]

    def read(self, cits=None, old=False):
        rows = self.lua.table_from([self.lua.table_from({"x": x, "y": y, "z": z}) for x, y, z in (cits or self.cits)])
        return tuple(self.W.read(rows, old))


@test("the fault: one dwarf lost on a sealed cavern's floor: it read open, now shut, and the lost one is counted")
def _():
    m = Map()
    assert m.read() == (False, 0)
    lost = m.cits + [(10, 10, 40)]
    assert m.read(lost, old=True) == (True, 0)
    assert m.read(lost) == (False, 1), m.read(lost)
    assert m.read(lost + [(11, 10, 40)]) == (False, 2)
    m.W.build(20, 3, 50, True)                       # the locked hatch over the well's old stair, whatever its tile says
    m.W.put(20, 3, 50, CAVE)
    assert m.read(lost) == (False, 1)


@test("a truly open cavern (one walk with the fort) reads open, with a dwarf below, with many, with nobody")
def _():
    m = Map()
    for x in range(0, 48):
        for y in range(0, 16):
            m.W.put(x, y, 40, FORT)
    assert m.read() == (True, 0)
    assert m.read(m.cits + [(10, 10, 40)]) == (True, 0)
    assert m.read([(x, 10, 40) for x in range(9)] + m.cits) == (True, 0)
    assert m.read([(10, 10, 40)]) == (True, 0)       # everybody below


@test("the fort in two halves, the cavern open to the one: any citizen off the cavern's tiles there, or anything built, says open")
def _():
    m = Map()
    m.W.put(30, 3, 50, CAVE)                         # a room of the half joined to the cavern
    lost = m.cits + [(10, 10, 40)]
    assert m.read(lost + [(30, 3, 50)]) == (True, 0)
    m.W.put(31, 3, 40, CAVE, True)                   # dug rock on the cavern's own level: no cavern tile
    assert m.read(lost + [(31, 3, 40)]) == (True, 0)
    m.W.build(30, 3, 50, None, True)                 # a bed
    assert m.read(lost) == (True, 0)
    m = Map()
    m.W.put(30, 3, 50, CAVE)
    m.W.build(30, 3, 50, False)                      # a door that is not locked
    assert m.read(m.cits + [(10, 10, 40)]) == (True, 0)
    m = Map()
    m.W.build(20, 10, 40, None, True)                # a farm on the cavern floor: the fort lives there
    assert m.read(m.cits + [(10, 10, 40)]) == (True, 0)


@test("the fort's inside, or most citizens, on the cavern's ground: open")
def _():
    m = Map()
    lost = m.cits + [(10, 10, 40)]
    m.W.inside = CAVE
    assert m.read(lost) == (True, 0)
    m.W.inside = OTHER
    assert m.read([(0, 5, 60)] + [(x, 10, 40) for x in range(3)]) == (True, 0)       # three below, one above
    assert m.read([(0, 5, 60), (1, 10, 40)]) == (True, 0)                            # as many as above


@test("any doubt keeps the old reading: no known inside, an error, an unread tile, a feature of no cavern, the switch off")
def _():
    m = Map()
    lost = m.cits + [(10, 10, 40)]
    for inside in (None, 0, "throws"):
        m.W.inside = inside
        assert m.read(lost) == (True, 0), inside
    m.W.inside = FORT
    m.W.switch = False
    assert m.read(lost) == (True, 0) and m.W.asked == "lost"
    m.W.switch = True
    m.W.put(12, 5, 61, CAVE)                         # a river's tile up in the same walk
    assert m.read(lost + [(12, 5, 61)]) == (True, 0)
    assert m.read(lost) == (False, 1)


@test("nobody on a cavern's tile: nothing more is read than before (no building walked, no switch asked)")
def _():
    m = Map()
    m.W.build(3, 5, 60, None, True)
    m.read()
    assert m.W.asked is None


@test("get_deep hands the caverns the fort's groups and the beasts all of them; the walls' look goes on for the lost")
def _():
    src = (ROOT / "lua" / "ai-bridge-report-world.lua").read_text(encoding="utf-8")
    deep = src[src.index("function get_deep()"):src.index("function get_others_on_map()")]
    assert "deep_scan(layers, cit_list, fort)" in deep and "fort[g]" in deep
    assert "if row.open or row.lost then" in deep and "row.open and fort or groups" in deep
    assert deep.count("on_foot_or_afloat(u, g, groups, true)") == 2                     # can_reach_dwarves: the lost one is reached too


@test("get_deep itself: one citizen on a cavern's floor cut off from the fort: shut, `lost` 1; joined to it: open")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    base = lua.execute(I6.SECTIONS_FAKE)()
    env = lua.execute(I6.HUB, base, I6.bridge_part_src("ai-bridge-report"), None, I6.SCAN_SRC, I6.slices_env(lua))
    put = lua.eval("""function(base, scan, cave)
        base.dfhack.maps.getWalkableGroup = function(p) return p.z <= 45 and cave or 1 end
        local n = 0
        for _, u in pairs(base.dfhack.units.getCitizens(true)) do n = n + 1; if n == 1 then u.pos = {x = 5, y = 5, z = 32} end end
        scan.reqscript = function(n)
            if n == 'ai-gates' then return {fort_interior = function() return {group = 1} end} end
            if n == 'ai-cavern-ways' then return {switch = function() return true end} end
            error('no ' .. n) end
        scan.CAVERN_SCAN = nil
        return n
    end""")
    scan = env.reqscript("ai-cavern-scan")
    assert put(base, scan, CAVE) > 2
    rows = [c for c in env.get_deep().caverns.values() if c.discovered]
    assert rows and not any(c.open for c in rows) and [c.lost for c in rows if c.lost] == [1], [(c.name, c.open, c.lost) for c in rows]
    put(base, scan, FORT)
    rows = [c for c in env.get_deep().caverns.values() if c.discovered]
    assert any(c.open for c in rows) and not any(c.lost for c in rows), [(c.name, c.open, c.lost) for c in rows]


@test("the switch: on trial, off as shipped, sent to the bridge as `lost`, kept there when off")
def _():
    assert FEATURE["config"]["caverns_lost_on"] is False and LUA_SWITCHES["lost"] == "caverns_lost_on"
    assert "'lost'" in (ROOT / "lua" / "ai-cavern-ways.lua").read_text(encoding="utf-8")


if __name__ == "__main__":
    bad = 0
    for name, fn in TESTS:
        try:
            fn()
            print("ok  ", name)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL", name, type(e).__name__, e)
    print(f"{len(TESTS) - bad} passed, {bad} failed")
    sys.exit(1 if bad else 0)
