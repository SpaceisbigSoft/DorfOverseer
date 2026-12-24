"""(0.109.2) The people round a berserk dwarf (lua/ai-berserk-near.lua). The bench of 24 Dec 16:41 and
16:43: two dead in each while the squad gathered; a drafted soldier he had caught was "nobody he is at",
so the others stood by for 150 to 300 ticks.

    python tests/test_1092_berserk_near.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import berserk_replay as R  # noqa: E402
import scenario_rules as SR  # noqa: E402
import test_109_berserk as TB  # noqa: E402
import test_1091_berserk_together as T  # noqa: E402

lua_test = make_test(before=TB.need)
STAKUD, BROKER, KEEPER, COOK = 16782, 16785, 16965, 16788


def still(run="16:43", near=True):
    """The fort of the log, nobody moving by himself."""
    g = R.Replay(run, 1, near)
    for uid in (16783, 16784, 16788, 16964, 16989, KEEPER):
        if uid != g.madman and uid in g.W.units:
            g.move(uid, 80, 149, 166)
    g.mad(g.madman)
    return g


def look(g, n=1):
    g.W.look(n)


def path(g, uid, places):
    g.lua.execute("""local u, xs, ys, zs = ...
      local function v(t) local o, n = {}, #t for i = 1, n do o[i - 1] = t[i] end return setmetatable(o, {__len = function() return n end}) end
      u.path = {path = {x = v(xs), y = v(ys), z = v(zs)}}""", g.W.units[uid], *(g.lua.table_from(list(c)) for c in zip(*places)))


def tiles(g):
    return set(g.W.burrow.keys())


@lua_test("16:43 at tick 211: he is at the drafted Stakud, the others 13 and 20 tiles off: all three go now; switched off, they stand by as they did")
def _():
    for near in (True, False):
        g = still(near=near)
        g.move(STAKUD, 100, 149, 168)
        look(g, 2)
        assert not g.log("sent"), g.log()
        g.move(16787, 119, 150, 169)
        g.move(STAKUD, 119, 149, 169)
        g.move(16786, 108, 149, 168)
        g.move(BROKER, 98, 148, 169)
        look(g)
        assert bool(g.log("sent")) is near and (g.row().state == "hunted") is near, g.log()
        if near:
            assert g.row().going == 3 and "at one of them" in g.log("at once")[0][1], g.log()


@lua_test("the first look: three armed within 12 tiles of each other go; two with people round him; two with nobody near gather")
def _():
    def start(places, folk):
        g = still()
        for uid, p in places.items():
            g.move(uid, *p)
        for uid, p in folk.items():
            g.move(uid, *p)
        look(g, 2)
        return g
    he = {16787: (120, 149, 169)}
    g = start({**he, 16786: (100, 149, 169), STAKUD: (108, 149, 169), BROKER: (99, 149, 169)}, {})
    assert "three" in g.log("at once")[0][1] and g.row().state == "hunted", g.log()
    two = {**he, 16786: (103, 149, 169), STAKUD: (104, 149, 169), BROKER: (80, 149, 166)}
    assert not start(two, {}).log("sent")
    g = start(two, {COOK: (126, 149, 169)})
    assert "people near" in g.log("at once")[0][1] and g.log("sent"), g.log()


@lua_test("one whose path leads past him: off it, the shelter drawn round him; one going the other way: left; all taken back, also after a save loaded again and when halted")
def _():
    for how in ("dead", "loaded", "halted", "off"):
        g = still()
        g.move(16787, 118, 149, 168)
        g.move(COOK, 134, 149, 168)
        g.move(KEEPER, 134, 150, 167)
        for z in (167, 168):
            for x in range(125, 142):
                for y in (148, 149, 150):
                    g.W.burrow[f"{x},{y},{z}"] = None
        before = tiles(g)
        path(g, COOK, [(x, 149, 168) for x in range(133, 107, -1)])
        path(g, KEEPER, [(x, 150, 167) for x in range(135, 141)])
        look(g, 2)
        u = g.W.units[COOK]
        assert u.dropped == 1 and u.path is None and "134,149,168" in tiles(g), g.log()
        assert not g.W.units[KEEPER].dropped and "134,150,167" not in tiles(g)
        for _ in range(9):
            path(g, COOK, [(x, 149, 168) for x in range(133, 107, -1)])
            look(g)
        assert u.dropped == 3, "three times, no more"
        g.move(16787, 130, 149, 168)                       # he comes that way: it is cut out like the rest
        look(g)
        assert "134,149,168" not in tiles(g)
        if how == "loaded":
            g.B.reset()
            g.W.alarm_at = None
        if how == "off":
            g.B.state().near_off = True
        elif how != "halted":
            g.W.units[16787].dead = True
        look(g, 2) if how != "halted" else g.W.look(1, True)
        if how in ("dead", "halted"):
            assert tiles(g) == before, (how, len(tiles(g)), len(before))
        assert not any(k.startswith(("134,", "133,", "135,", "136,", "132,")) and k.endswith(",168") for k in tiles(g) - before), how


@lua_test("no patch under the sky, none for an alarm that was up before him")
def _():
    for outside in (True, False):
        g = still()
        if outside:
            g.lua.execute("local W = ... W.env.dfhack.maps.getTileFlags = function() return {outside = true} end", g.W)
        else:
            g.lua.execute("local W = ... W.env.df.global.plotinfo.alerts.civ_alert_idx = 1", g.W)
        g.move(16787, 118, 149, 168)
        g.move(COOK, 134, 149, 168)
        g.W.burrow["134,149,168"] = None
        path(g, COOK, [(x, 149, 168) for x in range(133, 107, -1)])
        look(g, 3)
        assert not g.W.units[COOK].dropped and "134,149,168" not in tiles(g), outside


@lua_test("counted: loose, with people near, at somebody, the first sent; shut in it stands still; a file that fails leaves the soldiers as before")
def _():
    g = still("16:41")
    look(g, 9)
    r = g.B.report()
    assert r.loose.ticks == 200 and r.loose.id == 16782 and r.loose.at <= r.loose.among <= 200, dict(r.loose)
    g.move(COOK, 110, 149, 168)
    look(g, 2)
    assert g.B.report().loose.at >= 50 and g.B.report().loose.went is not None, dict(g.B.report().loose)
    g = still()
    g.lua.execute("local W = ... for k in pairs(W.N) do if type(W.N[k]) == 'function' then W.N[k] = function() error('broken') end end end", g.W)
    look(g, 2)
    assert g.row().state == "gathering" and "broken" in g.B.report().near_error, dict(g.row())


@lua_test("both runs played on: never more dead than by 0.109.1's rules, and he is killed sooner")
def _():
    t = R.table(2, rules=((False, True), (True, True)))
    for run in R.RUNS:
        old, new = t[run, False, True], t[run, True, True]
        assert new["dead"] <= old["dead"] and new["at"] < old["at"] and new["killed"] == 2, (run, old, new)


@test("the bench tells it beside the verdict; the switch reaches the game")
def _():
    more = NS(hunt={"loose": {"ticks": 336, "among": 300, "at": 210, "went": 302}})
    assert SR.loose_words(more) == "loose 336 ticks: 300 with people near, 210 at somebody; the first soldiers sent after 302"
    assert SR.loose_words(NS(hunt={})) is None and SR.loose_words(NS(hunt={"loose": {"ticks": 3}})) is None
    f = SR.Facts({})
    f._hunt(NS(start=0, staged=[7]), {"log": [], "rows": [], "loose": {"id": 7, "ticks": 1, "among": 0, "at": 0}})
    assert "no soldier sent" in SR.loose_words(f)
    s = TB.fort({"state": "gathering"})
    b = s["insane_spared"]["berserk"]
    ask = lambda cfg: [p.action for p in T._hold(s, cfg) if p.action["type"] == "berserk_kill"]  # noqa: E731
    assert ask({"safety_berserk_near_on": False}) == []             # (an older game side: not asked)
    b["near"] = True
    assert ask({}) == [] and ask({"safety_berserk_near_on": False}) == [{"type": "berserk_kill", "on": True, "near": False}]


@lua_test("(review) the shelter drawn afresh after a tile was made ours: that tile is its own now and stays; drawn before, it is taken back")
def _():
    for afresh in (True, False):
        g = still()
        g.lua.execute("local W, on = ... W.mods['ai-society'].SHELTER_DRAWN_KEY = 'drawn' W.site.drawn = {tick = W.t}", g.W)
        g.move(16787, 118, 149, 168)
        g.move(COOK, 134, 149, 168)
        for x in range(125, 142):
            g.W.burrow[f"{x},149,168"] = None
        path(g, COOK, [(x, 149, 168) for x in range(133, 107, -1)])
        look(g, 2)
        assert "134,149,168" in tiles(g), g.log()
        if afresh:
            g.lua.execute("local W = ... W.site.drawn = {tick = W.t + 1}", g.W)
        g.W.units[16787].dead = True
        look(g, 2)
        assert ("134,149,168" in tiles(g)) is afresh, afresh


if __name__ == "__main__":
    finish()
