"""(0.118w) The outside readers' third reading, caverns: what of it was true and mended.

    python tests/test_118w_caverns_mends.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, need_lua, test  # noqa: E402
import test_110_caverns_choke as C  # noqa: E402
import test_111_cavern_losses as LO  # noqa: E402
import test_116_swim_ways as SW  # noqa: E402
import test_fb_fixway as FX  # noqa: E402
import test_r140_g7 as G7  # noqa: E402

T, py = FX.T, FX.py


@test("brain: the squad in the gallery has shot its bolts: called up, and the one with bolts sent in the same cycle; not a player's")
def _():
    down = {**C.BEAST, "hatch": True, "hatch_for": "fight"}
    empty = {**C.BOWS, "power": {"armed": 6, "ranged": 0, "power": 50}, "stationed": C.POST, "ai_orders": 1, "orders": 1}
    fresh = {**C.BOWS, "id": 7, "name": "The Quarrels"}
    acts = C.ask(C.fort(down, [empty, fresh]))
    assert ("caverns_choke_post", {"squad_id": 4, "clear": True}) in acts, acts
    assert ("caverns_choke_post", {"squad_id": 7, **C.POST, "what": "the cavern gallery"}) in acts, acts
    assert not [a for _r, a in C.ask(C.fort(down, [{**empty, "orders": 2}, fresh])) if a.get("clear")]


@test("ways: a floodgate on the lake walled off on the fort's side is no way in; unwalled it is, and a hatch or door before a hall too")
def _():
    need_lua()
    for row, closed in (("#~~~~w#.....", True), ("#~~~~wwww...", False), ("#~~~~.......", False)):
        w = SW.ways({2: ["", row, "#~~~~#######", "#,,,,#######"]})
        gate = w.lua.eval("{{x = 5, y = 1, z = 2, type = 'FLOODGATE'}}")
        w.m["ai-cavern-ways"].BREAK_FN = lambda *_a, g=gate: g
        assert w.ask()[:2] == (True, closed), (row, w.ask())


@test("lua: the seal's locks hold but the way's drawbridge did not rise (somebody on it): tried again in 100 ticks, not 600; risen: 600")
def _():
    L, E = G7.lua_rig()
    G7.place(L, E, [G7.HOME, G7.BEAST])
    real, state = E.reqscript, {"failed": 1, "calls": 0}

    def shut_bridge(*_a):
        state["calls"] += 1
        return L.table_from({"raised": 0 if state["failed"] else 1, "failed": state["failed"], "id": 5, "waits": "a dwarf on it"})
    way = L.table_from({"shut_bridge": shut_bridge})
    E.reqscript = lambda n: way if n == "ai-cavern-way" else real(n)
    assert G7.seal(L, E).ok
    clock = E.df["global"]
    clock.cur_year_tick = 1000
    E.seal_watch_beat()
    n = state["calls"]
    clock.cur_year_tick = 1050
    assert E.seal_watch_beat().skipped == "in place" and state["calls"] == n
    state["failed"] = 0
    clock.cur_year_tick = 1100
    E.seal_watch_beat()
    assert state["calls"] == n + 1, "the bridge asked again"
    clock.cur_year_tick = 1300
    assert E.seal_watch_beat().skipped == "in place" and state["calls"] == n + 1


@test("lua: one of ours shut in on the way's stair is let out once the drawbridge is up, not while it still rises")
def _():
    f = LO.Fort()
    f.play(400, LO.READY)
    way = f.W.site[LO.SITE]
    p = way.plan
    f.W.cits[3] = f.lua.table_from({"id": 3, "pos": f.lua.table_from({"x": 14, "y": 14, "z": 20})})
    LO.man(f, p.top.x, p.top.y, 12)
    flags = f.bld((p.tunnel[1].x, p.tunnel[1].y, p.tunnel[1].z)).gate_flags
    flags.raised, flags.raising = False, True
    r = f.report()
    assert r["bridge_up"] and r["hatch_closed"] and r["gate"] == "closed" and r["shut_in"] == 1, r
    flags.raised, flags.raising = True, False
    r = f.report()
    assert r["open_for"] == "let_out" and not r["hatch_closed"], r


@test("lua: a cavern way walled shut by its plug is no way back for a dwarf walled out below; without the plug it is")
def _():
    lua, w, lever, hatch, br = FX.bridge_world()
    d = w.site[FX.SITE]
    d.hatch_id = d.hatch_id or 1
    real, plug = w.env.reqscript, {"built": False}
    w.env.reqscript = lambda n: lua.table_from({"look": lambda _d: lua.table_from(plug)}) if n == "ai-cavern-plug" else real(n)
    p = d.plan.out
    g = w.env.dfhack.maps.getWalkableGroup(w.env.xyz2pos(p.x, p.y, p.z))
    assert g and w.env.reaches_group(g) is True
    plug["built"] = True
    assert w.env.reaches_group(g) is False


@test("lua: a stair walled all round leaves the next search's list: its wall is still taken down for a dwarf walled out")
def _():
    lua, w, row, st = FX.jworld()
    for g in FX.walls(st):
        w.set(g["x"], g["y"], g["z"], "WALL", False, 0)
    FX.J.find(lua, w, row, FX.J.CITS_T, now=1100)
    g = FX.walls(st)[0]
    out = (2 * g["x"] - 50, 2 * g["y"] - 50, g["z"])
    for i in range(40):                                      # the next day's search, whole
        FX.J.find(lua, w, row, FX.J.CITS_T, now=2400 + i)
    assert not FX.walls(st), "the search no longer lists the walls"
    w.set(*out, "FLOOR", True, 7)
    e = FX.Env(lua, cits=[{"id": 3, "name": "Kogan", "x": out[0], "y": out[1], "z": out[2]}], groups={out: 7})
    r = py(w.env.hold_walls(st, 2500, w.read, e.table()))
    assert len(e.removed) == 1 and r["walled_out"]["name"] == "Kogan", (e.removed, r)


@test("lua: a wall refused again and again rests longer each time, to 32 days: the other spots get their turn")
def _():
    lua, w, row, st = FX.jworld()
    g = FX.walls(st)[0]
    ask = T(lua, {"x": g["x"], "y": g["y"], "z": g["z"], "build": "wall"})
    no = lua.eval("function() return false, 'no' end")

    def refused(now):
        FX.J.find(lua, w, row, FX.J.CITS_T, now=now)
        return [x for x in FX.walls(st) if x["x"] == g["x"] and x["y"] == g["y"] and x["z"] == g["z"]][0].get("refused") is True
    now = 2000
    for days in (1, 2, 4, 8, 16, 32, 32):
        assert w.env.build_gate(ask, no, now).ok is False
        assert refused(now + days * 1200 - 1), days
        assert not refused(now + days * 1200), days
        now += days * 1200


finish()
