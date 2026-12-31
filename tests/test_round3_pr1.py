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
    f = {'trial': 'annex', **before, 'now': 180, 'fps': 91, 'reads': 2,
         'numbers': {'project_id': 18, 'ward_location': 23, 'joined_zones': 2, 'reach': 2, 'thirst_drop': 3300}}
    tr = SimpleNamespace(staged_reply={'identity': before}, last={'probe_services': f}, now=180)
    assert judge(tr, sc['rule'], True)[0] == 'void'
    f['numbers'].update(old_trip_ticks=40, annex_trip_ticks=0)
    assert judge(tr, sc['rule'], True)[0] == 'fail'
    f['numbers']['annex_trip_ticks'] = 52
    assert judge(tr, sc['rule'], True)[0] == 'pass'
    f['load'] = 'regionB'
    assert judge(tr, sc['rule'], True)[0] == 'void'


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
        W.advance = function()
            W.now = W.now + 25
            env.df.global.cur_year_tick = env.df.global.cur_year_tick + 25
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
    resources = [f'ai-scenario-{n}\n' + (ROOT / 'lua' / f'ai-scenario-{n}.lua').read_text(encoding='utf-8') for n in parts]
    mods = bootstrap(env, w, *resources)
    return ask, w, env, back, mods


@test('marked-copy Lua landing stage reads a new walk and rejects a dry or unmarked mutation')
def _():
    need_lua()
    args = {'family': 'p1', 'trial': 'landing'}
    ask, w, env, _, mods = native_world()
    env.load('''return function(e, W, mods)
        local zone = {id = 55, x1 = 24, x2 = 25, y1 = 100, y2 = 101, centerx = 24, centery = 100, z = 10,
                      spec_sub_flag = {active = true}}
        mods['ai-builder'] = {projects_read_only = function() return {} end}
        mods['ai-shrine'] = {home = function() return {project_id = 42, x = 20, y = 100, z = 10} end,
            report = function() return {home_route = W.reachable and {state='reachable', zone_id=55, project_id=43}
                or {state='blocked'}} end}
        e.df.building.find = function(id) if id == 55 then return zone end end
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
    w.units[2].pos.x = 24
    w.advance()
    sample = ask('watch', probe_services=True)['probe_services']
    assert sample['numbers'] == {'home_project': 42, 'shrine_zone': 55, 'walker_id': 2, 'walk_ticks': 25}, sample
    assert sample['fps'] == 80


if __name__ == '__main__':
    finish()
