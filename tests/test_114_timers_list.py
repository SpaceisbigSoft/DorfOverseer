"""(0.114 timers) Every timer of the game's side stands on one list (lua/ai-watches.lua LIST), and each look goes through
one door: its cost, one shared reading, errors told once. A new timer that is not listed fails here.

    python3 tests/test_114_timers_list.py
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402

LUA_DIR = ROOT / "lua"
STARTS = re.compile(r"\bdfhack\.timeout\s*\(|\b(?:pcall|try)\(dfhack\.timeout\s*,")
DOOR = "(dfhack.ai_watched or pcall)"


def code(path):
    """The file's lines without their comments (no string of ours holds two dashes before a timer)."""
    return [ln.split("--", 1)[0] for ln in path.read_text(encoding="utf-8").splitlines()]


FILES = {str(p.relative_to(LUA_DIR))[:-4]: code(p) for p in sorted(LUA_DIR.rglob("*.lua"))}

GAME = r"""
local src, util = ...
local G = {clock = 0, tick = 100, paused = false, told = {}, reads = 0, lookups = 0, mods = {}}
SC_MAP_UNLOADED = 4
os = setmetatable({clock = function() return G.clock end}, {__index = os})
df = {global = {}}
setmetatable(df.global, {__index = function(_, k) if k == 'pause_state' then return G.paused end
    if k == 'cur_year' then return 0 end if k == 'cur_year_tick' then return G.tick end end})
dfhack = {onStateChange = {}, printerr = function(s) table.insert(G.told, s) end}
dfhack.BASE_G = _G
function reqscript(n) G.lookups = G.lookups + 1 return G.mods[n] end
dfhack.reqscript = reqscript
local function mod(n, text) local e = setmetatable({}, {__index = _G}); G.mods[n] = e; assert(load(text, n, 't', e))() return e end
G.U = mod('ai-util', util)
G.W = mod("ai-watches", src); G.lookups = 0
return G
"""


def game():
    lua = LuaRuntime(unpack_returned_tuples=True)
    util = (LUA_DIR / "ai-util.lua").read_text(encoding="utf-8")
    # its parts are not needed here
    util = "LOOKING, REPORT_CTX, SPEED_ON = nil, nil, true\n" + re.search(r"^function look_memo.*?^end$", util, re.M | re.S).group(0) \
        + "\nfunction abs_tick() return df.global.cur_year * 403200 + df.global.cur_year_tick end"
    g = lua.execute(GAME, (LUA_DIR / "ai-watches.lua").read_text(encoding="utf-8"), util)
    return lua, g


@test("every file that starts a timer is on the list, with as many as it starts; nothing on the list is gone")
def _():
    _, g = game()
    listed = {r.file: r.timers for r in g.W.LIST.values()}
    assert len(listed) == len(list(g.W.LIST.values())), "a file listed twice"
    found = {}
    for f, lines in FILES.items():
        n = sum(len(STARTS.findall(ln)) for ln in lines)
        if n:
            found[f] = n
    assert found == listed, {"in the code": sorted(found.items() - listed.items()), "on the list": sorted(listed.items() - found.items())}
    for r in g.W.LIST.values():
        assert r.bench or (r.every and r.reads and r.acts and r.ends and r.away in ("on", "ends")), r.file


@test("no other clock is used: repeat-util only read, no timer kept under another name")
def _():
    for f, lines in FILES.items():
        text = "\n".join(lines)
        assert "scheduleEvery" not in text and "scheduleUnlessAlreadyScheduled" not in text, f
        assert not re.search(r"=\s*dfhack\.timeout\s*$", text, re.M), f


@test("each listed look goes through the door under its name, always with a function of its own")
def _():
    _, g = game()
    want = {(r.file, n) for r in g.W.LIST.values() if r.name for n in r.name.values()}
    have = set()
    for f, lines in FILES.items():
        text = "\n".join(lines)
        assert text.count(DOOR) == text.count(DOOR + "(function()"), f          # (pcall hands the name on as an argument)
        for m in re.finditer(re.escape(DOOR), text):
            name = re.compile(r"\bend, '([\w ]+)'").search(text, m.end())
            assert name, f
            have.add((f if f != "ai-berserk-party" else "ai-feat-safety", name.group(1).strip()))
    assert have == want, have ^ want


@test("each feature's ensure (every 300 frames) is on the list")
def _():
    _, g = game()
    have = {f[len("ai-feat-"):] for f, lines in FILES.items() if f.startswith("ai-feat-") and any(re.match(r"\s*ensure\s*=", ln) for ln in lines)}
    assert have == set(g.W.ENSURE), have ^ set(g.W.ENSURE)


@test("a look: as pcall, its answers whole; what is read twice is walked once, and so for all looks of the tick; not in the next tick, a paused game or outside")
def _():
    lua, g = game()
    run = lua.eval("""function(G)
        local function dangers() return G.U.look_memo('d', function() G.reads = G.reads + 1 return {G.reads} end) end
        return function() return dfhack.ai_watched(function() dangers() reqscript('ai-util') reqscript('ai-util') return dangers()[1], nil, 'x' end, 'a') end, dangers
    end""")(g)
    look, bare = run
    assert look() == (True, 1, None, "x") and g.lookups == 1
    assert look()[1] == 1 and g.lookups == 1                      # the next watch of the same tick
    g.clock = 1.0
    assert look()[1] == 2                                         # a command's, later at the same tick
    g.tick = 101
    assert look()[1] == 3
    g.paused = True
    assert look()[1] == 4 and look()[1] == 5
    bare(), bare()
    assert g.reads == 7 and g.U.LOOKING is None                   # outside a look nothing is kept
    lua.execute("assert(reqscript == dfhack.reqscript)")
    g.lookups = 0
    lua.execute("reqscript('ai-util') reqscript('ai-util')")
    assert g.lookups == 2                                         # the real one is back


@test("an error is an answer, told once and kept in the report; a look within a look; the script look-up is put back after both")
def _():
    lua, g = game()
    lua.globals().G = g
    lua.execute("""
        for i = 1, 5 do
            G.tick = 100 + i
            local ok, err = dfhack.ai_watched(function() error('no unit ' .. i) end, 'bad')
            assert(ok == false and tostring(err):find('no unit'))
        end
        local ok, inner, v = dfhack.ai_watched(function() G.clock = G.clock + 0.004 return dfhack.ai_watched(function() G.clock = G.clock + 0.002 return 7 end, 'inner') end, 'outer')
        assert(ok and inner and v == 7)
        G.lookups = 0; reqscript('ai-util'); reqscript('ai-util'); assert(G.lookups == 2)""")
    assert len(g.told) == 1 and "bad" in g.told[1]
    r = g.W.report()
    assert r.failing[1].name == "bad" and r.failing[1].row == 5 and r.top[1].name == "outer" and r.top[1].max == 6 and r.looks == 7, dict(r)
    lua.execute("dfhack.ai_watched(function() end, 'bad')")
    assert g.W.report().failing[1].row == 0
    g.tick = 3000
    assert len(g.W.report().failing) == 0
    lua.execute("dfhack.onStateChange['ai-watches'](4)")
    assert g.W.report().looks == 0


def world_of(name):
    """The made-up game of another test file, without running its tests."""
    path = ROOT / "tests" / name
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.Assign, ast.Try, ast.ClassDef))
                 or isinstance(n, ast.FunctionDef) and n.name != "_" or isinstance(n, ast.Expr) and "sys.path" in ast.unparse(n)]
    ns = {"__file__": str(path), "__name__": "world"}
    exec(compile(tree, name, "exec"), ns)
    return ns


@test("the dangers in sight: one walk of the units for all who ask in one look, each with rows of his own; a walk each outside")
def _():
    lua, g = game()
    src = (LUA_DIR / "ai-gates-watch.lua").read_text(encoding="utf-8")
    lua.globals().G = g
    lua.globals().SRC = re.search(r"^function visible_dangers.*?^end$", src, re.M | re.S).group(0)
    lua.execute("""
        U, asked = G.U, 0
        local no, yes = function() return false end, function() return true end
        dfhack.units = {isAlive = function() asked = asked + 1 return true end, isCitizen = no, isHidden = no, isDanger = yes, isInvader = yes,
                        isGreatDanger = no, isSemiMegabeast = no}
        wild_pack_ids, small_wildlife, sealed_below = function() return {} end, no, no
        df.creature_raw = {find = function() end}
        local active = {}
        for i = 1, 300 do active[i] = {id = i, pos = {x = i, y = 0, z = 0}, flags1 = {}} end
        df.global.world = {units = {active = active}}
        assert(load(SRC))()
        dfhack.ai_watched(function()
            local a, n = visible_dangers()
            a[1].great = 'mine'; table.remove(a)
            local b, m = visible_dangers()
            assert(#a == 299 and #b == 300 and b[1].great == false and n == 0 and m == 0)
        end, 'x')
        assert(G.W.report().looks == 1 and #G.W.report().failing == 0, G.told[1])
        assert(asked == 300, asked)
        visible_dangers() visible_dangers()
        assert(asked == 900)""")


@test("the speed cap's watch: a look that throws gives the cap back and looks again; before, it died there with the cap high")
def _():
    ns = world_of("test_106_fps.py")
    ns["GAME"] = ns["GAME"].replace("isMapLoaded = function() return G.map end", "isMapLoaded = function() if G.boom then error('boom') end return G.map end")
    G, act, lua = ns["lua_game"]()
    assert act(cap=300, low=100)["ok"] and G.E.fps == 300
    lua("G.boom = true G.beat()")
    assert G.E.fps == 100, G.E.fps
    # DF would not take it: asked again at the next look
    G, act, lua = ns["lua_game"]()
    act(cap=300, low=100)
    lua("G.boom, G.broken = true, true G.beat()")
    assert G.E.fps == 300 and G.live() == 1
    lua("G.broken = false G.beat()")
    assert G.E.fps == 100


@test("gone: halted, or away at the away watcher's last look; the crews' holders ask it, and older parts without it are halted's word alone")
def _():
    L, M = world_of("test_f5_deadman.py")["world"]()
    assert M.gone() is False
    M.AWAY.why = "away"
    assert M.gone() is True
    M.AWAY.why = None
    M.set_halted(True)
    assert M.gone() is True
    for f in ("ai-feat-dig_crew", "ai-feat-bench_crew"):
        src = re.search(r"^GAME\.halted = function\(\).*?^end$", (LUA_DIR / f"{f}.lua").read_text(encoding="utf-8"), re.M | re.S).group(0)
        for state, want in (("is_halted = no, gone = yes", True), ("is_halted = no, gone = no", False), ("is_halted = yes", True), ("is_halted = no", False)):
            got = LuaRuntime().execute("GAME = {} local function yes() return true end local function no() return false end "
                                       "function reqscript() return {" + state + "} end " + src + " return GAME.halted()")
            assert got is want, (f, state)


@test("the gate race: a look that throws ends its race, so that the gate watcher's next look decides")
def _():
    src = (LUA_DIR / "ai-gate-race.lua").read_text(encoding="utf-8")
    fn = re.search(r"^look = function\(id\).*?^end$", src, re.M | re.S).group(0)
    assert LuaRuntime().execute("dfhack, RACES, DONE = {}, {[4] = {}, [5] = {}}, {} local function look_once() error('unread') end local look " + fn
                                + " look(4) return RACES[4] == nil and RACES[5] ~= nil and DONE.error:find('unread') ~= nil") is True


@test("the brain says which of the game's watches fail; a look that is well again is not said")
def _():
    import planner_gates
    from planner import Memory, PLANNER_CONFIG
    row = {"name": "berserk", "n": 9, "row": 4, "error": "no unit", "at": 5}
    for r, said in ((row, True), ({**row, "row": 0}, False), ({**row, "name": "gates"}, False)):
        s = {"date": {"year": 250, "tick": 5}, "features": {"watches": {"failing": [r]}}}
        notes = []
        planner_gates._gate_rules(s, Memory(), dict(PLANNER_CONFIG), {"gates": True}, False, [], notes, {})
        assert any("own watch 'berserk' fails, 4 look(s)" in n for n in notes) is said, (r, notes)


finish()
