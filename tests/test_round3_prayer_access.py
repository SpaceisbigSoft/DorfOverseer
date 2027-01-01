from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'brain')]

from harness import finish, need_lua, test
from planner import Memory, PLANNER_CONFIG, plan
from planner_locations import _wish_met
from test_120_shrine import home, projects


@test('a blocked home gets one replacement and a reachable home restores the ceremonial offer')
def _():
    s = home(70)
    s['shrines'].update(home_shrine=True, home_route={'state': 'blocked'})
    assert [p['shrine_role'] for p in projects(s)] == ['home']
    off = dict(PLANNER_CONFIG, prayer_access_on=False)
    assert [p['shrine_role'] for p in projects(s, cfg=off)] == ['ceremonial']
    s['shrines']['home_route']['pending'] = 15
    assert not projects(s, Memory.from_dict(Memory().to_dict()))
    s['shrines']['home_route'].pop('pending')
    s['civ_alert'] = True
    assert not projects(s)
    s['civ_alert'] = False
    s['shrines']['home_route']['state'] = 'reachable'
    assert [p['shrine_role'] for p in projects(s)] == ['ceremonial']


@test('an agreed religion checks exact temples for both fulfillment and finishing')
def _():
    s = home(20)
    wish = {'loc': 'TEMPLE', 'religion': 71, 'deity_hf': 9, 'tier': 2, 'days': 330}
    wrong = {'type': 'TEMPLE', 'deity_hf': 9, 'tier': 2, 'value': 10000, 'zones': [8]}
    right = {'type': 'TEMPLE', 'religion': 71, 'tier': 1, 'value': 2100, 'zones': [7]}
    s['locations']['list'] = [wrong, right]
    off = dict(PLANNER_CONFIG, prayer_access_on=False)
    assert _wish_met(s, wish) == right
    assert _wish_met(s, wish, off) == wrong
    s['petitions'] = {'agreed': [wish]}
    s['supplies']['statues'] = 1
    actions = lambda cfg: [p.action for p in plan(s, Memory(), cfg)[0] if p.rule in ('petition_build', 'location_value')]
    assert any(a.get('zone_id') == 7 for a in actions(PLANNER_CONFIG))
    assert not actions(off)
    s['locations']['list'] = [wrong]
    assert any(a.get('religion') == 71 and 'deity_hf' not in a for a in actions(PLANNER_CONFIG))
    s['projects']['open'] = [{'id': 22, 'kind': 'temple', 'phase': 'dig', 'dedication': {'religion': 71}}]
    assert not actions(PLANNER_CONFIG)


@test('live shrine approaches recheck obstruction and reserve only a proved walk')
def _():
    need_lua()
    from embark_world import Embark

    e = Embark('flat')
    e.lua.execute('''
        local S = ...
        local h = {x = 20, y = 20, z = 40}
        local target = {x1 = 23, y1 = 20, x2 = 23, y2 = 20, z = 40}
        local obstruction
        local map = function(x, y)
            if y ~= 20 or x < 20 or x > 23 then return 'blocked' end
            if x == 21 and obstruction then return obstruction end
            return 'open'
        end
        local state, path = S.walk_route(h, target, map, function() return true end)
        assert(state == 'reachable' and #path == 4 and path[1].x == 23)
        for _, mode in ipairs({'blocked', 'dangerous', 'unreadable'}) do
            obstruction = mode
            state, path = S.walk_route(h, target, map, function() return true end)
            assert(state == mode and path == nil)
        end
        obstruction = nil
        assert(S.walk_route(h, target, map, function() return false end) == 'blocked')
    ''', e.mod('ai-shrine'))


@test('a shrine walk distinguishes a sealed boundary from an unexplored detour or danger')
def _():
    need_lua()
    from embark_world import Embark

    e = Embark('flat')
    e.lua.execute('''
        local S = ...
        local h = {x=20, y=20, z=40}
        local target = {x1=23, x2=23, y1=20, y2=20, z=40}
        for edge, expected in pairs({open='unreadable', unreadable='unreadable',
                                     dangerous='dangerous', blocked='blocked'}) do
            local function read(x, y)
                assert(x >= 16)
                if y ~= 20 or x > 20 then return 'blocked' end
                if x == 16 then return edge end
                return 'open'
            end
            local state, path = S.walk_route(h, target, read, function() return true end)
            assert(state == expected and path == nil)
        end
    ''', e.mod('ai-shrine'))


@test('the bridge reports the furnished shrine again after a route obstruction and a reload')
def _():
    need_lua()
    from test_g1_shrine_memorial import finish_shrine, landing, report, start_shrine

    e, contested, _, lane, _ = landing()
    started = start_shrine(e)
    assert report(e, 'shrines')['home_route']['pending'] == started['project_id']
    finish_shrine(e, started)
    route = report(e, 'shrines')['home_route']
    assert route['state'] == 'reachable' and route['project_id'] == started['project_id'], route
    shrine = e.mod('ai-shrine')
    _, path = shrine.keeps(e.mod('ai-builder'))
    assert any((p.x, p.y, p.z) == contested for p in path.values())
    assert shrine.report(False).home_route is None
    e.W.set(*contested, 'WALL', e.table({'hidden': False}))
    e.W.loaded['ai-builder'] = None
    route = report(e, 'shrines')['home_route']
    assert route['state'] == 'unreadable' and route.get('location_id') is None, route
    assert not shrine.claim(e.mod('ai-builder'), contested[2])(*contested[:2])
    assert e.W.peek(*lane[0]).shape.startswith('STAIR')

    # Seal every exit from the landing so the search can prove blockage.
    h = shrine.home(e.mod('ai-builder').projects_read_only())
    for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        e.W.set(h.x + dx, h.y + dy, h.z, 'WALL', e.table({'hidden': False}))
    e.W.loaded['ai-builder'] = None
    route = report(e, 'shrines')['home_route']
    assert route['state'] == 'blocked' and route.get('location_id') is None, route
    assert not shrine.claim(e.mod('ai-builder'), contested[2])(*contested[:2])


@test('older reachable shrines survive four replacements and a timed-out scan can recover')
def _():
    need_lua()
    from test_g1_shrine_memorial import finish_shrine, landing, start_shrine

    e, *_ = landing()
    started = start_shrine(e)
    finish_shrine(e, started)
    e.lua.execute('''
        local S, B, id = ...
        local data = B.projects_read_only()
        local h = S.home(data)
        for i = 1, 4 do
            table.insert(data.list, {id=id+i, kind='temple', phase='done',
                                     summary={shrine_role='home'}})
        end
        local now, cost, zone = 0, 1, S.zone
        S.os = {clock=function() return now end}
        S.zone = function(p)
            now = now + cost
            return zone(p)
        end
        local route, path = S.route_read(B, data, h)
        assert(route.state == 'unreadable' and not path and now == 1)
        cost = 0
        route, path = S.route_read(B, data, h)
        assert(route.state == 'reachable' and route.project_id == id and #path > 0)
    ''', e.mod('ai-shrine'), e.mod('ai-builder'), started['project_id'])


@test('consolidation keeps the proven daily shrine while other temples and taverns can retire')
def _():
    need_lua()
    from test_item9_social import lua_env

    lua, env = lua_env()
    env.reqscript = lua.eval("function(n) return {keeps = function() return {[0] = true} end} end")
    preview = env.social_consolidate(1, 1, True, True)
    assert 0 in list(preview.kept.values()) and env.ZONES[21].spec_sub_flag.active
    result = env.social_consolidate(1, 1, False, True)
    assert result.ok and env.ZONES[21].spec_sub_flag.active
    assert 'temple #8' in list(result.retired.values()) and 'tavern #1' in list(result.retired.values())
    result = env.social_consolidate(1, 1, False)
    assert result.ok and not env.ZONES[21].spec_sub_flag.active


if __name__ == '__main__':
    finish()
