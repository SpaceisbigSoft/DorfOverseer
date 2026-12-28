-- ai-barony (0.110, 4.1): the barony taken, and its holder chosen, when the liaison offers one.
--
-- Fort B, y255 and y256: BecomeLandHolder was the first of the meeting's four topics
-- (BecomeLandHolder, WorldStatus, ImportAgreement, ExportAgreement), the AI pressed nothing
-- ("left to you"), and "A diplomat could not complete a meeting and has left unhappy": the
-- trade agreements went with it, both years.
--
-- DF's screen (df-structures diplomacy_interfacest, DFHack's focus /ElevateLandHolder):
--   land_holder_pos_id        the posts to fill
--   land_holder_assigned_hfid who is picked for each (-1 nobody)
--   land_holder_avail_hfid    who may be picked (historical figures)
--   land_holder_selected_pos  the post whose names are listed
-- The name is clicked where the screen shows it once; else the pick is written where that click
-- writes it. Then the screen's own button is pressed, by its word. NOT seen in a game yet:
-- every try is kept in meeting-probe.json (ai-diplomacy save_probe) with the screen's text.
--@module = true

TOPICS = {BecomeLandHolder = true, PromoteLandHolder = true}
CONFIRM = {'Done', 'Confirm', 'Okay', 'Accept', 'Elevate'}      -- the button's word, tried in this order
-- the offices a barony shouldn't take: busy ones, and those who go out to fight
KEY_OFFICES = {MANAGER = 60, CHIEF_MEDICAL_DWARF = 60, BROKER = 30, BOOKKEEPER = 20, MESSENGER = 60,
               MILITIA_COMMANDER = 80, MILITIA_CAPTAIN = 80, SHERIFF = 40, CAPTAIN_OF_THE_GUARD = 60, MAYOR = 10}
-- what a holder likes, they ask the fort to make: these it makes from stone or wood at any time
EASY = {TABLE = true, CHAIR = true, DOOR = true, CABINET = true, BOX = true, COFFIN = true, STATUE = true, SLAB = true,
        ARMORSTAND = true, WEAPONRACK = true, BED = true, BIN = true, BUCKET = true, BARREL = true, CAGE = true,
        FIGURINE = true, AMULET = true, RING = true, EARRING = true, BRACELET = true, SCEPTER = true, CROWN = true,
        GOBLET = true, TOY = true, FLOODGATE = true, HATCH_COVER = true, GRATE = true, TRAPPARTS = true, BLOCKS = true,
        CRUTCH = true, SPLINT = true, QUERN = true, MILLSTONE = true, ANIMALTRAP = true, PIPE_SECTION = true}

-- Pure: the best holder of the candidates {{id, hf, child, soldier, miserable, unhappy, cursed,
-- patient, codes = {offices}, likes = {item types liked}, skill = best working skill}}: content,
-- no soldier, no key post, no master craftsman lost to a noble's leisure, and likes what the fort
-- can make. Never a child, one under a curse or a patient while there is anybody else.
function pick(cands)
    local best, best_score
    for _, c in ipairs(cands) do
        local score = 0
        if c.child then score = score - 10000 end
        if c.cursed then score = score - 5000 end
        if c.patient then score = score - 300 end
        if c.miserable then score = score - 400 elseif c.unhappy then score = score - 150 end
        if c.soldier then score = score - 120 end
        for _, k in ipairs(c.codes or {}) do score = score - (KEY_OFFICES[k] or 10) end
        for _, t in ipairs(c.likes or {}) do score = score + (EASY[t] and 5 or -40) end
        score = score - 4 * math.min(20, tonumber(c.skill) or 0)
        if not best or score > best_score or (score == best_score and c.id < best.id) then best, best_score = c, score end
    end
    return best
end

local function likes_of(u)
    local out = {}
    pcall(function()
        for _, p in ipairs(u.status.current_soul.preferences) do
            local ok, name = pcall(function()
                return df.unitpref_type[p.type] == 'LikeItem' and df.item_type[p.item_type] or nil
            end)
            if ok and name then table.insert(out, name) end
        end
    end)
    return out
end

-- One figure as pick() wants it; nil when it isn't one of the fort's people on the map.
function candidate(hfid)
    local ok, c = pcall(function()
        local hf = df.historical_figure.find(hfid)
        local u = hf and df.unit.find(hf.unit_id)
        if not u or dfhack.units.isDead(u) then return nil end
        local o = {id = u.id, hf = hfid, codes = {}, likes = likes_of(u)}
        pcall(function() o.name = dfhack.df2utf(dfhack.units.getReadableName(u)) end)
        pcall(function() o.child = dfhack.units.isChild(u) or dfhack.units.isBaby(u) end)
        pcall(function() o.soldier = u.military.squad_id >= 0 end)
        pcall(function()
            local s = dfhack.units.getStressCategory(u)
            o.miserable, o.unhappy = s <= 1, s <= 2
        end)
        pcall(function() o.patient = u.health and u.health.flags.needs_healthcare or nil end)
        pcall(function() o.cursed = reqscript('ai-threats').were_cursed(u) or nil end)
        pcall(function() if u.mood >= 0 then o.cursed = true end end)
        pcall(function() if reqscript('ai-killers').is_held(u) then o.cursed = true end end)
        pcall(function()
            for _, p in ipairs(dfhack.units.getNoblePositions(u) or {}) do table.insert(o.codes, p.position.code) end
        end)
        pcall(function()
            for _, s in ipairs(u.status.current_soul.skills) do o.skill = math.max(o.skill or 0, s.rating) end
        end)
        return o
    end)
    return ok and c or nil
end

local function read_list(v)
    local out = {}
    pcall(function() for i = 0, #v - 1 do out[i + 1] = v[i] end end)
    return out
end

-- (0.114) What DF asks before the liaison offers the first title, read from the fort's own difficulty settings
-- (df-structures difficultyst land_holder_*_trigger, ten levels each; the wiki's Noble page and the raws of old:
-- 20 dwarves, 100,000 made, 10,000 sold). Pure: the lowest level any of the three lists sets; nil: none read.
function first_level(pop, made, sold)
    for i = 1, math.max(#pop, #made, #sold) do
        local p, m, s = tonumber(pop[i]) or 0, tonumber(made[i]) or 0, tonumber(sold[i]) or 0
        if p > 0 or m > 0 or s > 0 then return {pop = p, wealth = m, exports = s} end
    end
    return nil
end

-- {at = {pop, wealth, exports} or nil, now = {wealth, exports}}: the report's noble_demands.barony
function asked()
    local out = {now = {}}
    pcall(function()
        local d = df.global.plotinfo.main.custom_difficulty
        out.at = first_level(read_list(d.land_holder_pop_trigger), read_list(d.land_holder_prod_trigger),
                             read_list(d.land_holder_trade_trigger))
    end)
    pcall(function() out.now.wealth = tonumber(df.global.plotinfo.tasks.wealth.total) end)
    pcall(function() out.now.exports = tonumber(df.global.plotinfo.tasks.wealth.exported) end)
    return out
end

-- Pure: the posts nobody is picked for yet (0-based places).
function empty_posts(pos_ids, assigned)
    local out = {}
    for i = 1, #pos_ids do
        if (tonumber(assigned[i]) or -1) < 0 then table.insert(out, i - 1) end
    end
    return out
end

local function first_name(hfid)
    local ok, s = pcall(function()
        local hf = df.historical_figure.find(hfid)
        return hf.name.first_name
    end)
    if not ok or type(s) ~= 'string' or #s < 3 then return nil end
    return (s:gsub('^%l', string.upper))
end

-- (0.118, B in the night of 26 Dec: 77 and 91 names, twice) Only a name that is drawn can be clicked, and DF gives the title only
-- to one clicked: written past the screen, "Elevate" did nothing and the diplomat left unhappy. So: the list scrolled to the one
-- chosen (drawn a frame later: the next answer clicks), then the best of those one can see; written only when none is.
SCROLLED, WRITTEN = nil, nil        -- {hf, tick} the list was scrolled for; {place, hf} written past the screen
local function game_tick()
    local ok, t = pcall(function() return df.global.cur_year * 403200 + df.global.cur_year_tick end)
    return ok and t or 0
end

-- Clicks the name; the candidate DF has picked by it (nil: none, or a child or one under a curse).
local function clicked(D, d, i, c, cands)
    local name = first_name(c.hf)
    if not name or not D.click_word(name) then return nil end
    local ok, hf = pcall(function() return d.land_holder_assigned_hfid[i] end)
    for _, x in ipairs(ok and cands or {}) do
        if x.hf == hf and not x.child and not x.cursed then return x end
    end
    -- (0.118u) a child of the same name stayed picked: the next answer found the post filled and confirmed it
    pcall(function() d.land_holder_assigned_hfid[i] = -1 end)
    return nil
end

-- The screen's names and buttons are ai-diplomacy's to click: D = {ui, click_word(word) -> bool,
-- key(), open() -> is the choosing still on}. Fills every empty post and confirms.
-- Returns {ok, holder, unit_id, via = 'name' | 'seen' | 'written', step = 'scrolled' (ask again), pressed, posts, error}.
function choose(D, dry_run)
    local d = D.ui()
    if WRITTEN and not dry_run then              -- (0.118) DF did not take it: chosen anew, not "nobody"
        pcall(function()
            if d.land_holder_assigned_hfid[WRITTEN.place] == WRITTEN.hf then d.land_holder_assigned_hfid[WRITTEN.place] = -1 end
        end)
        WRITTEN = nil
    end
    local posts, assigned = read_list(d.land_holder_pos_id), read_list(d.land_holder_assigned_hfid)
    local avail = read_list(d.land_holder_avail_hfid)
    local out = {answer = 'holder', posts = #posts, available = #avail}
    local cands, taken = {}, {}
    for _, id in ipairs(assigned) do if id >= 0 then taken[id] = true end end
    for _, id in ipairs(avail) do
        local c = not taken[id] and candidate(id) or nil
        if c then table.insert(cands, c) end
    end
    local empty = empty_posts(posts, assigned)
    if #empty > 0 and #cands == 0 then
        out.ok, out.error = false, ('nobody of the %d on the barony screen could be read'):format(#avail)
        return out
    end
    for _, i in ipairs(empty) do
        local c = pick(cands)
        if not c then break end
        if not dry_run then
            pcall(function() d.land_holder_selected_pos = i end)
            local got = clicked(D, d, i, c, cands)
            out.via = got and (got == c and 'name' or 'seen') or nil
            if not got and not (SCROLLED and SCROLLED.hf == c.hf and SCROLLED.tick == game_tick()) then
                local at
                for k, id in ipairs(avail) do if id == c.hf then at = k - 1 end end
                SCROLLED = {hf = c.hf, tick = game_tick()}
                if at and pcall(function() d.scroll_position_land_holder_hf = at end) then
                    out.ok, out.step, out.holder, out.unit_id = true, 'scrolled', tostring(c.name or c.id), c.id
                    return out
                end
            end
            if not got then
                local rest = {}
                for _, x in ipairs(cands) do if x ~= c then table.insert(rest, x) end end
                while not got and #rest > 0 do
                    local x = pick(rest)
                    if x.child or x.cursed then break end
                    for k, y in ipairs(rest) do if y == x then table.remove(rest, k) break end end
                    got = clicked(D, d, i, x, cands)
                end
                out.via = got and 'seen' or 'written'
            end
            if got then c = got
            else
                local okw, err = pcall(function()
                    if #d.land_holder_assigned_hfid > i then d.land_holder_assigned_hfid[i] = c.hf
                    else d.land_holder_assigned_hfid:insert('#', c.hf) end
                end)
                WRITTEN = {place = i, hf = c.hf}
                if not okw then
                    out.ok, out.error = false, 'the pick could not be written: ' .. tostring(err):sub(1, 120)
                    return out
                end
            end
        end
        out.holder, out.unit_id = tostring(c.name or c.id), c.id
        for k, x in ipairs(cands) do if x == c then table.remove(cands, k) break end end
    end
    if dry_run then out.ok = true return out end
    for _, w in ipairs(CONFIRM) do
        if D.click_word(w) then
            out.pressed = w
            if not D.open() then out.ok = true return out end
        end
    end
    D.key()
    out.pressed = out.pressed and (out.pressed .. ', key') or 'key'
    out.ok = not D.open()
    if not out.ok then out.error = 'the holder was picked and the barony screen stayed open (its button is not known)' end
    return out
end
