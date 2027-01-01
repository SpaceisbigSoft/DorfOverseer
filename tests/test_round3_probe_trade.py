"""Numbered trade and water probes follow the ordinary bench."""
import sys
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / 'brain'))


@test('P3 native probes have individual checkpoint-ready bench entries and numbered verdicts')
def _():
    from scenario_defs import SCENARIOS
    from scenario_fake import play

    assert SCENARIOS['p3_feed']['probe_code'] == 'P3.1'
    for kind, word in (('pass', 'SHOWN'), ('fail', 'NOT SHOWN'), ('void', 'VOID')):
        row = play('p3_feed', kind, log=lambda _: None)
        assert row['dry_run'] is True and row['outcome'] == kind, row
        assert row['probe_line'].startswith(f'P3.1 {word}: '), row


@test('P3 each scenario follows a staged sample and refuses missing ground with its own number')
def _():
    from scenario_p3 import SCENARIOS
    from scenario_fake import play

    for name, scene in SCENARIOS.items():
        for mode, word in (('pass', 'SHOWN'), ('fail', 'NOT SHOWN'), ('void', 'VOID')):
            row = play(name, mode, log=lambda _: None)
            assert row['outcome'] == mode and row['probe_line'].startswith(f'{scene["probe_code"]} {word}: '), (name, row)
            assert row['dry_run'] is True
            if mode != 'void':
                assert row['probe_samples'] and row['staged']['probe']['trial'] == name


@test('P3 and P4 bench batch makes an independent copy for each trial and continues after refusal')
def _():
    import scenario_bench as bench
    from scenario_fake import FakeSlot

    events = []
    names = ['p3_inflow', 'p3_feed', 'p4_refit', 'p4_wagon']

    def fake_command(cmd):
        name = cmd[cmd.index('--scenario') + 1]
        path = Path(cmd[cmd.index('--out') + 1])
        slot = FakeSlot(name, 'void' if name in ('p3_inflow', 'p4_refit') else 'pass')
        slot.info.update(dry_run=True, copy=f'copy-{name}')
        for step in ('prepare', 'launch', 'load', 'ready', 'start_ai'):
            native = getattr(slot, step)

            def call(step=step, native=native, name=name):
                events.append((name, step))
                return native()

            setattr(slot, step, call)
        runner = bench.Play(slot, name, clock=slot.clock, sleep=slot.sleep, log=lambda _: None)
        runner.checks = True
        result = runner.run()
        bench.finish(result, path)

        class Done:
            def wait(self, _):
                return bench.EXIT[result['outcome']]

        return Done()

    with tempfile.TemporaryDirectory() as d:
        args = SimpleNamespace(slot_dir=d, game_dir=str(Path(d) / 'game'), save='region-b', out_dir=d, args=None, days=None)
        with patch.object(bench, 'say'):
            bench.one_slot(args, names, fake_command)
        res = json.loads(next(Path(d).glob('*/batch.json')).read_text(encoding='utf-8'))['runs']
    assert [r['outcome'] for r in res] == ['void', 'pass', 'void', 'pass']
    assert res[0]['probe_line'].startswith('P3.2 VOID: ') and 'unavailable' in res[0]['probe_line']
    assert res[1]['probe_line'].startswith('P3.1 SHOWN: ')
    assert res[2]['probe_line'].startswith('P4.5 VOID: ') and res[3]['probe_line'].startswith('P4.1 SHOWN: ')
    assert all(r['dry_run'] for r in res)
    assert events == [(n, step) for n in names for step in ('prepare', 'launch', 'load', 'ready', 'start_ai')]


@test('numbered multi-slot batches finish and retain trade and ground verdicts')
def _():
    import scenario_bench as bench
    from scenario_fake import play

    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        slots = [{'slot_dir': str(root / name), 'game_dir': str(root / 'game'), 'save': 'region-b'}
                 for name in ('numbered', 'missing', 'unnumbered')]
        spec = root / 'slots.json'
        spec.write_text(json.dumps(slots), encoding='utf-8')
        for name, code in (('p4_wagon', 'P4.1'), ('p5_bearing', 'P5.1')):
            logs, waited = [], []
            shown = play(name, 'pass', log=lambda _: None)
            assert shown['outcome'] == 'pass' and shown['probe_line'].startswith(f'{code} SHOWN: ')

            def popen(cmd, **kw):
                i = len(logs)
                logs.append(kw['stdout'])
                path = Path(cmd[cmd.index('--out') + 1])
                if i != 1:
                    bench.write_json(path, shown if i == 0 else {'outcome': 'pass', 'reasons': ['no proof']})

                class Done:
                    def wait(self, timeout):
                        waited.append(i)
                        return 0

                return Done()

            args = SimpleNamespace(scenarios=None, slots=str(spec), out_dir=str(root / name),
                                   scenario=name, days=None, args=None, stagger=0)
            try:
                with patch.object(bench, 'say') as say:
                    assert bench.cmd_batch(args, popen=popen, sleep=lambda _: None) == 2
                assert waited == [0, 1, 2] and all(log.closed for log in logs)
            finally:
                for log in logs:
                    log.close()
            batch = json.loads(next((root / name).glob('*/batch.json')).read_text(encoding='utf-8'))
            first, missing, unnumbered = batch['runs']
            assert batch['counts'] == {'pass': 1, 'fail': 0, 'void': 2}
            assert first['probe_line'] == shown['probe_line'] and first['dry_run'] is True
            assert missing['probe_line'].startswith(f'{code} VOID: ') and 'no result was written' in missing['probe_line']
            assert unnumbered['probe_line'].startswith(f'{code} VOID: ')
            assert unnumbered['reasons'] == ['no numbered trial verdict']
            for row in batch['runs']:
                say.assert_any_call(row['probe_line'])


@test('P3 native feed and mist stages read real target flags before setting up a trial')
def _():
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / 'lua/ai-scenario-p3.lua').read_text(encoding='utf-8')
    result = lua.execute('''local code = ...
      local t = {fall = 3, closed = false, shuts = 0}
      local function p(x) return {x = x, y = 10, z = 5} end
      local b = {tile_info = function(x, y, z)
          return {depth = (x == 1 or x == 2) and z == 4 and 4 or x == 7 and t.fall or 0,
                  salt = x == 1, stagnant = x == 2}
      end, water_below = function() return nil, 'the water below is stagnant or salt' end,
      walk_group = function() return 66865 end}
      local wk = {stage = 'done', lever_id = 3, lever2_id = 4,
                  plan = {gate = p(5), gate2 = p(6), site = p(8), landing = {p(7)}, falls = {}}}
      local w = {load_state = function() return {works = {mist = wk}} end,
                 building = function(x) return {id = x} end,
                 lever_links = function() return {[5] = {3}, [6] = {4}} end,
                 is_linked = function(lever, target, links) return links[target][1] == lever end,
                 mist_step = function(a)
                     assert(a.shut and not a.dry_run); t.shuts = t.shuts + 1; return {ok = true}
                 end}
      local native = {global = {cur_year = 250, cur_year_tick = 100, world = {cur_savegame = {save_dir = 'copy'}}},
                      building_type = {[1] = 'Trap', [2] = 'Floodgate'}, trap_type = {Lever = 1}, building = {}}
      native.building.find = function(id)
          return {centerx = id, centery = 10, z = 5, getBuildStage = function() return 1 end,
                  getMaxBuildStage = function() return 1 end, getType = function() return id < 5 and 1 or 2 end,
                  trap_type = 1, gate_flags = {closed = t.closed, closing = false, opening = false}}
      end
      local e = setmetatable({df = native, reqscript = function(n) return n == 'ai-builder' and b or w end}, {__index = _G})
      assert(load(code, 'p3', 't', e))()
      local feed = e.stage({trial = 'p3_feed', salt_draw = p(1), stagnant_draw = p(2)}, false, 'a')
      assert(feed.ok and feed.probe.facts.salt_refused and feed.probe.facts.stagnant_refused)
      assert(e.stage({trial = 'p3_mist'}, true, 'a').dry_run and t.shuts == 0)
      local mist = e.stage({trial = 'p3_mist'}, false, 'a')
      assert(mist.ok and mist.probe.facts.fall_depth == 3 and t.shuts == 1)
      t.closed, t.fall = true, 0
      native.global.cur_year_tick = 230
      assert(e.facts('p3_mist', 'other') == nil and e.facts('p3_feed', 'a') == nil)
      local after = e.facts('p3_mist', 'a')
      return after.facts.gate, after.facts.gate2, after.facts.fall_depth, after.facts.walk_group
    ''', src)
    assert result == ('closed', 'closed', 0, 66865)


@test('P4 wagon travel has a numbered verdict and cannot pass on access or unload count alone')
def _():
    from scenario_defs import SCENARIOS
    from scenario_fake import play

    assert SCENARIOS['p4_wagon']['probe_code'] == 'P4.1'
    for mode, word in (('pass', 'SHOWN'), ('fail', 'NOT SHOWN'), ('void', 'VOID')):
        row = play('p4_wagon', mode, log=lambda _: None)
        assert row['dry_run'] is True and row['probe_line'].startswith(f'P4.1 {word}: '), row


@test('P4 all nine normal bench entries emit the correct SHOWN, NOT SHOWN and VOID lines')
def _():
    from scenario_p4 import SCENARIOS
    from scenario_fake import play

    for name, scene in SCENARIOS.items():
        for mode, word in (('pass', 'SHOWN'), ('fail', 'NOT SHOWN'), ('void', 'VOID')):
            row = play(name, mode, log=lambda _: None)
            assert row['outcome'] == mode and row['probe_line'].startswith(f'{scene["probe_code"]} {word}: '), (name, row)
            assert row['dry_run'] is True


@test('P4 a native unload count, unmatched identities and an early handoff do not prove wagon travel')
def _():
    from scenario_p4 import fake, trip

    before = fake('p4_wagon', 'pass', 0)
    assert trip(before, [{**before, 'unloaded': 1}], 'wagon') is None
    rows = [fake('p4_wagon', 'pass', i * 300) for i in range(1, 6)]
    for r in rows[1:]:
        r['traffic'][0]['id'] = 99
    assert trip(before, rows, 'wagon')[0] == 'void'
    before = fake('p4_refit', 'pass', 0)
    old_gone = {**fake('p4_refit', 'pass', 900), 'old_present': False}
    assert trip(before, [old_gone], 'wagon', True)[0] == 'fail'


@test('numbered probes pin their stage type, reject changed native targets, and require a checkpoint runner')
def _():
    from types import SimpleNamespace

    import scenario_bench as bench
    import scenario_gauntlet
    from scenario_probe_trade import sample

    assert bench.Play(None, 'p3_feed', args={'trial': 'p3_mist'}).args['trial'] == 'p3_feed'
    base = {'trial': 'p4_wagon', 'run': 'r', 'save': 'copy', 'staged_at': 104, 'targets': {'depot': 22}}
    track = SimpleNamespace(staged_reply={'probe': base}, rule={'trial': 'p4_wagon'}, now=109)
    read = {**base, 'targets': {'depot': 23}, 'tick': 109, 'facts': {'depot_id': 23}}
    sample(track, {'probe': read})
    assert not hasattr(track, 'probe_samples')
    read['targets'], read['facts'] = base['targets'], {'depot_id': 22}
    sample(track, {'probe': read})
    assert track.probe_samples == [read]
    try:
        scenario_gauntlet.checked(['p4_wagon'])
    except ValueError as e:
        assert 'scenario_bench.py run or batch' in str(e)
    else:
        assert False, 'the ordinary gauntlet admitted a checkpoint probe'
    from scenario_cli import result_row

    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / 'result.json'
        f.write_text('null', encoding='utf-8')
        assert result_row('p4_wagon', {'slot_dir': d, 'save': 'B'}, f)['outcome'] == 'void'


@test('P4 native caravan stage uses the existing home event and records the identified wagon and depot')
def _():
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    source = (ROOT / 'lua/ai-scenario-p4.lua').read_text(encoding='utf-8')
    actual = lua.execute('''local src = ...
      local depot = {id = 9, x1 = 6, x2 = 10, y1 = 8, y2 = 12, z = 5, times_wagon_completed_dropoff = 0,
                     getType = function() return 10 end, getBuildStage = function() return 3 end,
                     getMaxBuildStage = function() return 3 end}
      local wagon = {id = 126, civ_id = 41, race = 7, flags1 = {merchant = true, inactive = false, left = false},
                     pos = {x = 1, y = 9, z = 5}, relationship_ids = {[1] = -1}}
      local state = {cur_year = 250, cur_year_tick = 32, plotinfo = {civ_id = 41, caravans = {}},
          world = {cur_savegame = {save_dir = 'copy-B'}, units = {active = {}}, buildings = {other = {TRADE_DEPOT = {depot}}}}}
      local df = {global = state, building_type = {[10] = 'TradeDepot'}, caravan_state = {T_trade_state = {[1] = 'AtDepot'}},
          unit_relationship_type = {RiderMount = 1}, building = {find = function(n) if n == depot.id then return depot end end},
          unit = {find = function(n) if n == wagon.id then return wagon end end},
          creature_raw = {find = function(n) if n == 7 then return {creature_id = 'EQUIPMENT_WAGON'} end end}}
      local dfhack = {units = {isDead = function() return false end}}
      local scripts = {['ai-builder'] = {map_size = function() return 40, 40 end},
                       ['ai-feat-depot'] = {wagons_come = function() return true end}}
      local e = setmetatable({df = df, dfhack = dfhack, reqscript = function(n) return assert(scripts[n], n) end}, {__index = _G})
      assert(load(src, 'p4', 't', e))()
      local calls = 0
      local function force(_, dry)
          if not dry then calls = calls + 1 end
          return {ok = true, what = 'caravan'}
      end
      local dry = e.stage({trial = 'p4_wagon'}, true, 'run', force)
      assert(dry.ok and dry.dry_run and calls == 0)
      local start = e.stage({trial = 'p4_wagon'}, false, 'run', force)
      assert(start.ok and calls == 1 and start.caravan_called and start.probe.facts.depot_id == 9)
      state.world.units.active = {wagon}
      state.cur_year_tick = 40
      local entry = e.facts('p4_wagon', 'run')
      assert(entry.facts.traffic[1].edge and entry.facts.traffic[1].id == 126)
      wagon.pos.x, state.cur_year_tick, depot.times_wagon_completed_dropoff = 8, 85, 1
      local at = e.facts('p4_wagon', 'run')
      assert(at.facts.traffic[1].depot and at.facts.unloaded == 1)
      state.world.units.active, wagon.flags1.left = {}, true
      local exit = e.facts('p4_wagon', 'run')
      assert(e.facts('p4_pack', 'run') == nil and e.facts('p4_wagon', 'different') == nil)
      return exit.facts.traffic[1].id, exit.facts.traffic[1].left, exit.save
    ''', source)
    assert actual == (126, True, 'copy-B')


def p4_ban_track(initial=None):
    from scenario_defs import Track
    from scenario_p4 import SCENARIOS, fake

    trial = 'p4_ban'
    stage = {'trial': trial, 'run': 'marked', 'save': 'copy', 'staged_at': 3000, 'tick': 3000,
             'targets': {'depot': 31, 'bin': 50}, 'site_id': 3,
             'facts': initial if initial is not None else fake(trial, 'pass', 0, 3000)}
    track = Track(SCENARIOS[trial], {'probe': stage}, {'year': 0, 'tick': 3000})

    def watch(tick, row):
        read = {'year': 0, 'tick': tick}
        if row is not None:
            read['probe'] = {**stage, 'tick': tick, 'facts': row}
        track.update(read)

    return track, watch


@test('P4.3 needs the guarded click tied to the staged depot, caravan and exact legal child')
def _():
    from scenario_p4 import SCENARIOS, check, fake

    trial = 'p4_ban'
    assert SCENARIOS[trial]['config'] == {'trade_live_bans_on': True, 'trade_mixed_bin_on': True}
    staged_at = 3000
    initial = fake(trial, 'pass', 0, staged_at)
    late = fake(trial, 'pass', 300, staged_at)
    sold = fake(trial, 'pass', 600, staged_at)

    def verdict(*rows):
        track, watch = p4_ban_track(initial)
        for i, row in enumerate(rows, 1):
            watch(staged_at + 300 * i, row)
        return check(track, track.rule, True)[0]

    assert verdict(late, sold) == 'pass'
    press = sold['press']
    assert verdict(late, {**sold, 'press': None}) == 'fail'
    for patch in ({'depot_id': 11}, {'civ': 12}, {'tick': 2999}, {'selected_from_bin': [52, 51]}):
        assert verdict(late, {**sold, 'press': {**press, **patch}}) == 'fail'
    assert verdict(late, {**sold, 'banned_sold': True}) == 'fail'
    initial['bin_at_depot'] = False
    assert verdict(late, sold) == 'void'


@test('P4.3 absence needs a fresh watch from its original depot and caravan')
def _():
    from scenario_p4 import check, fake

    first = fake('p4_ban', 'fail', 300, 3000)
    replacement = {**first, 'same_visit': False}
    for final in (replacement, {**replacement, 'banned_sold': True}, {**first, 'bin_at_depot': False}, None):
        track, watch = p4_ban_track()
        watch(3300, first)
        watch(3600, final)
        assert check(track, track.rule, True)[0] == 'void'

    track, watch = p4_ban_track()
    watch(3300, first)
    watch(3600, first)  # The normal collector drops this duplicate but still sees a fresh watch.
    assert len(track.probe_samples) == 1
    assert check(track, track.rule, True)[0] == 'fail'
    watch(3600, None)  # A same-tick reload can leave the previous freshness stamp unchanged.
    assert check(track, track.rule, True)[0] == 'void'


@test('P4.3 receipts must already exist at their own watch tick')
def _():
    from scenario_p4 import check, fake

    first = fake('p4_ban', 'fail', 300, 3000)
    sold = fake('p4_ban', 'pass', 600, 3000)
    track, watch = p4_ban_track()
    watch(3300, first)
    watch(3600, {**sold, 'press': {**sold['press'], 'tick': 3800}})
    watch(3900, {**sold, 'press': None})
    assert check(track, track.rule, True)[0] == 'fail'

    for decisive, outcome in ((sold, 'pass'), ({**first, 'banned_sold': True}, 'fail')):
        track, watch = p4_ban_track()
        watch(3300, first)
        watch(3600, decisive)
        watch(3900, {**first, 'same_visit': False})
        assert check(track, track.rule, True)[0] == outcome


def native_ban_witness(boundary=None):
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    paths = [ROOT / 'lua' / name for name in ('ai-scenario-p4.lua', 'ai-bans.lua', 'ai-scenario-probe.lua')]
    return lua.execute('''local source, bans, probe, boundary = ...
        local depot = {id = 9, getType = function() return 10 end, getBuildStage = function() return 3 end,
            getMaxBuildStage = function() return 3 end, contained_items = {}}
        local visit = {entity = 41, trade_state = 1, time_remaining = 200}
        local function item(id, kind)
            return {id = id, getType = function() return kind end, getSubtype = function() return -1 end,
                getMaterial = function() return 0 end, getMaterialIndex = function() return 0 end,
                flags = {trader = false, artifact = false}, general_refs = {}}
        end
        local bin, legal, held = item(80, 5), item(81, 6), item(82, 7)
        bin.inside, legal.parent, held.parent = {legal, held}, bin, bin
        local state = {cur_year = 250, cur_year_tick = 32, plotinfo = {site_id = 3, civ_id = 41, caravans = {visit}},
            world = {cur_savegame = {save_dir = 'marked'}, mandates = {all = {}}}}
        local items = {[80] = bin, [81] = legal, [82] = held}
        local df = {global = state, building_type = {[10] = 'TradeDepot'}, building_item_role_type = {TEMP = 0},
            caravan_state = {T_trade_state = {[1] = 'AtDepot', AtDepot = 1}}, mandate_type = {Export = 0, [0] = 'Export'},
            item_type = {BIN = 5}, general_ref_type = {ENTITY_ITEMOWNER = 1},
            building = {find = function(n) if n == depot.id then return depot end end},
            item = {find = function(n) return items[n] end}}
        local dfhack = {onStateChange = {}, items = {getContainedItems = function(it) return it.inside or {} end,
            getContainer = function(it) return it.parent end}}
        local lib = setmetatable({df = df, dfhack = dfhack}, {__index = _G})
        assert(load(bans, 'ai-bans', 't', lib))()
        local e = setmetatable({df = df, dfhack = dfhack, SC_MAP_LOADED = 1, SC_MAP_UNLOADED = 2,
            reqscript = function(n) if n == 'ai-bans' then return lib end error(n) end}, {__index = _G})
        assert(load(source, 'p4', 't', e))()
        local watch_env = setmetatable({reqscript = function(n) assert(n == 'ai-scenario-p4') return e end}, {__index = _G})
        assert(load(probe, 'watch', 't', watch_env))()
        local function watch()
            local r = {}
            watch_env.watch_details(r, {p4 = 'p4_ban', run = 'test'}, function(f) return f() end)
            return r.probe
        end
        local function emit(sc)
            for _, f in pairs(dfhack.onStateChange) do f(sc) end
        end
        local args = {trial = 'p4_ban', depot = 9, bin = 80, legal = 81, banned = 82}
        assert(not e.stage(args, false, 'test').ok)
        depot.contained_items = {{item = bin, use_mode = 0}}
        state.world.mandates.all = {{timeout_counter = 0, timeout_limit = 100,
            item_type = 7, item_subtype = -1, mat_type = -1, mat_index = -1}}
        local unread = e.stage(args, false, 'test')
        assert(not unread.ok and unread.error:find('mandates'))
        state.world.mandates.all = {}
        legal.getSubtype = function() return nil end
        local unread_item = e.stage(args, false, 'test')
        assert(not unread_item.ok and unread_item.error:find('child item'))
        legal.getSubtype = function() return -1 end
        assert(e.stage(args, false, 'test').ok)
        state.cur_year_tick = 40
        state.world.mandates.all = {{mode = 0, timeout_counter = 0, timeout_limit = 100,
            item_type = 7, item_subtype = -1, mat_type = -1, mat_index = -1}}
        local flags = setmetatable({[0] = {selected = true}, [1] = {selected = true}, [2] = {selected = false}},
            {__len = function() return 3 end})
        local trade = {mer = visit, bld = {id = 10}, good = {[1] = {[0] = bin, [1] = legal, [2] = held}}, goodflag = {[1] = flags}}
        flags[0].selected = false
        assert(e.watch_ban_press(trade, depot) == nil)
        trade.bld = depot
        flags[0].selected = true
        assert(e.watch_ban_press(trade) == nil)
        flags[0].selected = false
        local complete = assert(e.watch_ban_press(trade))
        complete()
        assert(e.facts('p4_ban', 'test').facts.press == nil)
        local bought = assert(e.watch_ban_press(trade))
        if boundary == 'captured' then
            emit(e.SC_MAP_UNLOADED)
            emit(e.SC_MAP_LOADED)
        elseif boundary == 'site' then
            state.plotinfo.site_id = 4
            assert(e.watch_ban_press(trade) == nil)
        end
        legal.flags.trader, legal.parent, bin.inside = true, nil, {held}
        legal.general_refs = {{getType = function() return 1 end, entity_id = 41}}
        complete()
        if not boundary then assert(e.facts('p4_ban', 'test').facts.press == nil) end
        bought()
        if boundary == 'load' or boundary == 'unload' then
            assert(watch().facts.press ~= nil)
            state.cur_year_tick = 42
            emit(boundary == 'load' and e.SC_MAP_LOADED or e.SC_MAP_UNLOADED)
        end
        if boundary then return watch() == nil and e.watch_ban_press(trade) == nil end
        local facts = e.facts('p4_ban', 'test').facts
        return facts.press.depot_id, facts.press.selected_from_bin[1], facts.legal_owner, facts.banned_inside
    ''', *(path.read_text(encoding='utf-8') for path in paths), boundary)


@test('P4.3 native reader records only the named guarded transfer from the same staged depot and visit')
def _():
    assert native_ban_witness() == (9, 81, 41, True)


@test('P4.3 normal watch discards a receipt on either same-copy map event')
def _():
    assert native_ban_witness('load')
    assert native_ban_witness('unload')


@test('P4.3 a captured click callback cannot write evidence after reload or site change')
def _():
    assert native_ban_witness('captured')
    assert native_ban_witness('site')


if __name__ == '__main__':
    finish()
