"""(0.113 hatch) Two files read a locked hatch over a shaft against each other (safe from below: ai-cavern-ways; breakable:
ai-cavern-feet). One answer now, the careful one (lua/ai-cavern-lids.lua), and the bench scene that asks the game.

    python tests/test_113_hatch_lids.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import scenario_defs as SD  # noqa: E402
import scenario_hatch as SH  # noqa: E402
import test_106_caverns as C6  # noqa: E402
import test_113_oldstairs_cut as O  # noqa: E402
from effects import hatch_lids as E  # noqa: E402

T, ll = C6.T, C6.ll


def world(on=True):
    L, w = C6.e_world()
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    w.C.set_switches(T(L, {"lids": on}), False)
    return L, w


@test("(lua) one answer: open air, a stair or water below it, a cavern floor beside it, a tile not read: it may be broken; whole rock round it: not")
def _():
    need_lua()
    L, w = world()
    lids = L.eval("function(C) return getmetatable(C).__index.reqscript('ai-cavern-lids') end")(w.C)
    read = w.WS.builder().tile_info
    at = T(L, {"x": 60, "y": 60, "z": 100})
    assert lids.may_break(at, read) is False and lids.holds(at, read) is True
    for shape in ("EMPTY", "STAIR_UPDOWN", "FLOOR", "RAMP"):
        w.set(60, 60, 99, shape)
        assert lids.may_break(at, read) == (True, "below"), shape
    w.set(60, 60, 99, "WALL")
    w.set(61, 61, 100, "FLOOR")                      # the fort's own floor beside it: no beast's way
    assert lids.may_break(at, read) is False
    w.set(61, 61, 100, "FLOOR", True)
    assert lids.may_break(at, read) == (True, "beside") and lids.holds(at, read) is False
    assert lids.may_break(at, L.eval("function() return nil end")) == (True, "unread")
    assert lids.may_break(at, L.eval("function() error('x') end")) == (True, "unread")
    w.C.set_switches(T(L, {"lids": False}), False)
    assert lids.holds(at, read) is True


@test("(lua) the rescue stair, walls whole, the well's drop beside it, its hatch locked: no longer called shut; off: as before. Our own people's walk still ends at the lock")
def _():
    need_lua()
    for on in (True, False):
        L, w = world(on)
        C6.wall_all(w)
        row = ll(w.F.report())[0]
        assert row.closed is (not on) and row.due is None, (on, dict(row))
        assert (row.why or "").endswith("may break that from below") is on, row.why
        assert w.F.capped(134, 131, 140) is (not on) and w.F.locked(134, 131, 140) is True
        w.bld["134,131,143"].locked = False
        row = ll(w.F.report())[0]
        assert "not locked" in row.why and w.F.locked(134, 131, 140) is False


@test("(lua) the way's last tile: a well's shaft, its hatch shut or watched, counts open now and is said so; one into another cavern does not; off: as before")
def _():
    need_lua()
    for on in (True, False):
        for state in ("closed", "open"):
            L, w = world(on)
            w.list[1].rescue = None
            w.list[1].gate_state = state
            for z in range(137, 143):
                w.tiles[w.k(134, 131, z)] = None
                w.groups[w.k(134, 131, z)] = None
            d = C6.way_rec(L, w)
            st = T(L, {"state": "breach", "bridge": {"built": True}, "bridge_linked": True, "bridge_up": True})
            r = C6.gate(L, w, d, st)
            if on:
                assert "a shaft at x135" in r.error and "may break that from below" in r.error, r.error
                assert w.C.verdict(d).closed is False and w.C.verdict(d).shafts == 0
                d.z_bottom, d.z_top = 60, 100              # its shaft comes out far over this cavern
                assert C6.gate(L, w, d, st) is None
            else:
                assert r is None and w.C.verdict(d).shafts == 1


@test("(lua) the well's top step floored over: the stair counts shut again, by the floor; who may be shut in is still asked by the lock")
def _():
    need_lua()
    f = O.Well()
    f.w.env_t = T(f.L, {"material": "CONSTRUCTION"})
    for x in range(133, 136):
        for y in range(130, 133):
            if (x, y) != (134, 131):
                f.w.set(x, y, 137, "WALL", False, f.w.env_t)       # (the drop's own tile there too: the four over it stay air)
    stair = lambda: next(r for r in ll(f.w.F.report()) if r.kind == "well")  # noqa: E731
    assert stair().closed is False and f.w.F.capped(134, 131, 140) is False and f.cut.floored(f.w.list[1]) is False
    f.w.set(134, 131, 166, "FLOOR", False, f.w.env_t)
    assert f.cut.floored(f.w.list[1]) is True and f.w.F.capped(134, 131, 140) is True and stair().closed is True, dict(stair())
    f.w.bld["134,131,143"].locked = False
    assert f.w.F.capped(134, 131, 140) is False


@test("the brain: the switch goes over, on as shipped; the measures count a stair held by its hatch alone")
def _():
    from features.f_caverns import FEATURE
    import planner_cavern_ways as W
    assert FEATURE["config"]["caverns_lids_on"] is True and W.LUA_SWITCHES["lids"] == "caverns_lids_on"
    row = {"kind": "well", "closed": False, "air": 5, "walls_left": 0}
    r = {"caverns": {"feet": [row, dict(row, closed=True), dict(row, walls_left=2), dict(row, hatch_lost=True)]}}
    assert E.by_hatch(r) == 2 and E.lost(r) == 1 and E.by_hatch({}) is None and E.lost({"caverns": 3}) is None


# --- the scene --------------------------------------------------------------------------------------

SIM = r"""
local src = ...
local W = {t = 0, tiles = {}, set = {}, folk = {{x = 50, y = 50, z = 20}}, locked = true, there = true, beast = nil, breaks = 2, built = true}
local e = setmetatable({}, {__index = _G})
assert(load(src, 'ai-scenario-hatch', 't', e))()
local G = e.GAME
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.shape = function(x, y, z) return W.tiles[k(x, y, z)] or (z == 20 and 'FLOOR' or 'WALL') end
G.now = function() return W.t end
G.citizens = function() return W.folk end
G.group = function(p) return W.shape(p.x, p.y, p.z) == 'FLOOR' and 1 or 0 end
G.tile = function(x, y, z)
    return {shape = W.shape(x, y, z), material = 'STONE', liquid = W.wet and W.wet(x, y, z) or false}
end
G.set = function(p, name) local was = W.shape(p.x, p.y, p.z); W.tiles[k(p.x, p.y, p.z)] = name; W.n = (W.n or 0) + 1 return was end
G.build = function(p, cover) W.cover = cover; if W.built then return 77 end return nil, 'build-now did not finish it' end
G.standing = function() return W.there end
G.lock = function(id, cover, on) if cover ~= 'hatch' then return true end if on ~= nil then W.locked = on end return W.locked end
G.ours = function() return W.ours == true end
G.beast = function() return W.beast end
G.races = function() return {{id = 'FB_WALK', index = 1, flier = false}, {id = 'FB_LOUD', index = 2, flier = true}, {id = 'FB_FLY', index = 3, flier = true}} end
G.quiet = function(r) return r.id ~= 'FB_LOUD' end
G.breaks = function() return W.breaks end
G.begin = function(scene, fn) W.run = {start = W.t, scene = scene}; W.fn = fn return W.run end
W.T = {danger_about = function() return W.danger end, plain_name = function() return 'a goblin' end,
       put_beast = function(race, pos, more) W.at = pos; more.ok, more.units, more.race = true, {900}, race return more end}
W.stage = function(cover, foot, dry) return e.stage({cover = cover, foot = foot}, dry == true, W.T) end
W.game = G
W.look = function(dt) W.t = W.t + dt; W.fn(W.run, W.run.scene); W.run.looked = W.t return W.run.scene end
W.where = function(x, y, z) W.beast = {x = x, y = y, z = z} end
W.count = function() local n = 0 for _ in pairs(W.tiles) do n = n + 1 end return n end
return W
"""


def scene(cover="hatch", foot="air"):
    from lupa.lua53 import LuaRuntime
    w = LuaRuntime(unpack_returned_tuples=True).execute(SIM, (ROOT / "lua/ai-scenario-hatch.lua").read_text(encoding="utf-8"))
    r = w.stage(cover, foot)
    assert r.ok is True, dict(r)
    return w, r


def judged(w, name="hatch", final=False, day=1.0):
    def py(v):
        return {k: py(x) for k, x in v.items()} if hasattr(v, "items") else v
    tr = SD.Track(SD.SCENARIOS[name], {"units": [900], "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
    tr.start, tr.now = 0, int(day * SD.DAY)
    tr.last = {"scene": {"op": "hatch", "scene": py(w.run.scene)}}
    return SH._lid(tr, tr.rule, final)


@test("(lua) the scene is built in whole rock under the fort's floor, six tiles from anybody; a dry run, wet rock, a threat, no such beast: nothing touched; a hatch that won't be built: all put back")
def _():
    need_lua()
    w, r = scene()
    p = r.cover_at
    assert max(abs(p.x - 50), abs(p.y - 50)) == 6 and p.z == 20 and r.race == "FB_FLY" and w.cover == "hatch"
    assert w.shape(p.x, p.y, 20) == "OpenSpace" and w.shape(p.x, p.y, 16) == "OpenSpace" and w.shape(p.x + 1, p.y, 16) == "WALL"
    assert (w.at.x, w.at.y, w.at.z) == (p.x + 2, p.y + 2, 14) and w.shape(p.x + 2, p.y + 2, 14) == "StoneFloor1" and w.count() == 55
    w, r = scene("hatch", "stair")
    p = r.cover_at
    assert r.race == "FB_WALK" and [w.shape(p.x, p.y, z) for z in (14, 15, 19, 20)] == ["StoneStairU", "StoneStairUD", "StoneStairUD", "StoneStairD"]
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua/ai-scenario-hatch.lua").read_text(encoding="utf-8")
    for change, word in (("W.wet = function(x, y, z) return z == 17 end", "whole rock"), ("W.danger = {}", "threat"), ("W.breaks = 1", "breaks buildings"),
                         ("W.folk = {}", "could not be read"), ("W.built = false", "did not finish")):
        L = LuaRuntime(unpack_returned_tuples=True)
        w = L.execute(SIM, src)
        L.execute("local W = ... " + change, w)
        r = w.stage("hatch", "air")
        assert not r.ok and word in r.error, (change, dict(r))
        assert w.count() == 0 or all(w.tiles[k] in ("WALL", "FLOOR") for k in w.tiles), change
        assert w.run is None
    w = LuaRuntime(unpack_returned_tuples=True).execute(SIM, src)
    assert w.stage("hatch", "air", True).dry_run is True and w.count() == 0
    assert w.stage("curtain", "air", True).rejected is True and w.stage("curtain", "air").ok is False      # (0.116: asked again only by a dry look)


@test("(lua) what is seen and judged: broken by the beast below it, taken down by our own, gone with the beast far off, passed as it stood")
def _():
    need_lua()
    w, r = scene()
    p = r.cover_at
    w.where(p.x, p.y, 19)
    for _i in range(200):
        s = w.look(5)
    assert s.under == 1000 and s.near == 1 and judged(w) is None
    w.there = False
    s = w.look(5)
    assert s.by == "beast" and s.broken_at == 1005
    got = judged(w)
    assert got[0] == "fail" and "broken from below by FB_FLY" in got[1][0] and "1005 ticks" in got[1][0], got
    for ours, far, by in ((True, False, "ours"), (False, True, "unknown")):
        w, r = scene()
        p = r.cover_at
        w.ours = ours
        w.where(p.x, p.y, 14 if far else 19)
        w.look(5)
        w.there = False
        assert w.look(5).by == by and judged(w)[0] == "void", by
    w, r = scene()
    p = r.cover_at
    w.where(p.x, p.y, 20)
    assert w.look(5).passed_at and judged(w)[0] == "fail" and "passed as it stood" in judged(w)[1][0]
    w, r = scene()
    w.where(1, 1, 14)
    w.look(5)
    w.beast = None
    assert w.look(5).gone_at and judged(w)[0] == "void"


@test("(lua) it holds four days, is let go once: up it comes, a pass; it stays below: void, nothing was shown. Found unlocked before that: locked again, said. A grate is never opened")
def _():
    need_lua()
    for comes in (True, False):
        w, r = scene()
        p = r.cover_at
        w.where(p.x, p.y, 19)
        w.look(2000)
        w.locked = False
        assert w.look(100).relocked == 1 and w.locked is True
        w.look(2690)
        assert w.locked is True
        s = w.look(20)
        assert s.control_at == 4810 and w.locked is False and judged(w, day=4.1) is None
        assert w.look(5).relocked == 1 and w.locked is False
        if comes:
            w.where(p.x, p.y, 20)
            w.look(5)
        got = judged(w, final=not comes, day=7)
        assert got[0] == ("pass" if comes else "void"), got
    w, r = scene("grate")
    p = r.cover_at
    w.where(p.x, p.y, 19)
    w.look(5000)
    s = w.look(3400)
    assert s.control_at is None and judged(w, "hatch_grate", True, 7)[0] == "void"            # (0.118: never opened, nor its target by DF's word)
    w, r = scene("grate")
    w.where(p.x, p.y, 14)
    w.look(8400)
    assert judged(w, "hatch_grate", True, 7)[0] == "void"


@test("wiring: a marked copy only, the bench knows the three, the modules are the bridge's; the fake game plays pass, fail and void")
def _():
    need_lua()
    from test_106_scenario import lua_world
    for mark, halted, word in ((None, False, "no scenario mark"), ("other", False, "marked as run"), ("r1", True, "halted")):
        ask, w, env, back = lua_world(mark)
        w.halted = halted
        r = ask("hatch", args={"cover": "hatch"})
        assert r["ok"] is False and word in r["error"] and len(w.calls) == 0, r
    bridge = (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    assert "'ai-scenario-hatch'" in bridge and "'ai-cavern-lids'" in bridge
    for n in ("ai-cavern-lids", "ai-scenario-hatch", "ai-cavern-ways", "ai-cavern-feet", "ai-stair-cut", "ai-feat-scenario"):
        assert (ROOT / f"lua/{n}.lua").stat().st_size < 58_000, n
    for name in SH.SCENARIOS:
        assert SD.SCENARIOS[name]["solo"] is True and SD.SCENARIOS[name]["stage"][0] == "hatch"
        for play in ("pass", "fail", "void"):
            tr = SD.Track(SD.SCENARIOS[name], {"units": [900], "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
            tr.start, tr.now = 0, 7 * SD.DAY
            tr.last = {"scene": SH.fake(name, play, 0, tr.now)}
            assert SH._lid(tr, tr.rule, True)[0] == play, (name, play)


if __name__ == "__main__":
    finish()
