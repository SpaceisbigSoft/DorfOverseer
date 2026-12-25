"""(0.110, 3.3) Fixed smiths, masons, cooks and weavers; squads' turns at the benches: planner_bench_crew, ai-feat-bench_crew.

    python tests/test_110_orders_crew.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402,F401
import planner_bench_crew as C  # noqa: E402
from planner import note_cycle, record  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, Proposal  # noqa: E402

DAY = 1200
NONE = {"cook": 0, "smith": 0, "mason": 0, "weaver": 0}


def fort(day, jobs, want=None, civ=31, **more):
    """jobs: {labour: (jobs, working)}"""
    s = {"date": {"year": 257, "tick": day * DAY}, "bridge_version": "0.110.0", "dwarves": {"work_capable": civ, "total": 105},
         "labor": {"adults": civ}, "bench_crew": {"want": dict(NONE, **(want or {})), "members": []},
         "orders": [{"id": i, "by_ai": True, "active": True, "validated": True, "recipe": f"r{i}", "amount_left": 9, "amount_total": 9,
                     "jobs": {"n": n, "working": w, "labor": lab}} for i, (lab, (n, w)) in enumerate(jobs.items())],
         "military": {"gear": {"weapon_gaps": 0, "bars": {"IRON": 90}}}}
    s.update(more)
    return s


def crew(s, m, cfg=CFG):
    note_cycle(s, m, cfg)
    out = []
    C.crew_rule(s, NS(memory=m, cfg=cfg, traits={}, citizens=105), out, [])
    assert len(out) < 2
    return {k: v for k, v in out[0].action.items() if k in C.TRADES and v} if out else None


@test("brain: a forge job untaken two days gets a smith; many of them a second; none for a trade that keeps up")
def _():
    m = Memory()
    jobs = {"FORGE_WEAPON": (1, 0), "COOK": (1, 1)}
    assert crew(fort(100, jobs), m) is None and crew(fort(101, jobs), m) is None
    assert crew(fort(102, jobs), m) == {"smith": 1}
    assert crew(fort(103, jobs, {"smith": 1}), m) is None
    jobs = {"FORGE_WEAPON": (3, 0), "SMELT": (2, 0)}
    assert crew(fort(104, jobs, {"smith": 1}), m) == {"smith": 2}
    assert crew(fort(104, jobs, {"smith": 1}, civ=28), m) is None, "a small fort: one"


@test("brain: at most an eighth of the hands, the cook first, nobody in a small fort; the alarm changes nothing")
def _():
    m = Memory()
    jobs = {lab: (6, 0) for lab in ("COOK", "SMELT", "STONE_CARVER", "WEAVER")}
    note_cycle(fort(100, jobs), m)
    crew(fort(100, jobs), m)
    assert crew(fort(103, jobs), m) == {"cook": 1, "mason": 1, "weaver": 1}
    armed = {"military": {"gear": {"weapon_gaps": 3, "bars": {"IRON": 90}}}}
    assert crew(fort(103, jobs, **armed), m) == {"cook": 1, "smith": 1, "mason": 1}
    assert crew(fort(103, jobs, {"cook": 1, "mason": 1, "weaver": 1}, **armed), m) is None, "no swap for a bar more or less"
    assert crew(fort(103, jobs, civ=64), m) == {"cook": 2, "smith": 2, "mason": 2, "weaver": 2}
    assert crew(fort(103, jobs, civ=13), m) is None and crew(fort(103, jobs, {"cook": 1}, civ=11), m) == {}
    assert crew(fort(103, jobs, civ_alert=True), m) is None


@test("brain: one goes only when no job of the trade was there for a fortnight; an old bridge, a failed section, the switch off")
def _():
    m = Memory()
    for day in range(100, 114):
        assert crew(fort(day, {}, {"smith": 2}), m) is None, day
    assert crew(fort(114, {}, {"smith": 2}), m) == {"smith": 1} and crew(fort(115, {}, {"smith": 1}), m) is None
    m = Memory()
    for day in range(100, 130):         # it keeps up: somebody works at it, so it stays
        assert crew(fort(day, {"SMELT": (1, 1)}, {"smith": 1}), m) is None
    s = fort(140, {"SMELT": (9, 0)})
    del s["bench_crew"]
    assert crew(s, m) is None
    for k in ("orders_hands_on", "orders_crew_on"):
        assert crew(fort(140, {}, {"smith": 1}), Memory(), {**CFG, k: False}) == {} and crew(fort(140, {}), Memory(), {**CFG, k: False}) is None


def war(day=200, n=8, mil=100, waits=True, **more):
    squads = [{"id": i, "name": f"Squad {i}", "members": 8, "routine": "Constant training", "power": {"armed": 8}} for i in range(1, n + 1)]
    s = fort(day, {}, settings={"militarism": mil}, military={"squads": squads, "routines": ["Off duty", "Ready", "Constant training"],
                                                              "gear": {"weapon_gaps": 0, "bars": {}}})
    s["others_on_map"] = {}
    s["order_hands"] = {"luxury_waits": waits, "waiting": 25, "hands": 31}
    s.update(more)
    return s


def turn(s, m, mil=100, cfg=CFG):
    out = []
    C.turn_rule(s, NS(memory=m, cfg=cfg, traits={"militarism": mil}, citizens=105), out, [])
    return out


def army(n=8):
    m = Memory()
    m.squads_trained = list(range(1, n + 1))
    return m


@test("brain: one squad in four works a month in uniform, the longest at training first; back by the training's own rule")
def _():
    from planner_gear_train import train_rules
    m, s = army(), war()
    m.ext["gear"] = {"rest": {"1": 5, "2": 3}}
    m.ext["gear"]["rest"].update({str(i): 9 for i in range(3, 9)})
    out = turn(s, m)
    assert [p.action for p in out] == [{"type": "squad_routine", "squad_id": 2, "routine": "Ready"}], out
    record([(out[0], {"ok": True})], s, m)
    s = war(201)
    s["military"]["squads"][1]["routine"] = "Ready"
    assert [p.action["squad_id"] for p in turn(s, m)] == [1], "eight squads: two may"
    s["military"]["squads"][0]["routine"] = "Ready"
    assert not turn(s, m)

    def back(day):
        s = war(day)
        s["military"]["squads"][1]["routine"] = "Ready"
        out = []
        train_rules(s, m, CFG, {"train_squads": True}, {"militarism": 100}, 105, s["military"]["squads"], s["military"]["routines"], False, out)
        return [p.action["routine"] for p in out if p.action["squad_id"] == 2]
    assert back(202) == [] and back(229) == ["Constant training"]


@test("brain: no turn while the benches have their hands, under the alarm, after a danger, below Militarism 50, for a player's squad")
def _():
    assert not turn(war(waits=False), army()) and not turn(war(civ_alert=True), army()) and not turn(war(), army(), mil=40)
    assert not turn(war(), Memory()) and not turn(war(n=1), army(1))
    for k in ("orders_hands_on", "orders_turns_on"):
        assert not turn(war(), army(), cfg={**CFG, k: False})
    s = war()
    s["military"]["routines"].remove("Ready")
    assert not turn(s, army()), "off duty would take their weapons away"
    m = army()
    m.ext["gear"] = {"danger": {"tick": planner.abs_tick(war(196)), "why": "a siege"}}
    assert not turn(war(), m) and turn(war(210), m)
    s = war()
    for q in s["military"]["squads"]:
        q["routine"] = "Staggered training"
    assert not turn(s, army()), "the player's choice"
    s = war(n=3)
    for q in s["military"]["squads"][1:]:
        q["power"]["armed"] = 0
    assert [p.action["squad_id"] for p in turn(s, army(3))] != [1], "the one armed squad stays"


@test("brain: the measure: jobs untaken five days, of all at the benches")
def _():
    m = Memory()
    jobs = {"SMELT": (1, 0), "COOK": (3, 3)}
    note_cycle(fort(100, jobs), m)
    s = fort(104, jobs)
    note_cycle(s, m)
    assert s["order_hands"]["untaken_pct"] == 0
    s = fort(105, jobs)
    note_cycle(s, m)
    assert s["order_hands"]["untaken_pct"] == 25, s["order_hands"]


# --- the game's side ------------------------------------------------------------------------------

WORLD = r"""
local src = ...
G = {site = {}, tick = 100000, u = {}}
local NAMES = {'MINE', 'COOK', 'BREWER', 'PLANT', 'SMELT', 'FORGE_WEAPON', 'FORGE_ARMOR', 'HAUL_ITEM', 'STONE_CARVER', 'WEAVER', 'DIAGNOSE', 'STONECUTTER'}
local UL, SK = {}, {FORGE_WEAPON = 1, COOK = 2, CARVE_STONE = 3, WEAVING = 4}
for i, n in ipairs(NAMES) do UL[n] = i UL[i] = n end
G.details = {{flags = {mode = 1}, allowed_labors = {[UL.HAUL_ITEM] = true}, assigned_units = {}},
             {flags = {mode = 1}, allowed_labors = {[UL.PLANT] = true}, assigned_units = {}},
             {flags = {mode = 3}, allowed_labors = {[UL.MINE] = true}, assigned_units = {6}},
             {flags = {mode = 1}, allowed_labors = {[UL.STONECUTTER] = true}, assigned_units = {}}}
function G.recompute(u)                 -- as DF: one marked gets nothing that everybody does
    for l = 1, #NAMES do
        local listed, on = false, false
        for _, d in ipairs(G.details) do
            if d.allowed_labors[l] then
                listed = true
                if d.flags.mode == 1 and not u.flags4.only_do_assigned_jobs then on = true end
                for _, id in ipairs(d.assigned_units) do if id == u.id then on = true end end
            end
        end
        if not listed then on = not u.flags4.only_do_assigned_jobs end
        u.status.labors[l] = on
    end
end
for i = 1, 9 do
    G.u[i] = {id = i, mood = -1, military = {squad_id = i == 7 and 3 or -1}, flags1 = {}, flags4 = {only_do_assigned_jobs = i == 8},
              status = {labors = {}}, job = {}, social_activities = {}, occupations = {}, skill = {}}
    G.recompute(G.u[i])
end
G.u[3].skill[1], G.u[4].skill[1], G.u[5].skill[2], G.u[4].skill[2] = 9, 4, 8, 3
local env = setmetatable({}, {__index = _G})
env.df = {unit_labor = UL, job_skill = SK, job_type = {'ForgeWeapon'}, work_detail_mode = {'EverybodyDoesThis', 'NobodyDoesThis', 'OnlySelectedDoesThis'}}
env.dfhack = {units = {isAdult = function() return true end, isSane = function() return true end, isDead = function(u) return u.dead == true end,
    getNoblePositions = function(u) return u.id == 9 and {1} or {} end, getNominalSkill = function(u, s) return s and u.skill[s] or 0 end,
    setAutomaticProfessions = G.recompute}, df2utf = function(x) return x end, job = {getHolder = function() return {} end}}
function G.copy(v)
    if type(v) ~= 'table' then return v end
    local n, o = #v, {}
    for k, x in pairs(v) do assert(n == 0 or math.type(k) == 'integer', 'a list with a name in it') assert(n > 0 or type(k) == 'string', 'a hole') o[k] = G.copy(x) end
    return o
end
env.reqscript = function(n)
    if n == 'ai-util' then return {site_get = function(k, d) return G.site[k] and G.copy(G.site[k]) or d end,
        site_put = function(k, v) if G.full then return false end G.site[k] = G.copy(v) return true end,
        citizens = function() local o = {} for _, u in ipairs(G.u) do if not u.dead then table.insert(o, u) end end return o end,
        abs_tick = function() return G.tick end, name_of_raw = function(u) return 'u' .. u.id end} end
    if n == 'ai-status' then return {is_halted = function() return G.halted == true end} end
    if n == 'ai-threats' then return {were_cursed = function() return false end} end
    if n == 'ai-labor' then return {rec_member_ids = function() return G.rec or {} end} end
    if n == 'ai-feat-homes' then return {is_quiet = function(id) return id == G.quiet end} end
    error(n)
end
assert(load(src, 'crew', 't', env))()
E = env
E.GAME.details = function() return G.details end
E.GAME.unit = function(id) return G.u[id] and not G.u[id].dead and G.u[id] or nil end
function G.labs(i) local o = {} for l, on in ipairs(G.u[i].status.labors) do if on then table.insert(o, UL[l]) end end table.sort(o) return table.concat(o, ' ') end
function G.who() local o = {} for id, t in pairs(E.ids()) do table.insert(o, id .. t) end table.sort(o) return table.concat(o, ' ') end
"""
ALL = "BREWER COOK DIAGNOSE FORGE_ARMOR FORGE_WEAPON HAUL_ITEM PLANT SMELT STONECUTTER STONE_CARVER WEAVER"


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD, (ROOT / "lua" / "ai-feat-bench_crew.lua").read_text(encoding="utf-8"))
    g = lua.globals()
    return g.G, g.E, lambda **kw: g.E.act(lua.table_from(kw)), lua


@test("lua: the best smith and cook, his trade alone; not a miner, a soldier, a noble, one marked by you; all given back")
def _():
    G, E, act, _lua = world()
    r = act(smith=2, cook=1, dry_run=True)
    assert r.ok and G.who() == "" and not G.u[3].flags4.only_do_assigned_jobs
    r = act(smith=2, cook=1)
    assert r.ok and r.joined == 3 and G.who() == "3smith 4smith 5cook", G.who()
    assert G.labs(3) == "DIAGNOSE FORGE_ARMOR FORGE_WEAPON SMELT" or G.labs(3) == "FORGE_ARMOR FORGE_WEAPON SMELT", G.labs(3)
    assert G.labs(5) in ("BREWER COOK", "BREWER COOK DIAGNOSE") and G.labs(1) == ALL, (G.labs(5), G.labs(1))
    sec = E.section()
    assert sec.want.smith == 2 and len(list(sec.members)) == 3 and sec.members[1].trade == "smith"
    G.recompute(G.u[3])
    G.u[3].status.labors[8] = True                  # hauling back on him: the next look puts it right
    E.ensure()
    assert "HAUL" not in G.labs(3) and "FORGE_WEAPON" in G.labs(3)
    r = act(smith=1)
    assert r.let_go == 2 and G.who() == "3smith" and G.labs(5) == ALL and G.labs(4) == ALL
    assert act(smith=0).let_go == 1 and G.labs(3) == ALL and not G.u[3].flags4.only_do_assigned_jobs
    assert act(smith=0).rejected and act(smith=9).rejected
    assert G.u[8].flags4.only_do_assigned_jobs, "your own mark stays"


@test("lua: drafted, dead or freed by you: another takes his place; a halt sends all home; no save, nobody marked")
def _():
    G, E, act, _lua = world()
    act(smith=1)
    G.u[3].military.squad_id = 5
    E.ensure()
    assert G.who() == "4smith" and not G.u[3].flags4.only_do_assigned_jobs
    G.u[4].flags4.only_do_assigned_jobs = False     # you cleared the mark: not asked again for a month
    E.ensure()
    assert "4smith" not in G.who() and len(G.who().split()) == 1, G.who()
    G.halted = True
    E.ensure()
    assert G.who() == "" and all(not G.u[i].flags4.only_do_assigned_jobs for i in range(1, 8))
    G, E, act, _lua = world()
    G.full = True
    assert act(smith=1).ok is False and all(not G.u[i].flags4.only_do_assigned_jobs for i in range(1, 8))


@test("lua: never the last planter or brewer; not one on lighter days or in the recreation burrow; free() at once")
def _():
    G, E, act, _lua = world()
    for i in range(1, 10):
        G.u[i].status.labors[4] = i == 3            # only the best smith plants
    act(smith=1)
    assert G.who() == "4smith", G.who()
    assert E.free(4) is True and E.free(4) is False and G.labs(4) == ALL
    # ... nor later: every other planter gone, the smith goes back to the fields
    G, E, act, lua = world()
    act(smith=1)
    assert G.who() == "3smith" and "PLANT" not in G.labs(3)
    for i in (1, 2, 4, 5, 6, 7, 8, 9):
        G.u[i].status.labors[4] = False
    E.ensure()
    assert G.who() != "3smith" and "PLANT" in G.labs(3), (G.who(), G.labs(3))
    # a labour given to him alone, on a list of others: his again
    G, E, act, lua = world()
    lua.execute("G.details[5] = {flags = {mode = 3}, allowed_labors = {[11] = true}, assigned_units = {}}")
    act(smith=1)
    act(smith=0)
    assert "DIAGNOSE" in G.labs(3)
    G, E, act, lua = world()
    G.quiet, G.rec = 3, lua.table_from({4: True})
    act(smith=1)
    assert G.who() not in ("3smith", "4smith", ""), G.who()


@test("the draft and the labour rules know them (both files name the record)")
def _():
    for f, w in (("ai-military-draft", "ai-feat-bench_crew').ids()"), ("ai-labor", "'ai-overseer/bench-crew'"), ("ai-feat-homes", "bench_crew').free(id)")):
        assert w in (ROOT / "lua" / f"{f}.lua").read_text(encoding="utf-8"), f


if __name__ == "__main__":
    finish()
