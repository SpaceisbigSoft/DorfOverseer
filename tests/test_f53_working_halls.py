"""F53 exercises the overflow action with the real room fit and walk code."""
from __future__ import annotations

import sys
from pathlib import Path

from lupa.lua53 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'brain'), str(ROOT / 'tests')]
from harness import finish, test  # noqa: E402


def scene(base_check: str):
    lua = LuaRuntime(unpack_returned_tuples=True)
    scripts = {}
    for name in ('ai-siege', 'ai-feat-decor', 'ai-worksteps', 'ai-working-halls'):
        path = ROOT / 'lua' / (name + '.lua')
        if path.exists():
            scripts[name] = path.read_text(encoding='utf-8')
    lua.execute(r'''
        local sources, check = ...
        local saved = {}
        local modules = {['ai-util']={abs_tick=function() return 1200 end,
            site_get=function(_, fallback) return saved.book or fallback end,
            site_put=function(_, book) saved.book=book; return true end}}
        local function script(name)
            if modules[name] then return modules[name] end
            if not sources[name] then return {} end
            local env = setmetatable({reqscript = script}, {__index = _G})
            modules[name] = env
            assert(load(sources[name], name, 't', env))()
            return env
        end
        local S = script('ai-siege')
        local W = script('ai-working-halls')
        local D = script('ai-feat-decor')
        local inside, shapes, rooms, placed = {}, {}, {}, {}
        local key = function(x,y,z) return (z*4096+y)*4096+x end
        local function put(x,y,z, shape)
            inside[key(x,y,z)] = true
            shapes[key(x,y,z)] = shape or 'FLOOR'
        end
        local function room(x,y,z)
            for dx=-1,1 do for dy=-1,1 do put(x+dx,y+dy,z) end end
            put(x,y+2,z)
            rooms[#rooms+1] = {x1=x-1,x2=x+1,y1=y-1,y2=y+1,z=z}
        end
        room(6, 5, 5)
        room(20, 5, 5)
        for x=6,20 do put(x,8,5) end
        put(21,8,5)
        put(22,8,5)
        local land = {inside = inside}
        local state = {pending=false, blocked={}, supplies={stone={{x=20,y=8,z=5}}},
                       civic={{x=22,y=8,z=5}}, blocked_fit={}, alarm=false}
        local job, building = {id=99,flags={suspend=false},worker=true}, {id=27}
        S.tile = function(x,y,z)
            local shape = shapes[key(x,y,z)]
            return {shape=shape or 'WALL', walk=shape ~= nil, occupied=state.blocked_fit[key(x,y,z)]}
        end
        S.gates = function() return {GATES = land} end
        S.shop_context = function() return {taken={},rooms=rooms,starts={{x=1,y=5,z=5}}} end
        S.builder = function() return {load_projects=function() return {list={}} end} end
        S.SHOP_PARTS.place = function(_,_,_,kind,_,dry,_,p)
            if not dry then placed[#placed+1] = p; state.pending=true; building.kind=kind end
            return {ok=true,at=p}
        end
        D.GAME.unbuilt = function() return state.pending end
        if W.GAME then
            W.GAME.scene = function(_, _, _, _, _)
                if state.slow then state.clock = state.clock + 1; return end
                return not state.alarm and {sources=state.supplies,civic=state.civic,
                    pass=function(x,y,z) return inside[key(x,y,z)] and not state.blocked[key(x,y,z)] end,
                    shape=function(x,y,z) return shapes[key(x,y,z)] or 'WALL' end,
                    allowed=function(x,y,z) return not state.blocked_fit[key(x,y,z)] end} or nil
            end
            W.GAME.at = function(p) if state.pending and p.x == placed[#placed].x then return building end end
            W.GAME.find = function(id) if state.pending and id == building.id then return building end end
            W.GAME.kind_of = function(b) return b.kind end
            W.GAME.construction = function() return job end
            W.GAME.alarm = function() return state.alarm end
            W.GAME.release = function(j) j.worker = false end
            W.GAME.reachable = function() return not state.unreachable end
        end
        local E = setmetatable({D=D,W=W,state=state,placed=placed,put=put,room=room,key=key,job=job,saved=saved}, {__index=_G})
        assert(load(check, 'check', 't', E))()
    ''', lua.table_from(scripts), base_check)


@test('An already needed overflowing craft shop chooses the alcove with a shorter safe pickup and return')
def _():
    scene('''
        local r = D.shop_in_hall{shops={'Craftsdwarfs'}, working_hall={civic=true}}
        assert(r.ok and r.placed[1].x == 20, 'the old room picks the nearer fort anchor and makes a long detour')
        assert(r.placed[1].working_hall and #placed == 1)
    ''')


@test('Off, blocked input, unread supply and reserved geometry keep the legacy shop')
def _():
    scene('''
        local a = {shops={'Craftsdwarfs'},dry_run=true}
        assert(D.shop_in_hall(a).placed[1].x == 6)
        a.working_hall={civic=true}
        state.blocked[key(20,7,5)] = true
        assert(D.shop_in_hall(a).placed[1].x == 6)
        state.blocked={}
        state.blocked_fit[key(20,5,5)] = true
        assert(D.shop_in_hall(a).placed[1].x == 6)
        state.blocked_fit={}
        state.supplies={}
        assert(D.shop_in_hall(a).placed[1].x == 6 and #placed == 0 and not saved.book)
        a.shops={'Butchers'}
        assert(D.shop_in_hall(a).placed[1].x == 6)
    ''')


@test('A live stair connects the shorter cellar to the fort; blocking the stair keeps the shop upstairs')
def _():
    scene('''
        room(6,5,4)
        put(6,8,4,'STAIR_UP')
        put(6,8,5,'STAIR_DOWN')
        put(7,8,4)
        state.supplies={stone={{x=7,y=8,z=4}}}
        local ask={shops={'Craftsdwarfs'},working_hall={stack=true},dry_run=true}
        local preferred=D.shop_in_hall(ask)
        assert(preferred.ok and preferred.placed[1].z == 4 and preferred.placed[1].working_hall)
        state.blocked[key(6,8,5)] = true
        assert(D.shop_in_hall(ask).placed[1].z == 5)
    ''')


@test('A pending workshop survives load, releases its taken job on alarm and resumes only when its site is reachable')
def _():
    scene('''
        local ask={shops={'Craftsdwarfs'},working_hall={civic=true}}
        assert(D.shop_in_hall(ask).placed[1].x == 20)
        assert(saved.book.Craftsdwarfs.job == job.id)
        D.FEATURE.on_load()
        assert(D.shop_in_hall(ask).waiting and #placed == 1)
        state.alarm=true
        D.FEATURE.ensure()
        assert(job.flags.suspend and not job.worker and saved.book.Craftsdwarfs.paused)
        D.FEATURE.on_load()
        state.alarm, state.unreachable=false,true
        D.FEATURE.ensure()
        assert(job.flags.suspend)
        state.unreachable=false
        D.FEATURE.ensure()
        assert(not job.flags.suspend and not saved.book.Craftsdwarfs.paused)
        state.pending=false
        D.FEATURE.ensure()
        assert(not saved.book.Craftsdwarfs)
    ''')


@test('An interrupted optional read resumes safely; a live alarm cancels the preference')
def _():
    scene('''
        state.clock, state.slow = 0,true
        W.GAME.clock = function() return state.clock end
        local ask={shops={'Craftsdwarfs'},working_hall={civic=true}}
        local r=D.shop_in_hall(ask)
        assert(r.searching and #placed == 0)
        state.slow, state.alarm=false,true
        r=D.shop_in_hall(ask)
        assert(r.ok and r.placed[1].x == 6 and not r.placed[1].working_hall)
    ''')


@test('The dance floor is contiguous, stays clear of the entrance ring and is stable on reload')
def _():
    scene('''
        local zone={x1=1,y1=1,x2=10,y2=8,z=5}
        local free=function(x,y) return x ~= 3 end -- A gap in the actual floor mask.
        local b=W.dance_floor(zone, free)
        assert(b and b.x1 == 4 and b.x2 == 8 and b.y1 == 2 and b.y2 == 6)
        assert(W.in_dance(b,6,4,5) and not W.in_dance(b,6,4,6) and not W.in_dance(b,4,1,5))
        D.FEATURE.on_load()
        local again=W.dance_floor(zone, free)
        assert(b.x1 == again.x1 and b.y1 == again.y1)
        assert(not W.dance_floor(zone,function(x,y) return y ~= 4 end))
    ''')


@test('The cap-held ordinary proposal carries F53 only in eligible forts with the switch on')
def _():
    from planner_core import Proposal
    from planner_slots import cap_full_pass

    def ask(cfg, traits, **opts):
        s = {'projects': {'max_open': 2, 'open': [{'id': i, 'kind': 'temple', 'phase': 'dig'} for i in range(4)]},
             'halls': {'finished': 1}, 'settings': {'traits': traits}}
        p = Proposal('workshop', dict(type='start_project', kind='workshops', shops=['Kitchen'], **opts), 'needed', 6)
        ps = [p]
        cap_full_pass(s, ps, [], cfg)
        assert ps
        return p.action

    legacy = {'type': 'shop_in_hall', 'shops': ['Kitchen']}
    assert ask({}, {'industriousness': 80})['working_hall']['civic']
    assert ask({}, {'verticality': 80})['working_hall']['stack']
    assert ask({'working_halls_on': False}, {'industriousness': 80}) == legacy
    assert 'working_hall' not in ask({}, {'industriousness': 80}, ruler=True)
    assert 'working_hall' not in ask({}, {'industriousness': 80}, mood=True)


if __name__ == '__main__':
    finish()
