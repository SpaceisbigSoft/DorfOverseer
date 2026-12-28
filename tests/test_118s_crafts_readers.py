"""(0.118s crafts) What two outside readers found in renewals, landmarks, the zoo, the gate dogs' pen and the glass draft.

    python tests/test_118s_crafts_readers.py
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()


def borrowed(name):
    """The made-up fort of an older test file, without its tests."""
    src = (ROOT / "tests" / f"{name}.py").read_text(encoding="utf-8").replace("\nfinish()", "\n")
    m = types.ModuleType(name)
    m.__file__ = str(ROOT / "tests" / f"{name}.py")
    for line in ("from harness import make_test, finish", "from harness import finish, make_test"):
        src = src.replace(line, "make_test = lambda *a, **k: (lambda words: (lambda f: f))")
    for line in ("from harness import test, finish", "from harness import finish, test", "from harness import finish, need_lua, test"):
        src = src.replace(line, "from harness import need_lua\ntest = lambda words: (lambda f: f)")
    exec(compile(src, name, "exec"), m.__dict__)
    return m


R, E, S, G, SO, D = (borrowed(n) for n in ("test_109_s15_renewal", "test_x_e1", "test_110_stores_lua", "test_117_deaths_glass",
                                        "test_society", "test_d0_sites"))
YEAR = 336


def year(w, n):
    R.lua.execute("local W, n = ...; W.env.df.global.cur_year = n", w, n)


@test("renewal: a first shop kept because it was in use may go two years later; one renewed never comes back, nor a hall that was stopped")
def _():
    w = R.world(R.SHOPS)
    R.days(w, 33)
    assert w.env.begin(R.lua.table_from({"kind": "workshop"})).ok
    R.lua.execute("local W = ...; W.b[1].contained_items = W.vec{{use_mode = 0, item = {id = 9, flags = {}}}}", w)
    past = R.days(w, 40, work=False)[-1]["past"][-1]
    assert past["ok"] is False and "in use" in past["became"], past
    R.lua.execute("local W = ...; W.b[1].contained_items = W.vec{}", w)
    year(w, 254)
    assert not (R.days(w, 40, work=False)[-1].get("can") or {}).get("workshop"), "not the next year"
    year(w, 255)
    assert (R.days(w, 40, work=False)[-1].get("can") or {}).get("workshop"), "two years on"
    st = w.site["ai-overseer/renewal"]
    st.past[1].ok = True
    assert not (R.days(w, 6, work=False)[-1].get("can") or {}).get("workshop"), "a thing done is done"


@test("renewal: a hurried seat's taking down goes first after two weeks, as a shop's does; not hurried: never")
def _():
    for push in (True, False):
        w = R.hall(R.SEATS)
        a = w.env.begin(R.lua.table_from({"kind": "furniture", "push": push, "wood_ok": True}))
        assert a.ok, dict(a)
        R.lua.execute("""local W = ...; W.first = 0; local real = W.env.reqscript
            W.env.reqscript = function(n) if n == 'ai-feat-donow' then return {want = function(k, jobs) W.first = W.first + #jobs end} end return real(n) end""", w)
        R.days(w, 13, work=False)
        assert w.first == 0, w.first
        R.days(w, 4, work=False)
        assert (w.first > 0) is push, (push, w.first)


def railed():
    E._reset()
    bp = E.FIX["good_atrium"]
    E.rock_site(7, 7, 2)
    r = E.B.build_landmark(E.lt(bp), "S1", E.meta(), E.lt(E.NOW), False)
    assert r.ok, dict(r)
    E.dig_all()
    E.furnish_levels(r)
    assert E.B.landmark_step(1, False).cut == 1
    E.dig_all()
    n = len(E.lua_list(E.W.placed))
    assert E.B.landmark_step(1, False).railed == 8
    rails = [(c.x, c.y, c.z) for c in E.lua_list(E.W.placed)[n:] if c.text == "CF"]
    for i, p in enumerate(rails):                          # two of the eight called off: bare floor, nothing planned
        E.W.set(*p, E.T({"building": False, "shape": "FLOOR" if i < 2 else "FORTIFICATION"}))
    for pid in E.lua_list(r.project_ids):
        assert E.B.finish_project(pid).ok
    return rails


@test("landmark: a rail called off beside the drop is asked again, and the landmark isn't built till it stands")
def _():
    rails = railed()
    assert (E.report().status, E.report().stage) == ("building", "open"), dict(E.report())
    s = E.B.landmark_step(1, False)
    assert s.ok and s.railed == 2, dict(s)
    for p in rails[:2]:
        E.W.set(*p, E.T({"building": False, "shape": "FORTIFICATION"}))
    assert E.report().status == "built", dict(E.report())


@test("landmark: rails that never come end after their tries")
def _():
    rails = railed()
    for _i in range(6):
        if E.report().status == "built":
            break
        E.B.landmark_step(1, False)
        for p in rails[:2]:
            E.W.set(*p, E.T({"building": False, "shape": "FLOOR"}))
    assert E.report().status == "built", dict(E.report())


@test("projects: a landmark's level given up stays on the list however many come after it (off it, it counted as dug)")
def _():
    E._reset()
    B = E.B
    data = B.load_projects()
    keep = data.list
    data.list = E.lt([dict(id=i, kind="landmark" if i == 1 else "dining", phase="cancelled", z=5, params={"landmark_id": 1},
                           area={"x1": 1, "y1": 1, "x2": 2, "y2": 2, "z": 5}, anchor={"x": 1, "y": 1}) for i in range(1, 31)])
    try:
        B.save_projects(data)
        ids = [p.id for p in E.lua_list(B.load_projects().list)]
        assert 1 in ids and 2 not in ids and len(ids) <= 22, ids
    finally:
        data.list = keep
        B.save_projects(data)


@test("a landmark's walls: a way in they wall off is seen though another way in still reaches the map's edge")
def _():
    if hasattr(D, "_reset"):
        D._reset()
    else:
        D.W.reset()
    B, W, T = D.B, D.W, D.T
    for x in range(40, 120):
        for y in range(40, 80):
            W.set(x, y, 80, T({"shape": "WALL"}))
    D.field(50, 58, 119, 62)                               # one way out for the first ...
    D.field(50, 70, 119, 72)                               # ... and one for the second
    keep = B.surface_anchors
    B.surface_anchors = D.LUA.eval("function() return {{x = 55, y = 60, z = 80}, {x = 55, y = 71, z = 80}} end")
    try:
        ok, why = B.paths_kept(D.lt([{"x": 90, "y": y} for y in range(58, 63)]), 80)
        assert ok is False and "map's edge" in why, (ok, why)
        assert B.paths_kept(D.lt([{"x": 90, "y": y} for y in range(58, 62)]), 80) is True
    finally:
        B.surface_anchors = keep


@test("a landmark above ground whose first tree nobody fells gives its building slot back after sixty days")
def _():
    D._reset()
    B, LUA = D.B, D.LUA
    D.field(40, 40, 100, 80)
    r = B.start_landmark(D.lt(D.tower()), D.surface_site(80, 50), D.meta(), D.lt(D.NOW), False, B.validate_landmark(D.lt(D.tower()), D.surface_site(80, 50), 2500)[2])
    assert r.ok, dict(r)
    assert B.landmarks_open_surface() == 1
    keep, now = B.now_tick, B.now_tick()
    B.now_tick = LUA.eval("function(t) return function() return t end end")(now + 61 * 1200)
    try:
        assert B.landmarks_open_surface() == 0
    finally:
        B.now_tick = keep


def zoo():
    lua, w = S.world()
    lua.globals().W = w
    lua.execute("""
      local e = W.env
      local units = {[1] = {id = 1, flags1 = {caged = true}}, [2] = {id = 2, dead = true, flags1 = {caged = true}},
                     [3] = {id = 3, flags1 = {caged = false}}}
      e.df.unit = {find = function(id) return units[id] end}
      e.dfhack.units.isDead = function(u) return u.dead == true end
      e.dfhack.units.isTame = function() return false end
      e.dfhack.units.getContainer = function() return {flags = {in_building = true}} end
      e.df.global.plotinfo.training.training_assignments = W.vec({})
      e.df.global.world.buildings.other.ANY_ZONE = {}
    """)
    return lua, w


@test("zoo: the dead, the gone and the freed give their place on show to the next beast")
def _():
    lua, w = zoo()
    w.site["ai-overseer/zoo-shown"] = lua.eval("{1, 2, 3, 4}")
    rep = w.mods["zoo"].FEATURE.sections.zoo_watch()
    assert (rep.asked, rep.shown) == (1, 1), dict(rep)


@test("the gate dogs' pen is no pasture: no grazer goes to it, no hen, and its grass is no room to spare")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, pen1, pen2, _placed, _a = lua.execute(SO.NEST_FAKE, SO.module_src("ai-society.lua"))
    pen2.name = env.GATE_DOGS_NAME
    d = env.nest_boxes(3, True)
    assert d.ok and d.zone_id == 60, dict(d)
    pen1.name = env.GATE_DOGS_NAME
    d = env.nest_boxes(3, True)
    assert d.ok is False and "no pasture" in d.error, dict(d)
    lua.eval("function(e) e.dfhack.units.isGrazer = function() return false end; e.reqscript = function() return {grass_at = function() return true end} end end")(env)
    assert env.pasture_report().needs.spare == 0, "the fake's pens are full of grass"


@test("glass: one who has only dabbled in glass, and mastered nothing, may get a glassmaker's mood (DFHack getMoodSkill)")
def _():
    lua, w = G.world()
    risk = lambda text: w.GD.risk(lua.eval("{flags1 = {}, mood = -1, status = {current_soul = {skills = {%s}}}}" % text))  # noqa: E731
    ids = {k: next(i for i, v in w.env.df.job_skill.items() if v == k) for k in ("GLASSMAKER", "MASONRY")}
    g, m = ("{id = %r, rating = %%d}" % ids[k] for k in ("GLASSMAKER", "MASONRY"))
    assert risk(g % 0) and risk(g % 0 + "," + m % 0)
    assert not risk(g % 0 + "," + m % 1) and not risk(m % 0) and not risk("")


finish()
