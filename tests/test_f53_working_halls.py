"""F53 exercises the overflow action with the real room fit and walk code."""
from __future__ import annotations

import sys
from pathlib import Path

from lupa.lua53 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'brain'), str(ROOT / 'tests')]
from harness import finish, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402


def scene(base_check: str):
    lua = LuaRuntime(unpack_returned_tuples=True)
    scripts = {}
    for name in ('ai-siege', 'ai-feat-decor', 'ai-worksteps', 'ai-working-halls'):
        path = ROOT / 'lua' / (name + '.lua')
        if path.exists():
            scripts[name] = path.read_text(encoding='utf-8')
    lua.execute(r'''
        local sources, check = ...
        local saved = {}
        local modules = {['ai-util']={abs_tick=function() return 1200 end,
            site_get=function(_, fallback) return saved.book or fallback end,
            site_put=function(_, book) saved.book=book; return true end}}
        local function script(name)
            if modules[name] then return modules[name] end
            if not sources[name] then return {} end
            local env = setmetatable({reqscript = script}, {__index = _G})
            modules[name] = env
            assert(load(sources[name], name, 't', env))()
            return env
        end
        local S = script('ai-siege')
        local W = script('ai-working-halls')
        local D = script('ai-feat-decor')
        local native = W.GAME and W.GAME.scene
        local inside, shapes, rooms, placed = {}, {}, {}, {}
        local key = function(x,y,z) return (z*4096+y)*4096+x end
        local function put(x,y,z, shape)
            inside[key(x,y,z)] = true
            shapes[key(x,y,z)] = shape or 'FLOOR'
        end
        local function room(x,y,z)
            for dx=-1,1 do for dy=-1,1 do put(x+dx,y+dy,z) end end
            put(x,y+2,z)
            rooms[#rooms+1] = {x1=x-1,x2=x+1,y1=y-1,y2=y+1,z=z}
        end
        room(6, 5, 5)
        room(20, 5, 5)
        for x=6,20 do put(x,8,5) end
        put(21,8,5)
        put(22,8,5)
        local land = {inside = inside, scanned = true}
        local state = {pending=false, blocked={}, supplies={stone={{x=20,y=8,z=5}}},
                       civic={{x=22,y=8,z=5}}, blocked_fit={}, alarm=false}
        local job, building = {id=99,flags={suspend=false},worker=true}, {id=27}
        S.tile = function(x,y,z)
            local shape = shapes[key(x,y,z)]
            return {shape=shape or 'WALL', walk=shape ~= nil, occupied=state.blocked_fit[key(x,y,z)]}
        end
        S.gates = function() return {GATES = land} end
        S.shop_context = function() return {taken={},rooms=rooms,starts={{x=1,y=5,z=5}}} end
        S.builder = function() return {load_projects=function() return {list={}} end} end
        S.SHOP_PARTS.place = function(_,_,_,kind,_,dry,_,p)
            if not dry then placed[#placed+1] = p; state.pending=true; building.kind=kind end
            return {ok=true,at=p}
        end
        D.GAME.unbuilt = function() return state.pending end
        if W.GAME then
            W.GAME.scene = function(_, _, _, _, _)
                if state.slow then state.clock = state.clock + 1; return end
                return not state.alarm and {sources=state.supplies,civic=state.civic,
                    pass=function(x,y,z) return inside[key(x,y,z)] and not state.blocked[key(x,y,z)] end,
                    shape=function(x,y,z) return shapes[key(x,y,z)] or 'WALL' end,
                    allowed=function(x,y,z) return not state.blocked_fit[key(x,y,z)] end} or nil
            end
            W.GAME.at = function(p) if state.pending and p.x == placed[#placed].x then return building end end
            W.GAME.find = function(id) if state.pending and id == building.id then return building end end
            W.GAME.kind_of = function(b) return b.kind end
            W.GAME.construction = function() return job end
            W.GAME.alarm = function() return state.alarm end
            W.GAME.release = function(j) j.worker = false end
            W.GAME.reachable = function() return not state.unreachable end
        end
        local E = setmetatable({D=D,W=W,S=S,rooms=rooms,modules=modules,native=native,state=state,
            placed=placed,put=put,room=room,key=key,job=job,saved=saved}, {__index=_G})
        assert(load(check, 'check', 't', E))()
    ''', lua.table_from(scripts), base_check)


@test('An already needed overflowing craft shop chooses the alcove with a shorter safe pickup and return')
def _():
    scene('''
        local r = D.shop_in_hall{shops={'Craftsdwarfs'}, working_hall={civic=true}}
        assert(r.ok and r.placed[1].x == 20, 'the old room picks the nearer fort anchor and makes a long detour')
        assert(r.placed[1].working_hall and #placed == 1)
    ''')


@test('Off, blocked input, unread supply and reserved geometry keep the legacy shop')
def _():
    scene('''
        local a = {shops={'Craftsdwarfs'},dry_run=true}
        assert(D.shop_in_hall(a).placed[1].x == 6)
        a.working_hall={civic=true}
        state.blocked[key(20,7,5)] = true
        assert(D.shop_in_hall(a).placed[1].x == 6)
        state.blocked={}
        state.blocked_fit[key(20,5,5)] = true
        assert(D.shop_in_hall(a).placed[1].x == 6)
        state.blocked_fit={}
        state.supplies={}
        assert(D.shop_in_hall(a).placed[1].x == 6 and #placed == 0 and not saved.book)
        a.shops={'Butchers'}
        assert(D.shop_in_hall(a).placed[1].x == 6)
    ''')


@test('A live stair connects the shorter cellar to the fort; blocking the stair keeps the shop upstairs')
def _():
    scene('''
        room(6,5,4)
        put(6,8,4,'STAIR_UP')
        put(6,8,5,'STAIR_DOWN')
        put(7,8,4)
        state.supplies={stone={{x=7,y=8,z=4}}}
        local ask={shops={'Craftsdwarfs'},working_hall={stack=true},dry_run=true}
        local preferred=D.shop_in_hall(ask)
        assert(preferred.ok and preferred.placed[1].z == 4 and preferred.placed[1].working_hall)
        state.blocked[key(6,8,5)] = true
        assert(D.shop_in_hall(ask).placed[1].z == 5)
    ''')


@test('A pending workshop survives load, releases its taken job on alarm and resumes only when its site is reachable')
def _():
    scene('''
        local ask={shops={'Craftsdwarfs'},working_hall={civic=true}}
        assert(D.shop_in_hall(ask).placed[1].x == 20)
        assert(saved.book.Craftsdwarfs.job == job.id)
        D.FEATURE.on_load()
        assert(D.shop_in_hall(ask).waiting and #placed == 1)
        state.alarm=true
        D.FEATURE.ensure()
        assert(job.flags.suspend and not job.worker and saved.book.Craftsdwarfs.paused)
        D.FEATURE.on_load()
        state.alarm, state.unreachable=false,true
        D.FEATURE.ensure()
        assert(job.flags.suspend)
        state.unreachable=false
        D.FEATURE.ensure()
        assert(not job.flags.suspend and not saved.book.Craftsdwarfs.paused)
        state.pending=false
        D.FEATURE.ensure()
        assert(not saved.book.Craftsdwarfs)
    ''')


@test('An interrupted optional read resumes safely; a live alarm cancels the preference')
def _():
    scene('''
        state.clock, state.slow = 0,true
        W.GAME.clock = function() return state.clock end
        local ask={shops={'Craftsdwarfs'},working_hall={civic=true}}
        local r=D.shop_in_hall(ask)
        assert(r.searching and #placed == 0)
        state.slow, state.alarm=false,true
        r=D.shop_in_hall(ask)
        assert(r.ok and r.placed[1].x == 6 and not r.placed[1].working_hall)
    ''')


@test('The dance floor is contiguous, stays clear of the entrance ring and is stable on reload')
def _():
    scene('''
        local zone={x1=1,y1=1,x2=10,y2=8,z=5}
        local free=function(x,y) return x ~= 3 end -- A gap in the actual floor mask.
        local b=W.dance_floor(zone, free)
        assert(b and b.x1 == 4 and b.x2 == 8 and b.y1 == 2 and b.y2 == 6)
        assert(W.in_dance(b,6,4,5) and not W.in_dance(b,6,4,6) and not W.in_dance(b,4,1,5))
        D.FEATURE.on_load()
        local again=W.dance_floor(zone, free)
        assert(b.x1 == again.x1 and b.y1 == again.y1)
        assert(not W.dance_floor(zone,function(x,y) return y ~= 4 end))
    ''')


@test('The cap-held ordinary proposal carries F53 only in eligible forts with the switch on')
def _():
    from planner_core import PLANNER_CONFIG, Proposal
    from planner_slots import cap_full_pass

    def ask(cfg, traits, **opts):
        s = {'projects': {'max_open': 2, 'open': [{'id': i, 'kind': 'temple', 'phase': 'dig'} for i in range(4)]},
             'halls': {'finished': 1}, 'settings': {'traits': traits}}
        p = Proposal('workshop', dict(type='start_project', kind='workshops', shops=['Kitchen'], **opts), 'needed', 6)
        ps = [p]
        cap_full_pass(s, ps, [], cfg)
        assert ps
        return p.action

    legacy = {'type': 'shop_in_hall', 'shops': ['Kitchen']}
    assert PLANNER_CONFIG['working_halls_on'] is True
    assert ask({}, {'industriousness': 80})['working_hall']['civic']
    assert ask({}, {'verticality': 80})['working_hall']['stack']
    assert ask({'working_halls_on': False}, {'industriousness': 80}) == legacy
    assert 'working_hall' not in ask({}, {'industriousness': 80}, ruler=True)
    assert 'working_hall' not in ask({}, {'industriousness': 80}, mood=True)


@test('A real furnished tavern template keeps 25 floor tiles open through seat fitting and rotation')
def _():
    from planner_bays import sent

    a = {'type': 'start_project', 'kind': 'tavern', 'tables': 4}
    assert sent(a, {}, {})['dance_floor'] is True
    assert 'dance_floor' not in sent(a, {}, {'working_halls_on': False})
    assert 'dance_floor' not in a
    lua = LuaRuntime()
    lua.execute('''
        local layout, halls, seats = ...
        local modules = {}
        local function load_module(src, name)
            local env = setmetatable({reqscript=function(n) return modules[n] end}, {__index=_G})
            modules[name]=env
            assert(load(src, name, 't', env))()
            return env
        end
        load_module(halls,'ai-working-halls')
        load_module(seats,'ai-seats')
        local L=load_module(layout,'ai-layouts')
        for o=0,3 do
            local plan=L.make('tavern',{tables=4,style={dance_floor=true,seats=true,orient=o}})
            local b=assert(plan.dance_floor)
            for x=b.x1,b.x2 do for y=b.y1,b.y2 do assert(plan.tiles[x][y]) end end
            for _, c in ipairs(plan.build) do
                assert(c.x < b.x1 or c.x > b.x2 or c.y < b.y1 or c.y > b.y2)
            end
            assert(b.x2-b.x1==4 and b.y2-b.y1==4)
        end
        local legacy=L.make('tavern',{tables=4,style={seats=true}})
        assert(not legacy.dance_floor)
    ''', module_src('ai-layouts.lua'), (ROOT / 'lua' / 'ai-working-halls.lua').read_text(encoding='utf-8'),
        (ROOT / 'lua' / 'ai-seats.lua').read_text(encoding='utf-8'))


@test('The live reader distinguishes farm-grown cookable inputs, ore, bars, fuel and protected stock')
def _():
    scene('''
        local function box(kind,x,y)
            return {x1=x,x2=x,y1=y,y2=y,centerx=x,centery=y,z=5,
                getType=function() return kind end,getBuildStage=function() return 1 end,getMaxBuildStage=function() return 1 end}
        end
        local function item(kind,x,raw,flags)
            return {x=x,raw=raw,flags=flags or {},getType=function() return kind end,getSubtype=function() return -1 end,
                getActualMaterial=function() return 419 end,getActualMaterialIndex=function() return 4 end}
        end
        local plot, food, metal = box('FarmPlot',10,8), box('Stockpile',20,8), box('Stockpile',21,8)
        plot.plant_id={4,4,4,4}
        food.settings={flags={food=true}}
        metal.settings={flags={stone=true,bars_blocks=true}}
        food.items={item('PLANT',20,{material={flags={EDIBLE_COOKED=true}}})}
        local function rock(ore)
            return {material={flags={IS_STONE=true}}, inorganic={metal_ore={mat_index=ore and {1} or {}}}}
        end
        metal.items={item('BOULDER',21,rock(false)), item('BOULDER',21,rock(true),{in_job=true}),
            item('BAR',21,{material={flags={IS_METAL=true}},getToken=function() return 'INORGANIC:IRON' end}),
            item('BAR',21,{material={flags={}},getToken=function() return 'COAL:CHARCOAL' end})}
        local enum=setmetatable({}, {__index=function(_,k) return k end})
        W.df={item_type=enum,building_type=enum,global={world={buildings={all={plot,food,metal}}}}}
        W.dfhack={buildings={findAtTile=function() end,containsTile=function(b,x,y) return b.x1==x and b.y1==y end,
                getStockpileContents=function(b) return b.items end},
            items={getContainedItems=function() return {} end}, matinfo={decode=function(it) return it.raw end},
            kitchen={findExclusion=function() return state.ban and 0 or -1 end},
            world={getCurrentSite=function() return {buildings={}} end}}
        W.xyz2pos=function(x,y,z) return {x=x,y=y,z=z} end
        modules['ai-util'].item_pos=function(it) return it.x,8,5 end
        modules['ai-core']={owns_store=function(name) return name=='refuge' end}
        for _, name in ipairs({'ai-wagon-way','ai-feat-taverns','ai-receiving'}) do
            modules[name]={boxes=function() return {} end}
        end
        modules['ai-builder']={add_work_boxes=function() end,projects_read_only=function() return {list={}} end}
        local read=function(k) return native(k,{},nil,S.gates(),function() return false end).sources end
        local kitchen=read('Kitchen')
        assert(kitchen.food[1].x==20 and kitchen.farms[1].x==10)
        state.ban=true
        assert(#read('Kitchen').food==0)
        assert(#read('Smelter').ore==0)
        metal.items[2].flags.in_job=false
        local ore=read('Smelter')
        assert(ore.ore[1].x==21 and ore.fuel[1].x==21)
        local forge=read('MetalsmithsForge')
        assert(forge.bars[1].x==21 and forge.fuel[1].x==21)
        metal.name='refuge'
        assert(#read('MetalsmithsForge').bars==0)
    ''')


if __name__ == '__main__':
    finish()
