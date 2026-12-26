"""(0.111 court, 6.5) What a noble's rooms hold beside statues, and the royal suite: lua/ai-court-rooms.lua, ai-layouts
royal_suite, brain/features/f_court.py.

    python tests/test_111_court_suite.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan  # noqa: E402
from features import f_court as F  # noqa: E402
from test_110_world_court import mem, queen, went  # noqa: E402

FAKE = r"""
local src, feat = ...
local W = {tick = 0, zones = {}, items = {}, units = {}, blds = {}, built = {}, projects = {}, next = 1, worth = {}}
local E = setmetatable({}, {__index = _G})
local LISTS = {}
local function id() W.next = W.next + 1 return W.next end
W.item = function(kind, value, token, art) local i = {id = id(), value = value, token = token or 'INORGANIC:SLATE', flags = {artifact = art == true}, art = art == true}
    LISTS[kind] = LISTS[kind] or {}; table.insert(LISTS[kind], i) return i end
W.room = function(kind, x, n, owner, z) local q = {id = id(), kind = kind, x1 = x, y1 = 1, x2 = x + n - 1, y2 = n, z = z or 5, assigned_unit_id = owner or -1,
    contained_buildings = {}, zone = true}; table.insert(W.zones, q)
    if owner then table.insert(W.units[owner].owned_buildings, q) end return q end
W.put = function(q, kind, token, x, y) table.insert(q.contained_buildings, {kind = kind, x1 = x or q.x2, y1 = y or q.y2, jobs = {}, contained_items = {{item = {token = token}}}}) end
W.unit = function(i) W.units[i] = {id = i, owned_buildings = {{}}, demands = {}} return W.units[i] end
local function zone(i) for _, q in ipairs(W.zones) do if q.id == i then return q end end end
local function at(q, x, y) for _, b in ipairs(q.contained_buildings) do if b.x1 == x and b.y1 == y then return b end end end
local B = {zone_area = function(i) local q = zone(i) return {x1 = q.x1, y1 = q.y1, x2 = q.x2, y2 = q.y2, z = q.z, has = function() return true end, q = q} end,
    zone_spots = function(a) local o = {} for y = a.y1, a.y2 do for x = a.x1, a.x2 do if not at(a.q, x, y) then table.insert(o, {x = x, y = y}) end end end return o end,
    projects_read_only = function() return {list = W.projects} end}
E.reqscript = function(n)
    if n == 'ai-util' then return {item_free = function(i, allow) return not i.held and (not i.flags.artifact or allow ~= nil and allow.artifact == true) end} end
    if n == 'ai-builder' then return B end
    error('no ' .. n)
end
E.df = {} E.dfhack = {}
E.require = function() end
assert(load(src, 'ai-court-rooms', 't', E))()
local G = E.GAME
G.items = function(l) return LISTS[l] end
G.value = function(i) return i.value end
G.free = function(i) return not i.held and not i.flags.artifact end
G.let_go = function() return true end
G.art_free = function(i) return not i.held end
G.own_art = function(i) return not i.foreign end
G.bag = function(i) return i.token == 'CLOTH' end
G.token = function(i) return i.token end
G.kind_of = function(q) if not q.zone then error('no zone') end return q.kind end
G.type_of = function(b) return b.kind end
G.reach = function() return true end
G.build = function(what, it, x, y, z) if W.refuse then return nil, 'no' end it.held = true
    for _, q in ipairs(W.zones) do if q.z == z and x >= q.x1 and x <= q.x2 then W.put(q, what, it.token, x, y) end end table.insert(W.built, what) return {} end
G.unit = function(i) return W.units[i] end
G.give = function(q, u)
    if W.nogive == q.kind then return false end
    if q.assigned_unit_id ~= -1 then local o = W.units[q.assigned_unit_id].owned_buildings for i = #o, 1, -1 do if o[i] == q then table.remove(o, i) end end end
    q.assigned_unit_id = u and u.id or -1
    if u then table.insert(u.owned_buildings, q) end return true end
G.zones_in = function(a) local o = {} for _, q in ipairs(W.zones) do if q.z == a.z and q.x1 >= a.x1 and q.x2 <= a.x2 then table.insert(o, q) end end return o end
G.worth = function(q) return W.worth[q.id] or 0 end
G.name = function(u) return 'noble ' .. u.id end
G.nobles = function() local o = {} for _, u in pairs(W.units) do table.insert(o, u) end return o end
G.demands = function(u) return u.demands end
-- ai-feat-court's own way through a room, in a room one enters at its first tile
local C = setmetatable({}, {__index = _G})
C.reqscript = function() return {} end C.require = function() end
assert(load(feat, 'ai-feat-court', 't', C))()
local function open(a) local o = {[a.x1 .. ',' .. (a.y1 - 1)] = true}
    for y = a.y1, a.y2 do for x = a.x1, a.x2 do if not at(a.q, x, y) then o[x .. ',' .. y] = true end end end return o end
W.furnish = function(a) return E.court_furnish(a, open, C.still_whole) end
return W, E
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    W, E = lua.execute(FAKE, module_src("ai-court-rooms.lua"), module_src("ai-feat-court.lua"))
    return lua, W, E, lambda **kw: W.furnish(lua.table_from(kw))


@test("lua: the finest free piece into the noble's own room, no bag, no second bed, a third of the floor at most")
def _():
    lua, W, E, put = world()
    W.unit(1)
    bed, off = W.room("Bedroom", 1, 4, 1), W.room("Office", 11, 4, 1)
    W.put(bed, "Bed")
    W.item("BOX", 900, "CLOTH"), W.item("BOX", 30), W.item("BOX", 100, "INORGANIC:SILVER"), W.item("BED", 50)
    assert put(unit_id=1, what="Box", dry_run=True).value == 100 and not len(W.built)
    r = put(unit_id=1, what="Box")
    assert r.ok and r.value == 100 and r.zone_id == bed.id and (r.x, r.y) != (1, 1), dict(r)
    assert E.pieces().have[1].boxes == 1 and E.pieces().free.Box.n == 1
    assert "stands there already" in put(unit_id=1, what="Bed", room="bedroom").error
    for _i in range(12):
        W.item("CABINET", 10)
    where = [put(unit_id=1, what="Cabinet") for _i in range(12)]
    n = [sum(1 for r in where if r.ok and r.zone_id == z.id) for z in (bed, off)]
    assert n == [4, 6] and where[-1].rejected, n                    # 16 tiles each: 6 pieces, the bed and the chest among them
    assert not put(unit_id=9, what="Box").ok and not put(unit_id=1, what="Anvil").ok and not put(unit_id=1, what="Table").ok


@test("lua: DF's own demand: of that metal, in that room; met once it stands there")
def _():
    lua, W, E, put = world()
    u = W.unit(1)
    din = W.room("DiningHall", 1, 4, 1)
    W.room("Bedroom", 11, 4, 1)
    u.demands = lua.eval("{{room = 'dining', item = 'TABLE', material_token = 'INORGANIC:GOLD'}, {room = 'tomb', item = 'STATUE'}, {room = 'bedroom', item = 'WINDOW'}}")
    W.item("TABLE", 500), W.item("TABLE", 300, "INORGANIC:GOLD")
    a = E.pieces().asks
    assert (a[1].what, a[1].room, a[1].met, a[1].no_room) == ("Table", "dining", None, None) and a[2].no_room and a[3].what is None
    r = put(unit_id=1, what="Table", room="dining", material="INORGANIC:GOLD")
    assert r.ok and r.value == 300 and r.zone_id == din.id
    assert E.pieces().asks[1].met is True


@test("lua: the fort's own artifact furniture: listed, set in the room asked for; a stranger's, and one that stands, never")
def _():
    lua, W, E, put = world()
    W.unit(1)
    W.room("Office", 1, 4, 1)
    mine, his = W.item("CABINET", 9000, None, True), W.item("CABINET", 9900, None, True)
    his.foreign = True
    p = E.pieces()
    assert len(p.art) == 1 and (p.art[1].item_id, p.art[1].what) == (mine.id, "Cabinet") and len(p.free) == 0
    assert not put(unit_id=1, what="Cabinet", room="office").ok, "never by chance"
    assert not put(unit_id=1, what="Cabinet", room="office", artifact=his.id).ok
    r = put(unit_id=1, what="Cabinet", room="office", artifact=mine.id)
    assert r.ok and r.value == 9000 and len(E.pieces().art) == 0


def suite(W, phase="done", z=9):
    W.projects = W.lua.eval(f"{{{{id = 7, phase = '{phase}', z = {z}, area = {{x1 = 0, x2 = 50, y1 = 0, y2 = 9, z = {z}}}, summary = {{royal = true}}}}}}")
    return [W.room(k, 1 + 10 * i, 5, None, z) for i, k in enumerate(("Bedroom", "Office", "DiningHall", "Tomb"))]


class Game:
    """The fake world with its Lua beside it."""
    def __init__(self, W, lua):
        self.__dict__.update(W=W, lua=lua)

    def __getattr__(self, k):
        return getattr(self.W, k)

    def __setattr__(self, k, v):
        setattr(self.W, k, v)


@test("lua: the royal suite: kept from everybody until it is given; the old bedroom goes at once, another old room when it is the poorer")
def _():
    lua, W, E, _put = world()
    W = Game(W, lua)
    W.unit(1), W.unit(2)
    old_bed, old_din, tomb = W.room("Bedroom", 1, 4, 1), W.room("DiningHall", 11, 4, 1), W.room("Tomb", 21, 2, 1)
    W.worth[old_bed.id], W.worth[old_din.id], W.worth[tomb.id] = 178, 1272, 18
    give = lambda i=1, **kw: E.suite_give(lua.table_from(dict(unit_id=i, project_id=7, **kw)))  # noqa: E731
    assert E.suite_view() is None and not give().ok
    new = suite(W, "furnish")
    assert E.suite_view().phase == "furnish" and not E.suite_view().ready and give().waiting
    assert sorted(E.royal_zones().keys()) == sorted(z.id for z in new)
    W.projects[1].phase = "done"
    W.worth[new[3].id], W.worth[new[2].id] = 40, 300
    v = E.suite_view()
    assert v.ready and v.unowned == 4 and v.owner is None
    d = give(dry_run=True)
    assert (d.given, d.let_go) == (4, 2) and new[0].assigned_unit_id == -1
    r = give()
    assert r.ok and (r.given, r.let_go) == (4, 2), dict(r)
    assert (old_bed.assigned_unit_id, old_din.assigned_unit_id, tomb.assigned_unit_id) == (-1, 1, -1)
    assert all(z.assigned_unit_id == 1 for z in new) and len(E.royal_zones()) == 0
    v = E.suite_view()
    assert v.owner == 1 and not v.unowned and not v.old and not give().ok and not give(2).ok
    W.worth[new[2].id] = 1300
    assert E.suite_view().old == 1 and give().let_go == 1 and old_din.assigned_unit_id == -1
    assert [r.z.id for r in E.rooms_of(W.units[1]).values()] == [z.id for z in new]


@test("the level: four rooms of 5x5 off one hall, the ways free, each a unit of a floor of its own, in every style; other suites as before")
def _():
    import test_b3_floorunits as T3
    for st in ({}, {"spacing": 60}, {"arms": "cross"}, {"arms": "ring"}, {"orient": 3}, {"hall": "round"}):
        L = T3.M.make("suites", T3.lua_value({"suites": 2, "royal": True, "style": st}))
        assert L.summary.royal and (L.furniture.Bed, L.furniture.Coffin, L.furniture.Door) == (1, 1, 4), st
        open_ = {(x, y) for x, col in L.tiles.items() for y in col}
        cells = {(c.x, c.y): c.text for c in L.build.values()}
        assert len(cells) == len(L.build) and set(cells) <= open_
        # from the hall every room's tile that holds nothing is walked to
        seen, todo = {(1, 0)}, [(1, 0)]
        while todo:
            x, y = todo.pop()
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in open_ and q not in seen and cells.get(q) in (None, "d", "t", "c", "b"):
                    seen.add(q)
                    todo.append(q)
        assert {q for q in open_ if q not in cells and q != (0, 0)} <= seen, st
        zones = [c.text for c in L.zone.values()]
        assert sorted(z.split("(")[0] for z in zones) == ["T{citizens=false}", "b", "h", "o"] and all("5x5" in z for z in zones)
    _L, units, _i = T3.cut("suites", {"suites": 2, "royal": True})
    us = T3.units_py(units)
    assert [(u["w"], u["d"], u["zone"][0][2]) for u in us] == [(5, 5, "b(5x5)"), (5, 5, "o(5x5)"), (5, 5, "h(5x5)"), (5, 5, "T{citizens=false}(5x5)")]
    assert T3.M.make("suites", T3.lua_value({"suites": 2})).summary.royal is None


# --- the brain --------------------------------------------------------------------

def lord(free=None, art=(), asks=(), have=None, sv=None, storage=None, fine=0, best=25, statues=2, **kw):
    s = queen(best=best, fine=fine, **kw)
    n = s["noble_demands"]["nobles"][0]
    n["storage"] = storage or {}
    for r in n["rooms"]:
        r["statues"] = statues
    s["court"].update(pieces={"free": free or {}, "art": list(art), "asks": list(asks), "have": [dict({"unit_id": 5}, **(have or {}))]},
                      suite=sv, suite_read=True)
    s["stocks"], s["labor"], s["projects"] = {"wood": 50, "drink": 5000, "prepared_meals": 5000}, {"adults": 90, "miners": 5}, {"open": [], "max_open": 2}
    return s


OFF = {"court_suite_on": False}


@test("what DF says the noble demands goes first, of the metal named; then the storage the office asks for; what lies free before what is made")
def _():
    ask = {"unit_id": 5, "name": "Asob", "room": "dining", "item": "TABLE", "what": "Table", "material_token": "INORGANIC:GOLD"}
    s = lord({"Cabinet": {"n": 2, "best": 30}}, asks=[ask], have={"cabinets": 1, "boxes": 4}, storage={"cabinets": 5, "boxes": 4}, bars={"GOLD": 2})
    a, _c = went(s, mem(), **OFF)
    assert a["court_piece"] == {"type": "work_order", "recipe": "metal_table", "amount": 1, "material": "INORGANIC:GOLD"}, a
    assert a["court_furnish"] == {"type": "court_furnish", "unit_id": 5, "what": "Cabinet"}
    s["court"]["pieces"]["free"]["Table"] = {"n": 1, "best": 300}
    a, _c = went(s, mem(), **OFF)
    assert a["court_furnish"] == {"type": "court_furnish", "unit_id": 5, "what": "Table", "room": "dining", "material": "INORGANIC:GOLD"}, a
    s["court"]["pieces"].update(asks=[dict(ask, met=True)], free={})
    a, _c = went(s, mem(), **OFF)
    assert "court_furnish" not in a and a["court_piece"]["recipe"] == "stone_cabinet", a
    s["orders"] = [{"recipe": "wooden_cabinet", "amount_left": 1}]
    assert went(s, mem(), **OFF)[0].get("court_piece") is None, "one is being made"
    assert went(lord({"Cabinet": {"n": 2, "best": 30}}, storage={"cabinets": 5}, have={"cabinets": 1}), mem(), court_furnish_on=False, **OFF)[0] == {}
    assert went(lord(storage={"cabinets": 5}, have={"cabinets": 1}, civ_alert=True), mem(), **OFF)[0] == {}


@test("a room that would not take the piece is left alone for four weeks; the free one of another metal is not sent again and again")
def _():
    s, m = lord({"Cabinet": {"n": 2, "best": 30}}, storage={"cabinets": 5}, have={"cabinets": 1}), mem()
    a, _c = went(s, m, **OFF)
    F.record(a["court_furnish"], {"ok": False, "rejected": True}, m, F.abs_tick(s))
    assert went(s, m, **OFF)[0] == {}
    later = lord({"Cabinet": {"n": 2, "best": 30}}, storage={"cabinets": 5}, have={"cabinets": 1}, day=29)
    assert "court_furnish" in went(later, m, **OFF)[0]
    ask = {"unit_id": 5, "name": "Asob", "room": "dining", "item": "TABLE", "what": "Table", "material_token": "INORGANIC:GOLD"}
    s, m = lord({"Table": {"n": 1, "best": 30}}, asks=[ask], bars={"GOLD": 2}), mem()
    a, _c = went(s, m, **OFF)
    F.record(a["court_furnish"], {"ok": False, "rejected": True}, m, F.abs_tick(s))
    a, _c = went(s, m, **OFF)
    assert "court_furnish" not in a and a["court_piece"]["material"] == "INORGANIC:GOLD", a


@test("the fort's artifact cabinet goes into the court's room; a room full of statues gets silver furniture; never the arms' metal")
def _():
    art = [{"item_id": 77, "what": "Cabinet", "value": 9000}]
    s, m = lord(art=art), mem()
    a, _c = went(s, m, **OFF)
    assert a["court_furnish"] == {"type": "court_furnish", "unit_id": 5, "what": "Cabinet", "room": "office", "zone_id": 10, "artifact": 77}, a
    F.record(a["court_furnish"], {"ok": False}, m, F.abs_tick(s))
    assert "court_furnish" not in went(s, m, **OFF)[0]
    assert "court_furnish" not in went(lord(art=art), mem(), court_artifacts_on=False, **OFF)[0]
    full = dict(statues=10, bars={"SILVER": 20})
    a, _c = went(lord(orders=[{"recipe": "metal_statue", "amount_left": 1}], **full), mem(), **OFF)
    assert "court_piece" not in a, "the statues first"
    a, _c = went(lord(**full), mem(), **OFF)
    assert "court_statue" not in a and a["court_piece"]["recipe"] == "metal_cabinet" and a["court_piece"]["material"] == "INORGANIC:SILVER", a
    a, _c = went(lord({"Armorstand": {"n": 1, "best": 200}}, **full), mem(), **OFF)
    assert a["court_furnish"]["what"] == "Armorstand" and a["court_furnish"]["room"] == "office"
    assert went(lord(statues=10, bars={"STEEL": 50, "IRON": 50}), mem(), **OFF)[0] == {}


@test("the suite: for a titled noble far from the worth, once; not in a small fort, an alarm or with the slots full; given when it is ready")
def _():
    dig = {"type": "start_project", "kind": "suites", "suites": 2, "royal": True}
    m, s = mem(), lord()
    s["date"]["year"] = 256
    import planner_core
    real, planner_core.young_fort = planner_core.young_fort, lambda s, cfg: False
    try:
        a, _c = went(s, m)
        assert a["court_suite_dig"] == dig, a
        F.record(dig, {"ok": True}, m, 0)
        assert m.ext["court"]["suite"] == {"5": 0} and "court_suite_dig" not in went(s, m)[0], "one a noble"
        for kw in ({"labor": {"adults": 20, "miners": 5}}, {"projects": {"open": [{}, {}], "max_open": 2}}, {"civ_alert": True},
                   {"projects": {"open": [{"kind": "suites"}], "max_open": 2}}, {"_errors": {"projects": "x"}}):
            assert "court_suite_dig" not in went(dict(lord(), **kw), mem())[0], kw
        assert "court_suite_dig" not in went(lord(values=(5200, 18, 40, 30)), mem())[0], "near enough"
        assert "court_suite_dig" not in went(lord(), mem(), **OFF)[0]
        assert "court_suite_dig" not in went(lord(sv={"project_id": 7, "phase": "furnish", "rooms": 4}), mem())[0]
        a, _c = went(lord(sv={"project_id": 7, "phase": "done", "rooms": 4, "ready": True, "unowned": 4}), mem())
        assert a["court_suite"] == {"type": "court_suite", "unit_id": 5, "project_id": 7} and "court_suite_dig" not in a, a
        a, _c = went(lord(sv={"project_id": 7, "phase": "done", "rooms": 4, "ready": True, "owner": 5, "old": 1}), m)
        assert "court_suite" in a
        assert "court_suite" not in went(lord(sv={"project_id": 7, "phase": "done", "rooms": 4, "ready": True, "owner": 5}), m)[0]
    finally:
        planner_core.young_fort = real


@test("in the whole planner: the queen's suite asked for, and nothing where the bridge says nothing of pieces")
def _():
    import test_planner as P
    s, q = P.fort(), lord()
    s.update({k: q[k] for k in ("noble_demands", "court", "settings", "orders", "date")})
    s["labor"] = dict(s.get("labor") or {}, adults=90, miners=5)
    s["projects"] = dict(s.get("projects") or {}, open=[], max_open=2)
    m = Memory()
    note_cycle(s, m, PLANNER_CONFIG)
    got = [(p.rule, p.action) for p in plan(s, m, PLANNER_CONFIG)[0] if p.rule.startswith("court")]
    assert any(r == "court_suite_dig" and a.get("royal") is True and a["kind"] == "suites" for r, a in got), got
    s["court"] = {"best": 0, "fine": 0}
    m = Memory()
    note_cycle(s, m, PLANNER_CONFIG)
    assert not [p for p in plan(s, m, PLANNER_CONFIG)[0] if p.rule in ("court_suite_dig", "court_furnish", "court_piece", "court_suite")]


if __name__ == "__main__":
    finish()
