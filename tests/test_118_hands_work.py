"""(0.118) Hands for the work, traced job by job in games 7 and 8: the one kitchen kept for the digger, the shrub marked anew
every week, the diggers sent to the harvest, and a measure that tells a bench nobody is at from a job in line.

    python tests/test_118_hands_work.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import planner  # noqa: E402,F401
import planner_labor as PL  # noqa: E402
import planner_order_hands as OH  # noqa: E402
import planner_welfare as PW  # noqa: E402
from features import f_dig_crew as F  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick  # noqa: E402
import test_110_dig_crew as DC  # noqa: E402
import test_k48_alarm_halt as K48  # noqa: E402
import test_labor as TL  # noqa: E402

CFG = dict(PLANNER_CONFIG)
lua_test = make_test(before=DC.need)


# --- the trainee cook -------------------------------------------------------------------------

def cook_state(crew=None, kitchens=1, cook=None, bench=()):
    s = DC.state()
    s["dwarves"] = {"total": 12}
    s["buildings"] = {"workshops": {"Kitchen": kitchens}, "by_type": {"Kitchen": kitchens}}
    s["order_desk"] = {"workshops": [{"id": i, "type": "Kitchen", "built": True} for i in range(kitchens)]}
    s["supplies"] = {"cooks": {"best": 0, "best_any": 0}, "good_meals": 0}
    s["needs"] = {"needs": {"EatGoodMeal": {"badly": 5}}}
    s["bench_crew"] = {"members": [{"id": 9, "trade": t} for t in bench]}
    s["welfare"] = {"cook": cook} if cook else {}
    return s


def due(s, cfg=CFG):
    old, PW._has_shop = PW._has_shop, lambda b, k: True
    try:
        return PW.cook_train_due(s, cfg, Memory())
    finally:
        PW._has_shop = old


@test("cook: a fort's one kitchen is kept for the bench crew's cook alone; with two kitchens, or the switch off, as before")
def _():
    assert due(cook_state()) == "" and due(cook_state(bench=("smith",))) == ""
    assert due(cook_state(bench=("cook",))) == "train" and due(cook_state(kitchens=2)) == "train"
    assert due(cook_state(), dict(CFG, cook_lone_kitchen_on=False)) == "train"


@test("cook: the trainee who digs now: the kitchen opens at once, not after a week of an untouched meal order")
def _():
    s = cook_state(cook={"unit": 3, "name": "Urist", "free": False, "crew": True})
    assert due(s) == "crew"
    ps, old = [], PW._has_shop
    PW._has_shop = lambda b, k: True
    try:
        PW._cook_rule(s, CFG, ps, Memory())
    finally:
        PW._has_shop = old
    assert ps[0].action == {"type": "train_cook", "release": True}, ps


@lua_test("cook, the game's side: never one of the digging crew (game 7: the only digger, in all six forts); the bench's cook first")
def _():
    lua, env, w = K48.welfare()
    for i, c in ((3, 1), (4, 0), (5, 0)):
        w.citizen(K48.T(lua, {"id": i, "nm": f"u{i}", "cook": c}))
    w.kitchen(50)
    lua.execute("""local e, w = ...
        local was = e.reqscript
        KEPT = {}
        e.reqscript = function(n)
            local r = was(n)
            if n == 'ai-labor' then return setmetatable({kept_miner_ids = function() return KEPT end}, {__index = r}) end
            return r
        end""", env, w)
    assert env.train_cook(False, False).unit_id == 3
    lua.execute("KEPT = {[3] = true}")
    c = env.report().cook
    assert c.free is False and c.crew is True
    assert env.train_cook(False, False).unit_id == 4
    w.site["ai-overseer/bench-crew"] = K48.T(lua, {"members": {"5": {"trade": "cook"}, "4": {"trade": "smith"}}})
    lua.execute("KEPT = {[3] = true, [4] = true, [5] = true}")
    assert env.train_cook(False, False).unit_id == 5 and env.report().cook.crew is None


# --- the shrubs -------------------------------------------------------------------------------

def gather_game(jobs, shrubs=((3, 3), (4, 4), (5, 5))):
    g = TL.game(TL.SEVEN, [], TL.DETAILS, shrubs=list(shrubs))
    g["lua"].globals().G = g["lua"].table_from({"env": g["env"], "jobs": g["lua"].table_from([g["lua"].table_from(j) for j in jobs])})
    g["lua"].execute("""
        local env = G.env
        env.df.job_type.GatherPlants, env.df.job_type[9] = 9, 'GatherPlants'
        env.df.job_type.attrs[9] = {labor = -1}
        env.df.global.world.buildings = {all = {}}
        env.df.general_ref_unit_workerst = {is_instance = function(_, r) return r.worker == true end}
        local head = env.df.global.world.jobs.list
        function G.link()
            local last = head
            last.next = nil
            for _, j in ipairs(G.jobs) do
                if not j.gone then
                    last.next = {item = j}
                    last = last.next
                end
            end
        end
        for i, j in ipairs(G.jobs) do
            j.id, j.job_type, j.flags, j.pos, j.reaction_name = i, 9, {}, {x = j.x, y = j.y, z = 10}, ''
            j.general_refs = j.w and {{worker = true}} or {}
        end
        env.dfhack.job.removeJob = function(j) j.gone = true G.link() return true end
        G.link()""")
    return g


@lua_test("shrubs: one whose job waits isn't marked again (DF takes the mark off when it makes the job); its second jobs are told and cancelled")
def _():
    g = gather_game([{"x": 3, "y": 3}, {"x": 3, "y": 3, "w": True}, {"x": 3, "y": 3}, {"x": 4, "y": 4}])
    env = g["env"]
    s = env.survey()
    assert (s.gather_jobs, s.gather_twice, s.shrubs, s.gather_marked) == (2, 2, 1, 0), (s.gather_jobs, s.gather_twice, s.shrubs)
    assert env.gather_plants(10, True).marked == 1                       # (0.117: 3, the same three every week)
    assert env.gather_once(True).cancel == 2
    r = env.gather_once(False)
    assert r.cancelled == 2 and g["lua"].eval("G.jobs[2].gone") is None, dict(r)      # (the one a dwarf is at stays)
    assert env.gather_standing().n == 2 and env.gather_once(False).rejected


def labour(day, standing=0, twice=0, marked=0, cfg=CFG, m=None):
    s = DC.state(day)
    s["dwarves"] = {"total": 12, "adults": 12}
    s["stocks"] = {"drink": 200, "prepared_meals": 60}                   # 5 a dwarf: hungry
    s["labor"] = {"adults": 12, "shrubs": 105, "gather_marked": marked, "gather_jobs": standing, "gather_twice": twice, "jobs": {}}
    ps = []
    PL._labor_rules(s, 12, cfg, ps, [], m if m is not None else Memory())
    return ps


@test("shrubs: the jobs that stand count as marked: no new marks beside them; after a fortnight without one fewer others are marked")
def _():
    m = Memory()
    acts = lambda ps: [p.rule for p in ps if p.rule.startswith("gather")]  # noqa: E731
    assert acts(labour(0)) == ["gather"]
    assert acts(labour(0, 60, m=m)) == [] and acts(labour(7, 60, m=m)) == []
    assert acts(labour(15, 60, m=m)) == ["gather"]
    assert acts(labour(16, 40, m=m)) == [] and acts(labour(17, 5, m=m)) == ["gather"]
    assert acts(labour(0, 60, 500, m=Memory())) == ["gather_twice"]
    off = dict(CFG, gather_once_on=False)
    assert acts(labour(0, 60, 500, cfg=off)) == ["gather"]


# --- the harvest ------------------------------------------------------------------------------

def field():
    lua, G, act = DC.world()
    lua.execute("""G.order = 1
        E.GAME.harvest = function() return G.order end
        E.GAME.harvest_set = function(n) G.order = n end
        G.details[2].flags.mode = 1
        for _, u in ipairs(G.list()) do G.recompute(u) end
        G.jobs = {{id = 3, x = 3, y = 2}}""")
    r = lua.eval("E.act({size = 2, harvest = true})")
    assert r.ok, dict(r)
    return lua, G


AT = "G.tick = G.tick + 1300 G.u[1].job.current_job = {job_type = 2} E.ensure()"


@lua_test("harvest: a digger at the fields with his farming off: only farmers harvest, until the crew goes home, the overseer halts or 30 plants wait")
def _():
    lua, G = field()
    lua.execute("G.u[1].job.current_job = {job_type = 2} E.ensure()")
    assert G.order == 1                                                  # (a job from before he joined proves nothing)
    lua.execute(AT)
    assert G.order == 0 and lua.eval("E.section().harvest.set") is True
    lua.execute("E.act({size = 0})")
    assert G.order == 1
    for end in ("G.halted = true E.ensure()", "E.S.ripe = 31 E.GAME.jobs = function() return {}, 0, 31 end G.tick = G.tick + 1300 E.ensure()"):
        lua, G = field()
        lua.execute(AT)
        assert G.order == 0
        lua.execute(end)
        assert G.order == 1, end
    lua.execute("E.GAME.jobs = function() return {{job = {id = 1}, x = 3, y = 2, z = 1, kind = 'Dig'}}, 0, 0 end " + AT)
    assert G.order == 1                                                  # (at rest for four weeks: no flapping)


@lua_test("harvest: yours when you set it back; not with few farmers, nor unasked")
def _():
    lua, G = field()
    lua.execute(AT + " G.order = 1 " + AT + AT)
    assert G.order == 1 and lua.eval("E.section().harvest.his") is True
    lua, G = field()
    lua.execute("for i = 3, 5 do G.u[i].status.labors[2] = false end " + AT)
    assert G.order == 1
    lua, G = field()
    lua.execute("E.act({size = 2, harvest = false}) " + AT)
    assert G.order == 1


@test("harvest: the wish goes to the bridge once, apart from the size; never to an older bridge")
def _():
    def ask(sec, cfg=CFG):
        s = DC.state()
        s["dig_crew"].update(size=4, n=4, **sec)
        m, ps = Memory(), []
        m.ext["dig_crew"] = {}
        F.crew_rule(s, SimpleNamespace(memory=m, cfg=cfg, now=abs_tick(s)), ps, [])
        return [p.action for p in ps if p.rule == F.RULE]
    assert ask({}) == [] and ask({"harvest": {"on": True}}) == []
    assert ask({"harvest": {"on": False}}) == [{"type": "dig_crew", "size": 4, "harvest": True}]
    assert ask({"harvest": {"on": True}}, dict(CFG, dig_crew_harvest_on=False))[0]["harvest"] is False


# --- the measure ------------------------------------------------------------------------------

@test("measure: five orders at a bench a dwarf works at are no bench left alone; one with nobody at it for five days is")
def _():
    s = DC.state(20)
    job = lambda i, at, **k: {"id": i, "by_ai": True, "recipe": f"r{i}", "jobs": dict({"n": 1, "working": 0, "suspended": 0, "at_id": at}, **k)}  # noqa: E731
    s["orders"] = [job(1, 9), job(2, 9), job(3, 8), job(4, 7)]
    s["order_desk"] = {"workshops": [{"id": 9, "job_list": [{"order": 5, "worker": 17}, {"order": 1}, {"order": 2}]}, {"id": 8, "jobs": 1}]}
    m, now = Memory(), abs_tick(s)
    old = now - 6 * TICKS_PER_DAY
    m.order_watch = {"1": {"since": old}, "2": {"since": old}, "3": {"since": old}, "4": {"since": old, "worked": now - TICKS_PER_DAY}}
    st = {}
    OH.note(s, st, m, CFG)
    d = st["order_hands"]
    assert d["untaken_pct"] == 100.0 and (d["benches"], d["left"], d["left_at"]) == (3, 1, ["r3"]), d


if __name__ == "__main__":
    finish()
