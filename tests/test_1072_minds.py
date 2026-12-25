"""(0.107.2 minds) What makes forts unhappy over the years: cloth for clothes, a blank slab
for every memorial order, lighter days for the most stressed (brain/planner_minds.py,
lua/ai-feat-homes.lua mind_quiet). On fort B's season reports of 5 Dec (f106/homes).

    python tests/test_1072_minds.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner  # noqa: E402,F401  (loads the features)
import features  # noqa: E402
import planner_minds as pm  # noqa: E402
import planner_society as PS  # noqa: E402
from order_check import order_gate  # noqa: E402
from planner import Memory, PLANNER_CONFIG, TICKS_PER_DAY, abs_tick, note_cycle, plan, select  # noqa: E402
from planner_core import Proposal, limit_exempt  # noqa: E402
from planner_industry_crafts import _cloth_rule  # noqa: E402

CFG = dict(PLANNER_CONFIG, health_people_places_on=False)      # (0.112) more places for the miserable: test_112_people_effect
OFF = dict(CFG, homes_minds=False)


def b(name: str) -> dict:
    p = ROOT / "tests" / "fixtures" / "f106" / "homes" / f"b-y{name}.json.gz"
    return json.loads(gzip.decompress(p.read_bytes()))


def mem() -> Memory:
    m = Memory()
    m.ext = {"homes": {}}
    return m


def days(s: dict, n: int) -> dict:
    s = copy.deepcopy(s)
    t = s["date"]["tick"] + n * TICKS_PER_DAY
    s["date"]["year"] += t // 403200
    s["date"]["tick"] = t % 403200
    return s


def recipes(props) -> list:
    return [p.action.get("recipe") or p.action.get("kind") for p in props]


@test("the feature carries the minds rules: their switches, classes and places outside the action limit")
def _():
    features.load()
    assert "homes" in features.FEATURES, features.ERRORS
    assert all(PLANNER_CONFIG[k] == v for k, v in pm.CONFIG.items())
    assert all(limit_exempt(r) for r in ("minds_quiet", "minds_slab", "minds_cloth", "minds_silk"))


# --- cloth -----------------------------------------------------------------------------------

@test("B, winter 253: 59 of 93 without trousers, 0 plant thread and 19 fibre plants: the plants are processed; the old rule asked a weave that was held for ever")
def _():
    s = b("253-winter")
    assert s["supplies"]["thread_kinds"]["plant"] == 0 and s["supplies"]["thread_plants"] == 19

    def ask(cfg):
        p: list = []
        _cloth_rule(s, cfg, 93, p)
        return p
    old, new = ask(OFF), ask(CFG)
    assert recipes(old) == ["weave_plant_cloth"], old
    assert "0 plant thread" in order_gate(old[0], s, Memory(), OFF, abs_tick(s))
    assert recipes(new) == ["process_plants"] and order_gate(new[0], s, Memory(), CFG, abs_tick(s)) is None
    s["supplies"]["thread_kinds"]["plant"] = 5
    assert recipes(ask(CFG)) == ["weave_plant_cloth"]
    del s["supplies"]["thread_kinds"]
    assert recipes(ask(CFG)) == recipes(ask(OFF)), "an older bridge: as before"


@test("the clothes' cloth goes outside the action limit while many lack clothes; not when few do, drink is short, or switched off")
def _():
    s = b("253-winter")

    def rule(st, cfg=CFG):
        p = [Proposal("cloth", {"type": "work_order", "recipe": "process_plants", "amount": 9}, "x", 5, True)]
        pm.cloth_first(st, cfg, 93, p)
        return p[0].rule
    assert rule(s) == "minds_cloth" and rule(s, OFF) == "cloth"
    few = copy.deepcopy(s)
    few["needs"]["clothing"]["without"] = {"shoes": 2, "legs": 3, "body": 1}
    assert rule(few) == "cloth"
    s["stocks"]["drink"] = 0
    assert rule(s) == "cloth", "the fibre plants are the still's too"


@test("silk thread that lies unused is woven for clothes")
def _():
    s = b("253-winter")

    def ask(cfg=CFG):
        p: list = []
        pm.silk_weave(s, cfg, 93, p)
        return [(x.rule, x.action["amount"]) for x in p]
    assert ask() == []
    s["supplies"]["thread_kinds"]["silk"] = 16
    assert ask() == [("minds_silk", 16)] and ask(OFF) == []


# --- the dead ---------------------------------------------------------------------------------

def slab_rules(s, m, cfg=CFG, before=()):
    p = list(before)
    pm.slabs(s, m, cfg, p)
    return p


@test("B, spring 254: two memorials ordered, 0 blanks, no order for one: made now, after three days straight on the bench before the blocks")
def _():
    s, m = b("254-spring"), mem()
    s["orders"], s["stone_use"]["usable"] = [], 15
    assert s["dead"]["memorials_wanted"] == 0 and s["dead"]["memorial_orders"] == 2 and s["supplies"]["slabs"] == 0
    p = slab_rules(s, m)
    assert [(x.rule, x.action["recipe"], x.action["amount"], x.priority) for x in p] == [("minds_slab", "stone_slab", 2, 2)]
    queued_ = days(s, 2)
    queued_["orders"] = [{"id": 1, "recipe": "stone_slab", "amount_left": 2, "by_ai": True}]
    assert slab_rules(queued_, m) == []
    late = slab_rules(days(queued_, 1), m)
    assert late[0].action == {"type": "bench_jobs", "kind": "slab", "count": 2, "make_room": True, "first": True}
    done = days(queued_, 2)
    done["supplies"]["slabs"] = 2
    assert slab_rules(done, m) == [] and "slab_since" not in m.ext["homes"]
    assert slab_rules(s, mem(), OFF) == []
    for k, v in (("memorial_orders_stale", 2), ("slabs", None)):
        t = copy.deepcopy(s)
        t["supplies"][k] = v
        assert slab_rules(t, mem()) == [], k
    s["stone_use"]["usable"] = 0
    assert slab_rules(s, mem()) == []


@test("B's ghost, winter 253: the whole planner orders the slabs though blocks have spoken for the stone; the old one held them")
def _():
    s = b("253-winter")
    s["stone_use"]["usable"] = 15
    s["tools"] = {"autoslab": True}               # (left out of the trimmed report)
    s["orders"] = [{"id": 9, "recipe": "stone_blocks", "amount_left": 65, "by_ai": True}]

    def slabs_out(cfg):
        m = Memory()
        note_cycle(s, m, cfg)
        props, _ = plan(s, m, cfg)
        allowed, held = select(props, s, m, cfg)
        return [p for p in allowed if p.action.get("recipe") == "stone_slab"], [h for h in held if "slab" in h]
    old, why = slabs_out(OFF)
    assert not old and any("claimed" in h for h in why), (old, why)
    new, _ = slabs_out(CFG)
    assert len(new) == 1 and new[0].rule == "minds_slab", new
    s["stone_use"]["usable"] = 1
    a = Proposal("minds_slab", {"type": "work_order", "recipe": "stone_slab", "amount": 3}, "x", 2, True)
    assert order_gate(a, s, Memory(), CFG, abs_tick(s)), "not more slabs than stones"


# --- the most stressed ------------------------------------------------------------------------

def quiet(s, m=None, cfg=CFG, n=92):
    p: list = []
    pm.quiet(s, m or mem(), cfg, n, p)
    return p


@test("B, summer 254: the miserable civilians nearest to breaking get lighter days, one a time, at most a twentieth; never a soldier or a child; released when switched off")
def _():
    s = b("254-summer")
    assert quiet(s) == [], "a bridge without the section"
    s["minds"] = {"list": []}
    first = quiet(s)[0]
    assert first.action == {"type": "mind_quiet", "unit_id": 17395, "max": 4} and first.priority == 2, first
    assert "year(s) to 50000" in first.reason
    s["minds"]["list"] = [{"id": 17395}]
    second = quiet(s)[0].action["unit_id"]
    assert second == 17256
    assert [x["id"] for x in pm.quiet_rows(s, CFG)][:2] == [17395, 17256]
    assert 17011 not in [x["id"] for x in pm.quiet_rows(s, CFG)], "Obok is a soldier: danger_release first"
    assert quiet(s, n=20) == [], "one at once in a fort of 20"
    s["minds"]["list"] = [{"id": i} for i in range(4)]
    assert quiet(s) == []
    assert quiet(s, cfg=OFF)[0].action == {"type": "mind_quiet", "release": True}
    s["minds"]["list"] = []
    assert quiet(s, cfg=OFF) == []
    s["needs"]["stressed"] = [dict(x, child=True) for x in s["needs"]["stressed"]]
    assert quiet(s) == []


@test("near the break point a very unhappy dwarf goes before a miserable one who has years; the action limit can't stop it")
def _():
    s = b("254-summer")
    s["minds"] = {"list": []}
    s["needs"]["stressed"] = [{"id": 1, "name": "A", "stress": "miserable", "longterm": 500},
                              {"id": 2, "name": "B", "stress": "very_unhappy", "longterm": 45000, "why": ["GhostHaunt 25"]},
                              {"id": 3, "name": "C", "stress": "very_unhappy", "longterm": 200},
                              {"id": 4, "name": "D", "stress": "unhappy", "longterm": 60000}]
    assert [x["id"] for x in pm.quiet_rows(s, CFG)] == [2, 1]
    assert "GhostHaunt 25" in quiet(s)[0].reason
    m = Memory()
    note_cycle(s, m, CFG)
    props, _ = plan(s, m, CFG)
    allowed, held = select(props, s, m, dict(CFG, max_actions_per_cycle=0))
    assert [p.action["unit_id"] for p in allowed if p.rule == "minds_quiet"] == [2], held


@test("C's Kosoth (very unhappy, long-term 7,064): the stress care sees to him; before, from 20,000 only")
def _():
    s = b("254-summer")
    s["needs"]["stressed"] = [{"id": 5, "name": "K", "stress": "very_unhappy", "longterm": 7064, "bedroom": False, "unmet": []}]
    s["noble_rooms"] = {"free": {"bedroom": 1}}
    s["dwarves"]["stress"] = {"very_unhappy": 1, "content": 90}
    s["insane"] = {"at_risk": []}

    def care(cfg):
        p: list = []
        PS._stress_cases(s, cfg, s["needs"]["stressed"], p, Memory())
        return [x.action["type"] for x in p]
    assert care(CFG) == ["give_room"] and care(OFF) == []


@test("the journal says how each stay ended")
def _():
    s = b("254-summer")
    s["minds"] = {"list": [], "ended": [{"id": 1, "why": "better", "cat0": 0, "cat": 3}]}
    assert pm.journal_line(s, mem(), CFG) == [{"quiet_ended": s["minds"]["ended"][0]}]


# --- the bridge -------------------------------------------------------------------------------

LUA = r"""
local units, store = {}, {}
local env = setmetatable({}, {__index = _G})
NOW = 1000000
local util = {site_get = function(k, d) return store[k] or d end, site_put = function(k, v) store[k] = v end,
              abs_tick = function() return NOW end,
              name_of_raw = function(u, conv) return conv('U' .. u.id) end}
env.reqscript = function(n) assert(n == 'ai-util', n) return util end
env.df = {unit = {find = function(i) return units[i] end}, unit_labor = {HAUL_BODY = 1, HAUL_REFUSE = 2, WEAVER = 3}}
env.dfhack = {df2utf = function(s) return s end,
  units = {isCitizen = function(u) return u.citizen ~= false end, getReadableName = function(u) return 'U' .. u.id end,
           isAdult = function(u) return not u.child end, isSane = function(u) return not u.mad end,
           getStressCategory = function(u) if u.cat == nil then error('unread') end return u.cat end,
           setAutomaticProfessions = function(u) u.again = (u.again or 0) + 1 end}}
function add(id, cat, lt, sq)
  units[id] = {id = id, cat = cat, mood = -1, military = {squad_id = sq or -1, squad_position = 1},
               flags4 = {only_do_assigned_jobs = false},
               status = {labors = {true, true, true}, current_soul = {personality = {longterm_stress = lt}}}}
  return units[id]
end
assert(load(SRC, 'ai-feat-homes', 't', env))()
return env, units, store
"""


@test("lua mind_quiet: the mark on, bodies and refuse off, his own work kept; all given back once better, a soldier or in a mood; refuses the rest")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    g = lua.globals()
    g.SRC = (ROOT / "lua" / "ai-feat-homes.lua").read_text(encoding="utf-8")
    env, units, store = lua.execute(LUA)

    def act(**kw):
        r = env.FEATURE.actions.mind_quiet(lua.table(**kw))
        return bool(r.ok), r.error

    def look():
        r = env.FEATURE.sections.minds()
        return [x.id for x in r.list.values()], [(x.id, x.why) for x in (r.ended or lua.table()).values()]
    for i, cat, sq in ((1, 0, -1), (2, 1, -1), (3, 2, -1), (4, 0, 7), (5, 0, -1), (6, 0, -1), (7, None, -1)):
        g.add(i, cat, 9000, sq)
    units[5].mood, units[6].child = 2, True
    assert act(unit_id=1, max=2, dry_run=True)[0] and units[1].flags4.only_do_assigned_jobs is False
    for i, why in ((3, "not very unhappy"), (4, "soldier"), (5, "mood"), (6, "sane adult"), (7, "not be read"), (99, "no such")):
        ok, err = act(unit_id=i, max=2)
        assert not ok and why in err, (i, err)
    assert act(unit_id=1, max=2)[0] and act(unit_id=2, max=2)[0] and env.is_quiet(1) and not env.is_quiet(3)
    assert "already" in act(unit_id=1, max=2)[1]
    u = units[1]
    assert u.flags4.only_do_assigned_jobs is True and list(u.status.labors.values()) == [False, False, True]
    g.add(8, 0, 1)
    assert "2 already" in act(unit_id=8, max=2)[1]
    u.status.labors[1] = True                       # the work details gave it back
    assert look() == ([1, 2], []) and u.status.labors[1] is False
    u.cat = 3
    assert look() == ([2], [(1, "better")])
    assert u.flags4.only_do_assigned_jobs is False and list(u.status.labors.values()) == [True, True, True]
    units[2].flags4.only_do_assigned_jobs = False     # you cleared the mark: yours
    assert look() == ([], [(2, "cleared")]) and "yourself" in act(unit_id=2, max=2)[1]
    g.NOW += 85 * 1200
    look()
    assert act(unit_id=2, max=2)[0]
    assert act(release=True)[0] and units[2].flags4.only_do_assigned_jobs is False and not act(release=True)[0]


@test("lua: one marked before by you or the haulers' rule keeps the mark after")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    g = lua.globals()
    g.SRC = (ROOT / "lua" / "ai-feat-homes.lua").read_text(encoding="utf-8")
    env, units, store = lua.execute(LUA)
    g.add(1, 0, 0).flags4.only_do_assigned_jobs = True
    assert env.FEATURE.actions.mind_quiet(lua.table(unit_id=1, max=1)).ok
    units[1].cat = 4
    env.FEATURE.sections.minds()
    assert units[1].flags4.only_do_assigned_jobs is True


@test("lua bench_jobs with `first`: the AI's unworked blocks make room for a memorial's slab, done first; without it they stay")
def _():
    need_lua()
    import test_bridge_memory as T
    from lua_modules_util import donow
    env = T.H.module()
    r = T.LUA.execute(r"""
    local env, df, dfhack, donow = ...
    env.reqscript = function(n) assert(n == 'ai-feat-donow', n) return donow end
    local JT = {ConstructSlab = 2, EngraveSlab = 3, ConstructBlocks = 4, ConstructDoor = 5}
    df.job_type = {}
    for k, v in pairs(JT) do df.job_type[k] = v; df.job_type[v] = k end
    df.workshop_type = {Masons = 5, [5] = 'Masons'}
    df.item_type, df.job_item_vector_id = {BOULDER = 1, WOOD = 2}, {BOULDER = 1, WOOD = 2}
    df.job_item = {new = function() return {flags3 = {}} end}
    local bench = {type = 5, id = 13, jobs = {}}
    function bench:getBuildStage() return 1 end
    function bench:getMaxBuildStage() return 1 end
    for i = 1, 10 do table.insert(bench.jobs, {job_type = i == 1 and 5 or 4, order_id = i == 2 and -1 or 40, worker = i == 3 and 7 or nil}) end
    df.global.world.buildings = {other = {WORKSHOP_ANY = {bench}}}
    df.global.world.manager_orders = {all = {{id = 40}}}
    env.ai_orders = function() return {ids = {['40'] = true}, by = {}} end
    dfhack.job = {
      getWorker = function(j) return j.worker and {id = j.worker} or nil end,
      removeJob = function(j)
        for i, x in ipairs(bench.jobs) do if x == j then table.remove(bench.jobs, i) return true end end
        return false end,
      createLinked = function() return {flags = {}, job_items = {elements = {insert = function() end}}, material_category = {}} end,
      assignToWorkshop = function(j, b) table.insert(b.jobs, j) end,
    }
    local plain = env.act_bench_jobs({kind = 'slab', count = 2, make_room = true})
    local r = env.act_bench_jobs({kind = 'slab', count = 2, make_room = true, first = true})
    local now, player, door, worked = 0, 0, 0, 0
    for _, j in ipairs(bench.jobs) do
      if j.job_type == 2 and j.flags.do_now then now = now + 1 end
      if j.order_id == -1 then player = player + 1 end
      if j.job_type == 5 then door = door + 1 end
      if j.worker then worked = worked + 1 end
    end
    return {plain = plain.ok == true, ok = r.ok, err = r.error, lifted = r.lifted, now = now, player = player, door = door, worked = worked, n = #bench.jobs}
    """, env, T.H.df, T.H.dfhack, donow(T.LUA))
    assert not r["plain"], dict(r)
    assert r["ok"] and r["lifted"] == 2 and r["now"] == 2 and r["n"] == 10, dict(r)
    assert (r["player"], r["door"], r["worked"]) == (1, 1, 1), dict(r)


@test("lua own_causes: a dwarf's own thoughts of the last 28 days that add stress, the worst first; one in lighter days stays out of the recreation burrow")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-society-needs.lua").read_text(encoding="utf-8")
    fn = src[src.index("function own_causes"):src.index("-- (0.104.157) The citizens' clothes: worn items")]
    lua = LuaRuntime(unpack_returned_tuples=True)
    got = lua.execute(r"""
    STRESS_DAYS = 28
    U = {abs_tick = function(y, t) if y then return y * 403200 + t end return 2 * 403200 + 50000 end}
    df = {unit_thought_type = {'GhostHaunt', 'NoShoes', 'Dining', 'Old'}}
    function emotion_divider(t) return t end
    """ + fn + r"""
    local function e(th, ty, st, y, k) return {thought = th, type = ty, strength = st, year = y or 2, year_tick = k or 45000} end
    return table.concat(own_causes({status = {current_soul = {personality = {emotions =
      {e(1, 4, 100), e(1, 4, 100), e(2, 8, 100), e(3, -2, 100), e(4, 1, 900, 1)}}}}}, 3), ',')
    """)
    assert got == "GhostHaunt 50,NoShoes 13", got
    burrows = (ROOT / "lua" / "ai-society-burrows.lua").read_text(encoding="utf-8")
    assert burrows.count("on_quiet(u)") == 3, "defined, asked before he goes in and while he is in"


if __name__ == "__main__":
    finish()
