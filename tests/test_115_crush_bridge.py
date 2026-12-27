"""(0.115 crush) Nobody of ours on a bridge when it moves: the look at the pull reaches as far as DF's 100 ticks, every
pull goes through it, and a dwarf's waiting pull is looked at until the bridge is under way.

Game 6, 25 Limestone 257: the scene raised the depot's gate again while a child it had shut out was on the way in: nobody
within 3 steps at the pull, the child on the tiles 100 ticks later, dead. Here time passes between the pull and the bridge."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

_src = (ROOT / "tests" / "test_item2_gate_near_bridge.py").read_text(encoding="utf-8")
_ns: dict = {"__file__": str(ROOT / "tests" / "test_item2_gate_near_bridge.py"), "__name__": "rig"}
exec(compile(_src[:_src.index("\ndef close(E)")], "item2rig", "exec"), _ns)
LUA, t, VEC, bridge_rig, unit = (_ns[k] for k in ("LUA", "t", "VEC", "bridge_rig", "unit"))
LUADIR = ROOT / "lua"

WORLD = LUA.eval(r"""function(E, G, safe_src, still_src)
    local W = {t = 1000, timers = {}, dead = {}, notes = {}, jobs = {}, n = 0}
    local b = G.blds[9]
    local pulljob = 77
    E.df.job_type = E.df.job_type or {}; E.df.job_type.PullLever = pulljob
    E.df.building_type = {Bridge = 5}
    E.df.general_ref_type = {BUILDING_HOLDER = 1}
    b.getType = function() return 5 end
    local lever = {id = 137, state = 0, jobs = {}, linked_mechanisms = {{}}}
    W.lever = lever
    G.blds[137] = lever
    E.df.building = E.df.building or {}
    E.df.building.find = function(id) return G.blds[id] end
    E.dfhack.items = {getGeneralRef = function() return {getBuilding = function() return b end} end}
    E.dfhack.job = {removeJob = function(j)
        for i, x in ipairs(lever.jobs) do if x == j then table.remove(lever.jobs, i) return true end end end}
    -- DF: the signal moves the bridge 100 ticks later, and none is taken meanwhile
    function W.signal()
        W.n = W.n + 1
        local f = b.gate_flags
        lever.state = 1 - lever.state
        if f.raising or f.lowering then return end
        if f.raised then f.lowering = true else f.raising = true end
        W.move_at = W.t + 100
    end
    E.dfhack.run_command_silent = function(_, _, _, id, instant)
        if instant then W.signal() else table.insert(lever.jobs, {job_type = pulljob}) end
        return '', CR_OK
    end
    E.dfhack.timeout = function(n, _, f) local k = {at = W.t + n, f = f}; W.timers[k] = true; return k end
    E.dfhack.timeout_active = function(k) return W.timers[k] and 1 or nil end
    E.repath = function() end
    local D = assert(load('local b = ... ' .. (still_src or 'return false') .. '\n', 'still', 't', _G))
    W.still = function(x) return D(x) end
    E.now_tick_abs = function() return W.t end
    E.pull_instant = W.real_instant or E.pull_instant
    local feat = {SWITCH = {}, note = function(k, text) table.insert(W.notes, k .. ': ' .. text) end}
    W.feat = feat
    local S = setmetatable({df = E.df, dfhack = E.dfhack}, {__index = E})
    S.reqscript = function(n)
        if n == 'ai-gates' then return E end
        if n == 'ai-feat-gates' then return feat end
        if n == 'ai-util' then return {abs_tick = function() return W.t end, bridge_still = W.still} end
        error('no ' .. n)
    end
    for _, k in ipairs({'FOLLOW', 'DONE', 'TIMER'}) do rawset(S, k, false) end
    assert(load(safe_src, 'ai-span-safe', 't', S))()
    W.S = S
    local old = E.reqscript
    E.reqscript = function(n) if n == 'ai-span-safe' then return S end return old(n) end
    -- one tick: the units walk their paths, the timers run, the bridge moves
    function W.step(pace)
        W.t = W.t + 1
        for i = 1, #G.units do
            local u = G.units[i]
            local p = u.path.path
            if W.t % (pace or 9) == 0 and #p.x > 0 then
                u.pos.x, u.pos.y, u.pos.z = p.x[0], p.y[0], p.z[0]
                for _, ax in ipairs({'x', 'y', 'z'}) do
                    local v, n = p[ax], #p[ax]
                    local w = setmetatable({}, {__len = function() return n - 1 end})
                    for j = 1, n - 1 do w[j - 1] = v[j] end
                    p[ax] = w
                end
            end
        end
        local due = {}
        for k in pairs(W.timers) do if W.t >= k.at then table.insert(due, k) end end
        for _, k in ipairs(due) do W.timers[k] = nil k.f() end
        local f = b.gate_flags
        if W.move_at and W.t >= W.move_at then
            W.move_at = nil
            if f.raising or f.lowering then
                f.raised = f.raising; f.raising, f.lowering = false, false
                for i = 1, #G.units do
                    local p = G.units[i].pos
                    if p.x == b.x1 and p.y == b.y1 and p.z == b.z then table.insert(W.dead, G.units[i].id) end
                end
            end
        end
    end
    function W.dwarf_pulls() if #lever.jobs > 0 then table.remove(lever.jobs, 1) W.signal() end end
    return W end""")


def world(raised=False):
    E, G = bridge_rig(raised)
    E.bridge_occupied = LUA.eval("""function(G) return function(b) for i = 1, #G.units do local p = G.units[i].pos
        if p.x == b.x1 and p.y == b.y1 and p.z == b.z then return true end end return false end end""")(G)
    # the file's own pull_instant (the item2 rig puts a stand-in there)
    src = (LUADIR / "ai-gates-watch.lua").read_text(encoding="utf-8")
    own = src[src.index("function pull_instant(lever_id)"):]
    own = own[:own.index("\nend\n") + 5]
    LUA.execute("function __in(s, e) return assert(load(s, 'pull', 't', e))() end")
    LUA.globals()["__in"](own, E)
    p = LUADIR / "ai-span-safe.lua"
    safe = p.read_text(encoding="utf-8") if p.exists() else ""
    safe = re.sub(r"^(FOLLOW|DONE|TIMER) = \1 or ", r"\1 = ", safe, flags=re.M)
    doors = (LUADIR / "ai-util-doors.lua").read_text(encoding="utf-8")
    still = re.search(r"function bridge_still\(b\)\n(.*?)\nend\n", doors, re.S)
    W = WORLD(E, G, safe, still.group(1) if still else None)
    return E, G, W


def walk_in(n, start=None):
    """a path of n steps along y149 whose last but one is the bridge's tile (x108)"""
    x0 = 108 - n
    return x0, [(x, 149, 171) for x in range(x0 + 1, 112)]


def go(W, n, pace=9):
    for _ in range(n):
        W.step(pace)


def shut(E):
    E.GATES.pull_now = True
    E.set_entrance(E.GATES.entrances[1], True)
    E.GATES.pull_now = None


@test("the child of game 6: ten tiles off on the way in, the gate raised at once: it waits, then shuts behind them")
def _():
    E, G, W = world()
    x, path = walk_in(11)
    unit(G, x, 149, 171, path=path)
    for _i in range(6):
        shut(E)
        go(W, 75)
    assert list(W.dead.values()) == [], "crushed"
    assert G.blds[9].gate_flags.raised, "and it does shut"


@test("any pace from 5 to 12 ticks a tile, from any distance: nobody on it when it moves, up or down")
def _():
    bad = []
    for raised in (False, True):
        for pace in (5, 7, 9, 12):
            for far in range(1, 26):
                E, G, W = world(raised)
                x, path = walk_in(far)
                unit(G, x, 149, 171, path=path)
                for _i in range(5):
                    if bool(G.blds[9].gate_flags.raised) == raised:
                        E.pull_instant(137)
                    go(W, 100, pace)
                if list(W.dead.values()) or bool(G.blds[9].gate_flags.raised) == raised:
                    bad.append((raised, pace, far, list(W.dead.values())))
    assert not bad, bad


@test("a dwarf's own pull: nobody near when it was asked for, somebody on the way when he gets to the lever: taken off")
def _():
    E, G, W = world()
    E.set_entrance(E.GATES.entrances[1], True)
    assert len(W.lever.jobs) == 1
    go(W, 300)
    x, path = walk_in(8)
    unit(G, x, 149, 171, path=path)
    go(W, 6)
    W.dwarf_pulls()
    go(W, 150)
    assert list(W.dead.values()) == [] and len(W.lever.jobs) == 0
    assert W.S.DONE.taken_off == 1


@test("an enemy within 12 tiles: the gate goes up though one of ours is on the way; on it now: it waits")
def _():
    E, G, W = world()
    x, path = walk_in(9)
    unit(G, x, 149, 171, path=path)
    unit(G, 100, 145, 171, own=False, danger=True)
    shut(E)
    assert W.n == 1
    E, G, W = world()
    unit(G, 108, 149, 171)
    unit(G, 100, 145, 171, own=False, danger=True)
    shut(E)
    assert W.n == 0
    # an animal of ours on it: no reason to leave the gate open before an enemy, reason enough without one
    for foe, n in ((True, 1), (False, 0)):
        E, G, W = world()
        E.dfhack.units.isAnimal = LUA.eval("function(u) return u.beast == true end")
        unit(G, 108, 149, 171).beast = True
        if foe:
            unit(G, 100, 145, 171, own=False, danger=True)
        shut(E)
        assert W.n == n, (foe, W.n)


@test("a merchant on the way over it holds it, not with an enemy coming; one of ours beside it holds no bare pull")
def _():
    for foe, n in ((False, 0), (True, 1)):
        E, G, W = world()
        x, path = walk_in(9)
        u = unit(G, x, 149, 171, own=False, path=path)
        u.flags1.merchant = True
        if foe:
            unit(G, 100, 145, 171, own=False, danger=True)
        E.pull_instant(137)
        assert W.n == n, (foe, W.n)
    E, G, W = world()               # (a refuge's own people stand beside its bridge for good)
    unit(G, 107, 149, 171)
    assert E.pull_instant(137) is True and W.n == 1


@test("no pull while the bridge moves: DF takes no signal then, and the lever would be out of step")
def _():
    E, G, W = world()
    assert E.pull_instant(137) is True
    go(W, 40)
    r = E.pull_instant(137)
    assert (r[0] if isinstance(r, tuple) else r) is False and W.n == 1
    go(W, 70)
    assert G.blds[9].gate_flags.raised and W.lever.state == 1


@test("what stood on it when it moved is written down with the ticks; called back only by its switch")
def _():
    E, G, W = world()
    E.pull_instant(137)
    go(W, 50)
    unit(G, 108, 149, 171)          # out of nowhere: a path that was not there at the pull
    go(W, 70)
    notes = " | ".join(W.notes.values())
    assert re.search(r"was raised 10[0-5] ticks", notes) and "with" in notes, notes
    assert W.S.DONE.over == 1
    E, G, W = world()
    W.feat.SWITCH.call_back = True
    E.pull_instant(137)
    go(W, 50)
    unit(G, 108, 149, 171)
    go(W, 70)
    assert list(W.dead.values()) == [] and W.S.DONE.called_back == 1


@test("every place that runs DFHack's lever asks the one look first")
def _():
    seen = []
    for p in sorted(LUADIR.glob("*.lua")):
        s = p.read_text(encoding="utf-8")
        for m in re.finditer(r"""['"]lever['"],\s*['"]pull['"]""", s):
            seen.append(p.name)
            before = s[max(0, m.start() - 1500):m.start()]
            assert "bridge_pull_hold(" in before, f"{p.name}: a pull that doesn't ask"
        # (0.118) ... and the bench's hatch scene, on the cover it built itself: a hatch, a grate or bars, never a bridge
        assert p.name in ("ai-span-safe.lua", "ai-scenario-hatch.lua") or "setTriggerState(" not in s, p.name
        assert p.name == "ai-util-doors.lua" or not re.search(r"gate_flags\.(raised|raising|lowering)\s*=[^=]", s), p.name
    assert sorted(set(seen)) == ["ai-builder-cistern-status.lua", "ai-gates-watch.lua", "ai-military-duty.lua", "ai-stuck.lua"], seen


if __name__ == "__main__":
    finish()
