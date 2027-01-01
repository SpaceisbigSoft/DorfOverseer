"""PR2 through the normal offline bench launcher."""

import json
import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from harness import finish, need_lua, test

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))
import scenario_bench as bench  # noqa: E402
from scenario_fake import FakeSlot, play  # noqa: E402
from scenario_pr2 import SCENARIOS  # noqa: E402


@test("P2 haunted work has a registered launcher and a numbered readback")
def _():
    assert "p2_haunted_jobs" in bench.SCENARIOS
    run = bench.SCENARIOS["p2_haunted_jobs"]
    assert run["probe_code"] == "P2.1"


@test("each numbered trial reaches the launcher and all three outcome paths offline")
def _():
    for name, sc in SCENARIOS.items():
        for how, words in (("pass", "SHOWN"), ("fail", "NOT SHOWN"), ("void", "VOID")):
            res = play(name, how, log=lambda _: None)
            assert res["outcome"] == how, (name, res["reasons"])
            assert res["probe_code"] == sc["probe_code"] and res["dry_run"] is True
            assert res["probe_line"].startswith(f"{sc['probe_code']} {words}:") and "Offline fixture" in res["probe_line"]
            assert "samples=" in res["probe_line"]
            if how == "void":
                assert "native trial precondition was refused" in res["probe_line"]


@test("a declined trial closes its fake slot before a second trial runs")
def _():
    calls = []
    for name, how in (("p2_haunted_jobs", "void"), ("p2_plant_supply", "pass")):
        slot = FakeSlot(name, how, {"probe_error": "not a reanimating tile"})
        result = bench.Play(slot, name, clock=slot.clock, sleep=slot.sleep, log=lambda _: None).run()
        assert result["outcome"] == how
        calls.extend(slot.calls)
    assert calls.count("prepare") == 2 and calls.count("close") == 2
    assert calls.index("close") < calls.index("round3_probe:plant_supply")


@test("the checkpoint is a marked new copy for each trial and leaves source bytes and stamps intact")
def _():
    with TemporaryDirectory(dir=ROOT.parent) as folder, patch("save_check.damage", return_value=None):
        game = Path(folder)
        source = game / "save" / "fort B"
        source.mkdir(parents=True)
        (source / "world.sav").write_bytes(b"offline source save")
        before = bench.stamps(source)
        copies = []
        with patch("dfhack.save_root", return_value=source.parent):
            for name in SCENARIOS:
                slot = bench.Slot(game, game, str(source), name, now=datetime(2026, 12, 31))
                slot.make_copy()
                copies.append(slot.copy)
                record = json.loads((slot.copy / "ai-scenario.json").read_text(encoding="utf-8"))
                assert record["scenario"] == name and record["scenario_copy_of"] == str(source)
                assert (slot.copy / "world.sav").read_bytes() == (source / "world.sav").read_bytes()
        assert len(set(copies)) == len(SCENARIOS) and bench.stamps(source) == before


@test("native P2 stage checks refuse bad ground; a dry stage leaves jobs alone")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    for module, global_name in (("probe", "PROBE"), ("pr2", "PR2")):
        src = (ROOT / f"lua/ai-scenario-{module}.lua").read_text(encoding="utf-8")
        lua.execute("local name, src = ...; _G[name] = setmetatable({}, {__index = _G}); assert(load(src, name, 't', _G[name]))()", global_name, src)
    lua.execute(r"""
    local part = {id=9, unit_id=5, corpse_flags={rottable=true}, flags={}}
    local u = {id=5, pos={x=10,y=10,z=3}, dead=true, undead=false}
    local job = {id=12, job_type=1}
    local region = {reanimating=false}
    local world = {jobs={list={next={item=job}}}, items={other={CORPSEPIECE={part}, CORPSE={}}}}
    df = {global={world=world}, job_type={[1]='ShearCreature'}, unit={find=function() return u end},
        item={find=function() return part end}, world_region={find=function() return region end}}
    dfhack = {maps={getTileBiomeRgn=function() return 1,2 end, getRegionBiome=function() return {region_id=1} end},
        units={getCitizens=function() return {u} end, isDead=function(k) return k.dead end,
               isUndead=function(k) return k.undead end, isActive=function() return true end},
        job={getWorker=function() return nil end, removeJob=function(j) assert(j == job); world.jobs.list.next=nil; return true end}}
    local state, beat
    reqscript = function(n)
        if n=='ai-scenario-pr2' then return PR2 end
        if n=='ai-util' then return {item_pos=function() return 10,10,3 end} end
        if n=='ai-scenario-scenes' then return {begin_scene=function(_, row, _, tick) state,beat=row,tick end} end
        error(n)
    end
    local a, T = {trial='haunted_jobs'}, {outside=function() return false end}
    local no = PROBE.stage(a, true, T)
    assert(not no.ok and no.never and no.error:find('verified reanimating'))
    region.reanimating = true
    assert(PROBE.stage(a, true, T).ok and world.jobs.list.next and not state)
    assert(PROBE.stage(a, false, T).ok and not world.jobs.list.next and state.values.samples==0)
    beat(nil, state)
    assert(state.values.cancelled==1 and state.values.raw_raised==0)
    part=nil
    beat(nil, state)
    assert(state.values.raw_raised==0)
    u.dead,u.undead=false,true
    beat(nil, state)
    assert(state.values.raw_raised==1 and state.values.samples==3)
    """)


@test("a new item or an ordinarily completed haul does not establish PR2 provenance")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua/ai-scenario-pr2.lua").read_text(encoding="utf-8"))
    lua.execute(r"""
    local u = {id=5, hist_figure_id=50, pos={x=30,y=10,z=3}, job={current_job={id=8,job_type=1,pos={x=30,y=10,z=3}}}}
    local count, items = 0, {}
    local events=setmetatable({}, {__len=function() return count end})
    local function produce(id,site,kind,item,maker,ingredients)
        events[count]={id=id,site=site,maker=maker,item_id=item,item_type='ARMOR',getType=function() return kind end}
        count=count+1
        items[item]={id=item,maker=maker,masterpiece_event=id,flags={},ingredients=ingredients,
                     getType=function() return ingredients and 'FOOD' or 'ARMOR' end}
    end
    df = {global={world={history={events=events}}},
          job_type={attrs={[1]={type=2}}}, job_type_class={Hauling=2}, world_region={find=function() return {reanimating=true} end},
          history_event_type=setmetatable({}, {__index=function(_,k) return k end}),
          item_type=setmetatable({}, {__index=function(_,k) return k end}),
          item={find=function(id) return items[id] end}, unit={find=function(id) return id==5 and u end}}
    dfhack = {maps={getTileBiomeRgn=function() return 1,2 end, getRegionBiome=function() return {region_id=1} end},
        units={getCitizens=function() return {u} end}, world={getCurrentSite=function() return {id=62} end},
        matinfo={decode=function() return {material={flags={EDIBLE_RAW=true}}} end}, job={getWorker=function() return u end}}
    xyz2pos = function(x,y,z) return {x=x,y=y,z=z} end
    local phase, shut, expiry, book = 24, false, {}, {suspects={['5']=41}, inside={}, vaults={}}
    local W = {phase_now=function() return phase end, load_state=function() return book end,
               danger=function(p) return p>=26 or p<2 end, shut=function() return shut end, watch=function() return expiry end}
    reqscript = function(n)
        if n=='ai-util' then return {item_pos=function() return 10,10,3 end} end
        if n=='ai-moods' then return {cloth_kind=function() return 'plant' end} end
        if n=='ai-feat-weres' then return W end
        error(n)
    end
    produce(100,62,'MASTERPIECE_CREATED_ITEM',1,50)
    local a = assert(plant_supply.anchor())
    items[3]={id=3,flags={},maker=50, getType=function() return 'ARMOR' end}
    items[4]={id=4,flags={},maker=50, getType=function() return 'FOOD' end}
    produce(101,63,'MASTERPIECE_CREATED_ITEM',5,50)
    local r = plant_supply.read(a)
    assert(r.plant_clothes==0 and r.safe_food==0, 'unbound items are not production evidence')
    produce(102,62,'MASTERPIECE_CREATED_ITEM',6,50)
    produce(103,62,'MASTERPIECE_CREATED_FOOD',7,50,{{item_type='MEAT',mat_type=1,mat_index=1}})
    r=plant_supply.read(a)
    assert(r.plant_clothes==1 and r.safe_food==0 and r.meal_witness==1)
    produce(104,62,'MASTERPIECE_CREATED_FOOD',8,50,{{item_type='PLANT',mat_type=1,mat_index=1}})
    assert(plant_supply.read(a).safe_food==1)
    local T={were_cursed=function() return false end, outside=function(p) return p.x>25 end,
             gates=function() return {GATES={entrances={{kind='surface',x=10,y=10}}}} end}
    a = assert(moon_recall.anchor(T))
    assert(a.unit==5 and a.job==8)
    assert(moon_recall.start(a))
    u.job.current_job,u.pos.x=nil,20
    local r, why = moon_recall.read(a, {}, T)
    assert(not r and why:find('native recall'), 'ordinary job completion is not a recall witness')
    expiry.probe_haul.receipt={unit=5,job=8,release='cancelled',arrived=xyz2pos(20,10,3),phase=24,tick=1000000}
    book.inside['5'],book.vaults.mine={key='mine'},{x=20,y=10,z=3}
    r=assert(moon_recall.read(a, {}, T))
    assert(r.native_recall==1 and r.job_cancelled==1 and r.early==1 and r.before_seal==1 and r.sealed==0)
    shut,phase=true,26
    r=assert(moon_recall.read(a,r,T))
    assert(r.sealed==1 and r.inside==1 and r.recall_moon==24)
    moon_recall.stop(a)
    assert(not expiry.probe_haul)
    """)


@test("the vault controller only writes an arrival receipt for the exact job dropped by its native call")
def _():
    need_lua()
    from test_106_weres import World

    w = World()
    w.x(r"""
    local u = G.cit[1]
    local j = {id=42,job_type=1,worker=u}
    u.job.current_job=j
    E.df.job_type={attrs={[1]={type=2}}}; E.df.job_type_class={Hauling=2}
    E.df.global.world.jobs={list={next={item=j}}}
    E.dfhack.job.getWorker=function(job) return job.worker end
    local utility=E.reqscript('ai-util')
    utility.drop_job=function(worker) assert(worker==u); u.job.current_job=nil; j.worker=nil; return true end
    local move, dst=F.WERES_PART_LOCALS.move,{x=25,y=51,z=10}
    local book=F.watch()
    book.probe_haul={unit=u.id,job=41}
    assert(move(u,dst,nil,true) and not book.probe_haul.receipt)
    j.worker=u; u.job.current_job=j
    book.probe_haul={unit=u.id,job=42}
    assert(move(u,dst,nil,true))
    local witness=assert(book.probe_haul.receipt)
    assert(witness.release=='released' and witness.unit==u.id and witness.job==j.id and witness.arrived.x==25 and witness.phase~=nil)
    """)


@test("unproven local production makes the numbered supply verdict void")
def _():
    r = play("p2_plant_supply", "pass", script={"probe_values": {"garment_witness": 0}}, log=lambda _: None)
    assert r["outcome"] == "void" and "no exact native provenance" in r["probe_line"]


if __name__ == "__main__":
    sys.exit(finish())
