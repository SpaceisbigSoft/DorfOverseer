"""(0.110 r2) The cavern way after the outside review and the merge: what may still open it wrongly, and the whole
life of a way on one drawn map with the lanes that hook into it (speed's rock_first, defence's walked joins, the
beasts' seal walls): built, opened for silk, shut in time with a beast coming, sealed, opened again.

    python tests/test_110_caverns_review.py
"""

from __future__ import annotations

import importlib.util
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import finish, test  # noqa: E402
import planner_cavern_way as CW  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402


def quiet(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod, real = importlib.util.module_from_spec(spec), harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


O = quiet("test_110_caverns_open")
DAY, SITE, READY, NEAR, py = O.DAY, O.SITE, O.READY, O.NEAR, O.py

# what the other lanes put round the way: the seal (ai-threats' part), its walls, the walked joins; units and a clock
MORE = r"""
local W, src = ...
local env = getmetatable(W.mods['ai-cavern-way']).__index
local mods = W.mods
W.units, W.timers, W.recalled = {}, {}, {}
env.df.global.world.units = setmetatable({}, {__index = function(_, key) if key == 'active' then return W.units end end})
env.df.unit = {find = function(id) for _, u in ipairs(W.units) do if u.id == id then return u end end end}
env.dfhack.maps.getTileFlags = function(x, y, z)
    return setmetatable({}, {__newindex = function(_, kk, v) if kk == 'dig' then W.setmark(x, y, z, nil) end end,
                             __index = function(_, kk) local t = W.tile(x, y, z); return kk == 'feature_global' and t and t.feature == true end})
end
env.dfhack.df2utf = function(s) return s end
local D = env.dfhack.units
D.isDead = function(u) return u.dead == true end
D.isActive = function(u) return not u.dead end
D.isCitizen = function(u) return u.citizen == true end
D.isFortControlled, D.isTame = D.isCitizen, function() return false end
D.isDanger = function(u) return u.great == true end
D.isGreatDanger, D.isForgottenBeast = D.isDanger, D.isDanger
D.getReadableName = function(u) return u.name end
env.dfhack.timeout = function(n, _, fn) table.insert(W.timers, {at = W.now + n, fn = fn}); return #W.timers end
env.dfhack.timeout_active = function(id, off)
    if off == nil then return W.timers[id] and W.timers[id].fn and true or nil end
end
W.fire = function()
    for i = 1, #W.timers do
        local t = W.timers[i]
        if t.fn and W.now >= t.at then local fn = t.fn; t.fn = nil; fn() end
    end
end
mods['ai-mood-help'] = {web_loose = function() return true end}
mods['ai-werecells'] = {shape_at = function(x, y, z) local t = W.tile(x, y, z); return t and t.shape end,
                        walk_group = function(x, y, z) local g = W.group(x, y, z); return g ~= 0 and g or nil end}
mods['ai-cavern-recall'] = {call_up = function(us) for _, u in ipairs(us) do W.recalled[u.id] = true end return {ok = true, added = #us, recallable = #us} end,
                            release = function() W.recalled = {} return {ok = true, released = 0} end, near_way = function() return false end}
mods['ai-seal-doors'] = {look = function() return {} end, note = function() end}
local U = mods['ai-util']
U.lock_door = function(b, v) b.door_flags.forbidden = v end
U.hold_seal_doors = function() end
U.name_of = function(u) return u.name end
local G = mods['ai-gates']
G.lever_targets = function(links, l) local out = {}; for t, ls in pairs(links) do for _, x in ipairs(ls) do if x == l then out[#out + 1] = t end end end return out end
for _, n in ipairs({'ai-defence-audit', 'ai-feat-seal'}) do
    mods[n] = setmetatable({}, {__index = env})
    assert(load(src[n], n, 't', mods[n]))()
end
local T = setmetatable({STATE_KEY = 'th'}, {__index = env})
W.td = {sealed = W.sealed, openings = {}}
T.load_state = function() return W.td end
local function cave(x, y, z) local t = W.tile(x, y, z); return t and t.feature == true end
T.on_cavern_tile, T.cavern_gids = cave, function() return {} end
T.seal_lockable, T.note_opening = function() return true end, function() end
T.seal_holds = function() return {locked = {}} end
T.PART_LOCALS = {U = U, report_citizens = function() return W.cits end, now_tick = function() return W.now end, name_of = U.name_of,
                 save_state = function() end, okey = function(x, y, z) return W.k(x, y, z) end, watcher_held = function() return {} end,
                 lure_open_ids = function() return {} end, insane_held = function() return {} end,
                 citizens = function() return W.cits, {[1] = true} end}
mods['ai-threats'] = T
assert(load(src['ai-threats-seal'], 'ai-threats-seal', 't', T))()
W.T = T
"""


class Joined(O.Fort):
    """O.Fort with the seal, its walls, the walked joins and a beast that walks."""

    def __init__(self, **kw):
        super().__init__(**kw)
        names = ("ai-defence-audit", "ai-feat-seal", "ai-threats-seal")
        self.lua.execute(MORE, self.W, self.lua.table_from({n: (ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8") for n in names}))
        self.beast, self.met = None, []

    def cycle(self, **state):
        # (the report's date and the bridge's clock the same)
        return super().cycle(**{"date": {"year": self.W.now // (336 * DAY), "tick": self.W.now % (336 * DAY)}, **state})

    def passable(self, k):
        b = self.bld(k)
        return super().passable(k) and not (b is not None and b.door_flags is not None and b.kind == "Door" and b.built and b.door_flags.forbidden)

    def arrive(self, x, y):
        self.beast = self.lua.table_from({"id": 7, "name": "Fire Eye", "great": True, "flags1": self.lua.table_from({}),
                                          "enemy": self.lua.table_from({"caste_flags": self.lua.table_from({})}),
                                          "pos": self.lua.table_from({"x": x, "y": y, "z": 5})})
        self.W.units[1] = self.beast
        self.W.beasts = self.lua.table_from([self.lua.table_from({"cavern": True, "name": "Fire Eye"})])

    def slain(self):
        self.beast = None
        self.W.units = self.lua.table_from([])
        self.W.beasts = self.lua.table_from([])

    def beat(self, tiles=12):
        """100 ticks: the beast comes `tiles` nearer to the nearest dwarf it can walk to (doors and hatches broken), the timers run."""
        self.W.now += 100
        self.groups = None
        if self.beast is not None:
            p = self.beast.pos
            path = self.way_to((p.x, p.y, p.z))
            for k in path[:tiles]:
                b = self.bld(k)
                if b is not None and b.kind in ("Door", "Hatch"):
                    self.W.bld[f"{k[0]},{k[1]},{k[2]}"] = None
                    break
                p.x, p.y, p.z = k
                self.met.append(k)
        self.groups = None
        self.W.fire()
        self.groups = None

    def way_to(self, a):
        """Its walk to a dwarf: no raised bridge, no wall; doors and hatches are no hindrance."""
        goal = {(c.pos.x, c.pos.y, c.pos.z) for c in self.W.cits.values()}
        seen, q = {a: None}, deque([a])
        while q:
            k = q.popleft()
            if k in goal:
                out = []
                while seen[k] is not None:
                    out.append(k)
                    k = seen[k]
                return out[::-1]
            x, y, z = k
            here = self.tiles[k].shape
            for n in [(x + dx, y + dy, z) for dx, dy in NEAR] + [(x, y, z - 1), (x, y, z + 1)]:
                if n in seen or not O.Fort.passable(self, n):
                    continue
                if n[2] != z and not (here in (O.UP if n[2] > z else O.DOWN) and self.tiles[n].shape in (O.DOWN if n[2] > z else O.UP)):
                    continue
                seen[n] = k
                q.append(n)
        return []

    def dwarf(self, i, x, y, z):
        self.W.cits[i] = self.lua.table_from({"id": i, "citizen": True, "name": f"dwarf {i}", "pos": self.lua.table_from({"x": x, "y": y, "z": z})})

    def webs(self, n=30):
        self.lua.execute("local W, n = ...; local e = getmetatable(W.mods['ai-cavern-way']).__index; "
                         "for i = 1, n do e.df.global.world.items.other.ANY_WEBS[i] = {pos = {x = 40, y = i, z = 5}} end", self.W, n)

    def plan(self):
        return py(self.W.site[SITE].plan)

    def seal(self, up=True):
        door = self.plan()["door"]
        self.W.td.openings = self.lua.table_from({"w": self.lua.table_from({"kind": "cavern", **door})})
        opts = self.lua.table_from({"destroyer": "Fire Eye breaks buildings", "beast_ids": self.lua.table_from([7]), "recall": True, "recall_ticks": 300})
        return py(self.W.T.seal_cavern("all caverns", self.lua.table_from([]), not up, False, 2, 8, True, opts))


SILK = {"buildings": {"workshops": {"Loom": 1}}}


def wanting_silk(fn):
    import planner_mood_help as PM
    real = PM.silk_wanted
    PM.silk_wanted = lambda *_a: "the looms want thread"
    try:
        return fn()
    finally:
        PM.silk_wanted = real


@test("the whole life on one map, all four lanes' hooks in it: a dead end beside the stair, the way built, shut, opened for silk; "
      "a beast comes: shut before it is at the drawbridge; sealed, no wall at the way's own door; gone: opened for silk again")
def _():
    f = Joined(lag=2)
    f.play(200, lambda w: w["state"] == "hatch")
    p = f.plan()
    f.tiles[p["top"]["x"] + 1, p["top"]["y"], 12] = f.lua.table_from({"shape": "FLOOR", "material": "STONE"})     # A's z159
    n = f.play(336, READY)
    w = f.report()
    assert n is not None and w["breached"] and w["guard"] == "bridge" and not w.get("joined"), (w, f.log[-12:])
    f.webs()

    def life():
        assert f.play(12, lambda w: w["gate"] == "open" and w["open_for"] == "silk", **SILK) is not None, (f.report(), f.log[-6:])
        b1, spider = tuple(p["tunnel"][0][c] for c in "xyz"), (40, 10, 5)
        assert f.passable(b1) and spider in f.fort(), (f.passable(b1), f.report(), f.log[-4:])
        # a collector beyond, a beast at the far end of the cavern
        f.dwarf(2, 34, 15, 5)
        f.arrive(60, 30)
        deep = {"dangers": [{"name": "Fire Eye", "layer": "Cavern1", "kind": "forgotten beast", "id": 7}],
                "caverns": [{"name": "Cavern1", "z_top": 8, "z_bottom": 2}]}
        w, _notes = f.cycle(deep=deep, **SILK)
        assert f.report()["gate"] == "open" and w["beyond"] == 1, (w, f.log[-2:])                      # (held open for the collector, and he is called up)
        from planner_cavern_ways import way_recall
        out = []
        ctx = type("C", (), {"cfg": f.cfg, "memory": f.memory})
        way_recall({"date": {"year": 5, "tick": 0}, "cavern_way": w, "deep": deep, "threats": {}, "others_on_map": {}, "settings": {}}, ctx, out, [])
        assert [q.action.get("recall_only") for q in out] == [True], out
        f.dwarf(2, 14, 14, 20)                                                  # home
        for _i in range(12):
            f.beat()
        fort_side = {(p["top"]["x"], p["top"]["y"], z) for z in range(5, 21)} | {b1}
        w = f.report()
        assert w["gate"] == "closed" and w["bridge_up"] and len(f.met) >= 8 and not fort_side & set(f.met), (w, f.met[-5:])
        r = f.seal()
        assert r.get("way_held") == "bridge" and not r.get("open_or_lost"), r
        rows = py(f.W.mods["ai-feat-seal"].look(False)).get("rows") or []
        assert all(x["state"] in ("way", "lost") for x in rows) and not [b for b in f.W.bld.values() if b.kind == "Construction"], rows
        f.play(20, deep=deep, threats={"sealed": {"all caverns": {"doors": 1}}}, **SILK)
        assert f.report()["gate"] == "closed" and not fort_side & set(f.met)
        f.slain()
        f.seal(up=False)
        at = f.W.now
        assert f.play(60, lambda w: w["gate"] == "open" and w["open_for"] == "silk", **SILK) is not None, (f.report(), f.log[-8:])
        assert f.W.now - at <= 30 * DAY and f.report()["door_id"], f.report()
    wanting_silk(life)


@test("review 1: a hole beside the unfinished stair that comes out in the cavern: the rock no longer holds, and the hatch keeps "
      "shut with a beast there; a mere pocket opens it for the builders")
def _():
    for cave in (False, True):
        f = Joined(lag=0)
        f.play(200, lambda w: w["state"] == "hatch")
        p = f.plan()
        for x in range(p["top"]["x"] + 1, 31 if cave else p["top"]["x"] + 4):
            f.tiles[x, p["top"]["y"], 8 if cave else 12] = f.lua.table_from({"shape": "FLOOR", "material": "STONE"})
        f.arrive(40, 10)
        f.W.env.build_step(f.lua.table_from({}), False, f.layers)
        br = f.bld(tuple(p["tunnel"][0][c] for c in "xyz"))
        br.since = f.W.now + 40 * DAY                                          # (its builder has not come yet)
        f.play(30, deep={"dangers": [{"name": "Fire Eye", "layer": "Cavern1"}]})
        w = f.report()
        assert bool(w.get("side_open")) is cave, w
        assert w["gate"] == ("closed" if cave else "open") and f.count("open_for_bridge") == (0 if cave else 1), (cave, w, f.log)


@test("review 2, 5: the last tile's job that will not come off the list is not 'called off'; another way found open while the "
      "job waits: taken back, and the gate never opened again for it")
def _():
    f = Joined(lag=9)
    assert f.play(400, lambda w: w["state"] == "breaching") is not None, f.log[-9:]
    f.day()
    door = f.plan()["door"]
    jobs = f.W.mods["ai-cavern-way"].dfhack.job
    remove = jobs.removeJob
    jobs.removeJob = f.lua.eval("function() error('no') end")
    r = py(f.W.mods["ai-cavern-plug"].unmark(f.lua.table_from(door), False))
    assert r["ok"] is False and "job" in r["error"], r
    jobs.removeJob = remove
    f.W.env.set_gate(False, "danger", False)
    ways = f.W.mods["ai-cavern-ways"]
    ways.verdict = f.lua.eval("function() return {complete = true, closed = false, n_open = 1, open = {{x = 1, y = 1, z = 5, kind = 'stair'}}} end")
    f.play(3)
    w = f.report()
    assert w["state"] == "breach" and w["gate"] == "closed" and not list(f.W.jobs.values()) and f.count("open_for_breach") == 0, (w, f.log[-5:])


@test("review 3: a hostile comes within 20 tiles while the last tile is dug: the watcher takes the job back within a beat, and the "
      "digger beyond the gate is called up")
def _():
    f = Joined(lag=9)
    assert f.play(400, lambda w: w["state"] == "breaching") is not None
    f.day()
    p = f.plan()
    f.report()
    f.arrive(p["out"]["x"] + 16, p["out"]["y"])
    f.W.beasts = f.lua.table_from([])
    f.W.now += 100
    f.W.fire()
    assert not list(f.W.jobs.values()) and f.report()["state"] == "breach", f.report()
    from planner_cavern_ways import way_recall
    out, ctx = [], type("C", (), {"cfg": f.cfg, "memory": f.memory})
    near = {"date": {"year": 5, "tick": 0}, "cavern_way": {"state": "breaching", "breached": False, "gate": "open", "beyond": 1, "door": p["door"],
                           "dangers": [{"id": 9, "name": "a troll", "d": 15}]}, "threats": {}, "others_on_map": {},
            "deep": {"caverns": [{"name": "Cavern1", "z_top": 8, "z_bottom": 2}]}}
    way_recall(near, ctx, out, [])
    assert len(out) == 1, out
    out.clear()
    near["cavern_way"]["state"] = "bridge_building"
    way_recall(near, ctx, out, [])
    assert not out


@test("review 4: a level beside the stair that nobody can walk to brings the plug no builder: the gate is opened for them")
def _():
    f = Joined()
    assert f.play(336, READY) is not None
    f.W.mods["ai-defence-audit"].set_switches(f.lua.table_from({"audit": False}))          # (the other lane's mend off: ours alone)
    p = f.plan()
    f.tiles[p["top"]["x"] + 1, p["top"]["y"], 12] = f.lua.table_from({"shape": "FLOOR", "material": "STONE"})
    b1 = p["tunnel"][0]
    f.W.bld[f"{b1['x']},{b1['y']},{b1['z']}"] = None                                      # the drawbridge gone
    f.groups = None
    plug = f.W.mods["ai-cavern-plug"]
    d = f.W.site[SITE]
    f.lua.execute("""local W, p = ...; W.bld[W.k(p.x, p.y, p.z)] = {id = 900, kind = 'Construction', built = false, x = p.x, y = p.y, z = p.z, since = W.now,
        jobs = {}, getType = function(s) return s.kind end, getBuildStage = function() return 0 end, getMaxBuildStage = function() return 1 end}
        W.site['%s'].plug = {x = p.x, y = p.y, z = p.z}""" % SITE, f.W, f.lua.table_from(p["tunnel"][1]))
    r = py(plug.step(d, f.W.env.status(d), True, f.W.now))
    assert r.get("stage") == "open_for_plug", r


@test("review 6, 8: miners slower than the job's 21 days: the way is dug all the same, its last tile too; no tile dug is told in "
      "days as it is, not from the last mark")
def _():
    f = Joined(lag=30)
    n = f.play(4 * 336, READY)
    assert n is not None, (f.report(), f.log[-12:])
    f = Joined(lag=9999)
    f.play(150)
    w = f.report()
    assert w["dig_idle_days"] >= 140 and 2 <= f.count("dig") + f.count("dig_again") <= 4, (w["dig_idle_days"], f.log)


@test("review 7: the Rules switch off while the drawbridge's builders have the hatch open: shut")
def _():
    base = {"breached": False, "gate": "open", "beyond": 0, "door": {"x": 1, "y": 1, "z": 1}, "dangers": [], "bridge": {"x": 1}}
    for state in ("bridge_building", "bridge_linking", "bridge_given_up"):
        props = []
        s = {"date": {"year": 5, "tick": 0}, "cavern_way": {**base, "state": state}, "settings": {"cavern_way": False}, "dwarves": {"total": 50},
             "deep": {}, "threats": {}, "lures": {}, "others_on_map": {}}
        CW._cavern_way_rule(s, dict(PLANNER_CONFIG), props, [], Memory())
        assert [p.action.get("step") for p in props if p.rule == "cavern_way_shut"] == ["shut"], (state, props)


@test("review 9: a plan given up after its levers were placed early: levers down, the waiting dig jobs off the list")
def _():
    f = Joined(lag=99)
    f.play(6)
    f.lua.execute("""local W = ...; local e = getmetatable(W.mods['ai-cavern-way']).__index
        e.dfhack.buildings.deconstruct = function(b) W.bld[W.k(b.x, b.y, b.z)] = nil end""", f.W)
    assert len([b for b in f.W.bld.values() if b.kind == "Trap"]) == 2 and list(f.W.jobs.values()), f.log
    d = f.W.site[SITE]
    top = d.plan.top
    B = f.W.mods["ai-builder"]
    B.qf_try = f.lua.eval("function() return false end")
    cell = f.lua.table_from([f.lua.table_from({"x": 0, "y": 0, "text": "i"})])
    for _i in range(3):
        r = py(f.W.mods["ai-cavern-dig"].refused(d, cell, top.z - 3, False, f.W.now, 0))
    assert r.get("given_up") and r.get("taken_down") == 2, r
    assert not [b for b in f.W.bld.values() if b.kind == "Trap"] and not list(f.W.jobs.values()), py(f.W.jobs)


@test("merged review, digging 1: a dig job of a plan that will not come off the list keeps the plan and its pieces")
def _():
    f = Joined(lag=99)
    f.play(6)
    f.W.mods["ai-cavern-way"].dfhack.job.removeJob = f.lua.eval("function() error('no') end")
    f.W.mods["ai-builder"].qf_try = f.lua.eval("function() return false end")
    d = f.W.site[SITE]
    cell = f.lua.table_from([f.lua.table_from({"x": 0, "y": 0, "text": "i"})])
    for _i in range(4):
        r = py(f.W.mods["ai-cavern-dig"].refused(d, cell, d.plan.top.z - 3, False, f.W.now, 0))
    assert not r.get("given_up") and "would not come off" in r["error"] and f.W.site[SITE].plan is not None, r
    assert len([b for b in f.W.bld.values() if b.kind == "Trap"]) == 2


@test("merged review, gates 1: the seal's urgent plug waits for whoever is beyond, but for a beast near the way; a plug that parts "
      "a dwarf from the fort with no danger about comes down again")
def _():
    f = Joined()
    assert f.play(336, READY) is not None
    p = f.plan()
    b1, t2 = p["tunnel"][0], p["tunnel"][1]
    f.W.bld[f"{b1['x']},{b1['y']},{b1['z']}"] = None
    f.W.bld[f"{p['top']['x']},{p['top']['y']},{p['top']['z']}"].door_flags.closed = False
    plug, d = f.W.mods["ai-cavern-plug"], f.W.site[SITE]
    f.W.mods["ai-cavern-way"].dfhack.constructions = f.lua.eval("{designateRemove = function(p) REMOVED = p; return true end}")
    f.groups = None
    step = lambda: py(plug.step(d, f.W.env.status(d), False, f.W.now, True, True))      # noqa: E731
    f.dwarf(2, 34, 15, 5)
    r = step()
    assert r["ok"] is False and r["beyond"] == 1 and d.plug is None, r
    f.arrive(p["out"]["x"] + 10, 10)
    B = f.W.mods["ai-builder"]
    real, B.quickfort_apply = B.quickfort_apply, f.lua.eval("function() return {build_designated = 1} end")
    f.W.mods["ai-cavern-plug"].dfhack.gui.showAnnouncement = f.lua.eval("function() end")
    assert step()["stage"] == "plug_placed" and d.plug.x == t2["x"]
    B.quickfort_apply = real
    # it stands, and the beast is gone: nobody stays walled out
    f.tiles[t2["x"], t2["y"], t2["z"]] = f.lua.table_from({"shape": "WALL", "material": "CONSTRUCTION"})
    f.slain()
    f.groups = None
    top = f.W.bld[f"{p['top']['x']},{p['top']['y']},{p['top']['z']}"]
    top.door_flags.closed = True                                      # (nobody gets to it through the shut hatch: opened first)
    f.groups = None
    assert step()["stage"] == "open_for_plug" and top.door_flags.closed is False
    r = step()
    assert r["stage"] == "plug_removing" and "beyond" in r["why"], r


@test("second review: the plug's own builder on the stair or before it does not have it taken away; a plug with its bridge built: gate and "
      "bridge opened for whoever takes it down, again after a danger shut them; the brain asks for both")
def _():
    f = Joined()
    assert f.play(336, READY) is not None
    p, d, plug = f.plan(), f.W.site[SITE], f.W.mods["ai-cavern-plug"]
    f.W.mods["ai-cavern-way"].dfhack.constructions = f.lua.eval("{designateRemove = function(p) return true end}")
    f.W.mods["ai-cavern-plug"].dfhack.gui.showAnnouncement = f.lua.eval("function() end")
    t2 = p["tunnel"][1]
    f.tiles[t2["x"], t2["y"], t2["z"]] = f.lua.table_from({"shape": "WALL", "material": "CONSTRUCTION"})
    d.plug = f.lua.table_from(t2)
    step = lambda: py(plug.step(d, f.W.env.status(d), False, f.W.now))      # noqa: E731
    f.groups = None
    assert step()["stage"] == "open_for_plug"
    st = f.report()
    assert not st.get("bridge_up") and not st["hatch_closed"], st
    assert step()["stage"] == "plug_removing"
    f.W.env.set_gate(False, "danger", False)
    assert step()["stage"] == "open_for_plug"
    import planner_cavern_plug as PP
    s = {"date": {"year": 1, "tick": 0}, "threats": {}, "others_on_map": {}, "deep": {}, "lures": {}, "settings": {}}
    row = {"x": 1, "y": 1, "z": 1, "elevation": 1}
    for w in ({"plug": {**row, "state": "removing"}, "gate": "closed"}, {"plug": {**row, "state": "built", "needed": True}, "gate": "closed", "beyond": 1}):
        out = []
        assert PP.plug_rule(s, f.cfg, {"state": "ready", "breached": True, **w}, out, [], f.memory) and [q.action["step"] for q in out] == ["build"], w
    # planned only, its bridge gone, and its builder on the way down
    b1 = p["tunnel"][0]
    f.W.bld[f"{b1['x']},{b1['y']},{b1['z']}"] = None
    f.tiles[t2["x"], t2["y"], t2["z"]] = f.lua.table_from({"shape": "FLOOR", "material": "STONE"})
    f.lua.execute("""local W, p = ...; W.bld[W.k(p.x, p.y, p.z)] = {id = 900, kind = 'Construction', built = false, x = p.x, y = p.y, z = p.z, since = W.now,
        jobs = {}, getType = function(s) return s.kind end, getBuildStage = function() return 0 end, getMaxBuildStage = function() return 1 end}""",
                  f.W, f.lua.table_from(t2))
    f.dwarf(2, p["top"]["x"], p["top"]["y"], 9)
    f.dwarf(3, b1["x"], b1["y"], b1["z"])
    f.groups = None
    r = step()
    assert r.get("waiting") and r["plug"] == "planned" and f.bld((t2["x"], t2["y"], t2["z"])) is not None, r


@test("second review: the last tile's job nobody comes for, the gate open: taken back and marked anew without the brain")
def _():
    f = Joined(lag=9999)
    f.lag = 0
    f.play(400, lambda w: w["state"] == "breaching")
    f.lag = 9999
    f.day()
    for _i in range(23):
        w = f.report()
        f.W.now += DAY
    assert w["state"] in ("breach", "breaching") and f.report()["state"] == "breach" and not list(f.W.jobs.values()), (w, f.log[-3:])


@test("a beast living below: the way is still looked for, dug and gated down to its last tile, which waits; the beast gone, it is "
      "through within weeks")
def _():
    f = Joined(lag=2)
    f.W.beasts = f.lua.table_from([f.lua.table_from({"cavern": True, "name": "Fire Eye"})])
    f.W.sealed["all caverns"] = f.lua.table_from({"ids": f.lua.table_from([]), "tick": 1})
    below = {"deep": {"dangers": [{"name": "Fire Eye", "layer": "Cavern1"}]}, "threats": {"sealed": {"all caverns": {"doors": 1}}}}
    f.play(200, **below)
    w = f.report()
    assert w["state"] == "breach" and w["breached"] is False and w["bridge_linked"] and w["gate"] == "closed", (w, f.log[-6:])
    f.W.beasts = f.lua.table_from([])
    f.W.sealed["all caverns"] = None
    assert f.play(40, READY) is not None, (f.report(), f.log[-6:])


if __name__ == "__main__":
    finish()
