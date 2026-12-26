"""(0.118 halls, second round) Halls, courts and rooms read whole by Codex and Gemini: what of it held.

    python tests/test_118_halls_whole.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from features import f_court as F, f_showhalls as H  # noqa: E402
from test_110_world_court import mem, queen, went  # noqa: E402

DAY = 1200


# --- the garden court, the surface hall ---------------------------------------------------------

@test("the garden court: a wall gone after it was finished: no longer secured, its area not switched on, the wall put up again")
def _():
    need_lua()
    import test_garden_fort as G
    G.lua_reset()
    B, W, T = G.B, G.W, G.T
    name = lambda: T({"name": "Rose"})  # noqa: E731
    for _i in range(5):
        r = B.place_garden_court(False, name())
        if r.stage == "secure":
            break
    walls = [t for t in W.persist["ai-overseer/garden_court"].tiles.values() if t.t == "Cw"]
    for t in walls:
        W.set(t.x, t.y, 80, T({"shape": "WALL"}))
    B.court_door_state = G.LUA.eval("function() return 'built' end")
    r = B.place_garden_court(False, name())
    assert r.secured and B.garden_court_status().secured
    hole = walls[0]
    W.set(hole.x, hole.y, 80, T({"shape": "FLOOR", "material": "SOIL", "outside": True}))
    st = B.garden_court_status()
    assert not st.secured and st.breached and st.stage == "secure" and not st.done and st.secure_missing == 1, dict(st)
    r = B.garden_court_meeting(False, T({"on": True}))
    assert not r.ok and "is gone" in r.error, dict(r)
    n = len(W.placed)
    r = B.place_garden_court(False, name())
    assert r.ok and r.stage == "secure" and r.walls == 1, dict(r)
    assert (W.placed[n + 1].x, W.placed[n + 1].y) == (hole.x, hole.y)
    W.set(hole.x, hole.y, 80, T({"shape": "WALL"}))
    r = B.place_garden_court(False, name())
    assert r.ok and r.stage == "done" and r.zone_kept and B.garden_court_status().secured, dict(r)


@test("the surface hall: a wall whose mark is gone is placed again; a roof tile nobody builds holds it 60 days, not for good")
def _():
    need_lua()
    import test_halls as G
    G._reset()
    B, W, T = G.B, G.W, G.T
    G.LUA.execute("W_NOW = 1000000")
    keep, B.now_tick = B.now_tick, G.LUA.eval("function() return W_NOW end")
    step = lambda: B.place_hall("field_hall", False)  # noqa: E731
    try:
        G.field(40, 40, 80, 80)
        assert step().stage == "walls"
        cells = G.build_all(80, ("Cw", "d"), G.SHAPE.get)
        hole = next(c for c in cells if c.text == "Cw")
        W.set(hole.x, hole.y, 80, T({"shape": "FLOOR", "building": False}))
        door = next(c for c in cells if c.text == "d")
        W.set(door.x, door.y, 80, T({"shape": "FLOOR", "building": True}))
        r = step()
        assert r.stage == "walls" and r.again == 1, dict(r)
        W.set(hole.x, hole.y, 80, T({"shape": "WALL"}))
        assert step().stage == "floor"
        G.build_all(80, ("Cu",), G.SHAPE.get)
        assert step().stage == "roof"
        G.build_all(81, ("Cf", "Cd"), G.SHAPE.get)
        slab = next(c for c in G.placed("build", "Cf") if c.z == 81)
        W.set(slab.x, slab.y, 81, T({"shape": "EMPTY", "building": True}))
        assert step().waiting and not B.halls_status().wait_over
        G.LUA.execute("W_NOW = W_NOW + 61 * 1200")
        assert B.halls_status().wait_over and B.halls_status().stage_days == 61
        assert step().stage == "furnish"
    finally:
        B.now_tick = keep


@test("the brain: a hall past its wait is asked on; one standing still for 120 days holds the garden court up no more")
def _():
    import planner_construct as C
    hall = {"kind": "field_hall", "stage": "roof", "roof_planned": 1, "stage_days": 61}
    assert C.hall_open({"buildings": {"halls": hall}}) == "roof"
    assert C.hall_open({"buildings": {"halls": dict(hall, stage_days=120)}}) is None
    src = (ROOT / "brain" / "planner_construct.py").read_text(encoding="utf-8")
    assert 'if left > 0 and not (h.get("wait_over") or h.get("untimed")):' in src


# --- the visitors' tavern ------------------------------------------------------------------------

def tavern():
    need_lua()
    import test_110_taverns_public as G
    lua, w = G.world()
    lua.execute("local w = ... w.tick = 1000000 w.M.reqscript('ai-util').abs_tick = function() return w.tick end", w)
    return G, lua, w, lambda: G.act(lua, w, "public_tavern", G.ASK + "}")


@test("the visitors' tavern given up: forgotten at once, so another is dug, and no other tavern on that spot is taken for it")
def _():
    G, lua, w, dig = tavern()
    assert dig().ok
    w.projects[1].phase = "cancelled"
    w.M.report()
    w.projects[1] = None                                       # 20 closed ones later
    assert not len(w.M.levels()), "it was read as done"
    w.zone(300, 9, 50, 50, 62, 58, 160)
    w.loc(6, 1, lua.eval("{300}"))
    assert not len(w.M.public_ids()), "the citizens' own"
    assert dig().ok and w.starts == 2


@test("one off the builder's list with no tavern any more: forgotten after four weeks; its place not saved: said so, and kept at the next look")
def _():
    G, lua, w, dig = tavern()
    G.standing(lua, w)
    w.projects[1] = None
    w.M.report()
    assert len(w.M.levels()) == 1
    w.locs[2] = lua.eval("{id = 6, flags = {DOES_NOT_EXIST = true}}")
    w.M.report()
    w.tick += 27 * DAY
    w.M.report()
    assert len(w.M.levels()) == 1
    w.tick += 2 * DAY
    w.M.report()
    assert not len(w.M.levels())
    G, lua, w, dig = tavern()
    U = w.M.reqscript("ai-util")
    put, U.site_put = U.site_put, lua.eval("function() return false end")
    r = dig()
    assert r.ok and r.public is False and r.warning
    assert not dig().ok and w.starts == 1, "no second one dug for it"
    w.site["ai-overseer/taverns"] = None
    U.site_put = put
    w.M.report()
    assert len(w.M.levels()) == 1


# --- mansions --------------------------------------------------------------------------------------

@test("a larger home: the chair the game refused is asked for again, and only then is it furnished; a year of refusals: said short")
def _():
    need_lua()
    import test_110_halls_mansions as G
    for end in (False, True):
        lua, W, E = G.world()
        E.begin(lua.table())
        G.go(lua, W, E)
        lua.execute("""local E = ... local B = E.reqscript('ai-builder') local real = B.qf_try
            B.qf_try = function(m, c, z, x, y, d) if c[1].text == 'c' and not E.CHAIR then return false end return real(m, c, z, x, y, d) end""", E)
        r = G.go(lua, W, E)
        assert not r.ok and r.waiting and "chair" in r.error and E.section().now.stage == "door", dict(r)
        if end:
            W.tick += 170 * DAY
        else:
            E.CHAIR = True
        assert G.go(lua, W, E).ok
        assert W.kinds().Table == 1 and (W.kinds().Chair or 0) == (0 if end else 1)
        assert G.go(lua, W, E).done and bool(list(E.section().list.values())[0].short) is end


@test("a noble moved into the royal suite keeps the good old room behind his old bedroom until the court lets it go")
def _():
    need_lua()
    import test_110_halls_mansions as G
    lua, W, E = G.world()
    E.begin(lua.table())
    for _i in range(3):
        G.go(lua, W, E)
    b = next(z for z in W.zones.values() if z.kind == "DiningHall")
    W.zones[3].assigned_unit_id = -1
    for court, owner in ((True, 1), (False, -1)):
        E.GAME.courts = lua.eval("function() return %s end" % str(court).lower())
        E.GAME.free_zone = lua.eval("function(z) z.assigned_unit_id = -1 return true end")
        W.tick += 8 * DAY
        E.section()
        assert b.assigned_unit_id == owner, court


# --- the court --------------------------------------------------------------------------------------

@test("lua: a piece for one room's worth goes into that room or nowhere; an axe of steel in a wooden rack is no rack of steel")
def _():
    from test_111_court_suite import world
    lua, W, E, put = world()
    u = W.unit(1)
    first, second = W.room("Office", 1, 4, 1), W.room("Office", 11, 4, 1)
    W.item("CABINET", 100), W.item("CABINET", 90)
    r = put(unit_id=1, what="Cabinet", room="office", zone_id=second.id)
    assert r.ok and r.zone_id == second.id and first.id != second.id
    assert not put(unit_id=1, what="Cabinet", room="office", zone_id=999).ok
    u.demands = lua.eval("{{room = 'office', item = 'WEAPONRACK', material_token = 'INORGANIC:STEEL'}}")
    W.put(first, "Weaponrack", "PLANT:OAK")
    rack = list(first.contained_buildings.values())[-1]
    rack.contained_items[1].use_mode = 2
    rack.contained_items[2] = lua.eval("{use_mode = 0, item = {token = 'INORGANIC:STEEL'}}")
    assert not E.pieces().asks[1].met
    rack.contained_items[1].item.token = "INORGANIC:STEEL"
    assert E.pieces().asks[1].met


@test("a suite begun and cancelled is asked for again, twice at most; given, it never is")
def _():
    m, seen = mem(), 0
    act = {"type": "start_project", "kind": "suites", "royal": True}
    m.ext["court"]["suite_unit"] = 5
    for i in range(4):
        F.record(act, {"ok": True, "project_id": 90 + i}, m, F.abs_tick(queen(10 * i)))
        F.note(queen(10 * i + 1, court={"best": 0, "fine": 0, "suite_read": True}), m, PLANNER_CONFIG)
        assert "5" in m.ext["court"]["suite"], "three days for the report to show it"
        F.note(queen(10 * i + 5, court={"best": 0, "fine": 0, "suite_read": True, "suite": {"project_id": 90 + i, "phase": "dig"}}), m, PLANNER_CONFIG)
        assert "5" in m.ext["court"]["suite"]
        F.note(queen(10 * i + 6, court={"best": 0, "fine": 0, "suite_read": True}), m, PLANNER_CONFIG)
        seen += "5" not in m.ext["court"]["suite"]
    assert seen == 2, m.ext["court"]
    m = mem()
    m.ext["court"]["suite_unit"] = 5
    F.record(act, {"ok": True, "project_id": 90}, m, F.abs_tick(queen(0)))
    F.record({"type": "court_suite", "unit_id": 5}, {"ok": True}, m, F.abs_tick(queen(9)))
    F.note(queen(900, court={"best": 0, "fine": 0, "suite_read": True}), m, PLANNER_CONFIG)
    assert "5" in m.ext["court"]["suite"], "his; its project left the builder's list since"


@test("four fine statues refused by the room: no more gold for a fifth; no bar in the fort at all: the caravan is asked")
def _():
    m = mem()
    s = queen(best=250, fine=4, bars={"GOLD": 30})
    F.record(went(s, m)[0]["court_place"], {"ok": False, "rejected": True}, m, F.abs_tick(s))
    assert went(queen(2, best=250, fine=4, bars={"GOLD": 30}), m)[0] == {}
    for gear, n in (({"forges": 1}, 9), ({"forges": 1, "all_bars": []}, 9), ({}, 0), ({"forges": 1, "error": "x"}, 0)):
        m = mem()
        went(queen(military={"gear": gear}), m)
        assert (m.ext["court"].get("want") or 0) == n, gear


@test("no floor but the ways through: the noble's rooms rest for every kind, as with no floor at all")
def _():
    m = mem()
    a = {"type": "court_furnish", "unit_id": 5, "what": "Box"}
    F.record(a, {"ok": False, "error": "every free tile left is somebody's way through the rooms"}, m, 100 * DAY)
    assert F._full(m.ext["court"], 5, 101 * DAY, PLANNER_CONFIG)


# --- the halls -------------------------------------------------------------------------------------

@test("a hall done while its floor was full is taken up again when a statue may be tried; the next hall is marked at once")
def _():
    import test_110_halls_show as G
    rows = [G.hall(5, "tavern", 900, rough=0, smooth=120, engraved=120, statues=2)]
    m, s = G.mem(), G.state(1, rows)
    now = H.abs_tick(s)
    m.place_full = {"5": {"n": 1, "until": now + 10 * DAY, "at": now}}
    H.note(s, m, PLANNER_CONFIG)
    assert "zone" not in m.ext["showhalls"]
    m.ext["showhalls"].setdefault("done", {})["5"] = 900
    H.note(G.state(12, rows), m, PLANNER_CONFIG)
    assert m.ext["showhalls"]["zone"] == 5
    m, s = G.mem(), G.state(1, [G.hall(7, "tavern", 900, days=5)])
    s["show_halls"]["at"] = 3
    H.note(s, m, PLANNER_CONFIG)
    assert G.rules(s, m)["showhalls_work"]["zone_id"] == 7
    s["show_halls"]["at"] = 7
    assert "showhalls_work" not in G.rules(s, m), "in hand: read each day, so wait for the day's reading"


@test("a royal suite too big for the floors says nothing of a small one")
def _():
    from masterplan_floors import size_key
    a = {"type": "start_project", "kind": "suites"}
    assert len({size_key(dict(a, suites=1)), size_key(dict(a, suites=4)), size_key(dict(a, suites=4, royal=True))}) == 3


@test("a statue they like that fits nowhere in the room keeps the cabinet they like out no more")
def _():
    need_lua()
    import test_x_e4 as G
    lone = ["#####", "#B..#", "#####"]
    src = (ROOT / "lua" / "ai-homes-furnish.lua").read_text(encoding="utf-8")
    assert "#spots[k.blocking == true] > 0" in src and "spots[best.kind.blocking == true][1]" in src
    room = dict(G.ROOM, box={"x1": 1, "y1": 1, "x2": 3, "y2": 3})
    spec = {"units": [{"id": 1, "likes_mat": [0, 5]}], "zones": [room], "map": G.ROOM_MAP, "areas": G.AREA,
            "stock": [{"list": "STATUE", "mt": 0, "mi": 5}, {"list": "CABINET", "mt": 0, "mi": 5}]}
    env, _a, built, _b = G.game(spec)
    env.keeps_way = env["load"]("return function() return false end", "p", "t", env)()
    r = env.furnish_liked(1, False)
    b = G.py(built)
    assert r.placed == 1 and b[0]["type"] == "Cabinet", (G.py(r), b, lone)


if __name__ == "__main__":
    finish()
