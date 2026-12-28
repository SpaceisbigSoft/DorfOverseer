"""(0.107.1) A beast that stays: the bench's Cyclops walked off the map three times on
23 Dec (runs scn-20261223144228-8b86, -152854-29cd, -155337-2b9f), a marauder with
its countdown to leaving at 99999, while goblins set down by the same route stayed.

  * lua/ai-beast-stay.lua: the goblins' flags (then other ways) put on, the way off
    undone, each look noted; used by the bench's beasts and by the invited one;
  * the judge: a surface beast that walked off by itself is no pass;
  * the gates: a semi-megabeast counts as a great danger at them, and against one that
    breaks doors the gatehouse's bridge is raised at once, not by a dwarf's pull;
  * the brain's answer to a Cyclops that comes and stays, on that fort's own report.

    python tests/test_1071_beast.py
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
import planner  # noqa: E402
import scenario_defs as SD  # noqa: E402
from planner_core import Memory  # noqa: E402

NEW = "ai-beast-stay.lua"


def lua_src(name):
    return (ROOT / "lua" / name).read_text(encoding="utf-8")


def names_of(path):
    """A test file's names, its tests not run."""
    import harness
    g = {"__file__": str(ROOT / "tests" / path), "__name__": "rig"}
    real, harness.test = harness.test, lambda name, *_a, **_k: lambda fn: fn
    try:
        exec(compile((ROOT / "tests" / path).read_text(encoding="utf-8"), path, "exec"), g)
    finally:
        harness.test = real
    return g


def run_in(env, text):
    """`text`, a Lua expression, in the runtime env came from."""
    return env.load("return " + text)()


# --- made to stay --------------------------------------------------------------------------

WORLD = r"""
local src, H, S = ...
local W = {tick = 1000, units = {}, timers = {}, halted = false, evil = 42, teleports = {}, speaks = true}
local env = setmetatable({}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {unit = {find = function(id) return W.units[id] end},
    unit_path_goal = {[-1] = 'None', [7] = 'WildernessRoamer', [131] = 'ChaseOpponent', None = -1},
    historical_entity_type = {Civilization = 0},
    global = {world = {entities = {all = {{id = 42, type = 0, entity_raw = {code = 'EVIL'}}}}}}}
env.dfhack = {units = {isDead = function(u) return W.dead == true end,
        teleport = function(u, p) table.insert(W.teleports, p.x) u.pos.x, u.pos.y, u.pos.z = p.x, p.y, p.z return true end},
    timeout = function(n, _, f) table.insert(W.timers, {at = W.tick + n, f = f}) return #W.timers end}
local mods = {['ai-util'] = {now_tick = function() return W.tick end},
    ['ai-status'] = {is_halted = function() if W.halted == 'error' then error('x') end return W.halted end},
    ['ai-last-seen'] = {edge_distance = function(x, y) return math.min(x, y, 287 - x, 287 - y) end},
    ['ai-spawn'] = {spawn_tiles = function(p) return {{x = p.x, y = p.y, z = p.z}} end}}
env.reqscript = function(n) return mods[n] or error('no ' .. n) end
assert(load(src, 'ai-beast-stay', 't', env))()
W.S = env
local function vec() return {resize = function(self, n) for i = #self, n + 1, -1 do self[i] = nil end end, 1, 2, 3} end
function W.unit(id, x, y)
    local u = H.strict('unit', {id = id, race = 1, civ_id = -1, hist_figure_id = -1, invasion_id = -1, pos = {x = x, y = y, z = 170},
        flags1 = {}, flags2 = {}, flags3 = {}, flags4 = {}, opponent = {unit_id = -1}, meeting = {state = 0},
        enemy = {caste_flags = {CAN_SPEAK = W.speaks, CAN_LEARN = W.speaks}, army_controller_id = -1},
        animal = {leave_countdown = 0, vanish_countdown = 0, population = {population_idx = -1}},
        path = {goal = -1, dest = {x = -30000, y = -30000, z = -30000}, path = {x = vec(), y = vec(), z = vec()}}})
    W.units[id] = u
    return u
end
function W.go(n)
    for _ = 1, n do
        W.tick = W.tick + 1
        if W.each then W.each() end
        for _, t in ipairs(W.timers) do if t.f and t.at <= W.tick then local f = t.f t.f = nil f() end end
    end
end
function W.live() local n = 0 for _, t in ipairs(W.timers) do if t.f then n = n + 1 end end return n end
return W
"""


def world(speaks=True):
    need_lua()
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    L = LuaRuntime(unpack_returned_tuples=True)
    H = L.table()
    install(L, H)
    W = L.execute(WORLD, lua_src(NEW), H)
    W.speaks = speaks
    u = W.unit(900, 40, 150)
    return L, W, u


def stay(L, W, **kw):
    return W.S.stay(900, L.table_from({"x": 40, "y": 150, "z": 170}), kw.get("days"))


def head_off(u, x=0):
    u.path.dest.x, u.path.dest.y, u.path.dest.z = x, 150, 170
    u.path.goal = 7


@test("lua: a beast set down gets all the flags the goblins had, not marauder alone; what sends one home is off")
def _():
    L, W, u = world()
    u.flags1.forest, u.flags2.roaming_wilderness_population_source, u.flags3.no_meandering = True, True, True
    ok, way = stay(L, W)
    f = u.flags1
    assert ok is True and way == "invader"
    assert f.marauder and f.active_invader and f.invader_origin and not f.forest
    assert not u.flags2.roaming_wilderness_population_source and not u.flags3.no_meandering
    assert u.animal.leave_countdown == 99999 and u.civ_id == -1
    made = W.S.facts(900).log[1]
    assert made.what == "as made" and "forest" in made.flags and made.leave == 0, dict(made)


@test("lua: heading off: turned round with the next way each time, set back from the edge, each told; N times, then no more")
def _():
    L, W, u = world()
    stay(L, W)
    W.go(50)
    assert W.S.facts(900).tries == 0
    head_off(u)
    W.go(10)
    r = W.S.facts(900)
    assert r.tries == 1 and r.way == "enemy_civ" and u.civ_id == 42 and u.flags1.active_invader
    assert u.path.goal == -1 and u.path.dest.x == -30000 and len(u.path.path.x) == 0
    said = [e for e in r.log.values() if str(e.what).startswith("set back")][-1]
    assert "edge of the map" in said.what and said.goal == "WildernessRoamer" and said.dest_edge == 0, dict(said)
    u.pos.x = 4                                           # at the edge with no path to read
    W.go(10)
    r = W.S.facts(900)
    assert r.tries == 2 and r.way == "resident" and u.pos.x == 40 and u.civ_id == -1
    assert u.flags1.invades and u.flags1.hidden_ambusher and u.flags1.marauder and not u.flags1.active_invader
    for _ in range(20):
        head_off(u)
        W.go(10)
    r = W.S.facts(900)
    assert r.tries == r.max == W.S.MAX_TRIES and r.gave_up is True
    assert W.live() == 1, "still looked at"


@test("lua: one after a dwarf at the edge is left alone; its flag taken off is put on again; a creature without speech: agitated")
def _():
    L, W, u = world()
    stay(L, W)
    u.pos.x, u.path.goal, u.path.dest.x = 2, 131, 0
    W.go(100)
    assert W.S.facts(900).tries == 0 and u.pos.x == 2
    u.flags1.active_invader = False
    W.go(10)
    assert u.flags1.active_invader is True and W.S.facts(900).way == "invader"
    L, W, u = world(speaks=False)
    stay(L, W)
    head_off(u)
    W.go(10)
    assert W.S.facts(900).way == "agitated" and u.flags4.agitated_wilderness_creature is True


@test("lua: halted (or the halt unread): only looked at; caged, dead or gone: over, its last looks kept, no timer left")
def _():
    for h in (True, "error"):
        L, W, u = world()
        stay(L, W)
        W.halted = h
        head_off(u)
        W.go(100)
        r = W.S.facts(900)
        assert r.tries == 0 and u.path.dest.x == 0 and r.now.goal == "WildernessRoamer", h
    for change, over in ((lambda W, u: u.flags1.__setitem__("caged", True), "held"),
                         (lambda W, u: W.__setattr__("dead", True), "dead"),
                         (lambda W, u: u.flags1.__setitem__("inactive", True), "left"),
                         (lambda W, u: W.units.__setitem__(900, None), "gone")):
        L, W, u = world()
        stay(L, W)
        change(W, u)
        W.go(30)
        r = W.S.facts(900)
        assert r.over == over and len(r.log) >= 2 and W.live() == 0, (over, r.over)
    assert W.S.facts(1) is None and W.S.stay(1, None)[0] is False


# --- who uses it ----------------------------------------------------------------------------

@test("lua: the bench's beasts are made to stay and their looks go into the facts; with the module broken, a marauder as before")
def _():
    need_lua()
    g = names_of("test_106_scenario.py")
    hook = """function(e, bad) local old = e.reqscript
        e.asked = {}
        e.reqscript = function(n) if n ~= 'ai-beast-stay' then return old(n) end
            if bad then error('broken') end
            return {stay = function(id, p) e.asked[#e.asked + 1] = {id, p.x}
                        e.df.unit.find(id).flags1.active_invader = true e.df.unit.find(id).flags1.marauder = true return true, 'invader' end,
                    facts = function(id) return {way = 'invader', tries = 1} end} end end"""
    for op in ("beast_surface", "beast_cavern"):
        ask, w, env, back = g["lua_world"]()
        run_in(env, hook)(env, False)
        r = ask(op)
        assert r["ok"] and r["stay"] == "invader" and len(list(env.asked)) == 1, (op, r)
        f = ask("watch", units=r["units"])
        assert f["staged"][0]["stay"] == {"way": "invader", "tries": 1}, f["staged"]
        ask, w, env, back = g["lua_world"]()
        run_in(env, hook)(env, True)
        r = ask(op)
        assert r["ok"] and "stay" not in r and "broken" in r["stay_error"] and w.units[r["units"][0]].flags1.marauder, r


@test("lua: the invited beast is made to stay too, and the answer and the record say how")
def _():
    need_lua()
    g = names_of("test_r142_beast_invite.py")
    env, w = g["_lua"]()
    g["_raws"](env, [("FORGOTTEN_BEAST_1", False)])
    run_in(env, """function(e) local old = e.reqscript e.reqscript = function(n) if n ~= 'ai-beast-stay' then return old(n) end
        return {stay = function(id, p) e.kept = id e.df.unit.find(id).flags1.marauder = true return true, 'invader' end} end end""")(env)
    r = env.invite_beast(False)
    assert r.ok and r.stay == "invader" and r.stay_error is None and env.kept == 9001 and r.danger is True
    assert w.site["ai-overseer/beast-invite"].stay == "invader"


# --- the judge -------------------------------------------------------------------------------

HERE = {"found": True, "dead": False, "active": True, "outside": True}


def played(row, days=14, deaths=0, stay_log=lambda d: None):
    b = {"year": 251, "tick": 3000, "citizens": [1, 2, 3, 4], "soldiers": [], "outside": [], "beyond": [],
         "entrances": [{"id": 1, "shut": False}], "staged": []}
    tr = SD.Track(SD.SCENARIOS["beast_surface"], {"units": [900]}, b)
    if deaths:
        tr.fates([{"id": i + 1, "dead": True} for i in range(deaths)])
    for i in range(1, days * 10 + 1):
        d = i / 10
        tr.update({**b, "tick": 3000 + i * 120, "alarm": True, "staged": [{"id": 900, **row(d), **({"stay": stay_log(d)} if stay_log(d) else {})}]})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == days * 10)
        if got:
            return got, tr
    return None, tr


@test("the judge: the run's Cyclops gone at day 0.56 is void, not a pass; so is one that left after days in the open")
def _():
    for left in (0.56, 2, 6):
        got, tr = played(lambda d: {**HERE, "reach": True} if d < left else {"found": False, "left": True})
        assert got[0] == "void" and "by itself" in got[1][0], (left, got)


@test("the judge: killed is a pass whenever; shut out three days with nobody lost is one, at the end or when it leaves; three dead fail")
def _():
    got, _tr = played(lambda d: {**HERE, "reach": True} if d < 0.4 else {**HERE, "dead": True})
    assert got[0] == "pass" and "dead" in got[1][0], got
    got, tr = played(lambda d: {**HERE, "reach": d < 1})
    assert got[0] == "pass" and tr.shut_out > 12 * SD.DAY, got
    got, _tr = played(lambda d: {**HERE, "reach": d < 1} if d < 5 else {"found": False, "left": True})
    assert got[0] == "pass" and "left" in got[1][0], got
    got, _tr = played(lambda d: {**HERE, "reach": d < 1} if d < 3 else {"found": False, "left": True})
    assert got[0] == "void", got
    assert played(lambda d: {**HERE, "reach": d < 1}, deaths=3)[0][0] == "fail"
    assert played(lambda d: {**HERE, "reach": True})[0][0] == "fail"


@test("what ai-beast-stay noted is kept once each, and a setting back stands in the timeline")
def _():
    log = [{"n": 1, "what": "as made", "goal": "None"}, {"n": 2, "what": "look", "goal": "MarauderMill"},
           {"n": 3, "what": "set back: it walks to the edge", "goal": "WildernessRoamer", "way": "invader"}]
    _got, tr = played(lambda d: {**HERE, "reach": False}, days=2, stay_log=lambda d: {"log": log if d > 1 else log[:2]})
    assert [e["n"] for e in tr.stay[900]] == [1, 2, 3]
    told = [e for e in tr.timeline if e["what"].startswith("the beast: set back")]
    assert len(told) == 1 and told[0]["goal"] == "WildernessRoamer", tr.timeline


# --- the gates -------------------------------------------------------------------------------

def gate(kind):
    """The bench's gate, open, watched, somebody still out; the beast 60 tiles off comes a tile in 10 ticks."""
    g = names_of("test_1063_gate.py")
    E, G, F = g["rig"](up=False, hatch_shut=False, booked=False, armed=True)
    E.GATES.mine = g["t"]({})
    g["_g"]["beast"](G, 173, great=False)
    u = G.units[1]
    u.race, u.caste = 5, 0
    E.dfhack.units.isSemiMegabeast = lambda x: x["id"] >= 900 and kind == "cyclops"
    level = g["t"]({"buildingdestroyer": 2 if kind == "cyclops" else 0})
    E.df.creature_raw = g["LUA"].eval("function(m) return {find = function() return {caste = {[0] = {misc = m}}} end} end")(level)
    return g, E, G, F


@test("lua: a Cyclops comes at the gatehouse, a citizen out: the bridge up at once, well before it is there, no dwarf sent; goblins: as before")
def _():
    for kind in ("cyclops", "goblin"):
        g, E, G, F = gate(kind)
        at = None
        while G.units[1].pos.x > 114:
            E.check()
            G.advance(10)
            for _ in range(9):
                G.advance(10)
            if at is None and E.GATES.closed[1]:
                at = G.units[1].pos.x - 113
            G.units[1].pos.x -= 10
            if kind == "cyclops" and G.units[1].pos.x - 113 <= 12:
                break
        assert at is not None and at >= 13, (kind, at)
        assert g["_g"]["shut"](G)
        if kind == "cyclops":
            assert g["up"](G) and 105 not in g["pulls"](G)[1], g["pulls"](G)
        else:
            assert not g["up"](G) and g["pulls"](G)[1] == [105], g["pulls"](G)


@test("lua: no gate is opened for the shut out with a Cyclops 30 tiles off (it was: DFHack calls it no great danger), nor let go with it far off")
def _():
    g, E, G, F = gate("cyclops")
    E.set_entrance(E.GATES.entrances[1], True)
    G.advance(200)
    G.units[1].pos.x = 143
    r = E.open_entrance(1, True)
    assert not r.ok and "great danger" in r.error, dict(r)
    G.units[1].pos.x = 280
    for _ in range(int(E.REOPEN_CHECKS) + 3):
        E.check()
    assert E.GATES.closed[1]
    g, E, G, F = gate("goblin")
    E.set_entrance(E.GATES.entrances[1], True)
    G.advance(200)
    G.units[1].pos.x = 143
    assert E.open_entrance(1, True).ok


# --- the brain, on that fort's own report -----------------------------------------------------

FORT = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1071/bench-fort-251-spring.json.gz").read_bytes()).decode("utf-8"))
CYCLOPS = {"abilities": 2, "destroyer": True, "facts": 1, "facts_v": 2, "flier": False, "great_danger": False, "hostile": True,
           "id": 17055, "invader": True, "kills": 0, "kinds": ["SemiMegabeast"], "layer": "upper_levels",
           "levels_from_nearest_dwarf": 1, "name": "Cyclops", "size": 805988, "strength": 1741,
           "attacks": {"best": "edged", "count": 7, "edge": 3, "latch": 1, "main": 2}}


def walk(steps, cfg=None, opened=None):
    """The brain's cycles over steps (day, tiles from the gate or None, citizens out); per cycle the actions that went.
    opened: the day from which the gate stands open whatever the AI asks (a wall gone, a lever pulled)."""
    from planner_guards import outdoor_danger
    cfg = dict(planner.PLANNER_CONFIG, **(cfg or {}))
    m, w, out = Memory(), {"alert": False, "armed": False, "closed": False}, []
    for n, (day, d, outside) in enumerate(steps):
        s = copy.deepcopy(FORT)
        when = s["date"]
        when["tick"] += int(day * 1200)
        when["day"] = when["tick"] // 1200 % 28 + 1
        s["wall_time"] = 1_800_000_000.0 + n * 400
        near = d is not None and (d <= 32 or (not outside and d <= 60))
        w["closed"] = w["armed"] and (w["closed"] or near) and not (opened is not None and day >= opened)
        e = s["entrances"]
        e["armed"], e["citizens_outside"] = w["armed"], outside
        e["entrances"][0]["closed"] = e["entrances"][0]["equipment"][0]["shut"] = w["closed"]
        s["civ_alert"] = w["alert"]
        if d is not None:
            reach = not w["closed"]
            s["others_on_map"]["threats"] = [{**CYCLOPS, "pos": {"x": 108, "y": 149 + d, "z": 171}, "can_reach_dwarves": reach,
                                              "distance_to_nearest_dwarf": max(1, d - 2), "depot_distance": d}]
            s["others_on_map"]["threats_that_can_reach_dwarves"] = int(reach)
        planner.note_cycle(s, m, cfg)
        allowed, _held = planner.select(planner.plan(s, m, cfg)[0], s, m)
        got = [p.action for p in allowed]
        for a in got:
            if a["type"] == "civ_alert":
                w["alert"] = a["on"]
            elif a["type"] == "arm_gates":
                w["armed"] = True
            elif a["type"] in ("open_gates", "open_entrance"):
                w["armed"], w["closed"] = w["armed"] and a["type"] != "open_gates", False
        planner.record([(p, {"ok": True}) for p in allowed], s, m)
        w["work_out"] = not outdoor_danger(dict(s, civ_alert=w["alert"]), m, s["settings"]["traits"], cfg)
        out.append((d, dict(w), got))
    return out


MONTH = [(0, None, 2), (0.5, 60, 4), (0.75, 20, 2), (1, 5, 0)] + [(1.5 + i * 2, 1, 0) for i in range(13)]


def held(rows):
    """Gates shut, nobody sent out, to fight or to work, in every one of these cycles."""
    for d, w, got in rows:
        kinds = [a["type"] for a in got]
        assert w["closed"] and not w["work_out"], (d, w)
        assert not [k for k in kinds if "kill" in k or k in ("open_gates", "open_entrance", "send_squads", "squad_station")], kinds
        assert not [a for a in got if a.get("kill")], got


@test("the brain: a Cyclops 60 tiles off: alarm and gates in that cycle; at the raised bridge for a month: shut, no squad sent, no work "
      "outside; the alarm till everybody has been in for two days, then down for good")
def _():
    rows = walk(MONTH)
    first = {a["type"] for a in rows[1][2]}
    assert {"civ_alert", "arm_gates"} <= first, first
    held(rows[2:])
    # (0.119: it stood the whole month. The Monastery's ettin, 62 days: a raised bridge keeps it from everybody inside)
    up = [w["alert"] for _d, w, _got in rows]
    assert up == [False] + [True] * 4 + [False] * 12, up                 # in since day 1; days 1.5 up, 3.5 down


@test("the brain: that alarm down, the way opens: up again in that cycle, and it stays up while it stands open")
def _():
    rows = walk(MONTH, opened=11.5)
    up = {day: w["alert"] for (day, _d, _o), (_t, w, _got) in zip(MONTH, rows)}
    assert not up[9.5] and all(v for day, v in up.items() if day >= 11.5), up


@test("the brain: with the alarm kept for it (the switch off) the month is as it was: up, shut, kitchens let in")
def _():
    rows = walk(MONTH, {"alarm_walled_on": False})
    held(rows[2:])
    assert all(w["alert"] for _d, w, _got in rows[1:])
    assert any(a["type"] == "alarm_work_in" for _d, _w, got in rows for a in got), "eating and brewing go on"


@test("the brain: it ends: the Cyclops gone, the gates open and the alarm is down within a week, came it down before or not")
def _():
    for cfg, up in (({}, False), ({"alarm_walled_on": False}, True)):
        rows = walk([(0, None, 2), (0.5, 60, 0), (1, 20, 0), (3, 20, 0)] + [(4 + i, None, 0) for i in range(7)], cfg)
        assert rows[2][1]["alert"] and rows[3][1]["closed"] and rows[3][1]["alert"] is up, rows[3][1]
        assert not rows[-1][1]["closed"] and not rows[-1][1]["alert"], rows[-1][1]


if __name__ == "__main__":
    finish()
