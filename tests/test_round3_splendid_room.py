from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'brain')]

from features import f_showhalls as H
from harness import finish, test
from planner import Memory, PLANNER_CONFIG
from test_110_halls_show import hall, mem, rules, state, world


@test('spare work prefers use and fort traits, keeps its target, and falls back when switched off')
def _():
    rows = [hall(1, 'tavern', 2500, occupants=1), hall(2, 'temple', 900, occupants=4),
            hall(3, 'guildhall', 1800, occupants=4), hall(4, 'dining', 1900, occupants=3)]
    s = state(rows=rows, settings={'traits': {'piety': 90}})
    m = mem()
    H.note(s, m, PLANNER_CONFIG)
    assert H.in_hand(s, m)['zone'] == 2
    assert rules(s, m)['showhalls_work'] == {'type': 'hall_work', 'zone_id': 2, 'step': 'smooth'}
    rows[0]['occupants'] = 15
    s['settings']['traits'] = {'trade': 95}
    m = Memory.from_dict(m.to_dict())
    H.note(s, m, PLANNER_CONFIG)
    assert H.in_hand(s, m)['zone'] == 2
    rows[0]['occupants'] = 1
    m = mem()
    H.note(s, m, PLANNER_CONFIG)
    assert H.in_hand(s, m)['zone'] == 3
    m = mem()
    off = dict(PLANNER_CONFIG, showhalls_splendid_on=False)
    H.note(s, m, off)
    assert H.in_hand(s, m)['zone'] == 1
    rows[0].update(rough=0, plain=20)
    assert rules(s, m)['showhalls_work']['quiet_engrave'] is True
    assert rules(s, m, showhalls_splendid_on=False)['showhalls_work'] == {'type': 'hall_work', 'zone_id': 1, 'step': 'engrave'}


@test('a temple below its agreed tier gets its finish before highly used spare rooms')
def _():
    s = state(rows=[hall(1, 'tavern', 2500, occupants=20), hall(2, 'temple', 900, occupants=0)],
              locations={'list': [{'type': 'TEMPLE', 'religion': 17, 'tier': 0, 'value': 900, 'zones': [2]}]},
              petitions={'agreed': [{'loc': 'TEMPLE', 'religion': 17, 'tier': 1}]})
    m = mem()
    H.note(s, m, PLANNER_CONFIG)
    assert H.in_hand(s, m)['zone'] == 2


@test('the hall section reports citizens in live zones and can omit the new reading')
def _():
    lua, g = world()
    lua.execute('''
        local G = ...
        local W, E = G.W, G.E
        W.unit(1, {}, {pos = {x = 11, y = 12, z = 5}})
        W.unit(2, {}, {pos = {x = 32, y = 11, z = 5}})
        W.unit(3, {}, {pos = {x = 32, y = 12, z = 5}})
        E.dfhack.units.getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end
        E.dfhack.buildings = {findCivzonesAt = function(p)
            local out = {}
            for _, z in pairs(W.zones) do
                if p.z == z.z and p.x >= z.x1 and p.x <= z.x2 and p.y >= z.y1 and p.y <= z.y2 then
                    out[#out + 1] = z
                end
            end
            return out
        end}
    ''', g)
    assert {row.zone: row.occupants for row in g.H.section().halls.values()} == {13: 2, 933: 1}
    assert all(row.occupants is None for row in g.H.section(lua.eval('{splendid_room=false}')).halls.values())


@test('engraving rereads occupied beds across levels while smoothing and switch-off still mark')
def _():
    lua, g = world()
    source = (ROOT / 'lua' / 'ai-quiet.lua').read_text(encoding='utf-8')
    lua.execute('''
        local G, src = ...
        local W, E = G.W, G.E
        local Q = setmetatable({}, {__index = E})
        assert(load(src, 'quiet', 't', Q))()
        local old = E.reqscript
        E.reqscript = function(n) if n == 'ai-quiet' then return Q end return old(n) end
        E.df.civzone_type = {Bedroom = 1, Dormitory = 2}
        E.df.global.world = {buildings = {other = {BED = {{centerx = 3, centery = 10, z = 5}}}}}
        E.dfhack.buildings = {findCivzonesAt = function(p)
            return {{type = E.df.civzone_type.Bedroom, assigned_unit_id = W.unoccupied and -1 or 8}}
        end}
        local B = old('ai-builder')
        B.rock_count = function()
            return {tiles = 2, smooth = 2, to_engrave = 2, engraved = 0, waiting = 0, engraving = 0,
                    rough = {{x = 10, y = 10, text = 's'}},
                    plain = {{x = 10, y = 10, text = 'e'}, {x = 14, y = 10, text = 'e'}}}
        end
        B.quickfort_apply = function(mode, cells, z, ax, ay, command, dry)
            if not dry then for _, c in ipairs(cells) do W.marked[c.x .. ',' .. c.y] = true end end
            return {dig_designated = {value = #cells}}
        end
        B.qf_try = function(mode, cells, z, ax, ay, dry, need)
            local preview = B.quickfort_apply(mode, cells, z, ax, ay, 'run', true)
            assert(preview.dig_designated.value == need)
            return true, nil, dry and preview or B.quickfort_apply(mode, cells, z, ax, ay)
        end
    ''', g, source)
    args = lua.eval("{zone_id = 933, step = 'engrave', quiet_engrave = true, dry_run = true}")
    dry = g.H.hall_work(args)
    assert dry.ok and dry.held == 1 and not list(g.W.marked.keys())
    args.dry_run = None
    r = g.H.hall_work(args)
    assert r.ok and r.designated == 1 and r.held == 1 and list(g.W.marked.keys()) == ['14,10']
    beds = g.E.df['global'].world.buildings.other.BED
    beds[2] = lua.eval('{centerx = 14, centery = 10, z = 13}')
    g.W.marked = lua.table()
    waiting = g.H.hall_work(args)
    assert waiting.ok and waiting.waiting and waiting.designated == 0 and not list(g.W.marked.keys())
    m = mem()
    H._record({'type': 'hall_work', 'step': 'engrave'}, dict(waiting), m, 1200)
    assert not H.book(m).get('tries')
    assert g.H.hall_work(lua.eval("{zone_id = 933, step = 'smooth', quiet_engrave = true}")).designated == 1
    args.quiet_engrave = None
    assert g.H.hall_work(args).designated == 2
    g.W.unoccupied = True
    args.quiet_engrave = True
    assert g.H.hall_work(args).designated == 2


if __name__ == '__main__':
    finish()
