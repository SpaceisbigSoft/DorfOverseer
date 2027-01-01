"""(0.119 n5 squads) 29 Dec, the armies games: 25 soldiers on the gate's own bridge as it rose, guards at the wrong gate.

- the gate's guard stands so far behind its bridge that none can be on it before it has risen;
- soldiers at grips by the bridge: it is not raised under them, for half a day at most, never for a door-breaker or a cell's bridge;
- an army too strong, and one way in that has no gate: the squads hold that one, not the shut one beside it;
- a feature's journal line with a "fort" of its own is written, and the lines after it too;
- one who bled to death with no killer named: the great danger nearest him is told.

    python tests/test_119_n5_squads.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_src = (ROOT / "tests" / "test_119_nbridge_gate.py").read_text(encoding="utf-8")
N = {"__file__": str(ROOT / "tests" / "test_119_nbridge_gate.py"), "__name__": "rig"}
exec(compile(_src[:_src.index('\n@test("one of ours eight')], "rig", "exec"), N)
LUA, unit, world, go, foe, play = (N[k] for k in ("LUA", "unit", "world", "go", "foe", "play"))


def text(name):
    return (ROOT / "lua" / name).read_text(encoding="utf-8")


# --- the guard's post ------------------------------------------------------------------------
# the road of 29 Dec: mouth 137 at z165, bridge 142 at z163, a hall 3 wide on to `long`; or a stair's mouth with no gate at all
POST = r"""
local src, call, long, bare, off, front, cut = ...
local got, env = {}, nil
local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
local G = {key = key, unkey = function(k) return k % 4096, (k // 4096) % 4096, k // (4096 * 4096) end}
local inside, porch = {}, {}
local function z_of(x) return x < 138 and 165 or x < 140 and 164 or 163 end
for x = 137, long do for y = 123, 125 do
    inside[key(x, y, bare and 165 or z_of(x))] = true
    if x < 142 and not bare then porch[key(x, y, z_of(x))] = true end
end end
local ent = {id = 1, kind = 'surface', x = 137, y = 123, z = 165, outer = {}, equipment = {{id = 1154, kind = 'bridge'}}, porch = porch}
if bare then ent.equipment, ent.porch, ent.inside = {}, nil, {[key(137, 123, 165)] = true} end
G.GATES = {scanned = true, entrances = {ent}, closed = {}, inside = inside}
G.fort_interior = function() return {group = cut and 9 or 7} end
if cut then      -- another way in, with a hatch, that the fort can walk to
    local two = {id = 3, kind = 'surface', x = 108, y = 149, z = 170, outer = {}, equipment = {{id = 6, kind = 'hatch'}}}
    table.insert(G.GATES.entrances, two)
    for x = 104, 112 do inside[key(x, 149, 170)] = true end
end
local dfx = {building = {find = function(id) return id == 1154 and {x1 = 142, x2 = 142, y1 = 123, y2 = 125, z = 163} or nil end},
    tiletype_shape = {FLOOR = 'FLOOR'}, tiletype = {attrs = setmetatable({}, {__index = function() return {shape = 'FLOOR'} end})}}
local function is(x, y, z) return inside[key(x, y, z)] end
local maps = {getTileFlags = function(p, y, z) if type(p) == 'table' then return {outside = false, flow_size = 0} end
                  return is(p, y, z) and {outside = false, flow_size = 0} or nil end,
              getTileType = function() return 1 end, isValidTilePos = function() return true end,
              getWalkableGroup = function(p) return is(p.x, p.y, p.z) and (p.z == 170 and 9 or 7) or 0 end}
local dfh = {maps = maps, burrows = {listBlocks = function() return {} end,
    setAssignedTile = function(_, p) table.insert(got, p) end, isAssignedTile = function(_, p) return p == got[#got] end}}
local function pos(x, y, z) return {x = x, y = y, z = z} end
local C = setmetatable({df = dfx, dfhack = dfh, xyz2pos = pos, reqscript = function() return {} end}, {__index = _G})
assert(load(call, 'call', 't', C))()
env = setmetatable({df = dfx, dfhack = dfh, xyz2pos = pos, find_burrow = function() return {id = 6} end,
    reqscript = function(n)
        if n == 'ai-gates' then return G end
        if n == 'ai-muster-call' then return C end
        if n == 'ai-feat-gates' then return {SWITCH = {guard_back = not off}} end
        if n == 'ai-siege-way' then return {fronts = function() local f = {} for x = front or 999, front and 160 or 0 do for y = 123, 125 do f[('%d,%d,163'):format(x, y)] = true end end return f end} end
        if n == 'ai-military' then return {gate_guard_check = function(ids) return ids, {} end,
                                           defend = function() return {ok = true} end} end
        return {send_home = function() return 0 end}
    end}, {__index = _G})
assert(load(src, 'guard', 't', env))()
return function() local a = env.guard_gate({192, 200}, 137, 123, 165, 5) return a.ok, got, a.back, a.instead end
"""


def post(long=175, bare=False, off=False, front=None, cut=False):
    part = re.search(r"(?ms)^GUARD_NAME = .*?^function guard_gate\(.*?^end$", text("ai-society-animals.lua")).group(0)
    ok, got, back, instead = LUA.execute(POST, part, text("ai-muster-call.lua"), long, bare, off, front, cut)()
    assert ok is True
    post.instead = instead
    return sorted(p.x for p in got.values()), back


@test("the gate's guard stands 15 steps or more behind its bridge: none of them is on it 105 ticks after the signal")
def _():
    xs, back = post()
    assert xs and min(xs) - 142 >= 15 and back == 15, (xs, back)


@test("no room so far in: as far in as there is; none at all: behind the bridge as before; switched off: the same")
def _():
    xs, back = post(long=152)
    assert back == 8 and len(xs) >= 6 and min(xs) - 142 >= 8, (xs, back)
    xs, back = post(long=147)
    assert xs and 143 < min(xs) and max(xs) <= 147 and back is None, (xs, back)
    xs, back = post(off=True)
    assert xs and 143 < min(xs) < 157 and back is None, (xs, back)


@test("the first place so far in lies before a second line: the next one behind it, not back to the bridge")
def _():
    xs, back = post(front=155)        # (x155 to x160 are no post)
    assert back == 15 and len(xs) >= 6 and min(xs) > 160, (xs, back)


@test("a way in with no gate that the fort can't walk to: the guard goes to the nearest gate it can")
def _():
    xs, _back = post(bare=True, cut=True)
    assert post.instead == "108,149,170" and xs and max(xs) <= 113, (xs, post.instead)


@test("a way in with no gate: a few steps inside it, not in its mouth")
def _():
    xs, back = post(bare=True)
    assert xs and min(xs) - 137 >= 4 and max(xs) - 137 <= 20 and back == 4, (xs, back)


# --- the bridge under soldiers at grips ------------------------------------------------------

def fight(men, foes, squad=True, breaker=0, off=False, kind="surface", asleep=False, unarmed=False, down=False, patient=False, walled=False, save=True, keep=None):
    """`men` soldiers 2 tiles and more inside the bridge at x108 (they run at the enemy as the signal is given)."""
    E, G, W = world()
    LUA.execute("""local E, W, kind, off, walled, unarmed, save, keep = ...
        E.GATES.entrances[1].kind = kind
        W.feat.SWITCH = W.feat.SWITCH or {}
        if off then W.feat.SWITCH.guard_back = false end
        E.dfhack.maps = E.dfhack.maps or {}
        -- (walled: rock at x109, one group all the same by a corridor somewhere)
        E.dfhack.maps.getWalkableGroup = function(p) return (walled and p.x == 109 or p.y ~= 149 or p.z ~= 171) and 0 or 7 end
        E.df.job_type = E.df.job_type or {}
        E.df.job_type.Rest, E.df.job_type.Sleep = 901, 902
        local was, data = W.S.reqscript, keep or {}
        W.data = data
        W.S.reqscript = function(n)
            if n == 'ai-feat-muster' then return {soldier_state = function() return {ready = not unarmed} end} end
            if n == 'ai-util' then
                local u = was(n)
                u.site_get = function(k, d) return data[k] or d end
                u.site_put = function(k, v) if save then data[k] = v end return save end
                return u
            end
            return was(n) end
        E.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        W.S.xyz2pos = E.xyz2pos
        if not E.entrance_of_piece then E.entrance_of_piece = function(id) return E.GATES.entrances[1] end end""", E, W, kind, off, walled, unarmed, save, keep)
    for i in range(men):
        u = unit(G, 110 + i % 8, 149, 171)
        u.military = N["t"]({"squad_id": 7 if squad else -1})
        u.counters = N["t"]({"unconscious": 50 if asleep else 0})
        u.counters2 = N["t"]({"paralysis": 0})
        u.flags1.on_ground = down
        u.job = N["t"]({"current_job": N["t"]({"job_type": 901}) if patient else None})
    for x in foes:
        foe(G, x)
    E.df.creature_raw = LUA.eval("function(n) return {find = function() return {caste = {[0] = {misc = {buildingdestroyer = n}}}} end} end")(breaker)
    for i in range(1, len(G.units) + 1):
        G.units[i].race, G.units[i].caste = 1, 0
    fight.W = W
    return play(E, W, G, ticks=900)


@test("soldiers by the bridge, no fewer than the enemies at it: not raised under them, for 600 ticks at most")
def _():
    at = fight(5, [106, 105, 104])
    assert at is not None and 560 <= at <= 720, at


@test("raised at once: too few soldiers, more enemies than they, no soldiers, helpless ones, a door-breaker, the enemy still 11 tiles off, switched off")
def _():
    assert fight(2, [106]) == 0
    assert fight(3, [106, 105, 104, 103]) == 0
    assert fight(5, [106], squad=False) == 0
    assert fight(5, [106], asleep=True) == 0
    assert fight(5, [106], breaker=2) == 0
    assert fight(5, [97]) == 0
    assert fight(5, [106], off=True) == 0
    assert fight(5, [106], kind="cavern") == 0


@test("raised at once: soldiers without a weapon, down, in a sickbed, behind the wall; or the wait can't be kept in the save")
def _():
    for kw in ({"unarmed": True}, {"down": True}, {"patient": True}, {"walled": True}, {"save": False}):
        assert fight(5, [106], **kw) == 0, kw


@test("a load gives no new 600 ticks; a short fight leaves the rest of them to the next")
def _():
    now = fight(5, [106], off=True) or fight.W.t
    key = "ai-overseer/span-grips"
    keep = lambda used, ago: N["t"]({key: N["t"]({"9": N["t"]({"last": now - ago, "used": used})})})  # noqa: E731
    left = fight(5, [106], keep=keep(550, 50))
    assert left is not None and left <= 60, left
    assert fight(5, [106], keep=keep(600, 700)) == 0
    left = fight(5, [106], keep=keep(100, 550))
    assert 320 <= left <= 500, left
    left = fight(5, [106], keep=keep(600, 1300))
    assert 560 <= left <= 720, left


# --- which gate ------------------------------------------------------------------------------

def siege(**stair):
    e1 = {"id": 1, "kind": "surface", "x": 137, "y": 123, "z": 165, "closed": True, "sealed": True, "equipment": [{"id": 1615, "kind": "bridge"}]}
    e2 = {"id": 2, "kind": "surface", "x": 133, "y": 127, "z": 165, "closed": False, "sealed": False, "equipment": [], **stair}
    rows = [{"id": 900 + i, "invader": True, "pos": {"x": 150 + i, "y": 118, "z": 165}} for i in range(4)]
    return {"entrances": {"entrances": [e1, e2]}, "others_on_map": {"threats": rows}, "military": {"squads": []},
            "date": {"year": 259, "tick": 1000}}, rows


@test("an army too strong and a way in without a gate: the squads hold that one, not the shut drawbridge beside it")
def _():
    import planner_holdfast as HF
    on = {"siege_open_way_on": True}
    s, rows = siege()
    assert HF.siege_gate(s, rows, None, on)["id"] == 2
    assert HF.siege_gate(s, rows, None, {"siege_open_way_on": False})["id"] == 1
    for kw in ({"sealed": True}, {"closed": True}, {"equipment": [{"id": 6, "kind": "hatch"}]}, {"outer": [{"id": 88}]}, {"kind": "cavern"}):
        s, rows = siege(**kw)
        assert HF.siege_gate(s, rows, None, on)["id"] == 1, kw


@test("two ways in without a gate: the one more of them head for, before the nearer one")
def _():
    import planner_holdfast as HF
    s, rows = siege()
    s["entrances"]["entrances"].append({"id": 3, "kind": "surface", "x": 200, "y": 118, "z": 165, "closed": False, "sealed": False, "equipment": []})
    rows += [{"id": 950 + i, "invader": True, "pos": {"x": 199, "y": 118 + i, "z": 165}} for i in range(3)]
    assert HF.siege_gate(s, rows, None, {})["id"] == 3


@test("a gate still open keeps its guard; a squad posted right behind the bridge is asked back once")
def _():
    import planner_holdfast as HF
    import planner_siege_watch as SW
    s, rows = siege()
    s["entrances"]["entrances"][0]["closed"] = False
    real, SW.gate_they_come_at = SW.gate_they_come_at, lambda s, *_a: (s["entrances"]["entrances"][0], {})
    try:
        assert HF.siege_gate(s, rows, None, {})["id"] == 1
        s["entrances"]["entrances"][0]["closed"] = True
        assert HF.siege_gate(s, rows, None, {})["id"] == 2
    finally:
        SW.gate_they_come_at = real
    from types import SimpleNamespace
    m, gate = SimpleNamespace(ext={}), s["entrances"]["entrances"][0]
    assert HF._back_from(s, m, {}, 4, gate) and not HF._back_from(s, m, {}, 4, gate) and HF._back_from(s, m, {}, 5, gate)
    assert not HF._back_from(s, m, {"gates_guard_back_on": False}, 6, gate)


# --- the journal, the dead -------------------------------------------------------------------

@test("what home was told goes to the journal: no line has a 'fort' of its own that is no fort's key")
def _():
    src = (ROOT / "brain" / "planner_migrant_calls.py").read_text(encoding="utf-8")
    assert '"fort": _d(' not in src
    cyc = (ROOT / "brain" / "overseer_cycle.py").read_text(encoding="utf-8")
    line = re.search(r'journal\((\{"kind": "feature".*?\})\)', cyc).group(1)
    got = eval(line, {"key": "Fort#1", "state": {"date": 5}, "e": {"kind": "migrant_word", "fort": {"wealth": 3}}})  # noqa: S307
    assert got["fort"] == "Fort#1" and got["kind"] == "migrant_word", got


@test("one who bled to death with no killer named: the great danger nearest him, and whether he burned")
def _():
    part = re.search(r"(?ms)^function death_details\(.*?^end$", text("ai-bridge-report-world.lua")).group(0)
    run = LUA.execute(r"""
        local src, criminal, more = ...
        local kind = {}
        local dead = {id = 5, pos = {x = 15, y = 258, z = 178}, counters = {death_id = 1}}
        local titan = {id = 9, pos = {x = 40, y = 250, z = 176}, flags1 = {}, great = true}
        local env = setmetatable({DEATHS_TOLD = {}, OLD_DEATH_TICKS = 1200, HEALTH_RQ = {}, abs_tick = function() return 0 end, txt = tostring,
            df = {unit = {find = function(id) return id == 5 and dead or nil end}, death_type = {[1] = 'BLEED'}, conflict_level = {},
                  incident = {find = function() return {death_cause = 1, criminal = criminal} end}, global = {world = {units = {active = {dead, titan}}}}},
            dfhack = {units = {isGhost = function() return false end, isDead = function(u) return u == dead end,
                      isGreatDanger = function(u) return u.great == true end, getReadableName = function() return 'Scalyvalley' end}},
            reqscript = function(n) if n == 'ai-killer-kind' then return kind end assert(n == 'ai-hazards') return {unit_heat = function() return {on_fire = true} end} end}, {__index = _G})
        setmetatable(kind, {__index = env})
        assert(load(more, 'kind', 't', kind))()
        assert(load(src, 'dead', 't', env))()
        local ev = {} env.death_details(ev, 5) return ev""", part, -1, text("ai-killer-kind.lua"))
    assert run.beast == "Scalyvalley" and run.beast_off == 25 and run.burning is True
    import overseer_words as W
    fn = next(getattr(W, n) for n in dir(W) if n.startswith("death") and callable(getattr(W, n)))
    words = fn({"name": "Urdim", "cause": "BLEED", "beast": "Scalyvalley", "beast_off": 25, "burning": True})
    assert "Scalyvalley 25 tiles off" in words and "burning" in words, words


finish()
