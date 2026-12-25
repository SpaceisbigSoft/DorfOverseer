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
    wet["dig"]["waiting"] = [JOB + ", damp (water or an aquifer beside it)"]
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
    assert z(labor=lab(adults=6)) == 0 and z(labor=lab(adults=12)) == 2 and z(labor=lab(picks=1)) == 1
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
local src, wsrc = ...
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
    if n == 'ai-util' then return {site_get = function(k, d) return G.site[k] and G.copy(G.site[k]) or d end,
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
    lua.execute(WORLD, (ROOT / "lua" / "ai-feat-dig_crew.lua").read_text(encoding="utf-8"), "")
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
        G.jobs = {{x = 3, y = 2}, {x = 8, y = 2}, {x = 30, y = 2}} G.pri = {[8] = 1}""")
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


if __name__ == "__main__":
    sys.exit(finish())
