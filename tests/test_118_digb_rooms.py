"""(0.118 digb) Rooms and rescues read whole: a pocket over a fort level, slabs out of reach, soil floors the game skipped,
a flooded hall, the quern of a level that waits for a door too, the dead behind a long dig list.

    python tests/test_118_digb_rooms.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, skip, test  # noqa: E402


def lua_only():
    if not have_lua():
        skip("needs the lupa package (pip install lupa)")


@test("a pocket over a fort level: a down stair and an up stair, both in rock, beside the fort's floor; never cut in a floor")
def _():
    lua_only()
    import test_r32_wayin as T
    T.W.reset()
    if hasattr(T, "_reset"):
        T._reset()
    t = T.LUA.table_from
    # a pocket at z22: the fort's level lies under it, at z21, one tile past the rock beside the pocket
    for x in range(34, 37):
        for y in range(21, 24):
            T.W.set(x, y, 22, t({"shape": "FLOOR", "group": 5}))
    T.W.set(32, 21, 21, t({"shape": "FLOOR", "group": 1}))
    T.W.scan_inside()
    r = T.way_in(35, 22, 22)
    assert r.ok and r.pocket, dict(r)
    assert T.designated() == [(33, 21, 21, "u1"), (33, 21, 22, "j1")], T.designated()


@test("five slabs nobody can carry to a tomb do not hold back the sixth")
def _():
    lua_only()
    import test_r1_g8 as T
    lua, env, w = T.rooms_world()
    w.spots[1] = T.T(lua, {"x": 105, "y": 152})
    for k in range(5):
        w.slab(11 + k, 700 + k, 100 + k, 150, 160)
    w.slab(20, 800, 110, 150, 167)
    lua.globals().far = 160
    lua.execute("""local e = ...
      e.dfhack.maps.canWalkBetween = function(a, b) return a.z ~= far end""", env)
    r = T.py(env.place_slabs(5, False))
    assert r["ok"] and [p["hf"] for p in r["placed"]] == [800], r


@test("soil floors: only what the game took is written down; the rest is asked for again")
def _():
    lua_only()
    import test_construct_gates as T
    T.projects(T.proj(1, "dining", "done"))
    T.soil(42, 56, 44, 57, 71)
    B, L = T.B, T.BL
    L.globals().B = B
    L.globals().TAKE = lambda x, y: T.BW.set(x, y, 71, T.BL.table_from({"shape": "FLOOR", "material": "SOIL", "taken": True}))
    L.execute("""KEEP = B.qf_try
      B.qf_try = function(mode, cells, ...)
        for k = 1, 2 do TAKE(cells[k].x, cells[k].y) end
        return true, nil, {build_designated = {value = 2}}
      end""")
    try:
        r = B.floor_soil_rooms(1, False)
    finally:
        L.execute("B.qf_try = KEEP")
    assert r.ok and r.floors == 2 and r.left == 4, dict(r)
    assert B.soil_floor_report().tiles == 4, dict(B.soil_floor_report())
    r = B.floor_soil_rooms(1, False)
    assert r.ok and r.floors == 4 and r.left == 0, dict(r)


@test("a hall of more soil than one call floors is not done after the first")
def _():
    import planner_construct as C
    from planner import Memory
    from planner import Proposal
    m, s = Memory(), {"date": {"year": 250, "tick": 1000}}

    def note(**r):
        C.note_construct(Proposal("soil_floor", {"type": "floor_rooms", "project_id": 4}, "", 7), dict(r), s, m, 1000)
        return "4" in [str(x) for x in (m.construct.get("floored") or [])]
    assert not note(ok=True, floors=60, left=20)
    assert note(ok=True, floors=20, left=0)


@test("a hall of the floor's own under deep water or magma is no neighbour for a new level; a puddle is no matter")
def _():
    lua_only()
    import test_b16_floors_end_to_end as E
    for water, fits in ((None, True), ({"liquid": True, "depth": 1}, True), ({"liquid": True, "depth": 6}, False),
                        ({"liquid": True, "depth": 2, "magma": True}, False)):
        E._reset()
        hint = {"elevs": [63], "tag": "homes", "dirs": ["east"]}
        r = E.start(kind="bedrooms", rooms=4, room_size=3, floor=dict(hint))
        assert r.ok, r.error
        links = E.proj_links(E.project(r.project_id))
        E.dig_all()
        if water:
            for t in links:
                E.W.set(t[0], t[1], 63, E.LUA.table_from({"shape": "FLOOR", **water}))
        r2 = E.start(kind="bedrooms", rooms=4, room_size=3, floor=dict(hint))
        on_it = bool(r2.ok and r2.floor and E.project(r2.project_id).z == 63)
        assert on_it is fits, (water, dict(r2))


def _plan(s):
    from planner import Memory, plan
    return plan(s, Memory())


@test("a level that waits for a quern and a door has its quern made, however long it has waited")
def _():
    import test_k51_millstone as K
    s = K.paper_fort()
    s["orders"] = [o for o in s["orders"] if o.get("recipe") not in ("stone_quern", "stone_millstone")]

    def asked(waiting):
        s["projects"]["open"] = [{"id": 5, "kind": "workshops", "phase": "furnish", "next": False,
                                  "furnish": {"placed": 3, "done": 1, "days": 200, "waiting": waiting,
                                              "waiting_shops": {"Quern": 1}}}]
        return [p for p in _plan(copy.deepcopy(s))[0] if p.action.get("recipe") == "stone_quern"
                and "planned Quern" in p.reason]
    assert asked({"Workshop": 1, "Door": 1})
    assert not asked({"Workshop": 1})            # about to be given up


@test("ghosts, a slot free and a long dig list: the tombs come all the same, as with every slot taken; without the dead nothing new")
def _():
    import test_planner as P
    from planner import PLANNER_CONFIG
    s = copy.deepcopy(P.BASE) if hasattr(P, "BASE") else P.fort()
    s["projects"]["open"], s["projects"]["max_open"] = [], 2
    s.setdefault("labor", {}).update(dig=PLANNER_CONFIG["dig_backlog_per_miner"] * 3 + 1, miners=3)
    s["dead"] = {"ghosts": 0, "unburied": 0, "free_tombs": 0}
    calm = [p.action for p in _plan(copy.deepcopy(s))[0] if p.action.get("kind") == "tombs"]
    assert not calm, calm
    s["dead"] = {"ghosts": 2, "unburied": 9, "free_tombs": 0}
    got = [p.action for p in _plan(copy.deepcopy(s))[0] if p.action.get("kind") == "tombs"]
    assert got and got[0].get("urgent"), got


if __name__ == "__main__":
    sys.exit(finish())
