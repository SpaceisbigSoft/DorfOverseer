"""C4 placement through the existing slab builder and project layouts."""
from types import SimpleNamespace

from test_item7_memorials import LUA, ROOMS_FAKE_MIN, LuaRuntime, finish, need_lua, test
from planner_core import Proposal
from planner_memorial_row import offer, placements
from embark_world import Embark


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    rooms = (LUA / "ai-builder-rooms.lua").read_text(encoding="utf-8")
    module = LUA / "ai-memorial-row.lua"
    env, w = lua.execute(ROOMS_FAKE_MIN, rooms)
    lua.execute(r"""
        local e, w, src = ...
        local function key(x,y) return x .. ':' .. y end
        local floor, taken, figures, units, incidents = {}, {}, {}, {}, {}
        w.floor, w.taken = floor, taken
        w.put = function(x,y) floor[key(x,y)] = true end
        w.person = function(hf, tick, ghost, soldier)
            local u = {id = hf + 100, hist_figure_id = hf, race = 1, civ_id = 10,
                       counters = {death_id = hf}, ghost = ghost, military = {squad_id = soldier and 7 or -1}}
            table.insert(w.units, u)
            figures[hf], units[u.id] = {unit_id = u.id, entity_links = {}}, u
            incidents[hf] = {victim = u.id, event_year = 250, event_time = tick}
        end
        e.df.historical_figure = {find = function(id) return figures[id] end}
        e.df.unit = {find = function(id) return units[id] end}
        e.df.incident = {find = function(id) return incidents[id] end}
        e.df.global.plotinfo.group_id = 12
        e.df.histfig_entity_link_squadst = {is_instance = function(_, l) return l.kind == 'squad' end}
        e.df.histfig_entity_link_former_squadst = {is_instance = function(_, l) return l.kind == 'former' end}
        w.squad_link = function(hf, sid, first, last)
            table.insert(figures[hf].entity_links, {kind = last and 'former' or 'squad',
                         entity_id = 12, squad_id = sid, start_year = first, end_year = last})
        end
        e.df.job_type = {EngraveSlab = 1}
        e.df.global.world.manager_orders = {all = {}}
        w.order = function(hf)
            table.insert(e.df.global.world.manager_orders.all, {job_type = 1, specdata = {hist_figure_id = hf}})
        end
        e.df.tile_traffic = {High = 2}
        e.dfhack.maps = {canWalkBetween = function(from, to) return from.x ~= -1 end,
                         getTileFlags = function() return {traffic = 0} end}
        e.dfhack.items.getPosition = function(it) return it.unreachable and -1 or 22, 30, 55 end
        e.dfhack.buildings = {
            findAtTile = function() return nil end,
            checkFreeTiles = function() return true end,
            constructBuilding = function(spec)
                local it, p = spec.items[1], spec.pos
                assert(not taken[key(p.x,p.y)])
                taken[key(p.x,p.y)] = it.topic
                it.flags.in_job = true
                w.site(it.id + 1000, it)
                local b = w.sbld[#w.sbld]
                b.centerx, b.centery, b.z = p.x, p.y, p.z
                return {}
            end,
        }
        e.tile_info = function(x,y,z)
            local f = floor[key(x,y)]
            return {shape = f and 'FLOOR' or 'WALL', building = taken[key(x,y)] ~= nil, liquid = f == 'wet'}
        end
        e.tile_taken = function(x,y,z) return taken[key(x,y)] ~= nil end
        w.data = {list = {}, old_areas = {}}
        e.projects_read_only = function() return w.data end
        local other = e.df.global.world.buildings.other
        other.ZONE_MEETING_HALL = {{id = 5}}
        e.zone_area = function() return {x1 = 40, x2 = 42, y1 = 40, y2 = 42, z = 55, has = function() return true end} end
        for y = 40,42 do for x = 40,42 do w.put(x,y) end end
        local function reload()
            return src and assert(load(src, 'memorial-row', 't', e))() or nil
        end
        local row = reload()
        w.reload = function() row = reload() end
        e.reqscript = function(name)
            if name == 'ai-memorial-row' then return row end
            if name == 'ai-military' then return {fort_squad = function(id) return id == 7 end, barracks_report = function() return {} end} end
            error(name)
        end
        w.hall = function(kind, y, id)
            for x = 20,30 do w.put(x,y) end
            for _, x in ipairs({22,24,26,28}) do w.put(x,y+1) end
            local p = {id = id, kind = kind, phase = 'done', z = 55, anchor = {x = 20,y = y},
                       stair = {x = 20,y = y}, summary = {memorial_recesses = {{x=2,y=1},{x=4,y=1},{x=6,y=1},{x=8,y=1}}}}
            table.insert(w.data.list, p)
            return p
        end
    """, env, w, module.read_text(encoding="utf-8") if module.exists() else None)
    return lua, env, w


@test("C4: a later ghost goes up now in the second recess, then the delayed older slab fills the first across reload")
def _():
    if not need_lua():
        return
    lua, env, w = world()
    row = w.hall("tombs", 30, 1)
    w.person(10, 100, False, False)
    w.person(20, 200, True, False)
    old = w.slab(90, 10, lua.table_from({"in_job": True}))
    w.slab(25, 20)
    mode = lua.table_from({"piety": True})
    result = env.place_slabs(1, False, mode)
    later = result.placed[1]
    assert (later.hf, later.x, later.y) == (20, 24, 31), (later.hf, later.x, later.y)
    w.data.list[1] = None
    w.data.old_areas[1] = lua.table_from({"memorial_project": row})
    w.reload()
    old.flags.in_job = False
    earlier = env.place_slabs(1, False, mode).placed[1]
    assert (earlier.hf, earlier.x, earlier.y) == (10, 22, 31)


@test("C4: an older engraving order reserves its space before the slab exists; dry-run changes no ground")
def _():
    if not need_lua():
        return
    lua, env, w = world()
    w.hall("tombs", 30, 1)
    w.person(10, 100, False, False)
    w.person(20, 200, False, False)
    w.order(10)
    w.slab(25, 20)
    mode = lua.table_from({"piety": True})
    assert env.place_slabs(1, True, mode).dry_run and not list(w.taken.keys())
    assert env.place_slabs(1, False, mode).placed[1].x == 24


@test("C4: ghost urgency still wins the call; Piety and Militarism use distinct rows")
def _():
    if not need_lua():
        return
    lua, env, w = world()
    w.hall("tombs", 30, 1)
    w.hall("barracks", 50, 2)
    w.person(10, 100, False, True)
    w.person(20, 100, True, True)
    w.person(30, 50, False, False)
    w.slab(34, 10)
    w.slab(35, 20)
    w.slab(36, 30)
    mode = lua.table_from({"piety": True, "military": True})
    first = env.place_slabs(1, False, mode).placed[1]
    assert (first.hf, first.x, first.y, first.ghost) == (20, 24, 51, True)
    rest = env.place_slabs(2, False, mode).placed
    assert [(p.hf, p.x, p.y) for p in rest.values()] == [(10, 22, 51), (30, 22, 31)]


@test("C4: removed squads use death-year membership and keep civilians out of the drill row")
def _():
    if not need_lua():
        return
    lua, env, w = world()
    w.hall("tombs", 30, 1)
    w.hall("barracks", 50, 2)
    for hf in (10, 20, 30, 40):
        w.person(hf, hf, False, hf == 30)
        w.slab(100 + hf, hf)
    w.squad_link(10, 99, 248, 251)  # the removed squad is absent from fort_squad
    w.squad_link(20, 99, 247, 249)  # already a civilian at death
    w.squad_link(30, 7, 251, None)  # a later unit assignment cannot change the death
    w.squad_link(40, 99, 248, 250)  # the year alone does not order discharge and death
    mode = lua.table_from({"piety": True, "military": True})
    got = env.place_slabs(4, False, mode).placed
    assert {p.hf: (p.x, p.y) for p in got.values()} == {10: (22, 51), 20: (22, 31), 30: (24, 31), 40: (26, 31)}


@test("C4: an ambiguous squad record or unavailable drill hall keeps the legacy slab placement")
def _():
    if not need_lua():
        return
    for end_year in (250, 251):
        lua, env, w = world()
        if end_year == 250:
            w.hall("barracks", 50, 2)
        w.person(10, 100, False, False)
        w.squad_link(10, 99, 248, end_year)
        w.slab(90, 10)
        got = env.place_slabs(1, False, lua.table_from({"military": True})).placed[1]
        assert (got.x, got.y) == (41, 40)


@test("C4: the shrine approach, the through lane, and a flooded recess stay clear")
def _():
    if not need_lua():
        return
    lua, env, w = world()
    p = w.hall("tombs", 30, 1)
    w.floor["22:31"] = "wet"
    w.put(26, 32)
    w.data.list[2] = lua.eval("""{id=2, kind='temple', phase='done', z=55, stair={x=26,y=30},
                               anchor={x=26,y=33}, summary={shrine_role='home'}, links={{x=0,y=-2},{x=0,y=-1}}}""")
    for hf in range(10, 50, 10):
        w.person(hf, hf, False, False)
        w.slab(hf + 100, hf)
    placed = env.place_slabs(4, False, lua.table_from({"piety": True})).placed
    assert len(placed) == 4
    assert w.taken["24:31"] and w.taken["28:31"]
    assert not any(w.taken[k] for k in ["22:31", "26:31", "26:32", *(f"{x}:30" for x in range(20, 31))])
    assert p.summary.memorial_recesses[3].x == 6


@test("C4: placement preserves action identity, and off or old reports retain existing actions")
def _():
    base = [
        {"type": "place_slabs", "max": 1},
        {"type": "entomb_dead", "max": 2},
        {"type": "start_project", "kind": "tombs"},
        {"type": "start_project", "kind": "barracks"},
        {"type": "engrave_memorials", "max": 1},
    ]
    for piety, military, on, report, fields in [
        (40, 50, False, {"recesses_planned": 0}, [None] * 5),
        (39, 49, True, {"recesses_planned": 0}, [None] * 5),
        (40, 50, True, {}, [None] * 5),
        (40, 50, True, {"recesses_planned": 0},
         [{"piety": True, "military": True}, True, True, True, None]),
    ]:
        props = [Proposal("test", action.copy(), "", 3) for action in base]
        actions = [p.action for p in props]
        ctx = SimpleNamespace(cfg={"memorial_row_on": on}, traits={"piety": piety, "militarism": military})
        placements({"memorial_rows": report}, ctx, props, [])
        assert all(p.action is action for p, action in zip(props, actions))
        assert [p.action.get("memorial_row") for p in props] == fields
        assert [{k: v for k, v in p.action.items() if k != "memorial_row"} for p in props] == base
    if not need_lua():
        return
    _, env, w = world()
    w.hall("tombs", 30, 1)
    w.person(10, 100, False, False)
    w.slab(90, 10)
    first = env.place_slabs(1, False).placed[1]
    assert (first.x, first.y) == (41, 40)


@test("C4: a furnished tomb layout provides real pockets and retains their coordinates when turned")
def _():
    if not need_lua():
        return
    embark = Embark("flat")
    _, env, w = world()
    layouts = embark.mod("ai-layouts")
    params = embark.lua.table_from({"coffins": 8, "memorial_row": True})
    params.style = embark.lua.table_from({"orient": 2})
    lay = layouts.make("tombs", params)
    assert len(lay.summary.memorial_recesses) >= 3
    assert lay.build[1].x < 0  # the whole plan was turned
    for x, col in lay.tiles.items():
        for y in col.keys():
            w.put(x + 60, y + 60)
    for c in lay.build.values():
        w.taken[f"{c.x + 60}:{c.y + 60}"] = -1
    p = w.hall("tombs", 30, 1)
    p.anchor.x, p.anchor.y = 60, 60
    for i, c in lay.summary.memorial_recesses.items():
        p.summary.memorial_recesses[i] = env.xyz2pos(c.x, c.y, 55)
    w.person(10, 100, False, False)
    w.slab(90, 10)
    mode = env.xyz2pos(0, 0, 55)
    mode.piety = True
    got = env.place_slabs(1, False, mode).placed[1]
    assert (got.x, got.y) == (60 + lay.summary.memorial_recesses[1].x, 60 + lay.summary.memorial_recesses[1].y)


@test("C4: hallway floor composition moves the recess records and their dig tiles together")
def _():
    if not need_lua():
        return
    e = Embark("flat")
    layouts, units = e.mod("ai-layouts"), e.mod("ai-floorunits")
    e.lua.execute(r"""
        local L, U = ...
        local base = L.make('tombs', {coffins=8, memorial_row=true})
        local u, info = U.cut(base)
        assert(u and #u == 1 and #u[1].memorial_recesses == #base.summary.memorial_recesses)
        local transform = U.xf(0, -1, 1, 0, 30, 40)
        local composed = U.compose(u, info, {puts={{unit=1,T=transform}}})
        local row = composed.summary.memorial_recesses
        assert(#row == #u[1].memorial_recesses)
        for i, c in ipairs(u[1].memorial_recesses) do
            local x, y = 30-c.y, 40+c.x
            assert(row[i].x == x and row[i].y == y and composed.tiles[x][y])
        end
    """, layouts, units)


@test("C4: named coffins use incident order over corpse order or distance, and preview keeps ownership untouched")
def _():
    if not need_lua():
        return
    lua, env, w = world()
    w.person(3, 30, False, False)
    w.person(5, 50, False, False)
    w.person(10, 100, False, False)
    w.person(20, 200, False, False)
    lua.execute(r"""
        local E, W, src = ...
        local zone_cells = {{x=2,y=1,text='T{citizens=true}'},{x=4,y=1,text='T{citizens=true}'}}
        local p = W.hall('tombs', 30, 1)
        p.cells = {zone = zone_cells}
        local function tomb(id, x, has_coffin)
            local c = {centerx=x, centery=31, z=55, contained_items={}}
            function c:getType() return 'Coffin' end
            function c:getBuildStage() return 1 end
            c.getMaxBuildStage = c.getBuildStage
            return {id=id, x1=x, x2=x, y1=31, y2=31, z=55, assigned_unit_id=-1,
                    zone_settings={tomb={flags={}}}, contained_buildings=has_coffin and {c} or {}}
        end
        local a, b, other = tomb(1, 22, true), tomb(2, 24, true), tomb(3, 26, true)
        other.assigned_unit_id = 105
        E.df.building_type.Coffin = 'Coffin'
        E.df.global.world.buildings.other.ZONE_TOMB = {b, a, other}
        E.df.global.world.items.other.CORPSE = {
            {id=1,unit_id=120,flags={}}, {id=2,unit_id=110,flags={}},
        }
        E.dfhack.units.isDead = function() return true end
        E.dfhack.buildings.setOwner = function(z, u) z.assigned_unit_id = u.id; return true end
        local U = {
            fort_race_civ = function() return 1, 10, 12 end, on_ground = function() return true end,
            corpse_side = function() return 'own' end, citizens = function() return {} end,
            name_of = function(u) return tostring(u.id) end,
        }
        local req = E.reqscript
        E.reqscript = function(name)
            if name == 'ai-util' then return U end
            if name == 'ai-builder' then return E end
            return req(name)
        end
        assert(load(src, 'ai-welfare', 't', E))()
        for _, old in ipairs({{id=3,unit_id=105,flags={in_building=true}}, {id=4,unit_id=103,flags={forbid=true}}}) do
            E.df.global.world.items.other.CORPSE[3] = old
            local dry = E.entomb_dead(2, true, true)
            assert(dry.ok and dry.given[1].unit == 110 and dry.given[1].zone == 1 and dry.given[2].zone == 2)
            assert(a.assigned_unit_id == -1 and b.assigned_unit_id == -1)
        end
        assert(E.entomb_dead(2, false, true).ok and a.assigned_unit_id == 110 and b.assigned_unit_id == 120)
        assert(other.assigned_unit_id == 105)
    """, env, w, (LUA / "ai-welfare.lua").read_text(encoding="utf-8"))
    ctx = SimpleNamespace(cfg={}, traits={"piety": 40})
    state = {"memorial_rows": {"recesses_planned": 1, "free_tombs": 1},
             "dead": {"free_tombs": 1, "why": {"assignable": 1}}}
    props = []
    offer(state, ctx, props, [])
    offer(state, ctx, props, [])
    placements(state, ctx, props, [])
    assert [p.action for p in props] == [{"type": "entomb_dead", "max": 1, "memorial_row": True}]


if __name__ == "__main__":
    finish()
