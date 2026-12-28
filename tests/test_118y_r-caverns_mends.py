"""(0.118y) The outside readers on the joined cavern change, and the loosened check on the last tile: what was true and mended.

    python tests/test_118y_r-caverns_mends.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, need_lua, test  # noqa: E402
import test_111_cavern_losses as LO  # noqa: E402
import test_116_swim_ways as SW  # noqa: E402
import test_fb_fixway as FX  # noqa: E402
import test_r140_g7 as G7  # noqa: E402

T, py = FX.T, FX.py
D = "{layer = 'Cavern1', z_bottom = 1, z_top = 3, started = 0, plan = {}}"


def ways(levels, kind="FLOODGATE", x=5):
    need_lua()
    w = SW.ways(levels)
    m = w.m["ai-cavern-ways"]
    row = w.lua.eval(f"{{{{x = {x}, y = 1, z = 2, type = '{kind}'}}}}")
    m.BREAK_FN = lambda *_a: row
    return w, m


# --- the last tile: is a door walled off on the fort's side truly shut? ----------------------------------------------

@test("ways: behind the floodgate a shaft up to the fort under a raised drawbridge's span: a flier's way; its raised edge shuts it; a retracted one never")
def _():
    lv = {2: ["", "#~~~~Do#####", "#,,,,#######"], 3: ["", "######o#####"], 4: ["", "######o....."]}
    for direction, x2, closed in ((1, 7, False), (0, 7, True), (1, 6, True), (-1, 7, False)):
        w, m = ways(lv)
        m.RAISED_FN = None
        w.lua.execute("""
            local w, dir, x2 = ...
            local e, b = w.e, {id = 9, x1 = 6, x2 = x2, y1 = 1, y2 = 1, direction = dir}
            function b:getType() return 'Bridge' end
            function b:getBuildStage() return 1 end
            b.getMaxBuildStage = b.getBuildStage
            e.df.building_type = {Bridge = 'Bridge'}
            local real = e.dfhack.buildings.findAtTile
            e.dfhack.buildings.findAtTile = function(p)
                if p.z == 3 and p.y == 1 and p.x >= 6 and p.x <= x2 then return b end
                return real(p)
            end
            w.m['ai-cavern-way'].bridge_up = function() return true end
            w.m['ai-gates'] = {lever_links = function() return {[9] = {3}} end}
        """, w, direction, x2)
        assert w.ask()[:2] == (True, closed), (direction, x2, w.ask())


@test("ways: the game numbers its walk areas anew between two surveys: a floodgate open to the fort is not taken for one walled off")
def _():
    w, m = ways({2: ["", "#~~~~D......", "#,,,,#######"]})
    assert w.ask()[:2] == (True, False)
    w.walk["."] = 5
    w.t += 200                                           # (the way's watcher, between two reports)
    m.GROUPS_FN = lambda: (w.lua.eval("{[5] = true}"), 1)
    v = m.verdict(w.lua.eval(D))
    assert not v.closed and v.n_open == 1, dict(v)


@test("ways: a tile behind the door that can't be read is no wall: not said to be shut")
def _():
    w, m = ways({2: ["", "#~~~~Dw#....", "#,,,,#######"]})
    assert w.ask()[:2] == (True, True)
    real = m.make_reader
    m.make_reader = lambda: (lambda r: lambda x, y, z: None if (x, y, z) == (6, 1, 2) else r(x, y, z))(real())
    v = m.verdict(w.lua.eval(D))
    assert not v.closed and "could not be read" in v.why, dict(v)


@test("ways: a window or a statue alone between the cavern and the fort is a way (a beast breaks it); with a wall behind it none")
def _():
    for kind in ("WINDOW_ANY", "STATUE"):
        for row, closed in (("#,,,,.SSSS", False), ("#,,,,.#SSS", True)):
            w, m = ways({2: ["", row]})
            w.walk["."] = None                           # (nobody walks through it)
            m.BREAK_FN = None
            other = w.e.df["global"].world.buildings.other
            for k in ("DOOR", "HATCH", "FLOODGATE", "GRATE_WALL", "GRATE_FLOOR", "BARS_VERTICAL", "BARS_FLOOR"):
                other[k] = w.lua.table_from([])
            other[kind] = w.lua.eval("{{centerx = 5, centery = 1, z = 2}}")
            assert w.ask()[:2] == (True, closed), (kind, row, w.ask())


@test("ways: the last tile waits while the way's drawbridge is on its way up; up, it may go on")
def _():
    w, m = ways({2: ["", "#~~~~#......", "#,,,,#######"]}, x=20)
    d = w.lua.eval(D)
    for risen in (False, True):
        st = w.lua.table_from({"bridge": w.lua.eval("{id = 4, built = true}"), "bridge_linked": True, "bridge_up": True, "bridge_risen": risen})
        r = m.breach_gate(d, st, None, True)
        assert (r is None) if risen else (r is not None and r.waiting and "rising" in r.error), (risen, r and dict(r))


# --- the way ------------------------------------------------------------------------------------------------------------

@test("lua: one shut in on the way's stair, a beast on it with them inside the raised drawbridge: the hatch stays shut, and shuts again on it")
def _():
    f = LO.Fort()
    f.play(400, LO.READY)
    p = f.W.site[LO.SITE].plan
    f.W.cits[3] = f.lua.table_from({"id": 3, "pos": f.lua.table_from({"x": 14, "y": 14, "z": 20})})
    LO.man(f, p.top.x, p.top.y, 12)
    f.lua.execute("""
        local W, x, y = ...
        local e = getmetatable(W.env).__index
        local no = function() return false end
        e.dfhack.units = {isDead = no, isActive = function() return true end, isCitizen = no, isFortControlled = no, isTame = no,
                          isDanger = function() return true end, isGreatDanger = no, getReadableName = function() return 'Kol' end}
        e.dfhack.df2utf = function(s) return s end
        W.beast = {id = 77, flags1 = {}, enemy = {caste_flags = {}}, pos = {x = x, y = y, z = 9}}
        W.units = e.df.global.world.units
        e.dfhack.timeout = function(_, _, fn) W.beat = fn; return 1 end
    """, f.W, p.top.x, p.top.y)
    f.W.units.active = f.lua.table_from([f.W.beast])
    r = f.report()
    assert r["shut_in"] == 1 and r["hatch_closed"] and not r.get("open_for"), r
    f.W.units.active = f.lua.table_from([])
    r = f.report()
    assert r["open_for"] == "let_out" and not r["hatch_closed"], r
    f.W.env.CW_WATCH.on = False
    f.W.env.watch_start()
    f.W.beat()
    assert not f.report()["hatch_closed"], "nothing on the stair: left open for them"
    f.W.units.active = f.lua.table_from([f.W.beast])
    f.W.beat()
    r = f.report()
    assert r["hatch_closed"] and not r.get("open_for"), r


@test("lua: the way's last tile still rock, or its plug not readable: no way back for one walled out below")
def _():
    lua, w, lever, hatch, br = FX.bridge_world()
    d = w.site[FX.SITE]
    d.hatch_id = d.hatch_id or 1
    p = d.plan.out
    g = w.env.dfhack.maps.getWalkableGroup(w.env.xyz2pos(p.x, p.y, p.z))
    real = w.env.reqscript
    whole = lambda n: lua.table_from({"look": lambda _d: None}) if n == "ai-cavern-plug" else real(n)      # noqa: E731
    w.env.reqscript = whole
    assert w.env.reaches_group(g) is True

    def broken(_d):
        raise RuntimeError("unread")
    w.env.reqscript = lambda n: lua.table_from({"look": broken}) if n == "ai-cavern-plug" else real(n)
    assert w.env.reaches_group(g) is False
    w.env.reqscript = whole
    q = d.plan.door
    w.set(q.x, q.y, q.z, "WALL")
    assert w.env.reaches_group(g) is False


# --- the walls ----------------------------------------------------------------------------------------------------------

def walled(lua, w, row, st, first=1100):
    """Every wall of the stair built since the last look, and the next day's search whole: none on the list."""
    gs = FX.walls(st)
    for g in gs:
        w.set(g["x"], g["y"], g["z"], "WALL", False, 0)
    for i in range(40):
        FX.J.find(lua, w, row, FX.J.CITS_T, now=2400 + i)
    assert not FX.walls(w.env.JSTATE["Cavern2"])
    return gs


def out_of(w, g):
    out = (2 * g["x"] - 50, 2 * g["y"] - 50, g["z"])
    w.set(*out, "FLOOR", True, 7)
    return out


def dwarf(i, name, o):
    return {"id": i, "name": name, "x": o[0], "y": o[1], "z": o[2]}


@test("lua: the last wall built between two looks, its builder behind it, and the game loaded again since: the wall still comes down, and he is named")
def _():
    lua, w, row, st = FX.jworld()
    lua.execute("""local w = ...; local S = {}
        w.env.dfhack.persistent = {getSiteData = function(k, d) return S[k] or d end, saveSiteData = function(k, v) S[k] = v end}""", w)
    out = out_of(w, walled(lua, w, row, st)[0])
    assert len(py(w.env.JSTATE["Cavern2"].walls)) > 0, "kept though never seen finished"
    w.env.JSTATE["Cavern2"] = None                       # (a reload)
    e = FX.Env(lua, cits=[dwarf(3, "Kogan", out)], groups={out: 7}, beast=True)
    opts = {"read": w.read, "bldg": w.bldg, "budget": T(lua, {"reads": 10 ** 7, "ms": 10 ** 6}), "hold": e.table()}

    def look(now):
        js, _ = w.env.find(T(lua, row), T(lua, {1: True}), T(lua, FX.J.CITS_T), "map1", now, lua.table_from(opts))
        return [j["walled_out"] for j in py(js) if j.get("walled_out")]
    said = look(5000)
    assert said and said[0]["name"] == "Kogan" and "great beast" in said[0]["why"], said
    e.beast = False
    assert "marked for removal" in look(6000)[0]["why"] and len(e.removed) == 1


@test("lua: a hostile by one wall hides neither his other wall nor the next dwarf's; one marked already: he waits for that one")
def _():
    lua, w, row, st = FX.jworld()
    gs = walled(lua, w, row, st)
    st = w.env.JSTATE["Cavern2"]
    a, b = gs[0], next(g for g in gs if abs(g["x"] - gs[0]["x"]) + abs(g["y"] - gs[0]["y"]) > 2)
    oa, ob = out_of(w, a), out_of(w, b)
    near = lambda x, y, z: max(abs(x - oa[0]), abs(y - oa[1])) <= 1      # noqa: E731
    e = FX.Env(lua, cits=[dwarf(3, "Kogan", oa), dwarf(4, "Urist", ob)], groups={oa: 7, ob: 8})
    env = e.table()
    env.hostile_near = near
    r = py(w.env.hold_walls(st, 3000, w.read, env))
    assert len(e.removed) == 1 and not near(*e.removed[0]) and r["walled_out"]["name"] == "Urist", (e.removed, r)
    env.hostile_near = lambda *_a: False
    e.cits = [dwarf(4, "Urist", ob)]
    r = py(w.env.hold_walls(st, 3700, w.read, env))
    assert len(e.removed) == 1 and "removed lately" in r["walled_out"]["why"], (e.removed, r)


@test("lua: a hatch or wall placed after refusals: the next refusal rests one day again, not a month")
def _():
    lua, w, row, st = FX.jworld()
    g = FX.walls(st)[0]
    ask = T(lua, {"x": g["x"], "y": g["y"], "z": g["z"], "build": "wall"})
    no = lua.eval("function() return false, 'no' end")
    for i in range(6):
        w.env.build_gate(ask, no, 2000 + i)
    assert w.env.build_gate(ask, w.place, 90000).ok is True
    assert w.env.build_gate(ask, no, 100000).ok is False
    k = w.k(g["x"], g["y"], g["z"])
    assert st.refused[k] == 100000, st.refused[k]


# --- the seal -----------------------------------------------------------------------------------------------------------

@test("lua: the entrance's drawbridge would not rise (somebody on it) and the beast breaks its door: the bridge is asked again all the same")
def _():
    L, E = G7.lua_rig()
    G7.place(L, E, [G7.HOME, G7.BEAST])
    E.G.tiles["113,154,134"] = G7.T(L, {"id": 700, "lever": 118, "jobs": [], "gate_flags": {"raised": False, "raising": False}})
    E.G.entrances[1] = G7.T(L, {"id": 1, "kind": "cavern", "equipment": [{"id": 609, "kind": "door"}],
                                "outer": [{"id": 700, "kind": "bridge", "lever_id": 118}]})
    gates = E.reqscript("ai-gates")
    gates.bridge_hold = lambda *_a: True
    r = G7.seal(L, E, {"destroyer": "Crawledace"})
    assert r.ok and r.raise_failed == 1, dict(r)
    E.G.tiles["111,154,134"] = None                      # broken
    r = G7.seal(L, E, {"destroyer": "Crawledace"})
    assert r.raise_failed == 1, dict(r)
    gates.bridge_hold = lambda *_a: False
    r = G7.seal(L, E, {"destroyer": "Crawledace"})
    assert r.raised == 1 and E.G.tiles["113,154,134"].gate_flags.raised is True, dict(r)


finish()
