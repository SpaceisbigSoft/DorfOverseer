"""F28 exercises the real picker and Trade clicks against native-shaped Lua fixtures."""

from harness import ROOT, finish, test
from test_trade import LuaRuntime, SCREEN, SRC

LUA_DIR = ROOT / 'lua'


def screen():
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, _, flags, clicks = lua.execute(SCREEN, SRC)
    bans = (LUA_DIR / 'ai-bans.lua').read_text(encoding='utf-8')
    legal_path = LUA_DIR / 'ai-trade-legal.lua'
    legal = legal_path.read_text(encoding='utf-8') if legal_path.is_file() else None
    trade = lua.execute('''
        local e, bans, legal = ...
        local t = e.df.global.game.main_interface.trade
        e.df.mandate_type = {Export = 0, Make = 1}
        e.df.global.world.mandates = {all = {}}
        t.mer.entity = 42
        for side = 0, 1 do
            for i = 0, #t.good[side] - 1 do
                local it = t.good[side][i]
                it.id, it.flags = side * 100 + i, {trader = side == 0, artifact = false, forbid = false}
                it.getSubtype = function() return -1 end
                it.getMaterialIndex = function() return 0 end
            end
        end
        for i = 1, 3 do t.good[1][i].parent = t.good[1][0] end
        e.dfhack.items.getContainer = function(it) return it.parent end
        local reqscript = e.reqscript
        local modules = {}
        e.reqscript = function(n) return modules[n] or reqscript(n) end
        for _, spec in ipairs({{'ai-bans', bans}, {'ai-trade-legal', legal}}) do
            if spec[2] then
                local m = setmetatable({}, {__index = e})
                assert(load(spec[2], spec[1], 't', m))()
                modules[spec[1]] = m
            end
        end
        return t
    ''', env, bans, legal)
    assert env.calibrate('Trade').ok
    return lua, env, trade, flags, clicks


def ban(lua, env, item):
    mandates = env.df['global'].world.mandates.all
    mandates[len(mandates) + 1] = lua.table_from({
        'mode': 0, 'timeout_counter': 0, 'timeout_limit': 100,
        'item_type': item.getType(item), 'item_subtype': -1, 'mat_type': -1, 'mat_index': -1,
    })


def trade_clicks(clicks):
    return sum(clicks[i][3] == '_MOUSE_L' for i in range(1, len(clicks) + 1))


@test('F28: a native mandate made after selection stops the Trade click')
def _():
    lua, env, trade, flags, clicks = screen()
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    selected = next(trade.good[1][i] for i in range(6) if flags[i + 1].selected)
    ban(lua, env, selected)
    p = env.press('Trade', None, opts)
    assert p.legal_hold and not p.traded and trade_clicks(clicks) == 0, dict(p)


@test('F28: refreshes and reprices once with an eligible replacement payment')
def _():
    lua, env, trade, flags, clicks = screen()
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    trade.good[1][4].value = 60
    trade.good[1][4].getVolume = lua.eval('function() return 100 end')
    trade.good[1][4].getSolidDensity = lua.eval('function() return 100000 end')
    r = env.deal(wants, 1.2, False, None, None, None, opts)
    assert r.ok and r.give_value == 50 and not flags[5].selected, dict(r)
    ban(lua, env, trade.good[1][1])
    p = env.press('Trade', None, opts)
    assert p.traded and trade_clicks(clicks) == 1 and r.give_value == 60, (dict(r), dict(p))
    assert [i for i in range(6) if flags[i + 1].selected] == [4]


@test('F28: master off reproduces the old click with a newly banned payment')
def _():
    lua, env, trade, flags, clicks = screen()
    opts = lua.table_from({'trade_live_bans_on': False, 'trade_mixed_bin_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    selected = next(trade.good[1][i] for i in range(6) if flags[i + 1].selected)
    ban(lua, env, selected)
    p = env.press('Trade', None, opts)
    assert p.traded and trade_clicks(clicks) == 1, dict(p)


@test('F28: counteroffer never clicks again if the original payment is now banned, even without trade terms')
def _():
    lua, env, trade, flags, clicks = screen()
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    env.COUNTER = True
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    selected = next(trade.good[1][i] for i in range(6) if flags[i + 1].selected)
    lua.execute('''
        local e, it = ...
        local original = e.require
        e.require = function(n)
            local lib = original(n)
            if n ~= 'gui' then return lib end
            local simulate = lib.simulateInput
            return {simulateInput = function(scr, key)
                simulate(scr, key)
                if key == '_MOUSE_L' then
                    e.df.global.world.mandates.all = {{mode = 0, timeout_counter = 0, timeout_limit = 100,
                        item_type = it:getType(), item_subtype = -1, mat_type = -1, mat_index = -1}}
                end
            end}
        end
    ''', env, selected)
    p = env.press('Trade', None, opts)
    assert p.legal_hold and not p.traded and not p.refused and trade_clicks(clicks) == 1, dict(p)
    assert not any(flags[i + 1].selected for i in range(6))


@test('F28: unload clears pending authority and a fresh deal reads the changed native state')
def _():
    lua, env, trade, flags, clicks = screen()
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    trade.good[1][4].value = 60
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    env.forget()
    ban(lua, env, trade.good[1][1])
    p = env.press('Trade', None, opts)
    assert p.legal_hold and trade_clicks(clicks) == 0, dict(p)
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    assert env.press('Trade', None, opts).traded and trade_clicks(clicks) == 1
    assert [i for i in range(6) if flags[i + 1].selected] == [4]


if __name__ == '__main__':
    finish()
