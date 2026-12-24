"""(0.109 u2) The mist work and the water simulator it is tried with.

  * lua/ai-watersim.lua: its rules, and the depth it foretells in a waterwork read out of a real save;
  * lua/ai-waterworks-mist.lua: its plan in each form, what it refuses, the whole build with the map changed as
    the dwarves would and the water run by the simulator, the gates each alone, the emergency stop;
  * brain/planner_mist.py: off by default, shut when switched off, the parts ordered, the benefit told.

What only a game can say: real speeds, how far mist spreads, and whether the thoughts come.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain", "tools"):
    sys.path.insert(0, str(ROOT / d))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import water_bed as WB  # noqa: E402
from mist_world import step, world  # noqa: E402

DAY = 1200
FORMS = ("fall", "curtain", "basin", "run")


def key(c):
    return c.x, c.y, c.z


# --- the simulator --------------------------------------------------------------------------

def bend(diagonal=False):
    """A shaft full of water beside another, joined at the foot, over a corner or not."""
    cells = {(0, 0, z): (2 if z else 1, 0, False) for z in range(6)}
    foot = [(1, 1, 0), (2, 1, 0)] if diagonal else [(1, 0, 0), (2, 0, 0)]
    for c in foot:
        cells[c] = (1, 0, False)
    x, y, _z = foot[-1]
    for z in range(1, 6):
        cells[x, y, z] = (2, 0, False)
    got, _i, _o = WB.run(cells, [(0, 0, 5, 5)], steps=300, look=50)
    return [round(got.get((x, y, z), (0, 0))[0]) for z in range(6)]


@test("sim: water under pressure climbs the other arm of a bend to one level under its source, and not at all past a corner")
def _():
    straight = bend()
    assert straight[:4] == [7, 7, 7, 7] and sum(bend(diagonal=True)) <= 14, (straight, bend(True))
    assert bend(True)[2:] == [0, 0, 0, 0], bend(True)


@test("sim: a real waterwork begun dry comes to rest as the save has it (983/7ths under the floor, the floor a film); "
      "its drain stopped, it floods")
def _():
    d = json.loads((ROOT / "tests" / "fixtures" / "f109" / "water-foot.json").read_text(encoding="utf-8"))
    cells = {tuple(r[:3]): (r[3], r[4], bool(r[5])) for r in d["cells"]}
    got, i, o = WB.run(cells, [(33, 124, 130, 130, 0.7)], steps=3500, look=100)
    at = WB.levels(cells, got, [129, 128])
    assert at[128]["map_water"] == 983 and abs(at[128]["sim_water"] - 983) <= 30, at
    assert abs(at[128]["sim_full"] - at[128]["map_full"]) <= 5 and at[129]["sim_water"] <= at[129]["map_water"] + 10 and o > 0.8 * i, (at, i, o)
    shut = {c: v for c, v in cells.items() if c != (47, 32, 127)}
    got, i, o = WB.run(shut, [(33, 124, 130, 130, 0.7)], steps=3500, look=100)
    assert WB.levels(shut, got, [129])[129]["sim_wet"] > 150 and o == 0


# --- the plan --------------------------------------------------------------------------------

@test("plan: each form fits; two gates in series on one line, a grate before them, the fall over a corner, nothing touched by a dry run")
def _():
    seen = {}
    for form in FORMS:
        lua, env, W = world()
        r = step(lua, env, dry_run=True, forms=[form], size=2)
        assert r.ok, (form, r.error)
        p = r.plan
        assert p.form == form and p.fall == 4 and len(W.designated) == 0 and W.saved["ai-overseer/waterworks"] is None
        line = [key(c) for c in (p.plug, p.grate, p.gate2, p.between, p.gate)]
        step_ = {tuple(b[i] - a[i] for i in range(3)) for a, b in zip(line, line[1:])}
        assert len(step_) == 1, line
        wet = {key(c) for c in p.tiles.values()}
        for c in p.falls.values():
            if c.z == 99:
                near = [(c.x + dx, c.y + dy, 99) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
                others = {key(q) for q in p.falls.values()}
                assert not [n for n in near if n in wet and n not in others], "the feed meets the shaft over a corner only"
        t = p.trial
        assert t.spare_in >= 4 and t.spare_out >= 0.9 * t.spare_in and t.spare_chamber < 1 and t.splash <= 12 and t.blocked_steps, dict(t)
        assert p.edge.x in (0, 99) or p.edge.y in (0, 99)
        names = [ph.name for ph in p.phases.values()]
        assert names.index("the map's edge, carved open") < names.index("the feed"), "the drain first, the river last"
        seen[form] = len(p.landing), len(p.phases[1].cells)
    assert seen["curtain"][0] == 3 and len(set(seen.values())) == 4, seen


@test("plan: the fall is as high as the map makes it, the place moves with the hall, the seed and the forms asked choose")
def _():
    lua, env, W = world(hall=88)
    assert step(lua, env, dry_run=True).plan.fall == 11
    sites = set()
    for seed in (1, 2, 3, 4):
        lua, env, W = world()
        p = step(lua, env, dry_run=True, forms=["run"], seed=seed).plan
        sites.add((p.site.x, p.site.y, p.tiles[len(p.tiles)].x))
    assert len(sites) >= 2, sites


@test("plan: refused: no river, only a pool, the hall above the river, an aquifer or a cavern round it, rock too thin; and why is said")
def _():
    T = None
    lua, env, W = world()
    T = lua.table_from
    W.survey = T({"bodies": T([T({"kind": "pool", "nearest": T({"x": 20, "y": 50, "z": 99})})])})
    assert "only running water" in step(lua, env).error and len(W.designated) == 0
    lua, env, W = world(hall=98)
    assert "levels under the river" in step(lua, env).error
    lua, env, W = world()
    lua.execute("""local W = ...; local get = W.get
        W.get = function(x, y, z) local t = get(x, y, z); if z == 93 then return {shape = 'WALL', material = 'STONE', aquifer = true} end return t end""", W)
    assert step(lua, env).rejected
    lua, env, W = world()
    lua.execute("""local W = ...; local get = W.get
        W.get = function(x, y, z) if z == 92 and x > 40 then return {shape = 'EMPTY', material = 'AIR', feature = true, liquid = true, depth = 4} end return get(x, y, z) end""", W)
    assert step(lua, env).rejected


@test("plan: a drain that stops short floods the trial, and the trial says so")
def _():
    lua, env, W = world()
    p = step(lua, env, dry_run=True, forms=["fall"]).plan
    bad, _found = env.mist_trial(p)
    assert bad is None
    # the edge left uncarved: the same plan with its last tile no way out
    lua.execute("""local env, p = ...
        local run = env.mist_run
        env.mist_run = function(q, o) o.blocked = true return run(q, o) end""", env, p)
    bad = env.mist_trial(p)
    bad = bad[0] if isinstance(bad, tuple) else bad
    assert "trial" in bad, bad


# --- the whole build ------------------------------------------------------------------------

def saved(W):
    return W.saved["ai-overseer/waterworks"].works.mist


def gates(env, p):
    return (env.building(p.gate2.x, p.gate2.y, p.gate2.z, "Floodgate"), env.building(p.gate.x, p.gate.y, p.gate.z, "Floodgate"))


def hall_wet(W, p):
    return sum(1 for l in (p.guard, p.zone) for c in l.values() if W.get(c.x, c.y, c.z).liquid)


def dug(form="fall"):
    lua, env, W = world()
    r = step(lua, env, forms=[form])
    assert r.ok, r.error
    names = []
    for _ in range(40):
        r = step(lua, env)
        if r.stage == "building":
            break
        assert r.ok, r.error
        names.append(r.phase)
        assert "left to dig" in step(lua, env).error
        W.dig_work()                          # (fails when a tile can't be reached from the fort)
    assert r.stage == "building", names
    return lua, env, W, saved(W).plan


def built(form="fall"):
    lua, env, W, p = dug(form)
    placed = []
    for _ in range(40):
        r = step(lua, env)
        W.tick += 100
        if r.stage == "filling":
            break
        for b in W.buildings.values():
            b.built = True
        W.dwarves()
        placed.append(r.error)
    assert r.stage == "filling", placed
    a, b = gates(env, p)
    assert not a.closed and b.closed, "gate A open for gate B's builder, gate B shut"
    return lua, env, W, p


def running(form="fall"):
    lua, env, W, p = built(form)
    said = []
    for _ in range(60):
        r = step(lua, env)
        said.append(r.error or f"{r.stage} {r.opening or ''}{'plug' if r.plug_dug else ''}")
        W.settle()
        W.dwarves()
        W.water(250, p.src)
        W.tick += DAY // 2
        if r.stage == "done" and r.waiting and "no leak" in r.error:
            W.water(400, p.src)
            return lua, env, W, p, said
    raise AssertionError(said)


@test("build: every tile can be reached when it is ordered; the grate, gate A, then gate B; the river let in last; "
      "each gate proven to hold alone; the hall stays dry (all four forms)")
def _():
    for form in FORMS:
        lua, env, W, p, said = running(form)
        wk = saved(W)
        assert wk.gate_b_held and wk.gate_proven and any("plug" in x for x in said), said
        assert hall_wet(W, p) <= 12 and env.report().works.mist.flowing, form
        order = [d.text for d in W.designated.values() if d.mode == "build"]
        assert order[:1] == ["W"] and order.count("x") == 2 and order.count("Tl") == 2, order
        row = env.report().works.mist
        assert row.gate == "open" and row.gate2 == "open" and row.form == form and row.trial.spare_in, dict(row)


@test("build: rock found open or wet before a phase holds the work; no plug is dug with someone in the feed: let out")
def _():
    lua, env, W = world()
    step(lua, env, forms=["fall"])
    c = saved(W).plan.phases[1].cells[1]
    W.set(c.x, c.y, c.z, lua.table_from({"liquid": True, "depth": 3}))
    r = step(lua, env)
    assert r.stage == "held" and len(W.designated) == 0, r.error
    lua, env, W, p = built()
    W.citizens[1].x, W.citizens[1].y, W.citizens[1].z = key(p.between)
    r = step(lua, env)
    assert "let out" in r.error and W.get(*key(p.plug)).shape == "WALL"
    W.settle()
    assert not gates(env, p)[1].closed


def beat(env, S):
    return env.mist_beat(S)


@test("stop: the drain stopped in the running work: the watcher shuts both gates before the hall stands in water, with no dwarf at a lever")
def _():
    lua, env, W, p, _said = running()
    S = lua.table_from({})
    for _ in range(4):
        beat(env, S)
    assert not saved(W).shut, "a sound work is left alone"
    for i in range(60):
        W.water(25, p.src, True)              # the edge closed: nothing leaves
        W.tick += 25
        beat(env, S)
        W.settle()
        if saved(W).shut:
            break
    wk = saved(W)
    a, b = gates(env, p)
    assert wk.shut and a.closed and b.closed, (i, hall_wet(W, p))
    assert max((W.get(c.x, c.y, c.z).depth or 0) for c in p.zone.values()) <= 3
    assert "both floodgates shut" in W.log[len(W.log)]
    def held():
        return sum(W.get(*key(c)).depth or 0 for c in p.tiles.values() if key(c) != key(p.plug) and key(c) != key(p.grate))
    before = held()
    W.water(900, p.src)                       # the drain free again: what stood in the feed runs off, nothing comes after it
    assert held() < before - 200 and hall_wet(W, p) == 0, (before, held(), hall_wet(W, p))
    r = step(lua, env)
    assert r.waiting and "shut" in r.error, "it waits until it is asked for again"
    W.tick += 4 * DAY
    assert step(lua, env, reopen=True).reopened


@test("stop: shut twice in a row it stays shut (a gate on its way is not pulled again); one gate stuck, the other holds")
def _():
    lua, env, W, p, _said = running()
    a, b = gates(env, p)
    step(lua, env, shut=True, why="dwarves in deep water")
    step(lua, env, shut=True, why="again")                        # before the gates have moved
    W.settle()
    assert a.closed and b.closed
    for stuck in (0, 1):
        lua, env, W, p, _said = running()
        g = gates(env, p)
        step(lua, env, shut=True, why="x")
        W.settle()
        g[stuck].closed = False
        W.water(900, p.src)
        assert not W.get(*key(p.landing[1])).liquid, stuck


@test("benefit: who passes is counted a day at a time, through mist or not, the water on and off apart")
def _():
    lua, env, W, p, _said = running()
    z = p.zone[1]
    W.citizens[1].x, W.citizens[1].y, W.citizens[1].z = key(z)
    W.mist = lua.table_from({W.key(z.x, z.y, z.z): True})
    W.thoughts = 5
    S = lua.table_from({})
    for _ in range(2 * DAY // 50 + 3):
        beat(env, S)
        W.tick += 50
    m = env.report().works.mist.benefit
    assert m.on.days == 1 or m.on.days == 2, dict(m.on)
    assert m.on.passes == m.on.in_mist >= 1 and m.dwarves == 1 and m.thoughts == 5 and m.off.days == 0, dict(m.on)
    step(lua, env, shut=True, why="switched off")
    W.settle()
    for _ in range(DAY // 50 + 2):
        beat(env, S)
        W.tick += 50
    assert env.report().works.mist.benefit.off.days == 1


# --- the brain ------------------------------------------------------------------------------

import planner_mist as PM  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402
from planner_water import _waterworks_rule  # noqa: E402


def state(**ww):
    return {"date": {"year": 105, "tick": 1000}, "fort": {"name": "Testfort", "fort_run": "a"}, "dwarves": {"total": 80, "adults": 60},
            "settings": {}, "orders": [], "water": {"bodies": [{"kind": "river", "tiles": 90, "nearest": {"x": 1, "y": 1, "z": 9}}]},
            "waterworks": {"works": {}, "refused": {}, **ww}}


def plan(s, on=True, memory=None):
    props, notes = [], []
    _waterworks_rule(s, memory or Memory(), {**PLANNER_CONFIG, "mist_on": on}, props, notes)
    return props, notes


@test("brain: off by default; on, asked for with this fort's own forms, size and seed; not in a small fort or with no river")
def _():
    assert PLANNER_CONFIG["mist_on"] is False and not plan(state(), on=PLANNER_CONFIG["mist_on"])[0]
    p = plan(state())[0]
    assert [q.rule for q in p] == ["waterworks_mist"] and p[0].action["kind"] == "mist" and p[0].action["forms"], p
    assert p[0].action == plan(state())[0][0].action
    seeds = {plan({**state(), "fort": {"name": f"F{i}"}})[0][0].action["forms"][0] for i in range(12)}
    assert len(seeds) == 4, "forts differ"
    assert not plan({**state(), "dwarves": {"total": 20}})[0] and not plan({**state(), "water": {}})[0]


@test("brain: switched off while it runs, both gates are shut, once; on again, opened; a flood shuts it; the grate ordered; the benefit said")
def _():
    row = {"kind": "mist", "stage": "done", "gate": "open", "gate2": "open", "form": "fall", "fall": 4, "thoughts_before": 0,
           "benefit": {"on": {"days": 4, "passes": 88, "in_mist": 60}, "off": {"days": 2, "passes": 40, "in_mist": 0}, "thoughts": 21}}
    p = plan(state(works={"mist": row}), on=False)[0]
    assert len(p) == 1 and p[0].action["shut"] and p[0].action["why"] == PM.OFF
    assert not plan(state(works={"mist": {**row, "gate": "shut", "gate2": "shut", "shut": PM.OFF}}), on=False)[0]
    p = plan(state(works={"mist": {**row, "gate": "shut", "gate2": "shut", "shut": PM.OFF}}))[0]
    assert p[0].action.get("reopen") is True
    _p, notes = plan(state(works={"mist": row}))
    assert any("22 passes a day while running, 15 of them through mist" in n and "21 citizens glad of a waterfall" in n for n in notes), notes
    wet = {**state(works={"mist": row}), "hazards": {"wet": [{}] * int(PLANNER_CONFIG["flood_wet_dwarves"])}}
    assert any(q.rule == "waterworks_shut" and q.action["kind"] == "mist" for q in plan(wet)[0])
    b = {"kind": "mist", "stage": "building", "form": "fall", "fall": 4, "build_left": 5, "build_wait": ["GrateWall"], "grates_free": 0, "grates_reserved": 0}
    p = plan(state(works={"mist": b}))[0]
    assert [q.action.get("recipe") for q in p] == ["stone_grate"], p


if __name__ == "__main__":
    finish()
