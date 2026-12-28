"""(0.119, night of 28 Dec) The War-hold's year 251: the depot outside stood 165 days under its order to be taken down, all six
calls for goods were refused and three human caravans and the one from home went away with nothing. The game's wagon,
EQUIPMENT_WAGON, was taken for a merchant cut off (145 moves in three forts). Two promise checks that could not come true.

    python tests/test_119_ntrade_caravans.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import harness  # noqa: E402
_keep = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in vars(harness).items() if isinstance(v, (int, list, dict))}
with contextlib.redirect_stdout(io.StringIO()):
    import test_109_depot as D  # noqa: E402
    import test_113_nobles_wagons as NW  # noqa: E402
    import test_118c_years_depot as Y  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)
from lua_modules_util import module_src  # noqa: E402
from effects import barony_goods as BG, world_agreements as WA  # noqa: E402

PICK = """
  dfhack = {units = {isDead = function() return false end}}
  local function dep(id, x) return {id = id, x1 = x, x2 = x + 4, y1 = 0, y2 = 4, z = 1, jobs = {}, contained_items = {},
    trade_flags = {}, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end} end
  local old, new = dep(1, 0), dep(2, 20)
  df = {job_type = {DestroyBuilding = 9}, building_item_role_type = {TEMP = 0},
        global = {world = {units = {active = {}}, buildings = {other = {TRADE_DEPOT = {old, new}}}}}}
"""


@test("two depots, the old one coming down: the goods go to the other, and to none when no other stands")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = module_src("ai-trade.lua")
    cut = src[src.index("local function depot()"):src.index("-- Caravans coming or at the depot")]
    got = LuaRuntime(unpack_returned_tuples=True).execute(PICK + cut + """
      local a = depot().id
      old.jobs[1] = {job_type = 9}
      local b = depot().id
      df.global.world.buildings.other.TRADE_DEPOT = {old}
      return a, b, depot() == nil""")
    assert got == (1, 2, True), got


def proven():
    """The inside depot joined and proven by the game's word, the old one standing."""
    lua, B, W, P = D.world()
    D.until("lower")
    assert D.act()["ok"]
    P.inner.accessible = 1
    # the game's way: an order to take down is a job on the building, till somebody does it
    lua.eval("""function(P)
      dfhack.buildings.deconstruct = function(b) table.insert(b.jobs, {job_type = df.job_type.DestroyBuilding, id = 77, flags = {}}) end
      dfhack.job = dfhack.job or {}
      dfhack.job.removeJob = function(j) for i, o in ipairs(P.old.jobs) do if o == j then table.remove(P.old.jobs, i) break end end end
    end""")(P)
    return lua, B, P


def come(lua, P, here=True):
    lua.eval("""function(P, here) P.caravans[1] = here and {trade_state = df.caravan_state.T_trade_state.Approaching,
        time_remaining = 5000} or nil end""")(P, here)


@test("the old depot stays till a caravan has traded inside; a deal at the old one proves nothing")
def _():
    lua, B, P = proven()
    s = D.sec()
    assert s["step"] == "move" and s["waiting"] and "traded" in s["why"], s
    assert not D.act()["ok"] and len(P.old.jobs) == 0
    P.env.traded_at(P.old)
    assert D.sec()["waiting"]
    P.env.traded_at(P.inner)
    assert not D.sec().get("waiting"), D.sec()
    r = D.act()
    assert r["ok"] and r["removed"] == 1 and len(P.old.jobs) == 1, r


@test("War-hold y251: a caravan comes while the old depot is still under the order: called off at the guard's next look, then ordered again")
def _():
    lua, B, P = proven()
    P.env.traded_at(P.inner)
    assert D.act()["ok"] and len(P.old.jobs) == 1
    P.env.guard()
    assert len(P.old.jobs) == 1, "no caravan about: it goes on"
    come(lua, P)
    P.env.guard()
    assert len(P.old.jobs) == 0 and D.sec()["waiting"] and "caravan" in D.sec()["why"], D.sec()
    come(lua, P, False)
    assert D.act()["ok"] and len(P.old.jobs) == 1


@test("a taking-down the AI did not order is left alone")
def _():
    lua, B, P = proven()
    lua.eval("function(P) dfhack.buildings.deconstruct(P.old) end")(P)
    come(lua, P)
    P.env.guard()
    assert len(P.old.jobs) == 1


@test("the game's wagon is EQUIPMENT_WAGON: not taken to the depot as a merchant, and counted as a wagon")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    fake = Y.FAKE.replace("'WAGON'", "'EQUIPMENT_WAGON'")
    env, w = LuaRuntime(unpack_returned_tuples=True).execute(fake, module_src("ai-recovery.lua"))
    assert list(env.caravans().values())[0].cut_off == 1
    d = env.free_caravan(300, False, "depot")
    assert d.ok and list(w.tp.values()) == [1] and list(d.who.values()) == ["DWARF 1"], dict(d)
    got = LuaRuntime(unpack_returned_tuples=True).execute(NW.LUA.replace("u('WAGON'", "u('EQUIPMENT_WAGON'"),
                                                          module_src("ai-reports.lua"), module_src("ai-feat-depot.lua"))
    assert got[0] == 1, got


@test("goods for a barony: 1,223 given on day 84193 stand in DF's sum on day 84221; the check waits for it")
def _():
    assert BG.EFFECTS[0]["within_days"] >= 35 + 2


@test("the liaison's metal is judged at the caravan of the fort's own people alone, and not at the first")
def _():
    was = lambda sold: {"trade": {"home_civ": 300}, "noble_demands": {"barony": {"now": {"exports": sold}}}}     # noqa: E731
    no, yes = {"on_sale": {"BAR:STEEL": False}}, {"on_sale": {"BAR:STEEL": True}}
    for civ in (276, 278, 296, 312):
        assert WA.bought(was(3659), {}, {"civ": civ}, no) is None
    assert WA.bought(was(3659), {}, {"civ": 300}, no) is False and WA.bought(was(3659), {}, {"civ": 300}, yes) is True
    assert WA.bought(was(0), {}, {"civ": 300}, no) is None


finish()
