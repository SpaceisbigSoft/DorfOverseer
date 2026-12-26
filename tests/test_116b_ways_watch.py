"""(0.116, second round, ways) The watch between two surveys and what swims: the review's findings. Drawn and made-up maps.

    python tests/test_116b_ways_watch.py        (LUA_FROM=<another tree's lua>: held against the older code)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

LUA = Path(os.environ.get("LUA_FROM") or ROOT / "lua")


def maps_of(name):
    """The maps and helpers of a test file, without its tests."""
    text = (ROOT / "tests" / name).read_text(encoding="utf-8")
    env = {"__name__": "maps", "__file__": str(ROOT / "tests" / name)}
    cut = [part for part in text.split("\n\n\n") if not part.lstrip().startswith(("@test(", "finish()", "if __name__"))]
    exec("\n\n\n".join(cut), env)  # noqa: S102 (our own test file)
    env["LUA"] = LUA
    return env


NEWS, DRAWN = maps_of("test_116_ways_news.py"), maps_of("test_116_swim_ways.py")


# --- the watch between two surveys ------------------------------------------------------------------------------------

@test("the joined walk stays named while the survey it asked for runs, slice after slice, and after one cut short")
def _():
    g = NEWS["quiet_start"]()
    g.SHAFT = False
    assert g.report(2.5)[0].closed is True
    g.groups_become(7, 3)
    assert g.report(2.8)[0].joined is True
    g.W.SLICE_S = 0
    n, day = 0, 3.2
    while g.PASSES == 1 and n < 3000:
        v, _ = g.report(day)
        if g.PASSES == 1:
            n += 1
            assert g.W.SURVEY["pass"] is not None and v.closed is False and v.joined is True, (n, dict(v))
            assert "joined" in (g.W.other_way(g.D, False) or ""), "the last tile's job may go on"
        day += 0.001
    assert n > 100 and g.PASSES == 2 and not g.report(day)[0].joined
    # the breach's own whole survey, not done in its time
    g = NEWS["quiet_start"]()
    g.SHAFT = False
    g.report(2.5)
    g.groups_become(7, 3)
    assert g.report(2.8)[0].joined is True
    g.W.FINAL_S = 0
    assert "one go" in g.W.other_way(g.D, True) and "joined" in g.W.other_way(g.D, False)
    assert "one go" in g.W.other_way(g.D, True) and "joined" in g.W.other_way(g.D, False), "nor after a second try"


@test("a wall gone in deep water, or over open air (no walk area before or after): named within three looks; beside a dig job at once")
def _():
    for shape, flow in (("FLOOR", 7), ("EMPTY", 0)):
        for job in (False, True):
            g = NEWS["world"]()
            wet = g.load("local f, n = ... for x = 48, n do dfhack.maps.getTileBlock(x, 40, 4).designation[x % 16][40 % 16].flow_size = f end")
            for x in (48, 49):
                g.set(x, 40, 4, "FLOOR", 0 if flow else 3)          # (a flooded tunnel; a dry one that ends over a drop)
            wet(flow, 51)
            for y in (39, 40, 41):
                g.set(51, y, 4, "FLOOR", 0)
            for day in (0, 1.1, 2.2, 3.3):
                g.report(day)
            assert not NEWS["ways"](g), NEWS["ways"](g)
            if job:
                g.jobs(NEWS["jobs_of"](g, [(50, 40, 4, 1)]))
                g.report(4.4)
                g.jobs(NEWS["jobs_of"](g, []))
            g.set(50, 40, 4, shape, 0)
            days, passes = NEWS["named"](g, (50, 40, 4))
            assert days is not None and passes == 0 and days <= (0 if job else 2), (shape, job, days, passes)


@test("a pocket's block walked again and again: the pocket stands on the list once, and is still named when the fort reaches it")
def _():
    g = NEWS["world"]()
    for x in (48, 49, 50):
        g.set(x, 40, 6, "FLOOR", 5)
    NEWS["cave_floor"](g, 51, 40, 6)
    g.report(0)
    first = len(list(g.W.SURVEY.done.pockets.values()))
    assert first >= 1
    for n in range(12):                                   # a tile beside it dug and built again
        g.set(48, 41, 6, "FLOOR" if n % 2 == 0 else "WALL", 5 if n % 2 == 0 else 0)
        g.report(1.1 + n)
    got = [(c.x, c.y, c.z) for c in g.W.SURVEY.done.pockets.values()]
    assert g.W.SURVEY.done.watch.walked >= 12 and len(got) == len(set(got)) == first, got
    for x in (48, 49, 50):
        g.set(x, 40, 6, "FLOOR", 3)
    assert NEWS["named"](g, (50, 40, 6), 14) == (0, 0)


@test("a flooded tunnel run dry since the survey: walled off it is no way any more, open to the fort it still is")
def _():
    need_lua()
    for wall, closed in ((True, True), (False, False)):
        w = DRAWN["ways"]({2: ["", "#~~~~wwwww....", "#~~~~#########", "#,,,,#########"]})
        assert w.ask()[:2] == (True, False)
        w.walk["s"] = 9                                   # shallow, of a walk area of its own
        for x in range(5, 10):
            w.put(x, 1, 2, "s")
        if wall:
            w.put(8, 1, 2, "#")
        d = w.lua.execute("return {layer = 'Cavern1', z_bottom = 1, z_top = 3, started = 0, plan = {}}")
        v = w.m["ai-cavern-ways"].verdict(d)
        assert v.complete is True and v.closed is closed, (wall, dict(v))


@test("the drawbridge let down for the door's builder: written so that a failed save is kept for the next")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    got = lua.execute("""
        local src, kept = ...
        local mods = {['ai-way-guard'] = {blocked = function() end},
            ['ai-util'] = {abs_tick = function() return 77 end, site_get = function(_, d) return d end,
                           site_put = function(k, d, keep) kept = {k, d.open_for, d.opened_tick, keep} return false, 'full' end},
            ['ai-cavern-way'] = {SITE_KEY = 'way', BREACH_CLEAR = 9, dangers_near = function() return {} end, watch_start = function() end}}
        local e = setmetatable({reqscript = function(n) return assert(mods[n], n) end, dfhack = {onStateChange = {}}}, {__index = _G})
        assert(load(src, 'ways', 't', e))()
        local r = e.open_for_door({plan = {}}, {}, function() return {ok = true} end, false, function() return false end)
        return {r.stage, table.unpack(kept, 1, 4)}""", (LUA / "ai-cavern-ways.lua").read_text(encoding="utf-8"))
    assert list(got.values()) == ["open_for_door", "way", "build", 77, True], list(got.values())


# --- what swims -------------------------------------------------------------------------------------------------------

@test("bench: two that swim, asked in turn at each look: each one's walk goes on; a fifth waits its turn; none is kept past the map")
def _():
    need_lua()
    w = DRAWN["world"]({1: ["", "#" + "," * 20 + "~~~...", "#" + "," * 20 + "#"]}, "ai-scenario-reach")
    m = w.m["ai-scenario-reach"]
    m.SLICE, m.SLICE_TILES = 0, 5

    def ask(i, x):
        r = m.swim_reach(i, w.lua.table_from({"x": x, "y": 1, "z": 1}), 1)
        return r if isinstance(r, tuple) else (r, None)
    got = [(ask(9, 1)[0], ask(10, 2)[0]) for _n in range(14)]
    assert got[0] == (None, None) and got[-1] == (True, True), got
    n = w.reads
    assert ask(9, 1)[0] is True and ask(10, 2)[0] is True and w.reads - n < 120, "both are kept"
    ask(11, 3), ask(12, 4)
    r = ask(13, 5)
    assert r[0] is None and "first" in r[1], r
    w.e.df["global"].cur_year_tick = 1300                 # the others not asked for in a day
    ask(9, 1)
    w.e.df["global"].cur_year_tick = 2600
    assert "still being" in ask(13, 5)[1] and len(list(m.SWUM.keys())) == 1
    w.e.dfhack.onStateChange["ai-scenario-reach"](w.e.SC_MAP_UNLOADED)
    assert len(list(m.SWUM.keys())) == 0


@test("bench: feet on dry floor take no stair overhead, nor a stair down onto a bare floor; a stair with its fellow they do")
def _():
    need_lua()
    for low, high, z, want in (("#,,,####", "###S....", 1, False), ("#,,S####", "###S....", 1, True),
                               ("###.....", "#,,S####", 2, False), ("###S....", "#,,S####", 2, True),
                               ("#,,~####", "###S....", 1, True)):          # (swimming up under it)
        w = DRAWN["world"]({1: ["", low], 2: ["", high]}, "ai-scenario-reach")
        w.walk["S"] = 5                                   # its own area: only the dots are the fort's
        assert DRAWN["follow"](w, 1, 1, z)[0] is want, (low, high, z)


@test("a pressure plate or a lever in the water shuts nothing: a beast goes by it, for the seal and for the bench")
def _():
    need_lua()
    shore = {1: ["", "#^~~~~~~~~~#"], 2: ["", "#t~~~~~~D..S", "#,,,,,,,####"]}
    for kind, want in ((5, True), (6, False)):
        w = DRAWN["world"](shore, "ai-swim", "ai-scenario-reach")
        w.e.df.building_type = w.lua.execute("return {Trap = 5}")
        w.e.dfhack.buildings.findAtTile = w.lua.eval("function(k) return function() return {getType = function() return k end} end end")(kind)
        assert w.m["ai-swim"].lands(DRAWN["beast"](w, 3, 1, 2), w.lua.execute("return {[1] = true}")) is want, kind
        assert DRAWN["follow"](w, 1, 2, 2)[0] is want, kind


finish()
