"""(0.118, scenes2) lua/ai-scenario-waited.lua whole: each scene staged on the drawn world of the AI's own module, which then does its
work there (ai-tree-stair with ai-gates and f_gates; ai-feat-seal; ai-cavern-scan), and the verdict of brain/scenario_waited.py.

    python tests/test_118_scenes2_waited.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import scenario_defs as SD  # noqa: E402
import scenario_waited as SW  # noqa: E402

DAY = 1200
SRC = (ROOT / "lua/ai-scenario-waited.lua").read_text(encoding="utf-8")
LOAD = r"""
local src, lua_now, putf = ...
local e = setmetatable({}, {__index = _G})
assert(load(src, 'ai-scenario-waited', 't', e))()
local X = {e = e, G = e.GAME, t0 = 0}
X.G.now = lua_now
X.G.put = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z}; if putf then putf(p) end return true end
X.G.begin = function(op, scene, beat, fn, T)
    X.run = {op = op, scene = scene, start = lua_now(), T = T, beat = beat}
    X.look = function() fn(X.run, scene); X.run.looked = lua_now() end
    return X.run
end
X.T = {danger_about = function() return X.danger end, plain_name = function(u) return u.name or 'one' end, drop_job = function() return true end}
X.stage = function(op, a, dry) return e.stage(op, a or {}, dry == true, X.T) end
return X
"""


def py(v):
    return {k: py(x) for k, x in v.items()} if hasattr(v, "items") else v


def judged(X, name, now, final=False):
    tr = SD.Track(SD.SCENARIOS[name], {"units": [], "what": X.run.op, "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
    tr.start, tr.now, tr.last = X.run.start, now, {"scene": {"op": X.run.op, "scene": py(X.run.scene)}}
    return SW.KINDS[tr.rule["kind"]](tr, tr.rule, final)


# --- the tree ------------------------------------------------------------------------------------------------

def orchard():
    """test_114's rig, he inside at first; a tree at 60,60 with one branch at z173, open air beside it down to the ground at z170."""
    ns: dict = {"__file__": str(ROOT / "tests" / "test_114_treefall_stair.py"), "__name__": "rig114s"}
    src = (ROOT / "tests" / "test_114_treefall_stair.py").read_text(encoding="utf-8")
    exec(compile(src[:src.index('@test("lua: step by step')], "rig114s", "exec"), ns)
    E, G, F, S, u, laid, here, home = ns["rig"]()
    t = ns["t"]
    G.shapes["60,60,172"], G.shapes["60,60,173"], G.groups["60,60,173"] = "EMPTY", "BRANCH", 0
    G.shapes["61,60,173"], G.groups["61,60,173"] = "EMPTY", 0
    x, y, z = E.unkey([k for k in E.GATES.inside.keys()][0])
    ins = f"{x},{y},{z}"
    u.pos, u.military, u.name = t({"x": x, "y": y, "z": z}), t({"squad_id": -1}), "Inod"
    G.groups[ins] = home
    for man in G.citizens.values():
        man.military = t({"squad_id": -1})
    E.stranded_citizens()
    now = lambda: E._now()  # noqa: E731
    E._now = ns["LUA"].eval("function(E) return function() return E.reqscript('ai-util').abs_tick() end end")(E)
    X = ns["LUA"].execute(LOAD, SRC, now, None)
    old = E.tile

    def tile(x, y, z):
        r = old(x, y, z)
        if r is not None and (x, y) == (60, 60) and z in (170, 173):
            r.material = "TREE"
        return r
    E.tile = tile
    X.G.folk = lambda: G.citizens
    X.G.unit = lambda i: u if i == 1 else None
    X.G.stand = lambda p, sky=None: G.shapes[f"{p.x},{p.y},{p.z}"] in ("BRANCH", "FLOOR")
    X.G.trees = lambda: ns["LUA"].table_from([t({"pos": t({"x": 60, "y": 60, "z": 170}), "dx": 1, "dy": 1, "high": 5})])
    X.G.tile = lambda x, y, z: E.tile(x, y, z)
    X.G.is_branch = lambda x, y, z: G.shapes[f"{x},{y},{z}"] == "BRANCH"
    X.G.stair = lambda: S
    X.G.perch = lambda p, g: F.perch(E, p, g)
    X.G.marked = lambda p: False
    X.T.interior_group = lambda: E.fort_interior().group
    X.T.group = lambda p: G.groups[f"{p.x},{p.y},{p.z}"] or 0
    X.T.may_go_out = lambda: lambda who: True
    return SimpleNamespace(**locals())


def climb(o, days, brain=True, comes=True):
    """A day's quarter at a time: f_gates asks, the masons build each step ordered, he walks down once the top joins his branch."""
    from features import f_gates
    from planner import Memory
    m, asks = Memory(), []
    cfg = dict(f_gates.CONFIG, gates_tree_stair_on=brain, gates_tree_days=0)
    for _ in range(days * 4):
        st = o.E.stranded_citizens()
        rows = [py(r) for r in (st.list.values() if st else [])]
        s = {"entrances": {"stranded": rows, "scanned": True}, "others_on_map": {"threats_that_can_reach_dwarves": 0}}
        props: list = []
        f_gates.tree_rule(s, SimpleNamespace(memory=m, cfg=cfg, now=int(o.now())), props, [])
        for p in props:
            asks.append(p.action["type"])
            r = o.S.build(o.t({k: v for k, v in p.action.items() if k != "type"})) if p.action["type"] == "gates_tree_stair" else o.t({"ok": True})
            f_gates.record(p.action, py(r), m, int(o.now()))
        for _i in range(12):
            for (x, y, z) in list(o.here):
                o.here.pop((x, y, z))
                o.G.shapes[f"{x},{y},{z}"] = "STAIR_UP" if z == 170 else "STAIR_DOWN" if z == 173 else "STAIR_UPDOWN"
                if z == 173:
                    o.G.groups["60,60,173"] = o.home            # (DF's walk map joins the branch to the stair)
            o.G.advance(25)
            o.X.look()
            if comes and o.G.groups["60,60,173"] == o.home:
                o.u.pos = o.t({"x": 61, "y": 61, "z": 170})
                o.G.shapes["61,61,170"], o.G.groups["61,61,170"] = "FLOOR", o.home
    return asks


@test("tree_stair whole: the branch found by the AI's own search, he is set there, cut off by the AI's own look, the stair asked for and built, down: pass")
def _():
    need_lua()
    o = orchard()
    r = o.X.stage("tree_up", None, True)
    assert r.ok and r.dry_run and r.up == 3 and (r.spot.x, r.spot.y, r.spot.z) == (60, 60, 173) and o.u.pos.z != 173, py(r)
    r = o.X.stage("tree_up")
    assert r.ok and r.what == "tree_up" and o.u.pos.z == 173, py(r)
    asks = climb(o, 6)
    s = py(o.X.run.scene)
    assert asks[0] == "gates_tree_stair" and s["asked_at"] and s["begun"] == 4 and s["stairs"] == 1 and s["down_at"], (asks, s)
    assert judged(o.X, "tree_stair", int(o.now()))[0] == "pass"


@test("tree_stair without the switch: the axe is asked for, no stair: a fail at the deadline; down by himself: void")
def _():
    o = orchard()
    assert o.X.stage("tree_up").ok
    asks = climb(o, 2, brain=False)
    assert "gates_tree_stair" not in asks and "gates_fell_tree" in asks, asks
    got = judged(o.X, "tree_stair", o.X.run.start + 14 * DAY, True)
    assert got[0] == "fail" and "no stair was asked for" in got[1][0], got
    o.X.run.unmake()
    assert o.u.pos.z != 173                    # (tidy: he is not the next scene's affair)
    o.u.pos = o.t({"x": 60, "y": 60, "z": 173})
    o.G.shapes["61,61,170"], o.G.groups["61,61,170"] = "FLOOR", o.home
    o.u.pos = o.t({"x": 61, "y": 61, "z": 170})
    for _ in range(4):
        o.X.look()
    assert judged(o.X, "tree_stair", int(o.now())) is None and judged(o.X, "tree_stair", int(o.now()) + 500)[0] == "void"


@test("tree_up refused, nothing done: no such branch, nobody free, a danger about")
def _():
    for change, word in ((lambda o: o.G.shapes.__setitem__("61,60,171", "BRANCH"), "no branch"), (lambda o: setattr(o.X.T, "may_go_out", lambda: lambda who: False), "no grown civilian"),
                         (lambda o: setattr(o.X, "danger", o.t({"name": "a giant"})), "already a threat")):
        o = orchard()
        for n in ("60,59", "60,61", "59,59", "59,60", "59,61", "61,59", "61,61"):
            o.G.shapes[n + ",172"] = "WALL"
        change(o)
        r = o.X.stage("tree_up")
        assert r.rejected and word in r.error and o.X.run is None and o.u.pos.z != 173, (word, py(r))


# --- the seal ------------------------------------------------------------------------------------------------

def hall(on=True):
    """test_110's hall with A's door 1267 on the seal; the switch as the brain sends it."""
    from test_110_beasts_seal import World
    w = World()
    lua = w.lua
    w.G.door(1267, 15, 25).getBuildStage = lambda b: 1
    lua.globals().E = w.E
    lua.execute("""
        local old = E.F.reqscript
        E.F.reqscript = function(n)
            if n == 'ai-cavern-apart' then return {on = function() return false end, release = function(id)
                for _, rec in pairs(E.G.td.sealed) do for i = #rec.ids, 1, -1 do if rec.ids[i] == id then table.remove(rec.ids, i) end end end
                E.G.blds[id].door_flags.forbidden = false
                return true end} end
            return old(n)
        end
        E.G.td.STATE = true""")
    X = lua.execute(LOAD, SRC, lua.eval("function() return E.G.t end"), None)
    folk = w.G.cit
    X.G.folk = lambda: folk
    X.G.seal = lambda: w.F
    X.G.threats = lua.eval("""function() local m = E.F.reqscript('ai-threats'); m.STATE_KEY = 'th'
        m.note_opening = function(d, x, y, z, k, s) d.openings[x .. ',' .. y .. ',' .. z] = {kind = k, source = s} return true end
        m.hold_seal_doors = function() end return m end""")
    X.G.util = lua.eval("""function() return {shut_door = function() end, lock_door = function(b, v) b.door_flags.forbidden = v end, site_put = function() return true end} end""")

    def build(p):
        b = w.G.door(777, p.x, p.y)
        b.getBuildStage = lambda _b: 1
        return 777
    X.G.build = build
    X.G.building = lambda i: w.G.blds[i]
    X.G.stands = lambda b: True
    X.G.free = lambda p: w.G.by[f"{p.x},{p.y},{p.z}"] is None
    X.G.shape = lambda p: w.G.tiles[f"{p.x},{p.y},{p.z}"] or "WALL"
    X.T.group = lambda p: w.F.GAME.group(p.x, p.y, p.z)
    X.T.interior_group = lambda: w.F.GAME.group(12, 21, 5)
    X.T.outside = lambda p: False
    w.F.act_keep(lua.table_from({"on": True, "round": on}))
    return w, X


def seal_days(w, X, days, change=None):
    for i in range(int(days * DAY // 50)):
        w.G.t += 50
        w.F.beat()
        if change:
            change(i)
        X.look()


@test("seal_round whole: a door in the hall, locked, on the seal's record; the AI's own watcher finds it parts nothing, lets it go after a day; open two days: pass")
def _():
    need_lua()
    w, X = hall()
    r = X.stage("seal_door", None, True)
    assert r.ok and w.G.blds[777] is None
    r = X.stage("seal_door")
    assert r.ok, py(r)
    b, p = w.G.blds[777], r.spot
    assert b.door_flags.forbidden is True and 777 in list(w.G.td.sealed["all caverns"]["ids"].values()) and w.G.td.openings[f"{p.x},{p.y},{p.z}"]
    seal_days(w, X, 1)
    assert not X.run.scene.let_at and X.run.scene.round_at
    seal_days(w, X, 3)
    s = py(X.run.scene)
    assert s["let_at"] and s["on"] and not s["relocked"] and "others_at" not in s, s
    got = judged(X, "seal_round", w.G.t)
    assert got[0] == "pass", (got, s)
    assert w.G.blds[1267].door_flags.forbidden is True


@test("seal_round without the switch: the lock stays: a fail; let go and locked again, the seal's other door left open, a beast with a way in: fails; the seal gone: void")
def _():
    w, X = hall(on=False)
    assert X.stage("seal_door").ok
    seal_days(w, X, 6)
    got = judged(X, "seal_round", w.G.t, True)
    assert got[0] == "fail" and "is off in the game" in got[1][0] and "'round'" in got[1][0], got

    def lock(i):
        if i == 70:
            w.G.blds[777].door_flags.forbidden = True
    w, X = hall()
    X.stage("seal_door")
    seal_days(w, X, 4, lock)
    assert judged(X, "seal_round", w.G.t)[0] == "fail"

    def loose(i):
        w.G.blds[1267].door_flags.forbidden = i < 40 or i == 45
    w, X = hall()
    X.stage("seal_door")
    seal_days(w, X, 3, loose)
    assert "1267" in judged(X, "seal_round", w.G.t)[1][0]
    w, X = hall()
    X.stage("seal_door")
    w.G.td.sealed["all caverns"] = None
    seal_days(w, X, 0.2)
    assert judged(X, "seal_round", w.G.t, True)[0] == "void"
    w, X = hall()
    w.G.td.sealed["all caverns"] = None
    assert "not sealed" in X.stage("seal_door").error and w.G.blds[777] is None


# --- one lost below ------------------------------------------------------------------------------------------

def cavern(switch=True):
    """test_114's map: the fort at z60, Cavern1's floor at z40, read by the AI's own ai-cavern-scan as the deep section does."""
    import test_114_cavopen_lost as C
    m = C.Map()
    m.W.switch = switch
    lua, clock = m.lua, {"t": 5000}
    X = lua.execute(LOAD, SRC, lambda: clock["t"], None)
    men = [lua.table_from({"id": i, "name": f"d{i}", "pos": lua.table_from({"x": i, "y": 5, "z": 60}), "military": lua.table_from({"squad_id": -1})}) for i in range(1, 6)]
    folk = lua.table_from(men)

    def deep():
        op, lost = m.read([(u.pos.x, u.pos.y, u.pos.z) for u in men])
        return lua.table_from({"caverns": lua.table_from([lua.table_from({"name": "Cavern1", "discovered": True, "open": op, "lost": lost or None})])})
    X.G.deep = deep
    X.G.folk = lambda: folk
    X.G.unit = lambda i: next((u for u in men if u.id == i and not u.dead), None)
    X.G.seen = lambda n: lua.table_from([lua.table_from({"x": x, "y": 10, "z": 40}) for x in (0, 5, 10)])
    X.G.stand = lambda p, sky=None: True
    X.G.lost_on = lambda: m.W.switch
    X.G.dangers = lambda: lua.table_from([])
    X.G.built_on = lambda g: lua.table_from({1: True})
    key = lua.eval("function(W, p) return W.group[p.x .. ',' .. p.y .. ',' .. p.z] or 0 end")
    X.T.group = lambda p: key(m.W, p)
    X.T.interior_group = lambda: C.FORT
    X.T.may_go_out = lambda: lambda who: True

    def play(days):
        for _ in range(int(days * DAY // 25)):
            clock["t"] += 25
            X.look()
    return SimpleNamespace(**locals())


@test("cavern_lost whole: one set below, the AI's own reading counts him lost and calls nothing open for two days; he is set back: pass")
def _():
    need_lua()
    c = cavern()
    r = c.X.stage("lost_below")
    assert r.ok and c.men[0].pos.z == 40, py(r)
    c.play(1.9)
    assert judged(c.X, "cavern_lost", c.clock["t"]) is None and c.men[0].pos.z == 40
    c.play(1)
    s = py(c.X.run.scene)
    assert (c.men[0].pos.x, c.men[0].pos.z) == (1, 60) and s["reads"] == s["lost_reads"] >= 4 and s["after"]["open"] is False, s
    assert judged(c.X, "cavern_lost", c.clock["t"])[0] == "pass"


@test("cavern_lost with the switch off reads open: a fail, played only when asked so; a way up there: void; he dies, or a cavern open before: void, not staged")
def _():
    c = cavern(switch=False)
    assert "has not reached" in c.X.stage("lost_below").error
    assert c.X.stage("lost_below", c.lua.table_from({"off": True})).ok
    c.play(0.5)
    got = judged(c.X, "cavern_lost", c.clock["t"])
    assert got[0] == "fail" and "off in the game" in got[1][0], got
    c.X.run.unmake()
    assert c.men[0].pos.z == 60
    c = cavern()
    c.X.stage("lost_below")
    c.men[0].dead = True
    c.play(0.1)
    assert judged(c.X, "cavern_lost", c.clock["t"])[0] == "void"
    c = cavern()
    c.X.stage("lost_below")
    for x in range(48):
        for y in range(16):
            c.m.W.put(x, y, 40, 1)
    c.play(3)
    got = judged(c.X, "cavern_lost", c.clock["t"], True)
    assert got[0] == "void" and "walked home" in got[1][0], got
    c = cavern()
    for x in range(48):
        for y in range(16):
            c.m.W.put(x, y, 40, 1)
    r = c.X.stage("lost_below")
    assert r.rejected and "reads open" in r.error, py(r)


# --- wiring --------------------------------------------------------------------------------------------------

@test("the bench plays each: its switches are the AI's, its op asked on a marked copy alone, the made-up game passes, fails and voids; beast_inside passes only with a squad sent")
def _():
    from test_106_scenario import lua_world
    import scenario_bench as SB
    import scenario_fake as SF
    import scenario_switches as SX
    bridge = (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    assert "'ai-scenario-waited'" in bridge
    for op in ("tree_up", "seal_door", "lost_below"):
        ask, w, env, back = lua_world(None)
        r = ask(op, args={})
        assert r["ok"] is False and "no scenario mark" in r["error"], r
    for n in SW.SCENARIOS:
        assert SX.unknown([], [], SD.SCENARIOS[n]["config"]) == []
    for n in (*SW.SCENARIOS, "beast_inside"):
        for play in ("pass", "fail", "void"):
            slot = SF.FakeSlot(n, play)
            r = SB.Play(slot, n, clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
            assert r["outcome"] == play and not r.get("trouble"), (n, play, r["reasons"], r.get("trouble"))
    slot = SF.FakeSlot("beast_inside", "pass")
    real = slot.watch
    slot.watch = lambda: {**real(), "ordered": []}
    r = SB.Play(slot, "beast_inside", clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
    assert r["outcome"] == "void" and "no wave was sent" in r["reasons"][0], r["reasons"]


if __name__ == "__main__":
    finish()
