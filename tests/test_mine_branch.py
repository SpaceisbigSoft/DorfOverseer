"""D2 guard geometry and staging."""
from harness import finish, need_lua, test
from lua_modules_util import LUA_DIR


def run(body):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime()
    lua.execute((LUA_DIR / "ai-mine-branch.lua").read_text(encoding="utf-8"))
    lua.execute("""
        landing = {x = 10, y = 10, z = 10}
        path = {{x = 11, y = 10, z = 10}, {x = 12, y = 10, z = 10}, {x = 13, y = 10, z = 10}}
        plan = {home = landing, tiles = path, site = {x = 11, y = 10, z = 10, who = 'mine'}}
        calls, state = {}, 'ready'
        local function called(s) calls[#calls + 1] = s end
        game = {
            save = function() called('save'); return true end,
            mark = function(tiles, dry) called('mark' .. #tiles .. (dry and 'dry' or '')); return true end,
            approach_ready = function() return true end,
            ask = function(site, dry) assert(site.who == 'mine'); called('ask'); return {ok = true, id = 9} end,
            bridge_state = function() return state end,
            still_safe = function() return true end,
        }
    """ + body)


@test("mine branch: switches, 30 citizens, both slider thresholds and the first poor-fort ore")
def _():
    run("""
        assert(not enabled(false, 80, 80, 80, true))
        assert(not enabled(true, 29, 80, 80, true))
        assert(not enabled(true, 30, 39, 39, true))
        assert(not enabled(true, 30, 40, 0, false))
        assert(enabled(true, 30, 40, 0, true))
        assert(enabled(true, 30, 0, 40, true))
    """)


@test("mine branch: a one-wide mouth goes sideways from the landing")
def _():
    run("""
        local s = site(landing, path, {})
        assert(s and s.dx == 1 and s.dy == 0 and s.half == 0 and s.home == 'near')
        path[2].y = 11
        assert(not site(landing, path, {}))
    """)


@test("mine branch: keep nine tiles from beds on every axis")
def _():
    run("""
        assert(not site(landing, path, {{x=11,y=10,z=18}}))
        assert(not site(landing, path, {{x=18,y=18,z=18}}))
        assert(site(landing, path, {{x=11,y=10,z=19}}))
    """)


@test("mine branch: start saves the plan before marking just the approach")
def _():
    run("assert(start(plan, game, false).ok and table.concat(calls, ',') == 'mark2dry,save,mark2')")


@test("mine branch: dry start and bridge request leave no site or dig writes")
def _():
    run("""
        assert(start(plan, game, true).ok and table.concat(calls, ',') == 'mark2dry')
        calls = {}
        assert(advance(plan, game, true).ok and table.concat(calls, ',') == 'ask' and not plan.bridge)
    """)


@test("mine branch: bridge testing holds the ore and a failed test never releases it")
def _():
    run("""
        assert(advance(plan, game, false).ok and plan.bridge == 9)
        calls, state = {}, 'testing'
        assert(not advance(plan, game, false).ok and #calls == 0)
        state = {ok=false, error='unread bridge record'}
        assert(not advance(plan, game, false).ok and #calls == 0 and not plan.abandoned)
        state = 'given_up'
        assert(not advance(plan, game, true).ok and #calls == 0 and not plan.abandoned)
        assert(not advance(plan, game, false).ok and table.concat(calls, ',') == 'save' and plan.abandoned)

        local missing = {bridge=10, tiles=path}
        calls, state = {}, nil
        assert(not advance(missing, game, false).ok and table.concat(calls, ',') == 'save' and missing.abandoned)
        state = 'ready'
        calls = {}
        assert(not advance(missing, game, false).ok and #calls == 0)
    """)


@test("mine branch: release once down and tested, or hold if the rock gains a bypass")
def _():
    run("""
        plan.bridge = 9
        game.still_safe = function() return false end
        assert(not advance(plan, game, false).ok and #calls == 0)
        game.still_safe = function() return true end
        assert(advance(plan, game, false).ok and plan.released)
        assert(table.concat(calls, ',') == 'mark1dry,mark1,save')
    """)


@test("mine bridge: commissioning holds for citizens and other living units past the span")
def _():
    from inner_world import Inner

    w = Inner()
    w.W.set(66, 70, 49, 51, 100, "FLOOR")
    bridge = w.ask(who="mine")
    for _ in range(12):
        result = w.do("step", bridge)
        assert result["ok"], result
        w.W.work()
        if result["stage"] == "link":
            break
    w.W.dwarf(68, 50, 100)
    assert w.do("step", bridge).get("stage") == "test"
    w.pass_(100)
    assert w.up() is False and w.W.pulls == 0
    w.lua.execute("""
        local w = ...
        w.folk[#w.folk] = nil
        w.other_units = {{pos={x=68,y=50,z=100}}}
    """, w.W)
    w.pass_(150)
    assert w.up() is False and w.W.pulls == 0
    w.W.other_units[1].dead = True
    w.pass_(500)
    assert w.do("state", bridge) == "ready" and w.W.pulls == 2
    assert w.W.IW.LOOK_ERROR is None


@test("mine branch: grade is read from the shared weapons metals catalog")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime()
    lua.execute("""
        local M = {
            ['ai-util'] = {citizens = function() local t = {}; for i=1,30 do t[i] = i end; return t end},
            ['ai-mine-branch'] = {enabled = function() return true end},
            ['ai-overseer-settings'] = {load_settings = function() return {} end, effective = function() return 40 end},
            ['ai-military-gear'] = {GEAR_METALS = {'IRON'}, gear_report = function() return {bars = bars} end},
        }
        reqscript = function(n) return assert(M[n], n) end
    """)
    lua.execute((LUA_DIR / "ai-mine-branch-game.lua").read_text(encoding="utf-8"))
    lua.execute("bars = {GOLD = 4, TIN = 2}; assert(not enabled('IRON')); bars.IRON = 1; assert(enabled('IRON'))")


@test("mine branch: a refused mark save rolls back the approach, and release checks current rock")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime()
    lua.execute("""
        local pure_src, adapter_src = ...
        local function copy(t)
            if type(t) ~= 'table' then return t end
            local out = {}
            for k,v in pairs(t) do out[k] = copy(v) end
            return out
        end
        local pure = setmetatable({}, {__index=_G})
        assert(load(pure_src, 'mine-branch', 't', pure))()
        local flags = {[11]={dig=0},[12]={dig=0},[13]={dig=0},[20]={dig=1}}
        local block = {flags={}}
        local saved, saves = {works={}}, 0
        local ready, hazard, bridges_on, dead_bridge, breach_on
        local function empty() return {} end
        local quiet = {merge_beds=empty, read_beds=empty, project_beds=empty}
        local recall = {
            load = function() return copy(saved) end,
            save = function(d)
                saves = saves + 1
                if saves == 2 and bridges_on then return false end
                saved = copy(d)
                return true
            end,
        }
        local builder = {
            tile_info=function(x,y,z)
                if x == 10 and y == 10 and z == 10 then return {shape='STAIR_UP'} end
                if x == 13 and y == 11 and z == 10 then
                    if hazard == 'bypass' then return {shape='FLOOR'} end
                    if hazard == 'unread' then return nil end
                end
                if hazard == 'ramp' and x == 13 and y == 11 and z == 9 then return {shape='RAMP'} end
                if y == 10 and z == 10 then
                    if ready and (x == 11 or x == 12) then return {shape='FLOOR'} end
                    return {shape='WALL', designated=flags[x] and flags[x].dig ~= 0,
                            warm=hazard == 'heat' and x == 13}
                end
                return {shape='WALL'}
            end,
            job_tiles=function() return {} end,
            load_projects=function() return {list={}} end,
        }
        df = {tile_dig_designation={Default=1}}
        function xyz2pos(x,y,z) return {x=x,y=y,z=z} end
        dfhack = {maps={
            getTileFlags=function(x) return flags[x] end,
            getTileBlock=function() return block end,
            getWalkableGroup=function() return 1 end,
        }}
        local mods = {['ai-util']={
            dig_forbidden=function() return false end,
            dig_near_hazard=function(x) if hazard == 'water' and x == 13 then return 'water' end end,
        },
            ['ai-inner-bridge']={state=function(id) assert(id == 5); return 'ready' end,
                                 at=function() return dead_bridge and dead_bridge.id end,
                                 watch_ensure=function() end},
            ['ai-inner-game']={load=function() return {switches={on=bridges_on}, list={dead_bridge}} end},
            ['ai-overseer-settings']={load_settings=function() return {mine_breach_on=breach_on} end},
            ['ai-builder']=builder, ['ai-mine-recall-game']=recall, ['ai-mine-branch']=pure, ['ai-quiet']=quiet}
        local function reload()
            local env = setmetatable({reqscript=function(n) return assert(mods[n], n) end}, {__index=_G})
            assert(load(adapter_src, 'mine-branch-game', 't', env))()
            return env
        end
        local branch = reload()
        local start = {x=10,y=10,z=10}
        local tiles = {{x=11,y=10,z=10},{x=12,y=10,z=10},{x=13,y=10,z=10}}
        local drift = {site=assert(pure.site(start,tiles,{})),home=start}
        local off = branch.start('IRON',tiles,drift,false,{ok=true})
        assert(off.ok == false, 'disabled inner bridges started work')
        assert(saves == 0 and flags[11].dig == 0, 'disabled inner bridges started work')
        assert(not branch.advance('IRON',true).ok)
        bridges_on = true
        local result = branch.start('IRON',tiles,drift,false,{})
        assert(not result.ok and result.error:find('could not be marked'), result.error)
        local plan = saved.works['mine_branch:11,10,10']
        assert(plan and not plan.tiles[1].kind and not plan.tiles[2].kind)
        assert(flags[11].dig == 0 and flags[12].dig == 0, 'new marks survived the refused save')
        assert(flags[13].dig == 0 and flags[20].dig == 1)
        branch = reload()
        result = branch.advance('IRON',false)
        assert(result.ok and result.mine_branch == 'approach', result.error)
        plan = saved.works['mine_branch:11,10,10']
        assert(plan.tiles[1].kind == 'Default' and plan.tiles[2].kind == 'Default')
        assert(flags[11].dig == 1 and flags[12].dig == 1 and flags[13].dig == 0 and flags[20].dig == 1)
        plan.bridge, ready = 5, true
        bridges_on = false
        assert(not branch.advance('IRON',false).ok and flags[13].dig == 0 and not plan.released)
        bridges_on = true
        for _, case in ipairs({'heat', 'water', 'ramp'}) do
            hazard = case
            assert(not branch.advance('IRON',true).ok, case .. ' passed the dry release check')
            assert(not branch.advance('IRON',false).ok and flags[13].dig == 0, case .. ' released the vein')
        end
        hazard = nil
        breach_on = false
        saved.incidents = {[plan.id] = {active=true}}
        saved.recalled = {}
        branch = reload()
        assert(not branch.advance('IRON',false).ok and flags[13].dig == 0, 'saved recall intent was ignored')
        saved.recalled[plan.id] = {{pos=plan.tiles[2], mark={dig=1}}}
        branch = reload()
        assert(not branch.advance('IRON',false).ok and flags[13].dig == 0, 'saved recalled marks were ignored')
        saved.incidents, saved.recalled = nil, nil
        result = branch.advance('IRON',false)
        assert(result.ok and result.mine_branch == 'ore' and flags[13].dig == 1, result.error)
        local filter = branch.filter({[1]=true})
        assert(filter.opens(10,11,10) and not filter.opens(11,10,10), 'a reserved mouth was offered again')
        flags[13].dig = 0
        plan = saved.works['mine_branch:11,10,10']
        plan.released, plan.bridge = nil, nil
        dead_bridge = {id=5, who='mine', given_up='no link after retries', site=plan.site}
        result = branch.advance('IRON',false)
        plan = saved.works['mine_branch:11,10,10']
        assert(not result.ok and plan.abandoned and not plan.bridge, 'the dead bridge was adopted')
        assert(branch.advance('IRON',false) == nil and flags[13].dig == 0)
        assert(not branch.filter({[1]=true}).opens(11,10,10), 'abandoning released a physical claim')
        plan.abandoned, plan.bridge, dead_bridge = nil, 5, nil
        hazard = 'unread'
        assert(not branch.advance('IRON',false).ok and not plan.abandoned)
        hazard = 'bypass'
        assert(not branch.advance('IRON',true).ok and not plan.abandoned)
        assert(not branch.advance('IRON',false).ok and flags[13].dig == 0)
        plan = saved.works['mine_branch:11,10,10']
        assert(plan.abandoned and not plan.released and plan.bridge == 5, 'the open bypass kept the order pending')
    """, (LUA_DIR / "ai-mine-branch.lua").read_text(encoding="utf-8"),
        (LUA_DIR / "ai-mine-branch-game.lua").read_text(encoding="utf-8"))


@test("mine branch: an unread guard is reported and confirmed poor stock still mines ordinarily")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime()
    source = (LUA_DIR / "ai-bridge-actions-works.lua").read_text(encoding="utf-8")
    start = source.index("function act_mine_ore(a)")
    lua.execute(source[start:source.index("\nend", start) + len("\nend")])
    lua.execute("""
        local reads_fail, unguarded = true, 0
        function int_in(n, lo, hi) return n >= lo and n <= hi and n or nil end
        function reqscript(name)
            if name == 'ai-mine-branch-game' then
                return {enabled=function()
                    if reads_fail then error('gear report unavailable') end
                    return false
                end}
            end
            assert(name == 'ai-industry')
            return {mine=function(_, _, _, _, _, branch)
                assert(branch == nil)
                unguarded = unguarded + 1
                return {ok=true}
            end}
        end
        local held = act_mine_ore({metal='IRON'})
        assert(held.ok == false and held.waiting and unguarded == 0)
        reads_fail = false
        assert(act_mine_ore({metal='IRON'}).ok and unguarded == 1)
    """)


if __name__ == "__main__":
    finish()
