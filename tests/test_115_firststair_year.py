"""(0.115) The rest of the first new fort's year (scene `found`, 25 Dec 2026): its one miner held two offices and led the
squad; 159 fruits to pick lay before one brew; six of fifteen had no bed for two months; the winter cistern stood at 0/7.

    python tests/test_115_firststair_year.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner  # noqa: E402,F401
import planner_farms_supply as FS  # noqa: E402
import planner_firstyear as FY  # noqa: E402
import planner_provisions as PV  # noqa: E402
import planner_slots as SL  # noqa: E402
import planner_stuck as ST  # noqa: E402
from features import f_works_finish as WF  # noqa: E402
from lua_modules_util import donow  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402

CFG = dict(PLANNER_CONFIG)
lua_test = make_test(before=need_lua)
LUA = ROOT / "lua"


def autumn(**kw):
    """1 Limestone, day 145, as reported."""
    s = {"date": {"year": 250, "tick": 201711, "season": "autumn"}, "_errors": {}, "settings": {"traits": {}},
         "dwarves": {"total": 15, "adults": 15}, "civ_alert": False,
         "stocks": {"drink": 105, "prepared_meals": 171, "plants": 6, "plant_growths": 161, "raw_fish": 30, "meat": 0},
         "supplies": {"brewable_growths": 28, "brewable_plants": 0, "empty_barrels": 4},
         "jobs": {"by_type": {"GatherPlants": 159}}, "farms_watch": {"stills": 1, "brew_waiting": 1, "brew_not_first": 1},
         "homes": {"rooms_wanted": 6, "adults_roomless": 7, "free_bedrooms": 0},
         "projects": {"open": [], "max_open": 2, "need_slots_free": 3}, "buildings": {"workshops": {"Still": 1, "Kitchen": 1}, "other": {"Bed": 9}}}
    s.update(kw)
    return s


# --- 4: the digger holds no office -------------------------------------------------------------

@lua_test("offices: the digger comes last, behind those who hold three; he takes one when nobody else can; never sent out as messenger")
def _():
    import test_nobles as N
    env, _e, _f = N.game(N.FOLK)

    def pick(*cands, military=False):
        rows = ", ".join("{" + ", ".join([f"skills = {{{c.get('skills', [0])[0]}}}"] + [
            f"{k} = {str(v).lower()}" for k, v in c.items() if k != "skills"]) + "}" for c in cands)
        r = env.pick_holder(env.load("return {" + rows + "}")(), military)
        return r and r.id
    digger, busy = {"id": 1, "skills": [15], "digs": True}, {"id": 2, "offices": 3}
    assert pick(digger, busy) == 2 and pick(digger, busy, military=True) == 2
    assert pick(digger) == 1 and pick(digger, {"id": 3, "child": True}) == 1
    assert pick({**digger, "away_post": True}) is None


@lua_test("offices in the game: the only miner is passed over for the commander's and the bookkeeper's post")
def _():
    import test_nobles as N
    folk = [{"id": 1, "hf": 11, "skills": [("RECORD_KEEPING", 9)]}, {"id": 2, "hf": 12}]
    env, _e, _f = N.game(folk, offices=("BOOKKEEPER", "MILITIA_COMMANDER"))
    env.load("""local e, old = ..., (...).reqscript
        e.reqscript = function(n) if n == 'ai-feat-dig_crew' then return {diggers = function() return e.DIGS end} end return old(n) end""")(env)
    env.DIGS = env.load("return {[1] = true}")()
    for code in ("BOOKKEEPER", "MILITIA_COMMANDER"):
        assert env.choose_holder(code).id == 2, code
    env.DIGS = env.load("return {}")()
    assert env.choose_holder("BOOKKEEPER").id == 1


@lua_test("lua: the crew's, and a fort's only miner; of two miners neither; the draft asks the same")
def _():
    import test_110_dig_crew as C
    lua, G, act = C.world()
    keys = lambda: sorted(lua.eval("E.diggers()").keys())  # noqa: E731
    n = sum("MINE" in G.labs(i) for i in range(1, 7))
    assert keys() == [] and n > 1, (keys(), n)
    act(2)
    assert keys() == [1, 2]
    act(0)
    one = [i for i in range(1, 7) if "MINE" in G.labs(i)][0]
    lua.execute(f"local M = E.df.unit_labor.MINE for i = 1, 6 do if i ~= {one} then G.u[i].status.labors[M] = false end end")
    assert keys() == [one]
    assert "diggers(u)[u.id]" in (LUA / "ai-military-draft.lua").read_text(encoding="utf-8")


# --- 1: the brew before the fruit ----------------------------------------------------------------

def brew(s):
    ps = []
    FS.brew_rule(s, SimpleNamespace(memory=Memory(), cfg=CFG), ps, [])
    return [p.action["type"] for p in ps]


@test("a brew waits behind 159 fruits: it goes first from the drink's target down, not only under five a head")
def _():
    assert brew(autumn()) == ["farms_brew_now"]                                   # 7 a head
    assert brew(autumn(jobs={"by_type": {"GatherPlants": 20}})) == []
    s = autumn()
    s["stocks"]["drink"] = 160
    assert brew(s) == []


def fruit(s, paused=0):
    ps = []
    PV._fruit_pause_rule(s, {"ai_zones": 1, "paused": paused}, CFG, ps)
    return [p.action.get("pause") for p in ps]


@test("a young fort's fruit zone rests at 20 food a head with brewables in store, and goes again well under that; two lines each")
def _():
    s = autumn()
    assert fruit(s) == [True] and fruit(s, 1) == []
    s["stocks"].update(prepared_meals=60)                                         # 17 a head
    assert fruit(s) == [] and fruit(s, 1) == []
    s["stocks"].update(prepared_meals=0, plant_growths=100)                       # 9
    assert fruit(s, 1) == [False]
    s = autumn(supplies={"brewable_growths": 3, "brewable_plants": 0})            # the still has nothing: pick on
    assert fruit(s) == [] and fruit(s, 1) == [False]
    s["supplies"]["brewable_growths"] = 9
    assert fruit(s) == [] and fruit(s, 1) == []
    s = autumn(dwarves={"total": 60})                                             # a grown fort: its own lines
    s["stocks"].update(prepared_meals=2000)
    assert fruit(s) == []
    assert fruit(autumn(jobs={"by_type": {"GatherPlants": 20}})) == []


# --- 2: beds ------------------------------------------------------------------------------------------

def level(kind="bedrooms", rule="homes_dig", pri=4, **a):
    return Proposal(rule, {"type": "start_project", "kind": kind, **a}, "x", pri)


@test("six of fifteen without a bedroom: their level is a need and goes though the slots are full; two without: it waits its turn")
def _():
    full = [{"id": i, "kind": k, "phase": "furnish", "furnish": {"days": 53}} for i, k in enumerate(("bedrooms", "suites", "workshops", "temple"))]
    s = autumn()
    s["projects"].update(open=full)
    p = level(rooms=8)
    SL.needs_pass(s, CFG, [p])
    assert p.action.get("need") == "beds"
    ps = [p]
    SL.cap_full_pass(s, ps, [], CFG)
    assert ps == [p]
    for fresh in ({"phase": "dig"}, {"phase": "furnish", "furnish": {"days": 1}}):      # its rooms come: no second one
        t = copy.deepcopy(s)
        t["projects"]["open"].append({"id": 9, "kind": "bedrooms", **fresh})
        q = level(rooms=8)
        SL.needs_pass(t, CFG, [q])
        assert "need" not in q.action, fresh
    s["homes"].update(rooms_wanted=2, adults_roomless=2)
    q = level(rooms=8)
    SL.needs_pass(s, CFG, [q])
    ps = [q]
    SL.cap_full_pass(s, ps, [], CFG)
    assert "need" not in q.action and ps == []
    for f in ("ai-builder", "ai-bridge-actions"):
        assert "beds" in (LUA / f"{f}.lua").read_text(encoding="utf-8")


@test("while bedrooms are dug for them the loom waits, the forge and what is pressed for does not; and no longer than its time")
def _():
    s = autumn(dwarves={"total": 15, "stress": {"fine": 15}})
    s["projects"]["open"] = [{"id": 8, "kind": "bedrooms", "phase": "dig"}]
    m = Memory()

    def left(day):
        t = copy.deepcopy(s)
        t["date"]["tick"] += day * 1200
        FY.note_cycle(t, m, CFG)
        ps = [level("workshops", "bags", 5, shops=["Loom", "Clothiers"]), level("workshops", "industry", 4, shops=["Smelter"]),
              level("workshops", "bottleneck", 4, shops=["Still"], urgent=True), level("workshops", "kiln", 5, shops=["Kiln"], need="paper")]
        FY.order_filter(t, m, CFG, ps, [])
        return [p.rule for p in ps]
    assert left(0) == ["industry", "bottleneck", "kiln"]
    assert "bags" in left(85)


# --- 3: the winter cistern -----------------------------------------------------------------------------

CIST = {"id": 4, "kind": "well", "phase": "dig", "dig": {"dug": 3, "total": 3}, "filling": {"depth": 0, "days": 84, "tiles": 3}}


@test("a cistern being filled is not swept away as a dig that stands still, and its line says what it waits for")
def _():
    row = {"kind": "project", "id": 4, "what": "well", "state": "dig"}
    assert "filled" in ST._skip(row, CIST, None, CFG)
    assert not ST._skip(row, {k: v for k, v in CIST.items() if k != "filling"}, None, CFG)
    s = autumn()
    s["projects"]["open"] = [CIST]
    r = [w for w in WF.works(s, CFG) if w["id"] == "well:4"]
    assert "by bucket (0/7)" in r[0]["blocker"], r
    t = copy.deepcopy(s)
    t["projects"]["open"][0]["filling"]["depth"] = 2
    assert [w for w in WF.works(t, CFG) if w["id"] == "well:4"][0]["sig"] != r[0]["sig"], "water come in is a move"


WATER = """
local src, D, G = ...
local env = setmetatable({reqscript = function(n)
    if n == 'ai-feat-donow' then return D end
    if n == 'ai-lake-cistern' then return {ensure = function() end, step = function() end, report = function() end} end
    if n == 'ai-shaft-reach' then return {on = function() return false end} end
    error(n) end}, {__index = _G})
assert(load(src, 'water', 't', env))()
env.GAME.tick = function() return G.t end
env.GAME.alarm = function() return G.alarm == true end
env.GAME.ponds = function() return {{x1 = 83, y1 = 179, x2 = 83, y2 = 179, z = 167, depth = G.depth}} end
env.GAME.jobs = function() local o = {} for _, j in ipairs(G.jobs) do if j.pond then table.insert(o, j) end end return o end
return env
"""


@lua_test("lua: the cistern's bucket goes before other work, load after load, until 6/7; not in an alarm; no other pond's")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    G = L.table_from({"t": 1000, "workers": 7, "depth": 0, "jobs": L.table()})
    D = donow(L, G)
    E = L.execute(WATER, (LUA / "ai-feat-water.lua").read_text(encoding="utf-8"), D, G)

    def job(i, x=83, z=167):
        j = L.table_from({"id": i, "pond": True, "flags": L.table_from({"do_now": False, "suspend": False}),
                          "pos": L.table_from({"x": x, "y": 179, "z": z})})
        G.jobs[len(G.jobs) + 1] = j
        return j
    a, far = job(1), job(2, x=40)
    E.FEATURE.ensure()
    assert a.flags.do_now and not far.flags.do_now
    G.jobs = L.table_from([far])
    b = job(3)
    E.FEATURE.ensure()
    assert not b.flags.do_now, "looked at every PONDS_EVERY ticks only"
    G.t += 100
    G.alarm = True
    E.FEATURE.ensure()
    assert not b.flags.do_now
    G.t, G.alarm = G.t + 100, False
    E.FEATURE.ensure()
    assert b.flags.do_now
    G.jobs, G.depth, G.t = L.table_from([]), 6, G.t + 100
    c = job(4)
    E.FEATURE.ensure()
    assert not c.flags.do_now


if __name__ == "__main__":
    sys.exit(finish())
