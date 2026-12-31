"""(0.110 5.2, 5.3, 5.4) The refuge, the second line, the archers' room and the bolt thrower, each built a step at a
time on a drawn fort (tests/defence_world.py): a raised bridge leaves no way round, nobody is ever sealed in, a
piece lost or refused, the switch off.

    python tests/test_110_defence_works.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from defence_world import World, back  # noqa: E402
from harness import finish, test  # noqa: E402

OUT, HALL, DEEP = (10, 50, 100), (36, 46, 100), (36, 46, 90)
FOE = (12, 50, 100)
CTX = """function(W) return {read = W.tile, forbid = function() end, breath = function() end,
    inside = function(x, y, z) return W.G.GATES.inside[W.G.key(x, y, z)] == true end} end"""


def line(**kw):
    w = World(**kw)
    w.build("line")
    return w


def refuge(**kw):
    w = World(**kw)
    w.build("refuge", n=14)
    w.W.stock.DRINK, w.W.stock.FOOD = 80, 60
    return w


def look(w, n=1):
    for _ in range(n):
        w.W.WK.look()
        w.W.tick += 25


def home(w, but=()):
    b = w.row("refuge")["box"]
    for i in range(1, len(w.W.folk) + 1):
        if i not in but:
            w.W.move(i, b["x1"] + i % 5, b["y1"] + i // 5, 90)


def bridge(w, kind="line"):
    return w.row(kind)["up"]


def shut(w):
    w.W.gate = "shut"
    w.W.changed()


# --- 5.3 the second line -----------------------------------------------------------------------

@test("line: built step by step; down the fort is one, up there is no way round it, and traps lie before it")
def _():
    w = line()
    r = w.row("line")
    assert r["state"] == "ready" and r["up"] is False and r["linked"] is True and r["traps"] >= 1, r
    assert w.group(*OUT) == w.group(*HALL) == w.group(*DEEP)
    w.W.gate = "gone"
    w.W.foe(*FOE)
    look(w)
    assert bridge(w) is True and w.W.pulls == 1
    assert w.group(*OUT) != w.group(*HALL) and w.group(*HALL) == w.group(*DEEP)


@test("line: a way in two tiles wide gets a wall beside its bridge, and still no way round")
def _():
    w = World()
    w.W.set(20, 30, 51, 51, 100, "FLOOR")
    w.W.scan()
    w.W.changed()
    w.build("line")
    r = w.row("line")
    assert r["walls"] >= 1 and w.group(*OUT) == w.group(*HALL), r
    w.W.gate = "gone"
    w.W.foe(*FOE)
    look(w)
    assert bridge(w) is True and w.group(*OUT) != w.group(*HALL)


@test("line: a second passage from the way in to the hall is cut too, or no line is built")
def _():
    w = World()
    w.W.set(22, 22, 56, 60, 100, "FLOOR")
    w.W.set(22, 34, 60, 60, 100, "FLOOR")
    w.W.set(34, 34, 57, 60, 100, "FLOOR")
    w.W.scan()
    w.W.changed()
    out = w.build("line")
    if out[-1].get("refused"):
        assert w.row("line") is None
        return
    w.W.gate = "gone"
    w.W.foe(*FOE)
    look(w)
    assert bridge(w) is True and w.group(*OUT) != w.group(*HALL)


@test("line: too wide a way in is refused with the reason, and asked again only after a season")
def _():
    w = World()
    w.W.set(20, 30, 43, 57, 100, "FLOOR")
    w.W.scan()
    before = w.walls()
    r = w.step("line", "20,43,100")
    assert r.get("refused") and "no cut" in r["error"], r
    assert w.step("line", "20,43,100").get("refused") and w.walls() == before and not back(w.W.bld)
    assert w.report()["refused"]["line:20,43,100"]["retry_days"] == 84


@test("line: up only for a live danger before it: a gate left shut with nobody about lets it down (review 2)")
def _():
    w = line()
    shut(w)
    look(w, 3)
    assert bridge(w) is False and w.W.pulls == 0
    w.W.foe(*FOE)
    look(w)
    assert bridge(w) is True
    look(w, 5)
    assert w.W.pulls == 1
    w.W.foe()
    look(w)
    assert bridge(w) is False
    w.W.foe(*FOE)
    look(w)
    assert bridge(w) is True
    w.W.gate = "open"
    look(w)
    assert bridge(w) is False, "the gate opened behind the squads: the line opens with it"


@test("line: its gate gone, a danger walking to and fro at 40 tiles moves the bridge once, not each beat (review 2)")
def _():
    w = line()
    t = w.lua.table_from

    def wants(d, up, age=None):
        r = w.W.WK.line_wants(t({"up": up, "gate": "gone", "dangers": t([t({"x": 20 - d, "y": 50, "z": 100})]), "pocket": 0,
                                 "at": t({"x": 20, "y": 50, "z": 100}), "bridge": t({"x": 24, "y": 50, "z": 100}), "age": age}))
        return r[0] if isinstance(r, tuple) else r
    assert wants(40, False) is True and wants(41, True) is None and wants(41, False) is None
    assert wants(61, True, 100) is None and wants(61, True, 400) is False


@test("line: a danger behind it already keeps the way out open")
def _():
    w = line()
    shut(w)
    w.W.foe(36, 50, 100)
    look(w)
    assert bridge(w) is False


@test("line: a dwarf in the side room before it (nobody was there when it was planned) is never shut in (review 4)")
def _():
    w = line()
    shut(w)
    w.W.move(1, 22, 56, 100)
    w.W.foe(5, 50, 100)
    look(w, 4)
    assert bridge(w) is False and w.W.pulls == 0
    w.W.move(1, 36, 46, 90)
    look(w)
    assert bridge(w) is True
    w.W.move(1, 22, 56, 100)
    look(w)
    assert bridge(w) is False


@test("line: a room dug since between gate and bridge: who is cut off there is let in")
def _():
    w = line()
    w.W.set(21, 21, 44, 49, 100, "FLOOR")
    shut(w)
    w.W.foe(5, 50, 100)
    look(w)
    assert bridge(w) is True
    w.W.move(1, 21, 44, 100)
    look(w)
    assert bridge(w) is False


@test("line: the fort's own outside its lost gate are let in while the danger is not at the bridge")
def _():
    w = line()
    w.W.gate = "gone"
    w.W.move(1, 15, 40, 100)
    w.W.foe(0, 50, 100)
    look(w)
    assert bridge(w) is False
    w.W.foe(16, 50, 100)
    look(w)
    assert bridge(w) is True


@test("a lever lost with the bridge up: the bridge is taken down, then both are built again and linked")
def _():
    for kind, make in (("line", line), ("refuge", refuge)):
        w = make()
        shut(w)
        if kind == "refuge":
            home(w)
            w.W.pick = w.lua.table_from({"box": True})
            w.W.foe(36, 50, 100)
        else:
            w.W.foe(*FOE)
        look(w)
        assert bridge(w, kind) is True, kind
        next(b for b in w.W.bld.values() if b.n == "lever").gone = True
        look(w)
        assert w.W.downs == 1 and w.row(kind)["state"] == "building", kind
        w.W.foe()
        assert w.build(kind)[0]["stage"] == "build"
        assert w.row(kind)["state"] == "ready" and bridge(w, kind) is False, kind


@test("a bridge that will not come down when it should is taken down after a while")
def _():
    w = line()
    shut(w)
    w.W.foe(*FOE)
    look(w)
    w.W.stuck = True
    w.W.foe()
    look(w, 10)
    assert w.W.downs is None and bridge(w) is True
    look(w, 12)                  # (a report between, as each cycle has: the count goes on)
    assert w.W.downs == 1 and w.row("line") and w.group(*HALL) == w.group(24, 50, 100)


@test("a bridge or lever the game refuses four times: given up, nothing asked again before a season")
def _():
    for piece in ("bridge", "lever"):
        w = World()
        w.W.refuse[piece] = True
        out = w.build("line")
        assert out[-1].get("refused") and w.step("line").get("refused"), out
        assert w.group(*OUT) == w.group(*HALL)


@test("switch off with the bridge up: let down once and left alone; off from the start: nothing is on but the audit")
def _():
    w = line()
    shut(w)
    w.W.foe(*FOE)
    look(w)
    assert bridge(w) is True
    w.act("defence_switch", switches=w.lua.table_from({"line": False}))
    assert bridge(w) is False
    n = w.W.pulls
    w.pass_(600)
    assert w.W.pulls == n and bridge(w) is False
    bare = World(on=())
    assert bare.report()["switches"] == {"audit": True, "refuge": False, "line": False, "archers": False, "breach": False,
                                         "sneaks": False, "siegeway": False, "loaded": False, "fire": False, "feed": False,
                                         "ready_bolts": False}


@test("after a reload the watcher finds a raised bridge again and lets it down")
def _():
    w = line()
    shut(w)
    w.W.foe(*FOE)
    look(w)
    w.W.WK.unload()
    w.W.foe()
    w.W.WK.watch_ensure()
    w.pass_(30)
    assert bridge(w) is False


# --- 5.2 the refuge ----------------------------------------------------------------------------

@test("refuge: a hall in deep rock with one way in; its bridge down reads false, not unread (review 1)")
def _():
    w = World()
    stages = [r.get("stage") for r in w.build("refuge", n=14)]
    r = w.row("refuge")
    assert stages[0] == "dig" and stages[-1] == "feed" and r["state"] == "ready", stages
    assert r["up"] is False and r["linked"] is True and r["level"] <= 96
    b = r["box"]
    inside = (b["x1"] + 1, b["y1"] + 1, 90)
    assert w.group(*inside) == w.group(*DEEP)
    next(x for x in w.W.bld.values() if x.kind == "Bridge").up = True
    w.W.changed()
    assert w.group(*inside) != w.group(*DEEP) and w.group(*DEEP) == w.group(*OUT)


@test("refuge: up when a danger is inside and all who hide are in; down when it is gone")
def _():
    w = refuge()
    home(w)
    w.W.pick = w.lua.table_from({"box": True})
    w.W.foe(*FOE)
    look(w)
    assert bridge(w, "refuge") is False, "a danger outside the fort"
    w.W.foe(36, 50, 100)
    look(w)
    assert bridge(w, "refuge") is True
    w.W.foe()
    look(w)
    assert bridge(w, "refuge") is False


@test("refuge: it waits for those still on their way, and lets in one who comes late")
def _():
    w = refuge()
    home(w, but=(1,))
    w.W.pick = w.lua.table_from({"box": True})
    w.W.foe(36, 50, 100)
    look(w)
    assert bridge(w, "refuge") is False
    home(w)
    look(w)
    assert bridge(w, "refuge") is True
    m = w.row("refuge")["mouth"]
    w.W.move(1, m["x"], m["y"], m["z"])
    look(w)
    assert bridge(w, "refuge") is False


@test("refuge: no longer the shelter: its people are let out while no danger is near (review 6)")
def _():
    w = refuge()
    home(w)
    w.W.pick = w.lua.table_from({"box": True})
    w.W.foe(36, 50, 100)
    look(w)
    assert bridge(w, "refuge") is True
    w.W.pick = None
    look(w)
    assert bridge(w, "refuge") is False


@test("refuge: a danger in the hall itself: down at once")
def _():
    w = refuge()
    home(w)
    w.W.pick = w.lua.table_from({"box": True})
    w.W.foe(36, 50, 100)
    look(w)
    b = w.row("refuge")["box"]
    w.W.foe(b["x1"], b["y1"], 90)
    look(w)
    assert bridge(w, "refuge") is False


@test("refuge: a drink pile the game will not take: never ready (review 11)")
def _():
    w = World()
    w.W.refuse.drink = True
    out = w.build("refuge", n=14)
    r = w.row("refuge")
    assert out[-1].get("refused") and r["given_up"] and r.get("drink") is None and r["state"] != "ready", r


@test("refuge: nothing dug where the dig guard says no; marks taken back six times: given up")
def _():
    w = World()
    w.W.forbid = w.lua.eval("function() return 'kept ground' end")
    n = w.walls()
    r = w.step("refuge", n=14)
    assert r.get("refused") and "kept ground" in r["error"] and w.walls() == n, r
    w = World()
    for _ in range(12):
        r = w.step("refuge", n=14)
        if r.get("refused"):
            break
        w.W.orders = w.lua.table()
        w.lua.eval("function(W) for _, t in pairs(W.tiles) do t.designated = nil end end")(w.W)
    assert r.get("refused") and "taken back" in r["error"], r


@test("refuge switched off: its hall is the shelter no more, its bridge down")
def _():
    w = refuge()
    home(w)
    w.W.pick = w.lua.table_from({"box": True})
    w.W.foe(36, 50, 100)
    look(w)
    w.act("defence_switch", switches=w.lua.table_from({"refuge": False}))
    assert w.W.pick is None and bridge(w, "refuge") is False and w.W.WK.refuge_box() is None


# --- 5.4 the archers' room, the bolt thrower ---------------------------------------------------

@test("room: openings, door, ballista with floor all round it; with the gate shut no way in through it")
def _():
    w = World()
    w.build("room")
    eng = next(b for b in w.W.bld.values() if b.n == "engine")
    assert [w.W.raw(eng.x + a, eng.y + b, eng.z).shape for a in (-1, 0, 1) for b in (-1, 0, 1)] == ["FLOOR"] * 9
    posts = back(w.W.WK.posts(w.lua.table_from({"x": 20, "y": 50, "z": 100})))
    assert len(posts) == 5 and any(b.kind == "Door" for b in w.W.bld.values())
    p = posts[0]
    assert w.group(p["x"], p["y"], p["z"]) == w.group(*HALL)
    shut(w)
    assert w.group(p["x"], p["y"], p["z"]) == w.group(*HALL) != w.group(*OUT)


@test("room: open ground diagonal to a corner of the face: not there (review 7)")
def _():
    def site(w):
        r = w.W.PL.room_site(w.lua.eval(CTX)(w.W), w.lua.table_from({"x": 20, "y": 50, "z": 100}))
        r = r[0] if isinstance(r, tuple) else r
        return r and (r.x, r.y, r.dx, r.dy)
    s = site(World())
    assert s, "it fits on whole rock"
    x0, y0, dx, dy = s
    for v in (3, -3):
        w = World()
        x, y = x0 + dx - dy * v, y0 + dy + dx * v
        w.W.set(x, x, y, y, 100, "FLOOR", w.lua.table_from({"outside": True}))
        assert site(w) != s, v


@test("room: soil takes no opening; an engine the game refuses leaves the room without it")
def _():
    w = World()
    w.lua.eval("function(W) for x = 20, 45 do for y = 20, 80 do W.raw(x, y, 100).material = 'SOIL' end end end")(w.W)
    r = w.step("room")
    assert r.get("refused"), r
    w = World()
    w.W.refuse.engine = True
    w.build("room")
    assert w.row("room")["state"] == "ready" and not any(b.n == "engine" for b in w.W.bld.values())


@test("bolt thrower: one tile behind a standing opening, nothing dug, the way past open")
def _():
    w = World()
    w.W.set(30, 30, 46, 46, 100, "FORTIFICATION")
    w.W.post = w.lua.table_from({"x": 31, "y": 46, "z": 100})
    n = w.walls()
    w.build("bolts")
    b = next(b for b in w.W.bld.values() if b.n == "engine")
    assert (b.x, b.y, b.w, b.h) == (31, 46, 1, 1) and w.walls() == n and w.row("bolts")["state"] == "ready"


if __name__ == "__main__":
    finish()
