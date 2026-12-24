"""(0.109.1) The bench's group `orders`: brain/scenario_orders.py, lua/ai-scenario-orders.lua and their places in
scenario_bench.py. No game: whole made-up runs, the judge on made-up measurements, the Lua over a small made-up
game whose dwarves behave one way or the other (so each question is seen to get either answer).

    python tests/test_1091_benchorders.py
"""

from __future__ import annotations

import ast
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_orders as SO  # noqa: E402
import scenario_times as ST  # noqa: E402

BASE = {"year": 1, "tick": 0, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "beyond": [], "cut_off": [],
        "entrances": [{"id": 1, "shut": False}], "staged": [], "dangers": []}


def judged(name, facts, final=True, days=8, more=None, units=(), solo_cycles=9):
    sc = SD.SCENARIOS[name]
    tr = SD.Track(sc, {"what": name, "units": list(units)}, BASE)
    for d in range(1, days + 1):
        f = {**BASE, "tick": d * 1200, "orders": facts, "staged": [{"id": i, "found": True, "dead": False, "active": True} for i in units], **(more or {})}
        tr.update(f)
        got = SD.judge(tr, {"cycles": solo_cycles, "errors": 0, "restarts": 0}, final=final and d == days)
        if got:
            return got[0], got[1], tr
    return None, [], tr


# --- whole made-up runs, and the bench's own places ----------------------------------------------------------

@test("each scenario passes, fails and is void in a whole made-up run; the result holds the answer and the numbers")
def _():
    for name in SO.GROUP:
        for how in ("pass", "fail", "void"):
            r = SF.play(name, how, log=lambda *a: None)
            assert r["outcome"] == how and not r.get("trouble"), (name, how, r["reasons"], r.get("trouble"))
            assert r["orders"]["answer"] is not None and r["orders"]["facts"], (name, how)


@test("`all` leaves the group out, each is reckoned at six minutes or less, and no planner setting is made up")
def _():
    import features
    from planner_core import PLANNER_CONFIG
    features.load()
    for n in SO.GROUP:
        sc = SD.SCENARIOS[n]
        assert ST.estimate(n, sc, None, [])[0] <= 6, (n, ST.estimate(n, sc, None, []))
        assert set(sc.get("config", {})) <= set(PLANNER_CONFIG), n
    ran = []
    old, SB.one_slot = SB.one_slot, lambda a, names, popen: ran.append(names) or 0
    try:
        assert SB.main(["batch", "--scenarios", "all", "--slot-dir", "a", "--game-dir", "g", "--save", "s", "--out-dir", "o"]) == 0
        # one scenario three times takes --args; two kinds do not
        line = ["--slot-dir", "a", "--game-dir", "g", "--save", "s", "--out-dir", "o", "--args", "way=set"]
        assert SB.main(["batch", "--scenarios", "berserk", "berserk", "berserk", *line]) == 0 and ran[1] == ["berserk"] * 3
        assert SB.main(["batch", "--scenarios", "berserk", "goblins", *line]) == 3 and len(ran) == 2
    finally:
        SB.one_slot = old
    assert "goblins" in ran[0] and not set(ran[0]) & set(SO.GROUP)


@test("a solo scenario starts no overseer and is not void for want of one; the others still are")
def _():
    with tempfile.TemporaryDirectory() as t:
        s = SB.Slot(t, t, "x", "own_order")
        s.start_ai()                                 # (it would write into a run folder that is not there)
        assert s.keeper is None and s.ai_alive() is True
        s.stop_ai()
        assert s.ai_alive() is False                 # (the report at the end may be read)
    done = SO.fake("own_order", "pass", 2, [])
    assert judged("own_order", done, solo_cycles=0)[0] == "pass"
    slot = SF.FakeSlot("do_now", script={"cycles": False})
    slot.cycles = lambda: 0
    r = SB.Play(slot, "do_now", clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
    assert r["outcome"] == "pass", r["reasons"]


# --- the judge -----------------------------------------------------------------------------------------------

def rounds(*sides, squad=4, none=0):
    return {"done": True, "rounds": [{"own": o, "reads": [{"side": s, "others": {"own": 0, "squad": squad, "none": none}}] * 2}
                                     for o, s in zip(("east", "west"), sides)]}


@test("own_order: own twice passes, squad twice fails; one of each, neither, or a squad that stood still is unclear")
def _():
    assert judged("own_order", rounds("own", "own"))[0] == "pass"
    assert judged("own_order", rounds("squad", "squad"))[0] == "fail"
    for bad in (rounds("own", "squad"), rounds(None, "own"), rounds("own", "own", squad=1, none=4), rounds("own"), {"error": "x", "done": True}):
        got, why, tr = judged("own_order", bad)
        assert got == "void", (bad, why)
    assert judged("own_order", {**rounds("own"), "done": False}, final=False)[0] is None


@test("do_now: four of five with the flag and one of five without is the bar; the same job without the flag tells nothing")
def _():
    def f(flagged, plain):
        return {"done": True, "rounds": [{"flagged": True, "took": t} for t in flagged] + [{"flagged": False, "took": t} for t in plain]}
    x, n = "far 3", "near 1"
    assert judged("do_now", f([x, x, x, x, n], [n, n, n, x, n]))[0] == "pass"
    assert judged("do_now", f([n, n, n, x, n], [n] * 5))[0] == "fail"
    assert judged("do_now", f([x, x, x, n, n], [n] * 5))[0] == "void"
    assert judged("do_now", f([x] * 5, [x, x, n, n, n]))[0] == "void"
    got, why, _tr = judged("do_now", f([x, x, x, None, None], [n] * 5))
    assert got == "void" and "too few" in why[0]


@test("irritation: a change one look beside its act belongs to it; two acts at once tell nothing; the jump in the date is waited out")
def _():
    rows = [{"ticks": 100, "before": 0, "after": 0, "tree": 1, "plant": 0, "fish": 0}, {"ticks": 105, "before": 0, "after": 90},
            {"ticks": 500, "before": 90, "after": 180, "tree": 1, "plant": 1}, {"ticks": 900, "before": 180, "after": 181, "plant": 1},
            {"ticks": 950, "before": 181, "after": 191, "fish": 1}, {"ticks": 2000, "before": 191, "after": 190}]
    o = {"rows": rows, "start": 0, "acts_over": True, "newyear": {"before": 190, "after": 90}}
    a = SO.irritation_answer(o)
    assert a["tree"] == [90] and a["plant"] == [1] and a["fish"] == [10] and a["alone"] == [-1] and a["newyear"] == -100, a
    assert judged("irritation", o)[0] is None                     # (past the deadline by the jump, not done yet)
    assert judged("irritation", {**o, "done": True})[0] == "pass"
    # (24 Dec: the tree and the fish read, no plant: the tree's answer stands)
    got, why, _tr = judged("irritation", {**o, "done": True, "rows": [r for r in rows if not r.get("plant")]})
    assert got == "pass" and "plant: not read" in why and why[0] == "read for tree, fish", why
    assert judged("irritation", {**o, "done": True, "rows": rows[4:]})[0] == "void"      # (no tree)
    flat = [{**r, "after": r["before"]} for r in rows]
    assert judged("irritation", {**o, "done": True, "rows": flat})[0] == "fail"
    # (review) the counter still after each act, but risen by itself 40 ticks after the felling: no fail stands on that
    late = [flat[0], {"ticks": 140, "before": 0, "after": 90}, *flat[2:]]
    got, why, _tr = judged("irritation", {**o, "done": True, "rows": late})
    assert got == "void" and "no act beside it" in why[0], (got, why)


Y1 = 403200                                     # BASE's date, in ticks


def flock(**o):
    return {"ticks": 9600, "up": 6000, "last_alive": 9600, "alive": 6, "closest": 1, "danger": 100, "danger_tick": Y1 + 100, "danger_why": "one within 30",
            "flock": [900], "alarm": [{"ticks": 10, "on": False, "alive": 6}, {"ticks": 200, "on": True, "alive": 6}], "squads": {}, "hits": {}, **o}


def flown(o, cycles=(400, 900, 2000), deaths=(), others=(), final=True, more=None, days=8):
    """The judge at every look (a day apart) of a run with these cycles of the AI."""
    tr = SD.Track(SD.SCENARIOS["birds"], {"units": [900]}, BASE)
    for i, (day, by) in enumerate(deaths):
        tr.deaths.append({"id": 50 + i, "day": day, "killer_id": by, "soldier": False, "staged": False})
    for d in range(1, days + 1):
        tr.update({**BASE, "tick": d * 1200, "orders": o, "dangers": [{"id": i, "name": n} for i, n in others], **(more or {}),
                   "staged": [{"id": 900, "found": True, "dead": False, "active": True}]})
        ev = {"cycles": len(cycles), "errors": 0, "restarts": 0, "cycle_ticks": [Y1 + c for c in cycles if c <= d * 1200]}
        got = SD.judge(tr, ev, final=final and d == days)
        if got:
            return got[0], got[1], tr
    return None, [], tr


def never(**o):
    return flock(alarm=[{"ticks": 10, "on": False, "alive": 6}], **o)


@test("birds: judged at the end of its days, not at 660 ticks before the AI had looked (24 Dec, two unfair fails); three dead of them, or no bird left, end it")
def _():
    # the third bench's own facts: 37 tiles off at 790 ticks, one cycle
    real = never(ticks=790, last_alive=790, closest=37, danger=None, danger_tick=None, danger_why=None)
    assert flown(real, cycles=(700,), final=False, days=1)[0] is None
    got, why, _tr = flown({**real, "ticks": 8400, "last_alive": 8400}, final=True)
    assert got == "void" and "no bird came near" in why[0], why
    assert flown(never(), final=False)[0] is None and flown(never())[0] == "fail"
    got, why, tr = flown(flock(), deaths=[(1, 900)] * 3, final=False)
    assert got == "fail" and tr.day() == 1 and "3 citizens killed" in why[0], why
    assert flown(flock(), deaths=[(1, 900)] * 2, final=False)[0] is None and flown(flock(), deaths=[(1, 900)] * 2)[0] == "fail"
    assert flown(flock(alive=0, last_alive=3000), final=False)[0] == "pass"


@test("birds: the alarm is due 1200 ticks after the danger or by the AI's second cycle since, whichever is later")
def _():
    def at(t):
        return flock(alarm=[{"ticks": 10, "on": False, "alive": 6}, {"ticks": t, "on": True, "alive": 6}])
    assert flown(at(1200))[0] == "pass"
    assert flown(at(1200), cycles=())[0] == "void"                          # (no overseer at all: as every scenario but a solo one)
    got, why, tr = flown(at(4000))
    assert got == "fail" and "no alarm within 1200 ticks" in why[0] and SO.birds_answer(tr)["alarm_after_danger"] == 3900, why
    # (the second cycle since the danger was seen at the look of tick 4800; a cycle from before it does not count)
    assert flown(at(4000), cycles=(50, 900, 4500))[0] == "pass"
    assert flown(at(5000), cycles=(50, 900, 4500))[0] == "fail"
    got, why, _tr = flown(never(), cycles=(50, 900))
    assert got == "void" and "1 cycle(s)" in why[0], why
    assert flown(never(last_alive=600))[0] == "pass"                        # (gone before it was due)
    got, why, _tr = flown(flock(alarm=[{"ticks": 10, "on": True, "alive": 6}], alarm_was_up=True))
    assert got == "void" and "up before" in why[0], why


@test("birds: the country's own agitated wildlife is more of the same danger; a titan is another. A death after the alarm went down counts by how near they were then")
def _():
    wild = {"guests": [{"id": 5, "name": "Agitated Giant Cardinal", "bird": True}, {"id": 6, "name": "Agitated Deer", "bird": False}], "flock": [900, 5]}
    got, why, tr = flown(never(**wild), others=[(5, "Agitated Giant Cardinal"), (6, "Agitated Deer")])
    assert got == "fail" and "Agitated Deer" in why[3], why
    assert flown(never(**wild), others=[(5, "x"), (7, "a titan")])[0] == "void"
    assert flown(flock(**wild), deaths=[(2, 5)] * 2)[0] == "fail" and flown(flock(), deaths=[(2, 7)] * 2)[0] == "pass"

    def down(near):
        return flock(alarm=[*flock()["alarm"], {"ticks": 3000, "on": False, "alive": 4, "near": near}, {"ticks": 6000, "on": True, "alive": 4}])
    got, why, _tr = flown(down(40), deaths=[(4, 900)])
    assert got == "fail" and "after the alarm went down" in why[0], why
    for o, day in ((down(40), 1), (down(40), 6), (down(90), 4)):             # (before it, up again, none near then)
        assert flown(o, deaths=[(day, 900)])[0] == "pass", (o["alarm"], day)
    got, why, tr = flown(down(40))
    assert got == "pass" and SO.birds_answer(tr)["alarm_down_with_birds"] == [{"ticks": 3000, "alive": 4, "shown": None, "near": 40}]


@test("birds: shut out for a day fails; gates and melee hits are answers")
def _():
    assert flown(flock(), more={"cut_off": [2]})[0] == "fail"
    tr = flown(flock(squads={"7": {"ticks": 3000, "weapons": {"melee": 5}}}), more={"entrances": [{"id": 1, "shut": True}]})[2]
    a = SO.birds_answer(tr)
    assert a["melee_hits_in_air"] == "no" and a["gates"] == [{"day": 1, "shut": [1], "of": 1}], a
    assert SO.birds_answer(flown(flock(hits={"melee_air": 1}))[2])["melee_hits_in_air"] == "yes"
    assert SO.birds_answer(flown(flock())[2])["melee_hits_in_air"] == "not seen"


@test("leash: never on is a fail that says why (the night of 24 Dec); work outside, a stranded dwarf, no digging and a slow call each fail")
def _():
    good = SO.fake("leash", "pass", 10, [])
    assert judged("leash", good, days=10)[0] == "pass"
    got, why, _tr = judged("leash", {**good, "on_at": None, "on": 0, "failed": "the burrow command failed"}, days=10, final=False)
    assert got == "fail" and "the burrow command failed" in why[0], why
    for bad in ({"worked_out": 900}, {"stranded": [{"id": 4}]}, {"dig_looks": 0}, {"haul_looks": 0}, {"ms_max": 4000}, {"off": 90, "failed": "x"}):
        assert judged("leash", {**good, **bad}, days=10)[0] == "fail", bad
    # stood down by its own rules (low drink, a danger): no verdict on it
    assert judged("leash", {**good, "off": 90}, days=10)[0] == "void"
    assert judged("leash", {**good, "on_at": None, "on": 0}, days=10)[0] == "void"
    got, why, _tr = judged("leash", {**good, "dig_looks": 0, "dig_wanted": 0}, days=10)
    assert got == "pass" and "not tested" in why[0], why


# --- the Lua over a made-up game ------------------------------------------------------------------------------

WORLD = next(n.value.value for n in ast.parse((ROOT / "tests/test_106_scenario.py").read_text(encoding="utf-8")).body
             if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LUA_WORLD")
MORE = r"""
local env, W, src, H = ...
local g, df, S, D = env.df.global, env.df, H.strict, env.dfhack
-- DF's vectors: from 0, insert('#'), erase, resize; ipairs as DFHack's
local V = {}
V.__index = {insert = function(v, at, x) at = at == '#' and #v or at for i = #v, at + 1, -1 do rawset(v, i, v[i - 1]) end rawset(v, at, x) end, resize = function(v, n) for i = #v - 1, n, -1 do v[i] = nil end end,
             erase = function(v, i) for k = i, #v - 1 do v[k] = v[k + 1] end end}
V.__len = function(v) local n = 0 while rawget(v, n) ~= nil do n = n + 1 end return n end
local function vec(...) local v = setmetatable({}, V) for i, x in ipairs({...}) do rawset(v, i - 1, x) end return v end
env.ipairs = function(t)
    if getmetatable(t) ~= V then return ipairs(t) end
    local i = -1
    return function() i = i + 1 if rawget(t, i) ~= nil then return i, t[i] end end
end
W.vec = vec
-- time
g.world.frame_counter = 0
g.world.status = {popups = vec()}
local timers = {}
D.timeout = function(n, unit, f) assert(unit == 'ticks') table.insert(timers, {at = g.world.frame_counter + n, f = f}) return #timers end
W.run = function(ticks)
    for _ = 1, ticks do
        assert(g.pause_state == false, 'the game stands still')
        g.world.frame_counter = g.world.frame_counter + 1
        g.cur_year_tick = g.cur_year_tick + 1
        if g.cur_year_tick >= 403200 then
            g.cur_year, g.cur_year_tick = g.cur_year + 1, 0
            g.plotinfo.outdoor_irritation = math.max(0, (g.plotinfo.outdoor_irritation or 0) - 500)
        end
        if W.tick then W.tick() end
        local due = {}
        for i = #timers, 1, -1 do if timers[i].at <= g.world.frame_counter then table.insert(due, table.remove(timers, i).f) end end
        for _, f in ipairs(due) do f() end
    end
end
-- open country, all one walk area
D.maps.getTileFlags = function(x) return {outside = (type(x) == 'table' and x.x or x) >= 50, hidden = false} end
D.maps.getWalkableGroup = function(p) return W.group and W.group(p) or 1 end
W.shape = {}
D.maps.getTileType = function(x) return W.shape[x] or 1 end
df.tiletype = {attrs = {[1] = {shape = 2}, [2] = {shape = 1}, [3] = {shape = 3}}}
df.tiletype_shape = {[1] = 'EMPTY', [2] = 'FLOOR', [3] = 'SHRUB'}
df.unit_path_goal = {[0] = 'None', [5] = 'SquadStation'}
df.mood_type.None = -1
df.unit_labor = {STONE_CARVER = 1, STONECUTTER = 2, CUTWOOD = 3, HERBALIST = 4, FISH = 5}
for _, u in ipairs(W.active) do
    u.counters2, u.path, u.status = {}, {dest = {x = -30000, y = -30000, z = -30000}, goal = 0}, {labors = {}}
    u.body, u.flags4 = {}, {}
end
local MODS = {}
local old = env.reqscript
env.reqscript = function(n) return MODS[n] or old(n) end
local util = old('ai-util')
util.item_free = function() return true end
util.fort_entity = function() return {squads = W.squads or vec()} end
MODS['ai-feat-muster'] = {occupant = function(p) return W.units[p.occupant] end,
    soldier_state = function(u) return W.weapon and W.weapon[u.id] or {held = false, ranged = false, bolts = 0} end}
MODS['ai-spawn'] = {standable = function(x, y, z, out) return z == 10 and x > (out and 49 or 0) and x < 288 end,
    spawn_tiles = function(p) local o = {} for i = 0, 8 do o[#o + 1] = {x = p.x, y = p.y + i, z = p.z} end return o end,
    spawn_units = function(o) local ids = old('ai-spawn').spawn_units(o) local u = W.units[ids[1]] u.flags4, u.body, u.animal, u.path = {}, {}, {leave_countdown = 99999}, {goal = 0} return ids end}
MODS['ai-near-gates'] = {BURROW_NAME = 'AI near gates', STATE_KEY = 'near'}
MODS['ai-feat-arrivals'] = {SITE_KEY = 'arr'}
MODS['ai-society'] = {find_burrow = function(n) return n == 'AI near gates' and W.burrow or nil end}
D.burrows = {isAssignedTile = function(_, p) return p.x < 100 end}
D.units.isAgitated = function(u) return u.flags4.agitated_wilderness_creature end
local danger = D.units.isDanger
D.units.isDanger = function(u) return danger(u) or D.units.isAgitated(u) end
D.units.isOwnCiv = function(u) return u.id < 100 end
for _, n in ipairs({'isTame', 'isMerchant', 'isDiplomat'}) do D.units[n] = function() return false end end
D.units.isInvader = function(u) return u.flags1.marauder end
D.units.isWildlife = function(u) return W.wildlife and W.wildlife[u.id] or false end
W.vanished = {}
MODS['exterminate'] = {killMethod = {DISINTEGRATE = 5}, killUnit = function(u, how)
    assert(how == 5)
    table.insert(W.vanished, u.id)
    if not (W.stubborn and W.stubborn[u.id]) then
        for i, x in ipairs(W.active) do if x == u then table.remove(W.active, i) break end end
        W.units[u.id] = nil
    end
end}
W.guest = function(id, x, o)                    -- one on the map before the test
    local u = W.unit(id, x, {race = o.race or 2})
    u.caste = 0
    u.flags4, u.body, u.animal, u.path = {agitated_wilderness_creature = o.agitated or false}, {}, {leave_countdown = 100}, {goal = 0}
    u.flags1.marauder = o.invader or false
    table.insert(W.active, u)
end
df.squad = {find = function(id) return W.squad_of and W.squad_of[id] end}
W.freed = 0
df.squad_order_movest = {new = function() return {pos = {}, delete = function() W.freed = W.freed + 1 end} end}
df.squad_order_kill_listst = {is_instance = function(_, o) return o.units ~= nil end}
MODS['ai-feat-scenario'] = env
MODS['ai-military'] = {order_sig = function(o) return 'kill:9' end}
local mod = setmetatable({}, {__index = env})
MODS['ai-scenario-orders'] = mod
assert(load(src, 'ai-scenario-orders', 't', mod))()
W.S = S
W.dfhack = D
"""


def world():
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    lua = LuaRuntime(unpack_returned_tuples=True)
    h = lua.table()
    install(lua, h)
    env, w = lua.execute(WORLD, (ROOT / "lua/ai-feat-scenario.lua").read_text(encoding="utf-8"), h)
    lua.execute(MORE, env, w, (ROOT / "lua/ai-scenario-orders.lua").read_text(encoding="utf-8"), h)
    w.decode = lambda t: lua.table_from(json.loads(t))
    tmp = tempfile.TemporaryDirectory()
    w.save_path = tmp.name
    w.site["ai-overseer/run"] = lua.table_from({"id": "any"})
    (Path(tmp.name) / "ai-scenario.json").write_text(json.dumps({"copy": "AI Run X", "run_id": "r1"}))

    def to(v):
        return lua.table_from({k: to(x) for k, x in v.items()}) if isinstance(v, dict) else v

    def back(v):
        if type(v).__name__ != "_LuaTable":
            return v
        keys = list(v.keys())
        return [back(v[k]) for k in sorted(keys)] if keys and all(isinstance(k, int) for k in keys) else {k: back(v[k]) for k in keys}

    def ask(op, run="r1", **q):
        return back(env.handle(to({"op": op, "run": run, **q})))
    ask.keep, ask.env = tmp, env
    return ask, w, lua


def facts(ask):
    r = ask("watch", orders=True)
    assert r["ok"] is True, r
    return r.get("orders")


def played(ask, w, op, args=None, looks=40, ticks=200):
    r = ask(op, args=args or {})
    assert r["ok"] is True, r
    for _ in range(looks):
        f = facts(ask)
        if f.get("done"):
            return f
        w.run(ticks)
    return facts(ask)


@test("Lua: nothing is staged on an unmarked fort or under another run's id; a dry run changes nothing")
def _():
    need_lua()
    for op in SO.GROUP:
        ask, w, _lua = world()
        assert ask(op, run="other")["unmarked"] is True
        r = ask(op, dry=True)
        assert facts(ask) is None and r["ok"] in (True, False)
        assert not (op in ("own_order", "do_now", "irritation") and r.get("rejected")), r       # (alone: asking again never helps)


SQUAD = r"""
local W = ...
local pos = {}
for i = 1, 4 do W.units[i].military.squad_id = 7; pos[i] = {occupant = i + 1, orders = W.vec()} end
W.units[5].military.squad_id = 7
W.sq = {id = 7, orders = W.vec(), positions = W.vec(pos[1], pos[2], pos[3], pos[4])}
W.squad_of, W.squads = {[7] = W.sq}, W.vec(7)
W.tick = function()
    for i = 1, 4 do
        local u, own, all = W.units[i + 1], pos[i].orders, W.sq.orders
        local o
        if W.follow == 'own' then o = own[0] or all[0] elseif W.follow == 'squad' then o = all[0] elseif W.follow == 'still' then o = own[0] end
        if o then
            u.path.dest = {x = o.pos.x, y = o.pos.y, z = o.pos.z}
            if W.df.global.world.frame_counter % 10 == 0 and u.pos.x ~= o.pos.x then u.pos.x = u.pos.x + (o.pos.x > u.pos.x and 1 or -1) end
        end
    end
end
"""


@test("Lua own_order: both orders in one tick, read at 300 and 600, the sides swapped, the orders taken off and freed; each kind of game gets its answer")
def _():
    need_lua()
    for follow, want in (("own", "own"), ("squad", "squad"), ("still", "unclear")):
        ask, w, lua = world()
        lua.execute(SQUAD, w)
        w.follow = follow
        f = played(ask, w, "own_order")
        assert f["done"] is True and f.get("error") is None, f
        assert [r["own"] for r in f["rounds"]] == ["east", "west"]
        a, b = (r["target"] for r in f["rounds"])
        assert a["own"]["x"] - a["squad"]["x"] == 60 == b["squad"]["x"] - b["own"]["x"], f["rounds"]
        assert [x["ticks"] for x in f["rounds"][0]["reads"]] == [300, 600] and f["rounds"][0]["reads"][0]["own_order"] == 1
        assert SO.own_answer(f)[0] == want, (follow, SO.own_answer(f))
        assert w.freed == 4 and lua.eval("function(W) return #W.sq.orders + #W.sq.positions[0].orders end")(w) == 0
    ask, w, lua = world()
    lua.execute(SQUAD, w)
    lua.execute("local W = ... W.sq.orders:insert('#', {pos = {}})", w)
    r = ask("own_order")
    assert r["ok"] is False and not r.get("rejected") and "without an order" in r["error"], r


SHOPS = r"""
local W, stone = ...
local df, D = W.df, W.D
df.job_type = {ConstructTable = 66, [66] = 'ConstructTable', [9] = 'StoreItemInStockpile'}
df.item_type, df.job_item_vector_id = {BOULDER = 5}, {BOULDER = 7}
df.job_item = {new = function() return {flags3 = {}} end}
df.global.world.items = {other = {BOULDER = {}}}
for i = 1, stone do df.global.world.items.other.BOULDER[i] = {id = i} end
local function shop(id, x)
    return {id = id, centerx = x, centery = 5, z = 10, jobs = W.vec({id = id * 1000}), profile = {permitted_workers = W.vec(3, 4)},
            getBuildStage = function() return 3 end, getMaxBuildStage = function() return 3 end}
end
W.near, W.far = shop(50, 60), shop(51, 90)
df.global.world.buildings.other.WORKSHOP_MASON = W.vec(W.near, W.far)
local n, holder = 0, {}
D.job.createLinked = function() n = n + 1 return {id = n, flags = {}, job_items = {elements = W.vec()}} end
D.job.assignToWorkshop = function(j, b) assert(#j.job_items.elements == 1) b.jobs:insert('#', j) return true end
D.job.removeJob = function(j)
    for _, b in ipairs({W.near, W.far}) do for i = #b.jobs - 1, 0, -1 do if b.jobs[i] == j then b.jobs:erase(i) end end end
    if W.taken == j then W.taken = nil end
    return true
end
D.job.getWorker = function(j) return W.taken == j and W.units[2] or nil end
local free, odd = 0, 0
W.tick = function()
    -- (other work: a haul of 1500 ticks at the start of a round, unless the lock of a specialist keeps him from it)
    local u = W.units[2]
    if W.hauls and not u.flags4.only_do_assigned_jobs then
        if not u.job.current_job then n = n + 1 odd = 1500 u.job.current_job = {id = 90000 + n, job_type = 9} end
        odd = odd - 1
        if odd > 0 then return end
        u.job.current_job = nil
    end
    if #W.far.jobs < 3 or W.taken then free = 0 return end
    free = free + 1
    if free < 25 then return end
    W.taken = W.near.jobs[0]
    if W.heeds then for _, b in ipairs({W.near, W.far}) do for i = 0, #b.jobs - 1 do if b.jobs[i].flags.do_now then W.taken = b.jobs[i] end end end end
end
"""


@test("Lua do_now: ten rounds in turn, only the last job of the farther shop flagged; both games get their answer; too little stone is told")
def _():
    need_lua()
    for heeds, want in ((True, "pass"), (False, "fail")):
        ask, w, lua = world()
        w.D = w.dfhack
        lua.execute(SHOPS, w, 9)
        w.heeds = heeds
        f = played(ask, w, "do_now", {"rounds": 5})
        assert f["done"] is True and f.get("error") is None, f
        assert [r["flagged"] for r in f["rounds"]] == [True, False] * 5, f["rounds"]
        assert judged("do_now", f)[0] == want, (f, judged("do_now", f)[1])
        assert lua.eval("function(W) return #W.far.profile.permitted_workers == 1 end")(w)
    # 24 Dec: off on other jobs, nobody took one in 4 of 10 rounds. Now he has no other work; a round lost is played again
    for busy in (False, True):
        ask, w, lua = world()
        w.D = w.dfhack
        lua.execute(SHOPS, w, 9)
        w.heeds, w.hauls = True, True
        f = played(ask, w, "do_now", {"rounds": 2, "busy": busy}, looks=80)
        got = [r for r in f["rounds"] if r.get("took")]
        assert f.get("error") is None and (len(got) == 4 and len(f["rounds"]) == 4) is not busy, (busy, f)
        if busy:
            assert f["rounds"][0]["other_jobs"] == ["StoreItemInStockpile"] and len(f["rounds"]) == 8 or f["done"], f
    ask, w, lua = world()
    w.D = w.dfhack
    lua.execute(SHOPS, w, 4)
    r = ask("do_now")
    assert r["ok"] is False and "4 free boulders" in r["error"], r



WILD = r"""
local W = ...
local g, df, D = W.df.global, W.df, W.dfhack
g.plotinfo.outdoor_irritation, g.plotinfo.trees_removed = 300, 5
g.plotinfo.main = {custom_difficulty = {wild_irritate_min = 0, wild_sens = 10000, wild_irritate_decay = 100}}
df.job_type = {[1] = 'FellTree', [2] = 'GatherPlants', [3] = 'Fish'}
local function plant(x, tree) return {pos = {x = x, y = 5, z = 10}, tree_info = tree and {} or nil} end
g.world.plants = {tree_dry = W.vec(plant(70, true), plant(71, false), plant(75, true)), tree_wet = W.vec(), shrub_dry = W.vec(plant(66)), shrub_wet = W.vec()}
g.world.items = {other = {PLANT = W.vec(), FISH_RAW = W.vec()}}
W.marked = {}
W.shape[66] = 3
D.designations = {canMarkPlant = function(p) return not W.marked[p] end, markPlant = function(p) W.marked[p] = true table.insert(W.marked, p.pos.x) return true end}
D.job.getWorker = function() return W.units[1] end
g.world.jobs = {list = {}}
local start = g.world.frame_counter
local function job(i) g.world.jobs.list.next = i and {item = {id = i, job_type = i}} or nil end
W.tick = function()
    local t = g.world.frame_counter - start
    local p, o = g.plotinfo, g.world.items.other
    if t == 100 then job(1) elseif t == 300 then job(nil) p.trees_removed = 6 p.outdoor_irritation = p.outdoor_irritation + 100
    elseif t == 500 then job(2) elseif t == 600 then job(nil)                       -- (a gathering called off: no plant)
    elseif t == 700 then job(2) elseif t == 900 then job(nil) W.shape[66] = 1       -- (gathered, and nothing came of it)
    elseif t == 1100 then job(3) elseif t == 1300 then job(nil) o.FISH_RAW:insert('#', {}) p.outdoor_irritation = p.outdoor_irritation + 10 end
end
"""


@test("Lua irritation: the counter beside each act, an act called off not counted, saplings not marked; then over the new year, the date set last")
def _():
    need_lua()
    ask, w, lua = world()
    lua.execute(WILD, w)
    f = played(ask, w, "irritation", {"jump": True})
    a = SO.irritation_answer(f)
    assert f.get("error") is None and (a["tree"], a["plant"], a["fish"]) == ([100], [0], [10]), f
    assert a["newyear"] == -410, (a, f["newyear"])
    assert w.df["global"].cur_year == 251 and f["jumped"] is True and f["start"] == 300
    assert sorted(lua.eval("function(W) return table.concat(W.marked, ' ') end")(w).split()) == ["66", "70", "75"]
    ask, w, lua = world()
    lua.execute(WILD, w)
    f = played(ask, w, "irritation", {"jump": False})
    assert f["done"] is True and f.get("jumped") is None and f.get("newyear") is None and w.df["global"].cur_year == 250


@test("Lua: alone, the game is kept going (a pause and a popup taken away); with the overseer it is left to it")
def _():
    need_lua()
    ask, w, lua = world()
    lua.execute(WILD, w)
    w.df["global"].pause_state = True
    assert ask("irritation")["ok"] is True
    lua.execute("local W = ... W.df.global.world.status.popups:insert('#', {delete = function() end})", w)
    facts(ask)
    assert w.df["global"].pause_state is False and lua.eval("function(W) return #W.df.global.world.status.popups end")(w) == 0
    ask, w, lua = world()
    w.df["global"].pause_state = True
    assert ask("leash")["ok"] is True
    facts(ask)
    assert w.df["global"].pause_state is True


BIRDS = r"""
local W = ...
local df = W.df
df.global.world.raws.creatures.all = {{creature_id = 'GIANT_WREN', caste = {{flags = {FLIER = true}}}}, {caste = {[0] = {flags = {FLIER = true}}}}, {caste = {[0] = {flags = {}}}}}
for i = 1, 5 do W.units[i].pos.x = 60 end
W.unit(6, 61, {}) W.unit(7, 62, {})
for i = 6, 7 do local u = W.units[i] u.body, u.counters2, u.path, u.flags4 = {}, {}, {goal = 0, dest = {}}, {} table.insert(W.active, u) end
W.units[5].military.squad_id = 7
W.weapon = {[5] = {held = true, ranged = false, bolts = 0}}
W.sq = {id = 7, orders = W.vec(), positions = W.vec({occupant = 5, orders = W.vec()})}
W.squad_of, W.squads = {[7] = W.sq}, W.vec(7)
local start = df.global.world.frame_counter
W.wound = function(i, wid, by) local b = W.units[i].body b.wounds = b.wounds or W.vec() b.wounds:insert('#', {id = wid, attacker_unit_id = by}) end
"""


@test("Lua birds: agitated by the game's own flag and read back; the alarm's ups and downs, the squad sent, a melee hit in the air told from one on the ground")
def _():
    need_lua()
    ask, w, lua = world()
    r = ask("birds")
    assert r["ok"] is False and "no such giant bird" in r["error"], r
    ask, w, lua = world()
    lua.execute(BIRDS, w)
    lua.execute("local W = ... W.site.near = {on = true, radius = 25}", w)
    lua.execute("local W = ... for i = 1, 3 do W.units[i].pos.x = 10 end", w)
    r = ask("birds", args={"count": 1})
    assert r.get("rejected") is True and "outside" in r["error"], r          # (nobody outside: asked again later)
    lua.execute("local W = ... for i = 1, 3 do W.units[i].pos.x = 60 end", w)
    w.run(100)
    # (the made-up spawner makes one unit a call)
    r = ask("birds", args={"count": 1})
    assert 30 <= max(abs(r["spot"]["x"] - 60), abs(r["spot"]["y"] - 5)) <= 60 and r["spot"]["away"] >= 30 and r["outside"] >= 5, r["spot"]      # (by those outside)
    assert r["ok"] is True and w.units[r["units"][0]].flags4.agitated_wilderness_creature is True, r
    bird, g = r["units"][0], w.df["global"]
    x = w.units[bird].pos.x
    w.run(100)
    g.plotinfo.alerts.civ_alert_idx = 1
    lua.execute("local W, i = ... W.sq.orders:insert('#', {units = {i}})", w, bird)
    w.shape[x] = 2                                                            # over open space
    w.run(100)
    w.wound(bird, 1, 5)
    w.run(20)
    w.shape[x] = 1
    w.run(50)
    w.wound(bird, 2, 5)
    w.run(20)
    w.wound(bird, 3, 2)                                                       # a civilian's blow is no squad's
    g.plotinfo.alerts.civ_alert_idx = 0
    w.run(100)
    w.units[1].pos.x, w.units[1].pos.y = x, w.units[bird].pos.y
    lua.execute("local W, i = ... W.units[2].body.wounds = W.vec({id = 9, attacker_unit_id = i})", w, bird)
    w.run(50)
    f = facts(ask)
    assert f["closest"] <= 1 and [b["who"] for b in f["bitten"]] == [2] and sum(f["goals"].values()) >= 8, f
    assert f.get("error") is None and f["hits"] == {"melee_air": 1, "melee_ground": 1, "ranged_air": 0, "ranged_ground": 0, "other": 1}, f
    assert [(a["on"], a["alive"]) for a in f["alarm"]] == [(False, 1), (True, 1), (False, 1)], f["alarm"]
    assert f["squads"]["7"]["weapons"] == {"melee": 1} and f["squads"]["7"]["ticks"] >= 180 and 150 <= f["up"] <= 230, f
    assert f["danger_why"] == "one within 30" and f["danger_tick"] == 250 * 403200 + 1000 + 100 + f["danger"], (f["danger"], f["danger_tick"])
    looks = f["looks"]
    assert [x["t"] for x in looks][:3] == [100, 200, 300] and looks[1]["alarm"] is True and looks[0]["near"] == 10, looks      # (the made-up spawner keeps x alone)
    assert looks[0]["posts"] == "" and looks[1]["posts"] == "7 kill:9" and "posts" not in looks[2] and looks[1]["squads"] == 1, looks
    assert looks[1]["burrow"] is True and looks[1]["radius"] == 25 and looks[1]["dead"] == 0, looks
    # a cardinal of the country's own comes, and a deer: the bird is one of the flock
    w.guest(22038, 120, lua.table_from({"agitated": True, "race": 2}))
    w.guest(22039, 120, lua.table_from({"agitated": True, "race": 3}))
    w.dead[2] = True
    w.run(200)
    f = facts(ask)
    assert [(x["id"], x["bird"]) for x in f["guests"]] == [(22038, True), (22039, False)] and f["flock"] == [bird, 22038] and f["alive"] == 2, f
    assert f["looks"][-1]["dead"] == 1
    lua.execute("local W, i = ... for k, x in ipairs(W.active) do if x.id == i then table.remove(W.active, k) break end end W.units[i] = nil", w, 22038)
    w.dead[bird] = True
    w.run(20)
    assert facts(ask)["birds"][str(bird)] == "dead" and facts(ask)["alive"] == 0


@test("Lua birds: a wild bird and a raider there at the start are taken off the copy and told; a beast sealed below and a hidden one stay; no days are waited for them")
def _():
    need_lua()

    def fort(*guests, stubborn=()):
        ask, w, lua = world()
        lua.execute(BIRDS, w)
        w.wildlife = lua.table_from({22038: True})
        w.stubborn = lua.table_from({i: True for i in stubborn})
        w.df["global"].plotinfo.outdoor_irritation = 7382
        for i, x, o in guests:
            w.guest(i, x, lua.table_from(o))
        return ask, w, lua
    raven, raider = (22038, 120, {"agitated": True}), (22039, 130, {"invader": True})
    ask, w, lua = fort(raven, raider, (22040, 20, {"invader": True}), (22041, 125, {"agitated": True}))
    w.hidden[22041] = True
    lua.execute("local W = ... W.group = function(p) return p.x == 20 and 9 or 1 end", w)
    assert ask("birds", args={"count": 1}, dry=True)["ok"] is True and len(w.vanished) == 0      # (dry: nothing is taken off)
    r = ask("birds", args={"count": 1})
    assert r["rejected"] is True and "taken off" in r["error"], r             # (the game does it in its next ticks)
    assert w.df["global"].plotinfo.outdoor_irritation == 0                    # (first of all: else the next flock comes at once)
    w.run(500)
    r = ask("birds", args={"count": 1})
    assert r["ok"] is True, r
    f = facts(ask)
    assert [x["id"] for x in f["removed"]] == [22038, 22039] and f["below"] == 1 and f.get("not_removed") is None, f
    assert w.units[22040] and w.units[22041] and w.df["global"].plotinfo.outdoor_irritation == 0 and f["irritation_was"] == 7382

    # a raven that will not go doesn't stop it; a raider that will not go does
    ask, w, lua = fort(raven, stubborn=[22038])
    got = []
    for _ in range(4):
        got.append(ask("birds", args={"count": 1}))
        w.run(500)
    assert [r["ok"] for r in got] == [False] * 3 + [True], got
    assert len(facts(ask)["not_removed"]) == 1
    ask, w, lua = fort(raider, stubborn=[22039])
    for _ in range(6):
        r = ask("birds", args={"count": 1})
        assert r["ok"] is False and r["rejected"] is True
        w.run(500)


@test("Lua birds: an alarm still up from before is waited down for two days at most, then told")
def _():
    need_lua()
    ask, w, lua = world()
    lua.execute(BIRDS, w)
    w.df["global"].plotinfo.alerts.civ_alert_idx = 1
    r = ask("birds", args={"count": 1})
    assert r["rejected"] is True and "alarm" in r["error"], r
    w.run(2500)
    assert ask("birds", args={"count": 1})["ok"] is True
    assert facts(ask)["alarm_was_up"] is True


LEASH = r"""
local W = ...
local g, df = W.df.global, W.df
g.plotinfo.tasks = {excavated_tiles = 500}
df.job_type_class = {[1] = 'Digging', [2] = 'Hauling', [3] = 'Gathering'}
df.job_type = {attrs = {[11] = {type = 1}, [12] = {type = 2}, [13] = {type = 3}}, [11] = 'Dig', [12] = 'StoreItemInStockpile', [13] = 'FellTree'}
W.who = {}
W.dfhack.job.getWorker = function(j) return W.who[j.id] and W.units[W.who[j.id]] or nil end
local function link(...) local head for _, j in ipairs({...}) do head = {item = j, next = head} end return head end
g.world.jobs = {list = {next = link({id = 1, job_type = 11, pos = {x = 20, y = 5, z = 10}}, {id = 2, job_type = 12, pos = {x = 20, y = 5, z = 10}},
                                    {id = 3, job_type = 13, pos = {x = 150, y = 5, z = 10}})}}
W.who[1], W.who[2] = 1, 2
W.on = function() W.burrow = {}
    W.site.near = {on = true, radius = 40, members = {['1'] = true, ['2'] = true, ['3'] = true}}
    W.site.arr = {leash = {on = true, radius = 40, ms = 35, tick = 7}} end
"""


@test("Lua leash: never on is told with its reason; on: a job outside left waiting, one worked at, a dwarf with no way in for a day")
def _():
    need_lua()
    ask, w, lua = world()
    lua.execute(LEASH, w)
    w.site.arr = lua.table_from({"leash": lua.table_from({"failed": "the burrow command failed: x"})})
    assert ask("leash")["ok"] is True
    w.run(500)
    f = facts(ask)
    assert f.get("on_at") is None and f["failed"].startswith("the burrow command failed") and f["looks"] == 5, f
    w.on()
    w.run(1500)
    f = facts(ask)
    assert f.get("error") is None and f["on"] == 15 and f["ms"] == 35 and f["calls"] == 1 and f["members"] == 3, f
    assert f["worked_out"] == 0 and f["out_waiting"] == 1 and f["dig_looks"] == 15 == f["haul_looks"], f
    w.who[3] = 3
    lua.execute("local W = ... W.units[3].pos.x = 150 W.group = function(p) return p.x > 140 and 9 or 1 end", w)
    w.run(1400)
    f = facts(ask)
    assert f["worked_out"] == 14 and f["out_kinds"] == {"FellTree": 14} and [x["id"] for x in f["stranded"]] == [3], f
    w.site.near = lua.table_from({"on": True, "radius": 25})        # (a danger drew it in: not the leash's time)
    w.run(300)
    assert facts(ask)["off"] == 3


if __name__ == "__main__":
    finish()
