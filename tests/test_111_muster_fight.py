"""(0.111 muster) What comes before a fight: the place at the gate, the enemy's walk, two squads, nobody alone; who goes on
a mission; what a fight teaches. From the first game of 0.110 (25 Dec 2026, Work/gauntlet-0.110/20261225-115556).

    python3 tests/test_111_muster_fight.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
import test_106_muster as T  # noqa: E402  (puts brain/ on the path)

import planner_fight_record as FR  # noqa: E402
import planner_muster as MU  # noqa: E402
import planner_muster_gate as MG  # noqa: E402
import planner_missions_party as MP  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_holdfast import _many_matchup  # noqa: E402

CFG = dict(PLANNER_CONFIG)
IDS = [19700, 19701, 19702, 19703, 19704]
GATES = [{"id": 1, "kind": "surface", "x": 133, "y": 127, "z": 165}, {"id": 2, "kind": "surface", "x": 108, "y": 149, "z": 170}]
# the fort's squads that day: id, soldiers, power, skill, and where they train
SQUADS = ((192, 10, 17.2, 0.0, (95, 170, 167)), (200, 10, 46.1, 6.0, (100, 165, 167)), (201, 10, 25.5, 1.5, (95, 170, 167)),
          (203, 10, 125.4, 35.3, (80, 185, 167)), (206, 10, 122.4, 31.8, (80, 185, 167)), (214, 8, 76.4, 22.3, (112, 155, 168)),
          (215, 7, 71.7, 15.1, (112, 155, 168)), (216, 1, 14.4, 23.0, (80, 185, 167)))


def squad(i, n, power, skill, _at, **kw):
    shot = i == 200
    p = {"armed": n, "armored": n, "in_hand": n, "coverage": 1.0, "power": power, "melee_power": 10.3 if shot else power,
         "ranged_power": 35.8 if shot else 0.0, "ranged": 9 if shot else 0, "skill": skill, "weapons": {"wood" if shot else "iron": n}}
    return dict({"id": i, "name": f"squad {i}", "members": n, "size": 10, "ai_orders": 0, "orders": 0, "power": p,
                 "ai_uniform": "Crossbows, metal armor" if shot else "Melee, metal armor"}, **kw)


def goblins(at=(140, 60, 165), near=20, **kw):
    return [dict({"id": i, "name": "Goblin", "race": "GOBLIN", "invader": True, "hostile": True, "can_reach_dwarves": True, "size": 6000,
                  "distance_to_nearest_dwarf": near, "layer": "upper_levels", "pos": dict(zip("xyz", (at[0] + n, at[1], at[2])))}, **kw)
            for n, i in enumerate(IDS)]


def scene(foes, wall=1000.0, squads=None, bridge=True):
    qs = squads or [squad(*r) for r in SQUADS]
    s = T.fort(qs, foes, wall=wall)
    s["entrances"]["entrances"] = copy.deepcopy(GATES)
    if bridge:
        s["muster"].update(posts={"1": {"x": 131, "y": 133, "z": 164, "room": 20}, "2": {"x": 106, "y": 155, "z": 168, "room": 20}},
                           where={str(r[0]): {"x": r[4][0], "y": r[4][1], "z": r[4][2], "n": r[1], "out": 0, "ready_out": 0} for r in SQUADS},
                           call={"on": False, "standing": 0})
    return s


def muster(s, m, ids=(203,), cfg=CFG, cycle=700):
    MU._book(m).update(last=s["wall_time"] - 8.0, last_t=T.abs_tick(s) - cycle)
    MU.note_cycle(s, m, cfg)
    by = {q["id"]: q for q in s["military"]["squads"]}
    props, notes = T.attack([by[i] for i in ids], IDS), []
    MU.muster_filter(s, m, cfg, props, notes)
    return [p for p in props if p.rule != "muster"], notes


@test("the goblins 67 tiles from the gate, the squad as far inside: 3.9x, no waiting (before: 16 s in the barracks at x80 y185)")
def _():
    p, _n = muster(scene(goblins()), Memory())
    assert T.kinds(p) == [("squad_orders", 203)] and "no waiting" in p[0].reason and "ticks from the gate" in p[0].reason, [x.reason for x in p]
    for cfg in (dict(CFG, muster_gate_on=False),):
        p, _n = muster(scene(goblins()), Memory(), cfg=cfg)
        assert T.kinds(p) == [("squad_station", 203)], T.kinds(p)
    p, _n = muster(scene(goblins(), bridge=False), Memory())
    assert T.kinds(p) == [("squad_station", 203)], "an older bridge: as before"


@test("far off and nobody near them: they gather just inside the gate they come to; even odds or a great danger: never sent at once")
def _():
    far = goblins(at=(140, -60, 165), near=150)
    p, _n = muster(scene(far), Memory(), cycle=300)
    a = p[0].action
    assert a["type"] == "squad_station" and (a["x"], a["y"], a["z"]) == (131, 133, 164), a
    near2 = goblins(at=(80, 149, 170), near=150)
    p, _n = muster(scene(near2), Memory(), ids=(192,), cycle=30)
    assert p[0].action["type"] == "squad_station" and p[0].action["x"] == 106, (p[0].action, "the other gate; 17 against 32: no plain odds")
    p, _n = muster(scene(goblins(great_danger=True)), Memory())
    assert T.kinds(p) == [("squad_station", 203)], T.kinds(p)


@test("the wait is no longer than their walk to the gate")
def _():
    m, foes = Memory(), goblins(at=(140, 60, 165), near=150)
    p, _n = muster(scene(foes), m, ids=(192,), cycle=100)          # 603 ticks away, 8 s a hundred ticks: 30 s would do
    assert T.kinds(p) == [("squad_station", 192)]
    r = m.ext["muster"]["m"]["attack"]
    assert r["limit"] == 30, r
    p, _n = muster(scene(goblins(at=(140, 105, 165), near=150)), m2 := Memory(), ids=(192,), cycle=100)
    assert m2.ext["muster"]["m"]["attack"]["limit"] < 17, m2.ext["muster"]["m"]
    assert MG.foe_ticks(CFG, goblins(speed=2.0), GATES[0]) * 2 in range(600, 606)


@test("the unarmed of a squad that goes stay deep inside, not in the gateway")
def _():
    qs = [squad(*r) for r in SQUADS]
    qs[3]["power"].update(in_hand=8, weapons={"iron": 8})
    s = scene(goblins(), squads=qs)
    p, _n = muster(s, Memory())
    stay = p[0].action.get("stay_at")
    assert stay and (stay["x"], stay["y"], stay["z"]) != (131, 133, 164), stay


def party(s, m=None, sent=(203,), cfg=CFG, on=()):
    squads = {q["id"]: q for q in s["military"]["squads"]}
    rows, drop, add, notes = s["others_on_map"]["threats"], set(), [], []
    ps = T.attack([squads[i] for i in sent], IDS)
    _many_matchup(s, m or Memory(), cfg, rows, frozenset(IDS), ps, [squads[i] for i in sent], [squads[i] for i in on], squads,
                  set(sent) | set(on), set(), 1.0, drop, add, notes)
    return sorted(p.action["squad_id"] for p in add if p.action.get("type") == "squad_orders") or list(sent), notes, add


@test("two squads against five, the nearest that fight well; recruits and crossbows are no second squad; one stays home")
def _():
    got, _n, add = party(scene(goblins()))
    assert got == [214, 215] and "nearest that fight well" in add[0].reason, (got, add)
    assert party(scene(goblins()), cfg=dict(CFG, muster_two_on=False))[0] == [203]
    assert party(scene(goblins()[:3]))[0] == [203], "three: one squad, as before"
    got, _n, _a = party(scene(goblins(), bridge=False))
    assert got == [203, 206], got
    few = [squad(*SQUADS[3]), squad(*SQUADS[4])]
    assert party(scene(goblins(), squads=few))[0] == [203], "the other one is the guard"
    few = [squad(*SQUADS[3]), squad(*SQUADS[0]), squad(*SQUADS[1])]
    assert party(scene(goblins(), squads=few))[0] == [203]


@test("'the squads already out' only when somebody is")
def _():
    s = scene(goblins())
    s["military"]["squads"][3].update(ai_orders=1, orders=1, kill_ids=IDS)
    _g, notes, _a = party(s, sent=(214,), on=(203,))
    assert any("all 10 soldiers are still inside" in n for n in notes) and not any("already out" in n for n in notes), notes
    s["muster"]["where"]["203"]["out"] = 4
    assert any("already out clear them, 4 of 10 soldiers outside" in n for n in party(s, sent=(214,), on=(203,))[1])
    s["muster"].pop("where")
    assert any("the squads already out clear them (" in n for n in party(s, sent=(214,), on=(203,))[1])


@test("soldiers outside alone with invaders about: called in once; not in quiet, at an animal, with none outside; off: let go")
def _():
    def ask(s, m=None, cfg=CFG):
        props = []
        MG.call_rule(s, m or Memory(), cfg, props, [])
        return [p.action for p in props]
    s, m = scene(goblins()), Memory()
    assert ask(s) == []
    s["muster"]["out"] = [{"id": 17493, "squad": 214, "x": 108, "y": 145, "z": 170, "ready": True}]
    assert ask(s, m) == [{"type": "muster_call", "on": True}] and ask(s, m) == []
    on = copy.deepcopy(s)
    on["muster"]["call"] = {"on": True, "standing": 1}
    assert ask(on) == [] and ask(on, cfg=dict(CFG, muster_call_on=False)) == [{"type": "muster_call", "on": False}]
    for t in s["others_on_map"]["threats"]:
        t["invader"] = False
    assert ask(s) == []


# --- the fight's record ----------------------------------------------------------------------

@test("the record: a squad never seen outside and two dead of other squads: no fight lost at 3.9x; seen outside: as before")
def _():
    import test_110_army_odds as O
    import test_1093_fight_record as R

    def fought(out, by_fort=2, apart=(901, 902)):
        m, ids = Memory(), list(range(1, 6))
        s = O.fort(1000, 5, O.even())
        s["muster"] = {"where": {str(q): {"n": 10, "out": 0} for q in O.SQUADS}}
        R.cycle(m, s, [(q, ids) for q in O.SQUADS], cfg=CFG)
        s = O.fort(1300, 5, O.even(), out=O.SQUADS)
        s["muster"] = {"where": {str(q): {"n": 10, "out": out} for q in O.SQUADS}, "out": [{"id": i, "squad": 77} for i in apart]}
        ev = [R.death(i, killer_kind="citizen" if i <= by_fort else None) for i in ids] + [
            R.death(i, killer=5, hostile=False, killer_kind=None) for i in (901, 902)]
        R.cycle(m, s, cfg=CFG)
        e = R.cycle(m, O.fort(1600, 5, O.even(), out=O.SQUADS, dead=ids), events=ev, cfg=CFG)
        e += R.cycle(m, O.fort(1700 + O.DAY, 5, O.even(), dead=ids), cfg=CFG)
        return e[0]
    e = fought(0)
    assert e.get("never_out") and "judged" not in e and "learned" not in e and (e["lost"], e["lone"]) == (0, 2), e
    e = fought(3)
    assert "never_out" not in e and "judged" in e and e["lone"] == 2, e
    e = fought(3, apart=())
    assert e["lost"] == 2 and "lone" not in e, e
    assert "never_out" not in fought(0, by_fort=5), "out and back between two looks"


# --- the missions ------------------------------------------------------------------------------

@test("an empty ruin gets one squad, not the strongest; a raid as many as it needs; no recruits, no remnant of a squad")
def _():
    free = sorted((squad(*r) for r in SQUADS if r[0] in (203, 214, 215, 192, 216, 201)), key=lambda q: -q["power"]["power"])

    def ids(target, qs=free, cfg=CFG):
        return [q["id"] for q in MP.party({}, cfg, target, qs)]
    assert ids({"goal": "explore"}) == [215]
    assert ids({"goal": "raid", "need": 6.0}) == [203]
    assert ids({"goal": "raid", "need": 30.0}) == [203, 214]
    assert ids({"goal": "raid", "need": 200.0}) == [], "clearly beaten only with the recruits counted"
    assert ids({"goal": "rescue"}) == [203, 214, 215]
    assert ids({"goal": "explore"}, [q for q in free if q["id"] in (192, 201, 216)]) == []
    assert ids({"goal": "explore"}, cfg=dict(CFG, missions_party_on=False)) == [q["id"] for q in free]


@test("the site where nobody civilized was read is the last one asked for a raid")
def _():
    import test_106_missions as M
    rows = [M.TR.site(4, 26, 12, pop=4, relation="TotalWar"), M.TR.site(6, 27, 14, pop=9, relation="TotalWar")]
    rows[0]["folk"], rows[1]["folk"] = None, 0          # (0.113) no count: ten of eleven had no "Raid"; a count of 0 was raided 60 times
    first = lambda cfg: M.PR.raid_candidates(M.fort(rows), cfg, M.mem())[0][0]["site_id"]  # noqa: E731
    assert first(M.CFG) == 6 and first(dict(M.CFG, missions_party_on=False)) == 4


# --- the game's side -----------------------------------------------------------------------------

WORLD = r"""
local src = ...
-- a hall inside (x 1..20, y 0..8), a gate at x 0, open ground at x < 0; one level
SITE, DROPPED, TIMERS, NOW, SHUT = {}, {}, {}, 1000, false
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
local inside = {}
for x = 0, 20 do for y = 0, 8 do if x > 0 or y == 4 then inside[key(x, y, 5)] = true end end end
local gate = {id = 1, kind = 'surface', x = 0, y = 4, z = 5, inside = {[key(0, 4, 5)] = true}, outs = {[key(-1, 4, 5)] = true}, equipment = {{id = 50, kind = 'hatch'}}}
FOES = {}
local G = {GATES = {scanned = true, inside = inside, entrances = {gate}}, key = key,
  unkey = function(k) local a, b, c = k:match('(-?%d+),(-?%d+),(-?%d+)') return tonumber(a), tonumber(b), tonumber(c) end,
  visible_dangers = function() return FOES, 0 end, fort_interior = function() return {group = 1} end}
local function vec() local v = {} return setmetatable({}, {__len = function() return #v end,
    __index = function(_, k) if k == 'insert' then return function(_, _, o) v[#v + 1] = o end end
        if k == 'erase' then return function(_, j) table.remove(v, j + 1) end end return v[k + 1] end,
    __ipairs = function(t) return function(_, i) i = i + 1 if v[i + 1] then return i, v[i + 1] end end, t, -1 end}) end
UNITS, SQ = {}, {}
function man(sid, id, x, y, ready)
    UNITS[id] = {id = id, x = x, y = y, z = 5, ready = ready ~= false}
    SQ[sid] = SQ[sid] or {id = sid, orders = vec(), positions = {}}
    table.insert(SQ[sid].positions, {who = id, orders = vec()})
end
function kill(sid) SQ[sid].orders:insert('#', {kill = true, ai = true}) end
local M = {ai_order = function(o) return o.ai end, insane_own = function(u) return u.mad == true end}
local Mu = {occupant = function(p) return UNITS[p.who] end, soldier_state = function(u) return {ready = u.ready, held = u.ready} end,
  needy = function(u) return u.thirsty == true end,
  has_own_order = function(sq, p) for j = 0, #p.orders - 1 do if p.orders[j].player then return true end end return false end}
local C
MODS = {['ai-util'] = {site_get = function(k, d) return SITE[k] or d end, site_put = function(k, v) SITE[k] = v return true end,
    abs_tick = function() return NOW end, fort_entity = function() local s = {} for id in pairs(SQ) do s[#s + 1] = id end table.sort(s) return {squads = s} end},
  ['ai-gates'] = G, ['ai-military'] = M, ['ai-feat-muster'] = Mu, ['ai-status'] = {is_halted = function() return HALT == true end},
  ['ai-army'] = {on_mission = function(sq) return sq.mission == true end},
  ['ai-past-beast'] = {blocked = function(a, b, foes) for _, f in ipairs(foes) do if (f.x - a.x) * (f.x - b.x) <= 0 then return true end end return false end,
      instead = function() return {x = -40, y = 4, z = 5}, 'away' end},
  ['ai-gate-call'] = {drop_out = function(_, u) table.insert(DROPPED, u.id) end}}
local env = setmetatable({}, {__index = _G})
env.ipairs = function(t) local m = getmetatable(t) if m and m.__ipairs then return m.__ipairs(t) end return ipairs(t) end
env.reqscript = function(n) return assert(MODS[n], n) end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {squad = {find = function(id) return SQ[id] end}, building = {find = function(id) return id == 50 and {x1 = 0, x2 = 0, y1 = 4, y2 = 4, z = 5} end},
  tiletype_shape = {[1] = 'FLOOR'}, tiletype = {attrs = {[1] = {shape = 1}}}, global = {cur_year = 257, cur_year_tick = 77},
  squad_order_kill_listst = {is_instance = function(_, o) return o.kill == true end},
  squad_order_movest = {is_instance = function(_, o) return o.move == true end, new = function() return {move = true, pos = {}, delete = function() end} end}}
env.dfhack = {maps = {isValidTilePos = function() return true end, getTileType = function() return 1 end,
    getWalkableGroup = function(p) if inside[key(p.x, p.y, p.z)] or not SHUT then return 1 end return 2 end,
    getTileFlags = function(x, y, z) return {outside = x < 0, flow_size = 0} end},
  units = {isActive = function() return true end, getPosition = function(u) return u.x, u.y, u.z end},
  timeout = function(_, _, f) table.insert(TIMERS, f) return #TIMERS end, timeout_active = function() return true end}
env._ENV = env
assert(load(src, 'ai-muster-call', 't', env))()
MODS['ai-muster-call'] = env
function own(sid, id) for _, p in ipairs(SQ[sid].positions) do if p.who == id then
    local o = #p.orders > 0 and p.orders[#p.orders - 1] or nil return #p.orders, o and o.pos and o.pos.x, o and o.pos and o.pos.y end end end
function beat(n) NOW = NOW + (n or 50) local f = table.remove(TIMERS) if f then f() end return #TIMERS end
return env
"""


def world(setup):
    need_lua()
    from lupa import lua53
    L = lua53.LuaRuntime(unpack_returned_tuples=True)
    C = L.eval("function(s, a) return assert(load(s))(a) end")(WORLD, (ROOT / "lua" / "ai-muster-call.lua").read_text(encoding="utf-8"))
    L.execute(setup)
    return L, C, L.globals()


FOE = "FOES = {{id = 900, pos = {x = -60, y = 4, z = 5}, invader = true}}\n"


@test("lua: the gathering place is inside, off the hatch, near it, with room; where the squads are and who is outside")
def _():
    _L, C, _G = world("for i = 1, 5 do man(7, i, 15, i) end man(7, 6, -10, 4) man(8, 9, -12, 4, false)")
    p = C.posts()["1"]
    assert 3 <= p.x <= 8 and p.room >= 15 and p.steps >= 4, dict(p)
    w = C.where()
    assert (w.squads["7"].x, w.squads["7"].n, w.squads["7"].out, w.squads["7"].ready_out) == (15, 6, 1, 1), dict(w.squads["7"])
    assert {(r.id, r.squad, r.ready) for r in w.out.values()} == {(6, 7, True), (9, 8, False)}


@test("lua: the one outside comes in to that place, his job dropped; in, his order comes off; the enemy gone, the watch ends")
def _():
    _L, C, g = world(FOE + "man(7, 1, -10, 4) man(7, 2, 9, 4)")
    r = C.set(True)
    assert r.ok and r.called == 1 and list(g.DROPPED.values()) == [1], dict(r)
    p = C.posts()["1"]
    assert g.own(7, 1) == (1, p.x, p.y) and g.own(7, 2)[0] == 0
    g.beat()
    assert g.own(7, 1)[0] == 1 and C.report().given == 1, "not given twice"
    g.UNITS[1].x = 5
    g.beat()
    assert g.own(7, 1)[0] == 0 and C.report().came_in == 1
    g.FOES = _L.table()
    assert g.beat() == 0 and C.report().on is False


@test("lua: the gate shut on two: to the one farther from the enemy; alone: away; one whose way leads past the enemy isn't sent into it")
def _():
    _L, C, g = world(FOE + "SHUT = true man(7, 1, -30, 4) man(8, 2, -10, 4)")
    C.set(True)
    assert g.own(7, 1) == (1, -10, 4) and g.own(8, 2)[0] == 0, g.own(7, 1)
    _L, C, g = world(FOE + "SHUT = true man(7, 1, -30, 4)")
    C.set(True)
    assert g.own(7, 1)[1] == -40
    _L, C, g = world("FOES = {{id = 900, pos = {x = -20, y = 4, z = 5}, invader = true}} man(7, 1, -30, 4)")
    C.set(True)
    assert g.own(7, 1)[1] == -40, "the goblins stand between him and the gate"


@test("lua: his squad sent: he comes in till three stand together, then fights with them; those who go out with it aren't called")
def _():
    _L, C, g = world(FOE + "man(7, 1, -10, 4) for i = 2, 5 do man(7, i, 9, 4) end")
    C.set(True)
    _L.execute("kill(7)")
    g.beat(300)
    assert g.own(7, 1)[0] == 1, "alone still"
    g.UNITS[2].x = -3
    g.beat()
    assert g.own(7, 2)[0] == 0 and g.own(7, 1)[0] == 1, "the first one out of the gate goes on"
    g.UNITS[3].x = -4
    g.beat()
    assert g.own(7, 1)[0] == 0 and C.report().joined == 1
    g.UNITS[2].x, g.UNITS[3].x = 9, 9
    g.beat()
    assert g.own(7, 1)[0] == 0, "let go for good"


@test("lua: left alone: the player's order, a squad on its way in, a mission, the thirsty, the mad; halted or switched off: all let go")
def _():
    for why in ("SQ[7].orders:insert('#', {})", "SQ[7].orders:insert('#', {ai = true})", "SQ[7].mission = true", "UNITS[1].thirsty = true",
                "UNITS[1].mad = true", "SQ[7].positions[1].orders:insert('#', {player = true})", "FOES[1].invader = false", "FOES[1].pos.x = -400"):
        _L, C, g = world(FOE + "man(7, 1, -10, 4) " + why)
        C.set(True)
        assert C.report().given == 0, why
    _L, C, g = world(FOE + "man(7, 1, -10, 4)")
    C.set(True)
    _L.execute("HALT = true")
    g.beat()
    assert g.own(7, 1)[0] == 0 and C.report().on is False
    _L.execute("HALT = false")
    C.set(True)
    assert g.own(7, 1)[0] == 1
    assert C.set(False).let_go == 1 and g.own(7, 1)[0] == 0


@test("the whole planner at the first look: two squads get their kill orders at once, the soldier outside is called in")
def _():
    import planner
    import test_110_first_game as F
    s = F.night()
    foes = goblins()
    s["others_on_map"].update(threats=foes, threats_that_can_reach_dwarves=5)
    s["military"]["squads"] = [squad(*r) for r in SQUADS]
    s["military"]["soldiers"] = 66
    s["civ_alert"] = False
    s["entrances"].update(armed=False, stranded=[], stranded_total=0, entrances=copy.deepcopy(GATES))
    s["muster"] = dict(scene(foes)["muster"], out=[{"id": 17493, "squad": 206, "x": 108, "y": 145, "z": 170, "ready": True}])
    m = Memory()
    planner.note_cycle(s, m, CFG)
    props, notes = planner.plan(s, m, CFG)
    done = [p.action for p in planner.select(props, s, m)[0]]
    sent = sorted(a["squad_id"] for a in done if a["type"] == "squad_orders" and a.get("kill"))
    assert sent == [214, 215], (sent, [n for n in notes if "Goblin" in str(n)])
    assert {"type": "muster_call", "on": True} in done, sorted({a["type"] for a in done})


# --- the outside reader's finds that were real -------------------------------------------------------

@test("a lone enemy inside: the player's own squad only when there is no other; the most weapons in hand first; the player's crossbows keep their dress")
def _():
    import planner_military_squads as SQ
    thief = {"id": 5, "name": "Goblin", "size": 6000, "inside": True}
    mine = squad(*SQUADS[4], orders=1)
    bare = squad(*SQUADS[3])
    bare["power"].update(in_hand=4, weapons={"iron": 4})

    def sent(squads):
        props = []
        SQ._lone_squad(scene(goblins(), squads=squads), Memory(), CFG, squads, [5], {5: thief}, props, [])
        return [p.action["squad_id"] for p in props]
    assert sent([mine, bare]) == [203] and sent([mine]) == [mine["id"]]
    assert sent([bare, squad(*SQUADS[5])]) == [214], "four weapons in hand of ten given, eight of eight"


@test("squads kept back at the spot stay so when another joins the fight")
def _():
    m, foes = Memory(), goblins(at=(140, -60, 165), near=150)
    at = {"x": 131, "y": 133, "z": 164}
    MU._book(m)["m"] = {"attack": {"t": 990.0, "at": at, "limit": 30, "stage": "out", "squads": [214], "kill": IDS}}
    qs = [squad(*r) for r in SQUADS]
    qs[5].update(ai_orders=1, orders=1, stationed=dict(at))
    p, _n = muster(scene(foes, squads=qs), m)
    assert T.kinds(p) == [("squad_orders", 203)] and m.ext["muster"]["m"]["attack"]["squads"] == [214], m.ext["muster"]["m"]


@test("lua: a weapon he carries to a store or that sticks in him is none in hand; hidden enemies counted with nobody watched")
def _():
    lua, env, f, _sq, _c, _n = T.lua_side()
    lua.execute("""local env = ...
        env.df.inv_item_role_type = {Hauled = 0, Weapon = 1, StuckIn = 7}""", env)
    u = env.UNITS[env.IDS[1]]
    assert f.soldier_state(u).held is True
    u.inventory[1].mode = 0
    assert f.soldier_state(u).held is False
    src = (ROOT / "lua" / "ai-feat-alarm.lua").read_text(encoding="utf-8")
    assert "if out.n == 0 then return out end" not in src


if __name__ == "__main__":
    finish()
