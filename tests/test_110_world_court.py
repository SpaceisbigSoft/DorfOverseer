"""(0.110 6.5) A royal court: one room at a time, the finest statue, precious metal kept for it (brain/features/f_court.py,
lua/ai-feat-court.lua).

    python tests/test_110_world_court.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
from features import f_court as F  # noqa: E402

DAY = 1200


def queen(day=0, values=(1272, 18, 432, 300), bars=None, best=25, fine=0, pending=None, **kw):
    """Fort A's queen (y256): four rooms of 10,000."""
    kinds = ("office", "bedroom", "dining", "tomb")
    rooms = [{"kind": k, "need": 10000, "zone_id": 10 + i, "value": v, "statues": 2, "statues_pending": pending}
             for i, (k, v) in enumerate(zip(kinds, values))]
    return dict({"date": {"year": 256, "tick": day * DAY}, "dwarves": {"total": 120}, "civ_alert": False, "_errors": {}, "orders": [],
                 "settings": {"traits": {"deference": 100}}, "supplies": {"fuel": 20, "statues": 2}, "stone_use": {"usable": 200},
                 "buildings": {"workshops": {"MetalsmithsForge": 1, "Masons": 1}, "furnaces": {}},
                 "military": {"gear": {"forges": 1, "all_bars": bars or {}}}, "court": {"best": best, "fine": fine},
                 "noble_demands": {"nobles": [{"unit_id": 5, "name": "Queen Asob", "title": "monarch", "positions": ["MONARCH"], "rooms": rooms}]}}, **kw)


def mem():
    m = Memory()
    m.ext["court"] = {}
    return m


def went(s, m, **kw):
    cfg = dict(PLANNER_CONFIG, **kw)
    ps, notes = [], []
    ctx = NS(memory=m, cfg=cfg, traits={"deference": 100}, citizens=120, rules={}, now=0)
    F.note(s, m, cfg)
    F.court_rule(s, ctx, ps, notes)
    return {p.rule: p.action for p in ps}, ctx


@test("one room: the nearest its worth, until it is there; one that nothing makes richer rests")
def _():
    m = mem()
    went(queen(), m)
    assert m.ext["court"]["zone"] == 10
    went(queen(20, values=(1300, 5000, 432, 300)), m)
    assert m.ext["court"]["zone"] == 10, "the room in hand stays"
    went(queen(140, values=(1300, 5000, 432, 300)), m)
    assert m.ext["court"]["zone"] == 11 and "10" in m.ext["court"]["rest"]
    went(queen(150, values=(1300, 10400, 432, 300)), m)
    assert m.ext["court"]["zone"] == 12, m.ext["court"]


@test("gold over what the fort keeps becomes statues; a fine one goes in, never two at once; none under the alarm")
def _():
    a, _c = went(queen(bars={"GOLD": 17, "SILVER": 40}), mem())
    assert a == {"court_statue": {"type": "work_order", "recipe": "metal_statue", "amount": 2, "material": "INORGANIC:GOLD"}}, a
    a, _c = went(queen(bars={"GOLD": 12, "SILVER": 40}), mem())
    assert a["court_statue"]["material"] == "INORGANIC:SILVER" and a["court_statue"]["amount"] == 3
    a, _c = went(queen(best=750, fine=1), mem())
    assert a == {"court_place": {"type": "court_place", "zone_id": 10, "most": 10, "best": 750}}, a
    assert went(queen(best=750, fine=1, pending=1), mem())[0] == {}
    assert went(queen(best=750, fine=1, civ_alert=True), mem())[0] == {}
    assert went(queen(bars={"STEEL": 90, "IRON": 90}), mem())[0] == {}, "never the arms' metal"


@test("second review: a statue the room refused isn't sent again until a better one lies there, and gold is worked; unread: nothing")
def _():
    m, s = mem(), queen(best=250, fine=2, bars={"GOLD": 30})
    a, _c = went(s, m)
    assert list(a) == ["court_place"]
    F.record(a["court_place"], {"ok": False, "rejected": True}, m, F.abs_tick(s))
    assert list(went(queen(2, best=250, fine=2, bars={"GOLD": 30}), m)[0]) == ["court_statue"]
    assert "court_place" in went(queen(3, best=750, fine=3, bars={"GOLD": 30}), m)[0]
    assert went(queen(bars={"GOLD": 30}, court={}), mem())[0] == {}
    m = mem()
    went(queen(military={"gear": {"error": "x"}}), m)
    assert F.wants(PLANNER_CONFIG, m) == []


@test("no trinkets of the court's gold, no stone statue where a fine one waits; a caravan is asked for gold")
def _():
    s, m = queen(bars={"GOLD": 30}), mem()
    _a, ctx = went(s, m)
    trinket = Proposal("crafts", {"type": "work_order", "recipe": "metal_crafts", "amount": 3, "material": "INORGANIC:GOLD"}, "", 6, True)
    rock = Proposal("crafts", {"type": "work_order", "recipe": "stone_crafts", "amount": 3}, "", 6, True)
    stone = Proposal("noble_value", {"type": "work_order", "recipe": "stone_statue", "amount": 3}, "", 5, True)
    polish = Proposal("noble_value", {"type": "polish_room", "zone_id": 10}, "", 5)
    ps = [trinket, rock, stone, polish]
    F.court_filter(s, ctx, ps, [])
    assert ps == [rock, polish] and F.wants(ctx.cfg, m) == []
    s, m = queen(), mem()
    _a, ctx = went(s, m)
    ps = [trinket, rock, stone, polish]
    F.court_filter(s, ctx, ps, [])
    assert ps == [trinket, rock, stone, polish], "no metal: as before"
    assert F.wants(ctx.cfg, m)[0] == {"key": "BAR:GOLD", "count": 9} and F.wants(dict(ctx.cfg, court_on=False), m) == []


@test("in the whole planner: the queen's gold statue ordered; with the switch off, a stone one as before")
def _():
    from planner import note_cycle, plan
    import test_planner as P
    s = P.fort()
    q = queen(bars={"GOLD": 30})
    s["noble_demands"], s["court"], s["orders"] = q["noble_demands"], q["court"], []
    s["settings"] = q["settings"]
    s["military"].setdefault("gear", {}).update(q["military"]["gear"])
    s["buildings"]["workshops"].update(MetalsmithsForge=1, Masons=1)
    s["supplies"].update(fuel=20, statues=0)
    s["stone_use"] = {"usable": 200}
    for v in (True, False):
        cfg, m = dict(PLANNER_CONFIG, court_on=v), Memory()
        note_cycle(s, m, cfg)
        got = {(p.rule, p.action.get("recipe")) for p in plan(s, m, cfg)[0]}
        assert (("court_statue", "metal_statue") in got) is v and (("noble_value", "stone_statue") in got) is not v, (v, got)


GAME = r"""
local src, W, H, WALLS = ...
local ZONE, STATUE = 9, 8
local G = {built = {}, gone = {}}
local all = {}
local function item(id, v, art) return {id = id, value = v, flags = {artifact = art or false}, x = 1, y = 1, z = 5} end
local free = {item(1, 25), item(2, 750), item(3, 9000, true), item(4, 250)}
local zone = {id = 10, x1 = 1, y1 = 1, x2 = W, y2 = H, z = 5, assigned_unit_id = 5, contained_buildings = {}, getType = function() return ZONE end}
function G.statue(id, x, y, v)
    table.insert(zone.contained_buildings, {id = id, x1 = x, y1 = y, z = 5, jobs = {}, contained_items = {{item = item(id, v)}},
        getType = function() return STATUE end, getBuildStage = function() return 3 end, getMaxBuildStage = function() return 3 end})
end
local function at(x, y) for _, b in ipairs(zone.contained_buildings) do if b.x1 == x and b.y1 == y then return b end end end
local builder = {
    tile_info = function(x, y) if x < 1 or y < 1 or x > W or y > H then
            return {shape = (x == 0 and y == 1) and 'FLOOR' or 'WALL'} end
        return {shape = 'FLOOR', building = at(x, y) ~= nil} end,
    building_kind_at = function(x, y) return at(x, y) and 'Statue' or nil end,
    zone_area = function() return {x1 = 1, y1 = 1, x2 = W, y2 = H, z = 5, has = function() return true end} end,
    zone_spots = function() local o = {} for y = 1, H do for x = 1, W do if not at(x, y) then table.insert(o, {x = x, y = y}) end end end return o end}
local env = setmetatable({}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.reqscript = function(n) return n == 'ai-builder' and builder or {item_loose = function(it) return not dfhack.items.getHolderBuilding(it) end, item_free = function() return true end} end
env.df = {building_type = {Civzone = ZONE, Statue = STATUE}, building = {find = function(id) return id == 10 and zone or nil end},
          global = {world = {items = {other = {STATUE = free}}}}}
env.dfhack = {items = {getValue = function(i) return i.value end, getHolderBuilding = function() end, getPosition = function(i) return i.x, i.y, i.z end},
    maps = {canWalkBetween = function(a) return a.x ~= G.shut end},
    buildings = {constructBuilding = function(a) table.insert(G.built, a) return {} end,
                 deconstruct = function(b) table.insert(G.gone, b.id)
                     for i, c in ipairs(zone.contained_buildings) do if c == b then table.remove(zone.contained_buildings, i) end end end}}
assert(load(src, 'ai-feat-court', 't', env))()
G.zone = zone
return env, G
"""


def game(w, h):
    need_lua()
    from lua_modules_util import module_src
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, g = lua.execute(GAME, module_src("ai-feat-court.lua"), w, h)
    return env, g, lambda **kw: env.court_place(lua.table_from({"zone_id": 10, "most": 10, **kw}))


@test("lua: the finest free statue, not the artifact, on a tile that leaves the way in open")
def _():
    env, g, place = game(3, 3)
    x = env.section()
    assert (x.best, x.fine) == (750, 2), dict(x)
    assert place(dry_run=True).ok and not len(g.built)
    r = place()
    assert r.ok and r.value == 750 and list(g.built.values())[0]["items"][1].id == 2, dict(r)
    assert (r.x, r.y) != (1, 1), "the tile inside the door"
    g.zone.assigned_unit_id = -1
    assert place().rejected


@test("lua: a corridor of a room is never blocked; a full one gives its poorest statue for a much finer, on its place")
def _():
    env, g, place = game(3, 1)
    r = place()
    assert r.ok and r.x == 3, dict(r)            # the far end only
    g.statue(50, 3, 1, 25)
    r = place(most=1)
    assert r.ok and r.swap == 25 and list(g.gone.values()) == [50] and len(g.built) == 1, dict(r)
    r = place(most=1)
    assert r.ok and r.swap is None and (r.x, r.y) == (3, 1) and len(g.built) == 2, dict(r)
    # one that stands in the only way stays: nothing finer could take its place (else the room was stripped one by one)
    env, g, place = game(3, 1)
    g.statue(50, 2, 1, 25)
    r = place(most=1)
    assert not r.ok and not len(g.gone), dict(r)
    env, g, place = game(3, 1)
    g.statue(50, 3, 1, 700)
    r = place(most=1)
    assert not r.ok and "poor enough" in r.error and not len(g.gone), dict(r)


@test("the effects file: a richer room, a swap, the share of worthy rooms")
def _():
    from effects import world_court as E
    a, b = queen(), queen(values=(2022, 18, 432, 300))
    act = {"type": "court_place", "zone_id": 10}
    assert E.richer(a, b, act, {"ok": True, "value": 750}) is True and E.richer(a, a, act, {"value": 750}) is False
    assert E.worthy(a) == 0 and E.best_share(b) == 20 and E.worthy({}) is None


if __name__ == "__main__":
    finish()
