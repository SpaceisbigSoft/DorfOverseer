"""(29 Nov, the forgotten-beast round: fixway) The verifier's finding 4 and the way/junction minors.

* F4: an old way at 'ready' moves to the drawbridge steps. Where no fort
  level reaches the column below its hatch (C, F), its builders and linker
  can't get to the tunnel: the gate is opened for them (`open_for` 'build', as
  the breach), shut once the way stands; the steps give up after
  BRIDGE_GIVEUP_TICKS or BRIDGE_MAX_FAILS failed placings (the way stands on
  its door: `bridge_given_up`, said), tried again later; the gate's jobs,
  the stranded opening and "job done" run in the bridge states too.
* The bridge pulls fail closed: a failing bridge_hold never pulls.
* The cavern-side walls never shut a dwarf out: a planned wall's job held
  while a citizen is below (and for its builder behind the level's last open
  tile), resumed after; a citizen walled out after all: the wall marked for
  removal (not with a great beast about, not when the cavern way is his way back).

    python tests/test_fb_fixway.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish, skip  # noqa: E402


def _quiet(name):
    """Another test file's helpers, its tests not registered here."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    real = harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


ST = _quiet("test_fb_stair")
py, T = ST.py, ST.T
DAY = 1200
SITE = "ai-overseer/cavern-way"


def bridge_world(joined=False):
    """B's scaled way (tests/test_fb_stair.py) with its drawbridge placed but not built; joined: a fort level
    dug onto the column below its hatch (B, D, E), else none (C, F)."""
    lua, w = ST.cw_world()
    plan, lever, hatch, door = w.way()
    if joined:
        w.set(11, 10, 15, "FLOOR")
    br = w.mk("Bridge", 9, 10, 5, T(lua, {"built": False}))
    return lua, w, lever, hatch, br


# --- F4: the gate opened for the drawbridge's builders ------------------------------------------------

@test("no fort level on the column (C, F): bridge_building opens the gate for the builders (open_for 'build', "
      "the watcher on); the drawbridge done, linked and raised: the gate shuts again; dry run pulls nothing")
def _():
    lua, w, lever, hatch, br = bridge_world()
    assert py(w.env.status(w.site[SITE]))["state"] == "bridge_building"
    r = py(w.env.build_step(T(lua, {}), True))
    assert r["stage"] == "open_for_bridge" and r.get("dry_run") is True and hatch.door_flags.closed is True, r
    assert py(w.pulls) == []
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["ok"] is True and r["stage"] == "open_for_bridge", r
    assert hatch.door_flags.closed is False and w.site[SITE].open_for == "build", py(w.pulls)
    # open already: just under way
    r = py(w.env.build_step(T(lua, {}), False))
    assert r.get("waiting") is True and r["ok"] is False, r
    # built, its lever, its link: the linker reaches it through the open gate
    br.built = True
    lv2 = w.mk("Trap", 12, 12, 20, T(lua, {"trap_type": "Lever"}))
    w.site[SITE].bridge_lever = T(lua, {"x": 12, "y": 12, "z": 20})
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["stage"] == "bridge_linking", r
    st = py(w.env.status(w.site[SITE]))
    assert st["state"] == "ready", st
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["stage"] == "finished", r
    assert hatch.door_flags.closed is True and br.gate_flags.raised is True, py(w.pulls)
    assert w.site[SITE].open_for is None


@test("a fort level on the column (B, D, E): no gate opened for the builders (they come down the column)")
def _():
    lua, w, lever, hatch, br = bridge_world(joined=True)
    r = py(w.env.build_step(T(lua, {}), False))
    assert r.get("waiting") is True and hatch.door_flags.closed is True and py(w.pulls) == [], r


@test("the gate stays shut for the builders while the caverns are sealed or a danger is near the cavern side")
def _():
    lua, w, lever, hatch, br = bridge_world()
    w.env.dangers_near = lambda p, r, t=None: T(lua, [{"name": "Crawledace", "d": 9, "id": 5}])
    r = py(w.env.build_step(T(lua, {}), False))
    assert r.get("waiting") is True and "Crawledace" in r["error"] and hatch.door_flags.closed is True, r
    lua, w, lever, hatch, br = bridge_world()
    real = w.env.reqscript
    w.env.reqscript = lambda n: lua.table_from({"load_state": lambda: lua.table_from({"sealed": T(lua, {"x": 1})})}) \
        if n == "ai-threats" else real(n)
    r = py(w.env.build_step(T(lua, {}), False))
    assert r.get("waiting") is True and "sealed" in r["error"] and hatch.door_flags.closed is True, r


@test("the drawbridge given up after 15 days of its steps, or 3 failed placings: the way is ready on its door "
      "('door only', bridge_given_up said); tried again after 84 days; a bridge finished meanwhile counts")
def _():
    lua, w, lever, hatch, br = bridge_world()
    d = w.site[SITE]
    assert w.env.bridge_progress(d, "bridge_building", 1000) == "started"
    assert w.env.bridge_progress(d, "bridge_building", 1000 + 14 * DAY) is None
    assert w.env.bridge_progress(d, "bridge_building", 1000 + 15 * DAY) == "gave_up"
    gu = py(d.bridge_given_up)
    assert "15 days" in gu["why"] and "bridge building" in gu["why"], gu
    st = py(w.env.status(d))
    assert st["state"] == "ready" and st.get("bridge_linked") is None, st
    rep = py(w.env.report(T(lua, {"list": []})))
    assert rep["guard"] == "door only" and rep["bridge_given_up"]["why"] == gu["why"], rep
    assert w.env.bridge_progress(d, "ready", 1000 + 50 * DAY) is None
    assert w.env.bridge_progress(d, "ready", 1000 + 99 * DAY) == "retry"
    assert d.bridge_given_up is None
    # finished meanwhile: the bridge counts again
    d.bridge_given_up = T(lua, {"tick": 1000, "why": "x"})
    br.built = True
    assert py(w.env.status(d))["state"] == "ready"           # (0.111) built but not linked: it counts once it is
    # failed placings
    lua, w = ST.cw_world()
    w.way()
    d = w.site[SITE]
    B = w.env.reqscript("ai-builder")
    B.quickfort_apply = lambda mode, cells, z, x, y: lua.table_from({})
    for _ in range(3):
        r = py(w.env.build_step(T(lua, {}), False))
        assert r["ok"] is False and "would not place" in r["error"], r
    assert d.bridge_try.fails == 3
    r = py(w.env.build_step(T(lua, {}), False))
    assert py(d.bridge_given_up) and "failed 3 times" in d.bridge_given_up.why, py(d.bridge_given_up)
    assert py(w.env.status(d))["state"] == "ready"


@test("set_gate opens for a job during the drawbridge's steps (the hatch and door work meanwhile)")
def _():
    lua, w, lever, hatch, br = bridge_world(joined=True)
    r = py(w.env.set_gate(True, "stranded", False))
    assert r["ok"] is True and hatch.door_flags.closed is False, r


# --- fail closed -------------------------------------------------------------------------------------

@test("a failing bridge_hold never pulls: set_gate's shut and shut_bridge wait instead")
def _():
    lua, w = ST.cw_world()
    lever, hatch, br, lv2 = ST.ready_with_bridge(lua, w)
    br.gate_flags.raised = False
    hatch.door_flags.closed = False

    def boom(b, close):
        raise RuntimeError("no units list")
    w.G.bridge_hold = boom
    n = len(py(w.pulls))
    r = py(w.env.shut_bridge(False, "all caverns"))
    assert r["raised"] == 0 and r["failed"] == 1 and br.gate_flags.raised is False, r
    r = py(w.env.set_gate(False, "done", False))
    assert r.get("waiting") is True and br.gate_flags.raised is False, r
    assert lv2.id not in py(w.pulls)[n:], py(w.pulls)


# --- the brain: the bridge states -----------------------------------------------------------------------

CWT = _quiet("test_item3_cavern_way")
CW = CWT.CW


def kinds(props):
    return [(p.rule, p.action.get("step")) for p in props]


@test("brain: bridge_building with the gate shut and no fort level on the column: the build step asked for "
      "(the gate opened for its builders); a fort level on it: not asked")
def _():
    props, notes = CWT.run(CWT.state(CWT.way(state="bridge_building")))
    assert ("cavern_way_build", "build") in kinds(props) and "builders" in props[0].reason, (kinds(props), notes)
    props, notes = CWT.run(CWT.state(CWT.way(state="bridge_building", joined=[{"x": 1, "y": 1, "z": 110}])))
    assert ("cavern_way_build", "build") not in kinds(props), kinds(props)


@test("brain: a danger near its door: the builders' gate is not asked for (said)")
def _():
    w = CWT.way(state="bridge_linking", dangers=[{"id": 3, "name": "Crawledace", "d": 6}])
    props, notes = CWT.run(CWT.state(w))
    assert not [p for p in props if p.action.get("step") == "build"], kinds(props)


@test("brain: the gate open for the builders during the drawbridge's steps is kept open (not shut as 'job done'); "
      "a danger at its door shuts it")
def _():
    w = CWT.way(state="bridge_building", gate="open", open_for="build")
    props, notes = CWT.run(CWT.state(w))
    assert not [p for p in props if p.action.get("step") == "shut"], (kinds(props), notes)
    assert any("drawbridge's builders" in n for n in notes), notes
    w = CWT.way(state="bridge_building", gate="open", open_for="build",
                dangers=[{"id": 3, "name": "Crawledace", "d": 4}])
    props, notes = CWT.run(CWT.state(w))
    assert ("cavern_way_shut", "shut") in kinds(props), (kinds(props), notes)


@test("brain: during the drawbridge's steps a citizen beyond the gate gets it opened (stranded), as when ready")
def _():
    w = CWT.way(state="bridge_lever_building", beyond=1, beyond_first="Urist")
    props, notes = CWT.run(CWT.state(w))
    assert ("cavern_way_open", "open") in kinds(props), (kinds(props), notes)


@test("brain: the drawbridge given up: said (guarded by its door only), the gate's jobs as when ready")
def _():
    w = CWT.way(state="ready", guard="door only", bridge_given_up={"tick": 1, "why": "its steps took over 15 days"})
    props, notes = CWT.run(CWT.state(w))
    assert any("given up" in n and "15 days" in n for n in notes), notes


# --- the junction walls never shut a dwarf out -------------------------------------------------------------

J = _quiet("test_r140_g5")


def jworld():
    lua, w = J.world()
    row = J.through(w)
    js, _ = J.find(lua, w, row, J.CITS_T)
    st = w.env.JSTATE["Cavern2"]
    return lua, w, row, st


class Env:
    def __init__(self, lua, cits=(), jobs=None, groups=None, beast=False, way_back=False, remove_ok=True):
        self.lua, self.cits, self.jobs = lua, list(cits), jobs or {}
        self.groups, self.beast, self.wb, self.remove_ok, self.removed = groups or {}, beast, way_back, remove_ok, []

    def table(self):
        lua = self.lua
        env = self

        def job(x, y, z):
            j = env.jobs.get((x, y, z))
            if not j:
                return None

            def setv(v):
                j["suspended"] = bool(v)
            return T(lua, {"suspended": j["suspended"], "worker": j.get("worker"), "set": setv})

        def remove(x, y, z):
            env.removed.append((x, y, z))
            return env.remove_ok
        return lua.table_from({
            "citizens": lambda: T(lua, env.cits),
            "job": job,
            "group": lambda x, y, z: env.groups.get((x, y, z), 1),
            "remove": remove,
            "loose_beast": lambda: env.beast,
            "way_back": lambda g: env.wb,
        })


def walls(st):
    out = []
    for j in py(st.found) or []:
        if j.get("through"):
            out += [g for g in j.get("gates") or [] if g["build"] == "wall"]
    return out


@test("a planned wall's job is held while a citizen is on the cavern floor (not its own builder), resumed once "
      "nobody is below; the report says why")
def _():
    lua, w, row, st = jworld()
    ws = walls(st)
    assert ws, py(st.found)
    g = ws[0]
    w.builds[w.k(g["x"], g["y"], g["z"])] = "Construction"
    js, _ = J.find(lua, w, row, J.CITS_T, now=1100)
    jobs = {(g["x"], g["y"], g["z"]): {"suspended": False, "worker": {"x": 50, "y": 50, "z": 115}}}
    e = Env(lua, cits=[{"id": 1, "name": "Urist", "x": 51, "y": 50, "z": 115}], jobs=jobs)
    r = py(w.env.hold_walls(st, 1100, w.read, e.table()))
    assert r["held"] == 1 and jobs[(g["x"], g["y"], g["z"])]["suspended"] is True, r
    assert "Urist" in py(st.held)[w.k(g["x"], g["y"], g["z"])]
    # nobody below: resumed
    e.cits = []
    r = py(w.env.hold_walls(st, 1200, w.read, e.table()))
    assert r["resumed"] == 1 and jobs[(g["x"], g["y"], g["z"])]["suspended"] is False, r
    assert not py(st.held)


@test("the level's last open wall: held while its builder works it from the cavern side (BUILDER_HOLDS_MAX "
      "times), not when he stands on the stair")
def _():
    lua, w, row, st = jworld()
    ws = walls(st)
    for g in ws[1:]:               # every wall but one built: this one is the level's last
        w.set(g["x"], g["y"], g["z"], "WALL", False, 0)
    g = ws[0]
    w.builds[w.k(g["x"], g["y"], g["z"])] = "Construction"
    J.find(lua, w, row, J.CITS_T, now=1100)
    key = (g["x"], g["y"], g["z"])
    cave_tile = (2 * g["x"] - 50, 2 * g["y"] - 50, 115)      # the cavern floor beyond the wall
    w.set(*cave_tile, "FLOOR", True, 1)
    jobs = {key: {"suspended": False, "worker": {"x": cave_tile[0], "y": cave_tile[1], "z": 115}}}
    e = Env(lua, cits=[{"id": 2, "name": "Builder", "x": cave_tile[0], "y": cave_tile[1], "z": 115}], jobs=jobs)
    r = py(w.env.hold_walls(st, 1100, w.read, e.table()))
    assert r["held"] == 1 and "cavern side" in py(st.held)[w.k(*key)], (r, py(st.held))
    # he moves to the stair: no longer held
    e.cits = [{"id": 2, "name": "Builder", "x": 50, "y": 50, "z": 115}]
    jobs[key]["worker"] = {"x": 50, "y": 50, "z": 115}
    r = py(w.env.hold_walls(st, 1200, w.read, e.table()))
    assert r["resumed"] == 1 and jobs[key]["suspended"] is False, r


@test("a citizen walled out after all (his walk group cut off, beside one of our walls): that wall marked for "
      "removal and booked refused a day; not with a great beast loose, not when the cavern way is his way back")
def _():
    lua, w, row, st = jworld()
    ws = walls(st)
    for g in ws:
        w.set(g["x"], g["y"], g["z"], "WALL", False, 0)
    J.find(lua, w, row, J.CITS_T, now=1100)
    g = walls(st)[0]
    assert g["done"] is True, g
    # a cave tile beyond the wall in the citizen's group 7 (the fort's column is group 1)
    out = (g["x"] + (g["x"] - 50), g["y"] + (g["y"] - 50), g["z"])
    w.set(*out, "FLOOR", True, 7)
    cit = [{"id": 3, "name": "Kogan", "x": out[0], "y": out[1], "z": out[2]}]
    groups = {out: 7}
    e = Env(lua, cits=cit, groups=groups, beast=True)
    r = py(w.env.hold_walls(st, 1100, w.read, e.table()))
    assert e.removed == [] and "great beast" in r["walled_out"]["why"], r
    e = Env(lua, cits=cit, groups=groups, way_back=True)
    r = py(w.env.hold_walls(st, 1100, w.read, e.table()))
    assert e.removed == [] and r.get("walled_out") is None, r
    e = Env(lua, cits=cit, groups=groups)
    r = py(w.env.hold_walls(st, 1100, w.read, e.table()))
    assert len(e.removed) == 1 and "marked for removal" in r["walled_out"]["why"], r
    rx, ry, rz = e.removed[0]
    assert py(st.refused)[w.k(rx, ry, rz)] == 1100
    # not again within REMOVE_WAIT_TICKS
    r = py(w.env.hold_walls(st, 1200, w.read, e.table()))
    assert len(e.removed) == 1, e.removed
    # the report row carries it; the brain says it
    e2 = Env(lua, cits=cit, groups=groups, beast=True)
    opts = {"read": w.read, "bldg": w.bldg, "budget": T(lua, {"reads": 10 ** 7, "ms": 10 ** 6}), "hold": e2.table()}
    js, _ = w.env.find(T(lua, row), T(lua, {1: True}), T(lua, J.CITS_T), "map1", 1800, lua.table_from(opts))
    js = py(js)
    import planner_cavern_junctions as PCJ
    s = {"deep": {"caverns": [{"name": "Cavern2", "open": True, "junctions": js}]}, "map": {}}
    notes = []
    PCJ.wall_notes(s, notes)
    assert any("walled out" in n for n in notes), (notes, js)


@test("find(): hold_walls never breaks the pass (opts.hold false skips it; an error is kept as hold_error)")
def _():
    lua, w = J.world()
    row = J.through(w)
    opts = {"read": w.read, "bldg": w.bldg, "budget": T(lua, {"reads": 10 ** 7, "ms": 10 ** 6}),
            "hold": T(lua, {"citizens": lambda: (_ for _ in ()).throw(RuntimeError("x"))})}
    js, ops = w.env.find(T(lua, row), T(lua, {1: True}), T(lua, J.CITS_T), "map1", 1000, lua.table_from(opts))
    assert py(js), py(js)


if __name__ == "__main__":
    finish()
