--@ module = true
-- ai-cell-stock (0.119 n5): drink and meals set down in a killer's cell by hand.
--
-- A hauler can bring them only while the cell stands open, so he was never locked in with a full pile, or not locked at all while it was
-- waited for. Night of 29 Dec 2026, old fort A: of the loads ordered into one cell in two and a half years five came, and the barrels went
-- back to the pile that still had them on its list ("went 10 carried to another pile"). So one barrel of drink and one lot of meals are
-- moved out of the fort's own food piles into the shut cell, as ai-meal-stacks set_down does with forgotten meals: nobody walks in, no
-- door opens. Called by ai-killers cell_stock.

local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
ENOUGH = 10                    -- the smallest barrel or lot that holds so many; none does: the biggest

GAME = GAME or {}              -- (what the tests replace)
function GAME.sources(kind)
    local A = reqscript('ai-defence-audit')
    return (A.FILL.sources(kind, A.home_group()))      -- free, in the fort's own food piles, in reach: {{it, units}}, the biggest first
end
function GAME.tile(sp)         -- a tile of the pile with nothing on it, else its first (an empty barrel may stand there)
    local free = try(function() return reqscript('ai-defence-audit').FILL.free(sp, {})[1] end)
    return free or {x = sp.x1, y = sp.y1, z = sp.z}
end
-- off the list of whatever pile has the barrel for its own: DF has it carried back there as soon as a door stands open
function GAME.unclaim(it, sp)
    for _, o in ipairs(df.global.world.buildings.other.STOCKPILE) do
        if o.id ~= sp.id then
            local st = o.storage
            for i = #st.container_item_id - 1, 0, -1 do
                if st.container_item_id[i] == it.id then
                    for _, k in ipairs({'container_type', 'container_item_id', 'container_x', 'container_y'}) do
                        pcall(function() if #st[k] > i then st[k]:erase(i) end end)
                    end
                end
            end
        end
    end
end
function GAME.move(it, at) return dfhack.items.moveToGround(it, xyz2pos(at.x, at.y, at.z)) == true end
function GAME.told(it) reqscript('ai-store-watch').hand(it, 'set') end

local function pick(rows)
    for i = #rows, 1, -1 do if rows[i].units >= ENOUGH then return rows[i] end end
    return rows[1]
end

-- is there drink that could be set down?
function ready() return #GAME.sources('DRINK') > 0 end

-- wants: {{kind = 'DRINK' or 'FOOD', b = the pile}}. {units by kind}, and why the drink, the meals could not be
function fill(wants)
    local out, why = {}, {}
    for _, w in ipairs(wants) do
        local s = pick(GAME.sources(w.kind))
        if not s then why[w.kind] = 'the fort has no free ' .. (w.kind == 'DRINK' and 'drink' or 'meals')
        else
            local ok, done = pcall(GAME.move, s.it, GAME.tile(w.b))
            if ok and done then
                pcall(GAME.unclaim, s.it, w.b)
                pcall(GAME.told, s.it)
                out[w.kind] = s.units
            else why[w.kind] = 'the game would not move the ' .. (w.kind == 'DRINK' and 'drink' or 'meals') end
        end
    end
    return out, why.DRINK, why.FOOD
end

-- What the pile of a locked cell lacks, set down. K: ai-killers; c: the cell's record (stock_at, stock_error, no_meals, stocked are kept
-- in it). True: it holds drink.
GAP = 600
function give(K, c, t, memo)
    local drink, food = K.larder_stock(c, memo)
    if drink == nil then return false end
    if drink > 0 and food > 0 then c.stock_error, c.no_meals = nil, nil return true end
    -- (only what failed waits: a barrel drunk up an hour after the meals came is filled again at once)
    local failed = drink <= 0 and c.stock_error or drink > 0 and c.no_meals
    if failed and c.stock_at and t >= c.stock_at and t - c.stock_at < GAP or try(function() return reqscript('ai-status').is_halted() end) then return drink > 0 end
    c.stock_at = t
    local sp, wants = K.larder_pile(c), {}
    if drink <= 0 then table.insert(wants, {kind = 'DRINK', b = sp}) end
    if food <= 0 then table.insert(wants, {kind = 'FOOD', b = type(c.meals) == 'table' and K.larder_pile(c.meals) or sp}) end
    local got, why_drink = fill(wants)
    c.stock_error = drink <= 0 and not got.DRINK and (why_drink or 'no drink came') or nil      -- (the meals' failure: no_meals)
    c.no_meals = food <= 0 and not got.FOOD or nil
    if next(got) then c.stocked = (tonumber(c.stocked) or 0) + 1 end
    if memo then memo[sp.id] = nil end
    return drink > 0 or got.DRINK ~= nil
end

-- What it looked like when a door of ours was found unlocked (ai-killers doors_look): who opened it is not known.
function slip(U, c, u, b, t, inside)
    local s = {tick = t, after = c.locked_at and t - c.locked_at or nil, inside = inside or nil, door = b and b.id or nil, by = not b and 'the door is gone' or nil}
    if b then
        pcall(function() local l = U.door_last(b.id); s.by = l and l.locked == false and l.why or 'not the AI' end)
        for _, k in ipairs({'closed', 'used_by_intruder', 'taken_by_invaders'}) do pcall(function() if b.door_flags[k] then s[k] = true end end) end
    end
    pcall(function() s.job = u.job.current_job and tostring(df.job_type[u.job.current_job.job_type]) or 'none' end)
    pcall(function() s.goal = tostring(df.unit_path_goal[u.path.goal]) end)
    pcall(function() s.x, s.y, s.z = u.pos.x, u.pos.y, u.pos.z end)
    pcall(function() s.thirst = u.counters2.thirst_timer end)
    return s
end
