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
    facts = {'trial': 'duplicate', **stage, 'now': 145, 'numbers': {'retained_item': 10, 'spare_item': 11,
                                                                    'written_content': 22, 'retained_ready': 1}}
    tr = SimpleNamespace(staged_reply={'identity': stage}, last={'probe_services': facts})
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


@test('a marked-copy commission round-trips the one order and requires the completed image subject')
def _():
    need_lua()
    import harness

    real = harness.test
    try:
        harness.test = lambda *_a, **_k: lambda f: f
        from test_round3_pr1 import native_world
    finally:
        harness.test = real
    ask, w, env, _, mods = native_world(parts=('probe-services', 'pr6'))
    env.load('''return function(e, W, mods)
        local g = e.df.global
        local store = {all={}, manager_order_next_id=7}
        g.world.manager_orders, g.world.items, g.world.jobs = store, {other={STATUE={}}}, {list={}}
        g.item_next_id = 100
        e.df.historical_figure = {find=function(id) if id == 23 then return {id=23} end end}
        e.df.job_type = {[4]='ConstructStatue'}
        e.df.job_art_specifier_type, e.df.art_image_element_type = {HistoricalFigure=5}, {HistFig=6}
        e.dfhack.job = {getWorker=function() return W.units[2] end,
                       getHolder=function() return {id=16,centerx=20,centery=100,z=10} end}
        e.dfhack.items = {getPosition=function(i) return i.pos.x,i.pos.y,i.pos.z end}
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
        W.assembly = function(on)
            g.world.jobs.list.next = on and {item={id=11,order_id=7,job_type=4}} or nil
        end
        W.statue = function(hf)
            e.df.art_image_chunk = {find=function() return {images={[0]={art_image={elements={
                {histfig=hf, getType=function() return 6 end}}}}}} end}
            g.world.items.other.STATUE[1] = {id=100, image={id=12,subid=0}, flags={}, pos={x=20,y=100,z=10}}
        end
    end''')()(env, w, mods)
    args = {'family': 'p6', 'trial': 'subject', 'subject_id': 23}
    assert ask('probe_services', args=args, dry=True)['dry_run']
    assert len(env.df['global'].world.manager_orders.all) == 0
    r = ask('probe_services', args=args)
    assert r['ok'] and r['targets']['order_id'] == 7
    w.advance()
    assert 'statue_id' not in ask('watch', probe_services=True)['probe_services']['numbers']
    w.assembly(True)
    w.advance()
    w.assembly(False)
    w.statue(24)
    w.advance()
    assert ask('watch', probe_services=True)['probe_services']['numbers']['exact_subject'] == 0
    w.statue(23)
    w.advance()
    assert ask('watch', probe_services=True)['probe_services']['numbers']['exact_subject'] == 1


if __name__ == '__main__':
    finish()
