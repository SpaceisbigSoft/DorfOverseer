"""(0.109.5) No instrument is ordered while those made lie in the fort: lua/ai-carry.lua loose_instruments,
ai-bridge-report-civic.lua chests_open, brain/planner_locations.py.

The night of 24 Dec (0.109.0, forts A, B, C, F): 144 orders, some 700 instruments, and temples at 0 of 5 for up to
five years. Each was filled the season its chest was built: the chests stood suspended over a smoothing mark
(mended by ai-feat-marks in 0.109.1), and the report counted them as standing.
The report used is fort A's own, 3 Moonstone 257, read by 0.109.3 as it loaded that night's save.

    python tests/test_1095_instruments.py
"""

from __future__ import annotations

import ast
import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_locations import _location_supply_rules  # noqa: E402

RAW = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1072/a-y257-winter.json.gz").read_bytes()))


def report(loose=None, unbuilt=False):
    """Fort A; with what the new bridge adds: the loose instruments, and temple 7's chest (building 1153) unbuilt."""
    s = copy.deepcopy(RAW)
    if loose is not None:
        s["locations"]["loose_instruments"] = loose
    if unbuilt:
        next(e for e in s["locations"]["list"] if e["id"] == 7)["chests_open"] = 1
    return s


def const(file, name):
    """A text constant of another test file, without running its tests."""
    body = ast.parse((ROOT / "tests" / file).read_text(encoding="utf-8")).body
    return next(n.value.value for n in body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == name)


def ask(s, **cfg):
    p, n = [], []
    _location_supply_rules(s, {**PLANNER_CONFIG, **cfg}, p, n)
    return [x for x in p if x.rule == "instruments"], [x for x in n if x.startswith("instruments kept")]


@test("the real report is the fault's: temple 7 at 0 of 5, its chest counted, and that chest unbuilt for 1,326 days")
def _():
    t = next(e for e in RAW["locations"]["list"] if e["id"] == 7)
    assert (t["have"]["instruments"], t["want"]["instruments"], t["chests"], t["zones"]) == (0, 5, 1, [1152])
    box = next(r for r in RAW["built_watch"]["list"] if r["kind"] == "Box")
    assert box["days"] == 1326 and box["why"] == "Waiting for carve/smooth/engrave", box
    assert ask(report())[0], "an older bridge says nothing of loose ones: ordered as before"


@test("280 lie in the fort: none ordered, and the note says why; the chest standing, that they wait to be carried")
def _():
    p, n = ask(report(280, True))
    assert not p and len(n) == 1 and "a temple 0 of 5" in n[0] and "280 made already" in n[0], (p, n)
    assert "1 of these places waits for the chest to be built" in n[0], n
    p, n = ask(report(5))
    assert not p and "wait to be carried there" in n[0], (p, n)


@test("fewer than are missing: only the difference is ordered; the switch off, as before")
def _():
    p, n = ask(report(3))
    assert [x.action["amount"] for x in p] == [2] and "3 more lie in the fort" in p[0].reason and not n, (p, n)
    assert ask(report(0))[0][0].action["amount"] == 5
    assert ask(report(280, True), instruments_wait_on=False)[0][0].action["amount"] == 5


@test("the whole plan of that day: the order goes out on the old report and not with 280 lying there")
def _():
    def acts(s):
        return [x.action["type"] for x in plan(s, Memory(), dict(PLANNER_CONFIG))[0]]
    assert "order_instrument" in acts(report()) and "order_instrument" not in acts(report(280, True))


@test("lua: loose are the hand-held ones in reach, in no chest, not promised, not in a location's zone")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    game = const("test_1092_carry.py", "GAME").replace(
        "return W.t end}", "return W.t end, item_free = function(it, allow) return not it.unfree and allow.in_job end}", 1)
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(game, (ROOT / "lua" / "ai-carry.lua").read_text(encoding="utf-8"))
    env.W.add(2, "TOY", 5)                              # promised to a location: DF counts it as there
    env.W.add(3, "TOY", 5, "StoreItemInStockpile")      # on its way to a stockpile: loose
    setup = r"""
    local env, other = ..., {}
    local function put(id, x, o)
        local it = env.W.items[id] or {id = id, x = x}
        it.subtype, it.held, it.unfree = {flags = {PLACED_AS_BUILDING = o.placed}}, o.held, o.unfree
        other[#other + 1] = it
    end
    env.df.global.world.items = {other = {INSTRUMENT = other}}
    env.dfhack.items.getHolderBuilding = function(it) return it.held end
    put(102, 5, {}) put(103, 5, {})
    put(201, 7, {}) put(202, 8, {})                 -- two on the floor
    put(203, 7, {held = {}}) put(204, 7, {placed = true}) put(205, 7, {unfree = true})
    put(206, 99, {}) put(207, 30, {})               -- out of reach; in the tavern's zone
    return {{x1 = 25, x2 = 35, y1 = 0, y2 = 3, z = 1}}
    """
    zones = lua.execute(setup, env)
    assert env.loose_instruments(zones) == 3, env.loose_instruments(zones)
    assert env.loose_instruments(None) == 4
    env.df["global"].world["items"] = None
    assert env.loose_instruments(zones) is None      # can't say: ordered as before


@test("lua: the report tells a chest that stands from one placed, and counts loose ones only for a location in want")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    H = lua.execute(const("test_bridge_memory.py", "HARNESS"), (ROOT / "lua" / "ai-bridge.lua").read_text(encoding="utf-8"), str(ROOT / "lua"))
    M = H.module()
    lua.execute("""local M, df, dfhack = ...
        df.abstract_building_type = {[1] = 'TEMPLE'}
        df.building_type = {[2] = 'Box'}
        local function box(stage) return {getType = function() return 2 end, x1 = 1, y1 = 1,
            getBuildStage = function() return stage end, getMaxBuildStage = function() return 1 end} end
        T_ZONES = {[50] = {id = 50, contained_buildings = {box(0)}}, [51] = {id = 51, contained_buildings = {box(1)}}}
        df.building = {find = function(id) return T_ZONES[id] end}
        HAVE = 0
        local function temple(id, zone, have) return {id = id, flags = {}, occupations = {}, getType = function() return 1 end,
            getContents = function() return {desired_instruments = 5, count_instruments = have or HAVE, building_ids = {zone}} end} end
        dfhack.world.getCurrentSite = function() return {buildings = {temple(7, 50), temple(5, 51, 5)}} end
        local rq = M.reqscript
        M.reqscript = function(n)
            if n == 'ai-carry' then return {loose_instruments = function(z) ASKED = #z return 280 end} end
            return rq(n)
        end""", M, H.df, H.dfhack)
    r = M.get_locations()
    a, b = r.list[1], r.list[2]
    assert (a.chests, a.chests_open, b.chests, b.chests_open) == (1, 1, 1, None), (dict(a), dict(b))
    assert r.loose_instruments == 280 and lua.globals().ASKED == 2
    lua.execute("HAVE = 5")
    assert M.get_locations().loose_instruments is None


if __name__ == "__main__":
    finish()
