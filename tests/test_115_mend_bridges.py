"""(0.115, review of the bridges) A flood's pull waits only for one ON the bridge; a pull's look that fails crashes no pull; a
called-back bridge is pulled again and only a lever of its own is turned; no hauler out of a fight or a cell; a vampire walled
in by 0.114 counts as one; an army is not trimmed on a report that could not see the enemy.

    python tests/test_115_mend_bridges.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

LUADIR = ROOT / "lua"


def rig(name, stop):
    """Another test file's helpers without running its tests."""
    p = ROOT / "tests" / name
    s = p.read_text(encoding="utf-8")
    ns = {"__file__": str(p), "__name__": "rig"}
    exec(compile(s[:s.index(stop)], name, "exec"), ns)
    return ns


C = rig("test_115_crush_bridge.py", '\n@test("the child of game 6')
LUA, world, unit, walk_in, go = (C[k] for k in ("LUA", "world", "unit", "walk_in", "go"))


def one(r):
    return r[0] if isinstance(r, tuple) else r


def builder(E, G, water=None):
    """ai-builder's own pull(), on the lever of the crush rig; water: a floodgate linked to it too, shut or not."""
    src = (LUADIR / "ai-builder-cistern-status.lua").read_text(encoding="utf-8")
    a = src.index("local function shuts_off(") if "local function shuts_off(" in src else src.index("function pull(lever_id, instant)")
    body = src[a:src.index("\n-- Items of a kind the fort has", a)]
    return LUA.eval("""function(E, G, src, water)
        if water ~= nil then
            local lever, bridge = G.blds[137], G.blds[9]
            local gate = {getType = function() return 6 end, gate_flags = {closed = water}}
            local a, b = {}, {}
            lever.linked_mechanisms = {a, b}
            E.dfhack.items.getGeneralRef = function(m) return {getBuilding = function() return m == a and bridge or gate end} end
        end
        local B = setmetatable({reqscript = function(n) if n == 'ai-gates' then return E end error(n) end,
                                lever_pull_pending = function() return false end, lever_in_step = function() end}, {__index = E})
        assert(load(src, 'pull', 't', B))()
        return B.pull end""")(E, G, body, water)


@test("a flood's pull: nobody on his way holds it, up or down; one on the bridge does, and a caravan's on it")
def _():
    for raised in (False, True):
        for water in (None, False):
            E, G, W = world(raised)
            x, path = walk_in(9)
            unit(G, x, 149, 171, path=path)
            pull = builder(E, G, water)
            assert one(pull(137, False)) is False and W.n == 0, "a dwarf's pull waits as before"
            assert one(pull(137, True)) is True and W.n == 1, (raised, water)
            E, G, W = world(raised)
            unit(G, 108, 149, 171)
            assert one(builder(E, G, water)(137, True)) is False and W.n == 0, (raised, water)
        E, G, W = world(raised)
        unit(G, 108, 149, 171, own=False).flags1.merchant = True
        assert one(builder(E, G)(137, True)) is False and W.n == 0


@test("an instant pull that would OPEN the water is no emergency: it waits for whoever comes")
def _():
    E, G, W = world()
    x, path = walk_in(9)
    unit(G, x, 149, 171, path=path)
    assert one(builder(E, G, True)(137, True)) is False and W.n == 0


@test("the look or the note of a pull failing: said, no crash, and a pull made counts as made")
def _():
    E, G, W = world()
    LUA.execute("function __bad(E, k) E[k] = function() error('boom') end end")
    LUA.globals()["__bad"](E, "bridge_pull_hold")
    r = builder(E, G)(137, True)
    assert one(r) is False and "boom" in r[1] and W.n == 0, r
    E, G, W = world()
    LUA.globals()["__bad"](E, "bridge_pull_sent")
    assert one(builder(E, G)(137, True)) is True and W.n == 1


@test("a bridge called back: the watcher's marks go, so it pulls again; a lever that works something else too is left alone")
def _():
    for more in (False, True):
        E, G, W = world()
        W.feat.SWITCH.call_back = True
        if more:
            LUA.execute("function __two(l) l.linked_mechanisms = {{}, {}} end")
            LUA.globals()["__two"](W.lever)
        E.pull_instant(137)
        E.GATES.close_pulled = LUA.table_from({9: 1000})
        E.GATES.repulled = LUA.table_from({9: 1000})
        go(W, 50)
        state = W.lever.state
        unit(G, 108, 149, 171)
        go(W, 6)
        if more:
            assert W.S.DONE.called_back == 0 and W.lever.state == state
        else:
            assert W.S.DONE.called_back == 1 and E.GATES.close_pulled[9] is None and E.GATES.repulled[9] is None


@test("the refuge's bridge is not let down onto a caravan: held, not counted as stuck")
def _():
    src = (LUADIR / "ai-defence-works.lua").read_text(encoding="utf-8")
    body = src[src.index("function GAME.hold(r, close, but)"):]
    body = body[:body.index("\nend\n") + 5]
    hold = LUA.eval("""function(src) local w = {on = false, cross = false, merchant = false}
        local E = setmetatable({GAME = {}, try = function(f, ...) local ok, v = pcall(f, ...) if ok then return v end end,
            G = function() return {bridge_occupied = function() return false end, own_on_bridge = function() return false end,
                                   bridge_watch = function() return w end} end}, {__index = _G})
        assert(load(src, 'hold', 't', E))()
        return function(k) w.merchant, w.cross = k == 'merchant', k == 'cross' return E.GAME.hold({b = {}}, false) end end""")(body)
    assert hold("merchant") is True and hold("cross") is True and hold("") is False


@test("a hauler in a fight, fleeing, down, webbed or in a cell gets no load; an old foe far off keeps nobody back")
def _():
    H = rig("test_115_refloads_hands.py", '\n@test("a load of the refuge')

    def got(lua=""):
        f = H["crew"](folk=1)
        f.fill()
        f.lua.execute("""local W = ... local env, u = W.A, W.folk[1]
            env.df.unit_path_goal = {[5] = 'FleeFromOpponent', [6] = 'None'}
            u.path, u.flags1, u.opponent = {goal = 6}, {on_ground = false}, {unit_id = 500}
            u.counters.webbed, u.counters.stunned = 0, 0
            FOE = {id = 500, foe = true, pos = {x = 200, y = 9, z = 90}}
            env.df.unit = {find = function(id) return id == 500 and FOE or nil end}
            env.dfhack.units.isDanger = function(x) return x.foe == true end
            env.dfhack.units.isInvader = function() return false end
            env.dfhack.units.isDead = function(x) return x.dead == true end
            local was = env.reqscript
            env.reqscript = function(n)
                if n == 'ai-feat-weres' then return {kept_ids = function() return CELL or {} end} end
                if n == 'ai-killers' then return {held_ids = function() return {} end} end
                return was(n) end
            CELL = nil
            """ + lua, f.W)
        return len(H["given"](f))
    assert got() == 1
    near = "FOE.pos = {x = u.pos.x + 2, y = u.pos.y, z = u.pos.z} "
    assert got(near) == 0 and got(near + "FOE.dead = true") == 1
    for bad in ("u.path.goal = 5", "u.flags1.on_ground = true", "u.counters.webbed = 9", "u.counters.stunned = 9", "u.foe = true",
                "CELL = {[u.id] = true}"):
        assert got(bad) == 0, bad


V = rig("test_115_vampwall_cells.py", '\n@test("lua: from the day he is known')


@test("a vampire walled in by 0.114 (on record as if berserk) is one from the first beat: not fed, not let out by force")
def _():
    g, him = V["world"]()
    g.run(68000)
    assert g.held(9)
    g.x("F.load_state().inside['9'].mad = true F.save_state(F.load_state())")
    g.run(68200)
    assert g.state().inside["9"].mad == "vampire" and dict(g.E.L.walled_ids()) == {9: True}, g.log()
    r = g.F.act_open(g.lua.table_from({"force": True}))
    assert r["ok"] is False and g.held(9)
    g, him = V["world"]()                       # (one gone berserk, no vampire: as before)
    g.run(68000)
    g.x("F.load_state().inside['9'].mad = true F.save_state(F.load_state()) G.cit[9].vamp = false G.cit[9].mood = 7")
    g.run(68200)
    assert g.held(9) and g.state().inside["9"].mad is True


@test("moved but not shut in: out again and off the record")
def _():
    g, him = V["world"](cell=False)
    g.run(68000)
    g.x("E.L.in_wall = function() return false end")
    r = g.E.L.wall_in(him)
    assert one(r) is None and "not shut in" in r[1], r
    assert g.state().inside["9"] is None and dict(g.E.L.walled_ids()) == {}


@test("the army is not trimmed on a report whose enemies could not be read, nor by a spoilt record")
def _():
    from types import SimpleNamespace  # noqa: F401
    import planner_squad_trim as T
    from planner import Memory, PLANNER_CONFIG
    from planner_core import abs_tick
    from planner_gear_state import gear_mem
    s = {"date": {"year": 260, "tick": 50000}, "others_on_map": {"threats": []}}
    m, now = Memory(), abs_tick(s)
    gear_mem(m)["stood"] = {"7": [now - 40 * 1200, now - 1200]}
    assert T.stood_long(s, m, PLANNER_CONFIG) is True
    for k in ("others_on_map", "hazards"):
        assert T.stood_long(dict(s, _errors={k: "boom"}), m, PLANNER_CONFIG) is False
    gear_mem(m)["stood"]["8"] = 5
    assert T.stood_long(s, m, PLANNER_CONFIG) is True


@test("a bridge's flags by their own names, everywhere a bridge is pulled or stilled; the path read from its front")
def _():
    for f in ("ai-gates-watch.lua", "ai-span-safe.lua", "ai-util-doors.lua"):
        s = re.sub(r"--[^\n]*", "", (LUADIR / f).read_text(encoding="utf-8"))
        assert "gate_flags" in s and not re.search(r"\bf\.(closed|closing|opening)\b|gate_flags\.(closed|closing|opening)", s), f
    assert "local i, n = 0, #px\n        while i < n and i < BRIDGE_PATH_STEPS do" in (LUADIR / "ai-gates-watch-look.lua").read_text(encoding="utf-8")


if __name__ == "__main__":
    finish()
