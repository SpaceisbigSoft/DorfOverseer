"""(0.114 siegeway) Traps moved between sieges, the model of the ways, the squads' post, the scene's verdicts, the measure.

    python tests/test_114_siegeway_moves.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain", "tools"):
    sys.path.insert(0, str(ROOT / d))
from harness import finish, need_lua, test  # noqa: E402

DAY = 1200
SIM = r"""
local src = ...
local W = {bld = {}, free = {}, n = 100, site = {}, log = {}}
local U = {site_get = function(_, d) return W.site.d or d end, site_put = function(_, v) W.site.d = v end}
local e = setmetatable({reqscript = function(n) if n == 'ai-util' then return U end error('no ' .. n) end}, {__index = _G})
assert(load(src, 'moves', 't', e))()
local function k(p) return p.x .. ',' .. p.y .. ',' .. p.z end
function W.put(p, kind) W.n = W.n + 1; W.bld[k(p)] = {id = W.n, kind = kind, built = true}; return W.bld[k(p)] end
e.GAME.at = function(p) return W.bld[k(p)] end
e.GAME.take_down = function(r) for a, b in pairs(W.bld) do if b == r then W.bld[a] = nil; table.insert(W.log, 'down ' .. a) end end return true end
e.GAME.place = function(kind, p) if W.refuse then return false, 'no' end W.put(p, kind).built = false; table.insert(W.log, 'up ' .. k(p)); return true end
e.GAME.free = function() local o = {} for _, p in ipairs(W.free) do if not W.bld[k(p)] then table.insert(o, p) end end return o end
W.M = e
return W
"""


def world(tiles=(5, 6), free=(7, 8, 9)):
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    W = L.execute(SIM, (ROOT / "lua/ai-trap-moves.lua").read_text(encoding="utf-8"))
    p = lambda x: L.table_from({"x": x, "y": 1, "z": 1})      # noqa: E731
    W.free = L.table_from([p(x) for x in (*tiles, *free)])
    for x in tiles:
        W.put(p(x), "cage")
        W.M.placed(p(1), p(x), "cage")
    return W, p


@test("only the sprung ones move, the new one ordered before the old is taken down, and none back to a known tile")
def _():
    W, p = world()
    W.bld["5,1,1"].holds = True
    W.M.note()
    assert W.M.move(3)["ok"] is False and list(W.log.values()) == [], "somebody is in it still"
    W.bld["5,1,1"].holds, W.bld["5,1,1"].out = None, True
    assert W.M.move(3)["ok"] is False, "a mechanic is waited for"
    W.bld["5,1,1"].out = None
    assert W.M.move(3, True)["ordered"] == 1 and list(W.log.values()) == []
    r = W.M.move(3)
    assert r["ok"] is True and (r["ordered"], r["moved"]) == (1, 0) and list(W.log.values()) == ["up 7,1,1"]
    W.bld["7,1,1"].built = True
    r = W.M.move(3)
    assert r["ok"] is True and r["moved"] == 1 and list(W.log.values()) == ["up 7,1,1", "down 5,1,1"]
    rep = W.M.report()
    assert (rep["ours"], rep["sprung"], rep["moved"]) == (2, 0, 1)
    W.bld["7,1,1"].out = True
    W.M.note()
    W.bld["7,1,1"].out = None
    W.M.move(1)
    W.bld["8,1,1"].built = True
    W.M.move(1)
    assert W.bld["8,1,1"] is not None and W.bld["5,1,1"] is None, "not back to where it stood last"


@test("no free floor, a refusal of the game, a trap that is not ours: nothing is taken down")
def _():
    W, p = world(free=())
    W.put(p(7), "weapon").out = True                 # the player's
    W.bld["5,1,1"].out = True
    W.M.note()
    W.bld["5,1,1"].out = None
    assert "no other free floor" in W.M.move(3)["error"] and W.M.report()["ours"] == 2
    W, p = world()
    W.bld["5,1,1"].out = True
    W.M.note()
    W.bld["5,1,1"].out, W.refuse = None, True
    assert W.M.move(3)["ok"] is False and list(W.log.values()) == []
    W.M.forget()
    assert W.M.report()["sprung"] == 0


def state(day=10, **moves):
    return {"date": {"year": 1, "tick": day * DAY}, "civ_alert": False, "others_on_map": {"threats": []}, "entrances": {"entrances": []},
            "defence": {"trap_moves": {"ours": 4, "sprung": 2, "held": 1, **moves}}}


def ask(s, m, **cfg):
    import planner_trap_moves as T
    from planner_core import PLANNER_CONFIG
    import features
    features.load()
    out = []
    T.rule(s, SimpleNamespace(cfg={**PLANNER_CONFIG, **cfg}, memory=m, traits={}), out, [])
    return [p.action for p in out]


def memory():
    from planner import Memory
    return Memory()


@test("after a siege: some got away, the traps are moved in quiet times; none did, they are forgotten; no siege, nothing")
def _():
    import planner_trap_moves as T
    s = state()
    now = 1 * 403200 + 10 * DAY
    for kills, want in ((10, {"move": True, "n": 3}), (19, {"move": True, "forget": True})):
        m = memory()
        assert ask(state(day=5, held=0), m) == []
        T.told([{"what": "siege_summary", "invaders": 20, "kills": kills, "since": now - 3 * DAY, "until": now - DAY}], m)
        assert ask(s, m) == [{"type": "defence_traps", **want}]
        assert ask(s, m, defence_trapmoves_on=False) == []
        assert ask({**s, "civ_alert": True}, m) == [] and ask({**s, "others_on_map": {"threats": [{"id": 1, "invader": True}]}}, m) == []
        assert ask(state(sprung=0), m) == [] and ask(s, m) == [], "done: not asked again"
    m = memory()
    T.told([{"what": "intruders_gone", "invaders": 1, "kills": 0, "until": now}], m)
    assert ask(s, m) == []


@test("the siege's own summary reaches it, with the last cycle's dead counted")
def _():
    import scenario_siege as R
    assert all(ok for _n, ok, _w in R.run())
    src = (ROOT / "brain/planner_siege_watch.py").read_text(encoding="utf-8")
    assert "told(out, memory)" in src


@test("the squads stand behind the second line of the gate they come at, only with both switches on")
def _():
    import planner_siegecraft as C
    s = state()
    s["entrances"]["entrances"] = [{"id": 1, "kind": "surface", "x": 20, "y": 50, "z": 100}]
    s["others_on_map"]["threats"] = [{"id": 9, "invader": True, "pos": {"x": 5, "y": 50, "z": 100}}]
    s["defence"].update(works=[{"kind": "line", "spot": "20,50,100", "linked": True, "way": {"behind": {"x": 25, "y": 50, "z": 100}}}],
                        army={"ok": True, "kinds": {}, "digs": []}, breach={})
    cfg = {"defence_craft_on": True, "defence_breach_on": True, "defence_siegeway_on": True, "defence_line_on": True}
    m = memory()
    C.note(s, m, cfg)
    assert C.wait_at(m) == {"x": 25, "y": 50, "z": 100}
    for off in ("defence_siegeway_on", "defence_line_on"):
        C.note(s, m, {**cfg, off: False})
        assert C.wait_at(m) is None


@test("off as shipped, on trial; the traps' moves on")
def _():
    import features
    features.load()
    from planner_core import PLANNER_CONFIG
    from switches_off import TRIAL
    assert PLANNER_CONFIG["defence_siegeway_on"] is False and "defence_siegeway_on" in TRIAL and PLANNER_CONFIG["defence_trapmoves_on"] is True


@test("the model: an open way draws them only where the others cost two gates; it never keeps diggers out; the traps strike first there")
def _():
    from siege_ways import rows
    R = {(r["plan"].split(",")[0] + "|" + r["plan"].split(", ")[-1], r["army"], r["death"]): r for r in rows()}
    one = {k: v for k, v in R.items() if "b one gate" in k[0]}
    two = {k: v for k, v in R.items() if "b two gates" in k[0]}
    assert one and two
    assert all(v["way"] in ("b", None) for v in one.values()) and all(v["way"] in ("a", None) for v in two.values())
    assert all(v["before"] >= 1 for k, v in two.items() if k[1] != "neither")
    assert all(v["before"] == 0 for k, v in R.items() if "all shut" in k[0])
    assert all(v["end"] == "inside" for k, v in two.items() if k[1] != "neither"), "no plan keeps them out for good"


def track(last, day=5.0):
    return SimpleNamespace(last={"scene": {"scene": last}}, now=int(day * DAY), start=0, deaths=[], rule={}, day=lambda t=None: (int(day * DAY) if t is None else t) / DAY,
                           lost=lambda: False)


@test("the scene: past the bridge or the bridge down is a fail; never open is void with its reason; both good a pass")
def _():
    import scenario_scenes as S
    from scenario_defs import SCENARIOS
    rule = SCENARIOS["siege_way"]["rule"]
    t = lambda d: int(d * DAY)      # noqa: E731
    good = {"kind": "way", "came": 8, "shut_at": t(0.4), "up_at": t(0.5), "way_at": t(0.6), "before_most": 4, "caught": 2, "gone_at": t(3), "down_at": t(3.2), "cut": 0}
    judge = lambda s: S.KINDS["siege_way"](track(s), rule, False)      # noqa: E731
    assert judge(good)[0] == "pass", judge(good)
    assert judge({**good, "past_at": t(1), "past_most": 2})[0] == "fail"
    assert judge({**good, "bridge_down": t(1)})[0] == "fail"
    v = judge({**good, "way_at": None, "way_not": "they have a ram"})
    assert v[0] == "void" and "ram" in v[1][0]
    assert judge({**good, "before_most": 0, "caught": 0})[0] == "void"


@test("the real siege's measure: ticks a tile, rock and built walls apart, and what their ways first met")
def _():
    from scenario_siegerun import what_came
    g = {"total": 50, "most": 50, "digs": 3, "caged": 2, "meets": {"raised bridge x1 y2 z3": 5, "rock x4 y5 z6": 9},
         "cuts": [{"at": 100, "open_at": 400}, {"at": 100, "open_at": 600}, {"at": 0, "open_at": 90, "built": True}, {"at": 7}]}
    w = what_came(g)
    assert "a tile of rock in 500 ticks (2 seen)" in w and "built wall in 90 ticks" in w and "raised bridge x1" in w and "2 caught" in w
    assert what_came({"total": 3, "most": 3}).endswith("roles: )")


@test("the measure in the game: a cut tile's first and last tick, the first shut thing on a planned way")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua/ai-scenario-siege.lua").read_text(encoding="utf-8")
    part = src[src.index("CUTS_MAX, PLANS_MAX"):src.index("local function look(run)")]
    L = LuaRuntime(unpack_returned_tuples=True)
    got = L.execute("""
        local map = {['1,0,0'] = 'WALL', ['5,0,0'] = 'FLOOR'}
        local bridge = {gate_flags = {raised = true}, getType = function() return 1 end}
        function xyz2pos(x, y, z) return {x = x, y = y, z = z} end
        dfhack = {maps = {getTileType = function(x, y, z) return map[x .. ',' .. y .. ',' .. z] end},
                  buildings = {findAtTile = function(p) return p.x == 5 and bridge or nil end}}
        df = {tiletype = {attrs = {WALL = {shape = 'WALL', material = 'STONE'}, FLOOR = {shape = 'FLOOR', material = 'STONE'}}},
              tiletype_shape = {WALL = 'WALL', FLOOR = 'FLOOR'}, tiletype_material = {STONE = 'STONE'}, building_type = {'Bridge'}}
        local function vec(t) return setmetatable({}, {__index = function(_, i) return t[i + 1] end, __len = function() return #t end}) end
        """ + part + """
        local v = {next_dig_progress_ind = 1, dig_progress = vec{10}, dig_progress_x = vec{1}, dig_progress_y = vec{0}, dig_progress_z = vec{0},
                   next_cage_spring_ind = 2, plan = {{path = {x = vec{4, 5}, y = vec{0, 0}, z = vec{0, 0}}}, {path = {x = vec{1}, y = vec{0}, z = vec{0}}}}}
        local run = {}
        note_cuts(run, v, 100)
        map['1,0,0'] = 'FLOOR'
        note_cuts(run, v, 350)
        return run""")
    c = got.cuts[1]
    assert len(got.cuts) == 1 and (c.at, c.open_at) == (100, 350) and got.caged == 2
    assert dict(got.meets) == {"raised bridge x5 y0 z0": 100, "rock x1 y0 z0": 100}


if __name__ == "__main__":
    finish()
