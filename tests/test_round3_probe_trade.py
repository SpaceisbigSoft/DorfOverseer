"""Numbered trade and water probes follow the ordinary bench."""
import sys
import json
import tempfile
from pathlib import Path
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


@test('P3 bench batch makes an independent copy for each trial and continues after refusal')
def _():
    import scenario_bench as bench
    from scenario_fake import FakeSlot

    events = []

    def fake_command(cmd):
        name = cmd[cmd.index('--scenario') + 1]
        path = Path(cmd[cmd.index('--out') + 1])
        slot = FakeSlot(name, 'void' if not events else 'pass')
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

    from types import SimpleNamespace
    with tempfile.TemporaryDirectory() as d:
        args = SimpleNamespace(slot_dir=d, game_dir=str(Path(d) / 'game'), save='region-b', out_dir=d, args=None, days=None)
        with patch.object(bench, 'say'):
            bench.one_slot(args, ['p3_inflow', 'p3_feed'], fake_command)
        res = json.loads(next(Path(d).glob('*/batch.json')).read_text(encoding='utf-8'))['runs']
    assert [r['outcome'] for r in res] == ['void', 'pass']
    assert res[0]['probe_line'].startswith('P3.2 VOID: ') and 'unavailable' in res[0]['probe_line']
    assert res[1]['probe_line'].startswith('P3.1 SHOWN: ')
    assert all(r['dry_run'] for r in res)
    assert events == [(n, step) for n in ('p3_inflow', 'p3_feed') for step in ('prepare', 'launch', 'load', 'ready', 'start_ai')]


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


if __name__ == '__main__':
    finish()
