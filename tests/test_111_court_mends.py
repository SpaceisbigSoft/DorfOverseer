"""(0.111 court) The outside reader's findings that were real: the garden court's door, a poor statue for a fine one,
a swap's spot shut, a home without a door, homes looked after while another is made, the free statue's room, two stairs.

    python tests/test_111_court_mends.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import test_109_grandplan as T  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from test_110_halls_mansions import DAY, go, world  # noqa: E402
from test_110_world_court import game  # noqa: E402

g = T.boot()


@test("the garden court's door is never locked on somebody up a tree, nor when nobody can tell who is inside; its state is told as it is")
def _():
    need_lua()
    B, x = g.B, g.lua.eval
    keep = {k: B[k] for k in ("citizen_positions", "court_data", "court_door_state", "court_lock_door", "court_door_locked", "surface_anchors", "stair_shape")}
    try:
        B.court_data = x("function() return {x = 20, y = 20, z = 5, r = 4, door = {x = 20, y = 24}, stage = 'done'} end")
        B.court_door_state = x("function() return 'built' end")
        B.surface_anchors, B.stair_shape = x("function() return {} end"), x("function() end")
        g.lua.execute("LOCK = {on = false, works = true}")
        B.court_lock_door = x("function(c, v) if LOCK.works then LOCK.on = v end return LOCK.works end")
        B.court_door_locked = x("function() return LOCK.on end")
        go_ = lambda: B.garden_court_meeting(False, g.t({"on": False, "lock": True}))  # noqa: E731
        for who, locked, why in (("{x = 20, y = 21, z = 7}", False, "1 citizen"), ("{x = 20, y = 21, z = 12}", True, None), (None, False, "could not be read")):
            B.citizen_positions = x("function() return {%s} end" % who if who else "function() error('unread') end")
            r = go_()
            assert r.ok and r.locked is locked and (why or "") in (r.unlocked_why or ""), (who, dict(r))
        B.citizen_positions = x("function() return {} end")
        g.lua.execute("LOCK.on = false LOCK.works = false")
        r = go_()
        assert not r.ok and r.locked is False and "would not lock" in r.error, dict(r)
    finally:
        for k, v in keep.items():
            B[k] = v


@test("a fine statue asked for and out of reach: no poor one goes in its place")
def _():
    env, w, place = game(3, 3)
    w.shut = 1                                  # nobody can carry anything there
    assert not place(best=750).ok
    env, w, place = game(3, 3)
    far = env.free_statues()
    for s in far.values():
        if s.value >= 250:
            s.it.x = 9
    w.shut = 9                                  # the two fine ones lie out of reach
    assert place(dry_run=True).value == 25 and "carry" in place(best=750).error and not len(w.built)


@test("the spot of a statue taken down that has since become the only way: the room is not shut to the next swap")
def _():
    env, w, place = game(3, 2)
    w.statue(50, 2, 1, 25)
    assert place(most=1).swap == 25
    w.statue(51, 2, 2, 30)              # set below it meanwhile: a statue at 2,1 would cut the room in two
    r = place(most=1)
    assert r.ok and r.swap == 30, dict(r)


@test("no door taken in a whole stage: the home goes on at once, not after a second one")
def _():
    lua, W, E = world()
    E.begin(lua.table())
    W.work()
    W.refuse = "build"
    W.tick += DAY
    assert E.step(lua.table()).waiting
    W.tick += 85 * DAY
    assert E.step(lua.table()).stage == "wall" and E.section().now.ready, "the next step can be taken now"
    W.refuse = None
    assert E.step(lua.table()).stage == "door"


@test("a finished home is looked after while another is made; its owner moved away: the room behind is nobody's")
def _():
    lua, W, E = world(12)
    E.begin(lua.table())
    for _i in range(3):
        go(lua, W, E)
    m = list(E.section().list.values())[0]
    assert m.lived
    a, b = (next(z for z in W.zones.values() if z.x1 == x) for x in (10, 14))
    W.units[2] = lua.table_from({"id": 2, "name": "Asob", "legends": 9})
    c = next(z for z in W.zones.values() if z.x1 == 26)
    c.assigned_unit_id = 2
    W.tick += 8 * DAY
    E.section()
    assert E.begin(lua.table()).ok
    E.GAME.free_zone = lua.eval("function(z) z.assigned_unit_id = -1 end")
    a.assigned_unit_id = -1                     # he has a noble's suite now
    W.tick += 8 * DAY
    assert E.section().now is not None
    assert b.assigned_unit_id == -1 and b.spec_sub_flag.active is False


@test("the free statue goes to the room the rule picks: the one furthest from its worth")
def _():
    from planner_nobles import _noble_value_rule
    rooms = [{"kind": k, "need": 500, "zone_id": i, "value": v, "statues": 0} for i, (k, v) in enumerate((("office", 400), ("bedroom", 40)))]
    s = {"date": {"year": 258, "tick": 5}, "supplies": {"statues": 1}, "orders": [], "settings": {"traits": {"deference": 100}},
         "stone_use": {"usable": 200}, "noble_demands": {"nobles": [{"unit_id": 1, "name": "Kogan", "positions": ["MAYOR"], "rooms": rooms}]}}
    ps = []
    _noble_value_rule(s, PLANNER_CONFIG, ps, [], Memory())
    assert ps[0].action == {"type": "place_in_zone", "zone_id": 1, "what": "statue"}, ps
    ps = []
    _noble_value_rule(s, dict(PLANNER_CONFIG, court_polish_on=False), ps, [], Memory())
    assert ps[0].action["type"] == "work_order", "as before"


@test("a statue goes on a tile nobody is to polish; where every tile is marked, on one of them all the same")
def _():
    real = g.B.tile_info
    try:
        g.B.tile_info = g.lua.eval("""function(x, y) if x < 1 or y < 1 or x > 3 or y > 3 then return {shape = 'WALL'} end
            return {shape = 'FLOOR', smoothing = MARK == 'all' or not (x == 3 and y == 2)} end""")
        area = g.lua.eval("{x1 = 1, y1 = 1, x2 = 3, y2 = 3, z = 5, has = function() return true end}")
        s = g.B.zone_spots(area)
        assert (s[1].x, s[1].y) == (3, 2) and len(s) == 9, dict(s[1])
        g.lua.execute("MARK = 'all'")
        assert len(g.B.zone_spots(area)) == 9 and g.B.zone_spots(area)[1].walls == 1
    finally:
        g.B.tile_info = real


@test("two staircases where the plan drew them, and the fort still whole as it grows (before: never, in 24 drawings)")
def _():
    n = 0
    for seed in (102, 107):
        d = T.composed(g, "open", seed, lean={"stairs": {"two": 9, "one": 0.1}})
        n += bool(d["plan"].get("twin"))
        T.grow(g)
    assert n == 2


@test("what the effects read of the court's new steps and of the plan")
def _():
    from effects import court_grandplan as P, halls_mansions as H, world_court as C
    at = lambda **kw: {"grand_plan": dict({"step": "build", "levels": [{"used": 3, "free": 9}, {"used": 0, "free": 4}]}, **kw)}  # noqa: E731
    assert P.share(at()) == 19 and P.begun(at()) == 1 and P.share({}) is None and P.begun({"grand_plan": {"step": "compose"}}) is None
    assert P.drawn({}, at(), {"step": "compose"}, {}) is True and P.drawn({}, {}, {}, {}) is None
    assert P.booked(at(), at(), {}, {"grand": {"level": 1}}) is True and P.booked(at(), at(), {}, {}) is None
    s = lambda **kw: {"court": {"suite_read": True, "suite": kw}}  # noqa: E731
    assert C.moved({}, s(owner=5), {"unit_id": 5}, {}) is True and C.moved({}, s(owner=5, unowned=1), {"unit_id": 5}, {}) is False
    assert C.begun({}, s(), {}, {}) is False and C.begun({}, {}, {}, {}) is None and C.asked({"court": {"pieces": {"asks": [{}, {"met": True}]}}}) == 1
    room = lambda v: {"noble_demands": {"nobles": [{"title": "monarch", "rooms": [{"zone_id": 3, "value": v}]}]}}  # noqa: E731
    assert C.put(room(100), room(400), {}, {"zone_id": 3, "value": 300}) is True and C.put(room(100), room(100), {}, {"zone_id": 3, "value": 300}) is False
    w = H.MEASURES[-1]["read"]
    assert w({"mansions": {"list": [], "store": {"table": 1, "chair": 0}}}) == 1 and w({"mansions": {"list": []}}) is None


if __name__ == "__main__":
    finish()
