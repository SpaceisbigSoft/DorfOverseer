"""F28 exercises the real picker and Trade clicks against native-shaped Lua fixtures."""

from harness import ROOT, finish, test
from test_trade import HEAVY, LuaRuntime, SCREEN, SRC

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
        e.df.mandate_type = {Export = 0, Make = 1, Guild = 2, [0] = 'Export', [1] = 'Make', [2] = 'Guild'}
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


def terms(lua, env, race='DWARF', enabled=False):
    source = (LUA_DIR / 'ai-feat-trade.lua').read_text(encoding='utf-8')
    return lua.execute('''local e, source, race, enabled = ...
        local feat = setmetatable({}, {__index = e})
        local reqscript = e.reqscript
        e.reqscript = function(n)
            if n == 'ai-feat-trade' then return feat end
            if n == 'ai-util' then return e.PART_LOCALS.U end
            return reqscript(n)
        end
        e.df.historical_entity = {find = function() return {race = 1} end}
        e.df.creature_raw = {find = function() return {creature_id = race} end}
        assert(load(source, 'ai-feat-trade', 't', feat))()
        if enabled then feat.set_terms({retries = 2, cap = 2}) end
        return feat
    ''', env, source, race, enabled)


@test('F28: the bridge defaults to the live guard and honors explicit master off')
def _():
    source = (LUA_DIR / 'ai-bridge-actions-trade.lua').read_text(encoding='utf-8')
    for enabled in (None, False):
        lua, env, trade, _, clicks = screen()
        action = lua.execute('''local e, trade, source = ...
            local original = e.press
            e.opened_by_ai = function() return true end
            e.press = function(...)
                local item = trade.good[1][1]
                e.df.global.world.mandates.all = {{mode = 0, timeout_counter = 0, timeout_limit = 100,
                    item_type = item:getType(), item_subtype = -1, mat_type = -1, mat_index = -1}}
                return original(...)
            end
            local bridge = setmetatable({BRIDGE_VERSION = '0.110.0', int_in = math.tointeger, txt = tostring,
                reqscript = function() return e end}, {__index = e})
            assert(load(source, 'trade-action', 't', bridge))()
            return bridge.act_trade_deal
        ''', env, trade, source)
        args = lua.eval("{wants = {{key = 'BAR:STEEL', count = 1}}, press = true, close = true}")
        args.trade_live_bans_on = enabled
        r = action(args)
        if enabled is None:
            assert r.press.legal_hold and not r.traded and r.closed and trade_clicks(clicks) == 0, dict(r)
        else:
            assert r.traded and trade_clicks(clicks) == 1, dict(r)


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


@test('F28: save and reload clears pending authority and a fresh deal reads the changed native state')
def _():
    lua, env, trade, flags, clicks = screen()
    feat = terms(lua, env)
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    saved = {side: [trade.goodflag[side][i].selected for i in range(len(trade.good[side]))] for side in (0, 1)}
    feat.FEATURE.on_unload()
    assert env.LAST_DEAL is None

    lua, env, trade, flags, clicks = screen()
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    for side, selections in saved.items():
        for i, selected in enumerate(selections):
            trade.goodflag[side][i].selected = selected
    trade.good[1][1].id = 210
    trade.good[1][4].value = 60
    ban(lua, env, trade.good[1][1])
    p = env.press('Trade', None, opts)
    assert p.legal_hold and trade_clicks(clicks) == 0, dict(p)
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    assert env.press('Trade', None, opts).traded and trade_clicks(clicks) == 1
    assert [i for i in range(6) if flags[i + 1].selected] == [4]


@test('F28: reads mandates past the display cap and distinguishes expiry, unknown timers and unread keys')
def _():
    lua, env, trade, _, _ = screen()
    lib = env.reqscript('ai-bans')
    assert len(lib.sale_bans()) == 0
    for _ in range(20):
        ban(lua, env, trade.good[1][4])
    ban(lua, env, trade.good[1][1])
    state = env.df['global'].world.mandates
    assert len(lib.read()) == 20 and len(lib.sale_bans()) == 21
    key = lib.sale_key(trade.good[1][1])
    assert lib.banned_by(lib.sale_bans(), key)
    state.all[21].timeout_counter = 100
    assert lib.banned_by(lib.sale_bans(), key) is None
    state.all[21].timeout_counter = None
    assert lib.banned_by(lib.sale_bans(), key)
    state.all[21].mat_index = None
    assert lib.sale_bans() is None
    state.all = None
    assert lib.sale_bans() is None


@test('F28: a verified non-export mandate is skipped, while an unknown numeric mode blocks a committed offer')
def _():
    lua, env, trade, _, clicks = screen()
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    ban(lua, env, trade.good[1][1])
    mandate = env.df['global'].world.mandates.all[1]
    mandate.mode = 1
    assert len(env.reqscript('ai-bans').sale_bans()) == 0
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    mandate.mode = 99
    p = env.press('Trade', None, opts)
    assert p.legal_hold and p.error == 'unread export mandates' and trade_clicks(clicks) == 0, dict(p)


@test('F28: the trial selects exactly one legal child, with the parent and held siblings unselected')
def _():
    lua, env, trade, flags, clicks = screen()
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    trade.good[1][1].getMaterialIndex = lua.eval('function() return 7 end')
    ban(lua, env, trade.good[1][1])
    mandate = env.df['global'].world.mandates.all[1]
    mandate.mat_type, mandate.mat_index = 0, 7
    trade.good[1][2].value = 60
    trade.good[1][3].flags.forbid = True
    opts = lua.table_from({'trade_live_bans_on': True, 'trade_mixed_bin_on': False})
    assert not env.deal(wants, 1.2, False, None, None, None, opts).ok
    opts.trade_mixed_bin_on = True
    dry = env.deal(wants, 1.2, True, None, None, None, opts)
    assert dry.ok and dry.given == 1 and not any(flags[i + 1].selected for i in range(6))
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    assert [i for i in range(6) if flags[i + 1].selected] == [2]
    p = env.press('Trade', None, opts)
    assert p.traded and trade_clicks(clicks) == 1, dict(p)


@test('F28: an unread or dangling container reference leaves a verified unrelated payment available')
def _():
    lua, env, trade, flags, clicks = screen()
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    trade.good[1][4].value = 60
    lua.execute('''local e, t = ...
        e.df.general_ref_type = {CONTAINS_ITEM = 1, CONTAINED_IN_ITEM = 2, IS_ARTIFACT = 3}
        local function ref(kind, it) return {getType = function() return kind end, item_id = it} end
        local bin = t.good[1][0]
        bin.general_refs = {ref(1, 999)} -- DFHack resolved no object for this native ref
        for i = 1, 3 do
            local it = t.good[1][i]
            it.general_refs = {ref(2, bin.id)}
            table.insert(bin.general_refs, ref(1, it.id))
        end
        t.good[1][4].general_refs = {}
        t.good[1][5].general_refs = {}
        t.good[1][5].getType = function() error('unread craft') end
    ''', env, trade)
    opts = lua.table_from({'trade_live_bans_on': True, 'trade_mixed_bin_on': True})
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    assert [i for i in range(6) if flags[i + 1].selected] == [4]
    assert env.press('Trade', None, opts).traded and trade_clicks(clicks) == 1


@test('F28: direct scripted press checks nested contents of the selected whole container')
def _():
    lua, env, trade, flags, clicks = screen()
    lua.execute('''local t = ...
        local bin, outer, protected = t.good[1][0], t.good[1][1], t.good[1][2]
        bin.inside, outer.inside, protected.parent = {outer}, {protected}, outer
    ''', trade)
    trade.good[1][2].flags.artifact = True
    flags[1].selected = True
    trade.goodflag[0][0].selected = True
    opts = lua.table_from({'trade_live_bans_on': True, 'manual': True})
    p = env.press('Trade', None, opts)
    assert p.legal_hold and p.error == 'protected trade good' and trade_clicks(clicks) == 0, dict(p)


@test('F28: a changed caravan invalidates the guarded selection')
def _():
    lua, env, trade, _, clicks = screen()
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    trade.mer = lua.table_from({'entity': 81})
    env.df['global'].plotinfo.caravans = lua.table_from([trade.mer])
    p = env.press('Trade', None, opts)
    assert p.legal_hold and not p.replan and trade_clicks(clicks) == 0, dict(p)


@test('F28: weight retry cannot ship a payment when the mandates become unread')
def _():
    lua, env, _, _, _ = screen()
    opts = lua.table_from({'trade_live_bans_on': True})
    presses = lua.execute(HEAVY, env)
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}, {key='CLOTH', count=1}}")
    r = env.deal(wants, 1.2, False, None, None, None, opts)
    assert r.ok
    p = env.press('Trade', None, opts)
    assert p.too_heavy, dict(p)
    env.df['global'].world.mandates.all = None
    r, p = env.press_lighter(r, p, wants, 1.2, None, None, opts)
    assert p.closed and not p.traded and presses() == 1, dict(p)
    assert 'unread export mandates' in r.weight_tries[1].next_error


@test('F28: repricing a merchant refusal reads a new ban before ticking the next offer')
def _():
    lua, env, trade, flags, clicks = screen()
    terms(lua, env, enabled=True)
    opts = lua.table_from({'trade_live_bans_on': True})
    trade.good[1][4].value = 70
    trade.good[1][4].getVolume = lua.eval('function() return 100 end')
    trade.good[1][4].getSolidDensity = lua.eval('function() return 100000 end')
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    r = env.deal(wants, 1.2, False, None, None, None, opts)
    assert r.ok and r.give_value == 50, dict(r)
    lua.execute('''local e, t, clicks = ...
        local original = e.require
        e.df.talk_line_type[30] = 'CouldNotFindCounterOffer1'
        e.require = function(n)
            local lib = original(n)
            if n ~= 'gui' then return lib end
            return {simulateInput = function(scr, key)
                if key ~= '_MOUSE_L' or #clicks > 0 then return lib.simulateInput(scr, key) end
                table.insert(clicks, {0, 0, key})
                t.talkline, t.mer.haggle_fail_count = 30, 1
                e.df.global.world.mandates.all = {{mode = 0, timeout_counter = 0, timeout_limit = 100,
                    item_type = e.df.item_type.FIGURINE, item_subtype = -1, mat_type = -1, mat_index = -1}}
            end}
        end
    ''', env, trade, clicks)
    p = env.press('Trade', None, opts)
    assert p.traded and trade_clicks(clicks) == 2 and r.give_value == 70, (dict(r), dict(p))
    assert [i for i in range(6) if flags[i + 1].selected] == [4]


@test('F28: plain deals use live owner keep settings and the selected caravan customs')
def _():
    lua, env, trade, _, _ = screen()
    terms(lua, env, race='ELF')
    lua.execute('''local e, t = ...
        local original = e.dfhack.matinfo.decode
        for i = 1, 3 do t.good[1][i].flags.forbid = true end
        local amulet = t.good[1][4]
        amulet.value = 60
        e.dfhack.matinfo.decode = function(it)
            if it == amulet then return {mode = 'inorganic', inorganic = {id = 'GOLD'}, material = {flags = {WOOD = true}}} end
            return original(it)
        end
        amulet.hasImprovements = function() return false end
    ''', env, trade)
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    assert not env.deal(wants, 1.2, True, None, None, None, opts).ok
    env.df.creature_raw.find = lua.eval("function() return {creature_id = 'DWARF'} end")
    assert env.deal(wants, 1.2, True, None, None, None, opts).ok
    opts.keep_treasures = True
    assert not env.deal(wants, 1.2, True, None, None, None, opts).ok
    opts.keep_treasures, opts.keep_trinkets = False, True
    assert not env.deal(wants, 1.2, True, None, None, None, opts).ok


def deal_with_unread_row(read):
    lua, env, trade, flags, clicks = screen()
    trade.good[1][4].value = 60
    lua.execute('''local e, it, name = ...
        local original = e.dfhack.items[name]
        e.dfhack.items[name] = function(item, ...)
            if item == it then error('unread offer') end
            return original(item, ...)
        end
    ''', env, trade.good[1][1], read)
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    r = env.deal(wants, 1.2, False, None, None, None, opts)
    assert r.ok and not flags[2].selected, dict(r)
    assert env.press('Trade', None, opts).traded and trade_clicks(clicks) == 1


@test('F28: an unread value leaves another funded sale available')
def _():
    deal_with_unread_row('getValue')


@test('F28: an unread description leaves another funded sale available')
def _():
    deal_with_unread_row('getDescription')


def meal_offer():
    lua, env, trade, _, clicks = screen()
    feat = terms(lua, env, enabled=True)
    feat.TERMS.meals = 1
    env.df.item_type.FOOD, env.df.item_type[20] = 20, 'FOOD'
    for i in range(1, 4):
        trade.good[1][i].mat = 420
    meal = trade.good[1][4]
    meal.t, meal.value, meal.n = 20, 60, 20
    unread = lua.eval("function() error('meal stack unreadable') end")
    opts = lua.table_from({'trade_live_bans_on': True})
    wants = lua.eval("{{key = 'BAR:STEEL', count = 1}}")
    return env, meal, unread, opts, wants, clicks


@test('F28: guarded meal selection requires a positive integer count and explicit off retains the old fallback')
def _():
    env, meal, unread, opts, wants, clicks = meal_offer()
    assert not env.deal(wants, 1.2, False, None, None, None, opts).ok
    meal.n = 0
    assert not env.deal(wants, 1.2, False, None, None, None, opts).ok
    meal.getStackSize = unread
    assert not env.deal(wants, 1.2, False, None, None, None, opts).ok
    assert trade_clicks(clicks) == 0
    opts.trade_live_bans_on = False
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    assert env.press('Trade', None, opts).traded and trade_clicks(clicks) == 1


@test('F28: meal count must still be readable at commit')
def _():
    env, meal, unread, opts, wants, clicks = meal_offer()
    meal.n = 1
    assert env.deal(wants, 1.2, False, None, None, None, opts).ok
    meal.getStackSize = unread
    p = env.press('Trade', None, opts)
    assert p.legal_hold and p.error == 'unread meal count' and not p.traded and trade_clicks(clicks) == 0, dict(p)


if __name__ == '__main__':
    finish()
