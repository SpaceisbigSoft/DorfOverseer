"""The PR6 readers keep deliberate movement and attribution tied to native IDs."""

from pathlib import Path

from harness import finish, need_lua, test


SOURCE = Path(__file__).resolve().parents[1] / 'lua' / 'ai-scenario-pr6.lua'


def native(source):
    need_lua()
    from lupa.lua53 import LuaRuntime

    LuaRuntime().execute(source, SOURCE.read_text(encoding='utf-8'))


@test('discarding the corpse sample cannot replay its move or credit a different destination')
def _():
    native(r'''
        local source = ...
        for _, result in ipairs({'exact', 'misplaced', 'error'}) do
            local unit = {id=12, counters={death_id=18}, pos={x=21,y=31,z=17}}
            local event = {id=18, type=4, site=17, victim=12, event_year=0, event_time=100,
                           world_x=4221,world_y=3431,world_z=3017}
            local item = {id=29, unit_id=12, pos={x=21,y=31,z=17}, flags={on_ground=true}}
            local tick, moved = 100, 0
            local function copy(value)
                if type(value) ~= 'table' then return value end
                local out = {}
                for k,v in pairs(value) do out[k]=copy(v) end
                return out
            end
            local P = {now=function() return tick end, pos=copy, same_group=function() return true end,
                try=function(fn, ...)
                    local ok, value=pcall(fn,...)
                    if ok then return value end
                end}
            local M = {['ai-scenario-probe-services']=P,
                ['ai-scenario-dangers']={stage=function() return {ok=true,bodies={12}} end},
                ['ai-builder']={tile_info=function() return {shape='FLOOR',hidden=false,liquid=false} end}}
            local env = setmetatable({reqscript=function(n) return assert(M[n],n) end,
                df={unit={find=function() return unit end}, incident={find=function() return event end},
                    incident_type={Death=4}, item={find=function() return item end},
                    global={plotinfo={site_id=17}, world={cur_savegame={save_dir='AI Run X'},items={other={CORPSE={item}}}}}},
                dfhack={isMapLoaded=function() return true end, units={isDead=function() return true end},
                    maps={isValidTilePos=function() return true end}, items={
                        getPosition=function(i) return i.pos.x,i.pos.y,i.pos.z end,
                        moveToGround=function(i,p)
                            moved = moved+1
                            assert(i.id==29 and p.x==23 and p.y==31 and p.z==17)
                            i.pos={x=p.x+(result=='misplaced' and 1 or 0),y=p.y,z=p.z}
                            if result=='error' then error('native read interrupted after placing the corpse') end
                            return true
                        end}}, xyz2pos=function(x,y,z) return {x=x,y=y,z=z} end}, {__index=_G})
            assert(load(source,'@pr6','t',env))()
            local c,T = env.CASES.corpse,{outside=function() return false end}
            local mark = {site=17,load='AI Run X',start=100}
            local run = assert(c.prepare({},false,T,mark))
            run.identity,P.RUN=mark,run
            -- The unit pointer is no longer at the death tile when the timer first looks.
            unit.pos={x=40,y=40,z=17}
            tick=125
            c.read(run,T,tick,os.clock()+1)
            assert(run.numbers.corpse_id==29)
            tick=150
            c.read(copy(run),T,tick,os.clock()+1)  -- emulate discarding the draft after the call ran late
            assert(moved==1)
            tick=175
            local end_read=copy(run)
            c.read(end_read,T,tick,os.clock()+1)
            assert(moved==1,'the discarded sample replayed the native move')
            assert(end_read.ids.death.x==21 and end_read.ids.death_world.x==4221)
            assert(end_read.ids.destination.x==23)
            if result~='exact' then
                assert(end_read.numbers.moved_tiles==nil and end_read.void)
            else
                assert(end_read.numbers.moved_tiles==2 and end_read.ids.after.x==23)
            end
        end
    ''')


@test('a cancelled assembly and a nearby same-subtype instrument leave exact output unproved')
def _():
    native(r'''
        local source=...
        local part={id=9,getType=function() return 8 end,getSubtype=function() return 2 end,getStackSize=function() return 1 end}
        local reagent={getType=function() return 0 end,quantity=1,item_type=8,item_subtype=2,flags={}}
        local raw={id='PIPES'}
        local stock={{id=44,subtype=raw,flags={},pos={x=10,y=12,z=13}}}
        local job={id=8,job={order_id=5,reaction_name='MAKE_PIPES',items={{item=part,job_item_idx=0,role=1}}}}
        local P={jobs=function() return {job} end,building_pos=function() return {x=10,y=12,z=13} end,
                 near=function() return true end}
        local env=setmetatable({reqscript=function() return P end,
            df={item_type={INSTRUMENT=4},reaction_reagent_type={item=0},job_role_type={Reagent=1},
                global={world={items={other={INSTRUMENT=stock}},raws={itemdefs={instruments={[0]=raw}},
                    reactions={reactions={{code='MAKE_PIPES',reagents={[0]=reagent,[1]=reagent},
                        products={{item_type=4,item_subtype=0}}}}}}}}},
            dfhack={job={getHolder=function() return {id=7} end},items={getPosition=function(i) return i.pos.x,i.pos.y,i.pos.z end}}},
            {__index=_G})
        assert(load(source,'@pr6','t',env))()
        local c=env.CASES.instrument
        local run={orders={[5]='MAKE_PIPES'},raw=raw.id,parts=1,first=42,numbers={},ids={}}
        assert(c.read(run,nil,125,os.clock()+1))
        assert(run.numbers.parts_seen==1)
        P.jobs=function() return {} end  -- the assembly was cancelled, not completed
        assert(c.read(run,nil,150,os.clock()+1))
        assert(run.numbers.instrument_id==nil and run.unavailable)
        -- A distinct item in the right reagent slot is insufficient when its subtype is wrong.
        P.jobs=function() return {job} end
        part.getSubtype=function() return 3 end
        run={orders={[5]='MAKE_PIPES'},raw=raw.id,parts=1,first=42,numbers={},ids={}}
        assert(c.read(run,nil,175,os.clock()+1))
        assert(not run.numbers.parts_seen and not run.numbers.instrument_id)
    ''')


@test('vault custody needs a transfer into the exact chest and a closed horizontal and vertical boundary')
def _():
    native(r'''
        local source=...
        local z={id=16,x1=20,x2=21,y1=30,y2=31,z=18}
        local door={id=17,centerx=19,centery=30,z=18,getType=function() return 3 end,door_flags={forbidden=true,closed=true}}
        local chest={id=18,centerx=21,centery=30,z=18,getType=function() return 4 end,contained_items={}}
        for _, b in ipairs({door,chest}) do
            b.getBuildStage, b.getMaxBuildStage = function() return 1 end, function() return 1 end
        end
        local slab={id=19,engraving_type=6,flags={},pos={x=22,y=30,z=18}}
        local holder, breach
        local buildings={[16]=z,[17]=door,[18]=chest}
        local P={inside=function(box,p)
                    return box and p and p.z==box.z and p.x>=box.x1 and p.x<=box.x2 and p.y>=box.y1 and p.y<=box.y2
                 end,building_pos=function(b) return {x=b.centerx,y=b.centery,z=b.z} end}
        local M={['ai-scenario-probe-services']=P,
            ['ai-artifacts']={ai_rooms=function() return {{zone_id=16,secure=true,doors=1,outside=false,visitors=false}} end},
            ['ai-builder']={tile_info=function(x,y,level)
                local shape='WALL'
                if level==18 and y==30 and x>=18 and x<=21 or level==18 and y==31 and x>=20 and x<=21 then shape='FLOOR' end
                if breach and x==21 and y==31 and level==18 then shape='STAIR_UP' end
                return {shape=shape,hidden=false,liquid=false}
            end}}
        local env=setmetatable({reqscript=function(n) return assert(M[n],n) end,
            df={building={find=function(id) return buildings[id] end},building_type={[3]='Door',[4]='Box'},
                building_item_role_type={TEMP=0,TEMP_PRINTHIDDEN=1},
                item={find=function(id) if id==19 then return slab end end},slab_engraving_type={Secrets=6},
                global={world={items={other={SLAB={slab}}}}}},
            dfhack={items={getPosition=function(it) return it.pos.x,it.pos.y,it.pos.z end,
                    getHolderBuilding=function() return holder end},
                    buildings={findAtTile=function(p) if p.x==19 and p.y==30 and p.z==18 then return door end end}},
            xyz2pos=function(x,y,level) return {x=x,y=y,z=level} end}, {__index=_G})
        assert(load(source,'@pr6','t',env))()
        local c=env.CASES.secret_slab
        local args={vault_zone=16,vault_door=17,vault_chest=18,item_id=19}
        local T={interior_group=function() return 12 end,group=function(p) return p.x==18 and 12 or 13 end}
        holder=chest
        chest.contained_items={{item=slab,use_mode=0}}
        assert(not c.prepare(args,false,T))  -- already held does not witness transfer
        holder=nil
        local run=assert(c.prepare(args,false,T))
        holder=chest
        slab.pos={x=21,y=30,z=18}
        door.door_flags.closed=false
        c.read(run,T,125,os.clock()+1)
        assert(run.numbers.custody~=1)
        door.door_flags.closed=true
        breach=true
        c.read(run,T,150,os.clock()+1)
        assert(run.numbers.custody~=1)
        breach=false
        c.read(run,T,175,os.clock()+1)
        assert(run.numbers.custody==1 and run.numbers.vault_chest==18)
    ''')


if __name__ == '__main__':
    finish()
