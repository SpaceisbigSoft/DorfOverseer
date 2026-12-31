"""A bank-level cap preserves the old gate and the wagon's clearance."""

from pathlib import Path
from harness import finish, need_lua, test
from types import SimpleNamespace
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))


@test("F3 chooses the flush roof at each inclusive threshold")
def threshold():
    from planner_gatehouse_lid import flush_roof_wanted

    neutral = {"surface": -19, "outsiders": -19, "caution": 39}
    assert not flush_roof_wanted(neutral, {})
    for k, v in (("surface", -20), ("outsiders", -20), ("caution", 40)):
        traits = dict(neutral, **{k: v})
        assert flush_roof_wanted(traits, {})
        assert not flush_roof_wanted(traits, {"flush_roof_on": False})


@test("F3 planner leaves a covered gate alone and waits during danger")
def planner_gate():
    from digest import normalize
    from planner import Memory, PLANNER_CONFIG
    from planner_flush_roof import offer

    ctx = SimpleNamespace(traits={"caution": 40}, cfg=dict(PLANNER_CONFIG), rules={}, now=100, memory=Memory())
    e = {"id": 3, "x": 4, "y": 5, "z": 6, "kind": "surface", "sealed": True}
    state = {"civ_alert": False, "others_on_map": {"threats": []}, "flush_roof": {"supported": True, "done": {"4,5,6": "hatch"}},
             "entrances": {"entrances": [e]}}
    picked = []
    offer(state, ctx, picked, [])
    assert picked == []
    state["flush_roof"] = {"supported": True, "done": {}}
    state["civ_alert"] = True
    offer(state, ctx, picked, [])
    assert picked == []
    state["civ_alert"] = False
    ctx.cfg["flush_roof_on"] = False
    offer(state, ctx, picked, [])
    assert picked == []
    ctx.cfg["flush_roof_on"] = True
    current = state.pop("flush_roof")
    offer(normalize(state), ctx, picked, [])
    assert picked == []
    state["flush_roof"] = current
    offer(state, ctx, picked, [])
    assert [p.action for p in picked] == [{"type": "flush_roof", "entrance_id": 3}]


@test("F3 refuses a vertical exit and a ramp top and claims above a wagon lane")
def geometry():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua" / "ai-flush-roof.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local cap = {x=10,y=10,z=10}
        local upper = {shape='EMPTY', outside=true}
        local lower = {shape='STAIR_DOWN'}
        local wall = {shape='WALL'}
        local function read(x,y,z)
            if x == 10 and y == 10 and z == 10 then return upper end
            if x == 10 and y == 10 and z == 9 then return lower end
            if x == 11 and y == 10 and z == 10 then return {shape='FLOOR', outside=true} end
            if x == 11 and y == 10 and z == 9 then return wall end
            if x == 10 and y == 10 and z == 8 then return {shape='RAMP'} end
        end
        local function clear() return false end
        local p = assert(plan_cap(cap,read,clear,clear))
        assert(p.z == 10 and p.clear_z == 9)
        assert(not plan_cap(cap,read,function(_,_,z) return z == 9 end,clear))
        assert(not plan_cap(cap,read,clear,function() return true end))
        wall.shape = 'FLOOR'
        assert(not plan_cap(cap,read,clear,clear))
        wall.shape = 'WALL'
        upper.shape = 'RAMP_TOP'
        assert(not plan_cap(cap,read,clear,clear))
        upper.shape = 'EMPTY'
        lower.shape = 'RAMP_TOP'
        p = assert(plan_cap(cap,read,clear,clear))
        assert(p.clear_z == 8)
        reqscript = function(name)
            assert(name == 'ai-util')
            return {site_get=function() return {roofs={p}} end}
        end
        local block = blocker()
        assert(block(10,10,8) and block(10,10,9) and block(10,10,10))
        assert(not block(10,10,7) and not block(11,10,10))
    """)


@test("F3 skips blocked gates and gives each eligible gate a turn")
def planner_turns():
    from planner import Memory, PLANNER_CONFIG
    from planner_flush_roof import offer

    ctx = SimpleNamespace(traits={"caution": 40}, cfg=dict(PLANNER_CONFIG), rules={}, now=100, memory=Memory())
    gates = [{"id": i, "x": i, "y": 5, "z": 6, "kind": "surface", "sealed": True} for i in (1, 2, 3)]
    state = {"civ_alert": False, "others_on_map": {"threats": []},
             "flush_roof": {"supported": True, "ready": {"2,5,6": True, "3,5,6": True}},
             "entrances": {"entrances": gates}}
    picked = []
    for _ in range(3):
        offer(state, ctx, picked, [])
        ctx.now += ctx.cfg["flush_roof_cooldown_ticks"]
    assert [p.action["entrance_id"] for p in picked] == [2, 3, 2]


@test("F3 protects the wagon footprint and resumes the saved roof with its original support")
def claim_order():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    source = ROOT / "lua"
    lua.globals().ROOF_SOURCE = (source / "ai-flush-roof.lua").read_text(encoding="utf-8")
    lua.globals().WAGON_SOURCE = (source / "ai-builder-deepdepot.lua").read_text(encoding="utf-8")
    lua.execute("""
        local roof = setmetatable({}, {__index=_G})
        assert(load(ROOF_SOURCE,'roof','t',roof))()
        local function k(x,y,z) return (z*4096+y)*4096+x end
        local e = {id=4,x=9,y=10,z=9,kind='surface',sealed=true,
                   inside_list={k(9,10,9)},outs={[k(8,10,9)]=true}}
        local g = {GATES={entrances={e},inside={[k(10,10,9)]=true}}}
        function g.entrance(id) if id == 4 then return e end end
        local hatch_only = true
        function g.lid_hatch() if hatch_only then return {x=10,y=10,z=10} end end
        function g.deep_road_keys() return {} end
        local built, reserved, wagon_first = false, nil, false
        local east_support, south_support, refuse_mark = true, false, false
        local deck_edit, defence_edit = false, false
        function reqscript(name)
            if name == 'ai-gates' then return g end
            if name == 'ai-builder' then return builder end
            if name == 'ai-flush-roof' then return roof end
            if name == 'ai-walled-yards' then return {blocker=function() end} end
            if name == 'ai-fire-deck' then return {
                boxes=function() return {{x1=11,x2=11,y1=10,y2=10,z=9}} end,
                work_blocker=function()
                    if deck_edit then return function(x,y,z) return x == 11 and y == 10 and z == 9 end end
                end,
            } end
            if name == 'ai-defence-works' then return {boxes=function()
                return defence_edit and {{x1=10,x2=10,y1=10,y2=10,z=10}} or {}
            end} end
            if name == 'ai-wagon-way' then return {claimed=function(x,y,z)
                return wagon_first and x == 10 and y == 10 and z == 9
            end} end
            assert(name == 'ai-util')
            return {site_get=function() return reserved or {} end,
                    site_put=function(_,d) reserved = d; return true end}
        end
        builder = setmetatable({PARTS={}}, {__index=_G})
        function builder.tile_info(x,y,z)
            if x == 10 and y == 10 and z == 10 then
                if hatch_only then return {shape='STAIR_DOWN',building=true} end
                return built and {shape='FLOOR',material='CONSTRUCTION'} or {shape='EMPTY',outside=true}
            end
            if x == 10 and y == 10 and z == 9 then return {shape='STAIR_DOWN'} end
            if east_support and x == 11 and y == 10 or south_support and x == 10 and y == 11 then
                if z == 10 then return {shape='FLOOR',outside=true} end
                if z == 9 then return {shape='WALL'} end
            end
        end
        function builder.tile_taken() return false end
        function builder.qf_try(mode,cells,z,x,y,dry)
            assert(mode == 'build' and #cells == 1 and cells[1].text == 'Cf')
            assert(x == 10 and y == 10 and z == 10)
            if not dry then
                assert(reserved)
                if refuse_mark then return false end
                built = true
            end
            return true
        end
        assert(load(WAGON_SOURCE,'wagon','t',builder))()
        assert(roof.step({entrance_id=4}).stage == 'hatch' and not reserved and not built)
        hatch_only = false
        deck_edit = true
        assert(not roof.step({entrance_id=4,dry_run=true}).ok, 'deck work would remove the bank')
        deck_edit = false
        defence_edit = true
        assert(not roof.step({entrance_id=4,dry_run=true}).ok, 'the defence work holds the cap tile')
        defence_edit = false
        assert(roof.step({entrance_id=4,dry_run=true}).ok and not reserved and not built)
        wagon_first = true
        assert(not roof.step({entrance_id=4}).ok and not reserved and not built)
        wagon_first = false
        east_support, south_support, refuse_mark = false, true, true
        local first = roof.step({entrance_id=4})
        assert(not first.ok and first.error == 'could not mark the flush roof' and reserved and not built)
        local saved = reserved.roofs['9,10,9'][1]
        assert(saved.support.x == 10 and saved.support.y == 11)
        roof = setmetatable({}, {__index=_G})
        assert(load(ROOF_SOURCE,'roof','t',roof))()
        east_support, south_support, refuse_mark = true, false, false
        local lost = roof.step({entrance_id=4,dry_run=true})
        assert(not lost.ok and lost.error == 'the roof lost its original support' and not built)
        south_support = true
        local retry = roof.step({entrance_id=4,dry_run=true})
        assert(retry.ok and not built, retry.error)
        assert(roof.step({entrance_id=4}).ok and reserved and built)
        assert(reserved.roofs['9,10,9'][1] == saved)
        assert(e.sealed and e.outs[k(8,10,9)] and roof.step({entrance_id=4}).stage == 'roofed')
        local look = builder.wagon_lookup()
        look.tile = function() return {shape='FLOOR'} end
        look.group = function() return 1 end
        look.building = function() end
        local fits, blockers = builder.wagon_fits_with(look, 11, 11, 9, 1)
        assert(not fits and #blockers == 1 and blockers[1].surface_claim)
        assert(blockers[1].x == 10 and blockers[1].y == 10)
        assert(builder.wagon_fits_with(look, 12, 11, 9, 1))
    """)


@test("F3 finishes every tile of a wide opening after loading a legacy cap")
def wide_opening():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().ROOF_SOURCE = (ROOT / "lua" / "ai-flush-roof.lua").read_text(encoding="utf-8")
    lua.execute("""
        assert(load(ROOF_SOURCE,'roof'))()
        local function k(x,y,z) return (z*4096+y)*4096+x end
        local e = {id=4,x=9,y=10,z=9,kind='surface',sealed=true,
                   inside_list={k(9,10,9)},outs={[k(8,10,9)]=true}}
        local marker = '9,10,9'
        local old_cap = {x=10,y=10,z=10,clear_z=9,support={x=11,y=10}}
        local data = {roofs={[marker]=old_cap}}
        local built, refuse, bank, separate = false, false, true, false
        local unread_bank, unread_top, wagon, replaced_top = false, false, false, false
        df = {global={cur_year=251, cur_year_tick=0}}
        local g = {GATES={entrances={e},inside={[k(10,10,9)]=true,[k(10,11,8)]=true,[k(10,13,9)]=true}}}
        function g.entrance() return e end
        function g.lid_hatch() end
        function g.deep_road_keys() return {} end
        local builder = {}
        function builder.tile_info(x,y,z)
            if separate and y == 13 then
                if x == 10 and z == 10 then return {shape='EMPTY',outside=true} end
                if x == 10 and z == 9 then return {shape='STAIR_DOWN'} end
                if x == 11 and z == 10 then return {shape='FLOOR',outside=true} end
                if x == 11 and z == 9 then return {shape='WALL'} end
            end
            if y ~= 10 and y ~= 11 then return end
            if x == 11 and z == 10 then return {shape='FLOOR',outside=true} end
            if x == 11 and z == 9 and not (unread_bank and y == 11) then
                return {shape=(bank or y == 10) and 'WALL' or 'FLOOR'}
            end
            if x ~= 10 then return end
            if z == 10 then
                if y == 11 and unread_top then return end
                if y == 11 and replaced_top then return {shape='FLOOR',material='STONE',outside=true} end
                if y == 10 or built then return {shape='FLOOR',material='CONSTRUCTION'} end
                return {shape='EMPTY',outside=true}
            end
            if z == 9 then return {shape=y == 10 and 'STAIR_DOWN' or 'RAMP_TOP'} end
            if y == 11 and z == 8 then return {shape='RAMP'} end
        end
        function builder.tile_taken() return false end
        function builder.qf_try(_,_,z,x,y,dry)
            assert(x == 10 and y == 11 and z == 10)
            if not dry and refuse then return false end
            if not dry then built = true end
            return true
        end
        function reqscript(name)
            if name == 'ai-gates' then return g end
            if name == 'ai-builder' then return builder end
            if name == 'ai-wagon-way' then return {claimed=function(x,y,z)
                return wagon and x == 10 and y == 11 and z == 8
            end} end
            if name == 'ai-walled-yards' then return {blocker=function() end} end
            if name == 'ai-fire-deck' then return {work_blocker=function() end} end
            if name == 'ai-defence-works' then return {boxes=function() return {} end} end
            assert(name == 'ai-util')
            return {TICKS_PER_DAY=1200, abs_tick=function() return df.global.cur_year * 403200 end,
                    site_get=function() return data end,
                    site_put=function(_,d) data = d; return true end}
        end
        bank = false
        assert(not report().done[marker], 'the adjacent ramp is open even with no safe bank')
        separate = true
        assert(not report().ready[marker], 'the separate aperture cannot supply a cap for this one')
        bank = true
        assert(not report().done[marker], 'the ramp next to the saved stair cap is still open')
        assert(report().ready[marker])
        assert(step({entrance_id=4,dry_run=true}).y == 11 and not built)
        refuse = true
        assert(not step({entrance_id=4}).ok and blocker()(10,11,10))
        unread_bank = true
        assert(load(ROOF_SOURCE,'roof'))()
        assert(not step({entrance_id=4}).ok and blocker()(10,11,10), 'an unread bank after reload keeps its claim')
        assert(not report().ready[marker] and not report().done[marker])
        unread_bank, unread_top = false, true
        assert(not step({entrance_id=4}).ok and blocker()(10,11,10), 'an unread cap tile keeps its claim')
        unread_top, wagon = false, true
        assert(not step({entrance_id=4}).ok and blocker()(10,11,10), 'a temporary route claim keeps the cap reserved')
        assert(not report().ready[marker])
        wagon = false
        assert(report().ready[marker], 'normal reads resume work on the original bank')
        bank = false
        assert(report().ready[marker], 'a confirmed lost bank can be released')
        assert(not step({entrance_id=4,dry_run=true}).ok and blocker()(10,11,10))
        assert(not step({entrance_id=4}).ok and not blocker()(10,11,10), 'release the cap when its bank is lost')
        local no_bank = report()
        assert(not no_bank.ready[marker] and not no_bank.done[marker], 'an open ramp without a bank is still uncovered')
        bank = true
        assert(not step({entrance_id=4}).ok and blocker()(10,11,10))
        replaced_top = true
        assert(report().ready[marker])
        assert(not step({entrance_id=4}).ok and not blocker()(10,11,10), 'release the cap when the target is replaced')
        replaced_top = false
        assert(not step({entrance_id=4}).ok and blocker()(10,11,10))
        assert(not step({entrance_id=4}).ok and blocker()(10,11,10))
        assert(not step({entrance_id=4}).ok and not blocker()(10,11,10), 'release a cap Quickfort keeps refusing')
        local status = report()
        assert(not status.ready[marker] and not status.done[marker])
        assert(not step({entrance_id=4}).ok and not blocker()(10,11,10))
        df.global.cur_year = 252
        refuse = false
        assert(report().ready[marker])
        assert(step({entrance_id=4}).y == 11 and built)
        assert(report().done[marker] == 'roofed')
        local claim = blocker()
        assert(claim(10,10,9) and claim(10,11,8))
        assert(not claim(10,13,10), 'the other opening is separate')
        assert(step({entrance_id=4}).stage == 'roofed')
        assert(#boxes() == 6)
    """)


@test("F3 stops when work claims cannot be read")
def unread_work_claims():
    # Fails without the mend that stops the search when either claim lookup throws.
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua" / "ai-flush-roof.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local function k(x,y,z) return (z*4096+y)*4096+x end
        local gate_key = '9,10,9'
        local e = {id=4,x=9,y=10,z=9,kind='surface',sealed=true,
                   inside_list={k(9,10,9)},outs={[k(8,10,9)]=true}}
        local cap = {x=10,y=10,z=10,clear_z=9,support={x=11,y=10}}
        local top = {shape='EMPTY',outside=true}
        local tiles = {
            [k(10,10,10)]=top,
            [k(10,10,9)]={shape='STAIR_DOWN'},
            [k(11,10,10)]={shape='FLOOR',outside=true},
            [k(11,10,9)]={shape='WALL'},
        }
        local broken, saved
        local qf_calls, saves = 0, 0
        local scripts = {
            ['ai-gates']={
                GATES={entrances={e},inside={[k(10,10,9)]=true}},
                entrance=function(id) if id == e.id then return e end end,
                lid_hatch=function() end,
                deep_road_keys=function() return {} end,
            },
            ['ai-builder']={
                tile_info=function(x,y,z) return tiles[k(x,y,z)] end,
                tile_taken=function() return false end,
                qf_try=function()
                    qf_calls = qf_calls + 1
                    return true
                end,
            },
            ['ai-wagon-way']={claimed=function() return false end},
            ['ai-walled-yards']={blocker=function() end},
            ['ai-fire-deck']={work_blocker=function()
                if broken == 'deck' then error('deck claims unavailable') end
            end},
            ['ai-defence-works']={boxes=function()
                if broken == 'works' then error('defence claims unavailable') end
                return {}
            end},
            ['ai-util']={
                site_get=function() return saved or {} end,
                site_put=function(_,d)
                    saves = saves + 1
                    saved = d
                    return true
                end,
            },
        }
        function reqscript(name) return assert(scripts[name], name) end

        local function check_both_errors()
            for _, source in ipairs({'deck', 'works'}) do
                broken = source
                assert(not step({entrance_id=4}).ok, source)
                assert(qf_calls == 0 and saves == 0, source)
                local status = report()
                assert(not status.ready[gate_key] and not status.done[gate_key], source)
            end
            broken = nil
        end

        assert(report().ready[gate_key])
        check_both_errors()
        assert(saved == nil)

        top.shape, top.material = 'FLOOR', 'CONSTRUCTION'
        saved = {roofs={[gate_key]={cap}},refused={}}
        assert(report().done[gate_key] == 'roofed')
        check_both_errors()
    """)


@test("F3 releases a cap when a door occupies its bank")
def occupied_roof_bank():
    # Fails without the mend that releases a cap when its bank has a building.
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua" / "ai-flush-roof.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local function k(x,y,z) return (z*4096+y)*4096+x end
        local gate_key = '9,10,9'
        local e = {id=4,x=9,y=10,z=9,kind='surface',sealed=true,
                   inside_list={k(9,10,9)},outs={[k(8,10,9)]=true}}
        local cap = {x=10,y=10,z=10,clear_z=9,support={x=11,y=10}}
        local saved = {roofs={[gate_key]={cap}}}
        local bank = {shape='FLOOR',outside=true}
        local tiles = {
            [k(10,10,10)]={shape='EMPTY',outside=true},
            [k(10,10,9)]={shape='STAIR_DOWN'},
            [k(11,10,10)]=bank,
            [k(11,10,9)]={shape='WALL'},
        }
        df = {building_type={Construction=1,Door=2},construction_type={Floor=1}}
        function xyz2pos(x,y,z) return {x=x,y=y,z=z} end
        dfhack = {buildings={findAtTile=function(p)
            if p.x == 11 and p.y == 10 and p.z == 10 and bank.building then
                return {getType=function() return df.building_type.Door end}
            end
        end}}
        local scripts = {
            ['ai-gates']={
                GATES={entrances={e},inside={[k(10,10,9)]=true}},
                entrance=function(id) if id == e.id then return e end end,
                lid_hatch=function() end,
                deep_road_keys=function() return {} end,
            },
            ['ai-builder']={
                tile_info=function(x,y,z) return tiles[k(x,y,z)] end,
                qf_try=function() error('quickfort should not be called') end,
            },
            ['ai-wagon-way']={claimed=function() return false end},
            ['ai-walled-yards']={blocker=function() end},
            ['ai-fire-deck']={work_blocker=function() end},
            ['ai-defence-works']={boxes=function() return {} end},
            ['ai-util']={
                site_get=function()
                    local caps = saved.roofs[gate_key]
                    return {roofs={[gate_key]=caps and {caps[1]}}}
                end,
                site_put=function(_,d)
                    saved = d
                    return true
                end,
            },
        }
        function reqscript(name) return assert(scripts[name], name) end

        assert(report().ready[gate_key])
        bank.building = true
        assert(not step({entrance_id=4}).ok)
        assert(saved.roofs[gate_key] == nil)
    """)


@test("F3 saves ramp clearance before marking the cap")
def save_clearance_before_retry():
    # Fails without the mend that saves the changed clear_z before the real Quickfort call.
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua" / "ai-flush-roof.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local function k(x,y,z) return (z*4096+y)*4096+x end
        local gate_key = '9,10,9'
        local e = {id=4,x=9,y=10,z=9,kind='surface',sealed=true,
                   inside_list={k(9,10,9)},outs={[k(8,10,9)]=true}}
        local inside = {[k(10,10,9)]=true}
        local tiles = {
            [k(10,10,10)]={shape='EMPTY',outside=true},
            [k(10,10,9)]={shape='STAIR_DOWN'},
            [k(11,10,10)]={shape='FLOOR',outside=true},
            [k(11,10,9)]={shape='WALL'},
        }
        local saved, saved_clear_z
        local retry = false
        local clearance_at_mark = {}
        local scripts = {
            ['ai-gates']={
                GATES={entrances={e},inside=inside},
                entrance=function(id) if id == e.id then return e end end,
                lid_hatch=function() end,
                deep_road_keys=function() return {} end,
            },
            ['ai-builder']={
                tile_info=function(x,y,z) return tiles[k(x,y,z)] end,
                tile_taken=function() return false end,
                qf_try=function(_,_,z,x,y,dry)
                    assert(x == 10 and y == 10 and z == 10)
                    if dry then return true end
                    clearance_at_mark[#clearance_at_mark + 1] = assert(saved_clear_z)
                    return retry
                end,
            },
            ['ai-wagon-way']={claimed=function() return false end},
            ['ai-walled-yards']={blocker=function() end},
            ['ai-fire-deck']={work_blocker=function() end},
            ['ai-defence-works']={boxes=function() return {} end},
            ['ai-util']={
                site_get=function() return saved or {} end,
                site_put=function(_,d)
                    saved = d
                    saved_clear_z = d.roofs[gate_key][1].clear_z
                    return true
                end,
            },
        }
        function reqscript(name) return assert(scripts[name], name) end

        local first = step({entrance_id=4})
        assert(not first.ok and first.error == 'could not mark the flush roof')
        assert(saved_clear_z == 9 and #clearance_at_mark == 1 and clearance_at_mark[1] == 9)

        tiles[k(10,10,9)] = {shape='RAMP_TOP'}
        tiles[k(10,10,8)] = {shape='RAMP'}
        inside[k(10,10,9)], inside[k(10,10,8)] = nil, true
        retry = true
        local result = step({entrance_id=4})
        assert(result.ok, result.error)
        assert(#clearance_at_mark == 2 and clearance_at_mark[2] == 8)
    """)


if __name__ == "__main__":
    finish()
