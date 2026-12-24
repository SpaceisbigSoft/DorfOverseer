"""(23 Dec plan, gates) A gate opened for citizens shut out: judged by the
danger's distance and way here, opened briefly, looked after until its two
sides join, and the entrance named by its spot (lua/ai-feat-gates.lua,
brain/planner_gates_open.py, brain/features/f_gates.py).

Real cases: B, 22 Slate - 1 Felsite y253 (Uzol on the hatch, a titan far off,
open_entrance refused six times: fixtures/f106/gates_b_uzol.json) and C, 9
Timber - 20 Moonstone y252 (hatch 36 open but split: gates_c_split.json). The
walk map below is a MODEL of the fault (DF joins the sides only once it has
had time with the hatch shut); how DF really does it is for the game to show.

    python tests/test_106_gates.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import planner_gates  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

_ns: dict = {"module_src": module_src, "sys": sys}
_src = (ROOT / "tests" / "test_r32_gatesplit.py").read_text(encoding="utf-8")
exec(compile(_src[_src.index("try:\n    from lupa"):_src.index("\ndef lst")], "r32rig", "exec"), _ns)
LUA, t = _ns["LUA"], _ns["LUA"].table_from
FIX = ROOT / "tests" / "fixtures" / "f106"
fixture = lambda n: json.loads((FIX / n).read_text(encoding="utf-8"))  # noqa: E731

# the r32 rig, with time that runs: dfhack.timeout queued, the walk map redone
# when a tick passes, the feature module beside ai-gates
TIME = r"""
local E, src = ...
local G = E.G
G.t, G.q, G.seq = 5000, {}, 0
E.dfhack.timeout = function(n, unit, fn)
    G.seq = G.seq + 1
    G.q[G.seq] = {at = G.t + n, fn = fn}
    return G.seq
end
E.dfhack.timeout_active = function(id, ...)
    if select('#', ...) > 0 then G.q[id] = nil end
    return G.q[id] and G.q[id].fn or nil end
E.dfhack.units.isGreatDanger = function(u) return u.great == true end
E.dfhack.units.isInvader = function(u) return u.invader == true end
E.dfhack.units.isAnimal = function() return false end
E.dfhack.units.isUndead = function() return false end
E.dfhack.units.isNightCreature = function() return false end
E.df.unit = {find = function(id)
    for _, l in ipairs({G.units, G.citizens}) do for _, u in ipairs(l) do if u.id == id then return u end end end
end}
E.df.global.plotinfo = {civ_id = 7}
-- one tick at a time: DF's part first (the model), then the timers due
G.fault = 'spaced'          -- 'spaced': joined once DF has seen the hatch shut; 'never'; 'none': joined at once
G.seen_shut = false
G.join = function(yes)
    local out = G.groups['108,149,171']
    local want = yes and 1702 or 5151
    if out ~= want then
        for k, g in pairs(G.groups) do if g == out and out ~= 0 and k ~= '108,149,170' and k ~= '100,100,170' then G.groups[k] = want end end
    end
end
G.advance = function(n)
    for _ = 1, n do
        G.t = G.t + 1
        E.df.global.cur_year_tick = G.t
        local h = G.blds[7]
        if h then
            if h.door_flags.closed then
                G.seen_shut = true
                G.join(false)
            elseif E.df.global.world.reindex_pathfinding or G.fault == 'none' then
                if G.fault == 'none' or (G.fault == 'spaced' and G.seen_shut) then G.join(true) end
                G.seen_shut = false
            end
        end
        E.df.global.world.reindex_pathfinding = false
        if G.on_tick then G.on_tick(G.t) end
        local due = {}
        for id, q in pairs(G.q) do if q.at <= G.t then table.insert(due, id) end end
        table.sort(due)
        for _, id in ipairs(due) do local q = G.q[id]; G.q[id] = nil; q.fn() end
    end
end
local env = setmetatable({}, {__index = E})
env.reqscript = function(n)
    if n == 'ai-gates' then return E end
    return E.reqscript(n)
end
env.SWITCH, env.ST = nil, nil
env.FEATURE = nil
assert(load(src, 'ai-feat-gates', 't', env))()
local old = E.reqscript
E.reqscript = function(n) if n == 'ai-feat-gates' then return env end return old(n) end
return env
"""


def rig(feature=True, closed=True):
    """E, G (the game), F (ai-feat-gates; None: the old code). Citizen 1 stands
    on the hatch as Uzol did, the watcher armed and holding the entrance."""
    E, G = _ns["rig"](closed=closed)
    F = LUA.execute(TIME, E, (ROOT / "lua" / "ai-feat-gates.lua").read_text(encoding="utf-8"))
    G.citizens[1].pos = t({"x": 108, "y": 149, "z": 171})
    G.citizens[2], G.citizens[3] = G.citizens[3], None           # (Home, id 3)
    E.GATES.closed[1] = closed or None
    if not feature:
        F.SWITCH.on = False
    return E, G, F


def beast(G, x, y=149, z=171, great=True, flier=False, i=1, group=5151, **kw):
    G.units[i] = t({"id": 900 + i, "danger": True, "great": great, "civ_id": -1,
                    "flags1": t({"caged": False, "chained": False}), "flags2": t({}),
                    "enemy": t({"caste_flags": t({"FLIER": flier})}), "pos": t({"x": x, "y": y, "z": z}), **kw})
    G.groups[f"{x},{y},{z}"] = group


def shut(G):
    return bool(G.blds[7].door_flags.closed)


# --- 1. the danger's distance ---------------------------------------------------------

@test("B, 22 Slate: a titan 200 tiles off; the old code refuses, now the gate opens for the citizen on it, then shuts")
def _():
    rows = fixture("gates_b_uzol.json")
    assert len(rows) == 6 and {r["result"]["error"] for r in rows} == {"a great danger is in sight"}
    E, G, F = rig(feature=False)
    beast(G, 308)
    r = E.open_entrance(1)
    assert not r.ok and r.error == "a great danger is in sight" and shut(G)      # the bug
    E, G, F = rig()
    G.fault = "none"
    beast(G, 308)
    r = E.open_entrance(1)
    assert r.ok and r.brief and not shut(G), dict(r)
    G.advance(12)
    G.citizens[1].pos = t({"x": 100, "y": 100, "z": 170})                        # he walks in
    G.advance(40)
    assert shut(G) and E.GATES.closed[1] and F.ST.pulse is None
    row = F.ST.log[len(list(F.ST.log.values()))]
    assert row.kind == "pulse" and row.came_in == 1 and row.still_out == 0, dict(row)
    assert next(iter(F.ST.wait.keys()), None) is None


@test("the distances: 200 opens; 40 and 10 refuse; with no way here 40 opens; a flier needs 150")
def _():
    def ask(x, **kw):
        E, G, F = rig()
        beast(G, 108 + x, **kw)
        r = E.open_entrance(1, True)
        return bool(r.ok), r.error
    assert ask(200) == (True, None)
    for d in (40, 10):
        ok, err = ask(d)
        assert not ok and f"{d} tiles from this entrance" in err, (d, err)
    assert ask(110)[0] and not ask(110, flier=True)[0] and ask(160, flier=True)[0]
    assert ask(40, group=77)[0] and not ask(20, group=77)[0]
    # ten levels down the slope is near, though ai-gates distance_to says nowhere
    E, G, F = rig()
    beast(G, 118, z=161)
    assert E.distance_to(E.GATES.entrances[1], G.units[1].pos) == float("inf")
    assert not E.open_entrance(1, True).ok
    # one seen to run (3 ticks a tile) must be farther than one not seen moving
    assert F.great_needs(True, False, 3) == 200 and F.great_needs(True, False, None) == 100
    assert F.great_needs(True, False, 10) == 60 and F.great_needs(True, True, 10) == 90


@test("nobody at the gate: not opened; the waiter opens it within ticks of a citizen coming to it")
def _():
    E, G, F = rig()
    G.fault = "none"
    beast(G, 308)
    G.citizens[1].pos = t({"x": 150, "y": 149, "z": 171})
    r = E.open_entrance(1)
    assert not r.ok and r.waiting and r.nobody_at_gate and shut(G), dict(r)
    G.advance(200)
    assert shut(G)
    G.citizens[1].pos = t({"x": 112, "y": 149, "z": 171})
    G.advance(60)
    assert not shut(G) and F.ST.pulse is not None


@test("opened, and the beast comes: shut at once with the citizen still out, said, and tried again later")
def _():
    E, G, F = rig()
    beast(G, 308)
    assert E.open_entrance(1).ok
    beast(G, 160)
    G.advance(15)
    assert shut(G) and E.GATES.closed[1]
    row = F.ST.log[len(list(F.ST.log.values()))]
    assert row.came_in == 0 and row.still_out == 1 and "still outside" in row.text, dict(row)
    G.advance(400)
    assert shut(G)                                    # 52 tiles: the waiter doesn't open it
    # nobody moves and the beast stays away: shut again when the time is up
    E, G, F = rig()
    beast(G, 308)
    assert E.open_entrance(1).ok
    G.advance(700)
    assert F.ST.n["pulses"] >= 1 and F.ST.n["nobody_came"] >= 1


# --- 3. unread is not safe -----------------------------------------------------------

@test("dangers or a distance unread: refused, read again by itself, opened when it can be; after the limit another read")
def _():
    E, G, F = rig(feature=False)
    broken = LUA.eval("function() error('unreadable') end")
    good = E.visible_dangers
    E.visible_dangers = broken
    assert E.open_entrance(1).ok                       # the bug: a failed read opened the gate
    E, G, F = rig()
    good = E.visible_dangers
    E.visible_dangers = broken
    r = E.open_entrance(1)
    assert not r.ok and r.waiting and r.unknown and shut(G), dict(r)
    G.advance(100)
    assert shut(G)
    E.visible_dangers = good
    G.advance(60)
    assert not shut(G)
    # the distance
    E, G, F = rig()
    beast(G, 140, great=False)
    E.distance_to = broken
    r = E.open_entrance(1)
    assert not r.ok and r.unknown and shut(G), dict(r)
    # one creature that can't be read is not nobody
    E, G, F = rig()
    G.units[1] = t({"id": 5, "pos": t({"x": 110, "y": 149, "z": 171})})
    r = E.open_entrance(1)
    assert not r.ok and r.unknown, dict(r)
    # unread for good: after UNREAD_LIMIT the plain read; a strange creature near keeps it shut, none opens it briefly
    for x, opens in ((150, False), (400, True)):
        E, G, F = rig()
        beast(G, x)
        E.visible_dangers = broken
        assert not E.open_entrance(1).ok
        G.advance(500)
        assert shut(G)
        state = []
        G.on_tick = lambda _t: state.append(shut(G))
        G.advance(400)
        assert (False in state) == opens, (x, opens)


@test("a gate that is gone: not ok, the entrances mapped again")
def _():
    E, G, F = rig()
    G.blds[7] = None
    r = E.open_entrance(1)
    assert r.ok is False and r.gone == 7 and E.GATES.rescan is True, dict(r)
    E, G, F = rig(feature=False)
    G.blds[7] = None
    assert E.open_entrance(1).ok                       # the bug


# --- 2. the split hatch ---------------------------------------------------------------

@test("C's hatch: open but split; asking DF alone doesn't join it; shut and opened with time between does, and it is told")
def _():
    pc = fixture("gates_c_split.json")["winter_entrance"]["split"][0]
    assert pc["flags"]["closed"] is False and pc["outside_group"] != pc["inside_group"]
    E, G, F = rig(feature=False)
    assert E.open_entrance(1).ok
    G.seen_shut = False                                # (DF didn't notice it shut)
    G.advance(800)
    assert E.sides_split("hatch", 108, 149, 171) is True          # the bug: left so
    E, G, F = rig()
    assert E.open_entrance(1).ok and not shut(G)
    G.seen_shut = False
    G.advance(400)
    assert not shut(G) and E.sides_split("hatch", 108, 149, 171) is False
    assert F.ST.n["cured"] == 1 and next(iter(F.ST.split.keys()), None) is None
    n = len(list(G.pulled.values()))
    G.advance(500)
    assert len(list(G.pulled.values())) == n           # left alone once joined


@test("a split nothing cures: given up after some pulls, left open, told in the report; not pulled again that day")
def _():
    E, G, F = rig()
    G.fault = "never"
    assert E.open_entrance(1).ok
    G.advance(1500)
    assert not shut(G) and F.ST.cure[7].how == "gave_up" and F.ST.cure[7].cycles == F.SPLIT_CYCLES
    n = len(list(G.pulled.values()))
    rep = E.summary()
    assert rep.entrances[1].split[1].cure.how == "gave_up" and rep.gates_watch.stuck[1].id == 7
    G.advance(600)
    assert len(list(G.pulled.values())) == n
    # no lever pulled to free it with an enemy near
    E, G, F = rig()
    G.fault = "never"
    assert E.open_entrance(1).ok
    n = len(list(G.pulled.values()))
    beast(G, 122, great=False)
    G.advance(600)
    assert len(list(G.pulled.values())) == n and not shut(G) and F.ST.split[7] is not None


@test("a hatch that reads shut again a while after it was opened (C, 14 Moonstone) is pulled open")
def _():
    E, G, F = rig()
    assert E.open_entrance(1).ok
    G.blds[7].door_flags.closed = True
    G.advance(60)
    assert not shut(G) and not E.GATES.closed[1]


@test("shut on purpose meanwhile: the split watch lets go")
def _():
    E, G, F = rig()
    G.fault = "never"
    assert E.open_entrance(1).ok
    E.set_entrance(E.GATES.entrances[1], True)
    G.advance(300)
    assert shut(G) and F.ST.split[7] is None


# --- 4. the spot ------------------------------------------------------------------------

@test("the spot names the entrance: renumbered, its first tile shifted, and gone")
def _():
    E, G, F = rig()
    acts = lambda spot, i=9: t({"type": "open_entrance", "id": i, "entrance_spot": spot})  # noqa: E731
    a = acts("108,149,170")
    assert E.pin_entrance(a) is None and a.id == 1
    E.GATES.entrances[1].inside_list = t([_ns["K"](108, 149, 170), _ns["K"](110, 149, 170)])
    for spot in ("108,149,171", "110,149,170"):        # another tile of it; what was the opening's first tile
        a = acts(spot)
        assert E.pin_entrance(a) is None and a.id == 1, spot
    # a neighbour two tiles off is not the one that is gone
    assert E.pin_entrance(acts("112,149,170", 1)).moved
    r = E.pin_entrance(acts("30,30,170", 1))
    assert r.ok is False and r.moved and r.error.startswith("entrance moved") and r.stale[1] == "entrances"
    assert not E.GATES.rescan                          # the report is read again, no scan: it could move the spot again
    r = E.open_entrance(1, False, False, "30,30,170")
    assert r.moved and shut(G)
    assert E.open_entrance(9, True, False, "108,149,170").ok
    a = t({"type": "place_traps", "entrance_id": 4, "entrance_spot": "108,149,170"})
    assert E.pin_entrance(a) is None and a.entrance_id == 1
    # a lever's link job needs no entrance
    a = t({"type": "free_gate_jobs", "entrance_id": 1, "link_lever": 137, "entrance_spot": "30,30,170"})
    assert E.pin_entrance(a) is None
    F.SWITCH.on = False
    a = t({"type": "place_traps", "entrance_id": 4, "entrance_spot": "30,30,170"})
    assert E.pin_entrance(a) is None and a.entrance_id == 4        # as before


# --- the review's cases (Codex, 23 Dec) ----------------------------------------------------

def second_gate(E, G):
    """Entrance 2: a plain door 60 tiles off, shut by the watcher, a citizen at it."""
    G.blds[8] = t({"id": 8, "x1": 168, "y1": 149, "x2": 168, "y2": 149, "z": 171, "jobs": t({}),
                   "door_flags": t({"closed": True, "forbidden": True})})
    K = _ns["K"]
    E.GATES.entrances[2] = t({"id": 2, "kind": "surface", "x": 168, "y": 149, "z": 171,
                              "inside_list": t([K(167, 149, 171)]), "outs": t({K(169, 149, 171): True}),
                              "equipment": t([t({"id": 8, "kind": "door", "x1": 168, "y1": 149, "x2": 168, "y2": 149,
                                                 "z": 171})]), "door_spots": t({})})
    E.GATES.closed[2] = True
    G.citizens[3] = t({"id": 4, "name": "Other", "pos": t({"x": 169, "y": 149, "z": 171})})


@test("two gates asked for in one cycle: one brief opening at a time, each shut again")
def _():
    E, G, F = rig()
    second_gate(E, G)
    beast(G, 368)
    assert E.open_entrance(1).ok
    r = E.open_entrance(2)
    assert not r.ok and r.waiting and r.busy and G.blds[8].door_flags.forbidden, dict(r)
    seen = []
    G.on_tick = lambda _t: seen.append((shut(G), bool(G.blds[8].door_flags.forbidden)))
    G.advance(1500)
    assert (True, False) in seen and (False, False) not in seen          # the second had its turn, never both open
    beast(G, 200)
    G.advance(40)
    assert shut(G) and G.blds[8].door_flags.forbidden and E.GATES.closed[1] and E.GATES.closed[2]


@test("a beast comes while the split watch holds the pulsed hatch shut: it stays shut and booked")
def _():
    E, G, F = rig()
    G.fault = "never"
    beast(G, 308)
    assert E.open_entrance(1).ok
    for _i in range(400):
        G.advance(1)
        if F.ST.split[7] is not None and F.ST.split[7].phase == "shut":
            break
    assert shut(G) and F.ST.split[7].phase == "shut" and not E.GATES.closed[1]
    beast(G, 160)                                       # 52 tiles: nearer than it may be, farther than HOT_NEAR
    seen = []
    G.on_tick = lambda _t: seen.append(shut(G))
    G.advance(600)
    assert all(seen) and E.GATES.closed[1] and E.GATES.mine[7] and F.ST.pulse is None


@test("saved and loaded while the gate is open briefly: shut and booked after the load; not kept in the save: not opened")
def _():
    E, G, F = rig()
    beast(G, 308)
    assert E.open_entrance(1).ok and not shut(G)
    F.FEATURE.on_unload()                               # the map unloads: Lua's own memory and timers are gone
    assert F.ST.pulse is None
    G.advance(300)
    assert not shut(G) and not E.GATES.closed[1]         # (nobody shuts it by itself)
    F.FEATURE.on_load()
    G.advance(30)
    assert shut(G) and E.GATES.closed[1] and F.ST.pulse is None
    G.advance(30)
    F.FEATURE.on_unload()
    F.FEATURE.on_load()
    assert F.ST.pulse is None                            # the promise is kept, nothing left of it
    # with no map of the entrances yet: at the first report that has one
    E, G, F = rig()
    beast(G, 308)
    assert E.open_entrance(1).ok
    F.FEATURE.on_unload()
    E.GATES.scanned = False
    E.scan = LUA.eval("function() error('no map') end")
    F.FEATURE.on_load()
    assert F.ST.pulse is None and not shut(G)
    E.GATES.scanned = True
    E.summary()
    G.advance(30)
    assert shut(G) and E.GATES.closed[1]
    E, G, F = rig()
    beast(G, 308)
    E.dfhack.persistent.saveSiteData = LUA.eval("function() error('no') end")
    r = E.open_entrance(1)
    assert not r.ok and r.waiting and shut(G), dict(r)


@test("the AI stopping with a creature it can't read: unknown danger, mapped or not (nothing opened)")
def _():
    way = LUA.execute("""local E, src = ...
        local env = setmetatable({}, {__index = E}); assert(load(src, 'ai-way-out', 't', env))(); return env""",
                      E0 := rig()[0], module_src("ai-way-out.lua"))
    for on in (True, False):
        E, G, F = rig()
        F.SWITCH.on = on
        G.units[1] = t({"id": 5, "pos": t({"x": 110, "y": 149, "z": 171})})
        assert bool(way.cause(E).unknown) == on and bool(E.saved_gates_danger().unknown) == on
        # and the plain read: a creature with no place could be the beast
        G.units[1] = t({"id": 5, "civ_id": -1})
        assert F.raw_nearest(E, E.GATES.entrances[1]) is None
        G.units[1] = t({"id": 5, "civ_id": 7})
        assert F.raw_nearest(E, E.GATES.entrances[1]) == float("inf")
    assert E0 is not None
    # a way out asked by an old number and the right spot: the nested opening is that entrance's
    E, G, F = rig()
    E.reqscript = LUA.eval("function(old, E) return function(n) if n == 'ai-gates' then return E end return old(n) end end")(E.reqscript, E)
    way = LUA.execute("""local E, src = ...
        local env = setmetatable({}, {__index = E}); assert(load(src, 'ai-way-out', 't', env))(); return env""",
                      E, (ROOT / "lua" / "ai-way-out.lua").read_text(encoding="utf-8"))
    r = way.open_way(9, t({"spot": "108,149,170"}))
    assert r.ok and r.entrance == 1 and r.via_watcher and not shut(G), dict(r)


@test("the player's own: a split piece not on the AI's lever is only looked at; switched off, the split watch ends")
def _():
    E, G = _ns["rig"](player=True)
    F = LUA.execute(TIME, E, (ROOT / "lua" / "ai-feat-gates.lua").read_text(encoding="utf-8"))
    G.fault = "never"
    E.summary()
    G.advance(400)
    assert not list(G.pulled.values()) and F.ST.cure[7].how == "left_split"
    E.summary()
    G.blds[7].door_flags.closed = True
    G.advance(400)
    assert not list(G.pulled.values()) and shut(G)
    E, G, F = rig()
    G.fault = "never"
    assert E.open_entrance(1).ok
    n = len(list(G.pulled.values()))
    F.switch(t({"split": False}))
    G.advance(400)
    assert len(list(G.pulled.values())) == n and F.ST.split[7] is None


# --- the cross review's cases (interplay) -------------------------------------------------

@test("a gate open briefly is not taken down (nor pulled) by the unstick step; once shut again the step is judged as ever")
def _():
    E, G, F = rig()
    G.fault = "never"
    beast(G, 308)
    assert E.open_entrance(1).ok
    for step in (1, 2, 3):
        r = E.unstick_gate(7, step, False, False, True)
        assert not r.ok and r.waiting and r.pulse and not list(G.removed.values()), (step, dict(r))
    G.advance(15)
    assert F.ST.pulse is not None and not shut(G)
    beast(G, 160)
    G.advance(30)
    assert shut(G) and not E.unstick_gate(7, 3, False, False, True).pulse


@test("the gates opened on purpose (all clear, the AI stopping) during a brief opening: not shut again after it, nor after a load")
def _():
    E, G, F = rig()
    G.fault = "none"
    beast(G, 308)
    assert E.open_entrance(1).ok
    G.units[1] = None                                   # the beast dies
    E.open_all()
    G.citizens[1].pos = t({"x": 100, "y": 100, "z": 170})
    G.advance(700)
    assert not shut(G) and not E.GATES.closed[1]
    F.FEATURE.on_unload()
    F.FEATURE.on_load()
    G.advance(50)
    assert not shut(G)


@test("no timer to shut it again: not opened; the gates module away for a look: the brief opening is still ended")
def _():
    E, G, F = rig()
    beast(G, 308)
    real = E.dfhack.timeout
    E.dfhack.timeout = LUA.eval("function() return nil end")
    r = E.open_entrance(1)
    assert not r.ok and r.waiting and shut(G) and F.ST.pulse is None, dict(r)
    E.dfhack.timeout = real
    G.advance(5)
    F.FEATURE.on_load()
    assert F.ST.pulse is None                            # nothing left in the save either
    assert E.open_entrance(1).ok
    rs = F.reqscript
    F.reqscript = LUA.eval("function(rs) return function(n) if n == 'ai-gates' then error('reloading') end return rs(n) end end")(rs)
    G.advance(30)
    assert F.ST.pulse is not None
    F.reqscript = rs
    beast(G, 160)
    G.advance(30)
    assert shut(G) and E.GATES.closed[1]
    # its look lost: taken up again at the next report
    E, G, F = rig()
    beast(G, 308)
    assert E.open_entrance(1).ok
    G.q = t({})
    beast(G, 160)
    G.advance(50)
    assert not shut(G)
    E.summary()
    G.advance(30)
    assert shut(G) and E.GATES.closed[1]


@test("a hatch shut to free it, and the file reloaded or the fort loaded in that moment: opened again; a danger near: booked")
def _():
    for near in (False, True):
        E, G, F = rig()
        G.fault = "never"
        assert E.open_entrance(1).ok
        for _i in range(400):
            G.advance(1)
            if F.ST.split[7] is not None and F.ST.split[7].phase == "shut":
                break
        assert shut(G)
        F.FEATURE.on_unload()
        E.GATES.entrances[1].kind = "cavern"             # (a surface one is opened by open_lever_hatches too)
        G.advance(100)
        assert shut(G) and not E.GATES.closed[1]
        if near:
            beast(G, 120, great=False)
        F.FEATURE.on_load()
        G.advance(30)
        assert shut(G) == near and bool(E.GATES.closed[1]) == near, near
        F.FEATURE.on_unload()
        n = len(list(G.pulled.values()))
        F.FEATURE.on_load()
        assert F.ST.split[7] is None and len(list(G.pulled.values())) == n      # done: nothing left to do
    # what can't be kept in the save isn't shut
    E, G, F = rig()
    G.fault = "never"
    assert E.open_entrance(1).ok
    n = len(list(G.pulled.values()))
    E.dfhack.persistent.saveSiteData = LUA.eval("function() error('no') end")
    G.advance(500)
    assert len(list(G.pulled.values())) == n and not shut(G)


# --- 5. up a tree -----------------------------------------------------------------------

def avuz(perch=True):
    r = dict(fixture("gates_c_split.json")["spring_stranded"][0], danger_near=178)
    if perch:
        r["perch"] = {"kind": "tree", "tile": "BRANCH TREE", "up": 2}
    return {"date": {"year": 254, "tick": 100000}, "map": {"elevation_offset": -129},
            "others_on_map": {"threats_that_can_reach_dwarves": 0, "threats": []},
            "entrances": {"scanned": True, "scanned_tick": 1, "entrances": [], "stranded": [r],
                          "gates_watch": {"on": True, "pulse_on": True, "split_on": True}}}


@test("lua: a citizen up a tree is reported as such, and the tree marked; one on no walkable ground is reported at all")
def _():
    E, G, F = rig()
    E.GATES.closed[1] = None
    G.blds[7].door_flags.closed = False
    G.citizens[1].pos = t({"x": 60, "y": 60, "z": 172})
    G.shapes["60,60,172"] = "BRANCH"
    G.groups["60,60,172"] = 0
    G.shapes["60,60,171"] = "EMPTY"
    G.shapes["60,60,170"] = "FLOOR"
    E.stranded_citizens()
    G.advance(250)
    r = E.stranded_citizens()
    assert r.total == 1 and r.list[1].cause == "no_path" and r.list[1].perch.kind == "tree" and r.list[1].perch.up == 2, r.total
    marked = []
    E.dfhack.maps.getPlantAtTile = lambda x, y, z: t({"pos": t({"x": 61, "y": 60, "z": 170})})
    E.dfhack.designations = t({"markPlant": lambda p: marked.append(p.pos.x) or True, "isPlantMarked": lambda p: False,
                               "canMarkPlant": lambda p: True})
    E.dfhack.units.isCitizen = lambda u, *a: u is not None and u.id < 10
    assert F.fell_tree(t({"unit_id": 1, "dry_run": True})).ok and not marked
    G.groups["60,60,172"] = 1702                       # a way down since the report: no felling
    assert F.fell_tree(t({"unit_id": 1})).waiting and not marked
    G.groups["60,60,172"] = 0
    G.advance(250)                                     # (0.109.1) off the ground again: counted anew
    E.stranded_citizens()
    G.advance(250)
    r = F.fell_tree(t({"unit_id": 1}))
    assert r.ok and marked == [61] and r.tree.x == 61, dict(r)
    assert F.fell_tree(t({"unit_id": 3})).not_in_tree
    beast(G, 80, y=60, great=False)
    assert F.fell_tree(t({"unit_id": 1})).waiting


@test("brain: C's gem cutter: seven stairs refused before; up a tree no stair is asked, the tree is felled")
def _():
    from features import f_gates
    cfg = dict(PLANNER_CONFIG, **f_gates.CONFIG)

    def run(s, cfg):
        props, notes, m = [], [], Memory()
        planner_gates._stranded_rule(s, cfg, props, notes, m, False)
        ctx = SimpleNamespace(memory=m, cfg=cfg, now=planner_gates.abs_tick(s))
        f_gates.tree_rule(s, ctx, props, notes)
        return [p.action["type"] for p in props], notes, ctx
    assert run(avuz(False), cfg)[0] == ["dig_way_in"]
    assert run(avuz(), dict(cfg, gates_on=False, gates_tree_on=False))[0] == ["dig_way_in"]
    got, notes, ctx = run(avuz(), cfg)
    assert got == ["gates_fell_tree"] and any("up a tree" in n for n in notes), (got, notes)
    # asked: not again for days; three times: the player is told
    s, act = avuz(), {"type": "gates_fell_tree", "unit_id": 17472}
    f_gates.record(act, {"ok": True}, ctx.memory, ctx.now)
    props: list = []
    f_gates.tree_rule(s, ctx, props, [])
    assert not props
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
    ctx.memory.ext = {}
    s["entrances"]["stranded"][0]["danger_near"] = 25
    f_gates.tree_rule(s, ctx, props, notes)
    assert not props
    # (0.109.1) one that can walk in, 178 tiles off: felled all the same
    s["entrances"]["stranded"][0]["danger_near"] = 178
    f_gates.tree_rule(s, ctx, props, notes)
    assert [p.action["type"] for p in props] == ["gates_fell_tree"]


# --- the brain's side --------------------------------------------------------------------

@test("brain: a split the game gave up on goes to step 3 at once; the switches; the journal; the spot on a mission's way")
def _():
    from features import f_gates
    from planner_core import Proposal
    f = fixture("gates_c_split.json")
    s = avuz(False)
    e = dict(f["winter_entrance"])
    s["entrances"].update(entrances=[e], stranded=[dict(f["winter_stranded"][0], danger_near=90)])

    def step(cfg):
        props, notes = [], []
        planner_gates._gate_stuck_rule(s, Memory(), cfg, props, notes, 0)
        return [p.action.get("step") for p in props]
    assert step(PLANNER_CONFIG) == [1]
    e["split"] = [dict(e["split"][0], cure={"how": "gave_up", "cycles": 4})]
    assert step(PLANNER_CONFIG) == [3] and step(dict(PLANNER_CONFIG, gates_on=False)) == [1]
    ctx = SimpleNamespace(memory=Memory(), cfg=dict(f_gates.CONFIG, gates_pulse_on=False), now=1)
    props: list = []
    f_gates.switch_rule(s, ctx, props, [])
    assert [p.action for p in props] == [{"type": "gates_switch", "on": True, "pulse": False, "split": True}]
    s["entrances"]["gates_watch"].update(log=[{"seq": 1, "tick": 5, "kind": "pulse", "text": "x", "came_in": 1}],
                                         stuck=[{"id": 36, "how": "gave_up", "x": 108, "y": 149, "z": 171, "cycles": 4}])
    m = Memory()
    assert [j["came_in"] for j in f_gates.journal(s, m)] == [1] and f_gates.journal(s, m) == []
    notes: list = []
    f_gates.stuck_rule(s, SimpleNamespace(memory=m, cfg=f_gates.CONFIG, now=1), [], notes)
    assert len(notes) == 1 and "x108 y149" in notes[0]
    p = Proposal("mission_way", {"type": "mission_way", "id": 1}, "", 1)
    f_gates.spot_filter(s, ctx, [p], [])
    assert p.action["entrance_spot"] == "108,149,170"


if __name__ == "__main__":
    finish()
