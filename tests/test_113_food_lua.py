"""(0.113 food) What gives milk, and what a bench has made: lua/ai-herd.lua, ai-util.lua, ai-court-rooms.lua.

    python tests/test_113_food_lua.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402


@test("a cat gives no milk though every caste carries a milking interval; a goat does")
def _():
    need_lua()
    import test_husbandry as H
    lua, env, w = H.world()
    T = H.T
    every = T(lua, {"misc": {"milkable": 20000, "grazer": 0}})
    w.race(1, "CAT", T(lua, {}), every)
    w.race(2, "GOAT", T(lua, {"MILKABLE": True}), every)
    for i, race in enumerate((1, 1, 1, 2)):
        w.unit(T(lua, dict(id=i + 1, race=race, tame=True, sex="f")))
    r = H.py(env.report())
    assert (r["milk_now"], r["milkable"]) == (1, 1), r                  # (before: 4 and 4)
    assert "misc.milkable or 0" not in (ROOT / "lua" / "ai-bridge-report-supplies.lua").read_text(encoding="utf-8")


UTIL = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
env.df = {building_type = {[1] = 'Workshop', [2] = 'Furnace', [3] = 'Statue', [4] = 'TradeDepot'},
          job_type = {[10] = 'StoreItemInStockpile', [11] = 'ConstructBuilding'}, specific_ref_type = {JOB = 5}}
env.dfhack = {items = {getHolderBuilding = function(it) return it.at and {getType = function() return it.at end} or nil end,
                       getHolderUnit = function() end,
                       getSpecificRef = function(it, t) return it.job and t == 5 and {data = {job = it.job}} or nil end},
              job = {getWorker = function(j) return j.worker end, removeJob = function(j) j.item.flags.in_job = false j.item.job = nil return true end}}
env.reqscript = function() return env end
local ok, err = pcall(assert(load(src, 'ai-util', 't', env)))
assert(ok, err)
function piece(at, job, worker) local it = {at = at, flags = {in_job = job ~= nil}}
    if job then it.job = {job_type = job, worker = worker, item = it} end return it end
return env, piece
"""


def util():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua.execute(UTIL, module_src("ai-util.lua"))


@test("a piece still in the bench that made it is the fort's to use; one in a depot or built is not")
def _():
    U, piece = util()
    assert [bool(U.item_loose(piece(at))) for at in (None, 1, 2, 3, 4)] == [True, True, True, False, False]


@test("a way to the store nobody has begun holds no piece; a worker, or a builder's job, does")
def _():
    U, piece = util()
    assert U.idle_haul(piece(1, 10)) is not None
    assert U.idle_haul(piece(1, 10, 7)) is None and U.idle_haul(piece(1, 11)) is None and U.idle_haul(piece(1)) is None


@test("the court sees a rack at the mason's with its haul waiting, and takes it off that haul to build it")
def _():
    U, piece = util()
    from lua_modules_util import module_src
    src = module_src("ai-court-rooms.lua")
    a = src.index("GAME = GAME or {}")
    b = src.index("GAME.bag =")
    f = U.load("U = reqscript('ai-util')\n" + src[a:b], "part", "t", U)
    (f[0] if isinstance(f, tuple) else f)()
    G = U.GAME
    it = piece(1, 10)
    assert G.free(it) and G.let_go(it) and not it.flags.in_job
    busy = piece(1, 10, 7)
    assert not G.free(busy) and not G.let_go(busy)
    assert G.free(piece(1)) and not G.free(piece(4))


if __name__ == "__main__":
    finish()
