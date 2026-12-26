"""(0.118 6.4) The ground a floor gets back, on the real floor modules (tests/test_b16_floors_end_to_end.py's fort).

The seventh game: every bedrooms level of the first year was cut short (4 to 8 of its 10 to 14 rooms were dug), and the
places of the rooms let go stayed taken: the Merchant city's first floor held 42 bedroom places for some 15 rooms, two
other forts' first floors were "full" for homes before the year was out, and each next level began with 90 to 138
tiles of new hall. Four of seven dug their first temple or tombs into the soil above ("no level of the stairs to try").

    python tests/test_118_floors_ground.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test  # noqa: E402

import test_b16_floors_end_to_end as T  # noqa: E402

A = None
if T.TB is not None:
    A = T.LUA.execute("""local src, B = ...
      local env = setmetatable({}, {__index = _G})
      env.reqscript = function(n)
        if n == 'ai-util' then return {abs_tick = function() return E.tick end} elseif n == 'ai-builder' then return B end
        return reqscript(n)
      end
      assert(load(src, 'asdug', 't', env))()
      return env
    """, (ROOT / "lua" / "ai-feat-asdug.lua").read_text(encoding="utf-8"), T.B)

test = make_test(before=T._reset)
DAY = 1200
FLOOR = {"elevs": [T.ROCK_Z], "tag": "homes", "lasting": True, "sides": "both"}


def beds(n, **floor):
    r = T.start(kind="bedrooms", rooms=n, room_size=3, floor=dict(FLOOR, **floor))
    assert r.ok and r.floor is not None, (r.error, r.not_on_floor)
    return r


def dig_rooms(pid, n):
    """The level's ways and its first n rooms are dug; the rest stays marked."""
    p = T.project(pid)
    a, zones = p.anchor, T.lua_list(p.cells.zone)
    rest = {(a.x + c.x + i, a.y + c.y + j) for c in zones[n:] for i in range(3) for j in range(3)}
    rest |= {(a.x + b.x, a.y + b.y) for b in T.lua_list(p.cells.build) if str(b.text) == "d"
             and not any(a.x + z.x - 1 <= a.x + b.x <= a.x + z.x + 3 and z.y - 1 <= b.y <= z.y + 3 for z in zones[:n])}
    for x, y, z in T.designated(p.z):
        if (x, y) not in rest:
            t = T.W.tiles[f"{x},{y},{z}"]
            t.shape, t.designated = "FLOOR", False


def cut(pid):
    r = A.cut(T.tbl({"project_id": pid}))
    assert r.ok, r.error
    return r


def slots():
    return T.store()["floors"][0]["slots"]


@test("a level cut at four of twelve rooms gives eight places back; the next level stands in them, with not a tile of new hall; its rooms are dug whole")
def _():
    r1 = beds(12)
    assert len(slots()) == 12
    dig_rooms(r1.project_id, 4)
    c = cut(r1.project_id)
    assert (c.rooms, c.dropped, c.given_back) == (4, 8, 8), T.plain(c)
    assert sum(1 for s in slots() if s.get("dead")) == 8
    r2 = beds(8)
    f = T.plain(r2.floor)
    assert f["hall_new"] == 0 and f["id"] == T.plain(r1.floor)["id"], f
    T.check_floor(T.ROCK_Z, what="a level in the places let go")
    now = slots()
    assert len(now) == 12 and not any(s.get("dead") for s in now)
    boxes = [(s["run"], s["side"], s["u"], s["u"] + s["w"] - 1) for s in now]
    for i, a in enumerate(boxes):
        for b in boxes[:i]:
            assert a[:2] != b[:2] or a[3] < b[2] - 1 or b[3] < a[2] - 1, ("two rooms in one place", a, b)
    T.dig_all()
    p = T.project(r2.project_id)
    for z in T.lua_list(p.cells.zone):
        for i in range(3):
            for j in range(3):
                assert T.W.get(p.anchor.x + z.x + i, p.anchor.y + z.y + j, p.z).shape == "FLOOR"


@test("a room dug in part keeps its place: nothing is laid over a hole; without `lasting` every place stays taken")
def _():
    r1 = beds(12)
    dig_rooms(r1.project_id, 4)
    p = T.project(r1.project_id)
    z = T.lua_list(p.cells.zone)[7]
    t = T.W.tiles[f"{p.anchor.x + z.x + 1},{p.anchor.y + z.y + 1},{p.z}"]
    t.shape, t.designated = "FLOOR", False
    assert cut(r1.project_id).given_back == 8
    r2 = beds(8, lasting=False)
    assert T.plain(r2.floor)["hall_new"] > 0 and len(slots()) == 20
    T._reset()
    r1 = beds(12)
    dig_rooms(r1.project_id, 4)
    p = T.project(r1.project_id)
    z = T.lua_list(p.cells.zone)[7]
    t = T.W.tiles[f"{p.anchor.x + z.x + 1},{p.anchor.y + z.y + 1},{p.z}"]
    t.shape, t.designated = "FLOOR", False
    cut(r1.project_id)
    beds(4)
    assert sum(1 for s in slots() if s.get("dead")) == 1, "the holed one alone"


@test("a floor full for homes is full no more once rooms of it are let go; a mark that no hall can start stays")
def _():
    FP = T.E.mods["ai-floorplan"]
    st = T.tbl({"v": 1, "next": 2, "floors": [{"id": 1, "z": 63, "stair": {"x": 60, "y": 60}, "hub": "dug", "full": {"homes": 5, "*": 7},
                "full_size": {"homes": {"w": 3, "d": 3, "n": 2}}, "runs": [{"id": 1, "parent": 0, "ox": 0, "oy": 0, "dx": 0, "dy": -1, "len": 20, "node": 3}],
                "slots": [{"run": 1, "side": s, "u": u, "w": 3, "d": 4, "pid": 4} for s in (1, -1) for u in (4, 8)]}]})
    # a hall north: side 1 is the east (v = -dy = 1), columns 4 to 6 the rows -4 to -6
    assert FP.let_go(st, 4, T.tbl([{"x": 3, "y": -6, "w": 3, "h": 3}])) == 3
    f = T.plain(st)["floors"][0]
    assert [bool(s.get("dead")) for s in f["slots"]] == [False, True, True, True], f["slots"]
    assert f["full"] == {"*": 7} and "full_size" not in f
    assert FP.let_go(st, 9, T.tbl([])) == 0


@test("a cancelled level's untouched ground is the floor's again after a season, no sooner")
def _():
    r1 = beds(8)
    before = T.plain(r1.floor)["hall_new"]
    assert T.B.cancel_project(r1.project_id, False).ok
    dead = [s for s in slots() if s.get("dead")]
    assert len(dead) == 8 and dead[0]["dead_at"] == 0
    T.E.tick = 83 * DAY
    r2 = beds(4)
    assert len(slots()) == 12, "kept off"
    assert T.B.cancel_project(r2.project_id, False).ok
    T.E.tick = 85 * DAY
    r3 = beds(4)
    now = slots()
    assert len(now) == 8 and sum(1 for s in now if s.get("dead")) == 4 and T.plain(r3.floor)["hall_new"] <= before, now


@test("the halls lie four levels under the stair: the first temple goes down to the nearest of them, not into the soil; seven levels are too far")
def _():
    bottom = min(int(k.split(",")[2]) for k, t in T.W.tiles.items() if str(t.shape).startswith("STAIR") and k.startswith(f"{T.SX},{T.SY},"))
    def ask(*down, **kw):
        T._reset()
        return T.start(kind="temple", size="shrine", floor=dict({"elevs": [bottom - d for d in down], "tag": "halls", "lasting": True}, **kw))
    r = ask(5, 4, 6)
    assert r.ok and r.floor is not None and T.plain(r.floor)["elevation"] == bottom - 4, (r.not_on_floor, r.error)
    assert ask(4, lasting=False).floor is None and ask(7, 8).floor is None
    assert T.plain(ask(4, 3).floor)["elevation"] == bottom - 3, "one within the old reach comes first, as before"


@test("brain: a district that lies wholly above the fort's ceiling still gets floors: the nearest under it (the Hermit hold's barracks, 251)")
def _():
    import masterplan_floors as MF
    plan = {"districts": [{"kind": "defence", "lo": 39, "hi": 40, "target": 40}, {"kind": "homes", "lo": 37, "hi": 38, "target": 38}],
            "vertical": "balanced", "range": [33, 40], "ceiling": 38, "spine": {"x": 106, "y": 178}}
    m = NS(atlas={"plan": plan}, culture={}, ext={})
    a = {"type": "start_project", "kind": "barracks", "beds": 4}
    got = MF.elevs_for(m, "barracks", a, {"surface": -100}, None, {"floors_last_on": True})
    assert got and max(got) <= 38 and 38 in got, got
    assert MF.elevs_for(m, "barracks", a, {"surface": -100}, None, {"floors_last_on": False}) == []


if __name__ == "__main__":
    sys.exit(finish())
