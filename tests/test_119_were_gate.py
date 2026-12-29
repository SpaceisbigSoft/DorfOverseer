"""(0.119) The one hidden danger that shuts a gate: a werebeast in beast form within 12 tiles (the owner, 29 Dec 2026).

Every other hidden enemy stays uncounted (0.105.3), and the hold ends with the full moon at the latest (lua/ai-gate-were.lua).

    python3 tests/test_119_were_gate.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()


def upto(name, mark):
    g = {"__file__": str(ROOT / "tests" / name), "__name__": "rig"}
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    exec(compile(src[:src.index(mark)], name, "exec"), g)
    return g


_g = upto("test_106_gates.py", "# --- 1. the danger's distance")
LUA, t, shut = _g["LUA"], _g["t"], _g["shut"]
_c = upto("test_115_crush_bridge.py", '\n@test("the child of game 6')
HATCH, PHASE = 108, 1108

LOAD = r"""
local E, src, weres, facts, now = ...
local old, mods = E.reqscript, {}
local function get(name)
    if name == 'ai-gates' then return E end
    return mods[name] or old(name)
end
local function load_in(name, text)
    -- (names the host has too are this file's own here)
    local env = setmetatable({reqscript = get, GAME = false, HOLD = false, BACK = false}, {__index = E})
    mods[name] = env
    assert(load(text, name, 't', env))()
    return env
end
load_in('ai-threat-facts', facts)
local M = {OUT_FROM = 2, p = 27, danger = nil}
M.phase_now = function() return M.p end
M.danger = function(p) if p == nil then return nil end return p >= 26 or p < 2 end
mods['ai-feat-weres'] = M
local D = E.dfhack.units
D.isAlive = function(u) return not u.dead end
D.isDead = function(u) return u.dead == true end
D.isActive = function(u) return not u.left end
D.isHidden = function(u) return u.hidden == true end
D.isOwnGroup = function(u) return u.ours == true end
D.isFortControlled = function(u) return u.ours == true end
D.isTame = function() return false end
D.isSemiMegabeast = function() return false end
E.df.creature_raw = {find = function(r) return {creature_id = 'X', caste = {[0] = {misc = {buildingdestroyer = r == 66 and 2 or 0}}}} end}
E.now_tick_abs = now
E.reqscript = get
return load_in('ai-gate-were', src), M
"""


def text(name):
    return (ROOT / "lua" / name).read_text(encoding="utf-8")


def add(E, now, lua=LUA):
    return lua.execute(LOAD, E, text("ai-gate-were.lua"), None, text("ai-threat-facts.lua"), now)


def rig():
    E, G, F = _g["rig"](closed=False)
    G.fault = "none"
    A, M = add(E, LUA.eval("function(G) return function() return G.t end end")(G))
    E.GATES.armed, E.GATES.peak = True, 0
    return SimpleNamespace(E=E, G=G, F=F, A=A, M=M)


def creature(G, far, i=1, were=True, hidden=True, danger=True, **kw):
    G.units[i] = t({"id": 900 + i, "danger": danger, "hidden": hidden, "civ_id": -1, "race": 66 if were else 5, "caste": 0,
                    "flags1": t({"caged": False, "chained": False}), "flags2": t({}),
                    "enemy": t({"normal_race": 5, "were_race": 66 if were else -1, "caste_flags": t({"FLIER": False})}),
                    "pos": t({"x": HATCH + far, "y": 149, "z": 171}), **kw})
    G.groups[f"{HATCH + far},149,171"] = 5151
    return G.units[i]


def look(r, n=1):
    for _ in range(n):
        r.G.advance(100)
        r.E.check()
    return shut(r.G)


def held(far=10):
    r = rig()
    u = creature(r.G, far)
    assert look(r)
    look(r)
    assert r.A.holds(r.E, r.E.GATES.entrances[1])
    return r, u


@test("a hidden werebeast at 11 and 12 tiles shuts the gate, at 13 it does not, one of ours outside or not")
def _():
    for far, closes in ((11, True), (12, True), (13, False), (30, False)):
        r = rig()
        creature(r.G, far)
        assert look(r) == closes, far


@test("any other hidden enemy still shuts nothing: a goblin, a were in its own form")
def _():
    r = rig()
    creature(r.G, 3, were=False)
    assert not look(r, 3)
    r = rig()
    u = creature(r.G, 3)
    u.race, u.enemy.were_race = 5, 66
    assert not look(r, 3)


@test("one in sight is the old rule's: the same with the switch on and off, and this file begins nothing")
def _():
    for far in (5, 12, 13, 20, 40, 70):
        got = []
        for on in (True, False):
            r = rig()
            r.F.switch(t({"hidden_were": on}))
            creature(r.G, far, hidden=False)
            got.append([look(r) for _ in range(3)])
            assert r.A.report() is None
        assert got[0] == got[1], (far, got)


@test("held while it stands 13 to 20 tiles off; past 20 for half a day: open; no to and fro at the line")
def _():
    r, u = held(12)
    for x in (13, 12, 14, 20, 13, 12, 19, 13, 12, 20) * 2:
        u.pos.x = HATCH + x
        assert look(r), x
    u.pos.x = HATCH + 40
    assert look(r, 5)
    assert not look(r, 2)
    u.pos.x = HATCH + 13
    assert not look(r, 3), "13 again: only 12 shuts"


@test("itself again, dead, caged, off the map: open at the next look")
def _():
    for how in ("self", "dead", "left", "caged", "gone"):
        r, u = held()
        if how == "self":
            u.race = 5
        elif how == "caged":
            u.flags1.caged = True
        elif how == "gone":
            r.G.units[1] = None
        else:
            u[how] = True
        assert not look(r), how


@test("the moon is over: open at the next look with it still there; not shut again; the next moon it shuts")
def _():
    r, _u = held()
    r.M.p = 1
    assert look(r)
    r.M.p = 2
    assert not look(r)
    assert not look(r, 5)
    r.G.t = r.G.t + 25 * PHASE
    r.M.p = 26
    assert look(r)


@test("a moon that can't be read begins no hold, and holds none past the end worked out when it began")
def _():
    r = rig()
    creature(r.G, 5)
    r.M.p = None
    assert not look(r, 2)
    r, _u = held()
    start = r.G.t
    r.M.p = None
    while look(r):
        assert r.G.t - start <= 3 * PHASE + 100
    assert r.G.t - start > 2 * PHASE
    r.M.p = 1                                    # (read again, still full: not begun anew)
    assert not look(r, 5)


@test("one that can't be read any more is not gone: held, to the hard end")
def _():
    r, u = held()
    u.enemy.normal_race = None
    assert look(r, 10)
    r.M.p = 2
    assert not look(r)


@test("a dwarf of ours who changed inside shuts nothing, nor does a guest changed well inside")
def _():
    for kw in ({"citizen": True}, {"ours": True}):
        r = rig()
        creature(r.G, 2, **kw)
        assert not look(r, 3), kw
    r = rig()
    creature(r.G, 2)
    r.E.inside_fort = LUA.eval("function() return true end")
    assert not look(r, 3)


@test("the switch: off nothing is shut, and off while held lets go; halted: let go")
def _():
    r = rig()
    assert r.F.section().hidden_were_on
    r.F.switch(t({"hidden_were": False}))
    assert not r.F.section().hidden_were_on
    creature(r.G, 5)
    assert not look(r, 3)
    r, _u = held()
    r.F.switch(t({"hidden_were": False}))
    assert not look(r)
    r, _u = held()
    r.E.ai_halted = LUA.eval("function() return true end")
    assert not look(r, 3)


@test("nobody opens it meanwhile: not for one shut out, not the planner's open_gates; the AI stopping does")
def _():
    r, u = held()
    j = r.F.judge(r.E.GATES.entrances[1])
    assert not j.ok and j.waiting and "werebeast in hiding" in j.error, j.error
    r.E.GATES.open_keep = True
    r.E.open_all()
    assert shut(r.G) and r.E.GATES.closed[1]
    r.G.advance(500)
    assert shut(r.G)
    u.dead = True
    r.G.advance(101)
    assert not shut(r.G), "the reopen timer lets go"
    r, _u = held()
    r.E.open_all()
    assert not shut(r.G)


@test("after a save and a load it is held still, and ends at the same tick")
def _():
    r, u = held(12)
    till = r.G.saved["ai-overseer/gates-were"].till
    u.pos.x = HATCH + 18
    A2, _M = add(r.E, LUA.eval("function(G) return function() return G.t end end")(r.G))
    r.E.lift_restored()
    assert shut(r.G) and look(r, 3)
    assert A2.report().shut == 1 and A2.report().till == till


@test("a gate shut before for something else keeps its own wait after the werebeast is gone")
def _():
    r = rig()
    g = creature(r.G, 5, were=False, hidden=False)
    assert look(r)
    u = creature(r.G, 8, i=2)
    look(r)
    g.dead = u.dead = True
    assert look(r), "half a day of clear looks, as before"
    assert not look(r, 8)


@test("somebody of ours on the drawbridge: it waits for him, and rises once he is off")
def _():
    E, G, W = _c["world"]()
    un, lua = _c["unit"], _c["LUA"]
    W.feat.on = lua.eval("function() return true end")
    lua.execute("local E, F = ... local old = E.reqscript E.reqscript = function(n) if n == 'ai-feat-gates' then return F end return old(n) end",
                E, W.feat)
    A, _M = add(E, lua.eval("function(W) return function() return W.t end end")(W), lua)
    E.GATES.armed, E.GATES.peak = True, 0
    him = un(G, 108, 149, 171)
    beast = un(G, 108 - 8, 149, 171, own=False, danger=True)
    beast.hidden, beast.race, beast.caste = True, 66, 0
    lt = lua.table_from
    beast.enemy = lt({"normal_race": 5, "were_race": 66, "caste_flags": lt({"FLIER": False})})
    assert A.look(E)[0][1].d <= 12
    E.check()
    assert W.n == 0 and E.GATES.closed[1], "wanted shut, but he stands on it"
    _c["go"](W, 50)
    assert W.n == 0
    him.pos.x = 125
    _c["go"](W, 100)
    E.check()
    assert W.n >= 1
    _c["go"](W, 101)
    assert len(W.dead) == 0 and E.G.blds[9].gate_flags.raised


@test("the planner's side: on as shipped, not on trial, and told to the game")
def _():
    import switches_off as so
    from features import f_gates as f
    assert f.CONFIG["gates_hidden_were_on"] is True and "gates_hidden_were_on" not in so.TRIAL
    for cfg, want in (({}, None), ({"gates_hidden_were_on": False}, False), ({"gates_on": False}, False)):
        sec = {"on": True, "pulse_on": True, "split_on": True, "hidden_were_on": True}
        out: list = []
        f.switch_rule({"entrances": {"gates_watch": sec}}, SimpleNamespace(cfg=cfg), out, [])
        assert (out[0].action["hidden_were"] if out else None) is want, cfg


finish()
