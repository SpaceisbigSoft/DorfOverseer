-- ai-trade-choose (0.118): two caravans at the depot, and the trade screen asks which one: one is picked by its line.
--
-- A part of ai-trade, not a script of its own: ai-trade.lua loads it into its own environment, after ai-trade-screen.
--
-- DF sets `choosing_merchant` and fills `merlist` (df.d_interface.xml, trade_interfacest); DFHack only names that state
-- (Gui.cpp, ".../Trade/ChoosingMerchant"). What else DF writes when a line is clicked (mer, civ, st, the talkers, the
-- lists of goods) no source says, so none of it is written here: the line is clicked, DF does the rest. The line is
-- known by the caravan's own name alone, and where it can't be told for sure nothing is clicked.
--
-- Checked on the way: every entry of merlist is one of plotinfo.caravans (the pointers compared, nothing followed); the
-- one wanted stands at the depot and is not done with; its name stands in one line only; after the click the question
-- is gone and `mer` is one of the caravans of now, not done with. Anything else: ai-trade-screen closes the screen, and
-- it is opened again once one of them has left (as before).

if not PART_LOCALS then qerror('ai-trade-choose is a part of ai-trade; run ai-trade') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-trade-choose'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local translate, trade_screen = PART_LOCALS.translate, PART_LOCALS.trade_screen   -- (r9) the hub's locals

FILL_FRAMES = 10          -- after the pick nothing of its goods is read for so many frames: DF makes its lists anew
TEXT_ROWS = 40            -- rows of the screen told at most
PICKS = PICKS or {}       -- caravan's key -> times picked this visit: the one picked less goes first

-- letters a to z and digits, all else a blank: the screen's rows and the names made alike (one byte stays one byte)
local function letters(s) return (tostring(s or ''):lower():gsub('[^a-z0-9]', ' ')) end

-- The whole screen, one string a row; a tile that can't be read is a blank, and counted
function screen_rows()
    local gps, rows, blind = df.global.gps, {}, 0
    for y = 0, gps.dimy - 1 do
        local cs = {}
        for x = 0, gps.dimx - 1 do
            local ok, t = pcall(dfhack.screen.readTile, x, y)
            local ch = ok and t and tonumber(t.ch) or nil
            if not ch then blind = blind + 1 end
            cs[#cs + 1] = ch and ch >= 32 and ch < 127 and string.char(ch) or ' '
        end
        rows[y + 1] = table.concat(cs)
    end
    return rows, blind
end

-- a caravan's names as its line may tell them, the surest first: {{whole names}, {single words}, {its people's kind}}
function caravan_names(c)
    local ent = df.historical_entity.find(c.entity)
    if not ent then return {{}, {}, {}} end
    local whole, words, kind = {}, {}, {}
    local told = translate(ent.name, true)
    for _, english in ipairs({true, false}) do
        local n = letters(translate(ent.name, english)):gsub('^the ', ''):gsub('^%s+', ''):gsub('%s+$', '')
        if #n >= 4 then whole[#whole + 1] = n end
        for w in n:gmatch('%w+') do if #w >= 4 then words[#words + 1] = w end end
    end
    pcall(function()
        for _, n in ipairs(df.creature_raw.find(ent.race).name) do
            local w = letters(n)
            if #w >= 3 then kind[#kind + 1] = w end
        end
    end)
    return {whole, words, kind, told = dfhack.df2utf and dfhack.df2utf(told) or told}
end

-- Pure: where one of `list` stands alone in the rows: {{x, y, w}} from 0 on, the first of each row
local function stands(rows, list)
    local out = {}
    for y, row in ipairs(rows) do
        local text = ' ' .. letters(row) .. ' '
        for _, n in ipairs(list) do
            local a = text:find(' ' .. n .. ' ', 1, true)
            if a then out[#out + 1] = {x = a - 1 + #n // 2, y = y - 1}; break end
        end
    end
    return out
end

-- Pure: the line of names[i] among the caravans' names: {x, y} (the middle of the word found) and how, or nil and why.
-- A word another of them has too says nothing; words on two rows running are one line, broken.
function line_of(rows, names, i)
    local why = 'its name is not on the screen'
    for level, how in ipairs({'name', 'word', 'people'}) do
        local others, mine = {}, {}
        for j, n in ipairs(names) do
            if j ~= i then for _, w in ipairs(n[level]) do others[w] = true end end
        end
        for _, w in ipairs(names[i][level]) do if not others[w] then mine[#mine + 1] = w end end
        local at = stands(rows, mine)
        if #at > 0 then
            if at[#at].y - at[1].y <= 1 then return at[1], how end
            why = 'its ' .. how .. ' stands in ' .. #at .. ' rows'
            if level == 1 then return nil, why end
        end
    end
    return nil, why
end

-- What the screen shows while it asks: {listed, at_depot, lines = {{civ, done, x, y, how | why}}, text, blind, ...}, and
-- the caravans in the list's order (nil when one of them is no caravan of now)
function read_chooser(t)
    local r = {at_depot = at_depot_now(), lines = {}}
    local rows, cs = {}, {}
    pcall(function() r.focus = table.concat(dfhack.gui.getFocusStrings(dfhack.gui.getDFViewscreen(true)), ' ') end)
    pcall(function() r.scroll, r.buildlists = t.scroll_position_merlist, t.buildlists end)
    pcall(function()
        rows, r.blind = screen_rows()
        r.text = {}
        for y, row in ipairs(rows) do
            if row:find('%w') and #r.text < TEXT_ROWS then
                r.text[#r.text + 1] = (y - 1) .. ': ' .. row:gsub('%s%s%s+', '   '):sub(1, 120)
            end
        end
    end)
    local ok, err = pcall(function()
        r.listed = #t.merlist
        for i = 0, r.listed - 1 do
            local m, live = t.merlist[i], nil
            for _, c in ipairs(df.global.plotinfo.caravans) do if c == m then live = c end end
            if not live then error('caravan ' .. i .. ' of its list is none of those here now', 0) end
            cs[i + 1] = live
        end
    end)
    if not ok then r.error = tostring(err):sub(1, 160) return r, nil end
    local names = {}
    for i, c in ipairs(cs) do
        local okn, n = pcall(caravan_names, c)
        names[i] = okn and n or {{}, {}, {}}
    end
    for i, c in ipairs(cs) do
        local at, how = line_of(rows, names, i)
        r.lines[i] = {civ = names[i].told, entity = tonumber(c.entity), done = is_done(c) or nil,
                      x = at and at.x, y = at and at.y, how = at and how, why = not at and how or nil}
    end
    return r, cs
end

-- One of the caravans picked by a click on its line. The reading, with `picked` (its people's name) once it is, else
-- `error`: nothing was clicked, or the click did not pick one to trade with.
function pick_merchant()
    local t = trade_screen()
    if not (t.open and t.choosing_merchant == true) then return {error = 'the screen asks nothing'} end
    if not opened_by_ai() then return {error = 'the player opened this screen'} end
    local r, cs = read_chooser(t)
    if not cs then return r end
    local best
    for i, c in ipairs(cs) do
        local l, key = r.lines[i], caravan_key(c)
        if l.y and key and not l.done and c.trade_state == df.caravan_state.T_trade_state.AtDepot then
            local n, left = PICKS[key] or 0, tonumber(c.time_remaining) or 0
            if not best or n < best.n or n == best.n and left < best.left then best = {l = l, key = key, n = n, left = left} end
        end
    end
    if not best then r.error = r.error or 'no line can be told to be a caravan still to trade with' return r end
    PICKS[best.key] = best.n + 1
    r.clicked = {best.l.x, best.l.y}
    local ok, err = pcall(click_tile, best.l.x, best.l.y)
    if not ok then r.error = 'the click failed: ' .. tostring(err):sub(1, 120) return r end
    if not t.open then r.error = 'the click closed the screen' return r end
    if t.choosing_merchant ~= false then r.error = 'clicked, and the screen still asks' return r end
    local m = live_mer(t, true)
    if not m then r.error = 'clicked, and the screen has no caravan of now' return r end
    if is_done(m) then r.error = 'clicked, and it is the caravan already done with' return r end
    r.other = caravan_key(m) ~= best.key or nil           -- (not the line's: its trade is as good)
    for i, c in ipairs(cs) do if c == m then r.picked = r.lines[i].civ or tostring(r.lines[i].entity) end end
    r.picked = r.picked or '?'
    OPENED_FOR, FILLING = caravan_key(m), {}
    local mine = FILLING
    if not dfhack.timeout(FILL_FRAMES, 'frames', function() if FILLING == mine then FILLING = nil end end) then FILLING = nil end
    return r
end
