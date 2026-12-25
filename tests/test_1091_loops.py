"""(0.109.1 loops) Work asked for again and again with nothing to show for it, from the night of 24 Dec 2026:
the archers' wall, the smoothing that held beds up, miners at every other work, a raid DF doesn't offer,
the cistern searched for in vain.

    python tests/test_1091_loops.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua, test  # noqa: E402
from lua_modules_util import donow  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

lua_test = make_test(before=need_lua)
CFG = PLANNER_CONFIG
DAY = 1200


def now(s):
    from planner_core import abs_tick
    return abs_tick(s)


# ---- the archers' wall ------------------------------------------------------------------------

@test("fortify: three asks for the same step at one entrance, then it rests a season and the next one goes; carved instead of smooth: begun again")
def _():
    import test_siege as TS
    from planner_fortify import note_fortify
    m = Memory()
    sq = [TS.squad(1, ranged=True)]

    def asks(e, others=()):
        s = TS.fort(TS.siege(e, *others), squads=sq)
        got = [p for p in TS.run(s, m)[0] if p.rule == "fortify_post"]
        return s, got
    e = TS.entrance(smooth=1, carve=0)
    for _i in range(3):
        s, got = asks(e)
        assert got, _i
        note_fortify(got[0], {"ok": True, "step": "smooth", "tiles": 1}, s, m, now(s))
    assert not asks(e)[1], "a fourth"
    assert asks(e, (dict(TS.entrance(smooth=2), id=7, x=99),))[1][0].action["entrance_id"] == 7
    assert asks(dict(e, smooth=0, carve=1))[1], "smoothed: the carving is asked for"
    k = next(iter(m.repeat_book["fortify"]))
    for b in m.repeat_book["fortify"][k]["steps"].values():          # (0.110 r3: a count for each step)
        b["at"] -= 85 * DAY
    assert asks(e)[1], "a season on"


@lua_test("lua fortify_post: a wall whose job stands already is not marked again, its job goes first; the free one is marked")
def _():
    import test_siege as TS
    lua, env, W = TS.world()
    G = lua.table_from({"t": 1000, "workers": 8, "jobs": lua.table()})
    lua.execute("""
        local W, env, D, G = ...
        env.df.job_type = {[1] = 'SmoothWall', [2] = 'CarveFortification', [3] = 'Dig'}
        W.at = {}
        local b = env.builder()
        b.job_tiles = function() return W.at end
        local rq = env.reqscript
        env.reqscript = function(n) if n == 'ai-feat-donow' then return D end return rq(n) end""", W, env, donow(lua, G), G)
    fp = lambda n=2, dry=False: env.fortify_post(1, n, dry)  # noqa: E731
    r = fp()
    assert r.ok and r.tiles == 2 and r.waiting is None
    first = [c.split("=")[0] for c in W.qf[len(W.qf)]["cells"].split()]
    n = len(W.qf)
    lua.execute("""local W, G, k = ...
        local j = {id = 5, job_type = 1, flags = {do_now = false, suspend = false}}
        table.insert(G.jobs, j); W.at[k] = j; W.j = j""", W, G, first[0] + ",100")
    r = fp(dry=True)
    assert r.waiting == 1 and not W.j.flags.do_now
    r = fp()
    assert r.ok and r.tiles == 1 and r.waiting == 1 and r.first == 1 and W.j.flags.do_now
    assert W.qf[len(W.qf)]["cells"].startswith(first[1])
    n = len(W.qf)
    r = fp(1)
    assert r.ok and r.tiles == 0 and r.waiting == 1 and len(W.qf) == n, "nothing marked"


# ---- smoothing --------------------------------------------------------------------------------

SMOOTH = r"""
local src = ...
local G = {jobs = {}, sites = {}, marks = {}, put = {}, saved = nil, dropped = {}}
local function copy(x) if type(x) ~= 'table' then return x end local o = {} for k, v in pairs(x) do o[k] = copy(v) end return o end
local U = {site_get = function(k, d) if k:find('off') then return copy(G.off or d) end return copy(G.saved or d) end,
           site_put = function(k, v) if G.unsaved then return false end
               if k:find('off') then G.off = copy(v) else G.saved = copy(v) end return true end}
local e = setmetatable({reqscript = function(n) return n == 'ai-util' and U or error('no ' .. n) end}, {__index = _G})
assert(load(src, 'ai-feat-smooth', 't', e))()
G.E = e
function G.job(id, x, y, z, k, busy) table.insert(G.jobs, {id = id, x = x, y = y, z = z, k = k or 's', busy = busy or false, job = id}) end
function G.one(k) return {{x = 110, y = 210, text = k}} end
function G.lua_cells() return {{x = 10, y = 10, text = 's'}, {x = 11, y = 10, text = 's'}} end
function G.site(x, y, z) G.sites[x .. ',' .. y .. ',' .. z] = {x = x, y = y, z = z} end
e.GAME.jobs = function() return copy(G.jobs) end
e.GAME.sites = function() return G.sites end
e.GAME.unmark = function(x, y, z) G.marks[x .. ',' .. y .. ',' .. z] = nil end
e.GAME.drop = function(id)
    for i, j in ipairs(G.jobs) do if j.id == id then table.remove(G.jobs, i); table.insert(G.dropped, id) return true end end
    return false
end
e.GAME.dropped = function() G.told = true end
e.GAME.put = function(cells, z) for _, c in ipairs(cells) do table.insert(G.put, c.x .. ',' .. c.y .. ',' .. z .. c.text) end end
return G
"""


def smooth():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    G = lua.execute(SMOOTH, (ROOT / "lua" / "ai-feat-smooth.lua").read_text(encoding="utf-8"))
    act = lambda **kw: G.E.smooth_tidy(lua.table_from(kw))  # noqa: E731
    sec = lambda: dict(G.E.section())  # noqa: E731
    return G, act, sec


@lua_test("lua keep_off: a floor under what is not yet built is not marked but set aside, and marked once it stands; the switch off: as before")
def _():
    G, act, sec = smooth()
    G.site(110, 210, 5)
    cells = lambda: G.lua_cells()  # noqa: E731
    keep = lambda: [(c.x, c.y) for c in G.E.keep_off(cells(), 5, 100, 200).values()]  # noqa: E731
    assert keep() == [(11, 10)] and sec() == {"mode": True, "open": 0, "later": 1, "ready": 0}, sec()
    assert act(cap=40).ok is False, "nothing to do while the bed waits"
    G.sites["110,210,5"] = None
    assert sec()["ready"] == 1 and act(cap=40).back == 1 and list(G.put.values()) == ["110,210,5s"] and sec()["later"] == 0
    G.site(110, 210, 5)
    assert act(all=True).ok and sec()["mode"] is False and keep() == [(10, 10), (11, 10)] and sec()["later"] == 0
    assert act(all=True).ok is False and act(cap=40).ok and sec()["mode"] is True
    # smoothing that waits there is not turned into engraving, which rough rock can't take
    cut = lambda k: len(G.E.keep_off(G.one(k), 5, 0, 0))  # noqa: E731
    assert cut("s") == 0 and cut("e") == 0 and G.saved["5|s"] == "210:110-110" and G.saved["5|e"] is None, dict(G.saved)


@lua_test("lua smooth_tidy: past the cap the oldest go, the newest stay; under half of it they come back, no more than the cap; between, nothing")
def _():
    G, act, sec = smooth()
    for i in range(1, 101):
        G.job(i, i, 7, 4)
    r = act(cap=40)
    assert r.over == 60 and r.back == 0 and [j.id for j in G.jobs.values()] == list(range(61, 101)) and sec()["later"] == 60
    assert G.saved["4|s"] == "7:1-60", dict(G.saved)
    assert act(cap=40).ok is False
    for _i in range(15):
        G.E.GAME.drop(G.jobs[1].id)                      # done by the dwarves
    assert act(cap=40).ok is False, "25 of 40 open"
    for _i in range(5):
        G.E.GAME.drop(G.jobs[1].id)
    assert act(cap=40).back == 20 and len(G.put) == 20 and sec()["later"] == 40
    assert act(all=True).back == 40 and sec()["later"] == 0


@lua_test("lua smooth_tidy: the record not saved: no job is taken off; one being worked on stays though the oldest")
def _():
    G, act, _s = smooth()
    for i in range(1, 6):
        G.job(i, i, 7, 4, "s", i == 1)
    assert act(cap=4).over == 1 and [j.id for j in G.jobs.values()] == [1, 3, 4, 5]
    G.unsaved = True
    assert act(cap=2).ok is False and len(G.jobs) == 4


@test("smooth: asked past half as many again as the cap, and at half of it; the switch off: all back; no further polish")
def _():
    from features import f_smooth as F
    from planner_core import Proposal
    ctx = NS(cfg=dict(CFG, finished_on=False), memory=Memory())     # (0.110 3.4: on, drop too)

    def ask(rule=F.tidy_rule, adults=30, **sec):
        out = []
        rule({"smoothing": sec, "labor": {"adults": adults}}, ctx, out, [])
        return [p.action for p in out]
    cap = 120
    assert F.cap({"labor": {"adults": 30}}, CFG) == cap and F.cap({}, CFG) == 40
    act = [{"type": "smooth_tidy", "cap": cap}]
    assert ask(open=181) == act and ask(open=60, ready=5, later=5) == act
    assert not ask(open=180) and not ask(open=61, ready=5, later=5) and not ask(open=0) and not ask(open=2700, error="x")
    assert ask(open=1, mode=False) == act
    assert ask(F.off_rule, ready=3, mode=False) == ask(F.off_rule, mode=True) == [{"type": "smooth_tidy", "all": True}] and not ask(F.off_rule, mode=False)
    for sec, left in (({"open": 50, "later": 70}, 0), ({"open": 50}, 1)):
        ps = [Proposal("polish", {"type": "polish"}, "x", 7)]
        F.polish_filter({"smoothing": sec, "labor": {"adults": 30}}, ctx, ps, [])
        assert len(ps) == left, sec


# ---- the miners kept --------------------------------------------------------------------------

@lua_test("lua miners kept: a miner who is one of the planters' selected plants no more while kept, again off at each look; given back after")
def _():
    import importlib
    X = importlib.import_module("test_109_x3-digs")
    w, marks = X.world()
    w.start(0, 1000)
    w.x("""
        E.df.unit_labor = {MINE = 1, PLANT = 2, SURGERY = 3, 'MINE', 'PLANT', 'SURGERY'}
        for i = 2, 5 do G.cit[i].status.labors = {true, true, true} end
        E.dfhack.units.setAutomaticProfessions = function(u) u.status.labors = {true, true, true} end
        E.W.miners_on(2, E.W.VAULT_DO.tick() + 5000)""")
    lab = lambda i: list(w.G.cit[i].status.labors.values())  # noqa: E731
    assert marks() == [2, 3] and lab(2) == [True, False, True] and lab(4) == [True, True, True], lab(2)
    w.x("G.cit[2].status.labors[2] = true; E.W.miners_back(false)")
    assert lab(2) == [True, False, True]
    w.x("E.W.miners_back(true)")
    assert marks() == [] and lab(2) == [True, True, True]


KEEPERS = """
    E.df.unit_labor = {MINE = 1, PLANT = 2, SURGERY = 3, BREWER = 4, COOK = 5, FISH = 6, 'MINE', 'PLANT', 'SURGERY', 'BREWER', 'COOK', 'FISH'}
    G.own = {}
    function G.lab(i, ...) local l = {false, false, false, false, false, false}
        for _, n in ipairs({...}) do l[E.df.unit_labor[n]] = true end G.own[G.cit[i].id] = l
        G.cit[i].status.labors = {table.unpack(l)} end
    for i in pairs(G.cit) do G.lab(i) end
    E.dfhack.units.setAutomaticProfessions = function(u) u.status.labors = {table.unpack(G.own[u.id])} end
    function G.keep(n) G.n = E.W.miners_on(n or 2, E.W.VAULT_DO.tick() + 14 * 1200) end"""


def keepers():
    import importlib
    w, marks = importlib.import_module("test_109_x3-digs").world()
    w.start(0, 1000)
    w.x(KEEPERS)
    w.x("G.day = E.W.VAULT_DO.tick(); E.W.VAULT_DO.tick = function() return G.day end")
    return w, marks


@lua_test("lua miners kept: never the last brewer, planter or cook; one who is it by now is let go")
def _():
    w, marks = keepers()
    w.x("G.lab(2, 'MINE', 'BREWER'); G.lab(3, 'MINE', 'COOK'); G.lab(4, 'MINE', 'PLANT'); G.lab(5, 'MINE'); G.keep()")
    assert marks() == [5] and w.G.n == 1, marks()
    w.x("G.lab(1, 'BREWER'); G.keep()")
    assert marks() == [2, 5], marks()
    w.x("G.cit[1].military.squad_id = 3; G.keep(0)")
    assert marks() == [5] and w.G.cit[2].status.labors[4] is True, marks()


@lua_test("lua miners kept: 14 days at most though asked for again each week, then 14 of rest while others take their turn")
def _():
    w, marks = keepers()
    w.x("for i = 2, 5 do G.lab(i, 'MINE') end")
    seen = []
    for week in range(6):
        w.x("G.keep()")
        seen.append(tuple(marks()))
        w.x("G.day = G.day + 7 * 1200")
    assert seen == [(2, 3), (2, 3), (4, 5), (4, 5), (2, 3), (2, 3)], seen


@lua_test("lua miners kept: one marked by another who has work besides doesn't fill the quota; one who only digs does")
def _():
    w, marks = keepers()
    w.x("for i = 2, 5 do G.lab(i, 'MINE') end; G.lab(2, 'MINE', 'FISH'); G.cit[2].flags4.only_do_assigned_jobs = true; G.keep()")
    assert marks() == [2, 3, 4] and w.G.n == 2, marks()
    w, marks = keepers()
    w.x("for i = 2, 5 do G.lab(i, 'MINE') end; G.cit[2].flags4.only_do_assigned_jobs = true; G.keep()")
    assert marks() == [2, 3] and w.G.n == 2, marks()


@lua_test("lua free_miners: all let go, nobody kept for three days; a labour no work detail carries is given back")
def _():
    w, marks = keepers()
    w.x("""for i = 2, 5 do G.lab(i, 'MINE') end; G.lab(1, 'PLANT')
        E.df.global = E.df.global or {}; E.df.global.plotinfo = {labor_info = {work_details = {{allowed_labors = {true, true}}}}}
        G.cit[2].status.labors[6] = true; G.cit[2].status.labors[2] = true; G.keep()""")
    lab = lambda: list(w.G.cit[2].status.labors.values())  # noqa: E731
    assert marks() == [2, 3] and lab() == [True] + [False] * 5
    assert w.x("G.r = E.W.miners_free(true)") is None and w.G.r == 2 and marks() == [2, 3]
    w.x("G.r = E.W.miners_free(false); G.keep()")
    assert marks() == [] and w.G.n == 0 and lab() == [True] + [False] * 4 + [True], lab()
    w.x("G.day = G.day + 3 * 1200; G.keep()")
    assert marks() == [2, 3], marks()


@lua_test("r3 lua: a labour he had by hand that is only on another's list, or on one nobody uses, is given back")
def _():
    w, marks = keepers()
    w.x("""for i = 2, 5 do G.lab(i, 'MINE') end; G.lab(1, 'PLANT', 'COOK')
        E.df.work_detail_mode = {[1] = 'EverybodyDoesThis', [2] = 'NobodyDoesThis', [3] = 'OnlySelectedDoesThis'}
        E.df.global = E.df.global or {}; E.df.global.plotinfo = {labor_info = {work_details = {
            {allowed_labors = {[1] = true}, flags = {mode = 3}, assigned_units = {2, 3, 4, 5}},
            {allowed_labors = {[6] = true}, flags = {mode = 3}, assigned_units = {1}},
            {allowed_labors = {[2] = true}, flags = {mode = 3}, assigned_units = {2}},
            {allowed_labors = {[5] = true}, flags = {mode = 2}, assigned_units = {2}}}}}
        for _, l in ipairs({2, 5, 6}) do G.cit[2].status.labors[l] = true end; G.keep()""")
    lab = lambda: list(w.G.cit[2].status.labors.values())  # noqa: E731
    assert marks() == [2, 3] and lab() == [True] + [False] * 5, lab()
    w.x("E.W.miners_free(false)")
    assert lab() == [True, False, False, False, True, True], lab()      # (the second is on his own list: DF's to give back, not kept for him)


@lua_test("lua labour rule: a kept miner is no candidate for the other work, nor counted as skilled and off it")
def _():
    import test_labor as TL
    g = TL.game([{"id": 1, "labors": ["MINE"], "skills": [("PLANT", 9)]}, {"id": 4, "skills": [("PLANT", 1)]}], [],
                [dict(d, mode=3) if d["name"] == "Planters" else d for d in TL.DETAILS])
    g["lua"].execute("""local env = ...
        env.dfhack.persistent = {getSiteData = function(k, d) return k == 'ai-overseer/vault-miners' and {ids = {1}} or d end,
                                 saveSiteData = function() end}""", g["env"])
    env = g["env"]
    assert env.kept_miner_ids()[1] and env.miners_now(5)[1].kept is True
    assert len(env.skilled_off(10)) == 0
    r = env.assign("farming", 1, False)
    assert r.ok and TL.members(g, 4) == [4], (dict(r), TL.members(g, 4))
    assert env.assign("farming", 1, False).ok is False, "nobody else left"


@test("miners kept: nobody under one and a half times the urgent line of drink or meals; those kept let go at the line; unread: nobody")
def _():
    import dig_keepers as DK
    from planner_building_rooms import _dig_stall_rule
    dig = {"queued": 5, "waiting": ["x1 y1 z1: Dig, no worker (dessource, priority 1)"]}

    def s(drink=99, meals=99, **kw):
        return {"date": {"year": 251, "tick": 0}, "dwarves": {"total": 8}, "stocks": {"drink": drink, "prepared_meals": meals},
                "labor": {"miners": 4, "miners_now": [{"id": 1, "job": "Dig", "kept": True}, {"id": 2, "only": True}]}, **kw}
    n = lambda *a, **kw: DK.keep_miners(s(*a, **kw), CFG, dig)  # noqa: E731
    assert (n(), n(24, 24), n(23), n(99, 23), n(0, 0), n(_errors={"stocks": "x"})) == (2, 2, 0, 0, 0, 0)
    assert DK.keep_miners({"labor": {"miners": 1}, "dwarves": {"total": 8}, "stocks": {"drink": 0, "prepared_meals": 0}}, CFG, dig) == 0

    def freed(st):
        ps = []
        _dig_stall_rule(st, Memory(), CFG, [], ps, [])
        return [p.action for p in ps]
    assert freed(s(15)) == [{"type": "free_miners"}] == freed(s(99, 15)) and freed(s(16, 16)) == []
    st = s(0)
    st["labor"]["miners_now"][0].pop("kept")
    assert freed(st) == [], "a mark that isn't ours"


# ---- the raid DF doesn't offer, the cistern ----------------------------------------------------

@test("raid: its word missing at one site three times (each run once): that site passed over for three years, other goals there and other sites not")
def _():
    import planner_missions as PM
    m = Memory()
    year = 403200

    def st(tick, at):
        run = {"goal": "raid", "site_id": 1018, "result": "stopped", "step": "intent", "reason": "not_found", "tick": at}
        return {"date": {"year": tick // year, "tick": tick % year}, "missions": {"send": {"last_by_goal": {"raid": run}}}}
    t = 254 * year
    for i in range(3):
        at = t + i * 30 * DAY
        for d in (0, 1, 2):
            PM.note_unreachable(st(at + d, at), m, CFG)
        got = PM.unavailable_sites(st(at + 9, at), "raid", m, CFG)
        assert got == ({1018} if i == 2 else set()), (i, got)
    s = st(at + 9, at)
    assert PM.unavailable_sites(s, "pillage", m, CFG) == set()
    late = st(at + 3 * year + 1, at)
    PM.note_unreachable(late, m, CFG)
    assert PM.unavailable_sites(late, "raid", m, CFG) == set()
    m2 = Memory()
    for i in range(5):
        PM.note_unreachable(st(t + i * DAY, t + i * DAY), m2, dict(CFG, mission_absent_tries=0))
    assert PM.unavailable_sites(s, "raid", m2, CFG) == set()


@test("cistern: each search in vain doubles the wait for the next; the switch off: every season")
def _():
    import planner_water_facts as WF
    year = 403200

    def st(tick, plan):
        return {"date": {"year": tick // year, "tick": tick % year}, 
                "water": {"tick": 100, "cistern_tick": plan, "cistern": {"none": True, "why": WF.CISTERN_CUT}}}
    for on, days in ((True, [84, 168, 336]), (False, [84, 84, 84])):
        cfg, m, plan, got = dict(CFG, built_cistern_slower=on, built_cistern_real_minutes=0), Memory(), 200 * year, []
        for _i in range(3):
            d = next(d for d in range(1, 2000) if WF.cistern_again_why(st(plan + d * DAY, plan), m, cfg))
            got.append(d)
            plan += d * DAY
            WF.note_water_facts(NS(action={"type": "survey_water", "cistern": True}, rule="water"), {"ok": True},
                                st(plan, plan if _i else None), m, plan)
        assert got == days, (on, got)


if __name__ == "__main__":
    finish()
