"""(0.111 mend, halls) What an outside reader found in the court, the doors, the statues and the grand plan's ground.

    python tests/test_111_mend_halls.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402
import planner_guests as G  # noqa: E402
import planner_taverns as T  # noqa: E402
import planner_visitors as V  # noqa: E402
from features import f_court as F  # noqa: E402
from test_110_story_sliders import PLAIN, asks, report  # noqa: E402
from test_110_world_court import mem, went  # noqa: E402
from test_111_court_suite import OFF, Game, lord, suite, world  # noqa: E402

GOLD = "INORGANIC:GOLD"
ASK = {"unit_id": 5, "name": "Asob", "room": "dining", "item": "TABLE", "what": "Table", "material_token": GOLD}


def gold(free, n=3):
    return lord({"Table": {"n": n, "best": 30}}, asks=[dict(ASK, free=free)], bars={"GOLD": 2})


@test("a gold table asked for: a slate one is not sent, one is ordered; made, it goes in; a room that won't take it gets no second")
def _():
    m = mem()
    a, _c = went(gold(0), m, **OFF)
    assert "court_furnish" not in a and a["court_piece"]["material"] == GOLD, a
    a, _c = went(gold(1), m, **OFF)
    assert a["court_furnish"]["material"] == GOLD and "court_piece" not in a, a
    F.record(a["court_furnish"], {"ok": False, "rejected": True, "error": "no free floor"}, m, F.abs_tick(gold(1)))
    assert went(gold(1), m, **OFF)[0] == {}, "no gold table every two days for a full room"


@test("lua: the free pieces of the metal named are counted")
def _():
    lua, W, E, _put = world()
    W.unit(1).demands = lua.eval("{{room = 'dining', item = 'TABLE', material_token = 'INORGANIC:GOLD'}, {room = 'dining', item = 'TABLE'}}")
    W.room("DiningHall", 1, 4, 1)
    W.item("TABLE", 500)
    a = E.pieces().asks
    assert a[1].free == 0 and a[2].free is None
    W.item("TABLE", 300, GOLD)
    assert E.pieces().asks[1].free == 1


@test("lua: a demand's room is read by df.demand_room, the enum of unit_demand.place in 53.17; were it gone, the report says so")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    names = json.loads((ROOT / "tests/fixtures/df-names.json").read_text(encoding="utf-8"))
    enum = names["types"]["demand_room"]["v"]
    assert not any(k.startswith("unit_demand.") for k in names["nested"])
    lua = LuaRuntime(unpack_returned_tuples=True)
    E = lua.execute("""local src = ... local E = setmetatable({}, {__index = _G})
        E.reqscript = function() return {} end E.require = function() end E.dfhack = {} E.df = {item_type = {[7] = 'TABLE'}}
        assert(load(src, 'ai-court-rooms', 't', E))() return E""", module_src("ai-court-rooms.lua"))
    unit = lambda place: lua.eval(f"{{status = {{demands = {{{{place = {place}, item_type = 7, mat_type = -1}}}}}}}}")  # noqa: E731
    try:
        E.GAME.demands(unit(0))
        said = ""
    except Exception as e:  # noqa: BLE001
        said = str(e)
    assert "demand_room" in said, "a missing enum was swallowed"
    E.df.demand_room = lua.table_from({i - 1: v for i, v in enumerate(enum)})       # (NONE is -1)
    assert [E.GAME.demands(unit(i))[1].room for i in range(-1, 4)] == [None, "office", "bedroom", "dining", "tomb"]


def two_lords(sv):
    s = lord(sv=dict({"project_id": 7, "phase": "done", "rooms": 4, "ready": True}, **sv))
    s["noble_demands"]["nobles"].append({"unit_id": 6, "name": "Baron Bim", "title": "baron", "positions": ["BARON"], "rooms": []})
    return s


@test("a suite goes to the one it was dug for last, not to the queen who has hers; the highest when that one is gone")
def _():
    m = mem()
    m.ext["court"]["suite"] = {"5": 100, "6": 900}
    give = lambda s, m: went(s, m)[0].get("court_suite", {}).get("unit_id")  # noqa: E731
    assert give(two_lords({"unowned": 4}), m) == 6
    assert give(two_lords({"unowned": 4}), mem()) == 5
    m.ext["court"]["suite"] = {"5": 100, "99": 900}
    assert give(two_lords({"unowned": 4}), m) == 5


@test("a suite two dwarves have rooms of: said so by the bridge, not offered again and again, and no bar to the next one")
def _():
    lua, W, E, _put = world()
    W = Game(W, lua)
    W.unit(1), W.unit(2)
    new = suite(W)
    assert E.suite_view().split is None
    E.GAME.give(new[0], W.units[1]), E.GAME.give(new[1], W.units[2])
    v = E.suite_view()
    assert v.split is True and v.owner is None and v.unowned == 2
    import planner_core
    with patch.object(planner_core, "young_fort", lambda s, cfg: False):
        a, _c = went(two_lords({"unowned": 2, "split": True}), mem())
    assert "court_suite" not in a and a["court_suite_dig"]["royal"] is True, a


@test("a court not read says nothing, with an empty store too")
def _():
    s = lord()
    s["court"]["pieces"]["free"] = []
    assert F._pieces(s)
    s["_errors"] = {"court": "x"}
    assert F._pieces(s) == {}


@test("a noble's statue in its days of rest does not keep the only free one from the temple")
def _():
    s = report()
    s["supplies"]["statues"] = 1
    s["noble_demands"] = {"nobles": [{"unit_id": 1, "rooms": [{"kind": "office", "need": 100, "value": 120, "zone_id": 77, "statues": 1}]}]}
    cfg = {**PLAIN, "saga_deeds_on": True}
    m = planner.Memory()
    assert "saga_court" in asks(s, m, cfg=cfg, deference=60) and "saga_shrine" not in asks(s, m, cfg=cfg, deference=60)
    m.last_fired["saga_court"] = planner.abs_tick(s) - 1200
    got = asks(s, m, cfg=cfg, deference=60)
    assert "saga_shrine" in got and "saga_court" not in got, sorted(got)


@test("the mayor's rest, or a crowd, keeps the temples shut while the drink runs low")
def _():
    s, m, cfg = {"date": {"year": 255, "tick": 0}, "_errors": {}}, planner.Memory(), dict(planner.PLANNER_CONFIG)
    rest = {"until": planner.abs_tick(s) + 5 * 1200, "visitors": 6, "meetings": 8, "unheard": 9}

    def cause(dry, crowd, mayor):
        with patch.object(G, "_dry", lambda *a: dry), patch.object(G, "_crowd", lambda *a: crowd), patch.object(T, "how", lambda *a: "open"), \
                patch.object(V, "visitor_shut", lambda *a: rest if mayor else None):
            c = T.shut_cause(s, m, cfg)
        return c and c[0], [T._wanted({"type": k}, c) for k in ("INN_TAVERN", "TEMPLE", "LIBRARY")]
    r, e = "residents", "everybody"
    assert cause(True, False, False) == ("dry", [r, e, e])
    assert cause(True, False, True) == ("mayor", [r, r, e])
    assert cause(True, True, False) == ("crowd", [r, r, e])
    assert cause(False, False, False) == (None, [e, e, e])


@test("the plan's ground gives way to a hospital, the floors' own halls don't")
def _():
    need_lua()
    from test_111_court_grandplan import composed, g, py
    composed(g, "open", 1)
    B = g.B
    real, keep = B.choose_site, B.floor_keep_boxes
    g.lua.globals().SEEN = g.lua.table()
    B.floor_keep_boxes = g.lua.eval("function() return {{x1 = 1, y1 = 1, x2 = 2, y2 = 2, z = 1, why = 'hall'}} end")
    B.choose_site = g.lua.eval("""function(L, stairs, reserved) local s = {grand = 0, hall = 0}
        for _, r in ipairs(reserved) do if r.grand then s.grand = s.grand + 1 elseif r.why == 'hall' then s.hall = s.hall + 1 end end
        table.insert(SEEN, s) return nil, 'no sound rock' end""")
    kinds, mode = B.FLOOR_KINDS, B.floor_mode
    B.floor_mode = g.lua.eval("function() return 'hallway' end")
    B.FLOOR_KINDS = g.lua.eval("{hospital = true}")
    try:
        py(B.start_project(g.t({"kind": "hospital", "beds": 4, "floor": False}), g.t({"year": 250, "tick": 0}), False))
        seen = [(s.grand > 0, s.hall) for s in g.lua.globals().SEEN.values()]
    finally:
        B.choose_site, B.floor_keep_boxes, B.floor_mode, B.FLOOR_KINDS = real, keep, mode, kinds
    assert seen[0] == (True, 1) and seen[-1] == (False, 1), seen


if __name__ == "__main__":
    finish()
