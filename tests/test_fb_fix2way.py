"""(29 Nov, the forgotten-beast round: fix2way) The 0.105.141 re-verification's
new important #2 and minors #3-#7.

* #2: the cavern way's gate opened for its drawbridge's builders only when no
  gate rule would shut it again: the brain asks for it only when
  `way_danger`'s reason is empty (a great beast in the caverns, enemies that
  can reach the dwarves, the door locked, a lure), and the bridge refuses it
  while an uncaged great beast stands on a cavern tile or a lure holds the
  way's door (lua/ai-way-guard.lua). Shoreperplex in Cavern1: never opened,
  over many cycles.
* #3: a wait left by a seal plan gone or stale runs from now (the planner's
  seal call; the report's recall pass clears it too).
* #4: hold_walls holds or lets go jobs and removes walls only for the brain's
  cycle with the AI not halted (env.acting).
* #5: a wall removed once for a walled-out dwarf is never built again (a
  build, remove, rebuild loop): booked for good, said; no removal with any
  hostile near the wall.
* #6: a record of bridges left raised at an opening is no seal: the recall waits.
* #7: the builders' opening lasts at most OPEN_MAX_TICKS, then the gate shuts
  for REOPEN_AFTER_TICKS before the next.

    python tests/test_fb_fix2way.py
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
from planner_core import Memory  # noqa: E402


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


CWT = _quiet("test_item3_cavern_way")
FX = _quiet("test_fb_fixway")
ST = FX.ST
py, T = ST.py, ST.T
SITE = "ai-overseer/cavern-way"
SHORE = {"name": "Shoreperplex", "layer": "Cavern1"}


def kinds(props):
    return [(p.rule, p.action.get("step")) for p in props]


# --- #2 the brain ---------------------------------------------------------------------------------------

@test("#2 brain: Shoreperplex loose in Cavern1 (caverns not sealed): the builders' gate is never asked for, "
      "over many cycles with the gate open or shut (no open/shut flapping); the reason is said")
def _():
    mem = Memory()
    for i in range(8):
        gate, of = ("closed", None) if i % 2 == 0 else ("open", "build")
        w = CWT.way(state="bridge_building", gate=gate, open_for=of)
        s = CWT.state(w, deep={"dangers": [dict(SHORE)]})
        props, notes = CWT.run(s, mem)
        assert ("cavern_way_build", "build") not in kinds(props), (i, kinds(props), notes)
        if gate == "closed":
            assert any("Shoreperplex" in n and "drawbridge waits" in n for n in notes), notes
    # the beast gone: asked for
    props, notes = CWT.run(CWT.state(CWT.way(state="bridge_building")), mem)
    assert ("cavern_way_build", "build") in kinds(props), (kinds(props), notes)


@test("#2 brain: enemies that can reach the dwarves, or a locked door: no builders' gate")
def _():
    s = CWT.state(CWT.way(state="bridge_linking"), others_on_map={"threats_that_can_reach_dwarves": 2})
    props, notes = CWT.run(s)
    assert ("cavern_way_build", "build") not in kinds(props), kinds(props)
    assert any("reach the dwarves" in n for n in notes), notes
    props, notes = CWT.run(CWT.state(CWT.way(state="bridge_building", door_locked=True)))
    assert ("cavern_way_build", "build") not in kinds(props), kinds(props)


# --- #2 and #7 the bridge (lua/ai-way-guard.lua through ai-cavern-way) --------------------------------------

def lure_stub(lua, beasts=(), held=None):
    return lua.table_from({"great_beasts": lambda: T(lua, list(beasts)),
                           "held_open": lambda: T(lua, held or {})})


@test("#2 lua: an uncaged great beast on a cavern tile: the builders' gate stays shut (said); a caged one: "
      "it opens")
def _():
    lua, w, lever, hatch, br = FX.bridge_world()
    w.lure = lure_stub(lua, [{"id": 7, "name": "Shoreperplex", "cavern": True}])
    r = py(w.env.build_step(T(lua, {}), False))
    assert r.get("waiting") is True and "Shoreperplex" in r["error"], r
    assert hatch.door_flags.closed is True and py(w.pulls) == []
    w.lure = lure_stub(lua, [{"id": 7, "name": "Shoreperplex", "cavern": True, "caged": True}])
    w.guard = None
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["ok"] is True and r["stage"] == "open_for_bridge", r


@test("#2 lua: a lure holding the way's door open: the builders' gate stays shut")
def _():
    lua, w, lever, hatch, br = FX.bridge_world()
    door_id = w.site[SITE].door_id
    w.lure = lure_stub(lua, [], {door_id: True})
    r = py(w.env.build_step(T(lua, {}), False))
    assert r.get("waiting") is True and "lure" in r["error"] and hatch.door_flags.closed is True, r


@test("#2 lua: the guard unloadable: the gate stays shut (fails closed)")
def _():
    lua, w, lever, hatch, br = FX.bridge_world()
    w.guard = lua.table_from({})          # a module without its functions
    r = py(w.env.build_step(T(lua, {}), False))
    assert r.get("waiting") is True and hatch.door_flags.closed is True, r


@test("#7 lua: the builders' opening at most OPEN_MAX_TICKS: then the report shuts the gate (said), the next "
      "opening waits REOPEN_AFTER_TICKS; a dry run pulls nothing")
def _():
    lua, w, lever, hatch, br = FX.bridge_world()
    w.now = 1000
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["stage"] == "open_for_bridge" and hatch.door_flags.closed is False, r
    g = w.env.reqscript("ai-way-guard")
    w.now = 1000 + g.OPEN_MAX_TICKS - 1
    w.env.report(T(lua, {"list": []}))
    assert hatch.door_flags.closed is False, "not yet"
    w.now = 1000 + g.OPEN_MAX_TICKS
    w.env.report(T(lua, {"list": []}))
    d = w.site[SITE]
    assert hatch.door_flags.closed is True and d.open_for is None and d.build_paused == w.now, py(w.pulls)
    assert d.shut_why == "build opening capped"
    paused = w.now
    w.now = paused + 10
    r = py(w.env.build_step(T(lua, {}), True))
    assert r.get("waiting") is True and "more tick" in r["error"], r
    w.now = paused + g.REOPEN_AFTER_TICKS
    n = len(py(w.pulls))
    r = py(w.env.build_step(T(lua, {}), True))
    assert r.get("dry_run") is True and len(py(w.pulls)) == n, r
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["stage"] == "open_for_bridge" and w.site[SITE].build_paused is None, r


@test("#7 lua (pure): over() and paused_wait()")
def _():
    lua, w, lever, hatch, br = FX.bridge_world()
    g = w.env.reqscript("ai-way-guard")
    d = T(lua, {"open_for": "build", "opened_tick": 100})
    assert not g.over(d, 100 + g.OPEN_MAX_TICKS - 1) and g.over(d, 100 + g.OPEN_MAX_TICKS)
    assert not g.over(T(lua, {"open_for": "silk", "opened_tick": 0}), 10 ** 6)
    assert g.paused_wait(T(lua, {"build_paused": 50}), 60) and g.paused_wait(T(lua, {}), 60) is None
    assert g.paused_wait(T(lua, {"build_paused": 50}), 50 + g.REOPEN_AFTER_TICKS) is None


# --- #3 and #6 the seal -------------------------------------------------------------------------------------

FR = _quiet("test_fb_fixrecall")
g2, fw = FR.g2, FR.fw


@test("#3 lua: a wait left by a plan gone (the AI halted, a reload): the planner's next seal call waits afresh "
      "for the dwarves below, not locked at once")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    tiles, opts = FR._recalling(L, E)            # the wait from tick 100
    d = E.load_state()
    d.seal_plan = None                            # gone (stand down, the brain away, a reload)
    E.PART_LOCALS.save_state(d)
    E.df["global"].cur_year_tick = 420            # the old wait would be over (300 ticks)
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.waiting and r.recalling and r.wait_left == 300, dict(r)   # the full wait, afresh


@test("#3 lua: a stale plan (not renewed 3+ days): its wait runs from now too")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    tiles, opts = FR._recalling(L, E)
    d = E.load_state()
    d.seal_plan.tick = 100 - E.SEAL_PLAN_STALE - 10
    E.PART_LOCALS.save_state(d)
    E.df["global"].cur_year_tick = 420
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.waiting and r.wait_left == 300, dict(r)


@test("#3 lua: the report's recall pass clears a wait whose plan is gone, the recall on or off")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    FR._recalling(L, E)
    d = E.load_state()
    d.seal_plan = None
    E.PART_LOCALS.save_state(d)
    R.release(False, "stand down")                # the recall off already (stand down)
    out = E.recall_report(E.load_state())
    assert not out.on and E.load_state().seal_wait is None, dict(out)


@test("#6 lua: a record of bridges left raised at an opening is no seal: a new beast's recall waits for "
      "the dwarf below (no shut_out at once)")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    tiles, opts = FR._seal_args(L)
    fw.citizens(L, E, [g2.DWARF2, dict(g2.FB, x=60, y=60, z=4), g2.HOME])
    d = E.load_state()
    d.sealed["all caverns"] = T(L, {"ids": {}, "raised": {"9": 9}, "tick": 1, "opening": True})
    E.PART_LOCALS.save_state(d)
    E.df["global"].cur_year_tick = 100
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.waiting and r.recalling, dict(r)


# --- #4 and #5 the junction walls ---------------------------------------------------------------------------

def walled_out(lua, w, st):
    ws = FX.walls(st)
    for g in ws:
        w.set(g["x"], g["y"], g["z"], "WALL", False, 0)
    return ws


@test("#4: hold_walls not acting (the AI halted or the brain away): no job held or let go, no wall removed; "
      "the reasons still kept")
def _():
    lua, w, row, st = FX.jworld()
    g = FX.walls(st)[0]
    w.builds[w.k(g["x"], g["y"], g["z"])] = "Construction"
    FX.J.find(lua, w, row, FX.J.CITS_T, now=1100)
    jobs = {(g["x"], g["y"], g["z"]): {"suspended": False, "worker": {"x": 50, "y": 50, "z": 115}}}
    e = FX.Env(lua, cits=[{"id": 1, "name": "Urist", "x": 51, "y": 50, "z": 115}], jobs=jobs)
    env = e.table()
    env.acting = lambda: False
    r = py(w.env.hold_walls(st, 1100, w.read, env))
    assert r["held"] == 0 and jobs[(g["x"], g["y"], g["z"])]["suspended"] is False, r
    assert "Urist" in py(st.held)[w.k(g["x"], g["y"], g["z"])]
    env.acting = lambda: True
    r = py(w.env.hold_walls(st, 1200, w.read, env))
    assert r["held"] == 1 and jobs[(g["x"], g["y"], g["z"])]["suspended"] is True, r


@test("(third pass) a wall job left suspended by a hold from before a reload (st.held empty): resumed once "
      "nothing holds it; still held while someone is below")
def _():
    lua, w, row, st = FX.jworld()
    g = FX.walls(st)[0]
    w.builds[w.k(g["x"], g["y"], g["z"])] = "Construction"
    FX.J.find(lua, w, row, FX.J.CITS_T, now=1100)
    key = (g["x"], g["y"], g["z"])
    jobs = {key: {"suspended": True, "worker": None}}      # DF kept the flag; our memory of the hold is gone
    e = FX.Env(lua, cits=[{"id": 1, "name": "Urist", "x": 51, "y": 50, "z": 115}], jobs=jobs)
    r = py(w.env.hold_walls(st, 1100, w.read, e.table()))
    assert jobs[key]["suspended"] is True and r["resumed"] == 0, r      # Urist below: it stays held
    e = FX.Env(lua, cits=[], jobs=jobs)
    r = py(w.env.hold_walls(st, 1200, w.read, e.table()))
    assert jobs[key]["suspended"] is False and r["resumed"] == 1, r     # nobody below: let go


@test("#5: a wall removed once is not built again for 28 days (0.106 caverns: it was for good, an open way for good; build_gate refuses it, the report says it refused); a "
      "second walled-out dwarf beside it: not removed again; with a hostile near: the wall stays")
def _():
    lua, w, row, st = FX.jworld()
    walled_out(lua, w, st)
    FX.J.find(lua, w, row, FX.J.CITS_T, now=1100)
    g = FX.walls(st)[0]
    out = (g["x"] + (g["x"] - 50), g["y"] + (g["y"] - 50), g["z"])
    w.set(*out, "FLOOR", True, 7)
    cit = [{"id": 3, "name": "Kogan", "x": out[0], "y": out[1], "z": out[2]}]
    # a hostile near: it stays
    e = FX.Env(lua, cits=cit, groups={out: 7})
    env = e.table()
    env.hostile_near = lambda x, y, z: True
    r = py(w.env.hold_walls(st, 1100, w.read, env))
    assert e.removed == [] and "hostile" in r["walled_out"]["why"], r
    # removed once
    e = FX.Env(lua, cits=cit, groups={out: 7})
    r = py(w.env.hold_walls(st, 1100, w.read, e.table()))
    assert len(e.removed) == 1 and "not built again" in r["walled_out"]["why"], r
    rx, ry, rz = e.removed[0]
    assert w.env.REMOVED[w.k(rx, ry, rz)] == 1100
    # built again by hand (the wall stands), a dwarf walled out again a day later: not removed again
    w.set(rx, ry, rz, "WALL", False, 0)
    e = FX.Env(lua, cits=cit, groups={out: 7})
    r = py(w.env.hold_walls(st, 1100 + 2400, w.read, e.table()))
    assert e.removed == [] and "removed lately" in r["walled_out"]["why"], r
    # the brain's build of it: refused for 28 days, then taken
    w.set(rx, ry, rz, "FLOOR", False, 1)
    res = py(w.env.build_gate(T(lua, {"x": rx, "y": ry, "z": rz, "build": "wall"}), None, 3500))
    assert res["ok"] is False and res.get("removed") is True, res
    res = py(w.env.build_gate(T(lua, {"x": rx, "y": ry, "z": rz, "build": "wall"}), None, 1100 + 28 * 1200))
    assert res.get("removed") is None, res
    # (0.106 caverns) switched off: for good, as before
    real = w.env.reqscript
    w.env.reqscript = lua.eval("function() return {switch = function() return false end} end")
    res = py(w.env.build_gate(T(lua, {"x": rx, "y": ry, "z": rz, "build": "wall"}), None, 1100 + 90 * 1200))
    assert res.get("removed") is True, res
    w.env.reqscript = real


if __name__ == "__main__":
    finish()
