--@module = true
PART_VERSION = '0.110.0'
-- Samples main-stair traffic and exposes the builder's stair actions.

local LOOK_EVERY = 100
local FOLK_MAX = 400
local GROUND_MAX = 6000
local WEEKS_KEPT = 12
local DAY_TICKS = 1200
local WEEK_TICKS = 7 * DAY_TICKS
local BOOK_KEY = 'ai-overseer/stair-use'
local BASE_STEP = {{0, 0}}
local ROW_COUNTS = {'n', 'crowded', 'crawl', 'most'}

S = S or {ground = nil, at = nil, book = nil, timer = nil, gen = 0}

local function B()
    return reqscript('ai-builder')
end

local function tile_key(x, y, z)
    return (x * 4096 + y) * 4096 + z
end

function ground_of(stairs)
    local ground, count = {}, 0
    for _, stair in ipairs(stairs) do
        local steps = stair.steps or BASE_STEP
        for z = stair.z_bottom, stair.z_top do
            for _, step in ipairs(steps) do
                local x, y = stair.x + step[1], stair.y + step[2]
                for dx = -1, 1 do
                    for dy = -1, 1 do
                        local key = tile_key(x + dx, y + dy, z)
                        if not ground[key] then
                            ground[key] = true
                            count = count + 1
                            if count == GROUND_MAX then return ground end
                        end
                    end
                end
            end
        end
    end
    return ground
end

function count_look(ground, folk)
    local levels = {}
    local look = {most = 0, crawl = 0, on = 0}
    for _, unit in ipairs(folk) do
        if ground[tile_key(unit.x, unit.y, unit.z)] then
            local count = (levels[unit.z] or 0) + 1
            levels[unit.z] = count
            look.most = math.max(look.most, count)
            look.on = look.on + 1
            if unit.down then look.crawl = look.crawl + 1 end
        end
    end
    return look
end

local function whole(n)
    return type(n) == 'number' and math.tointeger(n) ~= nil
end

local function rows_of(book)
    if type(book) ~= 'table' or type(book.weeks) ~= 'table' then return {} end
    local seen = {}
    for _, row in ipairs(book.weeks) do
        if type(row) ~= 'table' or not whole(row.week) or seen[row.week] then return {} end
        for _, field in ipairs(ROW_COUNTS) do
            local n = row[field]
            if not whole(n) or n < 0 then return {} end
        end
        seen[row.week] = true
    end
    return book.weeks
end

function book_look(book, week, look)
    local weeks = {}
    local current = {n = 0, crowded = 0, crawl = 0, most = 0}
    for _, row in ipairs(rows_of(book)) do
        if row.week == week then
            current = row
        elseif row.week > week - WEEKS_KEPT and row.week < week then
            weeks[#weeks + 1] = row
        end
    end
    weeks[#weeks + 1] = {
        week = week,
        n = current.n + 1,
        crowded = current.crowded + (look.most >= 2 and 1 or 0),
        crawl = current.crawl + look.crawl,
        most = math.max(current.most, look.most),
    }
    table.sort(weeks, function(a, b) return a.week < b.week end)
    return {weeks = weeks}
end

function summed(book, week, weeks)
    local total = {looks = 0, crowded = 0, crawl = 0, most = 0}
    for _, row in ipairs(rows_of(book)) do
        if row.week > week - weeks and row.week <= week then
            total.looks = total.looks + row.n
            total.crowded = total.crowded + row.crowded
            total.crawl = total.crawl + row.crawl
            total.most = math.max(total.most, row.most)
        end
    end
    if total.looks > 0 then
        total.pct = total.crowded * 100 // total.looks
        total.crawl_1000 = total.crawl * 1000 // total.looks
    end
    return total
end

local function read_book()
    if S.book == nil then
        local ok, book = pcall(function()
            return reqscript('ai-util').site_get(BOOK_KEY, {weeks = {}})
        end)
        -- Keep a failed read from becoming an empty save.
        if not ok then
            S.book = false
        else
            S.book = type(book) == 'table' and book or {weeks = {}}
        end
    end
    return S.book
end

local function refresh(day)
    if S.at == day then return end
    S.at, S.ground = day, nil
    local ok, ground = pcall(function()
        local stair = B().find_main_stair()
        if stair then return ground_of({stair}) end
    end)
    if ok then S.ground = ground end
end

local function look()
    local now = reqscript('ai-util').abs_tick()
    refresh(now // DAY_TICKS)
    if not S.ground or not next(S.ground) then return end
    local book = read_book()
    if not book then return end

    local folk = {}
    local citizens = dfhack.units.getCitizens(true)
    for i = 1, math.min(#citizens, FOLK_MAX) do
        local unit = citizens[i]
        local job = unit.job.current_job
        if unit.counters.unconscious <= 0 and (not job or job.job_type ~= df.job_type.Sleep) then
            local pos = unit.pos
            folk[#folk + 1] = {x = pos.x, y = pos.y, z = pos.z, down = unit.flags1.on_ground}
        end
    end
    S.book = book_look(book, now // WEEK_TICKS, count_look(S.ground, folk))
    S.dirty = true
end

-- Two timeout call sites start and renew the watch. Tick timers wait while paused.
local function beat(gen)
    if gen ~= S.gen then return end
    ;(dfhack.ai_watched or pcall)(function() return look() end, 'stairs')
    if gen == S.gen then
        S.timer = dfhack.timeout(LOOK_EVERY, 'ticks', function() beat(gen) end)
    end
end

local function start()
    if S.timer ~= nil and dfhack.timeout_active(S.timer) then return end
    S.gen = S.gen + 1
    local gen = S.gen
    S.timer = dfhack.timeout(LOOK_EVERY, 'ticks', function() beat(gen) end)
end

local function stop()
    S.gen = S.gen + 1
    local timer = S.timer
    S.timer = nil
    if timer ~= nil then dfhack.timeout_active(timer, nil) end
end

local function save_book(day)
    if not S.dirty or S.saved_on == day then return end
    if not reqscript('ai-util').site_put(BOOK_KEY, S.book) then return end
    S.saved_on = day
    S.dirty = false
end

local function part(out, key, fn)
    local ok, value = pcall(fn)
    if ok then out[key] = value end
end

local function main_status()
    local stair = B().find_main_stair()
    if not stair then return nil end

    local main = {
        x = stair.x,
        y = stair.y,
        top = stair.z_top,
        bottom = stair.z_bottom,
        wide = #(stair.steps or BASE_STEP),
    }
    part(main, 'planned', function()
        local plan = B().stair_plan(stair.x, stair.y)
        return plan and #plan.steps or nil
    end)
    -- a statue or a door beside its steps: that neck first, a wider stair does nothing for it
    part(main, 'blocked', function() return (B().landing_blocks(stair)) end)
    local ok, due, under_way, stopped = pcall(function()
        local sides = B().sides_due()
        if not sides then return end
        return sides.cells and #sides.cells, sides.under_way, sides.stopped and sides.stopped.why or nil
    end)
    if ok then main.due, main.under_way, main.stopped = due, under_way, stopped end
    return main
end

local function use_status(week, span)
    local book = read_book()
    if book then return summed(book, week, span) end
end

local function section()
    pcall(start)
    local out = {}
    local ok, now = pcall(function() return reqscript('ai-util').abs_tick() end)
    if ok then
        local week = now // WEEK_TICKS
        part(out, 'use', function() return use_status(week, 4) end)
        part(out, 'use_12', function() return use_status(week, WEEKS_KEPT) end)
        pcall(save_book, now // DAY_TICKS)
    end
    part(out, 'main', main_status)
    part(out, 'second', function() return B().second_state() end)
    return out
end

local function checked_answer(answer, action)
    if type(answer) == 'table' then return answer end
    return {ok = false, error = action .. ' returned a non-table answer'}
end

local function reason_text(reason)
    if type(reason) ~= 'string' then return nil end
    if #reason <= 80 then return reason end
    if not utf8.len(reason) then return reason:sub(1, 80) end
    local extra = utf8.offset(reason, 81)
    return extra and reason:sub(1, extra - 1) or reason
end

FEATURE = {
    name = 'stairs',
    actions = {
        stair_sides = function(a)
            return checked_answer(B().stair_sides(a.dry_run == true), 'stair_sides')
        end,
        second_stair = function(a)
            local params = {form = a.form, reason = reason_text(a.reason)}
            return checked_answer(B().second_stair(params, a.dry_run == true), 'second_stair')
        end,
    },
    dry_ok = {'stair_sides', 'second_stair'},
    sections = {stairs = section},
    ensure = start,
    on_load = function()
        S.ground, S.at, S.book = nil, nil, nil
        S.dirty, S.saved_on = nil, nil
        start()
    end,
    on_unload = stop,
}
