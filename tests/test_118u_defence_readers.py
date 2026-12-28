"""(0.118u, defence) What the evening's two readers found true: walls two openings of the cavern seal share, one shut in behind
them, the last well, a weakened squad's mixed kill list, a refused barracks.

    python tests/test_118u_defence_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_110_army_train as AT  # noqa: E402
import test_110_beasts_seal as BS  # noqa: E402
import test_118p2_seal_pocket as SP  # noqa: E402
import test_k48_threat_followups as K48  # noqa: E402
harness.test = _test
from harness import finish, need_lua, test  # noqa: E402

import planner_squads_train as ST  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_core import PLANNER_CONFIG as C, abs_tick  # noqa: E402

K = "{},{},5".format


def two_doors():
    """Doors 1267 (15,25) and 1300 (17,25) in the hall's south wall: the wall at 16,24 serves both."""
    w = BS.World()
    w.G.floor(17, 17, 26, 30)
    for y in range(26, 31):
        w.G.tiles[K(16, y)] = "WALL"
    w.G.door(1300, 17, 25)
    w.seal([1267, 1300], destroyer="x")
    w.look()
    w.G.build()
    return w


def booked(w):
    return {k: r.door for k, r in w.F.load_state().walls.items()}


@test("lua: a door let go: the wall it shares with a door still sealed stays and is that one's; its own come down")
def _():
    need_lua()
    for gone, stays in ((1267, 1300), (1300, 1267)):
        w = two_doors()
        assert len(w.walls()) == 5 and {r["state"] for r in w.look()} == {"walled"}, w.walls()
        w.seal([stays], destroyer="x")
        w.G.blds[gone].door_flags.forbidden = False
        w.look()
        down = sorted(w.G.removed.values())
        assert K(16, 24) not in down and len(down) == 2, (gone, down)
        assert booked(w)[K(16, 24)] == stays
        w.G.dig()
        assert w.look()[0]["state"] == "walled"


@test("lua: every wall of the door let go is shared: they come down all the same, nobody is kept in")
def _():
    need_lua()
    w = two_doors()
    d = w.F.load_state()
    for x in (14, 15):
        d.walls[K(x, 24)] = None
    d.walls[K(16, 24)].door = 1267
    w.seal([1300], destroyer="x")
    w.G.blds[1267].door_flags.forbidden = False
    w.look()
    assert list(w.G.removed.values()) == [K(16, 24)]


def shut_in():
    w = SP.Hatch()
    w.G.man("Third", 17, 23)
    w.men((12, 23), (18, 23))
    w.row()
    w.men((15, 21), (18, 23))
    w.G.build()
    return w


@test("lua: a mason shut in behind walls booked to another door: the miner sent for him is not called back")
def _():
    need_lua()
    w = shut_in()
    w.G.door(1300, 12, 25)
    for r in w.F.load_state().walls.values():
        r.door = 1300
    w.F.load_state().walls[K(14, 22)].door = 848            # (one of its own: the hatch is known to be walled)
    w.look()
    first = list(w.G.removed.values())
    assert len(first) == 1, first
    w.F.load_state().walls[first[0]].door = 1300
    called = []
    w.F.GAME.keep = lambda p: called.append(K(p.x, p.y))
    w.look()
    assert not called and list(w.G.removed.values()) == first, called


@test("lua: the hatch pockets switched off while one of ours is shut in: he is seen, and let out")
def _():
    need_lua()
    w = shut_in()
    w.F.load_state()
    assert w.F.act_keep(w.lua.table_from({"on": True, "pocket": False})).ok
    assert len(list(w.G.removed.values())) == 1, w.look()


@test("lua: more than three walls round a hatch, the pockets switched off: they are judged as they were built")
def _():
    need_lua()
    w = SP.Hatch()
    w.off(w.G.by, K(15, 21))
    for x, y in ((14, 21), (16, 21), (14, 20)):
        w.G.tiles[K(x, y)] = "FLOOR"
    assert w.row()["need"] == 4
    w.G.build()
    assert w.F.act_keep(w.lua.table_from({"on": True, "pocket": False})).ok
    assert w.row()["state"] == "walled"


@test("lua: two doors, each on one side of the only well: the second is not walled, planned or built; with another wet well it is")
def _():
    need_lua()
    for more in (False, True):
        w = BS.World()
        w.G.door(1300, 19, 25)
        w.G.floor(18, 20, 26, 30)
        w.G.tiles[K(17, 25)] = "WALL"
        wells = [{"x": 17, "y": 25, "z": 5, "wet": True}] + ([{"x": 11, "y": 25, "z": 5, "wet": True}] if more else [])
        w.G.tiles[K(17, 24)] = "WALL"                       # (the well's sides: 16,24 and 18,24)
        w.F.GAME.wells = lambda: w.lua.table_from([w.lua.table_from(r) for r in wells])
        w.seal([1267, 1300], destroyer="x")
        for _i in range(2):
            rows = {r["door"]: r["state"] for r in w.look()}
            assert (rows[1300] == "well") != more and rows[1267] in ("walling", "walled"), (more, rows)
            assert (K(18, 24) in w.walls()) == more
            w.G.build()


@test("a squad too few in arms by now, or on guard, with the titan and a goblin on its list: called back; a fit one keeps the goblin")
def _():
    def orders(**kw):
        out = K48.sq(10, 30, **dict(dict(ai_orders=1, orders=1, kill_ids=[6001, 8000]), **kw))
        s = K48.fort([K48.titan(distance_to_nearest_dwarf=20), K48.goblin()], [out], alert=True)
        return [p for p in plan(s, Memory(ai_alert_raised=True))[0] if p.rule in ("squad_recall", "squad_attack")]
    assert [p.action.get("kill") for p in orders()] == [[8000]]
    for kw in ({"guarding": True}, {"members": 2}):
        got = orders(**kw)
        assert any(p.rule == "squad_recall" for p in got), (kw, [p.action for p in got])
        assert not any(6001 in (p.action.get("kill") or []) for p in got)


@test("the only barracks refused a squad: it counts as without a room, and gets its training ground")
def _():
    s, m = AT.fort(), Memory()
    q, zones = {"id": 211}, [{"id": 5}]
    now = abs_tick(s)
    m.ext["gear"] = {"bare": {"211": now - 10 * 1200}}
    s["army"]["squads"] = [dict(r, no_walk=[]) for r in s["army"]["squads"]]
    assert ST.cut_off(s, m, C, [q], zones) == []
    ST.book_room({"type": "squad_barracks", "squad_id": 211, "zone_id": 5}, {"ok": False}, m, now)
    assert ST.cut_off(s, m, C, [q], zones) == [q]


if __name__ == "__main__":
    raise SystemExit(finish())
