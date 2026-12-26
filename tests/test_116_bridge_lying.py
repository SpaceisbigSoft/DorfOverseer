"""(0.116) One of ours lying on a gate's drawbridge, out cold, hurt or asleep, while an enemy comes: the gate stood open for
as long as he lay there. Now: another barrier of the same way in does it (hatch, the depot passage's door), a sleeper is
woken, and where nothing else shuts the gate he is carried in and the bridge goes up. Never flung.

    python tests/test_116_bridge_lying.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

LUADIR = ROOT / "lua"


def rig(name, stop):
    p = ROOT / "tests" / name
    s = p.read_text(encoding="utf-8")
    ns = {"__file__": str(p), "__name__": "rig"}
    exec(compile(s[:s.index(stop)], name, "exec"), ns)
    return ns


R = rig("test_item2_gate_near_bridge.py", "\ndef close(E)")
LUA, t, unit, K = R["LUA"], R["t"], R["unit"], R["_ns"]["K"]

SETUP = LUA.eval(r"""function(E, G, src)
    local W = {t = 1000, notes = {}, depot = {}, smash = false}
    E.df.job_type.Sleep = 'Sleep'
    E.df.global.plotinfo = {civ_id = 1}
    E.df.global.world.units.active = G.units
    E.dfhack.units.isAnimal = function(u) return u.pet == true end
    E.dfhack.buildings.findAtTile = function(p) return p.x == 90 and G.door or nil end
    E.now_tick_abs = function() return W.t end
    E.map_size = function() return 114, 300 end            -- (the open tile x113 is the map's edge)
    E.citizens_outside = function() return 0 end
    E.visible_dangers = function()
        local out = {}
        for i = 1, #G.units do local u = G.units[i]
            if u.danger then table.insert(out, {id = u.id, pos = u.pos, invader = true, smash = W.smash}) end end
        return out, 0
    end
    E.distance_to = function(e, p) return math.abs(p.x - 113) end
    E.dfhack.maps.getTileFlags = function(p)
        return {flow_size = 0, hidden = false}, {building = 0, unit = false, unit_grounded = false} end
    E.dfhack.maps.getWalkableGroup = function(p) return 1 end
    E.fort_interior = function() return {what = 'meeting hall', group = 1} end        -- (r2: he is set down on its ground alone)
    E.dfhack.units.teleport = function(u, p) u.pos.x, u.pos.y, u.pos.z = p.x, p.y, p.z W.moved = (W.moved or 0) + 1 return true end
    W.feat = {SWITCH = {on = true}, note = function(k, text) table.insert(W.notes, k .. ': ' .. text) end}
    local mods = {['ai-feat-gates'] = W.feat, ['ai-util'] = {abs_tick = function() return W.t end, drop_job = function(u) u.job.current_job = nil end},
        ['ai-threats'] = {drop_path = function() end}, ['ai-builder'] = {deep_depot_data = function() return W.depot end},
        ['ai-berserk-wake'] = {bar = function(u) return u.sick end}}
    local S = setmetatable({df = E.df, dfhack = E.dfhack, xyz2pos = E.xyz2pos}, {__index = _G})
    S.reqscript = function(n) return mods[n] or error('no ' .. n) end
    if src then assert(load(src, 'ai-bridge-lying', 't', S))() mods['ai-bridge-lying'] = S end
    W.S = S
    E.reqscript = function(n) return mods[n] or error('no ' .. n) end
    return W end""")


def world(kind="alone"):
    """A tunnel along y149 z171, the fort west of the bridge at x108, the open at x113. kind: 'alone' (nothing but the bridge),
    'hatch' (it stands before a hatch at x105, a gatehouse), 'depot' (the wagon road, its passage's door at x90)."""
    E, G = R["bridge_rig"]()
    for x in range(80, 114):
        G.shapes[f"{x},149,171"] = "FLOOR"
    inside = {K(x, 149, 171): True for x in range(80, 113)}
    E.GATES.inside = t(inside)
    e = E.GATES.entrances[1]
    e.x, e.y, e.z = 112, 149, 171
    e.inside_list, e.outs = t([K(112, 149, 171)]), t({K(113, 149, 171): True})
    E.GATES.armed = True
    p = LUADIR / "ai-bridge-lying.lua"
    W = SETUP(E, G, p.read_text(encoding="utf-8") if p.exists() else None)
    LUA.eval("""function(E) local old = E.tile
        E.tile = function(x, y, z) local r = old(x, y, z) if r and x >= 113 then r.outside = true end return r end end""")(E)
    if kind == "hatch":
        b = G.blds[7]
        b.x1 = b.x2 = 105
        e.outer = t([e.equipment[1]])
        e.equipment = t([t({"id": 7, "kind": "hatch", "x1": 105, "y1": 149, "x2": 105, "y2": 149, "z": 171})])
        E.U.lock_door = LUA.eval("function(b, v) local c = b.door_flags.forbidden ~= v b.door_flags.forbidden = v return c, true end")
    if kind == "depot":
        e.deep_road = True
        W.depot = t({"joined": 5, "door": t({"x": 90, "y": 149, "z": 171})})
        G.door = t({"getType": LUA.eval("function() return 'Door' end"), "getBuildStage": LUA.eval("function() return 1 end"),
                    "getMaxBuildStage": LUA.eval("function() return 1 end")})
    return E, G, W


def lie(G, **kw):
    """Out cold on the bridge; job='Sleep': asleep."""
    job = kw.pop("job", None)
    u = unit(G, 108, 149, 171)
    u.flags1.on_ground = True
    u.counters = t({"unconscious": 50})
    u.job = t({"current_job": t({"job_type": job, "completion_timer": 300}) if job else None})
    for k, v in kw.items():
        u[k] = v
    return u


def goblin(G, off):
    return unit(G, 113 + off, 149, 171, own=False, danger=True)


def look(E, W, n=1):
    for _ in range(n):
        E.check()
        assert not E.GATES.watch_error
        W.t += 100
        E.df["global"].cur_year_tick += 100


def up(G):
    return bool(G.blds[9].gate_flags.raised)


@test("out cold on the only barrier, a goblin 6 tiles off: carried in, on the fort's side, and the bridge goes up at that look")
def _():
    E, G, W = world()
    u = lie(G)
    goblin(G, 1)
    look(E, W)
    assert up(G), "the fort stood open"
    assert u.pos.x == 106 and W.moved == 1, u.pos.x       # (two tiles from it, not on the road's side)
    assert any("carried in" in s for s in W.notes.values())
    look(E, W, 3)
    assert up(G) and W.moved == 1


@test("he falls on it after the gate was told to shut and its pull was lost: the next pull finds him moved")
def _():
    E, G, W = world()
    goblin(G, 5)
    E.GATES.closed = t({1: True})
    E.GATES.mine = t({9: True})
    lie(G)
    look(E, W, 2)
    assert up(G) and W.moved == 1


@test("a gatehouse: the hatch behind the bridge is shut instead, he is left where he lies and never flung")
def _():
    E, G, W = world("hatch")
    u = lie(G)
    goblin(G, 5)
    look(E, W, 15)
    assert G.blds[7].door_flags.forbidden and not up(G)
    assert u.pos.x == 108 and not W.moved


@test("...but not with one about that breaks hatches: carried in behind it, both shut")
def _():
    E, G, W = world("hatch")
    u = lie(G)
    goblin(G, 5)
    W.smash = True
    look(E, W, 2)
    assert G.blds[7].door_flags.forbidden and up(G)
    assert u.pos.x < 105, u.pos.x


@test("the depot's road: its passage's door does it; with that not locked, a breaker of doors, or no door, he is moved")
def _():
    for how, moved in ((None, False), ("unlocked", True), ("smash", True), ("no door", True)):
        E, G, W = world("depot")
        u = lie(G)
        goblin(G, 5)
        if how == "smash":
            W.smash = True
        if how == "no door":
            G.door = None
        else:                                            # (r4: the enemy within 12: the guard has locked it, or it is no barrier)
            G.door.door_flags = t({"forbidden": how != "unlocked"})
        look(E, W, 2)
        assert (u.pos.x != 108) is moved and up(G) is moved, how


@test("asleep with the danger 40 tiles off: woken once by the end of his Sleep job; one hurt is let lie, and moved when it shuts")
def _():
    for sick in (False, "pain"):
        E, G, W = world()
        u = lie(G, job="Sleep", sick=sick)
        goblin(G, 40)
        look(E, W)
        assert u.job.current_job.completion_timer == (300 if sick else 0) and u.pos.x == 108 and not up(G)
        look(E, W)                                       # (still there at the next look: carried)
        assert u.pos.x == 106 and up(G)


@test("asleep with the enemy at the gate: not waited for")
def _():
    E, G, W = world()
    u = lie(G, job="Sleep", sick=False)
    goblin(G, 1)
    look(E, W)
    assert u.pos.x == 106 and up(G)


@test("no danger within 60: nobody is woken or moved")
def _():
    E, G, W = world()
    u = lie(G, job="Sleep", sick=False)
    goblin(G, 80)
    look(E, W, 5)
    assert u.pos.x == 108 and u.job.current_job.completion_timer == 300 and not up(G)


@test("one who only walks over is never moved, nor one carried, chained or a merchant's; switched off: nobody")
def _():
    for how in ("walks", "rider", "chained", "merchant", "off"):
        E, G, W = world()
        u = lie(G)
        if how == "walks":
            u.flags1.on_ground, u.counters.unconscious = False, 0
        elif how == "off":
            W.feat.SWITCH.lying = False
        else:
            u.flags1[how] = True
        goblin(G, 1)
        look(E, W, 4)
        assert u.pos.x == 108 and not up(G), how


@test("a tame animal standing on it: moved at the second look with the enemy still far, no longer waited for till he is 12 tiles off")
def _():
    E, G, W = world()
    u = lie(G, pet=True, citizen=False)
    u.flags1.on_ground, u.counters.unconscious = False, 0
    goblin(G, 30)
    look(E, W)
    assert u.pos.x == 108 and not up(G)
    look(E, W)
    assert u.pos.x == 106 and up(G)


@test("no free floor inside, or a road whose sides can't be told: he stays, is told of once, and is not flung")
def _():
    for how in ("full", "leak"):
        E, G, W = world()
        if how == "full":
            E.dfhack.maps.getWalkableGroup = LUA.eval("function() return 0 end")
        else:
            W.S.POCKET = 3
        most = E.MAX_TILES
        u = lie(G)
        goblin(G, 1)
        look(E, W, 5)
        assert u.pos.x == 108 and not up(G) and E.MAX_TILES == most
        assert sum("no free floor" in s for s in W.notes.values()) == 1


@test("the refuge's inner bridge: with an enemy within 12 an animal on it holds it no more, a person still does")
def _():
    src = (LUADIR / "ai-defence-works.lua").read_text(encoding="utf-8")
    src = src[src.index("function GAME.hold(r, close, but)"):]
    src = src[:src.index("\nend\n") + 5]
    hold = LUA.eval("""function(src, person)
        local w = {on = true, person = person, enemy = true, unknown = false}
        local e = setmetatable({GAME = {}, try = function(f) return f() end, crossing = function() return false end,
            df = {global = {plotinfo = {civ_id = 1}, world = {units = {active = {}}}}},
            G = function() return {bridge_watch = function() return w end, bridge_hold = function() return w.person end} end}, {__index = _G})
        assert(load(src, 'hold', 't', e))()
        return e.GAME.hold({b = {}}, true) end""")
    assert hold(src, True) is True and hold(src, False) is False


@test("wounded on the bridge of the depot's road, under ground, the enemy far: he may be fetched in the alarm; beside it, as before")
def _():
    F = rig("test_1091_gearout.py", '\n@test("wounded outside in the alarm')
    for x, on_it in ((80, True), (70, False)):
        L, g = F["stage"]()
        L.execute(f"WOUNDED.x = {x}; G.GATES.entrances[1].equipment = {{{{kind = 'bridge', x1 = 79, x2 = 81, y1 = 1, y2 = 1, z = 5}}}}")
        g.ALERT = 1
        g.RES.look()
        assert (g.tiles() == 9) is on_it, x


if __name__ == "__main__":
    sys.exit(finish())
