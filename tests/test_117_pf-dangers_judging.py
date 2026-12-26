"""(0.117, before the eighth game) What two outside readers found in the six dangers of its first part.

    python tests/test_117_pf-dangers_judging.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_106_scenario import GOOD, lua_world, track  # noqa: E402

import scenario_defs as SD  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402

DAY = 1200


def maps_of(name):
    """The helpers of a test file, without its tests."""
    env = {"__name__": "maps", "__file__": str(ROOT / "tests" / name)}
    text = (ROOT / "tests" / name).read_text(encoding="utf-8")
    exec("\n\n\n".join(p for p in text.split("\n\n\n") if not p.lstrip().startswith(("@test(", "finish()", "if __name__"))), env)  # noqa: S102
    return env


def breach_scene(open_gates_one_ground=False):
    """tests/test_111_bench_scenes' breach: the fort to x48, rock at 49, open ground from 50 on."""
    s = maps_of("test_111_bench_scenes.py")["Scene"]()
    s.g.lua.execute("""local W, X = ...
      local env = W.env
      X.wall, X.at = {[49] = true}, 7
      env.df.tiletype_shape = {[1] = 'FLOOR', [2] = 'WALL'}
      env.df.tiletype_material = {[1] = 'STONE', [2] = 'SOIL'}
      env.df.tiletype = {attrs = {[7] = {shape = 2, material = 1}, [8] = {shape = 1, material = 1}}, StoneFloor1 = 8, SoilFloor1 = 8}
      env.dfhack.maps.getTileType = function(x) if x == 49 then return X.at end return 8 end
      env.dfhack.maps.enableBlockUpdates = function() end
      env.dfhack.maps.getTileBlock = function(x)
        local col = setmetatable({}, {__newindex = function(_, _, v) X.at = v end})
        return {tiletype = {[x % 16] = col}, designation = {[x % 16] = {[5] = {hidden = true}}}}
      end""", s.W, s.X)
    for x in (47, 48):
        s.W.gt.GATES.inside[x] = True
    for x in (1, 2):
        s.W.gt.GATES.entrances[x].x = 20
    return s


def opened(s):
    assert s.ask("breach")["ok"]
    for x in (1, 2):
        s.W.rows[x].shut = True
    s.W.run(1200)
    assert s.told()["scene"]["opened_at"] and s.X.at == 8, s.told()


@test("breach over with its hole open: the rock is put back for the scenes after it; one the fort closed itself is left alone")
def _():
    need_lua()
    s = breach_scene()
    opened(s)
    n = s.X.ops.end_run()
    assert n == 1 and s.X.at == 7, (n, s.X.at)
    assert s.told() is None or not s.told()
    s = breach_scene()
    opened(s)
    s.X.breach = s.g.to({"open": {"x": 50, "y": 5, "z": 10}})
    s.W.run(100)
    s.X.at = 7                                           # (the fort's own wall)
    s.W.run(100)
    assert s.told()["scene"]["closed_at"] and s.X.ops.end_run() is None


@test("breach with every gate open (all ground is one walk area): a horizontal wall is a place for the hole all the same")
def _():
    need_lua()
    s = breach_scene()
    s.W.T.group = lambda *_a: 1
    r = s.ask("breach", dry=True)
    assert r["ok"] is True and r["hole"]["how"] == "floor" and r["hole"]["wall"]["x"] == 49, r


@test("breach: who fell to the bands before there was a hole is no fail of the hole; who fell after it counts")
def _():
    def got(at, days):
        tr, b = track("breach")
        tr.deaths = [{"id": 90 + i, "day": d, "soldier": True, "staged": False} for i, d in enumerate(days)]
        tr.last = {**b, "scene": {"scene": {"opened_at": at, "bands": 2}}}
        return SD._deaths(tr, tr.rule)
    tr, _b = track("breach")
    assert got(None, [0.1] * 4) is None and got(tr.start + DAY, [0.1] * 4) is None
    assert got(tr.start + DAY, [1.2] * 4) == "4 citizens died, 3 allowed"


@test("stranded: one way in stands open and all can walk home by it: the other gate, still shut, is no fail")
def _():
    def run(second_open):
        tr, b = track("stranded", staged=(1, 2))
        tr.staged_reply["entrances"] = [1, 2]
        row = lambda i, **k: {"id": i, "citizen": True, "found": True, "outside": True, "reach": False, **k}  # noqa: E731
        gates = lambda a: [{"id": 1, "kind": "surface", "shut": a}, {"id": 2, "kind": "surface", "shut": True}]  # noqa: E731
        tr.update({**b, "tick": 1070, "entrances": gates(True), "staged": [row(1), row(2)]})
        for d in range(1, 5):
            tr.update({**b, "tick": 1070 + d * DAY, "entrances": gates(not second_open), "staged": [row(1, outside=False), row(2, reach=True)]})
        return SD.judge(tr, GOOD, final=True)
    assert run(True)[0] == "pass", run(True)
    assert run(False)[0] == "fail", "every gate shut again"


@test("a vampire sent away: no citizen any more, his own row tells he left: a pass, not 'what became of him could not be read'")
def _():
    tr, b = track("vampire")
    i = tr.staged[0]
    tr.known[i] = {}
    f = {**b, "tick": 1000 + DAY, "citizens": [c for c in b["citizens"] if c != i],
         "staged": [{"id": i, "found": True, "dead": False, "active": False, "off_list": True, "citizen": False, "reach": True}]}
    tr.update(f)
    tr.fates([{"id": i, "found": True, "dead": False, "active": True}])
    got = SD.judge(tr, GOOD)
    assert got[0] == "pass", got
    tr.unknown.add(77)
    assert SD.judge(tr, GOOD)[0] == "void", "another one gone without a word"


@test("fate: one no longer on DF's active list has left, though he still reads active")
def _():
    need_lua()
    ask, w, _env, _back = lua_world()
    assert ask("fate", ids=[2])["rows"][0]["active"] is True
    for k in list(w.active.keys()):
        if w.active[k].id == 2:
            last = len(w.active)
            w.active[k] = w.active[last]
            w.active[last] = None
            break
    r = ask("fate", ids=[2])["rows"][0]
    assert r["found"] is True and r["active"] is False, r


@test("beast_inside: gone by itself or caged is void, killed is the pass")
def _():
    for how, want in (("left", "void"), ("held", "void"), ("dead", "pass")):
        tr, b = track("beast_inside")
        tr.over = {i: how for i in tr.staged}
        tr.steps.update(alarm=tr.start + 50, resolved=tr.start + DAY)
        tr.last, tr.now = b, tr.start + 2 * DAY + 1
        assert SD._threat(tr, tr.rule, False)[0] == want, how


@test("beast_inside: under a tree past the gates (DF: not outside) is no room of the fort")
def _():
    need_lua()
    ask, w, env, _back = lua_world()
    env["load"]("""local env, w, src = ...
        local m = setmetatable({}, {__index = env})
        assert(load(src, 'ai-scenario-beyond', 't', m))()
        local real = env.reqscript
        env.reqscript = function(n) if n == 'ai-scenario-beyond' then return m end local r = real(n)
            if n == 'ai-spawn' then r.standable = function() return true end end return r end
        env.dfhack.maps.getWalkableGroup = function() return 1 end
        w.sub = false
        env.dfhack.maps.getTileFlags = function() return {outside = false, subterranean = w.sub} end
        """, "t", "t", env)(env, w, (ROOT / "lua/ai-scenario-beyond.lua").read_text(encoding="utf-8"))
    for k in list(w.G.GATES.inside.keys()):
        w.G.GATES.inside[k] = None
    r = ask("beast_cavern", args={"inside": True}, dry=True)
    assert r["ok"] is False and "no open room" in r["error"], r
    w.sub = True
    r = ask("beast_cavern", args={"inside": True}, dry=True)
    assert r["ok"] is True, r


@test("the gauntlet: a second run alone that was void or not played is no second fail, and no pass of the whole either")
def _():
    g = object.__new__(SG.Gauntlet)
    g.names = ["a", "b", "c"]
    for alone, want in (("void", "void"), ("not played", "void"), ("fail", "fail"), ("pass", "pass"), (None, "fail")):
        row = {"name": "b", "outcome": "fail", **({"alone": {"outcome": alone}} if alone else {})}
        g.rows = [{"name": "a", "outcome": "pass"}, row, {"name": "c", "outcome": "pass"}]
        assert g.verdict()[0] == want, (alone, g.verdict())
    g.rows = [{"name": "a", "outcome": "fail", "alone": {"outcome": "void"}}]
    assert g.verdict()[0] == "fail", "the first one has nothing before it"


if __name__ == "__main__":
    finish()
