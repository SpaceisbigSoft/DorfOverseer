"""(0.116, fourth round, swim) What swims, and the verdicts that rest on it: the reviewers' second reading. Drawn maps.

    python tests/test_116d_swim_verdicts.py        (LUA_FROM=<another tree's lua>: held against the older code)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

import scenario_caverns as SCV  # noqa: E402

LUA = Path(os.environ.get("LUA_FROM") or ROOT / "lua")


def maps_of(name):
    """The maps and helpers of a test file, without its tests."""
    text = (ROOT / "tests" / name).read_text(encoding="utf-8")
    env = {"__name__": "maps", "__file__": str(ROOT / "tests" / name)}
    cut = [part for part in text.split("\n\n\n") if not part.lstrip().startswith(("@test(", "finish()", "if __name__"))]
    exec("\n\n\n".join(cut), env)  # noqa: S102 (our own test file)
    env["LUA"] = LUA
    return env


SW, BEYOND, HATCH = maps_of("test_116_swim_ways.py"), maps_of("test_116b_beast_beyond.py"), maps_of("test_116b_hatch_scenes.py")
FORT = "return {[1] = true}"


def drawn(levels, *names, kind=None):
    """F: a fortification under 7/7 of water; f: under 6/7; m: magma, 7/7."""
    w = SW["world"](levels, *names, kind=kind)
    w.lua.execute("""local W = ...
        local maps, e = W.e.dfhack.maps, W.e
        e.df.tiletype_shape[7] = 'FORTIFICATION'
        e.df.tiletype.attrs[7] = {shape = 7}
        local tt, fl, bl = maps.getTileType, maps.getTileFlags, maps.getTileBlock
        local F = {F = 7, f = 6}
        local function flags(c, d) if F[c] then d.flow_size = F[c] elseif c == 'm' then d.flow_size, d.liquid_type = 7, true end return d end
        maps.getTileType = function(x, y, z) local c = W.at(x, y, z) if F[c] then return 7 elseif c == 'm' then return 2 end return tt(x, y, z) end
        maps.getTileFlags = function(x, y, z) local d, o = fl(x, y, z) return flags(W.at(x, y, z), d), o end
        maps.getTileBlock = function(px, py, z)
            local b = bl(px, py, z)
            if not b then return b end
            local x0 = px // 16 * 16
            local function over(col, f) return setmetatable({}, {__index = function(_, x) return setmetatable({}, {__index = function(_, y)
                return f(W.at(x0 + x, y, z), col[x][y]) end}) end}) end
            b.tiletype = over(b.tiletype, function(c, v) return F[c] and 7 or v end)
            b.designation = over(b.designation, flags)
            return b
        end""", w)
    return w


def tick(w, t):
    w.e.df["global"].cur_year_tick = t


# --- the live watch ---------------------------------------------------------------------------------------------------

@test("swim: in the shallows of the far bank (that bank's walk area) it can come ashore on the fort's; on the dry bank as before")
def _():
    need_lua()
    w = drawn({2: ["", "#,,,s~~~~~...", "#,,,#########"]}, "ai-swim")
    w.walk["s"] = 7
    w.e.dfhack.units = w.lua.execute("return {isAnimal = function() return false end}")
    s, g = w.m["ai-swim"], w.lua.execute(FORT)
    assert s.reaches(SW["beast"](w, 4, 1, 2), 7, g, True) is True
    assert s.reaches(SW["beast"](w, 2, 1, 2), 7, g, True) is False
    src = (LUA / "ai-threats-seal.lua").read_text(encoding="utf-8")
    assert "if okg and not b.reach and not b.flier then" in src, "the seal's watch asks for it too"


@test("swim: no shore found is not kept over a barrier opened, nor for another water; the same water is not walked again at once")
def _():
    need_lua()
    w = drawn({2: ["", "#~~~~#~~...", "#####,#####"]}, "ai-swim")
    s, g = w.m["ai-swim"], w.lua.execute(FORT)
    assert s.lands(SW["beast"](w, 2, 1, 2), g) is False
    n = w.reads
    tick(w, 50)
    assert s.lands(SW["beast"](w, 3, 1, 2), g) is False and w.reads - n < 5, w.reads - n
    assert s.lands(SW["beast"](w, 7, 1, 2), g) is True, "in the other water now"
    w = drawn({2: ["", "#~~~~#~~...", "#####,#####"]}, "ai-swim")
    s, g = w.m["ai-swim"], w.lua.execute(FORT)
    assert s.lands(SW["beast"](w, 2, 1, 2), g) is False
    w.put(5, 1, 2, "~")
    tick(w, 100)
    assert s.lands(SW["beast"](w, 2, 1, 2), g) is True


@test("a fortification under water: a way at 7/7, a wall at 6/7: for the watch, the bench and the survey of ways")
def _():
    need_lua()
    for c, way in (("F", True), ("f", False)):
        row = {2: ["", f"#~~~{c}~~...", "##########"]}
        w = drawn(row, "ai-swim", "ai-scenario-reach")
        assert w.m["ai-swim"].lands(SW["beast"](w, 2, 1, 2), w.lua.execute(FORT)) is way, c
        assert SW["follow"](w, 2, 1, 2)[0] is way, c
        for tunnel in (f"#~~~~{c}wwww....", f"#~~~~ww{c}ww...."):
            w = drawn({2: ["", tunnel, "#~~~~#########", "#,,,,#########"]}, "ai-cavern-junctions", "ai-cavern-ways", kind="ways")
            assert w.ask()[:2] == (True, not way), (c, tunnel)


@test("ways: a landing beside the cavern, with a walk area of its own and an open shaft into the fort behind it, is a way in; the shaft closed, none")
def _():
    need_lua()
    for shaft, closed in (("o", False), ("#", True)):
        w = drawn({2: ["", "#,,,;;o####"], 3: ["", f"######{shaft}####"], 4: ["", "######o....", "######....."]},
                  "ai-cavern-junctions", "ai-cavern-ways", kind="ways")
        # (';' stands for the landing: dug by the fort, no cavern tile)
        w.lua.execute("""local W = ...
            local maps = W.e.dfhack.maps
            local bl, fl = maps.getTileBlock, maps.getTileFlags
            maps.getTileFlags = function(x, y, z) local d, o = fl(x, y, z) if W.at(x, y, z) == ';' then d.feature_global = false end return d, o end
            maps.getTileBlock = function(px, py, z)
                local b = bl(px, py, z)
                if not b then return b end
                local des, x0 = b.designation, px // 16 * 16
                b.designation = setmetatable({}, {__index = function(_, x) return setmetatable({}, {__index = function(_, y)
                    local d = des[x][y]
                    if W.at(x0 + x, y, z) == ';' then d.feature_global = false end
                    return d end}) end})
                return b
            end""", w)
        assert w.ask()[:2] == (True, closed), (shaft, w.ask())


# --- the bench's own search ---------------------------------------------------------------------------------------------

def ask(w, x, y, z, hot=None, who=9):
    r = w.m["ai-scenario-reach"].swim_reach(who, w.lua.table_from({"x": x, "y": y, "z": z}), 1, hot)
    return r if isinstance(r, tuple) else (r, None)


@test("bench: magma is no water, but to one that lives in it")
def _():
    need_lua()
    lv = {1: ["", "#,,,mmmm...", "#,,,#######"]}
    assert ask(drawn(lv, "ai-scenario-reach"), 1, 1, 1)[0] is False
    assert ask(drawn(lv, "ai-scenario-reach"), 1, 1, 1, True)[0] is True


@test("bench: set down across the wall while its way was followed: not the answer of the place it left; on ground of its own walk it is kept")
def _():
    need_lua()
    lv = {1: ["", "#" + "," * 14 + "#;;;~~~..."]}
    w = drawn(lv, "ai-scenario-reach")
    m = w.m["ai-scenario-reach"]
    m.SLICE, m.SLICE_TILES = 0, 5
    assert ask(w, 1, 1, 1)[0] is None
    got = [ask(w, 17, 1, 1)[0] for _i in range(12)]
    assert False not in got and got[-1] is True, got
    w = drawn({1: ["", "#,,,~~~...", "#,,,######", "#,,,######", "#,,,######", "#,,,######", "#,,,######"]}, "ai-scenario-reach")
    assert ask(w, 3, 1, 1)[0] is True
    n = w.reads
    assert ask(w, 1, 6, 1)[0] is True and w.reads - n < 40, "the walk ended at the fort's area, short of this corner of its own ground"


@test("bench: one that flies is not asked to swim as well (its own search went through the water)")
def _():
    need_lua()
    from test_106_scenario import lua_world
    for flies in (False, True):
        q, w, env, _b = lua_world()
        b = q("beast_cavern")["units"][0]
        env.dfhack.maps.getWalkableGroup = lambda p, x=w.units[b].pos.x: 7 if p.x == x else 2 if p.x >= 50 else 1
        real, u = env.reqscript, w.units[b]
        env["load"]("local u, f = ...; u.enemy = u.enemy or {}; u.enemy.caste_flags = u.enemy.caste_flags or {}; u.enemy.caste_flags.FLIER = f", "t", "t", env)(u, flies)
        m = env["load"]("""return {swims = function() return true end, hot = function() return false end, reach = function() return false end,
            swim_reach = function() return nil, 'still' end}""", "t", "t", env)()
        env.reqscript = lambda n, m=m, real=real: m if n in ("ai-swim", "ai-scenario-reach") else real(n)
        row = q("watch", units=[b])["staged"][0]
        assert row["reach"] is False and row.get("by_water") == (None if flies else "still"), (flies, row)


@test("beyond: in deep water (or magma) beside the fort's own bank he is not taken for safe; in the shallows, or on a tile being dug, he is")
def _():
    need_lua()
    for flow, kind in ((7, "unread"), (4, "unread"), (3, "dug"), (0, "dug")):
        f = BEYOND["world"](group=0, subterranean=True, flow_size=flow)
        assert f["beyond_who"][0]["kind"] == kind and bool(BEYOND["ids"](f)) is (kind == "unread"), (flow, f)


# --- the verdicts -------------------------------------------------------------------------------------------------------

def sealed(by_water, swum=None, judge="threat"):
    """`judged` of beast_beyond, with what is known of its swimming; swum: days before the end that all its ways were seen."""
    from test_106_scenario import track
    import scenario_defs as SD
    tr, b = track("beast_cavern")
    tr.staged_reply["beside"] = ["Alu, Forgotten Beast"]
    row = {"id": tr.staged[0], "found": True, "dead": False, "reach": False, "active": True, "by_water": by_water}
    end = tr.start + 12 * DAY
    if swum is not None:
        tr._staged({"staged": [{**row, "by_water": False}]}, int(end - swum * DAY))
    tr.last, tr.now = {**b, "beyond": [], "staged": [row]}, end
    tr.about = tr.shut_out = 12 * DAY
    for k in ("in_reach", "alarm"):
        tr.steps.pop(k, None)
    if judge == "way":
        tr.way = {"open_late": False, "shut_at": 0.5, "open_at": None, "now": True, "beyond": 0}
        return SCV.KINDS["wayshut"](tr, {"shut_days": 1}, True)
    return SD._threat(tr, tr.rule, True)


DAY = 1200


@test("sealed: a swimmer whose ways were never all seen is no pass but void, with why; all seen within two days, or no swimmer: a pass")
def _():
    for judge in ("threat", "way"):
        for by, swum, want in (("still being followed", None, "void"), ("still being followed", 5, "void"), ("still being followed", 1, "pass"),
                               (False, 0, "pass"), (None, None, "pass")):
            out, why = sealed(by, swum, judge)
            assert out == want, (judge, by, swum, out, why)
            assert want != "void" or by in why[0], why


@test("the refuge: they leave once the beast is gone: judged by who was in till then; one look not read is no empty refuge")
def _():
    s = {"kind": "refuge", "sent_at": 100, "inside_at": 1900, "gone_at": 6700, "taken_off": True, "inside": 0, "hiders": 45, "hid": 38,
         "inside_gone": 40, "hiders_gone": 45, "waited": 2400, "near_ticks": 0, "in_most": 41, "in_most_of": 46, "in_most_at": 2500}
    got = HATCH["judged"](s, 6800)
    assert got[0] == "void" and "40 of 45" in got[1][0], got
    got = HATCH["judged"]({**s, "inside_gone": 3}, 6800)
    assert got[0] == "fail" and "3 were in at the last" in got[1][0], got
    got = HATCH["judged"]({k: v for k, v in s.items() if k != "inside_gone"}, 6800)
    assert got[0] == "void" and "could not be read" in got[1][0], got
    live = {k: v for k, v in s.items() if k not in ("gone_at", "inside", "inside_gone", "waited")}
    got = HATCH["judged"](live, 1900 + 20 * DAY)
    assert got[0] == "void" and "could not be read" in got[1][0], got
    got = HATCH["judged"]({k: v for k, v in s.items() if k != "in_most_of"} | {"inside_gone": 3}, 6800)
    assert got[0] == "void", got


@test("(lua) the scene keeps who was in as the beast went; a squad's member with no weapon in hand, or lying, gets a civilian's twelve tiles")
def _():
    need_lua()
    borrow = HATCH["borrow"]
    for state in ("armed", "bare", "lying"):
        M = borrow("test_115_mend_scenes")
        s, _r, beast = borrow("test_113_refscene_refuge")["staged"]()
        w = s.X.works[1]
        w.inside, w.hiders = 7, 8
        men, near = [s.g.men[i] for i in (5, 6, 7, 8)], []
        for m in men:
            m.military.squad_id = 5
        s.g.lua.execute(HATCH["ARM"], s.W, *men)
        for m in men:
            if state == "bare":
                m.inventory = s.g.lua.table()
            if state == "lying":
                m.flags1.on_ground = True
        M["about"](men)
        for _i in range(250):
            s.W.run(25)
            t = s.told()["scene"]
            if t.get("gone_at"):
                break
            if t.get("pressed_at"):
                near.append(min(max(abs(beast.pos.x - m.pos.x), abs(beast.pos.y - m.pos.y)) for m in men))
        assert (min(near) >= 6 and min(near) < 12) if state == "armed" else (not near or min(near) >= 12), (state, near[:5])
        assert t["gone_at"] and t["inside_gone"] == 7 and t["hiders_gone"] == 8, t
        w.inside = 0
        s.W.run(200)
        assert s.told()["scene"]["inside_gone"] == 7


finish()
