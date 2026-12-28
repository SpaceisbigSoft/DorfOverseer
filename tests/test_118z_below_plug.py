"""(0.118z) The last readers on the cavern mends: people walled out, and the last tile.

One dwarf beyond the cavern way's plug: the plug and a wall of ours were both taken down for him.

    python tests/test_118z_below_plug.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, need_lua, test  # noqa: E402
import test_116_swim_ways as SW  # noqa: E402
import test_fb_fixway as FX  # noqa: E402


@test("lua: the way tells a plug apart from no way at all")
def _():
    lua, w, lever, hatch, br = FX.bridge_world()
    d = w.site[FX.SITE]
    d.hatch_id = d.hatch_id or 1
    real, plug = w.env.reqscript, {"built": True}
    w.env.reqscript = lambda n: lua.table_from({"look": lambda _d: lua.table_from(plug)}) if n == "ai-cavern-plug" else real(n)
    p = d.plan.out
    g = w.env.dfhack.maps.getWalkableGroup(w.env.xyz2pos(p.x, p.y, p.z))
    assert w.env.reaches_group(g) is False and w.env.plugged_for(g) is True
    assert w.env.plugged_for(g + 90) is False
    plug["built"] = False
    assert w.env.reaches_group(g) is True and w.env.plugged_for(g) is False


@test("lua: a plug on his way back is waited for three days, then a wall of ours is opened too; anew when it was not asked for long")
def _():
    lua, w, row, st = FX.jworld()
    e = w.env
    answer = [(False, True)]
    e.reqscript = lambda n: lua.table_from({"reaches_group": lambda g: answer[0][0], "plugged_for": lambda g: answer[0][1]})
    lua.globals().ENV118Z = e
    lua.execute("ENV118Z.df = ENV118Z.df or {}; ENV118Z.df.global = ENV118Z.df.global or {}; ENV118Z.df.global.cur_year = 0")

    def ask(t):
        e.df["global"].cur_year_tick = t
        return e.way_back_of(7)
    got = [ask(t) for t in range(1000, 1000 + 5 * 1200, 1200)]
    assert got == [True, True, True, False, False], got
    assert ask(40000) is True
    answer[0] = (False, False)
    assert ask(40100) is False
    answer[0] = (True, False)
    assert ask(40200) is True


def out_of(w, g):
    out = (2 * g["x"] - 50, 2 * g["y"] - 50, g["z"])
    w.set(*out, "FLOOR", True, 7)
    return out


def done(w, st):
    gs = FX.walls(st)
    for g in gs:
        w.set(g["x"], g["y"], g["z"], "WALL", False, 0)
    return gs


@test("lua: the last wall finished and the game loaded again before the next day's search: the wall was in the save")
def _():
    lua, w, row, st = FX.jworld()
    lua.execute("""local w = ...; SAVED118Z = {}
        w.env.dfhack.persistent = {getSiteData = function(k, d) return SAVED118Z[k] or d end, saveSiteData = function(k, v) SAVED118Z[k] = v end}""", w)
    gs = done(w, st)
    FX.J.find(lua, w, row, FX.J.CITS_T, now=1100)             # (a look, no new search)
    kept = FX.py(lua.globals().SAVED118Z["ai-overseer/junction-walls-kept"])
    assert kept and len(kept["Cavern2"]) == len(gs), kept


@test("lua: a wall marked for removal and still standing: waited for three days, then another wall; that one alone: marked once more")
def _():
    lua, w, row, st = FX.jworld()
    done(w, st)
    FX.J.find(lua, w, row, FX.J.CITS_T, now=1100)
    out = out_of(w, FX.walls(st)[0])
    e = FX.Env(lua, cits=[{"id": 3, "name": "Kogan", "x": out[0], "y": out[1], "z": out[2]}], groups={out: 7})
    look = lambda t: FX.py(w.env.hold_walls(st, t, w.read, e.table()))      # noqa: E731
    look(1200)
    assert len(e.removed) == 1
    look(1200 + 2 * 1200)
    assert len(e.removed) == 1, "waited for"
    look(1200 + 3 * 1200)
    look(1200 + 6 * 1200)
    assert len(e.removed) == 3, e.removed


@test("lua: one in the fort's own walk is walled out by nothing; most of a small fort walled out below is")
def _():
    lua, w, row, st = FX.jworld()
    done(w, st)
    FX.J.find(lua, w, row, FX.J.CITS_T, now=1100)
    out = out_of(w, FX.walls(st)[0])
    hall = (90, 90, 130)
    w.set(*hall, "FLOOR", False, 7)
    kogan = {"id": 3, "name": "Kogan", "x": out[0], "y": out[1], "z": out[2]}
    urist = {"id": 4, "name": "Urist", "x": hall[0], "y": hall[1], "z": hall[2]}
    for cits, n in (([kogan, urist], 0), ([kogan], 1)):
        e = FX.Env(lua, cits=cits, groups={out: 7, hall: 7})
        env = e.table()
        env.main = lambda: 7
        w.env.hold_walls(st, 1200, w.read, env)
        assert len(e.removed) == n, (n, e.removed)


@test("ways: a tile behind a door can't be read: the last tile's job is not let go on either")
def _():
    need_lua()
    w = SW.ways({2: ["", "#~~~~Dw#....", "#,,,,#######"]})
    m = w.m["ai-cavern-ways"]
    row = w.lua.eval("{{x = 5, y = 1, z = 2, type = 'FLOODGATE'}}")
    m.BREAK_FN = lambda *_a: row
    d = w.lua.eval("{layer = 'Cavern1', z_bottom = 1, z_top = 3, started = 0, plan = {}}")
    assert w.ask()[:2] == (True, True) and m.other_way(d, False) is None
    real = m.make_reader
    m.make_reader = lambda: (lambda r: lambda x, y, z: None if (x, y, z) == (6, 1, 2) else r(x, y, z))(real())
    assert "could not be read" in (m.other_way(d, False) or "")


if __name__ == "__main__":
    finish()
