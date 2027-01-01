from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'brain')]

from harness import finish, need_lua, test


@test('each service trial runs through the bench and emits its own numbered verdict')
def _():
    import scenario_fake
    from scenario_pr1 import SCENARIOS

    assert len(SCENARIOS) == 7
    for name, sc in SCENARIOS.items():
        for ending, verdict in (('pass', 'SHOWN'), ('fail', 'NOT SHOWN'), ('void', 'VOID')):
            result = scenario_fake.play(name, ending, log=lambda *_: None)
            assert result['outcome'] == ending, (name, ending, result['reasons'])
            assert result['dry_run'] is True
            assert result['probe_line'].startswith(f"{sc['probe_code']} {verdict}: ")
            assert 'reads=' in result['probe_line']


@test('a tile route and a lower thirst timer cannot stand in for a completed ward trip')
def _():
    from types import SimpleNamespace
    from scenario_pr1 import SCENARIOS
    from scenario_probe_services import judge

    sc = SCENARIOS['p1_annex']
    before = {'site': 7, 'load': 'AI Run B', 'start': 100}
    f = {'trial': 'annex', **before, 'now': 180, 'sample_at': 180, 'fps': 91, 'reads': 2,
         'numbers': {'project_id': 18, 'ward_location': 23, 'annex_zone': 55, 'joined_zones': 2, 'reach': 2, 'thirst_drop': 3300}}
    tr = SimpleNamespace(staged_reply={'identity': before}, last={'probe_services': f}, now=180)
    assert judge(tr, sc['rule'], True)[0] == 'void'
    f['numbers'].update(old_trip_ticks=40, annex_trip_ticks=0)
    assert judge(tr, sc['rule'], True)[0] == 'fail'
    f['numbers']['annex_trip_ticks'] = 52
    assert judge(tr, sc['rule'], True)[0] == 'pass'
    f['load'] = 'regionB'
    assert judge(tr, sc['rule'], True)[0] == 'void'


@test('a sustained closure and assigned jobs alone cannot show completed refuge services')
def _():
    from types import SimpleNamespace
    from scenario_pr1 import SCENARIOS
    from scenario_probe_services import judge

    rule = SCENARIOS['p1_lockdown']['rule']
    identity = {'site': 7, 'load': 'AI Run B', 'start': 100}
    nums = {'bridge_id': 20, 'shelter_ticks': 4800, 'drink_jobs': 2, 'care_jobs': 1,
            'brew_jobs': 1, 'slab_jobs': 1, 'returns': 1}
    facts = {'trial': 'lockdown', **identity, 'now': 6000, 'sample_at': 6000, 'reads': 1, 'numbers': nums}
    tr = SimpleNamespace(staged_reply={'identity': identity}, last={'probe_services': facts}, now=6000)
    assert judge(tr, rule, True)[0] == 'void'
    nums.update(drink_done=1, drink_item_id=71, slab_item_id=72, care_return_ticks=80)
    assert judge(tr, rule, True)[0] == 'pass'


@test('a refused trial rewinds its checkpoint and a later service trial still reaches verdict')
def _():
    import scenario_bench as bench
    from scenario_fake import LongFake
    from scenario_gauntlet import Gauntlet

    slot = LongFake(plays={'p1_landing': 'void', 'p1_annex': 'pass'})
    g = Gauntlet(bench, slot, names=['p1_landing', 'p1_annex'], repeat=False,
                 clock=slot.clock, sleep=slot.sleep, log=lambda *_: None)
    rows = {r['name']: r for r in g.run()['parts']}
    assert rows['p1_landing']['probe_line'].startswith('P1.1 VOID:') and rows['p1_landing']['checkpoint']
    assert rows['p1_annex']['probe_line'].startswith('P1.3 SHOWN:') and rows['p1_annex']['checkpoint']
    assert rows['p1_annex']['rewound'] and slot.reloaded


def native_world(mark='r1', parts=('probe-services', 'pr1')):
    import harness

    real = harness.test
    try:
        harness.test = lambda *_a, **_k: lambda f: f
        from test_106_scenario import lua_world
    finally:
        harness.test = real
    ask, w, env, back = lua_world(mark)
    bootstrap = env.load('''return function(env, W, ...)
        local mods, old = {}, env.reqscript
        env.reqscript = function(n) return mods[n] or old(n) end
        env.df.global.plotinfo.site_id = 17
        env.df.global.enabler = {calculated_fps = 80}
        env.dfhack.onStateChange = {}
        env.SC_MAP_UNLOADED, env.SC_MAP_LOADED = 1, 2
        W.elapse = function(ticks)
            W.now = W.now + ticks
            env.df.global.cur_year_tick = env.df.global.cur_year_tick + ticks
        end
        W.advance = function()
            W.elapse(25)
            local due = W.timers
            W.timers = {}
            for _, t in ipairs(due) do t.f() end
        end
        for _, entry in ipairs({...}) do
            local name, src = entry:match('^([^\\n]+)\\n(.*)$')
            local mod = setmetatable({}, {__index = env})
            assert(load(src, name, 't', mod))()
            mods[name] = mod
        end
        return mods
    end''')()
    resources = [f'ai-scenario-{n}\n' + (ROOT / 'lua' / f'ai-scenario-{n}.lua').read_text(encoding='utf-8') for n in ('probe', *parts)]
    mods = bootstrap(env, w, *resources)
    return ask, w, env, back, mods


@test('a marked copy commits only complete native samples and an unread latest sample cannot pass')
def _():
    from types import SimpleNamespace
    from scenario_defs import abs_tick
    from scenario_probe_services import judge

    need_lua()
    ask, w, env, _, mods = native_world()
    env.load('''return function(W, mods)
        mods['ai-scenario-pr1'].CASES.fixture = {
            prepare = function()
                local run = {ids = {job = {id = 11}}}
                W.complete_job = function() run.job_completed = 42 end
                return run
            end,
            read = function(run, _, tick, deadline)
                run.numbers.counter = tick
                run.ids.job.id = tick
                run.numbers.job_completed = run.job_completed
                if W.mode == 'error' then error('failed after the last field') end
                if W.mode == 'deadline' then while os.clock() <= deadline do end end
                if W.mode == 'unread' then return false, 'required native read unavailable' end
                if W.mode == 'early' then return end
                return true
            end,
        }
    end''')()(w, mods)
    staged = ask('probe_services', args={'family': 'p1', 'trial': 'fixture'})
    rule = {'trial': 'fixture', 'needs': {'counter': 1}}
    for mode, reads in (('error', 0), ('complete', 1), ('error', 1), ('deadline', 1), ('unread', 1), ('early', 1), ('complete', 2)):
        w.mode = mode
        if reads == 2:
            w.complete_job()
        w.advance()
        watch = ask('watch', probe_services=True)
        facts = watch['probe_services']
        tr = SimpleNamespace(staged_reply=staged, last=watch, now=abs_tick(watch))
        assert facts['reads'] == reads, facts
        if mode == 'complete':
            assert judge(tr, rule, False)[0] == 'pass', facts
            committed = facts['numbers']['counter']
        else:
            assert judge(tr, rule, False) is None, facts
            assert judge(tr, rule, True)[0] == 'void', facts
            assert facts['numbers'].get('counter') == (committed if reads else None), facts
            assert facts['ids']['job']['id'] == (committed if reads else 11), facts

    assert facts['numbers']['job_completed'] == 42, facts
    facts['reads'] = 0
    assert judge(tr, rule, True)[0] == 'void'
    callback = env.dfhack.onStateChange['ai-scenario-probe-services']
    callback(env.SC_MAP_UNLOADED)
    callback(env.SC_MAP_LOADED)
    tr.last = {'probe_services': ask('watch', probe_services=True)['probe_services']}
    assert judge(tr, rule, False) == ('void', ['the staged checkpoint was unloaded or reloaded'])


@test('a fresh forbidden interaction can disprove a probe even before a positive job was found')
def _():
    from types import SimpleNamespace
    from scenario_defs import abs_tick
    from scenario_probe_services import judge

    need_lua()
    ask, w, env, _, mods = native_world()
    env.load('''return function(W, mods)
        mods['ai-scenario-pr1'].CASES.fixture = {
            prepare = function() return {} end,
            read = function(run)
                run.numbers.interactions = 1
                return not W.unread, 'interaction read did not finish'
            end,
        }
    end''')()(w, mods)
    staged = ask('probe_services', args={'family':'p1', 'trial':'fixture'})
    rule = {'trial': 'fixture', 'needs': {'interactions': None, 'job_id': 0}, 'reject_nonzero': ('interactions',)}
    w.advance()
    watch = ask('watch', probe_services=True)
    tr = SimpleNamespace(staged_reply=staged, last=watch, now=abs_tick(watch))
    assert judge(tr, rule, True)[0] == 'fail'
    w.unread = True
    w.advance()
    tr.last = ask('watch', probe_services=True)
    tr.now = abs_tick(tr.last)
    assert judge(tr, rule, False) is None
    assert judge(tr, rule, True)[0] == 'void'


@test('the bench ages both positive and adverse native samples against the watch tick')
def _():
    from scenario_defs import Track, abs_tick, judge
    from scenario_probe_services import scene

    need_lua()
    sc = scene('P1 fixture', 'p1', 'fixture', '', 1, {'interactions': None, 'job_id': 0})
    sc['rule']['reject_nonzero'] = ('interactions',)
    for adverse in (False, True):
        ask, w, env, _, mods = native_world()
        env.load('''return function(W, mods)
            mods['ai-scenario-pr1'].CASES.fixture = {
                prepare = function() return {} end,
                read = function(run)
                    run.numbers.interactions = W.adverse and 1 or 0
                    if not W.adverse then run.numbers.job_id = 42 end
                    return true
                end,
            }
        end''')()(w, mods)
        w.adverse = adverse
        base = ask('watch', probe_services=True)
        staged = ask('probe_services', args={'family': 'p1', 'trial': 'fixture'})
        tr = Track(sc, staged, base)
        w.advance()
        tr.update(ask('watch', probe_services=True))
        outcome = 'fail' if adverse else 'pass'
        sampled = tr.last['probe_services']['sample_at']
        assert tr.now == abs_tick(tr.last) == sampled
        assert judge(tr, {'cycles': 1})[0] == outcome

        w.elapse(25)
        tr.update(ask('watch', probe_services=True))
        assert tr.now == sampled + 25 and tr.last['probe_services']['now'] == sampled
        assert judge(tr, {'cycles': 1})[0] == outcome
        w.elapse(1)
        tr.update(ask('watch', probe_services=True))
        assert tr.now == sampled + 26 and tr.last['probe_services']['sample_at'] == sampled
        assert judge(tr, {'cycles': 1}) is None
        assert judge(tr, {'cycles': 1}, final=True)[0] == 'void'

        w.advance()
        tr.update(ask('watch', probe_services=True))
        assert judge(tr, {'cycles': 1})[0] == outcome
        w.elapse(-1)
        tr.update(ask('watch', probe_services=True))
        assert tr.last['probe_services']['sample_at'] > tr.now
        assert judge(tr, {'cycles': 1}) is None
        assert judge(tr, {'cycles': 1}, final=True)[0] == 'void'


def lockdown_world():
    ask, w, env, _, mods = native_world()
    env.load('''return function(e, W, mods)
        local box = {x1=12, x2=20, y1=5, y2=9, z=5}
        local mouth = {x=9,y=7,z=5}
        local pieces = {{n='bridge',x=11,y=7,z=5}, {n='lever',x=15,y=7,z=5}}
        local function fixture(id, x)
            return {id=id,centerx=x,centery=7,z=5,
                    getBuildStage=function() return 1 end, getMaxBuildStage=function() return 1 end}
        end
        local bridge, lever, well, shop = fixture(71,11), fixture(72,15), fixture(73,16), fixture(74,18)
        bridge.gate_flags = {raised=false, raising=false, lowering=false, collapsing=false}
        W.flags = bridge.gate_flags
        W.up, W.blind, W.unlinked, W.stage_calls = false, false, false, 0
        local refuge = {id=4, kind='refuge', state='ready', linked=true, box=box, up=false, mouth=mouth}
        local other = {id=1, kind='refuge', state='building', box=box, mouth=mouth}
        local game = {
            load=function() return {works={[4]={kind='refuge',site={}}}} end,
            look=function(p)
                if p.n == 'bridge' then if not W.blind then return {b=bridge,built=true} end
                else return {b=lever,built=true} end
            end,
            linked=function(l, b) return not W.unlinked and l == lever.id and b == bridge.id end,
        }
        mods['ai-defence-works'] = {GAME=game,report=function() return {works=W.first_wrong and {other,refuge} or {refuge,other}} end}
        mods['ai-defence-plans'] = {LAYOUTS={refuge=function() return {pieces=pieces,safe=box,mouth=mouth} end}}
        mods['ai-scenario-scenes'] = {
            facts=function() return {op='refuge',start=W.scene_start,scene={up=W.up,up_ticks=6000,up_at=50,down_at=W.down_at}} end,
            stage=function()
                W.stage_calls=W.stage_calls+1
                W.scene_start=e.df.global.cur_year*403200+e.df.global.cur_year_tick
                return {ok=true,units={21}}
            end,
        }
        mods['ai-society'] = {well_gives_water=function() return true end}
        mods['ai-builder'] = {water_below=function() return true end}
        e.df.global.world.buildings = {other={WELL={well}}}
        e.df.global.world.items = {other={DRINK={}}}
        e.df.global.item_next_id = 1000
        e.df.job_type = {[1]='CustomReaction',[2]='Drink',[3]='EngraveSlab',[4]='GiveWater'}
        e.df.global.world.jobs = {list={}}
        e.df.building.find = function(id) return ({[71]=bridge,[72]=lever,[73]=well,[74]=shop})[id] end
        e.df.item_type, e.df.slab_engraving_type = {SLAB=1}, {Memorial=1}
        e.df.item = {find=function(id) if W.slab and W.slab.id == id then return W.slab end end}
        e.dfhack.items = {getHolderBuilding=function() return shop end}
        e.dfhack.world = {getCurrentSite=function() return {buildings={}} end}
        e.dfhack.units.getCitizens = function() return {W.units[2], W.units[3]} end
        e.dfhack.maps.getWalkableGroup = function() return 77 end
        e.dfhack.buildings = {containsTile=function() return true end}
        e.dfhack.job.getWorker = function(j) return j.worker end
        e.dfhack.job.getHolder = function() return shop end
        W.units[2].pos, W.units[3].pos = {x=12,y=7,z=5}, {x=13,y=8,z=5}
        W.units[2].counters2, W.units[3].counters2 = {thirst_timer=2000}, {thirst_timer=2000}
        W.brew = function()
            e.df.global.world.jobs.list.next = {item={id=123, job_type=1, reaction_name='BREW_DRINK_TEST',
                                                     worker=W.units[3],pos={x=18,y=7,z=5}}}
        end
        W.drink = function() e.df.global.world.items.other.DRINK = {{id=1001}} end
        W.care = function()
            local upper = {id=81,x1=12,x2=20,y1=5,y2=9,z=5,spec_sub_flag={active=true}}
            local lower = {id=82,x1=12,x2=20,y1=5,y2=9,z=4,spec_sub_flag={active=true}}
            local base = e.df.building.find
            local bed, chest = fixture(83,13), fixture(84,15)
            bed.getType = function() return 1 end
            chest.getType = function() return 2 end
            e.df.building_type = {[1]='Bed',[2]='Box'}
            local function loc(id, z)
                return {id=id,flags={},getType=function() return 1 end,
                        getContents=function() return {building_ids={z.id}} end}
            end
            e.df.abstract_building_type = {[1]='HOSPITAL'}
            e.dfhack.world.getCurrentSite = function() return {buildings={loc(91,upper),loc(92,lower)}} end
            e.df.building.find = function(id) return ({[81]=upper,[82]=lower,[83]=bed,[84]=chest})[id] or base(id) end
            e.df.global.world.buildings.other.BED = {bed}
            e.df.global.world.buildings.other.BOX = {chest}
            e.dfhack.buildings.findAtTile = function(p) if p.x == 13 and p.y == 7 and p.z == 5 then return bed end end
            e.dfhack.units.isDead = function() return false end
            e.dfhack.units.isCitizen = function() return true end
            e.df.general_ref_type = {UNIT_PATIENT=1,UNIT_WORKER=2}
            e.dfhack.job.getGeneralRef = function(j) return {getUnit=function() return j.patient end} end
            W.units[2].pos = {x=16,y=7,z=5}
            W.units[3].pos = {x=13,y=7,z=5}
            W.care_job = function(id, worker)
                e.df.global.world.jobs.list.next = id and {item={id=id,job_type=4,worker=W.units[worker],
                    patient=W.units[3],pos=W.units[3].pos}} or nil
            end
            W.close_ward = function() lower.spec_sub_flag.active = false end
            W.stock = function()
                local supplies = {}
                local stock = e.df.global.world.items.other
                e.df.job_type[5], e.df.job_type[6], e.df.job_type[7] = 'CleanPatient', 'ApplyCast', 'Suture'
                for i, name in ipairs({'BAR','POWDER_MISC','THREAD'}) do
                    local it = {id=1000+i,dimension=100,in_chest=true,getStackSize=function() return 1 end,
                                getTotalDimension=function(self) return self.dimension end}
                    stock[name], supplies[it.id] = {it}, it
                end
                e.df.item.find = function(id) return supplies[id] end
                e.dfhack.items.getContainer = function(it) if it.in_chest then return {chest_id=chest.id} end end
                e.dfhack.items.getHolderBuilding = function(it) if it.chest_id == chest.id then return chest end end
                e.dfhack.matinfo = {decode=function() return {material={flags={SOAP=true}},getToken=function() return 'PLASTER' end} end}
                W.soap = supplies[1001]
                W.stock_job = function(item)
                    e.df.global.world.jobs.list.next = {item={id=123,job_type=5,worker=W.units[2],
                        patient=W.units[3],items={{item=item}}}}
                end
            end
        end
    end''')()(env, w, mods)
    return ask, w


@test('lockdown follows the first staged refuge, reads its own linked bridge and drops an interrupted hold')
def _():
    need_lua()
    ask, w = lockdown_world()
    args = {'family': 'p1', 'trial': 'lockdown'}
    w.first_wrong = True
    assert not ask('probe_services', args=args)['ok']
    assert w.stage_calls == 0
    w.first_wrong = False
    w.flags.collapsing = True
    assert not ask('probe_services', args=args)['ok']
    assert w.stage_calls == 0
    w.flags.collapsing = False
    assert ask('probe_services', args=args)['ok']
    w.up = True
    w.advance()
    facts = ask('watch', probe_services=True)['probe_services']
    assert facts['numbers'].get('shelter_ticks', 0) == 0, facts
    w.flags.raised, w.flags.collapsing = True, True
    w.brew()
    w.drink()
    w.advance()
    w.advance()
    facts = ask('watch', probe_services=True)['probe_services']
    assert facts['ids']['gate_state'] == 'moving', facts
    assert facts['numbers']['shelter_ticks'] == facts['numbers']['brew_jobs'] == 0, facts
    assert 'drink_item_id' not in facts['numbers'], facts
    w.flags.collapsing = False
    w.advance()
    w.advance()
    facts = ask('watch', probe_services=True)['probe_services']
    assert facts['numbers']['shelter_ticks'] == 25, facts
    w.blind = True
    w.advance()
    facts = ask('watch', probe_services=True)['probe_services']
    assert facts.get('read_error'), facts
    w.blind = False
    w.advance()
    facts = ask('watch', probe_services=True)['probe_services']
    assert facts['numbers']['shelter_ticks'] == 0, facts
    w.flags.collapsing = None
    w.advance()
    assert ask('watch', probe_services=True)['probe_services'].get('read_error')
    w.flags.collapsing = False
    w.unlinked = True
    w.advance()
    assert ask('watch', probe_services=True)['probe_services'].get('read_error')


@test('reopening excludes late output and only a named crossing of the linked exit earns a return')
def _():
    need_lua()
    ask, w = lockdown_world()
    assert ask('probe_services', args={'family':'p1', 'trial':'lockdown'})['ok']
    w.up = w.flags.raised = True
    w.brew()
    for _ in range(193):
        w.advance()
    f = ask('watch', probe_services=True)['probe_services']
    assert f['numbers']['brew_jobs'] == 1, f
    assert f['numbers']['shelter_ticks'] == 4800, f
    w.up = w.flags.raised = False
    w.flags.collapsing = True
    w.down_at = f['now']
    w.advance()
    w.units[2].pos.x = 11
    w.advance()
    w.units[2].pos.x = 10
    w.advance()
    f = ask('watch', probe_services=True)['probe_services']
    assert f['numbers']['shelter_ticks'] == 4800 and f['numbers']['returns'] == 0, f
    assert f['ids']['gate_state'] == 'moving' and 'open_at' not in f['ids'] and 'exit' not in f['ids'], f
    w.flags.collapsing = False
    w.units[2].pos.x = 12
    w.advance()
    w.drink()
    w.units[3].pos.y = 4
    w.advance()
    f = ask('watch', probe_services=True)['probe_services']
    assert 'drink_item_id' not in f['numbers'] and f['numbers'].get('returns', 0) == 0, f
    w.units[2].pos.x = 11
    w.advance()
    w.units[2].pos.x = 10
    w.advance()
    f = ask('watch', probe_services=True)['probe_services']
    assert f['numbers']['returns'] == 1 and f['ids']['exit']['unit'] == 2, f
    assert 'drink_item_id' not in f['numbers'], f


@test('a cancelled bedside job does not earn care from someone else lowering the patient thirst')
def _():
    need_lua()
    ask, w = lockdown_world()
    w.care()
    assert ask('probe_services', args={'family':'p1', 'trial':'handoff'})['ok']
    w.care_job(123, 2)
    w.advance()
    w.units[2].pos.x = 14
    w.advance()
    w.close_ward()
    w.care_job(124, 4)
    w.units[3].counters2.thirst_timer = 0
    w.advance()
    w.units[2].pos.x = 16
    w.advance()
    f = ask('watch', probe_services=True)['probe_services']
    assert 'returned' not in f['numbers'] and 'service_before_close' not in f['numbers'], f
    assert 'completion' in f['unavailable'], f


@test('a later matching job cannot claim a stock reduction that preceded its acquisition')
def _():
    need_lua()
    ask, w = lockdown_world()
    w.care()
    w.stock()
    assert ask('probe_services', args={'family':'p1', 'trial':'supplies'})['ok']
    w.advance()
    w.soap.in_chest, w.soap.dimension = False, 50
    w.advance()
    w.stock_job(w.soap)
    w.advance()
    f = ask('watch', probe_services=True)['probe_services']
    assert 'soap_used' not in f['numbers'], f
    assert 'completion' in f['unavailable'], f


@test('restart and ruler probes name the unavailable native proof instead of inferring it')
def _():
    from types import SimpleNamespace
    from scenario_pr1 import SCENARIOS
    from scenario_probe_services import judge

    need_lua()
    ask, w, env, _, mods = native_world()
    env.load('''return function(e, W, mods)
        local well = {id=73,centerx=16,centery=7,z=5,
                     getBuildStage=function() return 1 end, getMaxBuildStage=function() return 1 end}
        e.df.global.world.buildings = {other={WELL={well}}}
        e.df.global.world.jobs = {list={}}
        e.dfhack.world = {getCurrentSite=function() return {buildings={}} end}
        mods['ai-society'] = {well_gives_water=function() return true end}
        mods['ai-builder'] = {water_below=function() return true end, projects_read_only=function()
            return {list={{id=18,ward_from=81,phase='done'}}}
        end}
        mods['ai-mood-help'] = {cap_report=function() return {list={{id=91,thread=3,cloth=4}}} end}
        local p = mods['ai-scenario-pr1'].CASES.ruler
        local prepare, read = p.prepare, p.read
        local T = {danger_about=function() return W.ruler_danger end, goblins=function() return {ok=true, units={21}} end}
        p.prepare = function(args, dry, _) return prepare(args, dry, T) end
        p.read = function(run, _) return read(run, T) end
    end''')()(env, w, mods)
    staged = ask('probe_services', args={'family':'p1', 'trial':'recovery', 'checkpoint_driver':True})
    assert staged['ok'], staged
    w.advance()
    facts = ask('watch', probe_services=True)['probe_services']
    staged['checkpoint_transition'] = {'outcome':'pass', 'at':facts['now'], 'new_cycles':2}
    tr = SimpleNamespace(staged_reply=staged, last={'probe_services':facts}, now=facts['now'])
    assert 'claims_equal' not in facts['numbers'] and 'care_return_at' not in facts['numbers'], facts
    verdict, reasons = judge(tr, SCENARIOS['p1_recovery']['rule'], True)
    assert verdict == 'void' and 'post-restart service order' in reasons[0], reasons
    tr.staged_reply = ask('probe_services', args={'family':'p1', 'trial':'ruler'})
    assert tr.staged_reply['ok'], tr.staged_reply
    w.ruler_danger = True
    w.advance()
    facts = ask('watch', probe_services=True)['probe_services']
    tr.last = {'probe_services':facts}
    tr.now = facts['now']
    assert facts['numbers']['danger_rows'] == 1, facts
    verdict, reasons = judge(tr, SCENARIOS['p1_ruler']['rule'], True)
    assert verdict == 'void' and 'missing input and rewind' in reasons[0], reasons


@test('marked-copy Lua landing stage reads a new walk and rejects a dry or unmarked mutation')
def _():
    need_lua()
    args = {'family': 'p1', 'trial': 'landing'}
    ask, w, env, _, mods = native_world()
    env.load('''return function(e, W, mods)
        local zone = {id = 55, x1 = 24, x2 = 25, y1 = 100, y2 = 101, centerx = 24, centery = 100, z = 10,
                      spec_sub_flag = {active = true}}
        local other = {id = 56, x1 = 28, x2 = 29, y1 = 100, y2 = 101, centerx = 28, centery = 100, z = 10,
                       spec_sub_flag = {active = true}}
        mods['ai-builder'] = {projects_read_only = function() return {} end}
        mods['ai-shrine'] = {home = function() return {project_id = 42, x = 20, y = 100, z = 10} end,
            report = function() return {home_route = W.reachable and {state='reachable', zone_id=W.other and 56 or 55, project_id=43}
                or {state='blocked'}} end}
        e.df.building.find = function(id) return ({[55]=zone,[56]=other})[id] end
        e.dfhack.buildings = {containsTile = function() return true end}
        e.dfhack.maps.getWalkableGroup = function() return 65537 end
        e.dfhack.units.getCitizens = function() return {W.units[2]} end
        W.units[2].pos.x, W.units[2].pos.y, W.units[2].pos.z = 20, 100, 10
    end''')()(env, w, mods)
    assert ask('probe_services', args=args, run='wrong')['unmarked']
    assert ask('probe_services', args=args, dry=True)['dry_run']
    assert ask('watch', probe_services=True).get('probe_services') is None
    start = ask('probe_services', args=args)
    assert start['ok'] and start['identity']['site'] == 17, start
    w.reachable = True
    w.advance()
    sample = ask('watch', probe_services=True)['probe_services']
    assert 'walker_id' not in sample['numbers'], sample
    w.other = True
    w.units[2].pos.x = 28
    w.advance()
    sample = ask('watch', probe_services=True)['probe_services']
    assert 'walker_id' not in sample['numbers'], sample
    w.other = False
    w.units[2].pos.x = 20
    w.advance()
    w.units[2].pos.x = 24
    w.advance()
    sample = ask('watch', probe_services=True)['probe_services']
    assert sample['numbers'] == {'home_project': 42, 'shrine_zone': 55, 'walker_id': 2, 'walk_ticks': 25}, sample
    assert sample['fps'] == 80


@test('the staged annex must finish and identify its own new zone, even when another bay already serves the ward')
def _():
    need_lua()
    _ask, w, env, _, mods = native_world()
    env.load('''return function(e, W, mods)
        local old = {id=81, spec_sub_flag={active=true}, location_id=90, x1=10, x2=14, y1=5, y2=9, z=5}
        local other = {id=82, spec_sub_flag={active=true}, location_id=90, x1=20, x2=24, y1=5, y2=9, z=5}
        local fresh = {id=83, spec_sub_flag={active=true}, location_id=90, x1=30, x2=34, y1=5, y2=9, z=5}
        local contents = {building_ids={81,82,83}}
        local loc = {id=90, flags={}, getType=function() return 1 end, getContents=function() return contents end}
        local p = {id=18, ward_from=81, ward_location=90, phase='dig'}
        local function fixture(x)
            return {centerx=x, centery=7, z=5, getBuildStage=function() return 1 end, getMaxBuildStage=function() return 1 end}
        end
        local fixtures = {fixture(12), fixture(22), fixture(32)}
        e.df.global.world.buildings = {other={BED=fixtures, BOX=fixtures}}
        e.df.global.world.jobs = {list={}}
        e.df.abstract_building_type = {[1]='HOSPITAL'}
        e.df.building.find = function(id) return ({[81]=old,[82]=other,[83]=fresh})[id] end
        e.dfhack.world = {getCurrentSite=function() return {buildings={loc}} end}
        e.dfhack.buildings = {containsTile=function() return true end}
        mods['ai-builder'] = {projects_read_only=function() return {list={p}} end}
        mods['ai-wards'] = {placed_zone=function(q) assert(q == p); return W.exact and fresh or other end,
                           find=function(id) return e.df.building.find(id), loc end}
        local run = {old=81, location=90, numbers={project_id=18}, wells={}, preexisting={[81]=true,[82]=true}}
        local read = mods['ai-scenario-pr1'].CASES.annex.read
        read(run, {}, 50, os.clock()+1)
        assert(run.numbers.annex_zone == nil and run.numbers.annex_trip_ticks == nil)
        p.phase = 'done'
        read(run, {}, 60, os.clock()+1)
        assert(run.numbers.annex_zone == nil and run.numbers.annex_trip_ticks == nil)
        W.exact = true
        read(run, {}, 70, os.clock()+1)
        assert(run.numbers.annex_zone == 83 and run.numbers.joined_zones == 2)
        assert(run.numbers.annex_trip_ticks == nil and run.numbers.old_trip_ticks == nil and run.unavailable:find('completion'))
    end''')()(env, w, mods)


if __name__ == '__main__':
    finish()
