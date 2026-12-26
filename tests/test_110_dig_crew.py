"""(0.110 1.9) The digging crew (lua/ai-feat-dig_crew.lua, brain/features/f_dig_crew.py) and the one owner of a
stalled dig (brain/dig_owner.py), on the reports of run200 (24 Dec, 0.109.4: project 97, a store of 24 tiles
in reach, stood 62 days with two miners "kept").

    python tests/test_110_dig_crew.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402
from test_106_weres import own_labors_src  # noqa: E402

import planner  # noqa: E402,F401
import dig_owner as O  # noqa: E402
import features  # noqa: E402
from features import f_dig_crew as F  # noqa: E402
from planner import Memory, record  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, Proposal, abs_tick  # noqa: E402
from types import SimpleNamespace  # noqa: E402

CFG = dict(PLANNER_CONFIG)
JOB = "x85 y193 z168: Dig, no worker (dessource, priority 2)"
STORE = {"id": 97, "kind": "storage", "phase": "dig",
         "dig": {"dug": 0, "total": 24, "digging": 0, "queued": 3, "stuck": 0, "marked": 0, "waiting": [JOB] * 3,
                 "reach": {"checked": 1, "reachable": 1, "tiles": 24}}}


def state(day=0, levels=(STORE,), crew=3, **kw):
    s = {"date": {"year": 257, "tick": 1200 + day * TICKS_PER_DAY}, "dwarves": {"total": 105},
         "stocks": {"drink": 1400, "prepared_meals": 1200}, "civ_alert": False,
         "labor": {"adults": 31, "picks": 16, "miners": 8, "dig": 77},
         "projects": {"open": [copy.deepcopy(p) for p in levels], "max_open": 3},
         "dig_crew": {"size": crew, "n": crew, "members": [{"id": 1, "job": "none"}], "smooth": 2793}}
    return dict(s, **kw)


def run(days, levels=lambda d: (STORE,), cfg=CFG, start=0, m=None, **kw):
    """The project rules' stall rule, then the feature, a cycle a day; every raise answered ok. [(day, proposal)], notes."""
    from planner_building_rooms import _dig_stall_rule
    m, got, last = m or Memory(), [], []
    for day in range(start, start + days):
        s = state(day, levels(day), **{k: v(day) if callable(v) else v for k, v in kw.items()})
        ps, notes = [], []
        m.ext.setdefault("dig_crew", {})
        _dig_stall_rule(s, m, cfg, s["projects"]["open"], ps, notes)
        F.crew_rule(s, SimpleNamespace(memory=m, cfg=cfg, now=abs_tick(s)), ps, notes)
        ps.append(Proposal("homes_dig", {"type": "start_project", "kind": "bedrooms"}, "more beds", 4))
        F.starts_filter(s, SimpleNamespace(memory=m, cfg=cfg, now=abs_tick(s)), ps, notes)
        record([(p, {"ok": True, "priority": p.action.get("priority"), "tiles": 24}) for p in ps], s, m)
        got += [(day, p) for p in ps]
        last = notes
    return got, last, m


def of(got, kind):
    return [(d, p) for d, p in got if p.action["type"] == kind]


@test("brain: the store of run200: raised twice in 62 days, not weekly; its cause named; site kept, nothing new begun meanwhile")
def _():
    got, notes, _m = run(62)
    raises = of(got, "prioritize_dig")
    assert [p.action["priority"] for _d, p in raises] == [2, 1], [(d, p.action) for d, p in raises]      # (old code: 8)
    assert all("miners" not in p.action for _d, p in raises)
    assert not of(got, "cancel_project")
    assert any("no miner takes one" in n and "2793 smoothing jobs" in n and "site is kept" in n for n in notes), notes
    starts = [d for d, _p in of(got, "start_project")]
    assert starts and max(starts) < 15, starts


@test("brain: out of every dwarf's reach: given up at 21 days, the spot kept off; no miner or an alarm: never for that")
def _():
    far = copy.deepcopy(STORE)
    far["dig"].update(reach={"checked": 24, "reachable": 0, "tiles": 24}, waiting=[JOB + ", beside ground the dwarves can't reach"])
    got, _n, _m = run(30, lambda d: (far,))
    c = of(got, "cancel_project")
    assert c and 21 <= c[0][0] <= 23 and c[0][1].action["unreached"] is True, c
    lab = {"adults": 31, "picks": 16, "miners": 0, "dig": 77}
    got, notes, _m = run(100, labor=lab)
    assert not of(got, "cancel_project") and any("nobody in the fort is a miner" in n for n in notes), notes
    got, _n, _m = run(100, lambda d: (far,), civ_alert=True)
    assert not of(got, "cancel_project")


@test("brain: warm or damp rock at every job: given up at 28 days; a level that gets its tiles is left alone")
def _():
    wet = copy.deepcopy(STORE)
    wet["dig"]["waiting"] = [JOB + ", damp (water or an aquifer beside it)"] * 3
    c = of(run(40, lambda d: (wet,))[0], "cancel_project")
    assert c and 28 <= c[0][0] <= 30, c

    def goes(d):
        p = copy.deepcopy(STORE)
        p["dig"]["dug"] = min(23, d // 3)
        return (p,)
    got, notes, _m = run(60, goes)
    assert not of(got, "cancel_project") and len(of(got, "prioritize_dig")) <= 2, of(got, "prioritize_dig")
    assert of(got, "start_project")[-1][0] == 59


@test("brain: the crew's size: tiles, a sixth of the hands, the picks, food; smaller only after a week; off sends it home")
def _():
    z = lambda was=3, **kw: F.size(state(**kw), CFG, was)  # noqa: E731
    lab = lambda **kw: dict({"adults": 31, "picks": 16, "miners": 8, "dig": 77}, **kw)  # noqa: E731
    assert z() == 4 and z(labor=lab(dig=300)) == 5 and z(labor=lab(dig=300, adults=60)) == 6
    assert z(labor=lab(adults=3)) == 0 and z(labor=lab(adults=6)) == 1 and z(labor=lab(adults=12)) == 2 and z(labor=lab(picks=1)) == 1
    assert z(stocks={"drink": 5, "prepared_meals": 900}) == 0
    assert z(labor={}) is None and z(_errors={"projects": "x"}) is None
    done = dict(copy.deepcopy(STORE), phase="furnish")
    got, _n, _m = run(12, lambda d: (done,), labor=lab(dig=0))
    assert [(d, p.action["size"]) for d, p in of(got, "dig_crew")] == [(7, 0)] or of(got, "dig_crew")[0][0] == 7
    ps = []
    F.off_rule(state(), None, ps, [])
    assert ps[0].action == {"type": "dig_crew", "size": 0}


@test("brain: the switch off: no owner, the old rules' own numbers; an older game script (no section): no crew asked, the raise keeps miners")
def _():
    off = dict(CFG, dig_crew_on=False)
    assert O.owns(STORE, CFG) and not O.owns(STORE, off) and not O.owns(dict(STORE, kind="well"), CFG)
    assert not O.on({})
    got, _n, _m = run(20, crew=None, dig_crew={})
    assert not of(got, "dig_crew") and any("miners" in p.action for _d, p in of(got, "prioritize_dig"))


@test("brain: plan() on the switch: the 56-day cancel and the sweep leave the store alone, the feature is loaded")
def _():
    features.load()
    assert "dig_crew" in features.FEATURES, features.ERRORS
    from planner_stuck import _skip
    row = {"kind": "project", "id": 97, "what": "storage", "state": "dig"}
    assert "own rule" in _skip(row, STORE, None, CFG) and not _skip(row, STORE, None, dict(CFG, dig_crew_on=False))


# --- the game's side -------------------------------------------------------------------

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None


def need():
    return LuaRuntime is not None


lua_test = make_test(before=need)

WORLD = r"""
OWN = function(env, src)
    local e = setmetatable({}, {__index = env})
    assert(load(src, 'own', 't', e))()
    return e.own_labors
end
local src, usrc = ...
G = {site = {}, tick = 1000, group = {}, jobs = {}, u = {}, gave = {}}
local LAB = {MINE = 1, PLANT = 2, BREWER = 3, COOK = 4, HAUL_FOOD = 5, DIAGNOSE = 6, STONECUTTER = 7}
local UL = {}
for k, v in pairs(LAB) do UL[k] = v; UL[v] = k end
local JT = {[1] = 'Dig', [2] = 'HarvestPlants', [3] = 'SmoothFloor', [4] = 'Sleep', [5] = 'CarveUpDownStaircase'}
local MODE = {[1] = 'EverybodyDoesThis', [2] = 'NobodyDoesThis', [3] = 'OnlySelectedDoesThis'}
local function vec(l)
    local t = {}
    for i, v in ipairs(l) do t[i - 1] = v end
    return setmetatable(t, {__len = function(s) local n = 0 while rawget(s, n) ~= nil do n = n + 1 end return n end,
        __index = {insert = function(s, at, v) for i = #s, at + 1, -1 do s[i] = s[i - 1] end s[at] = v end,
                   erase = function(s, at) local n = #s for i = at, n - 1 do s[i] = s[i + 1] end end}})
end
-- (DF's lists are read from 0 by ipairs there; here the lists of lists are plain)
G.details = {
    {name = 'Miners', icon = 0, flags = {mode = 3}, allowed_labors = {[1] = true}, assigned_units = vec{1, 2, 3}},
    {name = 'Planters', icon = 3, flags = {mode = 3}, allowed_labors = {[2] = true}, assigned_units = vec{1, 2, 5}},
    {name = 'Haulers', icon = 8, flags = {mode = 1}, allowed_labors = {[5] = true}, assigned_units = vec{}},
}
function G.recompute(u)              -- as DF: from the lists; one marked does not what everybody does
    local had = u.status.labors
    local l = {}
    for i = 1, 7 do l[i] = false end
    for _, d in ipairs(G.details) do
        local on = d.flags.mode == 1 and not u.flags4.only_do_assigned_jobs
        for i = 0, #d.assigned_units - 1 do if d.assigned_units[i] == u.id then on = true end end
        for k in pairs(d.allowed_labors) do l[k] = l[k] or on end
    end
    for _, k in ipairs{3, 4, 7} do l[k] = not u.flags4.only_do_assigned_jobs end     -- on no list: everybody's
    u.status.labors = l
end
for i = 1, 6 do
    G.u[i] = {id = i, mood = -1, military = {squad_id = -1}, flags1 = {}, flags4 = {only_do_assigned_jobs = false}, status = {labors = {}},
              job = {}, social_activities = {}, inventory = {i <= 3 and {item = {subtype = {skill_melee = 9}}} or nil}, pos = {i, 1, 1}}
    G.recompute(G.u[i])
end
local env = setmetatable({}, {__index = _G})
env.df = {unit_labor = UL, job_type = JT, job_skill = {MINING = 9, DIAGNOSE = 20, SURGERY = 21}, work_detail_mode = MODE,
          unit = {find = function(id) return G.u[id] end}}
env.dfhack = {units = {isAdult = function() return true end, isDead = function(u) return u.dead == true end,
    getNoblePositions = function() return {} end, getNominalSkill = function(u, s) return s == 9 and (u.skill or 0) or 0 end,
    setAutomaticProfessions = G.recompute}, df2utf = function(x) return x end}
local W = {MINER_KEEPS = {MINE = true, DIAGNOSE = true}, miners_free = function() G.freed = true return 0 end}
env.reqscript = function(n)
    if n == 'ai-util' then return {own_labors = OWN(env, usrc), site_get = function(k, d) return G.site[k] and G.copy(G.site[k]) or d end,
        site_put = function(k, v) if G.full then return false end G.site[k] = G.copy(v) return true end,
        citizens = function() return G.list() end, abs_tick = function() return G.tick end, name_of_raw = function(u) return 'u' .. u.id end} end
    if n == 'ai-werecells' then return W end
    if n == 'ai-status' then return {is_halted = function() return G.halted == true end} end
    if n == 'ai-threats' then return {were_cursed = function() return false end} end
    if n == 'ai-labor' then return {rec_member_ids = function() return {} end} end
    error(n)
end
function G.list() local o = {} for i = 1, 6 do if G.u[i] and not G.u[i].dead then table.insert(o, G.u[i]) end end return o end
function G.copy(v)      -- as JSON: string keys, no table both list and map
    if type(v) ~= 'table' then return v end
    local n, o = #v, {}
    for k, x in pairs(v) do
        assert(n == 0 or math.type(k) == 'integer', 'a list with a name in it')
        o[k] = G.copy(x)
    end
    return o
end
assert(load(src, 'crew', 't', env))()
E = env
E.GAME.details = function() return G.details end
E.GAME.alarm = function() return G.alarm == true end
E.GAME.group = function(x, y, z) return G.group[x .. ',' .. y .. ',' .. z] or 0 end
E.GAME.pos = function(u) return u.pos[1], u.pos[2], u.pos[3] end
E.GAME.priority = function(x, y, z) return G.pri and G.pri[x] or 4 end
E.GAME.jobs = function() local o = {} for _, j in ipairs(G.jobs) do if not j.held then table.insert(o, {job = j, x = j.x, y = j.y, z = 1, kind = 'Dig'}) end end return o, 2800 end
E.GAME.give = function(j, u) j.held = true u.job.current_job = {job_type = 1} table.insert(G.gave, u.id) return true end
function G.labs(i) local o = {} for l, on in ipairs(G.u[i].status.labors) do if on then table.insert(o, UL[l]) end end table.sort(o) return table.concat(o, ' ') end
function G.on(d, i) for k = 0, #G.details[d].assigned_units - 1 do if G.details[d].assigned_units[k] == i then return true end end return false end
"""


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD, (ROOT / "lua" / "ai-feat-dig_crew.lua").read_text(encoding="utf-8"), own_labors_src())
    return lua, lua.globals().G, lambda n: lua.eval(f"E.act({{size = {n}}})")


@lua_test("lua: two of the crew dig and do nothing else, also after the whole fort's labours are worked out anew; let go, all is as it was")
def _():
    lua, G, act = world()
    before = [G.labs(i) for i in range(1, 7)]
    r = act(2)
    assert r.ok and r.n == 2, dict(r)
    assert G.labs(1) == G.labs(2) == "MINE", (G.labs(1), G.labs(2))
    assert not G.on(2, 1) and G.on(2, 5) and G.on(1, 3)
    lua.execute("for _, u in ipairs(G.list()) do G.recompute(u) end")
    assert "PLANT" not in G.labs(1) and "HAUL_FOOD" not in G.labs(1)      # (the old mark: PLANT back at once)
    lua.execute("E.ensure()")
    assert lua.eval("E.section().n") == 2 and lua.eval("E.is_member(1)") and not lua.eval("E.is_member(3)")
    act(0)
    assert [G.labs(i) for i in range(1, 7)] == before and G.on(2, 1) and G.on(2, 2), [G.labs(i) for i in range(1, 7)]
    assert not lua.eval("E.is_member(1)") and lua.eval("E.section().size") == 0


@lua_test("lua: the last planter stays a planter; one drafted, hurt or dead is replaced; halted, all go and come again after")
def _():
    lua, G, act = world()
    lua.execute("G.details[2].assigned_units:erase(2); for _, u in ipairs(G.list()) do G.recompute(u) end")     # planters: 1 and 2 only
    act(3)
    ids = lambda: sorted(lua.eval("E.record().ids").values())  # noqa: E731
    assert len({1, 2} & set(ids())) == 1 and len(ids()) == 3, ids()
    lua.execute("G.u[3].military.squad_id = 7; E.ensure()")
    assert 3 not in ids() and len(ids()) == 3 and not G.u[3].flags4.only_do_assigned_jobs, ids()
    x = [i for i in ids() if i > 3][0]
    assert G.on(1, x) and G.labs(x) == "MINE"
    lua.execute("G.halted = true; E.ensure()")
    assert ids() == [] and not G.on(1, x) and not any(G.u[i].flags4.only_do_assigned_jobs for i in range(1, 7))
    lua.execute("G.halted = false; E.ensure()")
    assert len(ids()) == 3


@lua_test("lua: an idle one beside waiting digging is given the job of the highest priority; never across a gap, in an alarm, without a pick or at prayer")
def _():
    lua, G, act = world()
    lua.execute("""for x = 1, 9 do G.group[x .. ',1,1'] = 5 end
        G.jobs = {{id = 3, x = 3, y = 2}, {id = 8, x = 8, y = 2}, {id = 30, x = 30, y = 2}} G.pri = {[8] = 1}""")
    act(2)
    lua.execute("G.alarm = true; E.look()")
    assert len(G.gave) == 0
    lua.execute("G.alarm = false; G.u[1].social_activities = {1}; G.u[2].inventory = {}; E.look()")
    assert len(G.gave) == 0
    lua.execute("G.u[1].social_activities = {}; E.look()")
    assert list(G.gave.values()) == [1] and G.jobs[2].held and not G.jobs[1].held
    sec = lua.eval("E.section()")
    assert sec.reach == 2 and sec.waiting == 3 and sec.smooth == 2800 and sec.given == 1, dict(sec)
    assert sec.looks.all == 4 and sec.looks.need == 1, dict(sec.looks)


@lua_test("lua: a save that cannot be written marks nobody; a size out of bounds is refused")
def _():
    lua, G, act = world()
    lua.execute("G.full = true")
    assert not act(2).ok and not any(G.u[i].flags4.only_do_assigned_jobs for i in range(1, 7))
    assert act(9).rejected and lua.eval("E.act({size = 2, dry_run = true})").dry_run


@test("review 1: a level half dug that stops holds the ordinary starts for 84 days at most, and is given up after a year without a tile")
def _():
    half = copy.deepcopy(STORE)
    half["dig"].update(dug=12)
    got, _n, _m = run(int(CFG["slow_dig_days"]) + 3, lambda d: (half,))
    starts = {d for d, _p in of(got, "start_project")}
    assert 20 not in starts and 80 not in starts and 85 in starts, sorted(starts)[:20]
    c = of(got, "cancel_project")
    assert c and c[0][0] >= CFG["slow_dig_days"] and "unreached" not in c[0][1].action, c


@test("review 2: drink short and no crew yet: the miners kept by the old rule are still let go; with a crew one step does both")
def _():
    def ask(size):
        s = state(crew=size, stocks={"drink": 5, "prepared_meals": 5})
        m = Memory()
        m.ext["dig_crew"] = {}
        ps = [Proposal("free_miners", {"type": "free_miners"}, "short", 1)]
        F.crew_rule(s, SimpleNamespace(memory=m, cfg=CFG, now=abs_tick(s)), ps, [])
        return [p.action["type"] for p in ps]
    assert ask(0) == ["free_miners"] and ask(3) == ["dig_crew"]


@test("review 4: five inner tiles, or five damp ones, condemn no level: only every tile in reach being warm or damp does")
def _():
    def c(**dig):
        p = copy.deepcopy(STORE)
        p["dig"].update(queued=9, **dig)
        s = state(levels=(p,))
        return O.cause(s, CFG, s["projects"]["open"][0], set())[0]
    inner = [JOB + ", no open ground beside it, hidden"] * 5
    damp = [JOB + ", damp (water or an aquifer beside it)"] * 5
    assert c(waiting=inner) == "idle" and c(waiting=damp) == "idle"
    assert c(waiting=damp, rock={"checked": 9, "near": 6, "sound": 0, "tiles": 9}) == "stone"
    assert c(waiting=damp, rock={"checked": 7, "near": 6, "sound": 1, "tiles": 9}) == "idle"
    assert c(waiting=damp, rock={"checked": 9, "near": 6, "sound": 0, "tiles": 99, "partial": True}) == "idle"
    assert c(waiting=inner, rock={"checked": 9, "near": 0, "sound": 0, "tiles": 9}) == "idle"


@test("review 5: thirty days without a job are not the damp rock's; an alarm stops its clock, it does not start it anew")
def _():
    no_job, wet = copy.deepcopy(STORE), copy.deepcopy(STORE)
    no_job["dig"].update(queued=0, waiting=[])
    wet["dig"]["waiting"] = [JOB + ", damp (water or an aquifer beside it)"] * 3
    got = run(75, lambda d: (no_job if d < 30 else wet,), civ_alert=lambda d: 40 <= d < 50)[0]
    c = of(got, "cancel_project")
    assert c and 67 <= c[0][0] <= 71, c


@test("an urgent level finds no place at all: the level that stands longest for want of hands gives way, its spot not blamed")
def _():
    lv = [dict(copy.deepcopy(STORE), id=i, started={"year": 256, "tick": 300000 + i}) for i in (90, 91, 92, 93, 94)]
    s, m = state(levels=lv), Memory()
    m.ext["dig_crew"] = {}

    def ends(urgent, most=3):
        t = copy.deepcopy(s)
        t["projects"]["max_open"] = most
        ps = [Proposal("tombs", {"type": "start_project", "kind": "tombs", "urgent": urgent}, "", 3)]
        O.settle(t, m, CFG, ps, [], 3)
        return [p.action for p in ps if p.action["type"] == "cancel_project"]
    from planner_slots import BRIDGE_URGENT_EXTRA as X
    assert ends(True, 5 - X) == [{"type": "cancel_project", "project_id": 90}], ends(True, 5 - X)
    assert ends(False, 5 - X) == [] and ends(True, 6 - X) == []


@lua_test("review 3: the miners' list switched off by the player: nobody is taken, nobody loses his work, and it is said")
def _():
    lua, G, act = world()
    lua.execute("G.details[1].flags.mode = 2; G.recompute_ = G.recompute; for _, u in ipairs(G.list()) do u.status.labors[1] = false end")
    lua.execute("""local r = G.recompute; E.GAME.recompute = function(u) r(u); u.status.labors[1] = false end""")
    before = [G.labs(i) for i in range(1, 7)]
    r = act(2)
    assert r.n == 0 and [G.labs(i) for i in range(1, 7)] == before, [G.labs(i) for i in range(1, 7)]
    assert not any(G.u[i].flags4.only_do_assigned_jobs for i in range(1, 7)) and G.on(2, 1)
    sec = lua.eval("E.section()")
    assert sec.n == 0 and sec.barred is True, dict(sec)


@lua_test("review 3: everybody mines: one marked for assigned work only is given the mining himself")
def _():
    lua, G, act = world()
    lua.execute("G.details[1].flags.mode = 1; for _, u in ipairs(G.list()) do G.recompute(u) end")
    lua.execute("""local r = G.recompute; E.GAME.recompute = function(u) r(u); if u.flags4.only_do_assigned_jobs then u.status.labors[1] = false end end""")
    assert act(2).n == 2 and lua.eval("E.section().n") == 2 and G.labs(1) == "MINE"


@lua_test("review 6: the crew sent home and the save fails: said so, nothing changed; saved, nobody comes back; one whose lists can't be written yet is tried again")
def _():
    lua, G, act = world()
    before = G.labs(1)
    act(2)
    lua.execute("G.full = true")
    r = act(0)
    assert not r.ok and "stands as it was" in r.error and G.labs(1) == "MINE", dict(r)
    lua.execute("""G.full = false; G.broken = true
        E.GAME.details = function() if G.broken then error('unread') end return G.details end""")
    assert act(0).ok
    assert G.labs(1) == "MINE"                                       # (not given back yet: still owed)
    lua.execute("G.broken = false; E.ensure()")
    assert G.labs(1) == before and lua.eval("E.record().back") is None, G.labs(1)


@lua_test("review 7: a job the game refuses, or throws at, gives way to the next one in the same look, and rests")
def _():
    lua, G, act = world()
    lua.execute("""for x = 1, 9 do G.group[x .. ',1,1'] = 5 end
        G.jobs = {{id = 3, x = 3, y = 2}, {id = 8, x = 8, y = 2}} G.pri = {[8] = 1}
        local give = E.GAME.give
        G.asked = {}
        E.GAME.give = function(j, u) table.insert(G.asked, j.id) if j.id == 8 then return G.lie or false end return give(j, u) end""")
    act(1)
    lua.execute("E.look()")
    assert list(G.asked.values()) == [8, 3] and list(G.gave.values()) == [1], list(G.asked.values())
    lua.execute("G.u[1].job.current_job = nil; G.jobs[1].held = false; E.look()")
    assert list(G.asked.values()) == [8, 3], "both rest"
    lua.execute("G.lie = true; G.tick = G.tick + 700; E.look()")
    assert list(G.asked.values()) == [8, 3, 8, 3] and lua.eval("E.section().given") == 2, "said ok, and he holds nothing: not given"


@lua_test("merged review 7: let go, a miner stays on the miners' list that was his, and leaves only the one the crew put him on")
def _():
    lua, G, act = world()
    lua.execute("""G.details[4] = {name = 'Diggers', icon = 9, flags = {mode = 3}, allowed_labors = {[1] = true}, assigned_units = G.details[3].assigned_units}
        G.details[3].assigned_units = setmetatable({}, getmetatable(G.details[1].assigned_units))""")
    act(1)
    assert G.on(1, 1) and G.on(4, 1)
    act(0)
    assert G.on(1, 1) and not G.on(4, 1) and "MINE" in G.labs(1), G.labs(1)


@test("merged review, loop 5: drink not counted is not drink enough: no miner kept; a standing crew goes home after three days of it, not at once")
def _():
    from dig_keepers import fed, free_miners
    for st in ({}, {"prepared_meals": 900}, {"drink": None, "prepared_meals": 900}):
        assert not fed(state(stocks=st), CFG), st
    ps = []
    free_miners(state(stocks={}, labor={"miners_now": [{"kept": True}]}), CFG, ps)
    assert [p.action["type"] for p in ps] == ["free_miners"]
    got, _n, _m = run(6, stocks=lambda d: {} if d >= 1 else {"drink": 1400, "prepared_meals": 1200})
    assert [d for d, p in of(got, "dig_crew") if p.action["size"] == 0][:1] == [4], [(d, p.action) for d, p in of(got, "dig_crew")]


@lua_test("r3: a labour that only another dwarf's list carries, or a list nobody uses, is given back to him who had it by hand")
def _():
    lua, G, act = world()
    # hauling: a list of others only; brewing: on a list switched off; mining: by hand, on no miners' list
    lua.execute("""G.details[3].flags.mode = 3
        G.details[4] = {name = 'Brewers', icon = 5, flags = {mode = 2}, allowed_labors = {[3] = true}, assigned_units = G.details[3].assigned_units}
        for _, u in ipairs(G.list()) do G.recompute(u) end
        G.details[1].assigned_units:erase(0)
        for i = 1, 6 do G.u[i].status.labors[5], G.u[i].status.labors[3] = i == 1, true end
        G.u[1].status.labors[1] = true; G.u[1].skill = 20""")
    before = G.labs(1)
    assert "HAUL_FOOD" in before and "BREWER" in before and "MINE" in before, before
    act(1)
    assert G.labs(1) == "MINE", G.labs(1)
    act(0)
    assert G.labs(1) == before and not G.on(1, 1), (G.labs(1), before)


@lua_test("r3: the last who can smelt or forge is not taken to dig")
def _():
    lua, G, act = world()
    lua.execute("""E.VITAL = {'PLANT', 'BREWER', 'COOK', 'STONECUTTER'}""")       # (the fake knows seven labours: one stands for the forge)
    src = (ROOT / "lua" / "ai-feat-dig_crew.lua").read_text(encoding="utf-8")
    assert all(f"'{n}'" in src.split("VITAL = {")[1].split("}")[0] for n in ("SMELT", "FORGE_WEAPON", "FORGE_ARMOR", "METAL_CRAFT"))
    lua.execute("for i = 2, 6 do G.u[i].status.labors[7] = false end; G.u[1].skill = 20")
    act(1)
    assert not lua.eval("E.is_member(1)") and lua.eval("E.section().n") == 1


@lua_test("r3: the miners' list switched off: nobody is tried day after day, a crew that stands goes home; on again: taken at once")
def _():
    lua, G, act = world()
    act(2)
    before = "PLANT"
    lua.execute("""G.details[1].flags.mode = 2; G.n = 0
        local r = E.GAME.recompute; E.GAME.recompute = function(u) G.n = G.n + 1; r(u) end
        local put = G.copy
        E.ensure()""")
    assert lua.eval("#E.record().ids") == 0 and before in G.labs(1) and not G.u[1].flags4.only_do_assigned_jobs
    n = G.n
    for _i in range(5):
        lua.execute("G.tick = G.tick + 1300; E.ensure()")
    assert G.n == n and lua.eval("E.section().barred") is True, (G.n, n)      # (old: one drafted, stripped and freed each day)
    lua.execute("G.details[1].flags.mode = 3; E.ensure()")
    assert lua.eval("E.section().n") == 2 and lua.eval("E.section().barred") is None


@lua_test("r3: the game gives the one taken no mining labour: tried again after a day, then two, four")
def _():
    lua, G, act = world()
    lua.execute("""G.n = 0
        E.GAME.recompute = function(u) if u.flags4.only_do_assigned_jobs then G.n = G.n + 1 end end
        local real = E.GAME.details
        for i = 1, 6 do G.u[i].status = {labors = setmetatable({}, {__index = {false, true, true, true, true, false, true}, __newindex = function(t, k, v) if k ~= 1 then rawset(t, k, v) end end,
            __ipairs = nil})} end""")
    act(1)
    days = []
    for d in range(1, 17):
        n = G.n
        lua.execute("G.tick = G.tick + 1200; E.ensure()")
        if G.n > n:
            days.append(d)
    assert days == [1, 3, 7, 15], days


@lua_test("r3: the whole job list is not walked at each look for an idle one with no pick, nor in an alarm")
def _():
    lua, G, act = world()
    lua.execute("local j = E.GAME.jobs; G.n = 0; E.GAME.jobs = function() G.n = G.n + 1 return j() end")
    act(1)
    lua.execute("G.u[1].inventory = {}; E.look(); E.look(); E.look()")
    assert G.n == 1, G.n
    lua.execute("G.u[1].inventory = {{item = {subtype = {skill_melee = 9}}}}; G.alarm = true; E.look(); E.look()")
    assert G.n == 1, G.n
    lua.execute("G.alarm = false; E.look(); E.look()")
    assert G.n == 3, G.n


@test("r3: a level given up and taken up again (a landmark's) starts its clock anew; one from before this book keeps its own")
def _():
    m = Memory()
    m.ext["dig_crew"] = {}
    m.dig_seen = {"97": {"dug": 0, "tick": 1200, "raised_ok": 1300, "raised_pri": 1}}
    s = state(day=60)
    now = abs_tick(s)
    base = {"year": 257, "tick": s["date"]["tick"]}
    s["projects"]["open"][0]["started"] = base
    assert O.book(s, m, CFG) == {}, "taken up today"
    m.ext["dig_crew"] = {}
    s["projects"]["open"][0]["started"] = {"year": 257, "tick": s["date"]["tick"] - 30 * TICKS_PER_DAY}
    assert O.book(s, m, CFG)[97]["days"] == 30
    from features import f_showpieces as SP
    SP._record({"type": "landmark_resume", "landmark_id": 4}, {"ok": True, "project_ids": [97]}, m, now)
    assert "97" not in m.dig_seen


@test("r3: nobody can be made a miner: said")
def _():
    m, s, notes = Memory(), state(), []
    m.ext["dig_crew"] = {}
    s["dig_crew"].update(barred=True, n=0)
    F.crew_rule(s, SimpleNamespace(memory=m, cfg=CFG, now=abs_tick(s)), [], notes)
    assert any("no work detail for mining" in n for n in notes), notes


if __name__ == "__main__":
    sys.exit(finish())
