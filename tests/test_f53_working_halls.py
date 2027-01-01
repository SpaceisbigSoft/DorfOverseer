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
        local native_ground = W.GAME and W.GAME.ground
        local native_reachable = W.GAME and W.GAME.reachable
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
        local land = {inside = inside, scanned = true, scanned_tick = 1200}
        local state = {tick=1200,pending=false, blocked={}, supplies={stone={{x=20,y=8,z=5}}},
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
            local function walk_scene()
                if state.slow then state.clock = state.clock + 1; return end
                return not state.alarm and {sources=state.supplies,civic=state.civic,
                    starts={{x=6,y=7,z=5}},
                    pass=function(x,y,z) return inside[key(x,y,z)] and not state.blocked[key(x,y,z)] end,
                    shape=function(x,y,z) return shapes[key(x,y,z)] or 'WALL' end,
                    allowed=function(x,y,z) return not state.blocked_fit[key(x,y,z)] end} or nil
            end
            W.GAME.scene = walk_scene
            W.GAME.ground = walk_scene
            W.GAME.at = function(p) if state.pending and p.x == placed[#placed].x then return building end end
            W.GAME.find = function(id) if state.pending and id == building.id then return building end end
            W.GAME.kind_of = function(b) return b.kind end
            W.GAME.construction = function() return job end
            W.GAME.alarm = function() return state.alarm end
            W.GAME.tick = function() return state.tick end
            W.GAME.release = function(j) j.worker = false end
            W.GAME.reachable = function() return not state.unreachable end
        end
        local E = setmetatable({D=D,W=W,S=S,rooms=rooms,modules=modules,native=native,state=state,
            placed=placed,put=put,room=room,key=key,job=job,saved=saved,land=land,native_reachable=native_reachable,
            native_ground=native_ground}, {__index=_G})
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


@test('Pending work releases its worker when the gate scan is invalid and waits through a rescan')
def _():
    scene('''
        local a={shops={'Craftsdwarfs'},working_hall={civic=true}}
        assert(D.shop_in_hall(a).placed[1].x==20)
        modules['ai-gates']=S.gates()
        W.GAME.reachable=native_reachable
        land.scanned=false
        D.FEATURE.ensure()
        assert(job.flags.suspend and not job.worker, 'unread shelter left a worker assigned')
        land.scanned,land.rescan=true,true
        D.FEATURE.on_load()
        D.FEATURE.ensure()
        assert(job.flags.suspend, 'a stale shelter map reopened construction')
        land.rescan=false
        state.blocked[key(19,8,5)]=true
        D.FEATURE.ensure()
        assert(job.flags.suspend, 'a disconnected service side reopened construction')
        state.blocked={}
        D.FEATURE.ensure()
        assert(not job.flags.suspend, 'the restored connection did not reopen construction')
    ''')


@test('A disconnected same-level alcove is rejected despite its own pickup and civic goals')
def _():
    scene('''
        state.blocked[key(19,8,5)]=true
        local r=D.shop_in_hall{shops={'Craftsdwarfs'},working_hall={civic=true}}
        assert(r.ok and r.placed[1].x==6 and not r.placed[1].working_hall, 'the isolated alcove won')
    ''')


@test('A way in that stays unread holds the work a day at most; an alarm holds it as long as it lasts')
def _():
    scene('''
        local ask={shops={'Craftsdwarfs'},working_hall={civic=true}}
        assert(D.shop_in_hall(ask).placed[1].x == 20)
        state.tick, state.unreachable = 1000, true
        D.FEATURE.ensure()
        assert(job.flags.suspend)
        state.tick=2100
        D.FEATURE.on_load(); D.FEATURE.ensure()
        assert(job.flags.suspend, 'a day is not over')
        state.tick=2200
        D.FEATURE.ensure()
        assert(not job.flags.suspend, 'held for good')
        state.tick=2300
        D.FEATURE.ensure()
        assert(not job.flags.suspend, 'held again by the same unread way')
        state.alarm=true
        D.FEATURE.ensure()
        state.tick=9000
        D.FEATURE.ensure()
        assert(job.flags.suspend, 'an alarm holds it')
        state.alarm=false
        D.FEATURE.ensure()
        assert(not job.flags.suspend)
    ''')


@test('A gate scan stale by age blocks new placement and suspends pending work through reload')
def _():
    scene('''
        local a={shops={'Craftsdwarfs'},working_hall={civic=true},dry_run=true}
        state.tick=9599
        assert(D.shop_in_hall(a).placed[1].x==20, 'the scan expired before the weekly limit')
        a.dry_run=nil
        assert(D.shop_in_hall(a).placed[1].x==20)
        modules['ai-gates']=S.gates()
        W.GAME.reachable=native_reachable
        state.tick=9600
        D.FEATURE.ensure()
        assert(job.flags.suspend and not job.worker, 'age alone left job 99 active')
        D.FEATURE.on_load()
        D.FEATURE.ensure()
        assert(job.flags.suspend, 'reload resumed on the same stale scan')
        land.scanned_tick=state.tick+1
        D.FEATURE.ensure()
        assert(job.flags.suspend, 'a scan in the future resumed work')
        land.scanned_tick=nil
        D.FEATURE.ensure()
        assert(job.flags.suspend, 'a scan without a timestamp resumed work')
        land.scanned_tick=state.tick
        D.FEATURE.ensure()
        assert(not job.flags.suspend)
        state.pending=false
        a.dry_run=true
        state.tick=18000
        assert(D.shop_in_hall(a).placed[1].x==6, 'stale scan selected a new preferred shop')
        land.scanned_tick=state.tick
        a.dry_run,a.working_hall.scan_ticks=nil,1200
        assert(D.shop_in_hall(a).placed[1].x==20 and saved.book.Craftsdwarfs.route.scan_ticks==1200)
        state.tick=19200
        D.FEATURE.on_load()
        D.FEATURE.ensure()
        assert(job.flags.suspend, 'reload lost the configured scan age')
    ''')


@test('Stack eligibility cannot replace a live Kitchen meal destination or a same-level civic hint')
def _():
    scene('''
        state.supplies={food={{x=20,y=8,z=5}},farms={{x=21,y=8,z=5}}}
        state.civic={}
        local r=D.shop_in_hall{shops={'Kitchen'},working_hall={stack=true}}
        assert(r.ok and r.placed[1].x==6 and not r.placed[1].working_hall, 'the Kitchen won without a meal destination')
    ''')


@test('Kitchen compares the full serving costs before crediting a shorter placement')
def _():
    scene('''
        state.supplies={food={{x=10,y=8,z=5}},farms={{x=10,y=8,z=5}}}
        state.civic={{x=6,y=8,z=5,inside_steps=30},{x=20,y=8,z=5,inside_steps=1}}
        local a={shops={'Kitchen'},working_hall={civic=true},dry_run=true}
        local r=D.shop_in_hall(a)
        assert(r.ok and r.placed[1].x==6 and not r.placed[1].working_hall,
            'a nearby costly mouth hid the cheaper mouth and inflated a two-step gain')
        state.supplies.food[1].x=20
        r=D.shop_in_hall(a)
        assert(r.ok and r.placed[1].x==20 and r.placed[1].working_hall, 'a real serving and pickup improvement was discarded')
        state.civic={{x=20,y=8,z=5,inside_steps=100},{x=80,y=8,z=5,inside_steps=1}}
        r=D.shop_in_hall(a)
        assert(r.ok and r.placed[1].x==6, 'an unseen mouth could still beat the measured full route')
    ''')


@test('A verified preferred write refusal uses the legacy slot in the same dispatch')
def _():
    scene('''
        local place=S.SHOP_PARTS.place
        S.SHOP_PARTS.place=function(e,g,k,name,near,dry,half,p)
            if p.x==20 and not dry then return {ok=false,error='native live refusal'} end
            return place(e,g,k,name,near,dry,half,p)
        end
        local r=D.shop_in_hall{shops={'Craftsdwarfs'},working_hall={civic=true}}
        assert(r.ok and #placed==1 and placed[1].x==6, 'a live refusal consumed the request')
    ''')


@test('A partial preferred write keeps the pending guard and avoids a second placement')
def _():
    scene('''
        local place=S.SHOP_PARTS.place
        S.SHOP_PARTS.place=function(e,g,k,name,near,dry,half,p)
            local r=place(e,g,k,name,near,dry,half,p)
            if p.x==20 and not dry then return {ok=false,error='native partial write'} end
            return r
        end
        local a={shops={'Craftsdwarfs'},working_hall={civic=true}}
        assert(not D.shop_in_hall(a).ok and #placed==1 and placed[1].x==20)
        assert(saved.book.Craftsdwarfs.route.home.x==6)
        assert(D.shop_in_hall(a).waiting and #placed==1)
    ''')


@test('Dispatch reconfirms the preferred path after native dry placement')
def _():
    scene('''
        local place=S.SHOP_PARTS.place
        S.SHOP_PARTS.place=function(e,g,k,name,near,dry,half,p)
            if p.x==20 and dry then state.blocked[key(19,8,5)]=true end
            return place(e,g,k,name,near,dry,half,p)
        end
        local r=D.shop_in_hall{shops={'Craftsdwarfs'},working_hall={civic=true}}
        assert(r.ok and #placed==1 and placed[1].x==6)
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
    assert ask({'entrance_scan_ticks': 3600}, {'industriousness': 80})['working_hall']['scan_ticks'] == 3600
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
        local W=modules['ai-working-halls']
        local plan=L.make('tavern',{tables=5,style={dance_floor=true,seats=true,orient=1}})
        local b=plan.dance_floor
        local c=plan.zone[1]
        local w,h=c.text:match('%((%d+)x(%d+)%)$')
        local z={id=13,location_id=41,x1=c.x,y1=c.y,x2=c.x+w-1,y2=c.y+h-1,z=5}
        local pieces={}
        for _, cell in ipairs(plan.build) do pieces[cell.x..':'..cell.y]=true end
        local function mask(_,x,y) return plan.tiles[x] and plan.tiles[x][y] == true end
        local F={id=41,flags={},getType=function() return 'INN_TAVERN' end,
            getContents=function() return {building_ids={13}} end}
        W.df={abstract_building_type={INN_TAVERN='INN_TAVERN'}}
        W.dfhack={buildings={containsTile=mask,findCivzonesAt=function() return {z} end},
            maps={getTileFlags=function() return {} end},world={getCurrentSite=function() return {buildings={F}} end}}
        local p={id=99,kind='tavern',z=5}
        modules['ai-builder']={tile_info=function(x,y)
            return {shape=mask(z,x,y) and 'FLOOR' or 'WALL',building=pieces[x..':'..y]}
        end,projects_read_only=function() return {list={p}} end}
        local saved={}
        modules['ai-util']={site_get=function(k,d) return saved[k] or d end,
            site_put=function(k,v) saved[k]=v; return true end}
        if W.project_dance then
            p.dance_floor=W.project_dance(plan,{x=0,y=0},5)
            assert(W.bind_dance(p,13,14))
        end
        W.reset()
        local actual=W.live_dance(z,41)
        assert(actual and actual.x1==b.x1 and actual.y1==b.y1, 'native reselection moved the planned rectangle')
        pieces[b.x1..':'..b.y1]=true
        local patch, uncertain=W.live_dance(z,41)
        assert(not patch and uncertain)
        pieces[b.x1..':'..b.y1]=nil
        z.id=14
        patch,uncertain=W.live_dance(z,41)
        assert(not patch and uncertain)
    ''', module_src('ai-layouts.lua'), (ROOT / 'lua' / 'ai-working-halls.lua').read_text(encoding='utf-8'),
        (ROOT / 'lua' / 'ai-seats.lua').read_text(encoding='utf-8'))


def native_scene(check: str):
    scene('''
        W.GAME.ground=native_ground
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
        W.df={item_type=enum,building_type=enum,civzone_type=enum,global={world={buildings={all={plot,food,metal}}}}}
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
        modules['ai-builder']={add_work_boxes=function() end,projects_read_only=function() return {list={}} end,
            deep_depot_data=function() return state.deep end,project_areas=function(p) return {p.area} end,
            anchor_of=function() return {x=0,y=0} end,cells_of=function() return {} end}
        local map=function(k) return native(k,{},S.shop_context(),S.gates(),function() return false end) end
        local read=function(k) return map(k).sources end
    ''' + check)


@test('The live reader distinguishes farm-grown cookable inputs, ore, bars, fuel and protected stock')
def _():
    native_scene('''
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


@test('A joined deep depot passage remains outside the F53 footprint and freight graph')
def _():
    native_scene('''
        modules['ai-builder'].projects_read_only=function() return {list={{kind='workshops',phase='done',area=rooms[2]}}} end
        state.deep={passage=true,tiles={},passage_boxes={{x1=20,y1=5,x2=20,y2=8,z=5}}}
        local M=map('Craftsdwarfs')
        assert(not M.allowed(20,5,5) and not M.pass(20,8,5), 'the joined passage counted as free hall and freight ground')
    ''')


@test('An exterior tile cannot credit a civic goal through its locked door')
def _():
    native_scene('''
        for x=23,25 do put(x,8,5) end
        local zone, door=box('Civzone',23,8),box('Door',23,8)
        local fitting=box('Table',25,8)
        zone.x2=25
        zone.type,zone.assigned_unit_id,zone.id='DiningHall',-1,815
        door.door_flags={forbidden=true,closed=true}
        table.insert(W.df.global.world.buildings.all,zone)
        table.insert(W.df.global.world.buildings.all,fitting)
        W.dfhack.buildings.containsTile=function(b,x,y) return x>=b.x1 and x<=b.x2 and y==b.y1 end
        W.dfhack.buildings.findAtTile=function(p)
            if p.y~=8 then return end
            if p.x==23 then return door end
            if p.x==25 then return fitting end
        end
        assert(#map('Kitchen').civic==0, 'the outside of a forbidden door counted as a destination')
        door.door_flags.forbidden,door.door_flags.operated_by_mechanisms=false,false
        assert(#map('Kitchen').civic>0, 'an openable civic entrance did not count')
    ''')


@test('A passable civic threshold needs a live interior route to a finished table')
def _():
    native_scene('''
        for x=23,25 do put(x,8,5) end
        local zone, door, fitting=box('Civzone',23,8),box('Door',24,8),box('Table',25,8)
        zone.type,zone.assigned_unit_id,zone.id,zone.x2='DiningHall',-1,815,25
        door.door_flags={forbidden=true,closed=true,operated_by_mechanisms=false}
        table.insert(W.df.global.world.buildings.all,zone)
        table.insert(W.df.global.world.buildings.all,fitting)
        W.dfhack.buildings.containsTile=function(b,x,y) return x>=b.x1 and x<=b.x2 and y==b.y1 end
        W.dfhack.buildings.findAtTile=function(p)
            if p.y~=8 then return end
            if p.x==24 then return door end
            if p.x==25 then return fitting end
        end
        assert(#map('Kitchen').civic==0, 'the open threshold credited a table behind a locked interior door')
        door.door_flags.forbidden=false
        local goals=map('Kitchen').civic
        assert(#goals==1 and goals[1].x==22 and goals[1].inside_steps==2)
        fitting.getBuildStage=function() return 0 end
        assert(#map('Kitchen').civic==0, 'an unfinished serving fitting counted')
    ''')


@test('A reachable finished guildhall statue is a civic fitting for craft shops')
def _():
    native_scene('''
        for x=23,25 do put(x,8,5) end
        local zone, door, fitting=box('Civzone',23,8),box('Door',24,8),box('Statue',25,8)
        zone.type,zone.id,zone.x2='MeetingHall',815,25
        door.door_flags={forbidden=false,closed=true,operated_by_mechanisms=false}
        W.df.abstract_building_type={GUILDHALL='GUILDHALL'}
        W.dfhack.world.getCurrentSite=function() return {buildings={{flags={},getType=function() return 'GUILDHALL' end,
            getContents=function() return {building_ids={815}} end}}} end
        table.insert(W.df.global.world.buildings.all,zone)
        table.insert(W.df.global.world.buildings.all,fitting)
        W.dfhack.buildings.containsTile=function(b,x,y) return x>=b.x1 and x<=b.x2 and y==b.y1 end
        W.dfhack.buildings.findAtTile=function(p)
            if p.y~=8 then return end
            if p.x==24 then return door end
            if p.x==25 then return fitting end
        end
        local goals=map('Craftsdwarfs').civic
        assert(#goals==1 and goals[1].x==22 and goals[1].inside_steps==2, 'the ordinary statue-furnished guildhall supplied no civic goal')
        assert(#map('Kitchen').civic==0, 'the guild statue stood in for a dining table')
        door.door_flags.forbidden=true
        assert(#map('Craftsdwarfs').civic==0, 'the statue behind a locked door still counted')
        door.door_flags.forbidden=false
        zone.type,zone.assigned_unit_id='DiningHall',-1
        W.dfhack.world.getCurrentSite=function() return {buildings={}} end
        assert(#map('Craftsdwarfs').civic==0, 'an ordinary dining room counted a statue in place of its fittings')
    ''')


def replacement_scene(check: str):
    scene('''
        local function zone(id,venue)
            return {id=id,location_id=venue,x1=2,y1=2,x2=8,y2=8,z=5}
        end
        local function venue(id,zid)
            return {id=id,flags={DOES_NOT_EXIST=false},getType=function() return 'INN_TAVERN' end,
                getContents=function() return {building_ids={zid}} end}
        end
        local a,b=zone(13,41),zone(14,42)
        local va,vb=venue(41,13),venue(42,14)
        local zones,site,unread={[13]=a,[14]=b},{buildings={va,vb}},false
        W.df={building={find=function(id) if unread and id==13 then error('unread old owner') end; return zones[id] end},
            abstract_building_type={INN_TAVERN='INN_TAVERN'}}
        W.dfhack={buildings={containsTile=function(z,x,y) return x>=z.x1 and x<=z.x2 and y>=z.y1 and y<=z.y2 end,
            findCivzonesAt=function() return {a,b} end}, maps={getTileFlags=function() return {} end},
            world={getCurrentSite=function() return site end}}
        local function project(id)
            return {id=id,kind='tavern',phase='done',dance_floor={x1=3,y1=3,x2=7,y2=7,z=5}}
        end
        local p,q=project(99),project(100)
        modules['ai-builder']={tile_info=function() return {shape='FLOOR'} end,
            projects_read_only=function() return {list={p,q}} end}
        assert(W.bind_dance(p,13,14))
        assert(W.bind_dance(q,14,15))
        W.reset()
        local floor, uncertain=W.live_dance(b,42)
        assert(not floor and uncertain, 'a live competing owner must keep the overlap blocked')
    ''' + check)


@test('A replacement dance floor retires only a definitively lost overlapping native owner')
def _():
    replacement_scene('''
        zones[13],site.buildings=nil,{vb}
        unread=true
        floor,uncertain=W.live_dance(b,42)
        assert(not floor and uncertain, 'an unread competing owner must keep the overlap blocked')
        unread=false
        W.reset()
        floor,uncertain=W.live_dance(b,42)
        assert(floor and floor.project==100 and floor.zone==14 and not uncertain, 'the extinct native pair blocked its replacement')
        q=project(100)
        assert(W.bind_dance(q,14,15))
        assert(not saved.book['99'] and saved.book['100'].zone==14, 'the next bind retained the definitively lost overlapping entry')
    ''')


@test('Reassigning a live native zone retires its former exact pairing after both sides agree')
def _():
    replacement_scene('''
        local vc=venue(43,13)
        site.buildings={va,vb,vc}
        zones[15]=zone(15,41)
        a.location_id,a.x1,a.x2=43,30,36
        floor,uncertain=W.live_dance(b,42)
        assert(not floor and uncertain, 'an inconsistent old venue list must retain the overlap guard')
        va.getContents=function() error('unread old venue membership') end
        floor,uncertain=W.live_dance(b,42)
        assert(not floor and uncertain, 'an unread membership must retain the overlap guard')
        va.getContents=function() return {building_ids={15}} end
        W.reset()
        floor,uncertain=W.live_dance(b,42)
        assert(floor and floor.project==100 and floor.zone==14 and not uncertain, 'the reassigned native pair blocked its replacement')
        q=project(100)
        assert(W.bind_dance(q,14,15))
        assert(not saved.book['99'] and saved.book['100'].venue==42, 'the next bind retained the reassigned pair')
    ''')


if __name__ == '__main__':
    finish()
