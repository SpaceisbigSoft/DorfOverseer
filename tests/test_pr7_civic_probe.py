"""Numbered civic circuit scenes through the offline launcher."""

import sys
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from harness import finish, need_lua, test

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))
from scenario_bench import SCENARIOS  # noqa: E402
from scenario_bench import one_slot  # noqa: E402
from scenario_fake import play  # noqa: E402
from scenario_pr7 import SCENARIOS as CIVIC  # noqa: E402


@test("the civic circuit registers each native question separately")
def _():
    assert SCENARIOS["p7_finish_noise"]["probe_code"] == "P7.1"
    assert SCENARIOS["p7_roof_crops"]["probe_code"] == "P7.12"
    assert {sc["probe_code"] for sc in CIVIC.values()} == {f"P7.{i}" for i in range(1, 13)}


@test("each civic scene runs from the offline bench to a numbered verdict even after a refusal")
def _():
    for name, sc in CIVIC.items():
        for how, label in (("void", "VOID"), ("pass", "SHOWN"), ("fail", "NOT SHOWN")):
            out = play(name, how, log=lambda _: None)
            assert out["outcome"] == how and out["dry_run"] is True, (name, out["reasons"])
            assert out["probe_code"] == sc["probe_code"] and "samples=" in out["probe_line"]
            assert out["probe_line"].startswith(f"{out['probe_code']} {label}:")


@test("the batch does not skip a numbered trial using a refusal from another copy")
def _():
    with TemporaryDirectory(dir=ROOT.parent) as temp:
        names = ["p7_finish_noise", "p7_roof_crops"]
        args = SimpleNamespace(slot_dir=temp, game_dir=str(Path(temp) / "game"), save="fort B", days=None,
                               out_dir=str(Path(temp) / "verdicts"), args="", minutes=None)
        started = []

        def launch(cmd):
            name = cmd[cmd.index("--scenario") + 1]
            assert "--check-for" not in cmd
            out = play(name, "void" if not started else "pass", log=lambda _: None)
            started.append(name)
            if len(started) == 1:
                out["staging"] = {names[1]: {"says": "never", "why": "a different copy said no"}}
            Path(cmd[cmd.index("--out") + 1]).write_text(json.dumps(out), encoding="utf-8")
            return SimpleNamespace(wait=lambda timeout: 0)

        one_slot(args, names, launch)
        assert started == names
        summary, = Path(args.out_dir).glob("*/batch.json")
        rows = json.loads(summary.read_text(encoding="utf-8"))["runs"]
        assert [r["probe_code"] for r in rows] == ["P7.1", "P7.12"]
        assert all(r["dry_run"] and r["probe_line"] for r in rows)


def lua_readers():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    for suffix, key in (("probe", "PROBE"), ("pr7", "PR7"), ("pr7-read", "READ"),
                        ("pr7-ground", "GROUND"), ("pr7-views", "VIEWS")):
        src = (ROOT / f"lua/ai-scenario-{suffix}.lua").read_text(encoding="utf-8")
        lua.execute("local key, src = ...; _G[key] = setmetatable({}, {__index = _G}); assert(load(src, key, 't', _G[key]))()", key, src)
    lua.execute(r"""
    function xyz2pos(x,y,z) return {x=x,y=y,z=z} end
    function key(x,y,z) return x..','..y..','..z end
    ZONES, UNITS, THINGS, BUILDINGS, ACTS, FIELDS, BLOCKS = {}, {}, {}, {}, {}, {}, {}
    B={tile_info=function(x,y,z) return FIELDS[key(x,y,z)] or {shape='FLOOR',material='CONSTRUCTION'} end}
    U={item_pos=function(it) return it.pos.x,it.pos.y,it.pos.z end}
    function make(id,kind,x,y,z,w,h)
        local b={id=id,kind=kind,centerx=x,centery=y,z=z,x1=x,y1=y,x2=x+w-1,y2=y+h-1,assigned_unit_id=-1,
                 getType=function(self) return self.kind end,getBuildStage=function() return 1 end,getMaxBuildStage=function() return 1 end}
        BUILDINGS[id]=b
        return b
    end
    function zone(group,id,x,y,z,w,h)
        local b = make(id,'Civzone',x,y,z,w,h)
        ZONES[group]=ZONES[group] or {}
        table.insert(ZONES[group],b)
        return b
    end
    function add(id,ty,x,y,z)
        local b=make(id,ty,x,y,z,1,1)
        THINGS[key(x,y,z)]=b
        return b
    end
    function in_box(b,x,y) return x>=b.x1 and x<=b.x2 and y>=b.y1 and y<=b.y2 end
    function unit(id,x,y,z)
        local u={id=id,pos=xyz2pos(x,y,z),counters={unconscious=0},counters2={hunger_timer=0},inventory={},job={},
                 status={current_soul={personality={emotions={}}},eat_history={food={}}}}
        UNITS[id]=u
        return u
    end
    function citizens()
        local out={}
        for _,u in pairs(UNITS) do if not u.grazer then out[#out+1]=u end end
        return out
    end
    function location(id,kind,z)
        local c={building_ids={z.id},location_value=2000}
        return {id=id,flags={},getType=function() return kind end,getContents=function() return c end}
    end
    local kinds=setmetatable({}, {__index=function(_,k) return k end})
    df={building_type=kinds,job_type=kinds,abstract_building_type=kinds,activity_event_type=kinds,performance_event_type=kinds,
        performance_participant_type=kinds,unit_thought_type=kinds,item_type=kinds,inv_item_role_type=kinds,job_role_type=kinds,
        general_ref_type=kinds,job_type_class=kinds,building={find=function(id) return BUILDINGS[id] end},unit={find=function(id) return UNITS[id] end},
        global={cur_year=250,cur_year_tick=25,world={buildings={other=ZONES},jobs={list={}},activities={all=ACTS},
                    items={other={BOULDER={},PLANT={}}},units={active={}},plants={all={}}}}}
    SITE={buildings={}}
    dfhack={buildings={findAtTile=function(p) return THINGS[key(p.x,p.y,p.z)] end,containsTile=in_box},
        maps={getTileFlags=function(p) return {hidden=false,outside=false,light=true,subterranean=false,flow_size=0} end},
        world={getCurrentSite=function() return SITE end},units={getCitizens=citizens,isDead=function() return false end,
            isCitizen=function(u) return not u.grazer end,isOwnCiv=function() return true end,isTame=function() return true end,
            isGrazer=function(u) return u.grazer end,getGeneralRef=function(u) return {building_id=u.pen} end},
        job={getWorker=function(j) return j.worker end,getHolder=function(j) return j.holder end}}
    T={interior_group=function() return 1 end,group=function() return 1 end}
    WATCH={}
    reqscript=function(n)
        local out={['ai-scenario-pr7-read']=READ,['ai-scenario-pr7']=PR7,['ai-scenario-pr7-ground']=GROUND,
                   ['ai-scenario-pr7-views']=VIEWS,['ai-builder']=B,['ai-util']=U,
                   ['ai-scenario-scenes']={begin_scene=function(op,s,beat,fn) WATCH={op=op,scene=s,tick=fn}; return WATCH end},
                   ['ai-noble-demands']={zone_worth=function() return 571 end,engravings_on=function() return {} end}}
        return assert(out[n],n)
    end
    function stage(name)
        local got=PROBE.stage({trial=name},false,T)
        assert(got.ok,got.error)
    end
    function sample()
        WATCH.tick(WATCH,WATCH.scene)
        assert(not WATCH.scene.unread,WATCH.scene.unread)
        return WATCH.scene.values
    end
    """)
    return lua


@test("native venue snapshots require meals, dance roles and live guild events in their own zones")
def _():
    lua = lua_readers()
    src = (ROOT / "lua/ai-seats.lua").read_text(encoding="utf-8")
    lua.execute(r"""
    local old=reqscript
    local SEATS=setmetatable({}, {__index=_G})
    assert(load(...,'seats','t',SEATS))()
    reqscript=function(n) if n=='ai-seats' then return SEATS end return old(n) end
    local d=zone('ZONE_DINING_HALL',10,10,10,1,5,5)
    add(100,'Table',10,11,1); add(101,'Chair',11,11,1)
    local eater=unit(1,11,11,1)
    stage('meals')
    eater.job.current_job={id=19,job_type='Eat'}
    assert(sample().eat_jobs==1 and sample().meals==0)
    eater.status.eat_history.food={{year=250,year_time=26,item_type='FOOD'}}
    assert(sample().meals==1)
    local t=zone('ZONE_MEETING_HALL',11,20,20,1,6,6)
    local g=zone('ZONE_MEETING_HALL',12,30,30,1,5,5)
    SITE.buildings={location(31,'INN_TAVERN',t),location(32,'GUILDHALL',g)}
    local ev={type='MUSIC',bld_id=11,building_id=12,flags={},activity_id=8,event_id=2,participant_actions={{type='DANCER',unit_id=1}},
              getType=function(self) return self.kind end,kind='Performance',participants={units={1}}}
    ACTS[1]={events={ev}}
    eater.pos=xyz2pos(21,21,1)
    stage('dance')
    assert(sample().dances==0)
    ev.type='DANCE'
    assert(sample().dances==1 and sample().dancers==1)
    stage('guild')
    ev.kind='SkillDemonstration'
    assert(sample().demonstrations==0)
    eater.pos=xyz2pos(31,31,1)
    local proof=sample()
    assert(proof.demonstrations==1 and proof.participants==1 and proof.guild_value==2000)
    """, src)


@test("noise compares occupied beds and fits count a resident and an actual restrained prisoner")
def _():
    lua = lua_readers()
    lua.execute(r"""
    local near,far=unit(1,10,10,1),unit(2,25,25,1)
    add(19,'Bed',10,10,1); add(20,'Bed',25,25,1)
    for _,u in ipairs({near,far}) do u.counters.unconscious=50; u.job.current_job={id=40+u.id,job_type='Sleep'} end
    local j={id=21,job_type='SmoothWall',pos=xyz2pos(11,10,1),flags={noise=true},worker=unit(3,12,10,1)}
    df.global.world.jobs.list.next={item=j}
    stage('finish_noise')
    assert(sample().near_bed_samples==1 and WATCH.scene.values.far_bed_samples==1)
    near.counters.unconscious=0; near.job.current_job=nil
    near.status.current_soul.personality.emotions={{year=250,year_tick=26,thought='SleepNoise'}}
    local n=sample()
    assert(n.noise_thoughts==1 and n.near_wakes==1 and n.far_wakes==0)
    local bedroom=zone('ZONE_BEDROOM',25,9,9,1,3,3)
    bedroom.assigned_unit_id=near.id
    add(26,'Cabinet',9,9,1)
    stage('rooms')
    assert(sample().room_value==571 and WATCH.scene.values.fittings==2 and WATCH.scene.values.visits==1)
    local prison=zone('ZONE_DUNGEON',27,40,40,1,3,3)
    local chain=add(28,'Chain',41,41,1)
    local prisoner=unit(4,41,41,1)
    chain.assigned=prisoner
    add(29,'Chair',40,40,1)
    stage('cells')
    assert(sample().occupied==0)
    chain.chained=prisoner
    local hold=sample()
    assert(hold.occupied==1 and hold.care_approach>0 and hold.fittings==1)
    """)


MAP_UI = r"""
    local width, level, cell = 90, 3, nil
    local dismissed, restores = 0, 0
    local fail_read, fail_restore = false, false
    local parent={}
    local function viewport()
        if fail_read then error('viewport is gone') end
        return {width=width,height=35,z=level,isVisibleXY=function() return true end,
            isVisible=function(self,p) return p.z==self.z end,
            tileToScreen=function(self,p) return xyz2pos(p.x-10,p.y-10,p.z-self.z) end,
            centerOn=function(self,p) return {set=function() level=p.z end} end,
            set=function(self)
                restores=restores+1
                if fail_restore then error('cannot restore lost viewport') end
                level=self.z
            end}
    end
    local gui={ZScreen={},simulateInput=function(_,k) width=k=='ZOOM_OUT' and 100 or 90 end}
    local guide={Viewport={get=viewport},renderMapOverlay=function(pen,rect)
        local got=pen(xyz2pos(rect.x1,rect.y1,level))
        if got then cell={ch=88,fg=got.fg} end
    end}
    function defclass()
        local c={ATTRS=function() end}
        c.__index=c
        c.show=function(self) self.parent=parent; UI=self end
        c.isActive=function(self) return not self.closed end
        c.dismiss=function(self) assert(not self.closed); self.closed=true; dismissed=dismissed+1 end
        return setmetatable(c,{__call=function(cls) return setmetatable({},cls) end})
    end
    local old=reqscript
    reqscript=function(n) if n=='ai-gates' then return {fort_interior=function() return {x=14,y=15,z=3,group=1} end} end return old(n) end
    function require(n) if n=='gui' then return gui elseif n=='gui.dwarfmode' then return guide end error(n) end
    df.viewscreen_dwarfmodest={is_instance=function(_,p) return p==parent end}
    dfhack.gui={getCurViewscreen=function() return parent end}
    dfhack.maps.isValidTilePos=function() return true end
    dfhack.screen={getWindowSize=function() return 120,50 end,findGraphicsTile=function() return nil end,inGraphicsMode=function() return false end,
                    readTile=function() return cell or {ch=46,fg=7} end}
    local dc={seek=function(self) return self end,string=function() end}
    local function render() cell=nil; UI:onRenderFrame(dc) end
"""


@test("palette compare keeps the actual room mask and map readback changes across zoom and z")
def _():
    lua = lua_readers()
    lua.execute(MAP_UI + r"""
    local z=zone('ZONE_DINING_HALL',5,14,15,3,4,4)
    df.global.world.items.other.BOULDER={{mat_type=0,mat_index=1,flags={}},{mat_type=0,mat_index=2,flags={}}}
    dfhack.constructions={findAtTile=function(p)
        if p.y==15 and (p.x==14 or p.x==15) then return {mat_type=0,mat_index=p.x-13} end
    end}
    dfhack.matinfo={decode=function(_,i) return {material={state_color={Solid=i}}} end}
    df.descriptor_color={find=function(i) return {red=i/2,green=0,blue=0} end}
    stage('palette')
    assert(sample().local_colors==2 and WATCH.scene.values.plans==2)
    z.x2=z.x2-1
    WATCH.tick(WATCH,WATCH.scene)
    assert(WATCH.scene.unread:find('fixed native room'))

    stage('map_markers')
    for _=1,3 do render() sample() end
    assert(WATCH.scene.values.aligned_zooms==2 and WATCH.scene.values.hidden_wrong_z==1 and WATCH.done)
    assert(dismissed==1 and width==90 and level==3)
    """)


@test("marker cleanup dismisses its screen when the viewport read or camera restore fails")
def _():
    lua = lua_readers()
    lua.execute(MAP_UI + r"""
    local trial=VIEWS.map_markers
    for _, failure in ipairs({'read', 'restore', 'both'}) do
        local a=assert(trial.anchor())
        assert(trial.start(a))
        render()
        trial.read(a)
        assert(a.zoom_sent and a.screen==UI and UI:isActive())
        fail_read, fail_restore = failure~='restore', failure~='read'
        local before_restore, before_dismiss=restores,dismissed
        local ok=pcall(trial.stop,a)
        local clean=ok and a.screen==nil and not UI:isActive() and dismissed==before_dismiss+1
        assert(clean, 'screen survived '..failure..' failure')
        assert(restores==before_restore+1, 'camera restore was not attempted')
        trial.stop(a)
        assert(dismissed==before_dismiss+1)
        fail_read, fail_restore, width = false, false, 90
    end
    """)


@test("unloading a map ends the marker scene before the old timer can sample the next map")
def _():
    lua = lua_readers()
    scenes = (ROOT / "lua/ai-scenario-scenes.lua").read_text(encoding="utf-8")
    lua.execute(MAP_UI + r"""
    SC_MAP_LOADED, SC_MAP_UNLOADED = 3, 4
    local loaded, due = true, {}
    dfhack.isMapLoaded=function() return loaded end
    dfhack.timeout=function(_, _, fn) due[#due+1]=fn end
    dfhack.onStateChange={}
    local scenes=setmetatable({}, {__index=_G})
    assert(load(...,'scenes','t',scenes))()
    local old=reqscript
    reqscript=function(n) if n=='ai-scenario-scenes' then return scenes end return old(n) end
    local function change(sc)
        for _, fn in pairs(dfhack.onStateChange) do fn(sc) end
    end
    assert(PROBE.stage({trial='map_markers'},true,T).ok and not UI and not scenes.facts() and not next(dfhack.onStateChange))
    stage('map_markers')
    render()
    due[1]()
    assert(width==100 and scenes.facts().scene.values.samples==1 and UI:isActive())
    change(SC_MAP_LOADED)
    assert(UI:isActive())
    loaded, fail_read, fail_restore = false, true, true
    change(SC_MAP_UNLOADED)
    assert(dismissed==1 and not UI:isActive() and not scenes.facts(), 'map unload left the overlay or its scene alive')
    assert(not next(dfhack.onStateChange))
    loaded = true
    change(SC_MAP_LOADED)
    due[2]()
    assert(#due==2 and dismissed==1 and not scenes.facts())

    fail_read, fail_restore, width = false, false, 90
    stage('map_markers')
    local other=scenes.begin_scene('other', {}, 25, function() end, T)
    loaded = false
    change(SC_MAP_UNLOADED)
    assert(dismissed==2 and not UI:isActive() and scenes.S==other)
    """, scenes)


@test("native delivery movement and covered crop harvest use the exact worker and item readback")
def _():
    lua = lua_readers()
    lua.execute(r"""
    local yard={x1=19,x2=25,y1=19,y2=25,z=1,hive_open=true}
    local old=reqscript
    reqscript=function(n) if n=='ai-walled-yards' then return {hive_yards=function() return {yard} end} end return old(n) end
    df.job_type={attrs={HAUL={type='Hauling'}},HarvestPlants='HarvestPlants'}
    local u,v=unit(1,10,10,1),unit(2,16,20,1)
    local shop=add(5,'Workshop',14,10,1)
    local load1={id=30,pos=xyz2pos(10,10,1)}, load2
    load2={id=31,pos=xyz2pos(16,20,1)}
    df.item={find=function(i) return i==30 and load1 or load2 end}
    local function job(id,w,it,p,h)
        local j={id=id,worker=w,job_type='HAUL',items={{role='Hauled',item=it}},pos=p,holder=h}
        w.job.current_job=j
        return j
    end
    df.global.world.jobs.list.next={item=job(51,u,load1,xyz2pos(14,10,1),shop),
        next={item=job(52,v,load2,xyz2pos(21,20,1))}}
    stage('deliveries'); sample()
    u.pos.x,v.pos.x=11,17; sample()
    u.inventory={{mode='Hauled',item=load1}}; v.inventory={{mode='Hauled',item=load2}}; sample()
    u.pos.x,v.pos.x=12,18; sample()
    u.inventory,v.inventory={},{}
    u.job.current_job,v.job.current_job=nil,nil
    load1.pos,load2.pos=xyz2pos(14,10,1),xyz2pos(21,20,1)
    local result=sample()
    assert(result.shop_deliveries==1 and result.yard_deliveries==1 and result.empty_steps==2 and result.loaded_steps==2)

    local crop=make(90,'FarmPlot',30,30,1,2,2)
    crop.plant_id={[0]=7}
    df.plant_raw={find=function() return {} end}
    B.farm_plot_buildings=function() return {crop} end
    B.current_season=function() return 0 end
    B.crop_underground=function() return false end
    local f=dfhack.maps.getTileFlags
    dfhack.maps.getTileFlags=function(p)
        local flags=f(p); if p.x==30 and p.y==30 then flags.light=false end; return flags
    end
    assert(not PROBE.stage({trial='roof_crops'},true,T).ok)
    dfhack.maps.getTileFlags=f
    stage('roof_crops')
    u.pos=xyz2pos(30,30,1)
    u.job.current_job={id=60,job_type='HarvestPlants',pos=u.pos}
    assert(sample().harvests==0)
    local fresh={id=61,mat_index=7,getType=function() return 'PLANT' end}
    u.inventory={{mode='Hauled',item=fresh}}
    assert(sample().harvests==1 and WATCH.scene.values.daylight_tiles==4)
    """)


@test("a pasture move needs a native assignment and a grove needs intact walls and the same growth")
def _():
    lua = lua_readers()
    lua.execute(r"""
    local a=zone('ZONE_PEN',1,5,5,1,4,4)
    local b=zone('ZONE_PEN',2,15,15,1,4,4)
    a.spec_sub_flag={active=true}; b.spec_sub_flag={active=true}
    local u=unit(5,6,6,1)
    u.grazer,u.pen=true,a.id
    a.assigned_units,b.assigned_units={u.id},{}
    df.global.world.units.active={u}
    local grown=false
    B.grass_at=function(x,y) return x>=15 or grown end
    stage('pasture')
    u.pos=xyz2pos(16,16,1)
    assert(sample().moved==0)
    u.pen,b.assigned_units=b.id,{u.id}
    assert(sample().moved==1 and WATCH.scene.values.grass_returned==0)
    grown=true
    assert(sample().grass_returned==16 and WATCH.scene.values.hunger_reads==1)

    local grove=zone('ZONE_MEETING_HALL',70,25,25,3,3,3)
    local g={pos=xyz2pos(26,26,3),material=12,tree_info={body_height=1}}
    df.global.world.plants.all={g}
    dfhack.maps.getTileFlags=function() return {feature_global=true,subterranean=true,hidden=false} end
    dfhack.maps.getPlantAtTile=function() return g end
    dfhack.designations={isPlantMarked=function() return false end}
    for x=24,28 do for y=24,28 do for z=3,5 do
        if x==24 or x==28 or y==24 or y==28 then FIELDS[key(x,y,z)]={shape='WALL'} end
    end end end
    for _,x in ipairs({24,28}) do
        FIELDS[key(x,26,3)]={shape='FLOOR'}
        add(100+x,'Door',x,26,3).door_flags={forbidden=false,operated_by_mechanisms=false}
    end
    unit(6,25,25,3)
    stage('grove')
    assert(sample().grew==0 and WATCH.scene.values.doors==2)
    g.tree_info.body_height=2
    assert(sample().grew==1 and WATCH.scene.values.visits==1)
    FIELDS[key(24,24,4)]={shape='EMPTY'}
    WATCH.tick(WATCH,WATCH.scene)
    assert(WATCH.scene.unread:find('live protection'))
    """)


if __name__ == "__main__":
    sys.exit(finish())
