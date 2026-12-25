"""(0.110 9.2) Two rooms joined into one home: which two, the steps, what happens when one fails, once a year.

    python tests/test_110_halls_mansions.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from features import f_mansions as F  # noqa: E402

DAY, YEAR = 1200, 403200

FAKE = r"""
local src = ...
local W = {tick = 250 * 403200, sites = {}, b = {}, zones = {}, units = {}, dig = {}, floor = {}, next = 1, calls = {}, statues = 1}
local E = setmetatable({}, {__index = _G})
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
W.put = function(kind, x, y, done) local b = {id = W.next, kind = kind, x1 = x, y1 = y, z = 5, done = done ~= false, jobs = {}}; W.next = W.next + 1; W.b[key(x, y, 5)] = b return b end
W.zone = function(kind, x1, y1, x2, y2, owner) local z = {id = W.next, kind = kind, x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = 5,
    assigned_unit_id = owner or -1, spec_sub_flag = {active = true}}; W.next = W.next + 1; W.zones[z.id] = z return z end
W.room = function(x, y, n, owner)      -- n x n, its door in the wall above
    for i = 0, n - 1 do for j = 0, n - 1 do W.floor[key(x + i, y + j, 5)] = true end end
    W.floor[key(x, y - 1, 5)] = true
    W.put('Door', x, y - 1)
    W.put('Bed', x + n - 1, y + n - 1)
    return W.zone('Bedroom', x, y, x + n - 1, y + n - 1, owner)
end
local B = {}
B.tile_info = function(x, y, z) return {shape = W.floor[key(x, y, z)] and 'FLOOR' or 'WALL', liquid = W.wet} end
B.natural_wall = function(t) return t.shape == 'WALL' end
B.dig_check_tiles = function() return W.forbid end
B.load_projects = function() return {list = {}} end
B.open_projects = function() return W.open or {} end
B.project_areas = function(p) return {p} end
B.overlaps = function(a, b) return a.z == b.z and a.x1 <= b.x2 and b.x1 <= a.x2 and a.y1 <= b.y2 and b.y1 <= a.y2 end
B.quickfort_apply = function(mode, cells, z, x, y, cmd) if cmd == 'undo' then W.dig[key(x, y, z)] = nil end end
B.qf_try = function(mode, cells, z, x, y)
    local t = cells[1].text
    if W.refuse == mode then return false end
    table.insert(W.calls, mode .. ' ' .. t)
    if mode == 'dig' then W.dig[key(x, y, z)] = true
    elseif mode == 'build' then W.put(({d = 'Door', t = 'Table', c = 'Chair', b = 'Bed'})[t], x, y, false)
    else
        local k, w, h = t:match('^(%a)%((%d+)x(%d+)%)$')
        W.zone(({b = 'Bedroom', h = 'DiningHall', o = 'Office'})[k], x, y, x + math.tointeger(w) - 1, y + math.tointeger(h) - 1)
    end
    return true
end
B.place_in_zone = function(id, what) table.insert(W.calls, what) return {ok = true} end
E.reqscript = function(n)
    if n == 'ai-builder' then return B end
    if n == 'ai-util' then return {abs_tick = function() return W.tick end, site_get = function(k, d) return W.sites[k] or d end,
        site_put = function(k, v) if W.full then return false end W.sites[k] = v return true end} end
    error('no ' .. n)
end
assert(load(src, 'ai-feat-mansions', 't', E))()
local G = E.GAME
G.unit = function(id) return W.units[id] end
G.zone = function(id) return W.zones[id] end
G.bedrooms = function() local o = {} for _, z in pairs(W.zones) do if z.kind == 'Bedroom' then table.insert(o, z) end end table.sort(o, function(a, b) return a.id < b.id end) return o end
G.at = function(x, y, z) local b = W.b[key(x, y, z)] return b, b and b.kind end
G.built = function(b) return b.done end
G.suite = function() return false end
G.full = function() return true end
G.zones_at = function(x, y, z) local o = {} for _, q in pairs(W.zones) do if q.z == z and x >= q.x1 and x <= q.x2 and y >= q.y1 and y <= q.y2 then table.insert(o, q) end end return o end
G.give = function(z, u) if W.nogive then return false end z.assigned_unit_id = u.id return true end
G.down = function(b) if W.zones[b.id] then W.zones[b.id] = nil else b.jobs = {1} b.going = true end end
G.kind_of = function(z) return z.kind end
G.taken = function() return W.taken or {} end
G.areas = function() return {{x1 = 0, y1 = 0, x2 = 99, y2 = 99, z = 5}} end
G.stock = function() return {Table = {1}, Chair = {1}, Statue = W.statues > 0 and {1} or {}} end
G.quiet = function() return W.alarm end
G.name = function(u) return u.name end
G.office = function(u) if u.office == nil then return nil end return u.office, u.dines end
G.legends = function(u) return u.legends or 0 end
G.well = function(u) return not u.ill end
W.work = function()                    -- the dwarves: what is marked is dug, what is ordered stands, what goes is gone
    for k in pairs(W.dig) do W.floor[k] = true end
    W.dig = {}
    for k, b in pairs(W.b) do if b.going then W.b[k] = nil else b.done = true end end
end
W.kinds = function() local o = {} for _, b in pairs(W.b) do o[b.kind] = (o[b.kind] or 0) + 1 end return o end
return {W = W, E = E}
"""


def world(free=8):
    """Rooms 3x3 in a row, one wall apart; the first is Urist's, the others free."""
    need_lua()
    from test_builder import LUA
    g = LUA.execute(FAKE, (ROOT / "lua" / "ai-feat-mansions.lua").read_text(encoding="utf-8").replace("--@module = true", ""))
    W = g.W
    W.units[1] = LUA.table_from({"id": 1, "name": "Urist", "legends": 2})
    W.room(10, 10, 3, 1)
    for i in range(free):
        W.room(14 + 4 * i, 10, 3)
    return LUA, W, g.E


def go(lua, W, E, work=True):
    if work:
        W.work()
    W.tick += DAY
    return E.step(lua.table())


@test("a legend's home: the wall tile dug, a door, the bed gone, his dining room with table, chair and statue; five rooms stay free")
def _():
    lua, W, E = world()
    r = E.section()
    assert r.can.unit_id == 1 and r.can.why == "legend" and r.can.kind == "dining" and r.can.spare == 7, r.no
    dry = E.begin(lua.eval("{dry_run = true}"))
    assert dry.ok and not len(W.calls) and E.section().now is None
    a = E.begin(lua.table())
    assert a.ok and a.unit_id == 1, dict(a)
    n = W.sites[E.KEY].now
    assert (n.wall.x, n.z) == (13, 5) and 10 <= n.wall.y <= 12, dict(n.wall)
    assert not E.begin(lua.table()).ok, "one at a time"
    w = go(lua, W, E, work=False)
    assert w.waiting and not E.section().now.ready
    assert go(lua, W, E).stage == "wall" and list(W.calls.values())[-1] == "build d"
    s = lua.table()
    E.open_tiles(s)
    assert s[f"13,{n.wall.y},5"] is True, "the walls' mender keeps off it"
    assert go(lua, W, E, work=False).waiting
    r = go(lua, W, E)
    assert r.ok and r.stage == "door"
    z = [q for q in W.zones.values() if q.kind == "DiningHall"]
    assert len(z) == 1 and z[0].assigned_unit_id == 1 and (z[0].x1, z[0].x2) == (14, 16)
    at = {b.kind: (b.x1, b.y1) for b in W.b.values() if b.kind in ("Table", "Chair")}
    (tx, ty), (cx, cy) = at["Table"], at["Chair"]
    assert abs(tx - cx) + abs(ty - cy) == 1 and (14, 10) not in at.values() and (14, n.wall.y) not in at.values(), at
    r = go(lua, W, E)
    assert r.done and r.statue and E.section().now is None
    row = list(E.section().list.values())[0]
    assert row.lived and not row.short and row.name == "Urist" and row.year == 250
    assert W.kinds().Bed == 8 and W.kinds().Door == 10


@test("who comes first: an office that asks for a room, then an office, then the greater legend; nobody ill, none twice, no taken room")
def _():
    lua, W, E = world(0)
    W.zones[3] = None
    for i, u in enumerate(({"legends": 9}, {"office": False}, {"office": "office"}, {"office": "dining", "ill": True}, {"office": False, "dines": True}), start=2):
        W.units[i] = lua.table_from({"id": i, "name": f"u{i}", **u})
        W.room(10 + 8 * (i - 1), 30, 3, i)
        W.room(14 + 8 * (i - 1), 30, 3)
    for i in range(3):
        W.room(10 + 4 * i, 60, 3)
    assert (lambda c: (c.unit_id, c.kind))(E.look()[0]) == (4, "office")
    assert E.look(lua.eval("{nobles = false}"))[0].unit_id == 2
    W.units[4].ill = True
    assert E.look()[0].unit_id == 3
    W.sites[E.KEY] = lua.eval("{list = {{unit_id = 3}}, gaps = {}}")
    assert E.look()[0].unit_id == 2
    room = next(z for z in W.zones.values() if (z.x1, z.y1) == (22, 30))
    W.taken = lua.table_from({room.id: True})
    W.room(1, 60, 3)
    c = E.look()
    assert c[0] is None and c[1], c


@test("not with five free rooms or fewer, in an alarm, in wet or forbidden rock, nor beside a level under way")
def _():
    lua, W, E = world(5)
    assert "must stay free" in E.begin(lua.table()).error
    lua, W, E = world()
    W.alarm = "the alarm is up"
    assert "alarm" in E.begin(lua.table()).error
    W.alarm = None
    for k, v in (("wet", True), ("forbid", "underworld"), ("open", lua.eval("{{x1 = 12, y1 = 9, x2 = 15, y2 = 20, z = 5}}"))):
        W[k] = v
        assert E.begin(lua.table()).rejected and not len(W.calls), k
        W[k] = None
    W.full = True
    r = E.begin(lua.table())
    assert not r.ok and not len(W.calls) and W.zones[E.look()[0].other], "not saved: nothing touched"


@test("the wall nobody digs, or the owner dead: a bedroom with its bed again; no door made: it goes on without")
def _():
    lua, W, E = world()
    E.begin(lua.table())
    other = [z for z in W.zones.values() if (z.x1, z.y1) == (14, 10)]
    assert not other
    W.tick += 84 * DAY
    assert E.section().now.ready
    r = E.step(lua.table())
    assert r.given_up and [z.kind for z in W.zones.values() if z.x1 == 14] == ["Bedroom"] and not len(list(W.dig.keys()))
    s = lua.table()
    E.open_tiles(s)
    assert not len(list(s.keys())) and E.section().now is None
    lua, W, E = world()
    E.begin(lua.table())
    go(lua, W, E)
    W.zones[3].assigned_unit_id = -1
    r = go(lua, W, E)
    assert r.given_up and [z.kind for z in W.zones.values() if z.x1 == 14] == ["Bedroom"]
    W.work()
    assert W.kinds().Bed == 9
    lua, W, E = world()
    E.begin(lua.table())
    go(lua, W, E)
    W.tick += 84 * DAY
    assert E.step(lua.table()).stage == "door" and [z.kind for z in W.zones.values() if z.x1 == 14] == ["DiningHall"]


@test("the game does not give him the room: no unowned dining room is left; the rooms stay one home when the bedroom changes hands")
def _():
    lua, W, E = world()
    E.begin(lua.table())
    go(lua, W, E)
    W.nogive = True
    r = go(lua, W, E)
    assert not r.ok and not [z for z in W.zones.values() if z.x1 == 14]
    W.nogive = None
    assert go(lua, W, E).ok and go(lua, W, E).done
    W.units[2] = lua.table_from({"id": 2, "name": "Kol"})
    W.zones[3].assigned_unit_id = 2
    W.tick += 8 * DAY
    row = list(E.section().list.values())[0]
    assert row.lived and row.name == "Kol"


def state(year=253, **kw):
    x = {"list": [], "can": {"unit_id": 1, "name": "Urist", "why": "office", "kind": "dining"}, "legend": {"unit_id": 2, "name": "Kol", "why": "legend", "kind": "dining"}}
    return dict({"date": {"year": year, "tick": 100 * DAY}, "dwarves": {"total": 60}, "labor": {"adults": 40, "miners": 4}, "civ_alert": False,
                 "registry": [{"started": {"year": 250}}], "stocks": {"drink": 900, "prepared_meals": 900}, "homes": {"adults_roomless": 0},
                 "mansions": x, "_errors": {}}, **kw)


def asked(s, m, fn=F.rule, deference=20):
    ps = []
    fn(s, NS(memory=m, cfg=PLANNER_CONFIG, traits={"deference": deference}, citizens=60), ps, [])
    return [p.action for p in ps]


@test("a bed or coffin of his own is no zone; a suite's bedroom is not taken; a 2x2 room without a place for a table neither")
def _():
    lua, W, E = world()
    src = (ROOT / "lua" / "ai-feat-mansions.lua").read_text(encoding="utf-8")
    assert "local okz, k = pcall(function() return df.civzone_type[z.type] end)" in src
    E.GAME.suite = lua.eval("function() return true end")
    assert "0 free bedrooms" in E.look()[1]
    E.GAME.suite = None
    W.put("Statue", 14, 12)
    W.put("Statue", 18, 12)
    assert E.look()[0] is None
    lua, W, E = world(0)
    W.room(14, 10, 2)
    for i in range(5):
        W.room(10 + 4 * i, 60, 3)
    c = E.look()[0]
    assert c is None or c.other


@test("the game refuses him the room for a whole stage, or he is dead though still on its list: given up, a bedroom with its bed again")
def _():
    for how in ("nogive", "dead", "zone"):
        lua, W, E = world()
        E.begin(lua.table())
        go(lua, W, E)
        W.work()
        if how == "nogive":
            W.nogive = True
        elif how == "zone":
            W.refuse = "zone"
        else:
            W.units[1].ill = True
        r = go(lua, W, E)
        assert not r.ok and bool(r.given_up) is (how == "dead"), how
        if how != "dead":
            W.tick += 84 * DAY
            r = E.step(lua.table())
        assert r.given_up and E.section().now is None, how
        if how != "zone":
            assert [z.kind for z in W.zones.values() if z.x1 == 14] == ["Bedroom"], how


@test("nobody has the bedroom: the dining room behind it sleeps; somebody has: it is his and awake")
def _():
    lua, W, E = world()
    E.begin(lua.table())
    for _i in range(3):
        go(lua, W, E)
    b = next(z for z in W.zones.values() if z.kind == "DiningHall")
    W.zones[3].assigned_unit_id = b.assigned_unit_id = -1
    W.tick += 8 * DAY
    E.section()
    assert b.spec_sub_flag.active is False
    W.units[2] = lua.table_from({"id": 2, "name": "Kol", "legends": 3})
    W.zones[3].assigned_unit_id = 2
    W.tick += 8 * DAY
    E.section()
    assert b.assigned_unit_id == 2 and b.spec_sub_flag.active is True and E.look()[0] is None, "no third room"


@test("the brain: from year 3, one a year, calm and fed, nobody roomless; the steps while it is under way, switched off too")
def _():
    m = Memory()
    begin = {"type": "mansion_begin", "nobles": True}
    assert asked(state(), m) == [begin] and asked(state(), m, deference=-120) == [dict(begin, nobles=False)]
    for kw in ({"year": 252}, {"civ_alert": True}, {"labor": {"adults": 40, "miners": 1}}, {"homes": {"adults_roomless": 2}},
               {"stocks": {"drink": 5, "prepared_meals": 900}}, {"mansions": {"list": []}}, {"mansions": {"error": "x"}}):  # noqa: E501
        assert asked(state(**kw), m) == [], kw
    F._record(begin, {"ok": True, "unit_id": 1, "name": "Urist", "kind": "dining"}, m, F.abs_tick(state()))
    assert asked(state(), m) == [] and asked(state(254), m) == [begin]
    assert F._journal({}, m)[0]["what"] == "begun" and not F._journal({}, m)
    now = {"mansions": {"list": [], "now": {"name": "Urist", "stage": "door", "ready": True}}}
    for fn in (F.rule, F._off):
        assert asked(state(**now), m, fn) == [{"type": "mansion_step"}]
    now["mansions"]["now"]["ready"] = None
    assert asked(state(**now), m) == [] and asked(state(), m, F._off) == []


@test("what the effects read")
def _():
    from effects import halls_mansions as E
    chk = {e["action"]: e["check"] for e in E.EFFECTS}
    at = lambda stage: {"mansions": {"list": [], "now": {"unit_id": 1, "stage": stage, "days": 3}}}  # noqa: E731
    done = {"mansions": {"list": [{"unit_id": 1, "lived": True}]}}
    r = {"unit_id": 1, "stage": "wall"}
    assert chk["mansion_begin"]({}, at("wall"), {}, r) is False and chk["mansion_begin"]({}, at("door"), {}, r) is True
    assert chk["mansion_begin"]({}, done, {}, r) is True and chk["mansion_begin"](None, None, None, None) is None
    assert chk["mansion_step"]({}, at("wall"), {}, r) is False and chk["mansion_step"]({}, at("door"), {}, r) is True
    assert E.MEASURES[0]["read"](done) == 1 and all(x["read"]({}) is None for x in E.MEASURES) and E.SWITCH in PLANNER_CONFIG


if __name__ == "__main__":
    finish()
