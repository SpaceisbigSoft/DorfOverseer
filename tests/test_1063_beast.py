"""(0.106.3) The bench's Cyclops of 23 Dec (run scn-20261223144228-8b86): set down 5
tiles from the map's west edge, off the map 82 ticks later, and nothing could say so.

  * lua/ai-last-seen.lua: 'left' only for one last seen alive, free and at the edge, a
    moment before the game dropped it; the alarm's watch, the arrivals' and the bench use it;
  * the bench stages its surface dangers away from the edge, the beast as an attacker, and
    calls a danger that walked off at once no test;
  * near gates: let go once the alarm itself would stand down, not 900 real seconds later;
    no "is about" for a beast that isn't; no refresh for those the burrow doesn't take.

    python tests/test_1063_beast.py
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_hostile_arrivals as HA  # noqa: E402
import planner_near_gates as NG  # noqa: E402
import planner_switch as SW  # noqa: E402
import scenario_defs as SD  # noqa: E402
from digest import normalize  # noqa: E402
from planner import PLANNER_CONFIG, Memory  # noqa: E402

CFG = dict(PLANNER_CONFIG)
YEAR = 403200
Y = 251 * YEAR
CAME, SEEN, OVER, REPORT = Y + 3049, Y + 3076, Y + 3126, Y + 3180      # the run's own ticks


def lua_src(name):
    return (ROOT / "lua" / name).read_text(encoding="utf-8")


def constant(path, name):
    """A module's string constant, its tests not run."""
    for n in ast.parse((ROOT / "tests" / path).read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == name:
            return ast.literal_eval(n.value)
    raise KeyError(name)


# --- the game's side: who has left --------------------------------------------------------

SEEN_WORLD = r"""
local seen_src, alarm_src, H = ...
local W = {tick = 1000, units = {}, active = {}, timers = {}}
local env = setmetatable({}, {__index = _G})
env.df = {unit = {find = function(id) if W.broken then error('x') end return W.units[id] end},
          global = {world = {units = {active = W.active}}}}
env.dfhack = {units = {isDead = function(u) return u.t.dead == true end},
              maps = {getTileSize = function() return 288, 288, 190 end},
              timeout = function(n, _, f) table.insert(W.timers, {at = W.tick + n, f = f}) return #W.timers end}
local mods = {['ai-util'] = {now_tick = function() return W.tick end}}
env.reqscript = function(n) return mods[n] or error('no ' .. n) end
local function load_mod(src, name)
    local e = setmetatable({}, {__index = env})
    assert(load(src, name, 't', e))()
    mods[name] = e
    return e
end
W.L, W.A = load_mod(seen_src, 'ai-last-seen'), load_mod(alarm_src, 'ai-feat-alarm')
function W.unit(id, x, y)
    local u = {id = id, pos = {x = x, y = y, z = 173}, t = {},
               flags1 = H.strict('unit_flags1', {caged = false, chained = false, inactive = false, incoming = false})}
    W.units[id] = u
    table.insert(W.active, u)
    return u
end
function W.drop(id)
    W.units[id] = nil
    for i, u in ipairs(W.active) do if u.id == id then table.remove(W.active, i) break end end
end
function W.go(n)
    for _ = 1, n do
        W.tick = W.tick + 1
        for _, t in ipairs(W.timers) do if t.f and t.at <= W.tick then local f = t.f t.f = nil f() end end
    end
end
function W.live() local n = 0 for _, t in ipairs(W.timers) do if t.f then n = n + 1 end end return n end
return W
"""


def seen_world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    L = LuaRuntime(unpack_returned_tuples=True)
    H = L.eval("{}")
    install(L, H)
    W = L.execute(SEEN_WORLD, lua_src("ai-last-seen.lua"), lua_src("ai-feat-alarm.lua"), H)
    return L, W, (lambda *ids: L.table_from(ids))


@test("lua: the run's Cyclops: x5 set down, x3 32 ticks on, then the game knows it no more: 'left' (the alarm asks later)")
def _():
    L, W, ids = seen_world()
    u = W.unit(17055, 5, 170)
    W.L.follow(ids(17055))
    W.go(32)
    u.pos.x, u.pos.y = 3, 172
    W.go(20)
    assert W.L.gone(17055) is None and W.A.fate(17055) == "here"
    W.drop(17055)
    W.go(3000)
    r = W.A.watch(L.table_from({"ids": ids(17055)}))
    assert r.watch["17055"] == "left", dict(r.watch)
    assert W.live() == 0, "nothing left to look at: no timer"
    assert W.A.fate(1) == "unknown", "one never followed"


@test("(0.106.4) lua: marked away by the game first, then dropped: 'left' still")
def _():
    L, W, ids = seen_world()
    u = W.unit(17055, 95, 280)
    W.L.follow(ids(17055))
    W.go(12)
    u.flags1.inactive = True
    W.go(12)
    W.drop(17055)
    W.go(500)
    assert W.L.gone(17055) == "left"


@test("lua: never 'left': farther in, caged, dead, hidden and still there, a failed read, looked at too long ago")
def _():
    def go(change=lambda W, u: None, x=3, drop=True):
        L, W, ids = seen_world()
        u = W.unit(9, x, 170)
        W.L.follow(ids(9))
        W.go(15)
        change(W, u)
        W.go(15)
        if drop:
            W.drop(9)
        W.go(30)
        return W.A.fate(9), W
    assert go()[0] == "left" and go(x=284)[0] == "left"
    assert go(x=60)[0] == "unknown"
    assert go(lambda W, u: u.flags1.__setitem__("caged", True))[0] == "unknown"
    assert go(lambda W, u: u.t.__setitem__("dead", True))[0] == "dead"
    assert go(drop=False)[0] == "here"
    assert go(lambda W, u: u.__setitem__("flags1", None))[0] == "unknown"         # its last look failed
    fate, W = go()
    W.broken = True
    assert W.A.fate(9) == "unknown"
    # still in the active list though the lookup fails to find it: can't be told
    L, W, ids = seen_world()
    W.unit(9, 3, 170)
    W.L.follow(ids(9))
    W.units[9] = None
    W.go(30)
    assert W.A.fate(9) == "unknown"
    # no look for longer than a beast needs to walk back in and vanish elsewhere
    L, W, ids = seen_world()
    W.unit(9, 3, 170)
    W.L.follow(ids(9))
    W.tick = W.tick + 5000
    W.drop(9)
    assert W.L.gone(9) is None
    # an older save loaded, and a map unloaded: forgotten
    L, W, ids = seen_world()
    W.unit(9, 3, 170)
    W.L.follow(ids(9))
    W.drop(9)
    W.tick = 500
    assert W.L.gone(9) is None
    W.A.FEATURE.on_unload()
    assert len(list(W.L.SEEN.rows)) == 0


@test("lua: the arrivals' watch follows the beast it raised the alarm for, and says it left")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    fake = constant("test_106_arrivals.py", "FAKE")
    line = "W.F = load_mod(src, 'ai-feat-arrivals')\n"
    assert fake.count(line) == 1
    fake = fake.replace("local src, gsrc, nsrc, csrc = ...", "local src, gsrc, nsrc, csrc, lsrc = ...").replace(
        line, "mods['ai-last-seen'] = load_mod(lsrc, 'ai-last-seen')\n" + line)
    L = LuaRuntime(unpack_returned_tuples=True)
    W = L.execute(fake, *(module_src(n) for n in ("ai-feat-arrivals.lua", "ai-gates.lua", "ai-near-gates.lua", "ai-gate-call.lua",
                                               "ai-last-seen.lua")))

    def over(x):
        W.env.df["global"].cur_year_tick += 1000
        t0 = W.env.df["global"].cur_year_tick
        W.run(t0 + 100)
        u = W.unit(L.table_from(dict(id=int(t0), x=x, y=170, z=170, isDanger=True, isSemiMegabeast=True, name="Cyclops")))
        u.flags1.inactive = False
        W.run(t0 + 200)
        L.eval("function(t) table.remove(t) end")(W.units)
        W.run(t0 + 400)
        return list(W.F.FEATURE.sections.arrivals(None).seen.values())[-1].over_why
    W.env.df["global"].cur_year_tick = 281000
    assert W.arm().ok
    assert over(3) == "left" and over(60) == "gone"


# --- the bench ------------------------------------------------------------------------------

def bench_world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    import tempfile
    L = LuaRuntime(unpack_returned_tuples=True)
    H = L.table()
    install(L, H)
    env, w = L.execute(constant("test_106_scenario.py", "LUA_WORLD"), __import__("lua_modules_util").hub_src("ai-feat-scenario.lua"), H)
    w.decode = lambda t: L.table_from(json.loads(t))
    tmp = tempfile.TemporaryDirectory()
    w.save_path = tmp.name
    w.site["ai-overseer/run"] = L.table_from({"id": "any"})
    (Path(tmp.name) / "ai-scenario.json").write_text(json.dumps({"copy": "AI Run X", "run_id": "r1"}))
    return L, env, w, tmp


@test("lua: the bench's beast 30 tiles from the edge or 15, never at it; an attacker though a danger by its kind; followed")
def _():
    def ask(L, env, op):
        return env.handle(L.table_from({"op": op, "run": "r1"}))
    L, env, w, tmp = bench_world()
    dep = env.df["global"].world.buildings.other.TRADE_DEPOT[1]
    L.execute("local e = ...; e.dfhack.units.isDanger = function(u) return u.race == 2 end", env)
    # the run's depot: 90 tiles west of it is x5
    dep.centerx = 95
    L.execute("local e, f = ...; e.reqscript('ai-spawn').standable = function(x) return x < 95 end", env)
    r = ask(L, env, "beast_surface")
    assert r.ok and r.spot.x == 30, r.spot.x
    u = w.units[r.units[1]]
    assert u.flags1.marauder is True and r.marauder is True
    assert list(w.followed.values()) == [u.id]
    # nothing but the strip along the edge: refused, never set down there
    L, env, w, tmp2 = bench_world()
    env.df["global"].world.buildings.other.TRADE_DEPOT[1].centerx = 95
    L.execute("local e = ...; e.reqscript('ai-spawn').standable = function(x) return x < 15 end", env)
    r = ask(L, env, "beast_surface")
    assert r.ok is False and "edge" in r.error and len(w.calls) == 0, r.error
    # the facts of one that left, and of one merely not found
    w.gone = L.table_from({7: "left", 8: "dead"})
    f = env.handle(L.table_from({"op": "watch", "run": "r1", "units": L.table_from([7, 8, 9])}))
    rows = [(x.found, x.left, x.dead) for x in f.staged.values()]
    assert rows == [(False, True, None), (False, None, True), (False, None, None)], rows


def played(rows, alarm=0.2, days=5):
    """The surface beast's run: rows(day) -> the staged unit's facts."""
    b = {"year": 251, "tick": 3000, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "beyond": [],
         "entrances": [{"id": 1, "shut": False}], "staged": []}
    tr = SD.Track(SD.SCENARIOS["beast_surface"], {"units": [900]}, b)
    for i in range(1, days * 10 + 1):
        d = i / 10
        tr.update({**b, "tick": 3000 + i * 120, "alarm": d >= alarm, "staged": [{"id": 900, **rows(d)}]})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == days * 10)
        if got:
            return got, tr
    return None, tr


@test("the judge: one that left is 'left', not lost; off the map at once is no test; merely not found stays unknown")
def _():
    here = {"found": True, "dead": False, "active": True, "reach": True}
    # (0.107.1) one that walked off by itself is no pass (tests/test_1071_beast.py)
    got, tr = played(lambda d: here if d < 2 else {"found": False, "left": True})
    assert got[0] == "void" and "by itself" in got[1][0] and not tr.lost(), got
    got, tr = played(lambda d: {"found": False, "left": True})
    assert got[0] == "void" and "walked off the map" in got[1][0], got
    got, tr = played(lambda d: here if d < 2 else {"found": False})
    assert got[0] == "void" and "no longer be found" in got[1][0] and tr.lost() == [900], got
    got, tr = played(lambda d: here if d < 2 else {"found": False, "dead": True})
    assert got[0] == "pass" and "dead" in got[1][0], got


# --- the brain ------------------------------------------------------------------------------

EVENT = {"animal": False, "great": False, "hostile": True, "kind": "arrival", "kinds": ["SemiMegabeast"], "name": "Cyclops",
         "own_civ": False, "tick": 3049, "unit_id": 17055, "x": 5, "y": 170, "year": 251, "z": 173}
BEAST = {"id": 17055, "name": "Cyclops", "kind": "semi-megabeast", "place": "outside", "came": SEEN, "surface_tick": SEEN,
         "sx": 3, "sy": 172, "sz": 173}


def report(tick, wall, on, alarm, seen=(), far=(), **kw):
    t = tick - Y
    return normalize({"date": {"year": 251, "tick": t, "day": t // 1200 + 1, "month": "Granite", "season": "spring"},
                      "wall_time": wall, "dwarves": {"total": 11}, "settings": {"traits": {}}, "civ_alert": alarm,
                      "others_on_map": {"threats": []}, "military": {"squads": []},
                      "arrivals": {"watch": True, "moon": {}, "seen": list(seen)},
                      "near_gates": {"on": on, "radius": 25, "far": list(far), "far_total": len(far)}, **kw})


def rule(s, m, cfg=CFG):
    SW.note_switches(s, m)
    props, notes = [], []
    NG._near_gates_rule(s, m, cfg, props, notes)
    for p in props:
        SW.note_switch(p, {"ok": True}, s, m)
    return [p for p in props if p.rule.startswith("near_gates")], notes


@test("an arrival the game's watch saw leave (or die) before the report stands in for nobody; one that only vanished does")
def _():
    def kept(over_why=None, over=OVER, first=()):
        m = Memory()
        row = dict(BEAST, **({"over": over, "over_why": over_why} if over_why else {}))
        return HA.note_hostile_arrivals(report(REPORT, 0, False, True, [*first, row]), m, [EVENT], CFG)
    assert kept("left") == 0 and kept("dead") == 0
    assert kept("gone") == 1 and kept("held") == 1 and kept() == 1
    assert kept("left", over=CAME - 500) == 1, "it left once before, and came again"
    # booked first, its leaving told a report later
    m = Memory()
    HA.note_hostile_arrivals(report(REPORT, 0, False, True, [BEAST]), m, [EVENT], CFG)
    assert len(m.hostile_arrivals) == 1
    HA.note_hostile_arrivals(report(REPORT + 200, 5, False, True, [dict(BEAST, over=REPORT + 90, over_why="left")]), m, [], CFG)
    assert m.hostile_arrivals == []


def raised():
    """The run at 14:44:37: the burrow taken up for the Cyclops, the alarm on."""
    m = Memory()
    s = report(REPORT, 0.0, False, True)
    s["others_on_map"]["threats"] = [{"id": 17055, "name": "Cyclops", "arrival": True, "hidden": True, "hostile": True,
                                      "layer": "upper_levels", "can_reach_dwarves": None}]
    ps, _ = rule(s, m)
    assert ps and ps[0].action["on"] is True
    m.last_threat_tick, m.quiet_cycles = REPORT, 0
    return m


GONE = dict(BEAST, over=OVER, over_why="gone")


@test("the run's clock: the burrow let go with the alarm down (48 s, 4 game days), not after 900 real seconds")
def _():
    m = raised()
    m.quiet_cycles = 2
    assert not rule(report(Y + 5500, 22, True, True, [GONE]), m)[0]            # quiet for 2 cycles, the alarm up
    m.quiet_cycles = 4
    assert not rule(report(Y + 6839, 35, True, True, [GONE]), m)[0]            # the alarm still up
    ps, _ = rule(report(Y + 8181, 48, True, False, [GONE]), m)
    assert ps and ps[0].action == {"type": "near_gates", "on": False}, ps
    assert not rule(report(Y + 9500, 60, False, False, [GONE]), m)[0], "and not taken up again"
    # switched off: as before
    m = raised()
    m.quiet_cycles = 4
    assert not rule(report(Y + 8181, 48, True, False, [GONE]), m, dict(CFG, near_gates_quiet_on=False))[0]


@test("held as before: a hidden beast the watch still follows, the threats or the alarm unread, not quiet long enough")
def _():
    def off(**kw):
        m = raised()
        m.quiet_cycles = kw.pop("quiet", 4)
        for _ in range(3):                                  # (the Switch's hold in cycles served)
            SW.note_switches({}, m)
        s = report(Y + kw.pop("tick", 8181), kw.pop("wall", 48), True, kw.pop("alarm", False), kw.pop("seen", [GONE]))
        s.update(kw)
        return bool(rule(s, m)[0])
    assert off()
    assert not off(seen=[BEAST]), "alive on the map, whatever the reports list"
    assert not off(_errors={"others_on_map": "x"}) and not off(_errors={"civ_alert": "x"}) and not off(_errors={"arrivals": "x"})
    assert not off(quiet=1) and not off(tick=6000) and not off(wall=10)
    assert off(seen=[BEAST], wall=901), "the old hold still ends it"


@test("a beast that is gone is 'last seen', not 'about'; those the burrow doesn't take are named, not taken in again and again")
def _():
    potter = {"id": 16990, "name": "Sodel, Potter", "d": 189, "skip": "soldier"}
    m = raised()
    m.quiet_cycles = 4
    ps, notes = rule(report(Y + 8181, 48, True, True, [GONE], [potter]), m)
    note = next(n for n in notes if "still outside" in n)
    assert ps == [] and "is about" not in note and "Cyclops was last seen 4 day(s) ago" in note, (ps, note)
    assert "189 tiles out, not in the burrow: soldier" in note, note
    ps, _ = rule(report(Y + 8181, 48, True, True, [GONE], [potter, {"id": 5, "name": "a migrant", "d": 60}]), m)
    assert [p.rule for p in ps] == ["near_gates_refresh"] and ps[0].reason.startswith("1 civilian"), ps


@test("lua: near gates tells why a far dwarf is not taken in: a squad's, a patient, another burrow's, in a mood; a migrant is free to")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    env, w = L.execute(constant("test_r47_surface_dangers.py", "NG_FAKE"), module_src("ai-near-gates.lua"))

    def cit(i, **kw):
        w.cit(L.table_from({"id": i, "pos": L.table_from({"x": 190, "y": 100, "z": 100}), **kw}))
    cit(1)
    env.set(True, 25, False, None)
    cit(2, squad=192)
    cit(3)
    w.patients[3] = True
    cit(4, burrows=L.table_from([55]))
    cit(5, mood=2)
    cit(6)
    far = {r.id: (r.member, r.skip) for r in env.status(None).far.values()}
    assert far == {1: (True, None), 2: (None, "soldier"), 3: (None, "patient"), 4: (None, "another burrow"),
                   5: (None, "in a mood"), 6: (None, None)}, far
    r = env.set(True, 25, False, None)
    assert r.added == 1 and r.skipped == 4, dict(r)


if __name__ == "__main__":
    finish()
