"""(0.117, Codex's reading of the whole) What it found in the game's side, true and mended.

    python tests/test_117d_mendD_lua.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda: None
import test_106_drop as DR  # noqa: E402
import test_109_ambush as AM  # noqa: E402
import test_109_beast_bait as BA  # noqa: E402
import test_110_army_size as AR  # noqa: E402
import test_111_soldiers_life as SL  # noqa: E402
import test_117_digging_hall as DH  # noqa: E402
import test_117_speed_cistern as SC  # noqa: E402
harness.finish = _end
harness.RESULTS[:] = _keep
from lupa.lua53 import LuaRuntime  # noqa: E402

DAY = 1200


@test("a squad sent home: its glassmaker has the one place before a veteran; with none for him his captain stays with him")
def _():
    head = AR.LUA.split("local K = env.kept_trades()")[0]
    body = r"""
local real = env.reqscript
env.reqscript = function(n) if n == 'ai-glass-draft' then return {kept = function() return {[51] = true} end} end return real(n) end
local free = 0
for i = 0, 9 do if squads[101].positions[i].occupant == -1 then free = free + 1; if free > 1 then squads[101].positions[i].occupant = 999 end end end
local d = env.disband({disband = 100, into = {101}, dry_run = true})
assert(d.disbanded == 100 and #d.moved == 1 and d.moved[1].unit_id == 51, 'the place is the glassmaker\'s')
d = env.disband({disband = 100, dry_run = true})
assert(not d.disbanded and d.kept == 2, 'told as it will be')
d = env.disband({disband = 100})
assert(d.ok and d.kept == 2 and not d.disbanded, d.kept)
assert(units[50].military.squad_id == 100 and units[51].military.squad_id == 100 and units[53].military.squad_id == -1)
"""
    LuaRuntime(unpack_returned_tuples=True).execute(head + body, (ROOT / "lua" / "ai-army.lua").read_text(encoding="utf-8"))


@test("training given back: a month the player set stays his, the other eleven are whole again")
def _():
    src = SL.LUA.split("-- drink: the AI's two")[0] + r"""
local function low(m) return squads[100].schedule.routine[1].month[m].orders[0] end
assert(env.share({squad_id = 100, train = 6}).ok)
low(3).min_count = 4
assert(env.share_over().ok)
assert(low(3).min_count == 4 and low(5).min_count == 10 and low(11).min_count == 10, low(5).min_count)
"""
    LuaRuntime(unpack_returned_tuples=True).execute(src, (ROOT / "lua" / "ai-soldiers.lua").read_text(encoding="utf-8"))


@test("the Drop: no door is locked on citizens beyond it, nor another way's by an old Drop; one that would not unlock is still remembered")
def _():
    def shut_in():
        W, lua, _s = DR.built(shaft=True)
        W["doors"][9] = False
        DR.place(W, lua, "dwarf", 2, 0, 1, uid=33)
        c = list(W["env"]["parts"](W["store"]["site"])["deck"].values())[0]
        W["set"](c["x"], c["y"], c["z"], "EMPTY")
        return W, lua
    W, lua = shut_in()
    DR.do(W, lua, shaft=True)
    assert W["doors"][9] is True
    W, lua = shut_in()
    lua.execute("local W = ...; W.env.GAME.below = function() return 2 end", W)
    DR.do(W, lua, shaft=True)
    assert W["doors"][9] is False
    W, lua = shut_in()
    W["wayrec"]["started"] = 78
    DR.do(W, lua, shaft=True)
    assert W["doors"][9] is False
    W, lua, _s = DR.built()
    W["store"]["door_held"], W["doors"][9] = True, True
    lua.execute("local W = ...; W.lock = W.env.GAME.lock_door; W.env.GAME.lock_door = function() error('no') end", W)
    st = W["env"]["GAME"]["way_status"](W["wayrec"])
    W["env"]["free_door"](W["store"], W["wayrec"], st)
    assert W["store"]["door_held"] is True
    lua.execute("local W = ...; W.env.GAME.lock_door = W.lock", W)
    W["env"]["free_door"](W["store"], W["wayrec"], st)
    assert not W["store"]["door_held"] and W["doors"][9] is False


@test("a trap's wall on order for a month is watched on: its mason may yet build it from inside")
def _():
    W, lua, _s = DR.built(stop="lid")
    W["store"]["lidded"] = W["tick"] - 31 * DAY
    W["env"]["beat"](lua.table_from({}))
    assert W["store"]["lidded"]
    W["work"]()
    W["env"]["beat"](lua.table_from({}))
    assert not W["store"]["lidded"]
    lua, W = AM.world()
    while AM.act(lua, W, dry_run=True)["stage"] != "lid":
        AM.act(lua, W)
        W.work()
    AM.act(lua, W)
    W.store.lidded = W.tick - 31 * DAY
    W.env.beat(lua.table_from({}))
    assert W.store.lidded


@test("the bait room: a hole through its roof spoils it; the rock of a site given up is let go")
def _():
    lua, W = BA.world()
    lua.execute("local W = ...; W.env.GAME.keep_off = function(t) W.kept = t end", W)
    for _i in range(3):
        assert BA.act(lua, W)["ok"]
        W.work()
    assert BA.sec(W)["state"] == "ready" and W.kept is not None
    c = list(W.env.parts(W.store.site).room.values())[2]
    W.set(c.x, c.y, c.z + 1, "EMPTY")
    r = BA.sec(W)
    assert r["state"] == "spoilt" and "hole over it" in r["why"], r
    W.store.site = None
    BA.sec(W)
    assert W.kept is None


@test("a hall's tiles put back often enough take no place among the sixty looked at")
def _():
    DH._reset()
    _a, b, near, _last = DH.two_levels()
    for x, y in near:
        DH.W.jobs[f"{x},{y},63"] = None
    p = DH.E.project(b)
    was, DH.B.HALL_LOST_MAX = DH.B.HALL_LOST_MAX, 1
    try:
        d = DH.B.dig_progress(p)
        assert d.redig_due == 1 and d.hall_redig_due == 1
        first = list(DH.B.hall_lost(p, DH.LUA.table()).values())[0]
        p.redug = DH.LUA.table_from({f"{first.x},{first.y},63": 3})
        assert DH.B.dig_progress(p).redig_due == 1
    finally:
        DH.B.HALL_LOST_MAX = was


@test("a cistern's level way in: an open roof over its tunnel is no fault (the search takes it), higher water it joined since is")
def _():
    seen = 0
    for seed in range(60):
        lua, B = SC.fort(seed, seed % 9, False)
        r = B.plan_cistern(1, 1, lua.table_from({"tunnel": (8, 16, 30)[seed % 3], "seconds": 1e9}))
        plan = r[0] if isinstance(r, tuple) else r
        if plan is None or plan.shaft is not None or len(list(plan.tunnel_path.values())) < 2:
            continue
        seen += 1
        W, zi, q, w = SC.RH.BW, plan.intake_z or plan.cistern.z, plan.tunnel_path[1], plan.water
        assert B.cistern_plan_valid(plan) is True
        old = W.get(q.x, q.y, zi + 1)
        W.set(q.x, q.y, zi + 1, lua.table_from({"shape": "EMPTY"}))
        assert B.cistern_plan_valid(plan) is True, B.cistern_plan_valid(plan)
        W.set(q.x, q.y, zi + 1, old)
        W.set(w.x, w.y, zi + 1, lua.table_from({"shape": "EMPTY", "liquid": True, "depth": 7}))
        r = B.cistern_plan_valid(plan)
        assert isinstance(r, tuple) and r[0] is False and "up a level" in r[1], r
    assert seen, "no level way in among the made-up forts"


if __name__ == "__main__":
    finish()
