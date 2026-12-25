"""(0.109 renewal) An old fort changes a little, seldom: brain/planner_renewal.py (when, the telling) and
lua/ai-feat-renewal.lua (what, the work) on strict fakes of DF's own fields.

    python tests/test_109_s15_renewal.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests"), str(ROOT / "tools")]
from harness import finish, make_test  # noqa: E402

import features  # noqa: E402
import planner_renewal as rn  # noqa: E402
import renewal_replay as rr  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG  # noqa: E402

features.load()
test = make_test()
DAY, YEAR = 1200, 336
# the season reports of three forts of the 5 Dec run (0.105.150), only what the rule and the replay read
REAL = json.loads(gzip.decompress((ROOT / "tests" / "fixtures" / "f109" / "renewal_5dec.json.gz").read_bytes()))


def began(r):
    return [(d // YEAR - r["first"] + 1, k) for d, k, _ in r["began"]]


# --- when --------------------------------------------------------------------------------------

@test("real forts A, E, F: the bare fields of the first spring go once, a first shop once; none before year 4")
def _():
    a, e, f = (rr.walk(REAL[n]) for n in "AEF")
    assert began(a) == [(4, "fields")], began(a)
    assert began(e) == [(4, "fields"), (4, "workshop")], began(e)
    assert sorted(k for _, k in began(f)) == ["fields", "workshop"] and min(y for y, _ in began(f)) >= 4, began(f)


@test("fifteen more years, everything that could be there: never the same thing twice, two a year at most, then rest")
def _():
    for n in "AEF":
        r = rr.walk(REAL[n], more=15, assume=True)
        days, keys = [d for d, _, _ in r["began"]], [k for _, _, k in r["began"]]
        assert len(keys) == len(set(keys)), keys
        assert all(q - p >= CFG["renewal_rest_days"] + rr.WORK for p, q in zip(days, days[1:])), days
        for y in {d // YEAR for d in days}:
            assert sum(1 for d in days if d // YEAR == y) <= CFG["renewal_year_max"], (n, y, days)
        small = [d for d, k, _ in r["began"] if k in rn.SMALL]
        assert all(q - p >= YEAR for p, q in zip(small, small[1:])), small
        assert sum(1 for _, k, _ in r["began"] if k in rn.BIG) == 1, r["began"]          # one era, one big one
        assert days[-1] // YEAR - r["first"] < 18, "something always comes back"


def calm(**kw):
    s = copy.deepcopy(REAL["E"][-1])
    s["renewal"] = {"n": 0, "past": [], "can": {"hall": {"key": "hall:1", "what": "the great dining hall"},
                                               "workshop": {"key": "workshop:Still", "what": "the first brewery"},
                                               "fields": {"key": "fields:1", "what": "3 bare fields"}}}
    s.update(kw)
    return s


def run(s, culture=None, **cfg):
    mem = Memory()
    mem.ext = {"renewal": {}}
    mem.chronicle = {"entries": [{"y": 250, "d": "", "k": "founded", "t": "founded"}], "years": {}}
    mem.culture = culture or {}
    out = []
    rn.rule(s, SimpleNamespace(memory=mem, cfg={**CFG, **cfg}, traits={}, citizens=90, rules={}, now=0), out, [])
    return [p.action["kind"] for p in out]


@test("calm only: the alarm, an enemy, thirst, old hauling, no idle hands, anything unread: nothing begun")
def _():
    assert run(calm()) == ["workshop"]
    s = calm()
    for bad in ({"civ_alert": True}, {"civ_alert": None}, {"others_on_map": {"threats_that_can_reach_dwarves": 1}},
                {"stocks": {**s["stocks"], "drink": 5}}, {"hauling": {"backlog": {"old": 200}}}, {"hauling": {}},
                {"dwarves": {**s["dwarves"], "idle_adults": 0}}, {"_errors": {"hauling": "x"}},
                {"renewal": {"error": "x"}}, {"renewal": {}}, {"_errors": {"renewal": "x"}},
                {"date": {**s["date"], "year": 252}}):
        assert run(calm(**bad)) == [], bad
    assert run(calm(renewal={**s["renewal"], "now": {"what": "x", "days": 3}})) == []
    assert run(calm(), renewal_kinds=["fields"]) == ["fields"]


@test("a big one an era; a new era allows the next, a year after the last")
def _():
    s = calm()
    y, now = s["date"]["year"], s["date"]["year"] * YEAR * DAY + s["date"]["tick"]
    s["renewal"]["past"] = [{"n": 1, "kind": "workshop", "ok": True, "at": now - 400 * DAY, "begun": y - 2}]
    s["renewal"]["can"].pop("fields")
    assert run(s, {"eras": [{"year": 250}]}) == []
    assert run(s, {"eras": [{"year": 250}, {"year": y - 1}]}) == ["hall"]
    s["renewal"]["past"][0]["at"] = now - 200 * DAY
    assert run(s, {"eras": [{"year": 250}, {"year": y - 1}]}) == []


def kept_report(**kw):
    """A whole report of the 5 Dec run (the replay gate's own), old enough and calm."""
    import game_speed
    from digest import normalize
    for f in sorted((ROOT / "tests" / "fixtures" / "f106" / "states").glob("*.json.gz")):
        s, m = json.loads(gzip.decompress(f.read_bytes())), Memory()
        m.chronicle = {"entries": [{"y": 250, "k": "founded"}], "years": {}}
        if s["date"]["year"] >= 253 and rn.hold(s, m, CFG) is None and not game_speed.danger(normalize(copy.deepcopy(s)), m):
            return {**s, **kw}
    raise AssertionError("no calm late report among the fixtures")


@test("plan(): it goes with its own slot; switched off: no step of it")
def _():
    whole = kept_report(renewal=calm()["renewal"])
    for on in (True, False):
        mem = Memory()
        mem.chronicle = {"entries": [{"y": 250, "d": "", "k": "founded", "t": "founded"}], "years": {}}
        props, _n = plan(copy.deepcopy(whole), mem, {**CFG, "renewal_on": on})
        assert [p.action["type"] for p in props if p.rule == "renewal_begin"] == ["renewal_begin"] * on
    from planner_core import limit_exempt
    assert limit_exempt("renewal_begin")


@test("told once, with the reason, when it is done; an older save's end is told again only when it comes again")
def _():
    mem = Memory()
    mem.ext = {"renewal": {}}
    s = calm()
    rn.note(s, mem, CFG)
    s["renewal"].update(n=1, past=[{"n": 1, "kind": "workshop", "what": "the first craft shop", "ok": True,
                                    "became": "the Crafters' Memorial", "at": 1}])
    rn.note(s, mem, CFG)
    rn.note(s, mem, CFG)
    said = [e["t"] for e in mem.chronicle["entries"]]
    assert said == ["The first craft shop became the Crafters' Memorial (it has stood idle a month while newer "
                    "ones do the work)"], said
    assert [r["state"] for r in rn.journal(s, mem)] == ["done"] and rn.journal(s, mem) == []
    s["renewal"].update(n=0, past=[])
    rn.note(s, mem, CFG)
    assert mem.ext["renewal"]["told"] == 0
    # an older save whose work ends with its first report: that end is told
    mem.ext["renewal"].update(told=1, at=10 ** 9)
    s["renewal"].update(n=1, was=0, past=[{"n": 1, "kind": "fields", "what": "3 bare fields", "ok": True, "became": "x"}])
    rn.note(s, mem, CFG)
    assert mem.chronicle["entries"][-1]["t"].startswith("3 bare fields were cleared"), mem.chronicle["entries"]


def founded():
    mem = Memory()
    mem.chronicle = {"entries": [{"y": 250, "d": "", "k": "founded", "t": "founded"}], "years": {}}
    return mem


@test("the ruler's row: what may be chosen, blocked in a restless fort, none while one is under way; his step is the one chosen")
def _():
    import ruler_catalog as C
    import ruler_facts as F
    import ruler_push as P
    cfg = {**CFG, **C.RULER_CONFIG, "ruler_mode": "scripted"}

    def row(s, **more):
        return next((r for r in C.menu(s, founded(), {}, {**cfg, **more}) if r["kind"] == "renewal"), None)
    r = row(calm())
    assert (r["now_value"], r["target"], r["blockers"]) == (0, 1, []) and r["params"] == {"what": ["fields", "workshop", "hall"]}, r
    assert row(calm(civ_alert=True))["blockers"] == ["the alarm is up"]
    assert row(calm(date={**calm()["date"], "year": 251})) is None and row(calm(), renewal_on=False) is None
    busy = calm()
    busy["renewal"].update(now={"what": "3 bare fields", "days": 4}, can={})
    assert row(busy) is None
    lease = {"kind": "renewal", "state": "open", "name": "Old Stone", "params": {"what": "hall"}}

    def sent(s, **more):
        whole = kept_report(renewal=s["renewal"], civ_alert=s["civ_alert"])
        return [p.action for p in P.push(whole, founded(), lease, {**cfg, **more})]
    assert sent(calm()) == [{"type": "renewal_begin", "kind": "hall", "ruler": True}], sent(calm())
    assert sent(busy) == [] and sent(calm(civ_alert=True)) == [] and sent(calm(), renewal_on=False) == []
    busy["renewal"]["done"] = 7
    assert F.value(busy, "renewals") == 7 and F.value(calm(renewal={}), "renewals") is None


@test("finer only for a timbered fort: not begun elsewhere")
def _():
    s = calm()
    s["renewal"]["can"] = {"furniture": {"key": "furniture:1", "what": "4 old tables", "wood_only": True}}
    assert run(s) == []
    del s["renewal"]["can"]["furniture"]["wood_only"]
    assert run(s) == ["furniture"]


@test("w1-clash: a still the benches' rule would build anew at once is no old one to spare (F's real reports, 3 stills)")
def _():
    from digest import normalize
    from planner_capacity import asks
    n = 0
    for name, more in (("f-y254-summer", True), ("f-y254-winter", True), ("e-y254-winter", False)):
        s = json.loads(gzip.decompress((ROOT / f"tests/fixtures/f106/states/{name}.json.gz").read_bytes()))
        s = normalize(s.get("state", s))
        sec = {"can": {"workshop": {"key": "workshop:Still", "what": "the first brewery"}}}
        assert ("workshop" in rn._there(sec, Memory(), {}, s, CFG)) is not more, name
        s["buildings"]["workshops"]["Still"] -= 1
        assert any(w.shop == "Still" for w in asks(s, CFG, Memory())) is more, name
        n += more
    assert n == 2


# --- the work, in Lua ----------------------------------------------------------------------------

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

WORLD = r"""
local src, H, strict = ...
local W = {tick = 253 * 403200, site = {}, tiles = {}, b = {}, items = {}, next = 1000, calls = {}, citizens = 60,
           walls = true, why = nil, value = {}, wood = {}, pos = {}, stage = {}, plots = {}}
local function enum(t) local e = {} for k, v in pairs(t) do e[k] = v e[v] = k end return e end
local function vec(t) local v = {} for i, x in ipairs(t or {}) do v[i - 1] = x end   -- 0-based, as DFHack's
    local n = #(t or {})
    return setmetatable({}, {__len = function() return n end, __index = v,
        __ipairs = function() local i = -1 return function() i = i + 1 if i < n then return i, v[i] end end end}) end
W.vec = vec
-- DFHack's own ipairs walks a vector from 0
local function ip(t)
    if getmetatable(t) and getmetatable(t).__ipairs then return getmetatable(t).__ipairs(t) end
    return ipairs(t)
end
local K = enum{Workshop = 1, Chair = 2, Table = 3, Statue = 4, FarmPlot = 5, Stockpile = 6}
local df = {building_type = K, workshop_type = enum{Craftsdwarfs = 1, Still = 2, Masons = 3, Carpenters = 4},
            job_type = enum{DestroyBuilding = 1, ConstructBuilding = 2, Work = 3},
            global = {cur_year = 253, cur_year_tick = 0, world = {buildings = {other = {}}}},
            building = {find = function(id) return W.b[id] end}, item = {find = function(id) return W.items[id] end}}
local T = {Workshop = 'building_workshopst', Chair = 'building_chairst', Table = 'building_tablest',
           Statue = 'building_statuest', FarmPlot = 'building_farmplotst', Stockpile = 'building'}
local other = df.global.world.buildings.other
setmetatable(other, {__index = function(_, k)
    if k ~= 'WORKSHOP_ANY' and k ~= 'ZONE_DINING_HALL' and k ~= 'ZONE_MEETING_HALL' then error('no such list ' .. k) end
    if k == 'WORKSHOP_ANY' then
        local l = {} for _, b in pairs(W.b) do if W.kind[b] == 'Workshop' then l[#l + 1] = b end end
        table.sort(l, function(p, q) return p.id > q.id end) return l
    end
    return W[k] or {}
end})
W.kind = {}
function W.put(kind, id, x1, y1, x2, y2, z, f, built)
    local t = {id = id, x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = z, centerx = (x1 + x2) // 2, centery = (y1 + y2) // 2,
               jobs = {}, name = '', contained_items = vec{}}
    if kind == 'Stockpile' then t.contained_items = nil end
    for k, v in pairs(f or {}) do t[k] = v end
    t.getType, t.getBuildStage, t.getMaxBuildStage = nil, nil, nil
    local b = strict(T[kind], t)
    rawset(b, 'getType', function() return K[kind] end)
    rawset(b, 'getBuildStage', function() return W.stage[id] or 1 end)
    rawset(b, 'getMaxBuildStage', function() return 1 end)
    W.stage[id] = built == false and 0 or 1
    W.b[id], W.kind[b] = b, kind
    return b
end
function W.item(id, value, wood, x, y, z, ground)
    local it = strict('item', {id = id, flags = {on_ground = ground ~= false}, pos = {x = x, y = y, z = z}})
    rawset(it, 'getMaterial', function() return id end)
    rawset(it, 'getMaterialIndex', function() return -1 end)
    W.items[id], W.value[it], W.wood[id], W.pos[it] = it, value, wood or false, {x = x, y = y, z = z}
    return it
end
function W.shop(id, kind, x, y, jobs)
    return W.put('Workshop', id, x - 1, y - 1, x + 1, y + 1, 5, {type = df.workshop_type[kind], jobs = jobs or {},
        profile = {max_level = 3000, min_level = 0, permitted_workers = {}}})
end
function W.at(x, y, z)
    for _, b in pairs(W.b) do if b.z == z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 then return b end end
end
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
function W.set(x, y, z, t) W.tiles[key(x, y, z)] = t end
local function tile(x, y, z)
    local t = W.tiles[key(x, y, z)] or {shape = 'WALL', material = 'STONE'}
    t.building = W.at(x, y, z) ~= nil
    return t
end
W.tile = tile
W.zones = {}
local B = {sweep_acting = function() return true end, level_areas = function() return {{x1 = 0, y1 = 0, x2 = 200, y2 = 200, z = 5}} end,
           inside_any = function(l, x, y, z) for _, a in ipairs(l) do if a.z == z and x >= a.x1 and x <= a.x2 and y >= a.y1 and y <= a.y2 then return true end end return false end,
           overlaps = function(a, b) return a.z == b.z and a.x1 <= b.x2 and b.x1 <= a.x2 and a.y1 <= b.y2 and b.y1 <= a.y2 end,
           natural_wall = function(t) return t ~= nil and t.shape == 'WALL' and not t.aquifer and not t.liquid and not t.feature
               and not t.warm and not t.outside and not t.designated and not t.building and t.material == 'STONE' end,
           tile_info = tile, walk_group = function(x) return x < 0 and 2 or 1 end, job_tiles = function() return W.jobs or {} end, zone_types = function() return {} end, dig_check_tiles = function() return W.deep end,
           load_projects = function() return {} end, open_projects = function() return W.open or {} end,
           project_areas = function(p) return {p.area} end, seed_stock = function() return {} end, current_season = function() return 0 end,
           farm_plot_list = function(_, _, all)
               assert(all == true)
               local l = {}
               for _, p in ipairs(W.plots) do if W.b[p.id] then l[#l + 1] = p end end
               return l
           end}
function B.qf_try(mode, cells, z, ax, ay, dry)
    table.insert(W.calls, mode .. ' ' .. cells[1].text .. ' x' .. #cells)
    if mode == 'dig' then for _, c in ipairs(cells) do W.set(ax + c.x, ay + c.y, z, {shape = 'WALL', material = 'STONE', designated = true}) end end
    if mode == 'place' then W.next = W.next + 1 W.put('Stockpile', W.next, ax, ay, ax + 2, ay + 2, z) end
    return true
end
function B.quickfort_apply(mode, cells, z, x, y, cmd) table.insert(W.calls, mode .. ' ' .. cells[1].text .. ' ' .. cmd) return {} end
local HF = {keeps_way = function() return true end}
function HF.stock_furniture()
    local out = {Table = {}, Chair = {}, Statue = {}}
    for id, kind in pairs(W.stock or {}) do
        local it = W.items[id]
        if it and it.flags.on_ground then table.insert(out[kind], {it = it, pos = W.pos[it]}) end
    end
    return out
end
local U = {abs_tick = function() return W.tick end, site_get = function(k, d) local v = W.site[k] return v and H.copy(v) or d end,
           site_put = function(k, v) W.site[k] = H.copy(v) return true end, item_free = function(it) return not it.flags.forbid and not it.flags.in_job end}
local dfhack = {
    job = {removeJob = function(j)
        for _, b in pairs(W.b) do for i = 1, 0, -1 do if b.jobs[i] == j then b.jobs = vec{} end end end
        return true end},
    buildings = {findAtTile = function(p) return W.at(p.x, p.y, p.z) end, containsTile = function(z, x, y) return not (W.round and x == z.x1 and y == z.y1) end,
        deconstruct = function(b)                       -- as DFHack: what stands gets a dwarf's job
            table.insert(W.calls, 'down ' .. b.id)
            b.jobs = vec{{job_type = df.job_type.DestroyBuilding}}
            return false
        end,
        constructBuilding = function(a)
            W.next = W.next + 1
            local it = a.items[1]
            it.flags.on_ground = false
            table.insert(W.calls, 'set ' .. K[a.type] .. ' ' .. it.id)
            return W.put(K[a.type], W.next, a.pos.x, a.pos.y, a.pos.x, a.pos.y, a.pos.z, {contained_items = vec{{item = it, use_mode = 2}}}, false)
        end},
    items = {getValue = function(it) return W.value[it] end},
    maps = {canWalkBetween = function() return true end},
    matinfo = {decode = function(m) return {material = {flags = {WOOD = W.wood[m], STRUCTURAL_PLANT_MAT = false}}} end},
    units = {getCitizens = function() local l = {} for i = 1, W.citizens do l[i] = i end return l end}}
-- the dwarves: every job of taking down done, every new piece built
function W.work()
    for id, b in pairs(W.b) do
        local j = b.jobs[0] or b.jobs[1]
        if j and j.job_type == df.job_type.DestroyBuilding then
            for _, ci in ip(b.contained_items) do ci.item.flags.on_ground = true end
            W.b[id] = nil
        else W.stage[id] = 1 end
    end
    for k, t in pairs(W.tiles) do if t.designated then W.tiles[k] = {shape = 'FLOOR', material = 'STONE'} end end
end
local env = setmetatable({ipairs = ip, df = df, dfhack = dfhack, xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end}, {__index = _G})
env.reqscript = function(n)
    if n == 'ai-util' then return U elseif n == 'ai-builder' then return B elseif n == 'ai-homes' then return HF
    elseif n == 'ai-feat-homes' then return {unquiet = function() return W.why end} end
    error('no ' .. n)
end
assert(load(src, 'ai-feat-renewal', 't', env))()
W.env, W.B, W.dfhack = env, B, dfhack
function W.n_jobs(b) return #b.jobs end
return W
"""

if LuaRuntime:
    from strict_fakes import install

    SRC = (ROOT / "lua" / "ai-feat-renewal.lua").read_text(encoding="utf-8")
    lua = LuaRuntime(unpack_returned_tuples=True)
    COPY = lua.execute("""local H = {}
        function H.copy(v) if type(v) ~= 'table' then return v end local o = {} for k, x in pairs(v) do o[k] = H.copy(x) end return o end
        return H""")
    strict = install(lua, COPY)
    new_world = lua.execute("return function(...) return assert(load(select(1, ...), 'world', 't'))(select(2, ...)) end")

    def py(v):
        if hasattr(v, "items") and not isinstance(v, dict):
            d = {k: py(x) for k, x in v.items()}
            return [d[i] for i in range(1, len(d) + 1)] if d and set(d) == set(range(1, len(d) + 1)) else d
        return v

    def world(code=""):
        w = new_world(WORLD, SRC, COPY, strict)
        lua.execute("local W = ...; " + code, w)
        return w

    def days(w, n, work=True):
        seen = []
        for _i in range(n):
            w.tick += DAY
            r = py(w.env.report())
            assert not r.get("errors"), r["errors"]
            assert not (r.get("now") or {}).get("error"), r["now"]
            seen.append(r)
            if work:
                w.work()
        return seen

    def go(w, kind, limit=250, **kw):
        a = py(w.env.begin(lua.table_from({"kind": kind, **kw})))
        assert a["ok"] is True, a
        for r in days(w, limit):
            if "now" not in r:
                return a, r["past"][-1]
        raise AssertionError(("never ended", r))

    def calls(w):
        out = list(w.calls.values())
        w.calls = lua.table()
        return out

    def refused(w, kind, **kw):
        a = py(w.env.begin(lua.table_from({"kind": kind, **kw})))
        assert a["ok"] is False, a
        return a["error"]

    FIELDS = """for i = 1, 5 do
        local dead = i <= 3
        W.put('FarmPlot', i, 10 * i, 10, 10 * i + 2, 12, 9)
        W.plots[i] = {id = i, tiles = dead and 9 or 20, dead = dead or nil, underground = i == 5, crops = {'', '', '', dead and '' or 'PLUMP'}}
    end"""

    @test("fields: bare a whole year, looked at again and again, before they may go; then all at once, and the ground is shut")
    def _():
        w = world(FIELDS)
        assert not any((r.get("can") or {}).get("fields") for r in days(w, 330))
        assert days(w, 12)[-1]["can"]["fields"]["n"] == 3
        a, p = go(w, "fields")
        assert a["what"] == "3 bare fields" and p["ok"] and p["became"] == "open ground again", p
        assert calls(w) == ["down 1", "down 2", "down 3"]
        assert len(py(w.env.shut_fields())) == 3 and w.b[4] and w.b[5]
        assert "nothing there" in refused(w, "fields")

    @test("fields: a season without seeds is not dead ground; none go while the living ones don't make up for them")
    def _():
        w = world(FIELDS)
        days(w, 200)
        w.plots[1].dead = None                                  # seeds came
        days(w, 6)
        w.plots[1].dead = True
        days(w, 150)
        assert days(w, 3)[-1]["can"]["fields"]["n"] == 2        # the first one's year began again
        w = world(FIELDS + " W.plots[4].tiles = 1; W.plots[5].tiles = 1")
        assert not days(w, 400)[-1]["can"]
        w = world(FIELDS + " W.plots[4].dead = true; W.b[4].name = 'mine'")       # no living one above ground is left
        assert not days(w, 400)[-1]["can"]

    @test("the farm search leaves the shut ground out (ai-builder-farms); nothing shut: as before")
    def _():
        src = ((ROOT / "lua" / "ai-builder-farms.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua" / "ai-builder-farms-crops.lua").read_text(encoding="utf-8"))
        a, b = src.index("function find_farm_spots"), src.index("SOIL_RADIUS = 30")
        env = lua.execute("""local src = ...
            local env = setmetatable({FARM_SCAN_MARGIN = 5, FARM_SCAN_LEVELS = 9, FARM_MAX_SIDE = 3, FARM_MIN_SIDE = 2,
                FARM_SEARCH_SECONDS = 5, FARM_GRASS = {}, SHUT = {}}, {__index = _G})
            env.fort_scan_area = function() return {groups = {[1] = true}, levels = {{z = 9}}, x1 = 1, y1 = 1, x2 = 6, y2 = 3} end
            env.floor_material = function() return 'SOIL' end
            env.tile_info = function() return {shape = 'FLOOR', material = 'SOIL', subterranean = true} end
            env.inside_any = function(l, x, y, z) for _, a in ipairs(l) do if x >= a.x1 and x <= a.x2 and y >= a.y1 and y <= a.y2 and z == a.z then return true end end return false end
            env.walk_group = function() return 1 end
            env.tile_taken = function() return false end
            env.reqscript = function(n) assert(n == 'ai-feat-renewal') return {shut_fields = function() return env.SHUT end} end
            assert(load(src, 'farms', 't', env))()
            return env""", src[a:b])
        spots = lambda: [(s["x"], s["y"]) for s in py(env.find_farm_spots(9, lua.table())[0])]
        assert spots() == [(1, 1)]
        env.SHUT = lua.eval("{{x1 = 1, y1 = 1, x2 = 3, y2 = 3, z = 9}}")
        assert spots() == [(4, 1)]

    HALL = """
    W.ZONE_DINING_HALL = {strict_zone(W, 50, 20, 20, 29, 24)}
    for x = 20, 29 do for y = 20, 24 do W.set(x, y, 5, {shape = 'FLOOR', material = 'STONE'}) end end
    """
    COPY.zone = lua.execute("""local strict = ... ; return function(W, id, x1, y1, x2, y2)
        local z = strict('building_civzonest', {id = id, x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = 5, assigned_unit_id = -1})
        rawset(z, 'spec_sub_flag', {active = true}) return z end""", strict)
    HALL = HALL.replace("strict_zone", "HX.zone")

    def hall(code=""):
        w = new_world(WORLD, SRC, COPY, strict)
        lua.execute("local W, HX = ...; " + HALL + code, w, COPY)
        return w

    SEATS = """
    for i = 1, 5 do
        local it = W.item(100 + i, 5, true, 20 + i, 21, 5, false)
        W.put(i % 2 == 0 and 'Chair' or 'Table', 200 + i, 20 + i, 21, 20 + i, 21, 5, {contained_items = W.vec{{item = it, use_mode = 2}}})
    end
    W.stock = {}
    for i = 1, 6 do W.item(300 + i, 40, false, 5, 5, 5) W.stock[300 + i] = i % 2 == 0 and 'Chair' or 'Table' end
    """

    @test("furniture: two at a time, each new piece where the old one stood, wood for stone; the hall once only")
    def _():
        w = hall(SEATS)
        a = py(w.env.begin(lua.table_from({"kind": "furniture"})))
        assert a["ok"] and a["n"] == 5, a
        most = 0
        for _i in range(40):
            r = days(w, 1, work=False)[0]
            out = sum(1 for i in range(1, 6) if not w.at(20 + i, 21, 5) or w.n_jobs(w.at(20 + i, 21, 5))
                      or w.stage[w.at(20 + i, 21, 5).id] == 0)
            most = max(most, out)
            w.work()
            if "now" not in r:
                break
        assert most == 2 and r["past"][-1]["became"] == "5 finer pieces stand in their place", (most, r)
        assert all(w.at(20 + i, 21, 5).contained_items[0]["item"].id > 300 for i in range(1, 6))
        assert "nothing there" in refused(w, "furniture")

    @test("furniture: the better piece taken away meanwhile: the old one goes back, no seat is lost")
    def _():
        w = hall(SEATS)
        assert w.env.begin(lua.table_from({"kind": "furniture"})).ok
        days(w, 1)                                                     # two are down
        for i in range(301, 307):
            w["items"][i].flags.in_job = True
        r = days(w, 12)[-1]
        assert "now" not in r and r["past"][-1]["ok"] is False, r
        assert all(w.at(20 + i, 21, 5).contained_items[0]["item"].id < 200 for i in range(1, 6))

    @test("furniture: a timbered fort keeps its wood; an artifact, a named piece, a noble's room are never touched")
    def _():
        assert "nothing there" in refused(hall(SEATS + " for i = 301, 306 do W.value[W.items[i]] = 9 end"), "furniture", wood_ok=True)
        assert "nothing there" in refused(hall(SEATS + " for i = 101, 103 do W.items[i].flags.artifact = true end"), "furniture")
        assert "nothing there" in refused(hall(SEATS + " for i = 201, 203 do W.b[i].name = 'mine' end"), "furniture")
        assert "nothing there" in refused(hall(SEATS + " W.ZONE_DINING_HALL[1].assigned_unit_id = 7"), "furniture")

    SHOPS = """for i = 1, 4 do W.shop(i, 'Craftsdwarfs', 10 * i, 40, i == 2 and {{job_type = 3}} or nil) end
    for i = 1, 4 do for x = -1, 1 do for y = -1, 1 do W.set(10 * i + x, 40 + y, 5, {shape = 'FLOOR', material = 'STONE'}) end end end"""

    @test("workshop: the first of four, idle a month: emptied, taken down, a named statue in its place; the others stay")
    def _():
        w = world(SHOPS + " W.item(70, 50, false, 1, 1, 5) W.stock = {[70] = 'Statue'}")
        assert not days(w, 27)[-1]["can"]
        assert days(w, 6)[-1]["can"]["workshop"]["what"] == "the first craft shop"
        lua.execute("local W = ...; W.item(80, 1, false, 10, 40, 5, false) "
                    "W.b[1].contained_items = W.vec{{item = W.items[80], use_mode = 0}}", w)
        a = py(w.env.begin(lua.table_from({"kind": "workshop"})))
        assert a["ok"] and a["became"] == "the Crafters' Memorial", a
        days(w, 5)
        assert calls(w) == []                                          # goods still lie in it
        lua.execute("local W = ...; W.b[1].contained_items = W.vec{}", w)
        r = days(w, 10)[-1]
        assert calls(w) == ["down 1", "set Statue 70"] and r["past"][-1]["became"] == "the Crafters' Memorial", r
        assert w.at(10, 40, 5).name == "the Crafters' Memorial" and all(w.b[i] for i in (2, 3, 4))
        assert not days(w, 60)[-1]["can"]                              # three are left, the second is now the first: never again

    @test("workshop: still in use, or needed after all: kept as it was; no statue: a small store")
    def _():
        w = world(SHOPS)
        days(w, 33)
        assert w.env.begin(lua.table_from({"kind": "workshop"})).ok
        lua.execute("local W = ...; W.b[1].jobs = {{job_type = 3}}", w)
        r = days(w, 35)[-1]
        assert r["past"][-1]["ok"] is False and "in use" in r["past"][-1]["became"] and w.b[1] and calls(w) == [], r
        w = world(SHOPS)
        days(w, 33)
        _a, p = go(w, "workshop")
        assert p["became"] == "a store for furniture" and calls(w) == ["down 1", "place u(3x3) x1"], p
        w = world(SHOPS)
        days(w, 33)
        assert w.env.begin(lua.table_from({"kind": "workshop"})).ok
        w.b[3] = w.b[4] = None
        assert "needs it" in days(w, 1)[-1]["past"][-1]["became"] and w.b[1]

    BIG = " W.stock = {} for i = 1, 6 do W.item(300 + i, 40, false, 5, 5, 5) W.stock[300 + i] = i % 2 == 0 and 'Chair' or 'Table' end"

    @test("hall: one strip of solid rock along its long side, dug, made a hall, set with what is in store; once")
    def _():
        w = hall(BIG)
        a, p = go(w, "hall")
        got = calls(w)
        assert a["n"] == 30 and p["became"] == "30 tiles larger", (a, p)
        assert got[:2] == ["dig d x30", "zone h(10x3) x1"] and sorted(c.split()[1] for c in got[2:]) == ["Chair"] * 3 + ["Table"] * 3, got
        for x in range(20, 30):
            assert w.tile(x, 17, 5).shape == "FLOOR" and w.tile(x, 16, 5).shape == "WALL"
        zone = lambda **k: lua.table_from({"x1": 20, "y1": 17, "x2": 29, "y2": 19, "z": 5, **k})
        assert w.env.is_strip(zone()) and not w.env.is_strip(zone(y2=24))        # (w1-clash: no noble's own)
        assert "nothing there" in refused(w, "hall")

    @test("hall: never toward water, a cavern, the sky, warm rock, another room, a level being dug, deep danger; large enough: never")
    def _():
        ring = " W.set(24, 25 + 4, 5, {shape = 'FLOOR'}) W.set(17 - 1, 22, 5, {shape = 'FLOOR'}) W.set(34, 22, 5, {shape = 'FLOOR'})"
        for t in ("liquid = true", "aquifer = true", "feature = true", "outside = true", "warm = true"):
            w = hall(BIG + ring + f" W.set(22, 15, 5, {{shape = 'WALL', material = 'STONE', {t}}})")
            assert "nothing there" in refused(w, "hall"), t
        assert "nothing there" in refused(hall(BIG + ring + " W.set(22, 15, 5, {shape = 'FLOOR', material = 'STONE'})"), "hall")
        assert "nothing there" in refused(hall(BIG + ring + " W.set(22, 18, 6, {shape = 'FLOOR', liquid = true})"), "hall")
        assert "nothing there" in refused(hall(BIG + ring + " W.open = {{area = {x1 = 22, y1 = 10, x2 = 25, y2 = 16, z = 5}}}"), "hall")
        assert "nothing there" in refused(hall(BIG + " W.deep = 'the underworld'"), "hall")
        assert "nothing there" in refused(hall(BIG + " W.citizens = 45"), "hall")
        assert w.env.begin and hall(BIG + ring).env.begin(lua.table_from({"kind": "hall"})).ok        # (the one side left)

    @test("hall: one that is no whole rectangle is left alone")
    def _():
        assert "nothing there" in refused(hall(BIG + " W.round = true"), "hall")

    @test("hall: damp rock shows while it is dug: the rest stays rock, the marks are taken off, said")
    def _():
        w = hall(BIG)
        assert w.env.begin(lua.table_from({"kind": "hall"})).ok
        days(w, 1, work=False)
        lua.execute("local W = ...; W.set(22, 18, 5, {shape = 'WALL', material = 'STONE', aquifer = true})", w)
        r = days(w, 1)[0]
        assert r["past"][-1]["ok"] is False and calls(w) == ["dig d x30", "dig d(10x3) undo"], r

    @test("hall: a mark the game took back (damp or warm rock shown) is never made again; one a miner works on is no such")
    def _():
        w = hall(BIG)
        assert w.env.begin(lua.table_from({"kind": "hall"})).ok
        days(w, 1, work=False)
        lua.execute("local W = ...; W.set(22, 18, 5, {shape = 'WALL', material = 'STONE'}) W.jobs = {['22,18,5'] = {}}", w)
        assert "now" in days(w, 1, work=False)[0]
        w.jobs = None
        r = days(w, 1, work=False)[0]
        assert r["past"][-1]["ok"] is False and calls(w) == ["dig d x30", "dig d(10x3) undo"], r

    @test("hall: water or magma on the dug floor, warm rock above or beside: no hall is made of it")
    def _():
        for x, y, z, t in ((22, 18, 5, "shape = 'FLOOR', liquid = true"), (22, 18, 6, "shape = 'WALL', warm = true"),
                           (22, 16, 5, "shape = 'WALL', warm = true"), (19, 17, 5, "shape = 'WALL', aquifer = true")):
            w = hall(BIG)
            assert w.env.begin(lua.table_from({"kind": "hall"})).ok
            days(w, 1)
            lua.execute(f"local W = ...; W.set({x}, {y}, {z}, {{material = 'STONE', {t}}})", w)
            r = days(w, 1)[0]
            assert r["past"][-1]["ok"] is False and not any(c.startswith(("zone", "set")) for c in calls(w)), (t, r)

    @test("workshop: nobody comes to take it down, or it is called off: kept, the job gone, the next renewal free to begin")
    def _():
        w = world(SHOPS)
        days(w, 33)
        assert w.env.begin(lua.table_from({"kind": "workshop"})).ok
        r = days(w, 114, work=False)[-1]
        assert "now" not in r and "nobody" in r["past"][-1]["became"] and w.n_jobs(w.b[1]) == 0, r
        w = world(SHOPS)
        days(w, 33)
        assert w.env.begin(lua.table_from({"kind": "workshop"})).ok
        days(w, 1, work=False)
        w.b[1].jobs = lua.table()
        r = days(w, 1, work=False)[0]
        assert "called off" in r["past"][-1]["became"] and calls(w) == ["down 1"], r

    @test("furniture: old and new both taken: any piece there is after a week, and an old piece put back is no finer one")
    def _():
        w = hall(SEATS)
        assert w.env.begin(lua.table_from({"kind": "furniture"})).ok
        days(w, 1)
        for i in [*range(301, 307), *range(101, 106)]:
            w["items"][i].flags.in_job = True
        days(w, 6)
        assert not [c for c in calls(w) if c.startswith("build")]
        days(w, 3)
        assert [c for c in calls(w) if c.startswith("build")][:2] == ["build t x1", "build c x1"]
        w = hall(SEATS)                                                # the game refuses the new ones
        lua.execute("""local W = ...; local f = W.dfhack.buildings.constructBuilding
            W.dfhack.buildings.constructBuilding = function(a) if a.items[1].id > 300 then error('no') end return f(a) end""", w)
        _a, p = go(w, "furniture")
        assert p["ok"] is False, p

    @test("furniture: what only a timbered fort would call finer is said to be so")
    def _():
        w = hall(SEATS + " for i = 101, 105 do W.wood[i] = false end for i = 301, 306 do W.wood[i] = true end")
        assert days(w, 1)[0]["can"]["furniture"]["wood_only"] is True
        assert "wood_only" not in days(hall(SEATS), 1)[0]["can"]["furniture"]

    @test("fields: seeds have come since it was agreed: nothing is taken down, a job given is taken back, the ground not shut")
    def _():
        w = world(FIELDS)
        days(w, 342)
        assert w.env.begin(lua.table_from({"kind": "fields"})).ok
        days(w, 1, work=False)
        assert calls(w) == ["down 1", "down 2", "down 3"]
        lua.execute("local W = ...; W.plots[1].dead = nil W.plots[1].crops = {'PLUMP', '', '', ''}", w)
        r = days(w, 1, work=False)[0]
        assert r["past"][-1]["ok"] is False and not py(w.env.shut_fields()), r
        assert all(w.b[i] and w.n_jobs(w.b[i]) == 0 for i in (1, 2, 3)) and calls(w) == []

    @test("workshop: the others kept for a master or going too are no stand-ins, before or while it goes")
    def _():
        shut = " W.b[3].profile.max_level = 5 W.b[4].jobs = {{job_type = 1}}"
        assert not days(world(SHOPS + shut), 40, work=False)[-1]["can"]
        w = world(SHOPS)
        days(w, 33)
        assert w.env.begin(lua.table_from({"kind": "workshop"})).ok
        days(w, 1, work=False)
        lua.execute("local W = ...;" + shut, w)
        r = days(w, 1, work=False)[0]
        assert "needs it" in r["past"][-1]["became"] and w.n_jobs(w.b[1]) == 0, r
        busy = " W.b[3].jobs = {{job_type = 3}} W.b[4].profile.max_level = 5"       # the idle one is no one's
        assert not days(world(SHOPS + " W.shop(5, 'Craftsdwarfs', 60, 40, {{job_type = 3}})" + busy), 40)[-1]["can"]

    @test("hall: another work opens the rock round it, before the first mark or while it is dug: it stops")
    def _():
        for before in (True, False):
            w = hall(BIG)
            assert w.env.begin(lua.table_from({"kind": "hall"})).ok
            if not before:
                days(w, 1, work=False)
            w.set(24, 15, 5, lua.table_from({"shape": "FLOOR", "material": "STONE"}))
            r = days(w, 1, work=False)[0]
            assert r["past"][-1]["ok"] is False and ("dig d x30" in calls(w)) is not before, r

    @test("hall: nothing in store when it is dug: set when there is, not called furnished before")
    def _():
        w = hall(BIG)
        assert w.env.begin(lua.table_from({"kind": "hall"})).ok
        stock, w.stock = w.stock, lua.table()
        assert "now" in days(w, 20)[-1]
        w.stock = stock
        r = days(w, 5)[-1]
        assert r["past"][-1]["became"] == "30 tiles larger" and sum(c.startswith("set") for c in calls(w)) == 6, r

    @test("furniture: what lies behind a shut way is not counted on")
    def _():
        w = hall(SEATS + " for i = 301, 306 do W.pos[W.items[i]].x = -5 end")
        assert "nothing there" in refused(w, "furniture")

    @test("DFHack's constructBuilding is asked for by its require (it is nil in the game without)")
    def _():
        assert "require('dfhack.buildings')" in SRC

    @test("one at a time, three a year whoever asks; danger or a halted AI: nothing begun, the work waits; dry runs change nothing")
    def _():
        w = hall(SEATS + BIG)
        assert w.env.begin(lua.table_from({"kind": "hall", "dry_run": True})).dry_run
        assert not py(w.site) and calls(w) == []
        w.why = "the alarm is up"
        assert refused(w, "hall") == "the alarm is up"
        w.why = None
        assert w.env.begin(lua.table_from({"kind": "hall"})).ok
        assert "under way" in refused(w, "furniture")
        w.why = "the alarm is up"
        assert days(w, 5)[-1]["now"]["waits"] == "the alarm is up" and calls(w) == []
        w.why = None
        days(w, 30)
        w.site["ai-overseer/renewal"].past = lua.eval("{{n = 1, begun = 253}, {n = 2, begun = 253}, {n = 3, begun = 253}}")
        assert "3 renewals this year" in refused(w, "furniture")

    @test("switched off: nothing looked for nor begun, one under way goes on to its end; on, looked for afresh")
    def _():
        w = world(FIELDS)
        days(w, 342)
        assert py(w.env.begin(lua.table_from({"kind": "fields"})))["ok"]
        off = py(w.env.switch(lua.table_from({"on": False})))
        assert off["ok"] is True
        seen = days(w, 250)
        assert "now" in seen[0] and "now" not in seen[-1] and seen[-1]["past"][-1]["ok"] is True, "left half done"
        assert all(r["off"] is True and not r["can"] for r in seen)
        assert "switched off" in refused(w, "fields")
        real = w.env.survey
        lua.execute("local W = ...; W.env.survey = function() error('looked') end", w)
        days(w, 20)
        assert "on = true or false" in py(w.env.switch(lua.table_from({})))["error"]
        assert py(w.env.switch(lua.table_from({"on": True, "dry_run": True})))["ok"] and py(w.env.report()).get("off") is True
        w.env.survey = real
        w = world(FIELDS)
        days(w, 342)
        w.env.switch(lua.table_from({"on": False}))
        assert not any(r["can"] for r in days(w, 10))
        w.env.switch(lua.table_from({"on": True}))
        assert not any(r["can"].get("fields") for r in days(w, 300) if r["can"]), "a year seen bare, not a year unseen"
        assert days(w, 45)[-1]["can"]["fields"]["n"] == 3


if __name__ == "__main__":
    finish()
