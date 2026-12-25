"""(0.106 weres) Werebeasts held by rock, by the game's own clock.

F, 5 Dec: one bite, 13 dead; the jail's door held nobody, the drawbridge cells
came 173 days after they were ordered, and the soldiers sent at each beast were
bitten in turn. Checked here:
  - the moon by formula against the 124 season reports and the logged arrivals;
  - the walled cell and its watcher (lua/ai-feat-weres.lua) in a small world of
    rock, a corridor, dwarves, diggers and a mason: F's outbreak replayed, a year
    with a mother and her baby, and every way it can go wrong;
  - moon_cell with a mother and her baby (real ai-threats);
  - the planner: slots, the window, who is sent at a beast (F's real squads).

    python tests/test_106_weres.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402

import planner_moon as PM  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_core import Proposal  # noqa: E402
import test_threats  # noqa: E402,F401  (its fort and its game; it turns the switch off for its own old cases)
PLANNER_CONFIG["weres_on"] = True

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

LUA_DIR = ROOT / "lua"
DATA = json.loads((ROOT / "tests" / "fixtures" / "f106" / "weres.json").read_text(encoding="utf-8"))
F_WINTER = ROOT / "tests" / "fixtures" / "f106" / "weres_f_252_winter.json"
YEAR = 403200


def start_of(phase: int) -> int:
    """The first tick (into the year) of a phase of the year's first moon."""
    return next(t for t in range(YEAR) if PM.phase_of_tick(t) == phase)


# ---- the moon ---------------------------------------------------------------------------------

@test("the moon by formula: 124 season reports of 5 Dec (at a phase's edge DF is one behind), 8 arrivals, F's changes")
def _():
    off = [(t, r) for _f, t, r in DATA["reports"] if PM.phase_of_tick(t) != r]
    assert len(DATA["reports"]) == 124 and len(off) == 17, len(off)
    for t, r in off:           # the edge: a few ticks earlier the formula gives DF's number
        assert (PM.phase_of_tick(t) - r) % 28 == 1 and PM.phase_of_tick((t - 1) % YEAR) == r, (t, r)
    for t in DATA["arrivals"]:
        assert PM.phase_of_tick(t) == 27 and PM.phase_of_tick(t - 60) == 26, t
    for _n, _c, changes in DATA["f_cursed"]:
        for t in changes:
            assert PM.phase_of_tick(t % YEAR) in (27, 0), t


@test("phase_now: the formula; DF's number when they are far apart; unread: None, and nobody is in or out for it")
def _():
    assert PM.phase_now({"date": {"tick": 309290}, "threats": {"were": {"moon_phase": 26}}}) == 27
    assert PM.phase_now({"date": {"tick": 0}, "threats": {"were": {"moon_phase": 14}}}) == 14
    assert PM.phase_now({"threats": {"were": {"moon_phase": 5}}}) == 5
    assert PM.phase_now({}) is None and PM.in_danger(None) is None
    st = PM.moon_state({}, {})
    assert not (st["due"] or st["past"] or st["close"]), st
    assert [p for p in range(28) if PM.in_danger(p)] == [0, 1, 26, 27]


# ---- the world ---------------------------------------------------------------------------------

WORLD = r"""
local feat, were, own = ...
local G = {t = 0, year = 252, tiles = {}, units = {}, jobs = {}, saved = {}, cit = {}, th = {cells = {}, digs = {}}, moon = {},
           writes = 0, why = nil, builders_inside = false, dig_after = 2400, wall_after = 1200, down_after = 1200, relocks = 0,
           reported = nil, buildings = {}, marked = {}}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
G.k = k
for x = 10, 60 do G.tiles[k(x, 50, 10)] = 'FLOOR' end          -- one corridor in solid rock
local e = setmetatable({G = G}, {__index = _G})
e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
e.df = {global = {cur_year = 252, cur_year_tick = 0, world = {units = {active = G.units}, world_data = {moon_phase = 0}},
                  plotinfo = {group_id = 1, burrows = {list = {}}}},
        unit = {find = function(id) return G.cit[id] end}, squad = {find = function() end},
        building = {find = function(id) return G.buildings[id] end},
        historical_entity = {find = function() return {squads = {}} end}}
e.dfhack = {isMapLoaded = function() return true end, df2utf = function(s) return s end,
    units = {isDead = function(u) return u.dead == true end, getReadableName = function(u) return u.name end,
             isBaby = function(u) return u.baby == true end, isNightCreature = function(u) return false end,
             isBloodsucker = function() return false end, isCitizen = function() return true end},
    job = {removeWorker = function(j) end}, military = {removeFromSquad = function(id) G.cit[id].military.squad_id = -1 return true end},
    maps = {getTileFlags = function(x, y, z) return {outside = false} end},
    buildings = {deconstruct = function() end},
    timeout = function(n, unit, fn) G.timers = G.timers or {}; table.insert(G.timers, {at = G.t + n, fn = fn}) return #G.timers end,
    timeout_active = function(id) return G.timers[id] and not G.timers[id].done end}
local UTIL = {site_get = function(key, d) return G.saved[key] or d end, site_put = function(key, v) G.saved[key] = v return true end,
    citizens = function() local o = {} for _, u in pairs(G.cit) do if not u.dead then table.insert(o, u) end end
                          table.sort(o, function(a, b) return a.id < b.id end) return o end,
    repath_summary = function() return {writes = G.writes, why = G.why} end,
    lock_door = function(b, on, why) b.door_flags.forbidden = on; G.writes = G.writes + 1; G.why = why; G.relocks = G.relocks + 1 return true, true end,
    fort_entity = function() return {squads = {}} end}
local OWN = setmetatable({}, {__index = e})
assert(load(own, 'own', 't', OWN))()
UTIL.own_labors = OWN.own_labors
local TH = {STATE_KEY = 'th'}
TH.were_cursed = function(u) return u.cursed == true end
TH.load_state = function() G.saved.th = G.saved.th or {cells = {}, digs = {}} return G.saved.th end
TH.drop_path = function(u) u.path_dropped = true end
TH.undo_cell = function(uid) G.undone = uid end
TH.cell_doors_held = function(c) return c.held ~= false end
TH.cell_has = function(c, u) return u.in_cell == true end
TH.moon_cell = function(ids, release) table.insert(G.moon, {t = G.t, release = release, ids = ids})
    if not release and G.jail then for _, id in ipairs(ids) do
        G.saved.th.cells[tostring(id)] = {kind = 'jail', locked = true, doors = {}} G.cit[id].in_cell = true end end
    if release then G.saved.th.cells = {} end
    return {ok = true, locked = {}, released = {}} end
local mods = {['ai-util'] = UTIL, ['ai-threats'] = TH, ['ai-status'] = {is_halted = function() return G.halted == true end},
    ['ai-overseer-settings'] = {load_settings = function() return {moon_cells = G.moon_cells} end}}
local W = setmetatable({}, {__index = e})
e.reqscript = function(n) local m = mods[n]; if not m then error('no ' .. n) end return m end
assert(load(were, 'ai-werecells', 't', W))()
mods['ai-werecells'] = W
W.shape_at = function(x, y, z) if G.unread then return nil end return G.tiles[k(x, y, z)] or 'WALL', G.tiles[k(x, y, z)] == nil end
-- walk groups: floor tiles joined through their 8 neighbours
W.walk_group = function(x, y, z)
    if G.tiles[k(x, y, z)] ~= 'FLOOR' then return nil end
    local seen, q, low = {[k(x, y, z)] = true}, {{x, y}}, nil
    while #q > 0 do
        local p = table.remove(q)
        local id = p[1] * 1000 + p[2]
        if not low or id < low then low = id end
        for dx = -1, 1 do for dy = -1, 1 do
            local kk = k(p[1] + dx, p[2] + dy, z)
            if not seen[kk] and G.tiles[kk] == 'FLOOR' then seen[kk] = true table.insert(q, {p[1] + dx, p[2] + dy}) end
        end end
    end
    return low
end
W.walk_at = function(x, y, z) return W.walk_group(x, y, z) ~= nil end
W.occupied = function(p) for _, u in pairs(G.cit) do if not u.dead and u.pos.x == p.x and u.pos.y == p.y and u.pos.z == p.z then return true end end return false end
W.projects = function() return {list = {{phase = 'done', z = 10, anchor = {x = 20, y = 50}}}} end
W.dig = function(cells, z) for _, c in ipairs(cells) do assert(c.text == 'd2' or c.text == 'd1') G.prio = c.text
    if not G.marked[k(c.x, c.y, z)] then G.marked[k(c.x, c.y, z)] = true; table.insert(G.jobs, {at = G.t + G.dig_after, what = 'dig', x = c.x, y = c.y, z = z}) end end return #cells end
local F = setmetatable({}, {__index = e})
assert(load(feat, 'ai-feat-weres', 't', F))()
mods['ai-feat-weres'] = F
F.GAME.tick = function() return G.year * 403200 + G.t end
F.GAME.year_tick = function() if G.no_moon then error('unread') end return G.t % 403200 end
F.GAME.reported_phase = function() if G.no_moon then error('unread') end return G.reported or math.floor((G.t % 403200) * 364 / 403200) % 28 end
F.GAME.teleport = function(u, p)
    if G.refuse and G.refuse(u, p) then return false end
    local from = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    u.pos = {x = p.x, y = p.y, z = p.z}
    for _, b in pairs(G.cit) do if b.carried == u.id then b.pos = {x = p.x, y = p.y, z = p.z} end end
    return true end
F.GAME.order_wall = function(p) G.planned = G.planned or {}; G.planned[k(p.x, p.y, p.z)] = {}
    table.insert(G.jobs, {at = G.t + G.wall_after, what = 'wall', x = p.x, y = p.y, z = p.z}) return true end
F.GAME.building = function(p) return (G.planned or {})[k(p.x, p.y, p.z)] end
F.GAME.remove_wall = function(p) if G.no_remove then return false end
    G.removals = (G.removals or 0) + 1
    table.insert(G.jobs, {at = G.t + G.down_after, what = 'down', x = p.x, y = p.y, z = p.z}) return true end
e.F, e.W, e.TH = F, W, TH
function G.unit(id, name, x, o)
    local u = {id = id, name = name, race = 1, enemy = {normal_race = -1}, opponent = {unit_id = -1}, pos = {x = x, y = 50, z = 10},
               flags1 = {caged = false, chained = false}, military = {squad_id = -1}, job = {}, counters2 = {thirst_timer = 0, hunger_timer = 0},
               body = {wounds = {}}, relationship_ids = {Mother = -1}}
    for kk, v in pairs(o or {}) do u[kk] = v end
    G.cit[id] = u; table.insert(G.units, u) return u end
-- the game runs to tick `to`, one step a hundred ticks: jobs done, timers fired, `each` called
function G.run(to, each)
    while G.t < to do
        G.t = math.min(to, G.t + 100)
        for i = #G.jobs, 1, -1 do
            local j = G.jobs[i]
            if G.t >= j.at then
                table.remove(G.jobs, i)
                if j.what == 'wall' then G.tiles[k(j.x, j.y, j.z)] = 'WALL_BUILT'; G.planned[k(j.x, j.y, j.z)] = nil
                    G.tiles[k(j.x, j.y, j.z)] = 'WALL'
                    if G.mason then local v; for _, r in pairs(F.load_state().vaults) do if r.door.x == j.x and r.door.y == j.y then v = r end end
                        G.mason.pos = {x = v.x, y = v.y, z = v.z} end
                else G.tiles[k(j.x, j.y, j.z)] = 'FLOOR' end
            end
        end
        for _, tm in ipairs(G.timers or {}) do if not tm.done and G.t >= tm.at then tm.done = true tm.fn() end end
        if each then each(G.t) end
    end
end
return e
"""


def own_labors_src():
    """The two functions of ai-util that say which labours are a dwarf's own."""
    s = (LUA_DIR / "ai-util.lua").read_text(encoding="utf-8")
    return s[s.index("function detail_gives"):s.index("local function list_of(vec)")]


class World:
    def __init__(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.E = self.lua.execute(WORLD, whole_src("ai-feat-weres.lua"),
                                  (LUA_DIR / "ai-werecells.lua").read_text(encoding="utf-8"), own_labors_src())
        self.G, self.F = self.E.G, self.E.F
        self.x("G.unit(1, 'Urist', 20)")

    def x(self, code, *a):
        return self.lua.execute("local E, a, b, c = ...; local G, F = E.G, E.F\n" + code, self.E, *a)

    def start(self, want=2, t=0):
        self.G.t = t
        self.F.on_load()
        r = self.F.act_vault(self.lua.table_from({"want": want}))
        assert r.ok, dict(r)

    def run(self, to, each=None):
        self.G.run(to, each)

    def state(self):
        return self.F.load_state()

    def log(self, what=None):
        return [(x.tick - 252 * YEAR if x.tick else None, x.what, x.text) for x in self.F.watch().log.values()
                if what is None or x.what == what]

    def held(self, uid):
        return bool(self.F.holds(uid, self.G.cit[uid]))

    def ready(self):
        return [v.phase for v in self.state().vaults.values()].count("ready")


@test("lua: a vault is dug, walled, ready: two rock tiles off a corridor, shut all round, DF's walk map apart; no slot, no part but a block")
def _():
    need_lua()
    w = World()
    w.start(2)
    w.run(9000)
    assert w.ready() == 2, w.log()
    for v in w.state().vaults.values():
        assert w.F.shut(v)[0] is True if isinstance(w.F.shut(v), tuple) else w.F.shut(v) is True
        assert (v.out.y, v.z) == (50, 10) and abs(v.y - 50) == 2, dict(v)
    # gone back to one tile open: no longer ready
    v = list(w.state().vaults.values())[0]
    w.G.tiles[f"{int(v.x) + 1},{int(v.y)},10"] = "FLOOR"
    w.run(9600)
    assert w.log("lost") and w.ready() == 1, w.log()
    w.run(20000)
    assert w.ready() == 2, w.log()                    # another dug in its place


@test("F's outbreak replayed: vaults ready months before the bite; Vabok in within a beat of the fight's end, held at each change; nobody loose")
def _():
    need_lua()
    w = World()
    # F had 20 dwarves on 6 Obsidian y251; here the wish comes at the start of y252
    w.start(2)
    ids, curse, changes = {}, {}, {}
    for i, (name, seen, ch) in enumerate(DATA["f_cursed"]):
        uid = 100 + i
        ids[uid], curse[uid], changes[uid] = name, seen, ch
        w.x("G.unit(a, b, c, {military = {squad_id = 210}})", uid, name, 15 + i)
    # Vabok was still in the fight when the curse was first read (17:58:41)
    w.x("G.cit[100].opponent.unit_id = 7686")
    loose, held, inside = [], [], {}

    def each(t):
        t = int(t)
        for uid, seen in curse.items():
            u = w.G.cit[uid]
            if t >= seen:
                u.cursed = True
            if t >= 279600:
                w.G.cit[100].opponent.unit_id = -1
            for c in changes[uid]:
                if c <= t < c + 100:
                    (held if w.held(uid) else loose).append((ids[uid], c))
                    u.enemy.normal_race, u.race = 1, 2
                if c + 1500 <= t < c + 1600:
                    u.enemy.normal_race, u.race = -1, 1
            now = w.state().inside[str(uid)] is not None
            if now != inside.get(uid, False):
                inside[uid] = now
                stays.append((ids[uid], "in" if now else "out", t, PM.phase_of_tick(t % YEAR)))
    stays = []
    w.run(279400, each)
    assert w.ready() == 2 and w.log("ready")[-1][0] < 20000, w.log()
    w.run(YEAR + 40000, each)
    assert not loose, (loose, w.log())
    assert len(held) == 7, held
    v = [s for s in stays if s[0] == "Vabok"]
    assert v[0][1] == "in" and v[0][2] <= 279800 and v[1][1:] == ("out", v[1][2], 2), v
    assert v[2][1] == "in" and v[2][3] == 26 and v[2][2] < 309290 - 1200, v
    # nobody inside outside the danger, nobody longer than four days, none in half the moon
    for a, b in zip(v[0::2], v[1::2]):
        assert b[2] - a[2] <= 4800, (a, b)
    assert not w.G.cit[100].military.squad_id != -1
    if "-v" in sys.argv:
        print(w.log("ready"), stays)


@test("a year, three cursed, one a mother with her baby in arms: in for all of phases 27 and 0, out in phase 2, alive, the baby with her")
def _():
    need_lua()
    w = World()
    w.start(2)
    w.run(12000)
    w.x("G.unit(4, 'Mother', 30, {cursed = true}); G.unit(5, 'Baby', 30, {baby = true, carried = 4, relationship_ids = {Mother = 4}})")
    w.x("G.unit(6, 'Two', 33, {cursed = true}); G.unit(7, 'Three', 36, {cursed = true, counters2 = {thirst_timer = 45000, hunger_timer = 0}})")
    bad, moons = [], set()

    def each(t):
        p = PM.phase_of_tick(int(t) % YEAR)
        for uid in (4, 6, 7):
            h = w.held(uid)
            if p in (27, 0) and t > 32000:
                moons.add(int(t) // 31015)
                if not h:
                    bad.append((uid, int(t), p, "loose"))
            if 3 <= p <= 25 and h:
                bad.append((uid, int(t), p, "still in"))
        m, b = w.G.cit[4], w.G.cit[5]
        if (m.pos.x, m.pos.y) != (b.pos.x, b.pos.y):
            bad.append(("baby", int(t)))
    w.run(YEAR - 100, each)
    assert not bad, bad[:5]
    assert len(moons) == 12, moons
    c = w.F.watch().counts
    assert c.put_in == c.let_out + 3 == 39 and c.refused == 0, dict(c)       # (the year ends in phase 27: in again)
    assert w.G.cit[7].counters2.thirst_timer == 0            # watered before the stay
    assert sorted(w.G.saved["th"].cells.keys()) == ["4", "6", "7"]


DANGER = 308000          # phase 26 of the moon F's Vabok changed in (27 from 309046); phase 2, the danger over, from 312369


def one_inside(w):
    w.start(1, 280400)
    w.x("G.unit(4, 'Cursed', 30, {cursed = true})")
    w.run(DANGER + 600)
    assert w.held(4), w.log()
    return w.G.cit[4]


@test("a move out refused: the wall is marked for removal at once and he is out by whichever works; the wall is built again after")
def _():
    need_lua()
    w = World()
    u = one_inside(w)
    out = {}
    w.x("G.refuse = function(u, p) return u.id == 4 end")
    w.run(312500)
    assert w.log("refused_out") and w.G.removals == 1, w.log()
    assert int(u.pos.y) != 50
    w.run(313800)                    # the wall is down: the way is open
    door = next(iter(w.state().vaults.values())).door
    assert w.G.tiles[f"{int(door.x)},{int(door.y)},10"] == "FLOOR"
    w.x("G.cit[4].pos = {x = 30, y = 50, z = 10}; G.refuse = nil")         # he walks out
    w.run(320000)
    assert w.log("out") and not list(w.state().inside.keys()), w.log()
    assert w.ready() >= 1, w.log()
    del out


@test("the map loaded again: outside the danger he is out at the first beat; in it he is checked and kept, his six days running on")
def _():
    need_lua()
    w = World()
    u = one_inside(w)
    tick = w.state().inside["4"].tick
    w.F.on_unload(); w.F.on_load(); w.F.on_load()
    w.run(DANGER + 1000)
    assert w.held(4) and w.state().inside["4"].tick == tick
    live = [t for t in w.G.timers.values() if not t.done]
    n0 = w.F.watch().beats
    w.run(DANGER + 2000)
    assert w.F.watch().beats - n0 == 10, (n0, w.F.watch().beats, len(live))     # one timer, not three
    # the record lost with him inside, in the danger: found and kept; outside it: let out
    w.x("F.load_state().inside['4'] = nil")
    w.run(DANGER + 2600)
    assert w.held(4) and w.log("adopted"), w.log()
    w.G.t = 330000
    w.F.on_load()
    w.run(330100)
    assert int(u.pos.y) == 50 and not list(w.state().inside.keys()), w.log()


@test("six days are the limit whatever the moon says (unread too), and he isn't walled in again at once")
def _():
    need_lua()
    w = World()
    u = one_inside(w)
    t0 = int(w.state().inside["4"].tick) - 252 * YEAR
    w.G.no_moon = True
    w.run(t0 + 7100)
    assert w.held(4)
    w.run(t0 + 7300)
    assert int(u.pos.y) == 50 and "the time limit" in w.log("out")[-1][2], w.log()
    w.G.no_moon, w.G.reported = None, 27                 # a moon stuck at full
    w.run(t0 + 9000)
    assert int(u.pos.y) == 50, w.log()


@test("in beast form nobody is let out or put in; dead inside: the wall comes down for the burial")
def _():
    need_lua()
    w = World()
    u = one_inside(w)
    u.enemy.normal_race, u.race = 1, 2
    w.run(313000)
    assert w.held(4) and not w.log("out")
    r = w.F.act_open(w.lua.table_from({}))
    assert w.held(4) and len(r.kept) == 1 and "beast form" in r.kept[1], dict(r)
    assert not list(w.F.loose_beasts().values())          # held by rock: no loose beast, no squad
    u.dead = True
    w.run(313400)
    assert not list(w.state().inside.keys()) and w.G.removals == 1, w.log()


@test("halted: nobody put in, whoever is in comes out; the Rules switch off: the same; can't tell: nobody put in")
def _():
    need_lua()
    w = World()
    u = one_inside(w)
    w.G.halted = True
    w.run(312500)
    assert int(u.pos.y) == 50 and w.log("out"), w.log()
    w.run(341000)
    assert not w.held(4)                                       # phase 27, halted
    w.G.halted = None
    w.G.moon_cells = False
    w.run(341400)
    assert not w.held(4) and not list(w.F.watch().waiting.values())
    w.G.moon_cells = None
    w.run(341600)
    assert w.held(4), w.log()
    # switched off with him inside, the moon full: he stays till it is past
    w.G.moon_cells = False
    w.run(343000)
    assert w.held(4)
    w.run(343700)
    assert not w.held(4), w.log()


@test("the mason walled in by his own wall is put out; refused: that wall comes down")
def _():
    need_lua()
    w = World()
    w.x("G.mason = G.unit(9, 'Mason', 22)")
    w.start(1)
    w.run(6000)
    assert w.F.watch().error is None, w.F.watch().error
    assert w.log("builder") and int(w.G.cit[9].pos.y) == 50 and w.ready() == 1, w.log()
    w = World()
    w.x("G.mason = G.unit(9, 'Mason', 22); G.refuse = function(u) return u.id == 9 end")
    w.start(1)
    w.run(5000)
    assert w.log("wall_down") and w.G.removals >= 1, w.log()


@test("no vault ready: moon_cell is asked every beat of the danger till each is held, and lets them out after; in a fight: later")
def _():
    need_lua()
    w = World()
    w.G.dig_after = 10 ** 9
    w.start(1, 300000)
    w.x("G.unit(4, 'Cursed', 30, {cursed = true})")
    w.run(307000)
    assert not len(w.G.moon)                                # phase 25: not yet
    w.run(DANGER + 400)
    asked = [c for c in w.G.moon.values() if not c.release]
    assert len(asked) >= 3 and list(asked[0].ids.values()) == [4], len(asked)
    w.G.jail = True
    w.run(DANGER + 600)
    n = len(w.G.moon)
    w.run(DANGER + 1500)
    assert len(w.G.moon) == n                               # held: not asked again
    w.run(312800)
    assert [c for c in w.G.moon.values() if c.release] and not list(w.G.saved["th"].cells.keys())


@test("a jail's lock gone: logged with who wrote door flags since (nobody of ours), and locked again within a beat")
def _():
    need_lua()
    w = World()
    w.start(0, 308000)
    w.x("""G.unit(4, 'Vabok', 30, {cursed = true, in_cell = true})
        G.buildings[31] = {id = 31, door_flags = {forbidden = true, closed = false, taken_by_invaders = false,
                           used_by_intruder = false, operated_by_mechanisms = false}}
        E.TH.load_state().cells['4'] = {kind = 'jail', locked = true, doors = {31}, zone = 7}
        G.dig_after = 10 ^ 9; G.writes = 3""")
    w.run(308300)
    assert not w.log("lock_lost")
    w.x("G.buildings[31].door_flags.forbidden = false")          # the game, or another script
    w.run(308400)
    got = w.log("lock_lost")
    assert len(got) == 1 and "door 31 of Vabok (jail): unlocked" in got[0][2] and "not the AI" in got[0][2], got
    assert w.G.buildings[31].door_flags.forbidden is True and w.F.watch().counts.relocked == 1
    w.x("G.buildings[31].door_flags.forbidden = false; G.writes = G.writes + 1; G.why = 'cell'")
    w.run(308500)
    assert "the AI wrote 1 door flag(s), the last for cell" in w.log("lock_lost")[-1][2], w.log("lock_lost")


@test("the watcher failing five beats in a row, the danger over: walls down and everyone out from the save's record alone")
def _():
    need_lua()
    w = World()
    u = one_inside(w)
    w.x("F.GAME.citizens = function() error('broken') end; F.GAME.allowed = function() error('x') end")
    w.x("local p = F.phase_now; F.GAME.halted = function() error('x') end")
    w.x("local real = E.TH.load_state; F.GAME.find0 = F.GAME.find")
    w.run(313200)
    assert int(u.pos.y) == 50, (w.log(), w.F.watch().error)
    # with even the first look failing
    w = World()
    u = one_inside(w)
    w.x("local n = 0; local y = F.GAME.tick; local f = F.GAME.citizens; F.GAME.citizens = function() error('broken') end")
    w.x("E.TH.were_cursed = function() error('broken') end")
    w.run(313200)
    assert int(u.pos.y) == 50 and w.F.watch().counts.errors > 0, (w.log(), w.F.watch().error)


@test("whoever a werebeast hit or fought is watched for a moon, a vault counted for them; put in only once the curse shows")
def _():
    need_lua()
    w = World()
    w.start(0, 278000)
    w.x("""G.unit(50, 'Pena, Weregiraffe', 40, {race = 9, enemy = {normal_race = 1}})
        G.unit(4, 'Hit', 30, {body = {wounds = {{attacker_unit_id = 50}}}})""")
    w.run(278600)
    rep = w.F.report()
    assert list(rep.suspects.values()) == [4] and len(rep.loose) == 1, w.log()
    w.x("G.cit[50].dead = true")
    w.run(290000)
    assert w.ready() >= 1 and not w.held(4)
    w.run(DANGER + 500)
    assert not w.held(4)
    w.G.cit[4].cursed = True
    w.run(DANGER + 600)
    assert w.held(4) and not list(w.F.report().suspects.values())


@test("(0.106.2) B's bench, 23 Dec: sites in the strip by an open entrance only where there is no other; one cursed: dug first, into the shelter, one late not counted")
def _():
    need_lua()
    w = World()
    w.x("G.sheltered = 0; F.GAME.margin = function() return function(x) return x < 24 end end")
    w.x("F.GAME.to_shelter = function() G.sheltered = G.sheltered + 1 end")
    w.start(2)
    w.run(700)
    vs = list(w.state().vaults.values())
    assert len(vs) == 2 and all(v.x >= 24 and v.out.x >= 24 for v in vs), [(v.x, v.y) for v in vs]
    assert w.G.prio == "d2" and w.G.sheltered == 0
    w = World()                                      # nothing outside the strip: there after all
    w.x("F.GAME.margin = function() return function() return true end end")
    w.start(2)
    w.run(700)
    assert len(list(w.state().vaults.values())) == 2
    w = World()                                      # its strip unread: as before
    w.x("F.GAME.margin = function() error('x') end")
    w.start(2)
    w.run(700)
    assert len(list(w.state().vaults.values())) == 2
    # nobody can dig (the alarm): with someone cursed others are begun after two days, without none
    for cursed in (True, False):
        w = World()
        w.x("G.dig_after = 10 ^ 9; G.sheltered = 0; F.GAME.to_shelter = function() G.sheltered = G.sheltered + 1 end")
        w.start(2)
        if cursed:
            w.x("G.cit[1].cursed = true")
        w.run(2000)
        assert len(list(w.state().vaults.values())) == 2, w.log()
        w.run(3600)
        n = len(list(w.state().vaults.values()))
        assert (n > 2 and w.G.prio == "d1" and w.G.sheltered > 0) if cursed else n == 2, (cursed, n)


@test("the alarm's shelter takes the tiles of a vault still being made; the feature file's shape; sizes")
def _():
    need_lua()
    w = World()
    w.start(1)
    w.run(300)
    sets = list(w.F.open_tiles().values())
    assert len(sets) == 1 and len(sets[0]) == 3
    f = w.F.FEATURE
    assert f.name == "weres" and set(f.actions.keys()) == {"weres_watch", "were_vault", "vault_open"}
    assert list(f.pulse.values()) == ["werewatch"] and f.sections.werewatch is not None
    for a, bad in ((f.actions.weres_watch, {}), (f.actions.were_vault, {"want": 99}), (f.actions.were_vault, {})):
        assert a(w.lua.table_from(bad)).rejected
    n = w.state().want
    assert f.actions.were_vault(w.lua.table_from({"want": 5, "dry_run": True})).dry_run and w.state().want == n
    for n, lim in (("ai-feat-weres.lua", 60000), ("ai-threats-actions.lua", 60000), ("ai-threats.lua", 60000), ("ai-werecells.lua", 55000)):
        assert (LUA_DIR / n).stat().st_size < lim, n


@test("(review) nobody out at an unread or full moon: asked, failing beats, a curse no longer read; each one on his own six days")
def _():
    need_lua()
    w = World()
    one_inside(w)
    r = w.F.act_open(w.lua.table_from({}))
    assert r.rejected and w.held(4), dict(r)
    # one late, one just in: only the late one
    w.x("G.unit(5, 'Second', 32, {cursed = true})")
    w.run(DANGER + 800)
    assert w.held(5), w.log()
    w.x("local d = F.load_state(); d.inside['4'].tick = d.inside['4'].tick - 8000; F.save_state(d)")
    r = w.F.act_open(w.lua.table_from({}))
    assert len(r.released) == 1 and not w.held(4) and w.held(5), dict(r)
    # the moon unread
    w.G.no_moon = True
    assert w.F.act_open(w.lua.table_from({})).rejected
    w.x("G.cit[5].cursed = false; F.load_state().inside['5'] = F.load_state().inside['5']")
    w.run(DANGER + 1400)
    assert w.held(5), w.log()
    w.x("G.cit[5].cursed = true; F.GAME.citizens = function() error('broken') end")
    w.run(DANGER + 3000)
    assert w.held(5) and w.F.watch().fails >= 5, w.log()
    # the planner sees the failing beats, and his days still run out
    assert w.F.report().beat_age > 1000 and w.F.report().fails >= 5
    w.run(DANGER + 8500)
    assert not w.held(5) and int(w.G.cit[5].pos.y) == 50, w.log()


@test("(review) a baby's move refused: the mother stays held, the baby brought at a later beat, never to a beast")
def _():
    need_lua()
    for beast in (False, True):
        w = World()
        w.start(1, 280400)
        w.x("""G.unit(4, 'Mother', 30, {cursed = true}); G.unit(5, 'Baby', 30, {baby = true, relationship_ids = {Mother = 4}})
            G.refuse = function(u) return u.id == 5 end""")
        w.run(DANGER + 300)
        assert w.held(4) and int(w.G.cit[5].pos.y) == 50, w.log()
        w.x("G.refuse = nil")
        if beast:
            w.x("G.cit[4].enemy.normal_race, G.cit[4].race = 1, 2")
        w.run(DANGER + 600)
        assert (int(w.G.cit[5].pos.y) == 50) is beast and w.held(4), w.log()
        if not beast:
            w.run(312600)
            assert int(w.G.cit[5].pos.y) == 50 == int(w.G.cit[4].pos.y), w.log()


@test("(review) off stays off over a reload, and the watcher then opens no other cell; a bridge that couldn't come down is lowered later; walk map unread: not shut")
def _():
    need_lua()
    w = World()
    w.start(1, 280400)
    w.run(290000)
    w.F.act_watch(w.lua.table_from({"on": False}))
    w.F.on_unload(); w.F.on_load()
    w.x("G.unit(4, 'Cursed', 30, {cursed = true}); E.TH.load_state().cells['4'] = {kind = 'jail', locked = true, doors = {}}")
    w.run(DANGER + 500)
    assert not w.held(4)
    w.run(313000)
    assert not [c for c in w.G.moon.values() if c.release]
    w = World()
    w.start(1, 280400)
    w.run(307900)
    w.x("""G.unit(4, 'Cursed', 30, {cursed = true}); G.up = true; G.busy = true
        E.TH.load_state().cells['4'] = {kind = 'were', locked = true, zone = 'were:7:1', doors = {}}
        E.TH.undo_cell = function() return false end
        E.W.find = function(k) return k == 'were:7:1' and {key = k} or nil end
        E.W.set_raised = function(c, up) if G.busy then return false, 'someone near' end G.up = up return true, 'lowered' end""")
    w.run(DANGER + 600)
    assert w.held(4) and w.G.up is True and w.state().bridges["were:7:1"]
    w.G.busy = False
    w.run(DANGER + 1000)
    assert w.G.up is False and w.state().bridges["were:7:1"] is None
    w.x("local g = F.GAME.group; F.GAME.group = function(x, y, z) if y ~= 50 then return nil end return g(x, y, z) end")
    assert not w.held(4) and w.F.report().free == 0


def guard_world():
    """one_inside, with ai-werecells' last-resort let-out wired to the small world, called as the bridge's frame timer does."""
    w = World()
    u = one_inside(w)
    w.x("""local D = E.W.VAULT_DO
        D.tick, D.phase = F.GAME.tick, F.phase_now
        D.unit = function(id) return G.cit[id] end
        D.citizens = F.GAME.citizens
        D.teleport = function(u, p) return F.GAME.teleport(u, p) end
        D.remove = function(p) return F.GAME.remove_wall(p) end""")
    return w, u


def rescue(w, t):
    w.run(t)
    return w.E.W.vault_rescue()


@test("(cross) vaults and side cells planned side by side keep 3 tiles apart; an uncursed dwarf behind a bad vault's wall is put out, a cursed one goes to a good one")
def _():
    need_lua()
    w = World()
    w.start(6)
    w.run(1900)                                             # all still undug rock
    v = [(int(x.x), int(x.y)) for x in w.state().vaults.values()]
    assert len(v) >= 5 and all(max(abs(a[0] - b[0]), abs(a[1] - b[1])) > 2 for i, a in enumerate(v) for b in v[:i]), v
    w.x("E.TH.load_state().digs = {['dig:1'] = {x = 40, y = 52, z = 10}}")
    s = w.E.W.side_site(w.lua.table_from({"x": 40, "y": 50, "z": 10}), None)
    assert max(abs(s.x - 40), abs(s.y - 52)) > 2, dict(s)
    w = World()
    w.start(2, 300000)
    w.run(306000)
    keys = list(w.state().vaults.keys())
    w.x("local v = F.load_state().vaults[a]; v.phase, v.why = 'bad', 'x'; "
        "G.unit(8, 'Miner', 30).pos = {x = v.x, y = v.y, z = v.z}", keys[0])
    w.run(306400)
    assert int(w.G.cit[8].pos.y) == 50, w.log()
    w.x("local v = F.load_state().vaults[a]; G.unit(9, 'Cursed', 30, {cursed = true}).pos = {x = v.x, y = v.y, z = v.z}", keys[0])
    w.run(307900)
    w.x("local v = F.load_state().vaults[a]; G.cit[9].pos = {x = v.x, y = v.y, z = v.z}", keys[0])
    w.run(DANGER + 300)
    assert w.held(9) and w.state().inside["9"].key != keys[0], w.log()


@test("(cross) the watcher switched off with a jail it filled itself: still opened once the danger is over; cells it never filled stay the planner's")
def _():
    need_lua()
    w = World()
    w.G.dig_after, w.G.jail = 10 ** 9, True
    w.start(1, 300000)
    w.x("G.unit(4, 'Cursed', 30, {cursed = true})")
    w.run(DANGER + 300)
    assert w.G.saved["th"].cells["4"].kind == "jail"
    w.F.act_watch(w.lua.table_from({"on": False}))
    w.F.on_unload(); w.F.on_load()
    w.run(312300)
    assert not [c for c in w.G.moon.values() if c.release]
    w.run(313000)
    assert not list(w.G.saved["th"].cells.keys())
    assert len([c for c in w.G.moon.values() if c.release]) == 1 and w.state().legacy is None


@test("(cross) the watcher gone (its file missing, its timer dead) with someone walled in: out when the danger is over, or on day six; never at an unread or full moon")
def _():
    need_lua()
    w, u = guard_world()
    assert rescue(w, DANGER + 700) == 0 and w.held(4)           # its beats come: nothing to do
    w.F.on_unload()                                             # the feature taken out; no timer, no vault_open
    for t in (DANGER + 1500, 311000, 312300):
        assert rescue(w, t) == 0 and w.held(4), t
    assert rescue(w, 312500) == 1 and int(u.pos.y) == 50 and not list(w.state().inside.keys())
    assert not list(w.G.saved["th"].cells.keys())
    # the moon unread: only the six days
    w, u = guard_world()
    w.F.on_unload()
    w.G.no_moon = True
    assert rescue(w, DANGER + 7000) == 0 and w.held(4)
    assert rescue(w, DANGER + 7400) == 1 and int(u.pos.y) == 50
    # in beast form: kept, then out once changed back
    w, u = guard_world()
    w.F.on_unload()
    u.enemy.normal_race, u.race = 1, 2
    assert rescue(w, DANGER + 9000) == 0 and int(u.pos.y) != 50
    u.enemy.normal_race, u.race = -1, 1
    assert rescue(w, DANGER + 9100) == 1


@test("(cross) the watcher gone and the move refused: the wall marked for removal; a mason or a cursed dwarf in there unrecorded is not forgotten")
def _():
    need_lua()
    w, u = guard_world()
    w.F.on_unload()
    w.x("G.refuse = function() return true end")
    assert rescue(w, 312500) == 0 and w.G.removals == 1
    assert rescue(w, 312700) == 0 and w.G.removals == 1        # the job is on its way
    w.x("G.refuse = nil")
    assert rescue(w, 312900) == 1 and int(u.pos.y) == 50
    w, u = guard_world()
    w.F.on_unload()
    w.x("F.load_state().inside['4'] = nil")
    assert rescue(w, DANGER + 900) == 0 and w.state().inside["4"] is not None     # cursed, the danger on: recorded
    w.x("F.load_state().inside['4'] = nil; G.cit[4].cursed = false; G.cit[4].syndromes = {active = {}}")
    assert rescue(w, DANGER + 1000) == 1 and int(u.pos.y) == 50                  # a mason: out at once


@test("(cross) the record can't be saved, or doesn't read back: nobody goes in; a timer that fails to start is an error, and ensure starts it")
def _():
    need_lua()
    for how in ("function() return false, 'disk' end", "function() return true end"):
        w = World()
        w.start(1, 280400)
        w.run(300000)
        w.x("G.unit(4, 'Cursed', 30, {cursed = true, military = {squad_id = 7}})")
        # (a store that hands out copies, as DFHack's does)
        w.x("""local U = E.reqscript('ai-util'); local get = U.site_get
            local function copy(v) if type(v) ~= 'table' then return v end local o = {} for k, x in pairs(v) do o[k] = copy(x) end return o end
            U.site_get = function(k, d) return copy(get(k, d)) end; U.site_put = %s""" % how)
        w.run(DANGER + 300)
        assert int(w.G.cit[4].pos.y) == 50 and w.G.cit[4].military.squad_id == 7 and w.log("no_record"), w.log()
    w = World()
    w.x("G.real, E.dfhack.timeout = E.dfhack.timeout, function() return nil end")
    assert w.lua.eval("function(f) return (pcall(f)) end")(w.F.on_load) is False
    w.x("E.dfhack.timeout = G.real")
    assert not w.F.alive()
    w.F.ensure()
    assert w.F.alive()
    n = len(w.G.timers)
    w.F.ensure()
    assert len(w.G.timers) == n


# ---- the real ai-threats ------------------------------------------------------------------------

def real_threats():
    """The real ai-threats in test_threats' small game: a jail 77 (0-2,0-2,10) with door 31, the cursed Sibrek (4) at 1,30,10."""
    import test_threats as TT
    LUA, E = TT.LUA, TT.LUA.execute(TT.GAME, TT.SRC)
    LUA.execute("""local E = ...; local G = E.G
        E.df.tiletype = {attrs = setmetatable({}, {__index = function() return {shape = 'F'} end})}
        E.df.tiletype_shape = {F = 'FLOOR'}
        E.dfhack.maps.getTileType = function() return 1 end
        E.dfhack.maps.getWalkableGroup = function() return 1 end
        E.df.building_type.Civzone = 'Civzone'
        E.dfhack.job = {removeWorker = function(j) G.dropped = (G.dropped or 0) + 1 end}
        E.dfhack.units.teleport = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z}; G.moved = (G.moved or 0) + 1 return true end
        local shelter = {id = 5, name = 'AI shelter', units = {}}
        G.shelter = shelter
        local list = setmetatable({shelter}, {__index = {insert = function(self, _, b) rawset(self, #self + 1, b) end}})
        E.df.global.plotinfo.burrows = {list = list, next_id = 6}
        E.df.burrow = {new = function() return {units = {}} end}
        E.dfhack.burrows.isAssignedUnit = function(b, u) return b.units[u.id] == true end
        E.dfhack.burrows.setAssignedUnit = function(b, u, on) b.units = b.units or {}; b.units[u.id] = on or nil end
        local z = {id = 77, x1 = 0, y1 = 0, x2 = 2, y2 = 2, z = 10}
        table.insert(G.buildings, z)
        table.insert(E.df.global.world.buildings.other.ZONE_DUNGEON, z)
        local door = {id = 31, door_flags = {forbidden = false}, getType = function() return 'Door' end}
        table.insert(G.buildings, door)
        G.tiles['3,1,10'] = door; G.door = door""", E)
    LUA.execute("""local E = ...; local G = E.G
        G.units[4] = {id = 4, name = 'Sibrek', race = 1, enemy = {normal_race = -1}, pos = {x = 1, y = 30, z = 10},
                      opponent = {unit_id = -1}}""", E)
    return LUA, E


@test("lua: moon_cell: a cursed mother with her baby is locked in at the second call (it waited for ever); another dwarf still stops it")
def _():
    need_lua()
    LUA, E = real_threats()
    LUA.execute("""local E = ...; local G = E.G
        E.dfhack.units.isBaby = function(u) return u.baby == true end
        G.units[5] = {id = 5, name = 'Baby', race = 1, baby = true, relationship_ids = {Mother = 4}, enemy = {normal_race = -1},
                      pos = G.units[4].pos, opponent = {unit_id = -1}}
        G.citizens[1], G.citizens[2] = G.units[4], G.units[5]
        E.dfhack.units.teleport = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z}; G.units[5].pos = u.pos return true end""", E)
    opts = LUA.table_from({"move_in": True})
    E.moon_cell(LUA.table_from([4]), False, False, None, opts)
    r = E.moon_cell(LUA.table_from([4]), False, False, None, opts)
    assert len(r.locked) == 1 and E.G.door.door_flags.forbidden is True, dict(r)
    # not her baby: never locked in with her
    LUA, E = real_threats()
    LUA.execute("""local E = ...; local G = E.G
        E.dfhack.units.isBaby = function(u) return u.baby == true end
        G.units[5] = {id = 5, name = 'Other', race = 1, baby = true, relationship_ids = {Mother = 9}, enemy = {normal_race = -1},
                      pos = {x = 1, y = 1, z = 10}, opponent = {unit_id = -1}}
        G.citizens[1], G.citizens[2] = G.units[4], G.units[5]""", E)
    for _i in range(3):
        r = E.moon_cell(LUA.table_from([4]), False, False, None, LUA.table_from({"move_in": True}))
    assert not len(r.locked), dict(r)


@test("lua: a dwarf in a vault is the watcher's alone: no moon_cell call or release touches the record; it reads locked and sealed")
def _():
    need_lua()
    LUA, E = real_threats()
    LUA.execute("""local E = ...; local G = E.G
        local V = {holds = function(id) return id == 4 end, key_shut = function() return true end,
                   zone = function(k) return {id = k, x1 = 1, y1 = 30, x2 = 1, y2 = 30, z = 10} end}
        local rq = E.reqscript
        E.reqscript = function(n) if n == 'ai-feat-weres' then return V end return rq(n) end
        G.saved['ai-overseer/threats'] = {cells = {['4'] = {zone = 'vault:1,30,10', kind = 'vault', locked = true, doors = {}, tick = 0}}}""", E)
    for rel, ids in ((False, [4]), (False, []), (True, [])):
        E.moon_cell(LUA.table_from(ids), rel, False, None, LUA.table_from({"move_in": True, "all": rel}))
        c = E.G.saved["ai-overseer/threats"].cells["4"]
        assert c is not None and c.kind == "vault" and c.locked, (rel, ids)
    c, u = E.G.saved["ai-overseer/threats"].cells["4"], E.G.units[4]
    assert E.cell_doors_held(c) is True and E.cell_sealed(c, u) is True and E.cell_has(c, u) is True
    assert not E.cell_fallback(c)


@test("lua source: a cursed or changed dwarf gets no hospital bed; the guard's tile is steps back from the door")
def _():
    h = (LUA_DIR / "ai-health.lua").read_text(encoding="utf-8")
    assert "BED_BARS = {'cursed'," in h and "c.cursed = were_patient(u)" in h and "or were_patient(u) then goto next_pick" in h
    need_lua()
    import test_threats as TT
    E = TT.LUA.execute(TT.GAME, TT.SRC)
    TT.LUA.execute("local E = ...; E.dfhack.maps.getWalkableGroup = function(p) return (p.y == 5 and p.x >= 5 and p.x <= 20) and 1 or 0 end", E)
    p = E.guard_back(TT.LUA.table_from({"x": 5, "y": 5, "z": 1}), 4, 5)
    assert (p.x, p.y) == (8, 5), (p.x, p.y)


# ---- the planner ----------------------------------------------------------------------------------

class Ctx:
    def __init__(self, cfg=None, memory=None):
        self.cfg, self.memory, self.traits = dict(PLANNER_CONFIG, **(cfg or {})), memory or Memory(), {}


def fort(rows=(), tick=100000, ww=None, **kw):
    from test_threats import fort as base
    s = base({"were": {"list": list(rows), "changes": [], "moon_phase": PM.phase_of_tick(tick), "cells": kw.pop("cells", []),
                       "were_cells": {"n": 0, "built": 0, "coming": 0, "ready": 0, "free": 0, "unlinked": 0}}})
    s["date"] = dict(s.get("date") or {}, tick=tick)
    if ww is not None:
        s["werewatch"] = dict({"armed": True, "on": True, "beat_age": 60, "vaults": 0, "ready": 0, "free": 0, "want": 0, "inside": [], "waiting": []}, **ww)
    s.update(kw)
    return s


def moon(props):
    return [p.action for p in props if p.action.get("type") == "moon_cell"]


CURSED = {"id": 4, "name": "Vabok", "by_syndrome": True}


@test("no watcher: locked from two phases before phase 26 to 1 (was 8 before to 4 after), let out at phase 2 with no hold of seconds")
def _():
    locks, outs = [], []
    for ph in range(28):
        t = next(t for t in range(0, YEAR, 50) if PM.phase_of_tick(t) == ph) + 100
        got = moon(plan(fort([CURSED], t), Memory())[0])
        if any(not a.get("release") and not a.get("reserve") for a in got):
            locks.append(ph)
        m = Memory()
        m.switches = {"moon_cell": {"on": True, "at": 1000.0, "c": 0, "by": "rule"}}
        row = dict(CURSED, cell=True, locked=True)
        s = fort([row], t, cells=[{"unit_id": 4, "locked": True}], wall_time=1005.0)
        if any(a.get("release") for a in moon(plan(s, m)[0])):
            outs.append(ph)
    assert locks == [0, 1, 24, 25, 26, 27], locks
    assert outs == list(range(2, 24)), outs
    # DF's number far from the formula's (here 10 against 1): not sure of it, the let-out held as before
    m = Memory()
    m.switches = {"moon_cell": {"on": True, "at": 1000.0, "c": 0, "by": "rule"}}
    s = fort([dict(CURSED, cell=True, locked=True)], 250000, cells=[{"unit_id": 4, "locked": True}], wall_time=1005.0)
    s["threats"]["were"]["moon_phase"] = 10
    assert PM.phase_of_tick(250000) not in (9, 10, 11) and not any(a.get("release") for a in moon(plan(s, m)[0]))


@test("the watcher alive: no lock and no release from the planner; a vault free: no room taken; a stale or halted one: the planner's again")
def _():
    s = fort([CURSED], 308200, {"waiting": [{"id": 4, "name": "Vabok", "why": "in a fight"}]})
    props, notes = plan(s, Memory())
    assert not moon(props) and any("in a fight" in n for n in notes), notes
    for ww in ({"beat_age": 5000}, {"halted": True}, {"armed": False}, {"beat_age": None}, {"fails": 1}):
        assert moon(plan(fort([CURSED], 308200, ww), Memory())[0]), ww
    assert not moon(plan(fort([CURSED], 320000, {"free": 1, "ready": 1, "vaults": 1}), Memory())[0])
    old = dict(PLANNER_CONFIG, weres_one_system_on=False)            # (0.110: the vaults alone, tests/test_110_beasts_weres.py)
    assert not moon(plan(fort([CURSED], 320000, {"free": 0}), Memory())[0])
    assert moon(plan(fort([CURSED], 320000, {"free": 0}), Memory(), old)[0])[0].get("reserve") is True
    assert [p for p in plan(fort([CURSED, dict(CURSED, id=5)], 320000, {"free": 0, "vaults": 2, "rows": [{"phase": "wall", "days": 90}] * 2}),
                            Memory(), old)[0] if p.action.get("kind") == "were_cells"]          # stuck for months: no places
    levels = [p for p in plan(fort([CURSED], 320000, {"free": 1, "vaults": 2}), Memory())[0] if p.action.get("kind") == "were_cells"]
    assert not levels, levels


@test("the early cells: vaults at 20 dwarves in a settled fort, none asked twice; no watcher in the game: the level, urgent, whatever the slots hold")
def _():
    from features.f_weres import FEATURE
    rules = dict((fn.__name__, fn) for _st, fn in FEATURE["rules"])

    def ask(s, cfg=None):
        out, notes = [], []
        rules["vault_rule"](s, Ctx(cfg), out, notes)
        return [p.action for p in out]
    settled = {"dwarves": {"total": 80}}
    assert ask(fort(ww={}, **settled)) == [{"type": "were_vault", "want": 2}]
    assert not ask(fort(ww={"want": 2}, **settled)) and not ask(fort(ww={}, dwarves={"total": 12}))
    assert not ask(fort(**settled)) and not ask(fort(ww={}, **settled), {"weres_on": False})
    from planner_threats import were_cells_rule
    from planner_slots import cap_full_pass
    full = {"max_open": 2, "open": [{"id": i, "kind": "bedrooms", "phase": "dig"} for i in range(5)]}     # F, 1 Moonstone y252: 5 open of 2
    for ww, n in ((None, 1), ({}, 0), ({"no_site": True}, 1), ({"fails": 3}, 1)):
        s = fort(ww=ww, projects=full, **settled)
        props, notes = [], []
        were_cells_rule(s, dict(PLANNER_CONFIG, weres_one_system_on=False), s["threats"]["were"], [], {"moon_cells": True}, props, notes)
        assert len(props) == n and all(p.action.get("urgent") and p.priority <= 3 for p in props), (ww, props)
        cap_full_pass(s, props, notes)
        assert len(props) == n, notes
    old = [Proposal("build", {"type": "start_project", "kind": "bedrooms", "urgent": True}, "", 3)]
    cap_full_pass(s, old, [])
    assert not old


@test("the watcher off, stopped or late: switched as the config says; those inside let out by the planner; an older bridge: nothing")
def _():
    from features.f_weres import watch_rule

    def ask(s, cfg=None):
        out = []
        watch_rule(s, Ctx(cfg), out, [])
        return [(p.action["type"], p.action.get("on"), p.action.get("force")) for p in out]
    assert not ask(fort(ww={})) and not ask(fort())
    assert ask(fort(ww={"armed": False})) == [("weres_watch", True, None)]
    assert ask(fort(ww={}), {"weres_on": False}) == [("weres_watch", False, None)]
    row = {"id": 4, "ticks": 5000}
    assert not ask(fort(tick=308200, ww={"inside": [row]}))
    assert ask(fort(tick=320000, ww={"inside": [row], "beat_age": 9000})) == [("vault_open", None, None)]
    assert ask(fort(tick=308200, ww={"inside": [dict(row, ticks=8500)]})) == [("vault_open", None, None)]     # (never the player's force: the game judges each one)
    assert not ask(fort(tick=308200, ww={"inside": [dict(row, ticks=8500, changed=True)]}))
    # switched off, its timer dead, someone inside: started again; the planner's moon unread: the game's word, or the days
    off = {"weres_on": False}
    dead = {"on": False, "armed": False, "inside": [row]}
    assert ask(fort(tick=308200, ww=dead), off) == [("weres_watch", False, None)]
    assert not ask(fort(tick=308200, ww=dict(dead, inside=[])), off)

    def unread(**ww):
        s = fort(ww=dict(ww, beat_age=9000))
        s["date"].pop("tick")
        s["threats"]["were"].pop("moon_phase")
        return s
    assert ask(unread(inside=[row], danger=False)) == [("vault_open", None, None)] == ask(unread(inside=[dict(row, ticks=7200)]))
    assert not ask(unread(inside=[row])) and not ask(unread(inside=[dict(row, ticks=7199)]))


def f_fort(loose_outside, near=0):
    """F's own squads on 1 Moonstone y252 (its first winter with the curse) and Pena, the weregiraffe that bit Vabok."""
    s = json.loads(F_WINTER.read_text(encoding="utf-8"))
    s["others_on_map"]["threats"] = [{"id": 7686, "name": 'Pena Tolspibsa "Yeartangled", Weregiraffe Axeman', "transformed": True,
                                      "kinds": ["NightCreature"], "can_reach_dwarves": True}]
    s["werewatch"] = {"armed": True, "on": True, "beat_age": 20, "loose": [{"id": 7686, "outside": loose_outside, "near": near}]}
    return s


def sent(s, outdoors_cfg=None):
    from planner_military_weres import were_fight_filter
    props = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": [7686]}, "x", 0) for q in s["military"]["squads"]]
    notes = []
    were_fight_filter(s, dict(PLANNER_CONFIG), props, notes)
    return [p.action["squad_id"] for p in props], notes


@test("F's real squads: at the were in the open the recruits' squad 210 (1 of 8 in body armour, Vabok's) and the untrained 208 stay; bolts: crossbows only")
def _():
    s = f_fort(True)
    got, notes = sent(s)
    assert got == [181, 201], (got, notes)              # (201: crossbows without one bolt, armoured and trained: hand to hand)
    s["military"]["squads"][1]["power"]["ranged"] = 8
    assert sent(s)[0] == [201]
    assert sent(f_fort(False))[0] == [181, 201]         # indoors: the same, at once
    assert sent(f_fort(None))[0] == [181, 201]          # its place unread: as indoors


@test("nobody fit: outdoors nobody goes and it is said; indoors the half-armoured, else whoever there is; another target keeps the squad")
def _():
    s = f_fort(True)
    for q in s["military"]["squads"]:
        q["power"].update(armored=0)
    got, notes = sent(s)
    assert got == [] and "the gates and the alarm hold it off" in notes[0], notes
    s = f_fort(False)
    for q in s["military"]["squads"]:
        q["power"].update(armored=0, armed=4)
    assert len(sent(s)[0]) == 4
    s["military"]["squads"][2]["power"].update(armored=6, armed=6)
    assert sent(s)[0] == [208]
    from planner_military_weres import were_fight_filter
    s = f_fort(True)
    p = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 210, "kill": [7686, 9]}, "x", 0)]
    were_fight_filter(s, {}, p, [])
    assert p[0].action["kill"] == [9]
    # soldier by soldier: one green recruit in an armoured squad keeps it back
    s["werewatch"]["squads"] = [{"id": 181, "n": 10, "bare": 0, "unarmed": 0, "green": 1, "shooters": 0}]
    assert sent(s)[0] == [201]


@test("the guard at a door cell: crossbows first, the fit next, never recruits or bare skin")
def _():
    from planner_military_weres import guard_order
    s = f_fort(False)
    sq = s["military"]["squads"]
    assert [q["id"] for q in guard_order(s, sq)] == [181, 201]
    sq[1]["power"]["ranged"] = 8
    assert [q["id"] for q in guard_order(s, sq)] == [201, 181]


@test("the feature file: names, config keys, every rule runs on F's real report")
def _():
    from features.f_weres import FEATURE
    from types import SimpleNamespace
    assert FEATURE["name"] == "weres" and FEATURE["config"]["weres_on"] is True
    s = f_fort(True)
    for stage, fn in FEATURE["rules"]:
        assert stage in ("safety", "needs", "works", "late", "filter")
        fn(s, SimpleNamespace(cfg=dict(PLANNER_CONFIG), memory=Memory(), traits={}), [], [])
    json.dumps({k: v for k, v in FEATURE.items() if k not in ("rules", "journal", "off", "note_cycle")})


@test("(review) a beast in a courtyard, civilians near it (or not read): as indoors; half a count is no fitness; a squad still ordered at one changed back is called off")
def _():
    from planner_military_weres import were_fight_filter
    for near in (3, None):
        s = f_fort(True, near)
        for q in s["military"]["squads"]:
            q["power"].update(armored=0, armed=4)
        assert len(sent(s)[0]) == 4, near
    s = f_fort(True)
    s["werewatch"]["squads"] = [{"id": 210, "n": 8}]
    assert 210 not in sent(s)[0]
    s["military"]["squads"][3].update(ai_orders=1, kill_ids=[55, 7686], kill_spared=[55])
    p = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 210, "kill": [7686]}, "x", 0)]
    were_fight_filter(s, {}, p, [])
    assert [x.action for x in p] == [{"type": "squad_orders", "squad_id": 210, "clear": True}], p


@test("(review) moon cells switched off on the Rules tab: opened once the moon is past, not into it")
def _():
    row = dict(CURSED, cell=True, locked=True)
    for tick, out in ((309200, False), (320000, True)):
        s = fort([row], tick, cells=[{"unit_id": 4, "locked": True}], settings={"moon_cells": False})
        assert bool([a for a in moon(plan(s, Memory())[0]) if a.get("release")]) is out, tick


if __name__ == "__main__":
    finish()
