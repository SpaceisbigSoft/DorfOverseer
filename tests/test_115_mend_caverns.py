"""0.115, the caverns' mends: a kept survey never says "shut", a hatch over a cavern is never "needless", the far rescue keeps
one of its two barriers shut whatever happens.

    python tests/test_115_mend_caverns.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import features  # noqa: E402
features.load()
import test_106_caverns as C6  # noqa: E402
import test_115_lostfar_rescue as LF  # noqa: E402
import test_115_sixrest_seal as SR  # noqa: E402

DAY = 1200
LUA = ROOT / "lua"


def survey():
    """The ways' survey over a made-up map: HOLE opens a stair of the fort's onto the cavern."""
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(r"""
        local src = ...
        NOW, PASSES, SHAFT, HOLE, UNREAD = 100000, 0, false, false, false
        local env = setmetatable({}, {__index = _G})
        dfhack = {maps = {}}
        local mods = {['ai-util'] = {abs_tick = function() return NOW end, site_get = function(_, d) return d end},
            ['ai-cavern-way'] = {plan_cells = function() return {} end}, ['ai-cavern-feet'] = {capped = function() end},
            ['ai-cavern-lids'] = {holds = function() return true end, WHY = 'x'},
            ['ai-builder'] = {elevation_offset = function() return 0 end}}
        function reqscript(n) return assert(mods[n], n) end
        assert(load(src, 'ways', 't', env))()
        env.READER_FN = function() return function(x, y, z)
            if HOLE and x == 5 and y == 5 and z == 5 then return {shape = 'FLOOR', g = 1} end
            if HOLE and x == 6 and y == 5 and z == 5 then return {shape = 'FLOOR', g = 9, cave = true} end
            if UNREAD and x == 5 and y == 5 and z == 5 then return nil end
            return {shape = 'WALL', g = 0} end end
        env.CELLS_FN = function(bx, by, z, visit) if z == 5 and (HOLE or UNREAD) then visit(5, 5, 1) end end
        env.DIMS_FN = function() return 1, 1 end
        env.GROUPS_FN = function() PASSES = PASSES + 1 return {[1] = true}, 1 end
        env.BREAK_FN = function() return {} end
        env.SHAFTS_FN = function() return {tiles = {}, list = {{project_id = 5, x = 3, y = 3, z = 9, ok = not SHAFT, state = SHAFT and 'open' or 'closed'}}} end
        return env""", (LUA / "ai-cavern-ways.lua").read_text(encoding="utf-8"))
    g = lua.globals()
    d = lua.table_from({"layer": "Cavern1", "z_bottom": 3, "z_top": 8, "plan": lua.table()})
    st = lua.table_from({"state": "breach", "breached": False})

    def report(day):
        g.NOW = 100000 + int(day * DAY)
        out = lua.table()
        env.report(out, d, st)
        return out.ways
    return env, g, d, report


@test("(lua) a way opened while a shaft kept the old survey: never `closed` when the shaft is shut, nor a word to go on; found by the next walk")
def _():
    env, g, d, report = survey()
    assert report(0).closed is True
    g.SHAFT = True
    assert report(1).closed is False
    g.HOLE = True
    w = report(20)
    assert g.PASSES == 1 and w.closed is False and w.complete is False and "shaft" in w.words, dict(w)
    g.SHAFT = False
    w = report(20.5)
    assert w.closed is False and "surveyed again" in w.words, dict(w)
    assert "surveyed again" in str(env.other_way(d, False))
    w = report(20.6)
    assert g.PASSES == 2 and w.closed is False and w.complete is True and w.n_open == 1 and (w.open[1].x, w.open[1].y) == (5, 5), dict(w)


@test("(lua) a walk with a tile unread is not kept for four weeks: walked again after one, as before")
def _():
    _env, g, _d, report = survey()
    g.UNREAD = g.SHAFT = True
    report(0), report(6)
    assert g.PASSES == 1
    report(7.1)
    assert g.PASSES == 2


def hatch(w, below):
    w.G.door(77, 15, 21, "Hatch")
    w.G.tiles["15,21,5"] = "STAIR_DOWN"
    w.G.tiles["15,21,4"] = below
    w.seal([77])
    w.F.found_open(77)
    return w


@test("(lua) a hatch in the hall over a cavern: never `round`, open or locked, and not let go on trial")
def _():
    need_lua()
    for on in (False, True):
        w = hatch(SR.world(on), "FLOOR")
        for _n in range(8):
            assert w.look()[0]["state"] != "round", w.look()
            w.G.t += 300
        assert w.G.blds[77].door_flags.forbidden is True and w.F.frees(15, 21, 5) is False
        w.G.blds[77].door_flags.forbidden = False
        r = w.look()[0]
        assert r["state"] == "open" and not r.get("known"), r


@test("(lua) a door with the hall on both its sides and a cavern at its third: not known harmless; a harmless one's word lasts two days")
def _():
    need_lua()
    w = SR.world()
    r = w.look()[0]
    assert r["state"] == "round" and r["known"] is True, r
    w.G.t += 300
    w.G.blds[1426].door_flags.forbidden = False
    assert w.look()[0]["known"] is True
    w.G.t += 3 * DAY
    assert w.look()[0]["state"] == "open"
    # ground of its own at the third side
    w = SR.world()
    old = w.F.GAME.group
    w.lua.globals().OLD, w.lua.globals().F = old, w.F
    w.lua.execute("F.GAME.group = function(x, y, z) if x == 15 and y == 23 then return 4242 end return OLD(x, y, z) end")
    for _n in range(3):
        r = w.look()[0]
        w.G.t += 300
    assert r["state"] == "round" and not r.get("known") and "parts nothing" not in r["why"], r


@test("planner: a door whose `round` nobody has confirmed is still told to the player")
def _():
    from planner_core import NEEDS_YOU
    n, = SR.told("round")
    assert n.startswith(NEEDS_YOU), n


@test("planner: settings without the key: what is on trial stays off, the rest on")
def _():
    import planner_cavern_ways as W
    for cfg in (None, {}):
        assert not W.switched(cfg, "caverns_far_rescue_on") and not W.switched(cfg, "caverns_apart_on") and W.switched(cfg, "caverns_feet_on")
    assert W.switched({"caverns_far_rescue_on": True}, "caverns_far_rescue_on")


@test("(lua) two go in for the last steps: both are the lock's, both let up")
def _():
    f = LF.Lock()
    f.to_break()
    f.at(("Fikod", 180, 131, 137), ("Momuz, Miner", *f.seen[1][:3]), ("Olin, Miner", *f.seen[0][:3]))
    f.beat()
    assert f.door.locked and sorted(f.p.rescue_far.lost.values()) == [1, 2, 3]


@test("(lua) both hatches gone with the last steps still to be dug: they are called off before the door opens; marks that stay keep it locked")
def _():
    for stays in (False, True):
        f = LF.Lock()
        f.to_break()
        rest = [(c.x, c.y, c.z) for c in f.p.rescue_far.rest.values()]
        for c in rest:
            f.tile(*c, "WALL", 0, designated=True)
        f.w.stub["ai-waterworks"] = f.L.eval("""function(w, stays) return {undesignate = function(l)
            for _, c in ipairs(l) do if not stays then w.tiles[w.k(c.x, c.y, c.z)].designated = nil end end end,
            cancel_dig_jobs = function() return 0 end, job_on = function() return false end} end""")(f.w, stays)
        for s in (f.p.rescue_far.shut_by, f.p.rescue_far.deep):
            f.w.bld[f"{s.x},{s.y},{s.z}"] = None
        r = f.beat()
        if stays:
            assert r.stage == "closing" and f.door.locked, dict(r)
        else:
            assert r.stage == "over" and not f.door.locked and not any(f.w.get(*c).designated for c in rest), dict(r)


@test("(lua) a far rescue at a well no longer watched, after a load: the wells' watcher is asked for and stays")
def _():
    f = LF.Lock()
    f.to_break()
    f.p.phase = "gone"
    assert "watch" in list(f.w.WS.report().todo.values())
    assert f.w.WS.step(False).watch_started


if __name__ == "__main__":
    raise SystemExit(finish())
