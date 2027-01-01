from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'brain')]

from harness import finish, need_lua, test


@test('the normal bench emits a numbered dry result for all seven art and writing trials')
def _():
    import scenario_fake
    from scenario_pr6 import SCENARIOS

    assert len(SCENARIOS) == 7
    for name, sc in SCENARIOS.items():
        for ending, word in (('pass', 'SHOWN'), ('fail', 'NOT SHOWN'), ('void', 'VOID')):
            res = scenario_fake.play(name, ending, log=lambda *_: None)
            assert res['dry_run'] is True and res['outcome'] == ending, (name, ending, res['reasons'])
            assert res['probe_code'] == sc['probe_code']
            assert res['probe_line'].startswith(f"{sc['probe_code']} {word}: ")


@test('a retained duplicate and an unread sale decision cannot show that a duplicate can be released')
def _():
    from scenario_pr6 import SCENARIOS
    from scenario_probe_services import judge
    from types import SimpleNamespace

    stage = {'site': 51, 'load': 'AI Run B', 'start': 100}
    facts = {'trial': 'duplicate', **stage, 'now': 145, 'sample_at': 145, 'reads': 1,
             'numbers': {'retained_item': 10, 'spare_item': 11, 'written_content': 22, 'retained_ready': 1}}
    tr = SimpleNamespace(staged_reply={'identity': stage}, last={'probe_services': facts}, now=facts['now'])
    rule = SCENARIOS['p6_duplicate']['rule']
    assert judge(tr, rule, True)[0] == 'void'
    facts['numbers']['sale_eligible'] = 0
    assert judge(tr, rule, True)[0] == 'fail'


@test('Lua reads a native written-content reference or refuses it without treating missing data as harmless')
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / 'lua' / 'ai-scenario-pr6.lua').read_text(encoding='utf-8')
    read = lua.execute('''
        local src = ...
        local wb = {[7]={id=7, refs={}}, [8]={id=8, refs={{getType=function() return 2 end}}}}
        local env = setmetatable({reqscript=function() return {} end,
            df={improvement_type={WRITING=1, PAGES=3}, general_ref_type={INTERACTION=2},
                written_content={find=function(id) return wb[id] end}}}, {__index=_G})
        assert(load(src, 'pr6', 't', env))()
        return function(ids)
            return env.writing({improvements={{contents=ids, getType=function() return 1 end}}})
        end
    ''', src)
    clean = read(lua.table_from([7, 7]))
    assert clean.ids[1] == 7 and len(clean.ids) == 1 and clean.interactions == 0
    secret = read(lua.table_from([8]))
    assert secret.interactions == 1
    missing, why = read(lua.table_from([9]))
    assert missing is None and '9' in why


def pr6_world():
    import harness

    real = harness.test
    try:
        harness.test = lambda *_a, **_k: lambda f: f
        from test_round3_pr1 import native_world
    finally:
        harness.test = real
    return native_world(parts=('probe-services', 'pr6'))


def commission_world():
    ask, w, env, _, mods = pr6_world()
    env.load('''return function(e, W, mods)
        local g = e.df.global
        local store = {all={}, manager_order_next_id=7}
        g.world.manager_orders, g.world.items, g.world.jobs = store, {other={STATUE={}}}, {list={}}
        g.item_next_id = 100
        e.df.historical_figure = {find=function(id) if id == 23 or id == 24 then return {id=id} end end}
        e.df.history_event_type = {[3]='CREATED_SITE', [4]='WAR_ATTACKED_SITE'}
        local function founding(site, builder, kind)
            return setmetatable({site=site, builder_hf=builder, getType=function() return kind end},
                {__index=function(_, k) error('no history event field ' .. k) end})
        end
        local events = {[31]=founding(17,23,3), [32]=founding(18,23,3), [33]=founding(17,24,3), [34]=founding(17,23,4)}
        e.df.history_event = {find=function(id) return events[id] end}
        e.df.job_type = {[4]='ConstructStatue'}
        e.df.job_art_specifier_type, e.df.art_image_element_type = {HistoricalFigure=5}, {CREATURE=6}
        e.dfhack.job = {getWorker=function(j) return j.worker end,
                       getHolder=function() return {id=16,centerx=20,centery=100,z=10} end}
        e.dfhack.items = {getPosition=function(i) return i.pos.x,i.pos.y,i.pos.z end}
        local complete = {}
        local eventful = {eventType={JOB_COMPLETED=3}, onJobCompleted=complete,
            enableEvent=function(kind, freq) assert(kind==3 and freq==0) end}
        local require_native = e.require
        e.require = function(name)
            if name=='plugins.eventful' then return eventful end
            return require_native(name)
        end
        mods['workorder'] = {
            preprocess_orders=function(orders)
                local o = orders[1]
                assert(#orders == 1 and o.art.type == 'HistoricalFigure' and o.art.id == 23 and o.amount_total == 1)
                return orders
            end,
            fillin_defaults=function() end,
            create_orders=function()
                store.all[1] = {id=7, job_type=4, amount_total=1, art_spec={type=5,id=23}}
            end}
        local worker = {id=2, hist_figure_id=61}
        local function job(order)
            return {id=11, order_id=order, job_type=4, art_spec={type=5,id=23}, worker=worker}
        end
        W.assembly = function(on)
            g.world.jobs.list.next = on and {item=job(7)} or nil
        end
        W.completed = function(order)
            for _, cb in pairs(complete) do cb(job(order)) end
        end
        local chunks = {}
        e.df.art_image_chunk = {find=function(id) return chunks[id] end}
        W.statue = function(hf, maker)
            local id = g.item_next_id
            g.item_next_id = id + 1
            local function creature(fig)
                return setmetatable({histfig=fig, getType=function() return 6 end},
                    {__index=function(_, k) error('no creature art field ' .. k) end})
            end
            chunks[id] = {images={[0]={art_image={elements={creature(-1), creature(hf)}}}}}
            table.insert(g.world.items.other.STATUE, {id=id, maker=maker, image={id=id,subid=0}, flags={}, pos={x=20,y=100,z=10}})
            return id
        end
    end''')()(env, w, mods)
    return ask, w, env


@test('a founder order checks the native event, its site and the named builder')
def _():
    need_lua()
    ask, _, env = commission_world()
    args = {'family': 'p6', 'trial': 'founder', 'founder_id': 23}
    for bad in (32, 33, 34):
        denied = ask('probe_services', args=dict(args, founding_event_id=bad), dry=True)
        assert not denied['ok'], denied
    assert ask('probe_services', args=dict(args, founding_event_id=31), run='other')['unmarked']
    assert len(env.df['global'].world.manager_orders.all) == 0
    staged = ask('probe_services', args=dict(args, founding_event_id=31))
    assert staged['ok'] and staged['targets'] == {'order_id': 7, 'subject_id': 23}, staged
    assert len(env.df['global'].world.manager_orders.all) == 1


@test('a commission needs its completed job and reads the native creature image on the produced statue')
def _():
    need_lua()
    args = {'family': 'p6', 'trial': 'subject', 'subject_id': 23}
    for subject in (24, 23):
        ask, w, env = commission_world()
        assert ask('probe_services', args=args, dry=True)['dry_run']
        assert len(env.df['global'].world.manager_orders.all) == 0
        staged = ask('probe_services', args=args)
        assert staged['ok'] and staged['targets']['order_id'] == 7, staged
        w.assembly(True)
        w.advance()
        w.statue(23, 86)  # a decoy by a different creator, even at the same shop
        w.advance()
        assert 'statue_id' not in ask('watch', probe_services=True)['probe_services']['numbers']
        w.assembly(False)
        actual = w.statue(subject, 61)
        w.completed(7)
        w.statue(23, 61)  # an item allocated after the recorded completion
        w.advance()
        observed = ask('watch', probe_services=True)['probe_services']
        assert observed['numbers']['order_job_id'] == 11 and observed['numbers']['statue_id'] == actual, observed
        assert observed['start'] < observed['numbers']['completion_tick'] < observed['now'], observed
        assert observed['numbers']['exact_subject'] == int(subject == 23), observed
        assert observed['ids']['subjects'] == [subject], observed


@test('a same-workshop statue from a different completed job cannot certify the commission')
def _():
    need_lua()
    ask, w, _ = commission_world()
    assert ask('probe_services', args={'family': 'p6', 'trial': 'subject', 'subject_id': 23})['ok']
    w.assembly(True)
    w.advance()
    w.assembly(False)
    w.statue(23, 61)
    w.completed(-1)
    w.advance()
    observed = ask('watch', probe_services=True)['probe_services']
    assert 'statue_id' not in observed['numbers'] and observed['void'], observed


@test('an owned imported book needs current copy activity, and unsafe refs clear any earlier copy proof')
def _():
    need_lua()
    ask, w, env, _, _ = pr6_world()
    env.load('''return function(e, W)
        local book = {id=10, flags={foreign=true}, improvements={
            {contents={62}, getType=function() return 1 end}}}
        local content = {id=62, refs={}}
        local case = {id=24, z=10, centerx=20, centery=100, getType=function() return 8 end}
        local zone = {id=42, z=10, x1=20, x2=21, y1=100, y2=101, spec_sub_flag={active=true}}
        local loc = {id=7, flags={}, getType=function() return 1 end,
            getContents=function() return {building_ids={zone.id}} end, scribeinfo={scribejobs={}}}
        e.df.global.world.items = {other={BOOK={book}, TOOL={}}}
        e.df.item = {find=function(id) if id==book.id then return book end end}
        e.df.building.find = function(id) if id==zone.id then return zone end end
        e.df.building_type = {[8]='Bookcase'}
        e.df.abstract_building_type = {[1]='LIBRARY'}
        e.df.abstract_building_order_type = {[0]='COPY_ITEM'}
        e.df.improvement_type, e.df.general_ref_type = {WRITING=1, PAGES=3}, {INTERACTION=2}
        e.df.written_content = {find=function(id) if id==content.id then return content end end}
        e.dfhack.world = {getCurrentSite=function() return {buildings={loc}} end}
        e.dfhack.items = {getHolderBuilding=function() return case end}
        e.dfhack.buildings = {containsTile=function() return true end}
        e.dfhack.units.isDead = function() return false end
        local order = {id=8, type=0, unit_id=2, target_id=10, relevant_id=62, activity_entry_id=90, activity_event_id=91}
        local event = {event_id=91, unit_id=2, site_id=17, location_id=7, ab_order_id=8,
            flags={dismissed=false}, getType=function() return 3 end}
        e.df.unit.find = function(id) if id==2 then return W.units[2] end end
        e.df.activity_event_type = {[3]='CopyWrittenContent'}
        e.df.activity_entry = {find=function(id) if id==90 then return {events={event}} end end}
        W.copy = function(ab_order_id)
            loc.scribeinfo.scribejobs = {order}
            book.flags.in_job = true
            event.ab_order_id = ab_order_id
        end
        W.reading_room = function(on) zone.spec_sub_flag.active = on end
        W.unsafe = function() content.refs = {{getType=function() return 2 end}} end
    end''')()(env, w)
    staged = ask('probe_services', args={'family': 'p6', 'trial': 'safe_text', 'item_id': 10})
    assert staged['ok'], staged

    def sample():
        w.advance()
        return ask('watch', probe_services=True)['probe_services']['numbers']

    w.copy(9)
    assert 'copy_job_id' not in sample()
    w.copy(8)
    assert sample()['copy_job_id'] == 8
    w.reading_room(False)
    assert 'copy_job_id' not in sample()
    w.reading_room(True)
    assert sample()['copy_job_id'] == 8
    w.unsafe()
    result = sample()
    assert result['interactions'] == 1 and 'copy_job_id' not in result


if __name__ == '__main__':
    finish()
