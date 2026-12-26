"""(0.116, second round) Who lies on a drawbridge: set down only where the fort's own can walk and never in a cell; told of
once; an entrance being opened helped too; the refuge's bridge and the cavern way's as well; a pet on its way over an inner
bridge holds it no more with the enemy at it.

    python tests/test_116b_gates_lying.py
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


L = rig("test_116_bridge_lying.py", '\n@test("out cold on the only barrier')
LUA, t = L["LUA"], L["t"]
world, lie, goblin, look, up = L["world"], L["lie"], L["goblin"], L["look"], L["up"]


def groups(E, spec):
    """Walk groups by x: {x: group}, else 1; the fort's own ground is group 1."""
    E.dfhack.maps.getWalkableGroup = LUA.eval("function(g) return function(p) return g[p.x] or 1 end end")(t(spec))
    E.fort_interior = LUA.eval("function() return {what = 'meeting hall', group = 1} end")


def mod(W, name, body):
    LUA.eval("""function(W, name, m) local old = W.S.reqscript
        W.S.reqscript = function(n) if n == name then return m end return old(n) end end""")(W, name, LUA.eval(body))


@test("the nearest floor is a room walled off since the scan (another walk group, still `inside`): the next one on the fort's ground")
def _():
    E, G, W = world()
    groups(E, {106: 7, 105: 7})
    u = lie(G)
    goblin(G, 1)
    look(E, W)
    assert up(G) and u.pos.x == 104, u.pos.x


@test("the fort's own ground can't be told: nobody is moved")
def _():
    E, G, W = world()
    E.fort_interior = LUA.eval("function() return nil end")
    u = lie(G)
    goblin(G, 1)
    look(E, W)
    assert u.pos.x == 108 and not up(G)


@test("not into a cell whose door stands open for the haulers, a vault not walled yet, or a were cell")
def _():
    box = "{x1 = 105, x2 = 106, y1 = 149, y2 = 149, z = 171}"
    for name, body in (
            ("ai-threats", "{drop_path = function() end, load_state = function() return {cells = {['5'] = {zone = 3}}} end, zone_by_id = function(id) return id == 3 and %s end}" % box),
            ("ai-feat-weres", "{load_state = function() return {vaults = {a = {x = 106, y = 149, z = 171, door = {x = 105, y = 149}}}} end}"),
            ("ai-werecells", "{cells = function() return {%s} end}" % box)):
        E, G, W = world()
        groups(E, {})
        mod(W, name, body)
        u = lie(G)
        goblin(G, 1)
        look(E, W)
        assert up(G) and u.pos.x == 104, (name, u.pos.x)


@test("no place, and look() has no record of him: said once, not at every pull")
def _():
    E, G, W = world()
    groups(E, {x: 7 for x in range(80, 108)})
    lie(G)
    goblin(G, 1)
    for _ in range(4):
        W.S.LIES = t({})
        W.S.clear(E, E.GATES.entrances[1], True)
    assert sum("no free floor" in s for s in W.notes.values()) == 1 and W.S.N.no_place == 1


@test("an entrance being opened, its bridge down again, one lying on it, danger comes: cleared and shut at that look, though its lever was pulled again a moment ago (the pull that was lost isn't made anew for 1000 ticks)")
def _():
    E, G, W = world()
    groups(E, {})
    E.GATES.closed, E.GATES.opening, E.GATES.mine = t({1: True}), t({1: True}), t({9: True})
    E.GATES.repulled = t({9: E.df["global"].cur_year_tick - 50})
    u = lie(G)
    goblin(G, 1)
    look(E, W)
    assert u.pos.x == 106 and up(G)


@test("the refuge's bridge: a pet on its way over it holds it no more with the enemy at it; a dwarf does")
def _():
    s = (LUADIR / "ai-defence-works.lua").read_text(encoding="utf-8")
    a = s.index("function crossing(units, b, own)")
    a2 = s.index("function GAME.hold(r, close, but)")
    src = s[a:s.index("\nend\n", a) + 5] + s[a2:s.index("\nend\n", a2) + 5]
    hold = LUA.eval("""function(src, pet)
        local vec = function(v) return setmetatable({[0] = v}, {__len = function() return 1 end}) end
        local u = {civ_id = 1, pet = pet, path = {path = {x = vec(5), y = vec(5), z = vec(5)}}}
        local w = {on = false, person = false, enemy = true, unknown = false}
        local e = setmetatable({GAME = {}, CROSS_STEPS = 14, try = function(f, ...) local ok, v = pcall(f, ...) if ok then return v end end,
            dfhack = {units = {isDead = function() return false end, isDanger = function() return false end,
                               isCitizen = function(x) return not x.pet end, isAnimal = function(x) return x.pet end}},
            df = {global = {plotinfo = {civ_id = 1}, world = {units = {active = {u}}}}},
            G = function() return {bridge_watch = function() return w end, bridge_hold = function() return false end} end}, {__index = _G})
        assert(load(src, 'hold', 't', e))()
        return e.GAME.hold({b = {x1 = 5, x2 = 5, y1 = 5, y2 = 5, z = 5}}, true) end""")
    assert hold(src, False) is True and hold(src, True) is False


# --- the inner bridges -----------------------------------------------------------------------------

INNER = LUA.eval(r"""function(src)
    local I = {t = 5000, notes = {}, units = {}, walk = {}, taken = {}}
    local S = setmetatable({}, {__index = _G})
    S.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
    S.df = {job_type = {Sleep = 'Sleep'}, global = {plotinfo = {civ_id = 1}, world = {units = {active = I.units}}}}
    local no = function() return false end
    S.dfhack = {units = {isDead = no, isDanger = function(u) return u.danger == true end, isInvader = no, isCitizen = function(u) return not u.pet end,
            isAnimal = function(u) return u.pet == true end, getReadableName = function(u) return 'Urist' end,
            teleport = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z} return true end}, df2utf = function(s) return s end,
        maps = {getTileFlags = function(p) return {flow_size = 0, hidden = false, outside = false}, {building = I.taken[p.x .. ',' .. p.y .. ',' .. p.z] or 0, unit = false, unit_grounded = false} end,
            getWalkableGroup = function(p) return I.walk[p.x .. ',' .. p.y .. ',' .. p.z] or 0 end}}
    I.feat = {SWITCH = {on = true}, note = function(k, text) table.insert(I.notes, text) end}
    local mods = {['ai-feat-gates'] = I.feat, ['ai-util'] = {abs_tick = function() return I.t end, drop_job = function(u) u.job.current_job = nil end},
        ['ai-gates'] = {trader_unit = no, bridge_hold = function(b, close, but) return I.hold and I.hold(b, close, but) or false end,
            visible_dangers = function() if I.blind then error('unread') end return I.foes or {} end}, ['ai-threats'] = {drop_path = function() end}, ['ai-berserk-wake'] = {bar = function() return nil end}}
    S.reqscript = function(n) return mods[n] or error('no ' .. n) end
    assert(load(src, 'ai-bridge-lying', 't', S))()
    I.S = S
    function I.unit(x, y, z, out_, job)
        local u = {id = #I.units + 1, civ_id = 1, pos = {x = x, y = y, z = z}, flags1 = {on_ground = true}, counters = {unconscious = out_},
                   job = {current_job = job and {job_type = job, completion_timer = 300} or nil}}
        table.insert(I.units, u)
        return u
    end
    function I.floor(x1, x2, y1, y2, z, g) for x = x1, x2 do for y = y1, y2 do I.walk[x .. ',' .. y .. ',' .. z] = g end end end
    function I.n(l) local n = 0 for _ in pairs(l) do n = n + 1 end return n end
    return I end""")


def inner():
    return INNER((LUADIR / "ai-bridge-lying.lua").read_text(encoding="utf-8"))


BR = {"id": 9, "x1": 10, "x2": 10, "y1": 10, "y2": 10, "z": 5, "gate_flags": t({"raised": False})}


@test("the refuge's bridge: out cold counts at once, hurt and awake after 100 ticks, a sleeper is woken first; one who walks never")
def _():
    I = inner()
    b = t(BR)
    cold, hurt, sleeps, walks = I.unit(10, 10, 5, 50), I.unit(10, 10, 5, 0), I.unit(10, 10, 5, 50, "Sleep"), I.unit(10, 10, 5, 0)
    walks.flags1.on_ground = False
    got = I.S.in_way(b, "refuge's bridge")
    assert I.n(got) == 1 and got[cold.id] and sleeps.job.current_job.completion_timer == 0
    I.t += 50
    assert I.n(I.S.in_way(b, "refuge's bridge")) == 1
    I.t += 50
    got = I.S.in_way(b, "refuge's bridge")
    assert got[hurt.id] and got[sleeps.id] and not got[walks.id]
    I.feat.SWITCH.lying = False
    assert I.n(I.S.in_way(b, "refuge's bridge")) == 0


@test("...he is set down in the hall, two tiles in, on the ground the bridge leads to; a full hall: he stays, told of once")
def _():
    hall = {"x1": 11, "x2": 15, "y1": 9, "y2": 11, "z": 5}
    I = inner()
    b = t(BR)
    I.floor(10, 15, 9, 11, 5, 3)
    I.floor(12, 12, 9, 11, 5, 8)                       # (a part of it cut off)
    u = I.unit(10, 10, 5, 50)
    assert I.S.refuge(b, I.S.in_way(b, "refuge's bridge"), t(hall)) == 1
    assert (u.pos.x, u.pos.z) == (13, 5), u.pos.x
    I = inner()
    I.floor(10, 10, 10, 10, 5, 3)
    u = I.unit(10, 10, 5, 50)
    for _ in range(3):
        assert I.S.refuge(b, I.S.in_way(b, "refuge's bridge"), t(hall)) == 0
    assert u.pos.x == 10 and len(I.notes) == 1


@test("the cavern way's: set down by the way's hatch on the fort's ground, never on the stair between its two gates")
def _():
    I = inner()
    top = {"x": 11, "y": 10, "z": 30}
    I.floor(11, 11, 10, 10, 30, 1)
    I.floor(13, 14, 10, 10, 30, 1)
    I.floor(12, 12, 10, 10, 30, 6)
    own = LUA.eval("function(x, y, z) return x == 11 and y == 10 end")
    u = I.unit(10, 10, 5, 50)
    assert I.S.cavern(t(BR), t(top), None, own) == 0 and u.pos.x == 10
    assert I.S.cavern(t(BR), t(top), 1, own) == 1
    assert (u.pos.x, u.pos.y, u.pos.z) == (13, 10, 30)


# --- the callers -----------------------------------------------------------------------------------

@test("the refuge in use, an enemy inside, one asleep on its bridge: he is carried in and the bridge goes up; before, he kept it down")
def _():
    from defence_world import World
    A = rig("test_112_refuge_alarms.py", '\n@test("one in a sickbed')
    w = A["refuge"]()
    assert isinstance(w, World)
    for i in range(1, 14):
        A["seat"](w, i)
    b = next(b for b in w.W.bld.values() if b.n == "bridge")
    w.W.strict = True                                     # (GAME.hold: one on the bridge's tile holds it)
    w.W.move(14, b.x, b.y, b.z)
    w.W.foe(*A["INSIDE"])
    calls = w.lua.eval("""function(W) local C = {n = 0}
        W.WK.GAME.hiders = (function(old) return function(home, lie)
            local l = old(home) if lie and lie[14] then l[14].stays = 'on_bridge' end return l end end)(W.WK.GAME.hiders)
        W.WK.GAME.lying = function() return {
            in_way = function() C.n = C.n + 1 return C.off and {} or {[14] = W.folk[14]} end,
            refuge = function(b, lie, hall) C.hall = hall W.move(14, hall.x1 + 1, hall.y1 + 1, hall.z) return 1 end} end
        return C end""")(w.W)
    calls.off = True
    assert A["look"](w) is False, "he lies there and is waited for"
    calls.off = False
    assert A["look"](w) is True and calls.hall and calls.n >= 2


@test("the cavern way: the seal's call and the watcher's shut clear the bridge first; a dry run, or one raised already, moves nobody")
def _():
    F = rig("test_fb_stair.py", '\n@test("each fort')
    s = (ROOT / "tests" / "test_fb_stair.py").read_text(encoding="utf-8")
    i = s.index("def ready_with_bridge")
    exec(compile(s[i:s.index("\n\n\n", i)], "ready", "exec"), F)
    lua, w = F["cw_world"]()
    lever, hatch, br, lv2 = F["ready_with_bridge"](lua, w)
    br.gate_flags.raised = False
    w.hold = True
    seen = lua.eval("""function(W) local C = {n = 0} local old = W.env.reqscript
        W.env.reqscript = function(n) if n == 'ai-bridge-lying' then return {cavern = function(b, top, home, own)
            C.n = C.n + 1 C.id, C.top, C.own, C.not_own = b.id, top.z, own(top.x, top.y, top.z), own(top.x + 2, top.y, top.z) W.hold = false return 1 end} end
            return old(n) end return C end""")(w)
    w.env.shut_bridge(True, "all caverns")
    assert seen.n == 0
    r = w.env.shut_bridge(False, "all caverns")
    assert r.raised == 1 and br.gate_flags.raised is True and seen.n == 1
    assert (seen.id, seen.top, seen.own, seen.not_own) == (br.id, 20, True, None)
    w.env.shut_bridge(False, "all caverns")
    assert seen.n == 1
    src = (LUADIR / "ai-cavern-way.lua").read_text(encoding="utf-8")
    a = src.index("local hit = watch_verdict(")
    assert a < src.index("clear_bridge(d, st)", a) < src.index("set_pieces(st, true, false)", a)


if __name__ == "__main__":
    sys.exit(finish())
