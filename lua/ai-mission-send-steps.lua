-- ai-mission-send-steps: the World screen's words read and pressed (labels,
-- tick boxes, the left panel's rows) and the steps of each goal's mission
-- (STEP_DEFS, RECIPES, RECORDED, steps_for).
--
-- (r9) A part of ai-mission-send, not a script of its own: ai-mission-send.lua
-- loads it into its own environment, so every name here is
-- reqscript('ai-mission-send').name and the names defined there are in reach.

if not PART_LOCALS then qerror('ai-mission-send-steps is a part of ai-mission-send; run ai-mission-send') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-mission-send-steps'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local id_of, click, press, newm_name = PART_LOCALS.id_of, PART_LOCALS.click, PART_LOCALS.press, PART_LOCALS.newm_name   -- (r9) the hub's and earlier parts' locals

-- ---------------------------------------------------------------------------
-- (0.105.47) the screen's words: a button is pressed where its label is read
-- off the screen (dfhack.screen.readTile, as lua/ai-screen-buttons.lua), a
-- tick box from the recorded spot beside "Done assigning", checked by its
-- row's words. Nothing is pressed where the words aren't read.

-- the recorded geometry (14 Nov, a 150 x 66 grid, both runs alike): the top
-- row's tick box (clicks at x83-86 y2-3) 24 tiles right of the centre of
-- "Done assigning" (clicks at x60-64 y39-40) and 37 rows above it; the rows
-- 3 apart (36 px rows of 12 px tiles, raid-details.png); the left panel
-- about 27 tiles each side of the button's centre
TICK_DX = 24
ROW1_DY = 37
ROW_STEP = 3
PANEL_HALF = 27
TEXT_WHY = 'the screen\'s text can\'t be read (dfhack.screen.readTile gave no letters: a TrueType font?), ' ..
           'so the AI can\'t find the button by its word and never clicks blind'

-- The screen's text, rows 0..dimy-1 (a string each), or nil when a tile
-- can't be read or nothing but blanks is read.
function screen_rows()
    local gps = df.global.gps
    local rows, any = {}, false
    local okd, w, h = pcall(function() return gps.dimx, gps.dimy end)
    if not okd or type(w) ~= 'number' or type(h) ~= 'number' then return nil end
    for y = 0, h - 1 do
        local chars = {}
        for x = 0, w - 1 do
            local ok, t = pcall(function() return dfhack.screen.readTile(x, y) end)
            local ch = ok and type(t) ~= 'nil' and tonumber(t.ch) or nil
            if ch == nil then return nil end
            if ch > 32 and ch < 127 then any = true end
            chars[#chars + 1] = (ch >= 32 and ch < 127) and string.char(ch) or ' '
        end
        rows[y] = table.concat(chars)
    end
    return any and rows or nil
end

-- (0.105.74) What the screen held when a word wasn't found (live 22 Nov: A's
-- raid "none of Attack is on New mission", E's Make contact "none of
-- Diplomacy"; reading words off New mission never seen working): the rows
-- with any letter (trimmed, at most SCREEN_DUMP_ROWS), and how its tiles read
-- (letters, texture tiles with no letter, top_of_text), for mission-send.json.
SCREEN_DUMP_ROWS = 70
function screen_dump(rows)
    local out = {rows = {}, letters = 0, glyphless = 0, top_of_text = 0, blank = 0}
    pcall(function() out.w, out.h = df.global.gps.dimx, df.global.gps.dimy end)
    for y = 0, SCREEN_DUMP_ROWS * 2 do
        local r = type(rows) == 'table' and rows[y] or nil
        if type(r) == 'string' and r:find('%a') and #out.rows < SCREEN_DUMP_ROWS then
            table.insert(out.rows, ('%02d|'):format(y) .. (r:gsub('%s+$', '')))
        end
    end
    pcall(function()
        local gps = df.global.gps
        for y = 0, gps.dimy - 1 do
            for x = 0, gps.dimx - 1 do
                local ok, t = pcall(function() return dfhack.screen.readTile(x, y) end)
                if ok and t then
                    local ch = tonumber(t.ch) or 0
                    if ch > 32 and ch < 127 then out.letters = out.letters + 1
                    elseif (tonumber(t.tile) or 0) > 0 then out.glyphless = out.glyphless + 1
                    else out.blank = out.blank + 1 end
                    local okt, top = pcall(function() return t.top_of_text end)
                    if okt and top then out.top_of_text = out.top_of_text + 1 end
                end
            end
        end
    end)
    return out
end

-- Pure: `word` found as in find_words, the case ignored (rows and word
-- lowered: the matches' places are the same)
function find_words_ci(rows, word, area)
    if type(rows) ~= 'table' or type(word) ~= 'string' then return {} end
    local low = {}
    for k, r in pairs(rows) do low[k] = type(r) == 'string' and r:lower() or r end
    return find_words(low, word:lower(), area)
end

-- Pure: where `word` stands as a label in the rows (a whole word: no letter
-- or digit touching it), inside `area` {x0, x1, y0, y1} when given. Each
-- {x, x_end, y, cx, after}, top to bottom, left to right.
function find_words(rows, word, area)
    local out = {}
    if type(rows) ~= 'table' or type(word) ~= 'string' or word == '' then return out end
    area = area or {}
    local y0 = area.y0 or 0
    local y1 = area.y1
    if not y1 then
        y1 = -1
        for k in pairs(rows) do if type(k) == 'number' and k > y1 then y1 = k end end
    end
    for y = y0, y1 do
        local row = rows[y]
        if type(row) == 'string' then
            local from = 1
            while true do
                local a, b = row:find(word, from, true)
                if not a then break end
                local before = a > 1 and row:sub(a - 1, a - 1) or ' '
                local after = row:sub(b + 1, b + 1)
                local x0, x1 = a - 1, b - 1
                if not before:match('%w') and not after:match('%w')
                        and (area.x0 == nil or x0 >= area.x0) and (area.x1 == nil or x1 <= area.x1) then
                    table.insert(out, {x = x0, x_end = x1, y = y, cx = x0 + (x1 - x0) // 2, after = row:sub(b + 1, b + 4)})
                end
                from = b + 1
            end
        end
    end
    return out
end

-- Pure: the label to press among the matches: the bottom-most (a panel's
-- title, which can carry the same words, "Make contact at ...", "Raid
-- ...", stands above its rows), never one followed by `not_followed`.
function pick_word(matches, not_followed)
    local best
    for _, m in ipairs(matches) do
        if not (not_followed and m.after:sub(1, #not_followed) == not_followed) then best = m end
    end
    return best
end

-- Press the label `word`: true and the match, or false, reason, why.
function press_word(word, opts)
    opts = opts or {}
    local rows = opts.rows or screen_rows()
    if not rows then return false, 'unreadable', TEXT_WHY end
    local m = pick_word(find_words(rows, word, opts.area), opts.not_followed)
    if not m then return false, 'not_found', '"' .. word .. '" is not on the screen' end
    local ok, err = pcall(click, m.cx, m.y)
    if not ok then return false, 'click_failed', 'the click failed: ' .. tostring(err):sub(1, 160) end
    return true, m
end

-- Pure: "Done assigning" on Mission details (the panel's anchor), or nil.
function done_anchor(rows)
    return pick_word(find_words(rows, 'Done assigning'))
end

-- Pure: the text of a row's three lines in the left panel, left of its tick box
function row_text(rows, done, y)
    local x0 = math.max(0, done.cx - PANEL_HALF)
    local x1 = done.cx + TICK_DX - 2
    local parts = {}
    for yy = y - 1, y + 1 do
        local r = rows[yy]
        if type(r) == 'string' then table.insert(parts, r:sub(x0 + 1, x1 + 1)) end
    end
    return table.concat(parts, ' | ')
end

-- Pure: the tick box of the left panel's row `index` (0 = top), as recorded
-- beside "Done assigning", when its row reads one of `want` (plain words,
-- case ignored). Returns x, y or nil and why.
function tick_spot(rows, done, index, want)
    if not done then return nil, '"Done assigning" is not on the screen' end
    local x, y = done.cx + TICK_DX, done.y - ROW1_DY + ROW_STEP * index
    if y < 0 or y > done.y - 3 then
        return nil, 'row ' .. (index + 1) .. ' is beyond what the panel shows (a longer list than the screen holds)'
    end
    local text = row_text(rows, done, y)
    local low = text:lower()
    for _, w in ipairs(want or {}) do
        if type(w) == 'string' and w ~= '' and low:find(w:lower(), 1, true) then return x, y end
    end
    return nil, 'row ' .. (index + 1) .. ' reads "' .. text:gsub('%s+', ' '):sub(1, 60) .. '", not ' ..
                table.concat(want or {}, ' / ')
end

-- the messenger's first name as DF writes it (the row shows "Led Glidedgorges")
local function first_name(hf)
    local ok, n = pcall(function() return hf.name.first_name end)
    if not ok or type(n) ~= 'string' or n == '' then return nil end
    return n:sub(1, 1):upper() .. n:sub(2)
end

-- the index of a vector's item whose `field` (or id) is `want`
local function index_of(vec, want, field)
    local found
    pcall(function()
        for i = 0, #vec - 1 do
            local v = vec[i]
            local okf, x = pcall(function() return field and v[field] or id_of(v) end)
            if okf and x == want then found = i; return end
        end
    end)
    return found
end

local function contains(list, x)
    for _, v in ipairs(list or {}) do if v == x then return true end end
    return false
end

-- ---------------------------------------------------------------------------
-- (0.106 missions) Ticking a person or a squad without "Done assigning".
-- All 29 runs of 5 Dec that reached Mission details stopped looking for those
-- words BEFORE anyone was ticked, and the recording only ever saw them
-- pressed after a tick. So now: the row is found by its own text (the
-- messenger's name; the squad's name, or its "No specific orders" line), a
-- spot in that row is clicked, and the game's own data says whether it took
-- (assigned_epp_epp_id / assigned_squads hold the id). Spots, in order: beside
-- "Done assigning" where it shows (as recorded), the column that worked last
-- time, what stands out from the row's background, then the row swept left to
-- right. Never past the right panel (its rows are Raze, Conquer...), never near
-- "Remove"; a click that changes the goal's choice, or the screen, stops the run.
-- ROW_TICKS false (the brain's missions_rows, action mission_opts): as before.
if ROW_TICKS == nil then ROW_TICKS = true end
TICK_WAIT_FRAMES = 6        -- frames a click has to show in the data
TICK_CLICKS = 18            -- clicks at one row, at most
TICK_STEP_FRAMES = 260      -- the whole step, at most
SWEEP_WIDTH = 54            -- tiles right of the row's text looked at (recorded: the box 24 right of a panel 54 wide)
TICK_X = TICK_X or nil      -- the column that took the last tick (this DF session)

-- Pure: text as screen_rows gives it: letters outside plain ASCII are blanks there
function fold(t)
    if type(t) ~= 'string' then return nil end
    t = t:gsub('[^\32-\126]', ' '):gsub('%s+$', ''):gsub('^%s+', '')
    return #t:gsub('[^%a]', '') >= 3 and t or nil
end

-- Pure: where the right panel begins (its rows' own words), or nil when none is read
RIGHT_WORDS = {'Make contact', 'Make peace', 'Raid', 'Pillage', 'Raze', 'Demand', 'Conquer', 'Explore',
               'Rescue', 'Recover', 'Free captives', 'Release other prisoners'}      -- (0.110) the side orders: every squads' mission has them (24 Dec)
function right_edge(rows, from)
    local x
    for _, w in ipairs(RIGHT_WORDS) do
        for _, m in ipairs(find_words(rows, w)) do
            if m.x > from + 10 and (x == nil or m.x < x) then x = m.x end
        end
    end
    return x
end

-- Pure: a list's row by its own text: the first of `names` read as whole
-- words, the leftmost and topmost match. {x, x_end, y, name} or nil.
function name_row(rows, names)
    for _, w in ipairs(names or {}) do
        local best
        for _, m in ipairs(find_words_ci(rows, w)) do
            -- a panel's title can carry a name too: the list is on the left
            if not best or m.x < best.x - 20 or (math.abs(m.x - best.x) <= 20 and m.y < best.y) then best = m end
        end
        if best then best.name = w; return best end
    end
end

-- Pure: the squad list's row `idx`: by the squad's name, else by its place
-- among the "No specific orders" lines, ROW_STEP apart (which squad that was
-- is checked in the data after the tick). nil and why when its line says
-- something else.
IDLE_WORDS = 'No specific orders'
function squad_row(rows, names, idx)
    local idle = find_words(rows, IDLE_WORDS)
    local m = name_row(rows, names)
    if m then
        for _, i in ipairs(idle) do
            if math.abs(i.y - m.y) < ROW_STEP and i.x < m.x_end + 40 then m.x_end = math.max(m.x_end, i.x_end); return m end
        end
        if #idle == 0 then return m end                    -- other words in this version: the data decides
        return nil, 'its row doesn\'t read "' .. IDLE_WORDS .. '"'
    end
    if #idle == 0 then return nil, 'neither its name nor "' .. IDLE_WORDS .. '" is on the screen' end
    local y = (idle[1].y - 1) % ROW_STEP + 1 + ROW_STEP * idx   -- the first row at the screen's top (recorded: y1-3)
    for _, i in ipairs(idle) do
        if i.y == y then return {x = i.x, x_end = i.x_end, y = y, name = IDLE_WORDS, by_place = true} end
    end
    return nil, 'row ' .. (idx + 1) .. ' doesn\'t read "' .. IDLE_WORDS .. '"'
end

-- The spots {x, y} to try in a row, best first (see above): on the line where
-- the box was recorded (y2 for the top row), then on the text's own line.
local function tick_spots(rows, m, idx, done)
    local out, had = {}, {}
    if not right_edge(rows, m.x_end) then return out end    -- where the mission's own buttons begin isn't known: no click
    local y0 = 2 + ROW_STEP * idx
    if math.abs(y0 - m.y) > 1 then y0 = m.y end
    local edge = right_edge(rows, m.x_end)
    local last = math.min(m.x + SWEEP_WIDTH, edge - 6, #(rows[m.y] or '') - 1)
    local bad = {}
    for _, w in ipairs({'Remove', 'Done assigning'}) do
        for _, r in ipairs(find_words_ci(rows, w)) do
            if math.abs(r.y - m.y) <= 2 then
                for x = r.x - 5, r.x_end + 5 do bad[x] = true end
            end
        end
    end
    local function add(x)
        if x and x > m.x_end and x <= last and not bad[x] and not had[x] and #out < TICK_CLICKS then
            had[x] = true
            table.insert(out, {x, y0})
        end
    end
    if done then add(done.cx + TICK_DX) end
    add(TICK_X)
    -- the tiles that differ from the row's most common one: a box is 2-6 wide
    local sig, count, common = {}, {}, nil
    for x = m.x_end + 2, last do
        local ok, t = pcall(function() return dfhack.screen.readTile(x, m.y) end)
        local k = ok and t and (tostring(tonumber(t.tile) or 0) .. '/' .. tostring(tonumber(t.ch) or 0)) or '?'
        sig[x] = k
        count[k] = (count[k] or 0) + 1
        if common == nil or count[k] > count[common] then common = k end
    end
    local x = m.x_end + 2
    while x <= last do
        local e = x
        while e <= last and sig[e] ~= common do e = e + 1 end
        if e - x >= 2 and e - x <= 6 then add(x + (e - x) // 2) end
        x = math.max(e, x) + 1
    end
    -- the sweep: the box is 4 wide (recorded clicks x83-86), so every third column
    for xx = m.x_end + 3, last, 3 do add(xx) end
    if y0 ~= m.y then
        for i = 1, #out do table.insert(out, {out[i][1], m.y}) end
    end
    return out
end

-- A run's ticks. `jobs`: each {id, idx (its place in the screen's list), what,
-- want (its row's words, beside "Done assigning"), find(rows), place(id)};
-- held(st): the ids the controller holds. tick_start finds every row before
-- anything is pressed; tick_poll (the step's check) clicks on, one spot at a time.
local function tick_click(run)
    local T = run.tick
    local job = T.jobs[T.at]
    local p = job.spots[job.try]
    T.waited, T.settle = 0, nil
    T.intent, T.topics = T.st.intent, table.concat(T.st.topics or {}, ',')
    T.before = T.held(T.st) or {}
    T.clicks = T.clicks + 1
    local ok, err = pcall(click, p[1], p[2])
    if not ok then return false, 'the click failed: ' .. tostring(err):sub(1, 160) end
    return true
end

local function tick_start(run, st, jobs, held)
    local rows = screen_rows()
    if not rows then return false, 'unreadable', TEXT_WHY end
    local done = done_anchor(rows)
    for _, j in ipairs(jobs) do
        local m, why, x, y
        if done or not ROW_TICKS then                       -- as recorded, where the words show
            x, y = tick_spot(rows, done, j.idx, j.want)
            if x then m = {x = done.cx - PANEL_HALF, x_end = x - 1, y = y, name = 'Done assigning'} else why = y end
        end
        if not m and ROW_TICKS then m, why = j.find(rows) end
        if not m then return false, 'not_found', j.what .. ': ' .. tostring(why or 'its row is not on the screen') end
        j.y, j.by, j.x_end = m.y, m.name, m.x_end
        j.spots = ROW_TICKS and tick_spots(rows, m, j.idx, done) or {}
        if x and not (j.spots[1] and j.spots[1][1] == x) then table.insert(j.spots, 1, {x, y}) end
        if #j.spots == 0 then return false, 'not_found', j.what .. ': no safe spot right of its name (the right panel\'s words unread, or no room)' end
        j.try = 1
    end
    run.tick = {jobs = jobs, at = 1, st = st, held = held, clicks = 0, held0 = held(st) or {}}     -- (0.118) stop() takes off what came since
    run.ticked, run.ticked_ids = {}, {}
    local ok, err = tick_click(run)
    if not ok then return false, 'click_failed', err end
    return true
end

local function same(a, b)
    if #a ~= #b then return false end
    for i = 1, #a do if a[i] ~= b[i] then return false end end
    return true
end

-- After a click: 'ok' when every job's id is held, 'wait', or 'bad', why, reason.
local function tick_poll(st, run)
    local T = run.tick
    if not T then return 'ok' end                           -- on the mission already
    T.st = st
    local job = T.jobs[T.at]
    local p = job.spots[job.try] or job.last
    local now = T.held(st)
    if now == nil then return 'bad', 'the controller\'s list can\'t be read to check the tick' end
    if st.intent ~= T.intent or table.concat(st.topics or {}, ',') ~= T.topics then
        return 'bad', 'the click at x' .. p[1] .. ' y' .. p[2] .. ' changed the mission\'s choice, not the tick', 'stray_click'
    end
    if contains(now, job.id) then
        table.insert(run.ticked, p)
        table.insert(run.ticked_ids, job.id)
        TICK_X = p[1]
        run.tick_by = run.tick_by or {}
        table.insert(run.tick_by, {id = job.id, x = p[1], y = p[2], by = job.by, tries = job.try, moved = job.moved})
        T.at = T.at + 1
        local nxt = T.jobs[T.at]
        if not nxt then return 'ok' end
        -- the same column, at the same height in its row, for the next one
        local y = p[2] + ROW_STEP * (nxt.idx - job.idx)
        if math.abs(y - nxt.y) < ROW_STEP and p[1] > nxt.x_end then table.insert(nxt.spots, 1, {p[1], y}) end
        local ok, err = tick_click(run)
        if not ok then return 'bad', err, 'click_failed' end
        return 'wait', 'ticking ' .. nxt.what
    end
    T.waited = T.waited + POLL_FRAMES
    if not same(now, T.before) then
        if T.settle and T.waited < TICK_WAIT_FRAMES then return 'wait', 'another\'s tick being taken off' end
        -- another row's box: its tick taken off again; whose row it was says where ours is
        local other
        for _, id in ipairs(now) do if not contains(T.before, id) then other = id end end
        local place = other and job.place(other)
        local ours = place and p[2] + ROW_STEP * (job.idx - place) or -1     -- the same column of boxes, our row
        if ours < 0 or place == job.idx or job.moved then
            if other then table.insert(run.ticked, p); table.insert(run.ticked_ids, other) end   -- (stop takes it off)
            return 'bad', 'the box in the row of ' .. job.what .. ' ticks another (' .. tostring(other) .. ')', 'wrong_row'
        end
        pcall(click, p[1], p[2])
        job.moved, job.last, job.try = true, p, 0
        job.spots = {{p[1], ours}}
        T.waited, T.settle = 0, true
        return 'wait', 'the box in the row of ' .. job.what .. ' was another\'s: moved'
    end
    if T.waited < TICK_WAIT_FRAMES then return 'wait', job.what .. ' is not on the controller yet' end
    job.try = job.try + 1
    if not job.spots[job.try] then
        return 'bad', job.what .. ' is not on the controller after ' .. T.clicks .. ' click(s) in its row (y' .. job.y .. ')'
    end
    local ok, err = tick_click(run)
    if not ok then return 'bad', err, 'click_failed' end
    return 'wait', job.what .. ' is not on the controller after ' .. (T.clicks - 1) .. ' click(s)'
end

-- the names a figure's or a squad's row may show, longest first, as the screen's text gives them
local function shown_names(name, more)
    local out = {}
    local function add(t) t = fold(t); if t and not contains(out, t) then table.insert(out, t) end end
    for _, english in ipairs({true, false}) do
        pcall(function() add(tostring(dfhack.translation.translateName(name, english))) end)
    end
    for _, t in ipairs(more or {}) do add(t) end
    return out
end

-- a list's scroll position (rows above the screen's top), 0 when it can't be read
local function scrolled(scr, field)
    local ok, v = pcall(function() return scr[field] end)
    return ok and type(v) == 'number' and v > 0 and math.tointeger(v) or 0
end

-- ---------------------------------------------------------------------------
-- the steps. Each: `expect` (the screen it starts from; else the run stops),
-- `act` (what the player did), `check` (after acting: 'ok' when the next
-- recorded screen shows and its fields are right, 'wait' while it may still
-- come, else 'bad' with why). A step not yet recorded has no act: the run
-- stops there, every field it saw written down.

SITE_HOVER_FRAMES, SITE_RECLICK_FRAMES = 4, 20   -- (r12) the hover before the site's click; a second click
-- (R29, live 25 Nov: B-F's Make contact stopped 4-6 times a session "still on
-- world/NORMAL after the click", the second click taking it only now and
-- then) up to SITE_CLICKS clicks, SITE_RECLICK_FRAMES apart, each with the
-- site written again in the same frame as the click (DF recomputes its hover
-- from the real mouse between frames); the site step waits SITE_WAIT_FRAMES
SITE_CLICKS = 4
SITE_WAIT_FRAMES = 80
-- (R29) a step that reads the screen's words is tried again while the words
-- aren't there yet: DF draws a new panel a few frames after its mode changes
-- (live 25 Nov: New mission's rows still held the fort's view, or DF's "The
-- World" help window, when the goal's word was looked for in the same frame)
READ_WAIT_FRAMES = 40
READ_RETRY = {not_found = true, unreadable = true}

-- (R29, live 25 Nov) DF's help window "The World" (main_interface.help,
-- context POPUP_WORLD) opens over the World screen the first time a fort
-- opens it, right over New mission's buttons (A's, C's and F's screens:
-- "The World ... Don't show again ... Okay"). As DFHack's own hide-tutorials
-- does: marked seen and hidden in the save (plotinfo.tutorial_seen /
-- tutorial_hide) before the World screen opens, and closed (help.open false)
-- if it shows anyway. Returns what was done: 'hidden', 'already', or nil.
local function insert_sorted(vec, v)
    local n = #vec
    for i = 0, n - 1 do
        if vec[i] == v then return false end
    end
    local ok = pcall(function() require('utils').insert_sorted(vec, v) end)
    if not ok then vec:insert('#', v) end
    return true
end

function world_popup_hide()
    local done
    pcall(function()
        local W = df.help_context_type.POPUP_WORLD
        if type(W) ~= 'number' then return end
        local p = df.global.plotinfo
        local a = insert_sorted(p.tutorial_seen, W)
        local b = insert_sorted(p.tutorial_hide, W)
        done = (a or b) and 'hidden' or 'already'
    end)
    return done
end

-- the help window over the World screen closed (a POPUP_ one only): true when it was open
function world_popup_close()
    local closed = false
    pcall(function()
        local help = df.global.game.main_interface.help
        if not help.open then return end
        local name = df.help_context_type[help.context]
        if type(name) == 'string' and name:find('^POPUP_') then
            help.open = false
            closed = name
        end
    end)
    return closed
end

-- (R29) the run's site written on the World screen: centred, focused, the
-- hovered world tile; done again in the very frame of each click
local function write_site(run)
    local scr = world_screen()
    if not scr then return false, 'the World screen closed' end
    local s = df.world_site.find(run.site_id)
    pcall(function() scr.region_cent_x, scr.region_cent_y = s.pos.x, s.pos.y end)
    pcall(function() scr.focus_ax, scr.focus_ay = s.pos.x, s.pos.y end)
    local okw, err = pcall(function()
        if type(scr.focus_site) == 'number' then scr.focus_site = run.site_id
        else scr.focus_site = s end
    end)
    if not okw then return false, tostring(err) end
    return true
end

-- (r12 v6) the site's click: the mouse on (x, y) for SITE_HOVER_FRAMES, then
-- the click, only while this run is still on its site step with the World
-- screen on top (never on a window the player opened meanwhile, never after
-- the run stopped); the mouse put back (both readings) whatever happened.
-- False when the frame timer can't be set (the caller clicks at once).
function hover_click(run, x, y)
    local gps = df.global.gps
    local ox, oy = gps.mouse_x, gps.mouse_y
    local opx, opy
    pcall(function() opx, opy = gps.precise_mouse_x, gps.precise_mouse_y end)
    local ok = pcall(function()
        gps.mouse_x, gps.mouse_y = x, y
        pcall(function()
            gps.precise_mouse_x = x * gps.tile_pixel_x + gps.tile_pixel_x // 2
            gps.precise_mouse_y = y * gps.tile_pixel_y + gps.tile_pixel_y // 2
        end)
        dfhack.timeout(SITE_HOVER_FRAMES, 'frames', function()
            local okt, top = pcall(world_on_top)
            -- (R29) and only while the map still shows world/NORMAL: a click
            -- an earlier one already turned into New mission is never repeated
            local okm, mode = pcall(function() return read_state(run).mode end)
            if RUN == run and not run.stopping and run.step_name == 'site' and okt and top
                    and okm and mode == 'NORMAL' then
                run.clicked_waited = run.waited or 0       -- the AI's own click (tick: not the player's)
                pcall(write_site, run)                     -- (R29) in the click's own frame
                run.site_clicks = (run.site_clicks or 0) + 1
                pcall(click, x, y)
            end
            gps.mouse_x, gps.mouse_y = ox, oy
            if opx ~= nil then pcall(function() gps.precise_mouse_x, gps.precise_mouse_y = opx, opy end) end
        end)
    end)
    if not ok then gps.mouse_x, gps.mouse_y = ox, oy end
    return ok
end

STEP_DEFS = {
    open = {name = 'open',
     expect = function(st) return not st.world, 'the World screen is open already' end,
     act = function(run)
         WORLD_VIA_KEY = false
         run.popup = world_popup_hide()                    -- (R29) DF's "The World" help window
         local ok, a, b = press('World')
         run.world_via_key = WORLD_VIA_KEY or nil          -- (r12) opened by DF's key, not a click
         return ok, a, b
     end,
     check = function(st)
         if not st.world then return 'wait', 'the World screen did not open' end
         if st.mode == 'NORMAL' then return 'ok' end
         return 'bad', 'the World screen opened in ' .. tostring(st.mode) .. ', not NORMAL (world/NORMAL was recorded)'
     end},
    -- the site: hovering one set focus_site (recorded); here it is written and
    -- the map clicked in its middle, the click the player made on the site
    site = {name = 'site', wait = SITE_WAIT_FRAMES,
     expect = function(st) return st.world and st.mode == 'NORMAL', 'not on world/NORMAL' end,
     act = function(run)
         local scr = world_screen()
         if not scr then return false, 'gone', 'the World screen closed' end
         -- (0.105.47) the map centred on the site first (region_cent_x/y in
         -- world tiles, as recorded: the tile under the screen's middle is the
         -- centre), so the hover under the click agrees with focus_site
         -- (R29: write_site, also the hovered tile focus_ax/ay)
         local okw, err = write_site(run)
         if not okw then return false, 'unwritable', 'focus_site could not be set: ' .. tostring(err):sub(1, 120) end
         -- (r12, live 22 Nov: the click at once left the World screen on
         -- NORMAL) the mouse put on the map's middle first and left there a
         -- few frames, so DF draws the hover under it (its click takes the
         -- hovered site), then the click (hover_click); once more later in check
         local gps = df.global.gps
         local mx, my = gps.dimx // 2, gps.dimy // 2
         if not hover_click(run, mx, my) then
             local ok, e = pcall(click, mx, my)
             if not ok then return false, 'click_failed', 'the click failed: ' .. tostring(e):sub(1, 160) end
         end
         run.site_xy = {mx, my}
         return true
     end,
     check = function(st, run)
         if not st.world then return 'bad', 'the World screen closed' end
         if st.mode == 'NORMAL' then
             -- (R29) up to SITE_CLICKS clicks in all, SITE_RECLICK_FRAMES apart
             local n = run.reclicks or 0
             if run.site_xy and n + 1 < SITE_CLICKS and (run.waited or 0) >= SITE_RECLICK_FRAMES * (n + 1) then
                 run.reclicks = n + 1
                 run.reclicked = true
                 pcall(write_site, run)
                 hover_click(run, run.site_xy[1], run.site_xy[2])     -- (r12 v6) hovered too
             end
             return 'wait', 'still on world/NORMAL after ' .. tostring(run.site_clicks or 1) .. ' click(s)' ..
                            ' (focus_site ' .. tostring(st.focus_site) .. ')'
         end
         if st.mode ~= 'NEW_MISSION' then
             return 'bad', 'the click led to world/' .. tostring(st.mode) .. ', not NEW_MISSION (recorded)'
         end
         if st.focus_site ~= run.site_id then
             return 'bad', 'New mission is for site ' .. tostring(st.focus_site) .. ', not ' .. tostring(run.site_id)
         end
         if st.goal_ok ~= 'OKAY' then
             -- (0.105.47) recorded: an island's Attack, Request workers and
             -- Diplomacy all INACCESSIBLE; the planner drops such a site
             if st.goal_ok == 'INACCESSIBLE' then
                 return 'bad', run.button .. ' is INACCESSIBLE there: DF says its people can\'t get there', 'inaccessible'
             end
             return 'bad', run.button .. ' is ' .. tostring(st.goal_ok) .. ' there, not OKAY', 'unavailable'
         end
         return 'ok'
     end},
    -- the goal's button on New mission -> Mission details with a new army
    -- controller (recorded for Diplomacy; the other goals' buttons go the same way)
    goal = {name = 'goal', read_retry = true,
     expect = function(st, run)
         return st.mode == 'NEW_MISSION' and st.goal_ok == 'OKAY' and st.focus_site == run.site_id,
                'not on world/NEW_MISSION with ' .. run.button .. ' OKAY for the site'
     end,
     -- (0.105.47) the button by its word (Diplomacy, Attack: recorded);
     -- with text that can't be read, Diplomacy's calibrated place only
     act = function(run)
         local G = GOALS[run.goal] or {}
         if not G.words then return press(run.button) end
         local rows = screen_rows()
         if not rows then
             if run.goal == 'make_contact' then return press(run.button) end   -- (needs_button when never shown)
             return false, 'unreadable', TEXT_WHY
         end
         for _, w in ipairs(G.words) do
             local ok, m, why = press_word(w, {rows = rows})
             if ok then run.pressed = w; run.goal_unread = nil; return true end   -- (R29) an earlier read's miss forgotten
             if m ~= 'not_found' then return false, m, why end
         end
         -- (0.105.74) the word in capitals (DIPLOMACY, ATTACK; never a lowercase
         -- word in a sentence, verifier), the screen kept either way
         for _, w in ipairs(G.words) do
             local m
             for _, c in ipairs(find_words_ci(rows, w)) do
                 if rows[c.y]:sub(c.x + 1, c.x_end + 1) == w:upper() then m = c end
             end
             if m then
                 local okc, err = pcall(click, m.cx, m.y)
                 if not okc then return false, 'click_failed', 'the click failed: ' .. tostring(err):sub(1, 160) end
                 run.pressed = w .. ' (case ignored)'
                 run.screen = screen_dump(rows)
                 run.goal_ci = true
                 run.goal_unread = nil
                 return true
             end
         end
         run.screen = screen_dump(rows)
         run.goal_unread = true
         return false, 'not_found', 'none of ' .. table.concat(G.words, ' / ') .. ' is on New mission'
     end,
     check = function(st, run)
         if not st.world then return 'bad', 'the World screen closed' end
         if st.mode == 'NEW_MISSION' then return 'wait', 'still on world/NEW_MISSION after ' .. (run.pressed or run.button) end
         if st.mode ~= 'MISSION_DETAILS' then
             return 'bad', run.button .. ' led to world/' .. tostring(st.mode) .. ', not MISSION_DETAILS (recorded)'
         end
         -- (0.105.39 review) the new controller is the run's goal, not another's
         if not st.ac_id then
             return 'bad', 'no new army controller on MISSION_DETAILS (selected_ac ' .. tostring(st.selected_ac) ..
                           (st.ac_by == 'ambiguous' and ', its readings disagree' or '') .. ')'
         end
         if st.ac_goal ~= run.df_goal then
             local why = 'the new army controller\'s goal is ' .. tostring(st.ac_goal_name or st.ac_goal) ..
                         ', not ' .. tostring(run.df_goal_name)
             -- Make contact's step was recorded live: a mismatch is written
             -- down for the record, not taken as a failure
             if run.goal ~= 'make_contact' then return 'bad', why end
             run.goal_mismatch = why
         end
         -- (0.105.47) recorded: the new controller is at the site (59, 73)
         if st.ac_site ~= nil and st.ac_site ~= run.site_id then
             return 'bad', 'the new army controller is for site ' .. tostring(st.ac_site) .. ', not ' .. run.site_id
         end
         run.selected_ac = st.selected_ac
         run.ac_id = st.ac_id
         return 'ok'
     end},
}

-- (0.105.47) the Mission details steps, recorded 14 Nov. Each act that
-- presses nothing (a choice DF made already, as recorded) says so in
-- run.left; every check is on the run's own controller.
local function on_details(st, run, goal_name)
    if not st.world then return false, 'the World screen closed' end
    if st.mode ~= 'MISSION_DETAILS' then return false, 'not on world/MISSION_DETAILS (' .. tostring(st.mode) .. ')' end
    if not st.ac_id or st.ac_id ~= run.ac_id then
        return false, 'Mission details doesn\'t show the run\'s army controller (' .. tostring(st.ac_id) .. ')'
    end
    if goal_name and st.ac_goal_name and st.ac_goal_name ~= goal_name then
        return false, 'the controller\'s goal is ' .. tostring(st.ac_goal_name) .. ', not ' .. goal_name
    end
    return true
end

local function left(run, what)
    run.left = run.left or {}
    table.insert(run.left, what)
end

local function still_details(st, run)
    local ok, why = on_details(st, run)
    if ok then return 'ok' end
    return 'bad', why
end

-- (0.113) DF's own no to Make contact: its topic (OpenTrade, as the runs that were sent read) is not OKAY, or the line
-- under its row gives the reason ("Too hostile"). B y257, Skinneddoor: four runs pressed a grey row and stopped on
-- "no topic chosen", each tried again. nil: DF says nothing against it.
function contact_refused(scr, rows)
    local okt, may = pcall(function() return newm_name(scr.diplomacy_topic[df.meeting_topic.OpenTrade]) end)
    may = okt and may or nil
    if may == 'OKAY' then return nil end
    local m = rows and pick_word(find_words(rows, 'Make contact'), ' at')
    local under = m and type(rows[m.y + 1]) == 'string' and rows[m.y + 1]:sub(m.x + 1, m.x + 60):match('^%s*(%a[%a ]-)%s*$')
    return under or type(may) == 'string' and may:match('^%u[%u_]+$') or nil
end

-- Make contact: chosen by DF for Diplomacy (green on both recordings, the
-- player never chose it): left as it is. Only a topic list read empty gets
-- the "Make contact" row pressed (by its word, never the title "Make
-- contact at ..."); a list that can't be read is left too (as recorded).
STEP_DEFS.make_contact = {name = 'make_contact', read_retry = true,
    expect = function(st, run) return on_details(st, run, 'DIPLOMACY') end,
    act = function(run)
        local st = read_state(run)
        run.topics = st.topics
        if st.topics == nil then return false, 'unreadable_data', 'the topics can\'t be read' end
        -- (0.118) only the topic every sent run read (OpenTrade); another one: the row pressed, as when there is none
        if #st.topics == 1 and st.topics[1] == 'OpenTrade' then left(run, 'make_contact: DF chose OpenTrade'); return true end
        local no = contact_refused(world_screen(), screen_rows())
        if no then return false, 'unavailable', 'DF offers no contact there: ' .. no end
        local ok, r, why = press_word('Make contact', {not_followed = ' at'})
        if not ok then return false, r, why end
        run.topic_pressed = true
        return true
    end,
    check = function(st, run)
        local ok, why = on_details(st, run)
        if not ok then return 'bad', why end
        if run.topic_pressed then
            run.topics = st.topics
            if #(st.topics or {}) == 1 and st.topics[1] == 'OpenTrade' then return 'ok' end
            return 'wait', 'the topics read ' .. table.concat(st.topics or {'nothing'}, ', ') .. ' after pressing Make contact'
        end
        return 'ok'
    end}

-- (0.106 missions, never seen live: only with ENVOY_GOALS on) 53.13's other
-- errands of the messenger: the topic DF calls OKAY for the site
-- (diplomacy_topic), its row pressed by its word in the right panel, and read
-- back on the controller. A topic that declares war is never kept.
STEP_DEFS.topic = {name = 'topic', read_retry = true,
    expect = function(st, run) return on_details(st, run, 'DIPLOMACY') end,
    act = function(run)
        local G = GOALS[run.goal] or {}
        local scr, st = world_screen(), read_state(run)
        run.topics = st.topics
        if st.topics == nil then return false, 'unreadable_data', 'the topics can\'t be read' end
        if #st.topics == 1 and st.topics[1] == G.topic then left(run, 'topic: ' .. G.topic .. ' already'); return true end
        local okt, may = pcall(function() return newm_name(scr.diplomacy_topic[df.meeting_topic[G.topic]]) end)
        if not okt or may ~= 'OKAY' then
            return false, 'unavailable', G.topic .. ' is ' .. tostring(okt and may or 'unread') .. ' for this site, not OKAY'
        end
        local rows = screen_rows()
        if not rows then return false, 'unreadable', TEXT_WHY end
        local x0 = right_edge(rows, #(rows[0] or '') // 4)
        for _, w in ipairs(x0 and G.topic_words or {}) do
            local ok, m = press_word(w, {rows = rows, area = {x0 = x0}, not_followed = ' at'})
            if ok then run.topic_pressed = w; return true end
            if m ~= 'not_found' then return false, m, 'the click failed' end
        end
        return false, 'not_found', 'none of ' .. table.concat(G.topic_words, ' / ') .. ' is on Mission details'
    end,
    check = function(st, run)
        local ok, why = on_details(st, run)
        if not ok then return 'bad', why end
        run.topics = st.topics
        if st.topics == nil then return 'bad', 'the topics can\'t be read' end
        if contains(st.topics, 'DeclareWar') or contains(st.topics, 'DemandSurrender') then return 'bad', 'the press chose ' .. table.concat(st.topics, ', ') end
        if contains(st.topics, (GOALS[run.goal] or {}).topic) then return 'ok' end
        return 'wait', 'the topics read ' .. table.concat(st.topics, ', ') .. ' after pressing ' .. tostring(run.topic_pressed)
    end}

-- The messenger: ticked in the left panel (recorded: the top row, "Led
-- Glidedgorges ... On this mission", the box at x83-86 y2-3). Its row is the
-- messenger's place in the screen's messenger_epp list; the box is pressed
-- only where that row reads the messenger's first name. DF listing none
-- ("No messengers available", recorded before one was appointed): stopped,
-- the planner appoints one. Checked on the controller's messengers
-- (assigned_epp_epp_id; DF's own field, not seen in the recording).
STEP_DEFS.messenger = {name = 'messenger', read_retry = true, wait = TICK_STEP_FRAMES,
    expect = function(st, run) return on_details(st, run, 'DIPLOMACY') end,
    act = function(run)
        local st = read_state(run)
        if st.ac_epp and #st.ac_epp > 0 then left(run, 'messenger: on the mission already'); return true end
        local scr = world_screen()
        if not scr then return false, 'gone', 'the World screen closed' end
        local okn, n = pcall(function() return #scr.messenger_epp end)
        if okn and n == 0 then
            return false, 'no_messenger', 'Mission details lists no messenger ("No messengers available"): the fort needs one appointed'
        end
        local idx = run.messenger_hf and index_of(scr.messenger_epp, run.messenger_hf, 'histfig')
        if not idx then return false, 'no_messenger', 'the fort\'s messenger isn\'t on Mission details\' list' end
        pcall(function() run.messenger_flag_before = scr.messenger_flag[idx].LOCKED_IN end)
        -- (0.106 missions) the row by the messenger's own name, the tick by the data
        local a = scr.messenger_epp[idx]
        run.messenger_epp = id_of(a)
        if run.messenger_epp == nil or st.ac_epp == nil then
            return false, 'unreadable_data', 'the messenger\'s id or the controller\'s messengers can\'t be read'
        end
        local hf = df.historical_figure.find(run.messenger_hf)
        local names = shown_names(hf and hf.name, {run.messenger_name})
        local place = idx - scrolled(scr, 'scroll_position_messenger')
        if place < 0 then return false, 'not_found', 'the messenger is above what the list shows' end
        return tick_start(run, st, {{id = run.messenger_epp, idx = place, what = 'the messenger (' .. tostring(run.messenger_name) .. ')',
            want = {run.messenger_name},
            find = function(rows)
                local m = name_row(rows, names)
                if m then return m end
                return nil, 'none of ' .. table.concat(names, ' / ') .. ' is on the screen'
            end,
            place = function(id)
                local i = index_of(scr.messenger_epp, id)
                return i and i - scrolled(scr, 'scroll_position_messenger')
            end}}, function(x) return x.ac_epp end)
    end,
    check = function(st, run)
        local ok, why = on_details(st, run)
        if not ok then return 'bad', why end
        return tick_poll(st, run)
    end}

-- (0.105.47) Does a squad hold a raid order for the site? true / false, or
-- nil when its orders can't be read
function squad_raid_order(squad_id, site_id)
    local ok, r = pcall(function()
        local sq = df.squad.find(squad_id)
        if not sq then return nil end
        local found = false
        for i = 0, #sq.orders - 1 do
            local o = sq.orders[i]
            local raid = false
            pcall(function() raid = df.squad_order_raid_sitest:is_instance(o) end)
            if not raid then pcall(function() raid = df.squad_order_type[o:getType()] == 'RAID_SITE' end) end
            if raid then
                local oks, sid = pcall(function() return o.site_id end)
                if not oks or sid == site_id then found = true end
            end
        end
        return found
    end)
    if ok then return r end
    return nil
end

-- The intent: Raid is DF's default for Attack (green, recorded, left as
-- it is). Another goal's intent is pressed only where its row is read in
-- the right panel ("Pillage", "Demand one-time tribute", "Conquer and
-- occupy", "Explore": never seen pressed) and must show on the
-- controller after; an intent that can't be read then stops the run.
STEP_DEFS.intent = {name = 'intent', read_retry = true,
    expect = function(st, run) return on_details(st, run, 'SITE_INVASION') end,
    act = function(run)
        local G = GOALS[run.goal] or {}
        local st = read_state(run)
        run.intent_before = st.intent
        if st.intent ~= nil and st.intent == G.intent then left(run, 'intent: ' .. st.intent .. ' already'); return true end
        if G.default_intent and (st.intent == nil or st.intent == 'NONE') then left(run, 'intent: DF\'s default (' .. tostring(G.intent_word) .. ', recorded)'); return true end
        if not G.intent_word then return false, 'not_recorded', 'no word for the intent ' .. tostring(G.intent) end
        local rows = screen_rows()
        if not rows then return false, 'unreadable', TEXT_WHY end
        local done = done_anchor(rows)
        -- (0.106 missions) before anyone is ticked "Done assigning" may not show: the right panel by its own rows
        local x0 = done and done.cx + PANEL_HALF or ROW_TICKS and right_edge(rows, #(rows[0] or '') // 4) or nil
        if not x0 then return false, 'not_found', '"Done assigning" is not on the screen' end
        local ok, r, why = press_word(G.intent_word, {rows = rows, area = {x0 = x0}})
        -- (0.110) the panel drawn (its side orders read) and still no such row: DF doesn't offer it at this site
        -- (Findkiss, "No civilized population": Explore alone, 66 raids asked there in the night of 24 Dec)
        if ERRANDS and r == 'not_found' and (run.read_waited or 0) >= READ_WAIT_FRAMES and G.intent ~= 'EXPLORE'
                and #find_words(rows, 'Free captives', {x0 = x0}) > 0 then
            run.offers = st.intent == 'EXPLORE' and 'EXPLORE' or nil       -- (Findkiss: DF's own choice there)
            -- (0.113) the squads are chosen and the screen is open: they explore it, as DF has it chosen already
            if run.offers and run.or_explore and G.default_intent then
                run.instead, run.goal, run.intent, run.attacks = run.goal, 'explore', 'EXPLORE', nil
                left(run, 'intent: EXPLORE, DF offers no ' .. run.instead .. ' here')
                return true
            end
            return false, 'not_offered', why
        end
        if not ok then return false, r, why end
        run.intent_pressed = true
        return true
    end,
    check = function(st, run)
        local ok, why = on_details(st, run)
        if not ok then return 'bad', why end
        if not run.intent_pressed then return 'ok' end
        local G = GOALS[run.goal] or {}
        if st.intent == nil then return 'bad', 'the controller\'s intent can\'t be read to check ' .. tostring(G.intent_word), 'not_recorded' end
        if st.intent == G.intent then return 'ok' end
        return 'wait', 'the intent is ' .. tostring(st.intent) .. ', not ' .. tostring(G.intent) .. ' after pressing ' .. G.intent_word
    end}

-- The squads: each of the run's squads ticked in the left panel (recorded:
-- the controller's squads 0 -> 1 as the top row's box was ticked). A
-- squad's row is its place in the screen's squad list; every box is found
-- and its row read ("No specific orders") before any is pressed.
STEP_DEFS.squads = {name = 'squads', read_retry = true, wait = TICK_STEP_FRAMES,
    expect = function(st, run) return on_details(st, run, (GOALS[run.goal] or {}).df) end,
    act = function(run)
        local st = read_state(run)
        local scr = world_screen()
        if not scr then return false, 'gone', 'the World screen closed' end
        if st.ac_squads == nil then return false, 'unreadable_data', 'the controller\'s squads can\'t be read' end
        local top = scrolled(scr, 'scroll_position_squad')
        local jobs = {}
        for _, sid in ipairs(run.squad_ids or {}) do
            if not contains(st.ac_squads, sid) then
                local idx = index_of(scr.squad, sid)
                if not idx then return false, 'not_found', 'squad ' .. sid .. ' isn\'t on Mission details\' list' end
                idx = idx - top
                if idx < 0 then return false, 'not_found', 'squad ' .. sid .. ' is above what the list shows' end
                -- (0.106 missions) the row by the squad's own name, the tick by the data
                local alias, sq
                pcall(function() sq = df.squad.find(sid); alias = sq.alias end)
                local names = shown_names(sq and sq.name, {})
                if fold(alias) then table.insert(names, 1, fold(alias)) end
                table.insert(jobs, {id = sid, idx = idx, what = 'squad ' .. sid, want = {IDLE_WORDS},
                    find = function(rows) return squad_row(rows, names, idx) end,
                    place = function(id)
                        local i = index_of(scr.squad, id)
                        return i and i - top
                    end})
            end
        end
        if #jobs == 0 then left(run, 'squads: on the mission already'); return true end
        return tick_start(run, st, jobs, function(x) return x.ac_squads end)
    end,
    check = function(st, run)
        local ok, why = on_details(st, run)
        if not ok then return 'bad', why end
        return tick_poll(st, run)
    end}

-- The side orders (free captives, loot...): left as DF set them (recorded).
STEP_DEFS.details = {name = 'details',
    expect = function(st, run) return on_details(st, run) end,
    act = function(run) left(run, 'details: the side orders as DF set them (recorded)'); return true end,
    check = still_details}

-- Done assigning -> MISSIONS_LIST (recorded), the run's controller still
-- there with its goal, site, squads / messenger. The intent read wrong
-- after it is written down (not undone). (0.105.47, 17:17: the player
-- checked both Mission details screens: only "Done assigning" and "Remove",
-- no other confirmation: Done assigning is the confirm.)
STEP_DEFS.confirm = {name = 'confirm', read_retry = true,
    expect = function(st, run) return on_details(st, run) end,
    act = function(run)
        -- (0.118) never sent on other orders than were asked for (NONE: DF's default, recorded as Raid)
        local G, now = GOALS[run.goal] or {}, read_state(run).intent
        if G.intent and now == nil and not (G.default_intent and run.intent_before == nil) then
            return false, 'unreadable_data', 'the mission\'s intent can\'t be read before Done assigning'
        end
        if G.intent and now ~= nil and now ~= G.intent and not (now == 'NONE' and G.default_intent) then
            return false, 'wrong_intent', 'the mission\'s intent reads ' .. now .. ', not ' .. G.intent
        end
        local ok, r, why = press_word('Done assigning')
        if ok or r ~= 'not_found' then return ok, r, why end
        local m = pick_word(find_words_ci(screen_rows(), 'Done assigning'))     -- (0.106 missions) the words in capitals
        if not m then return ok, r, why end
        local okc, err = pcall(click, m.cx, m.y)
        if not okc then return false, 'click_failed', 'the click failed: ' .. tostring(err):sub(1, 160) end
        return true
    end,
    check = function(st, run)
        if not st.world then return 'bad', 'the World screen closed' end
        if st.mode == 'MISSION_DETAILS' then return 'wait', 'still on Mission details after Done assigning' end
        -- (0.117) a mission alone on DF's list leads back to the map (seventh game: 22 of 22, "stopped" each time,
        -- and the messenger went); the mission itself is judged below, the same on both screens
        if st.mode ~= 'MISSIONS_LIST' and st.mode ~= 'NORMAL' then
            return 'bad', 'Done assigning led to world/' .. tostring(st.mode) .. ', not MISSIONS_LIST (recorded)'
        end
        if st.ac_id ~= run.ac_id then return 'bad', 'the mission\'s army controller is gone after Done assigning' end
        if st.ac_goal ~= run.df_goal then return 'bad', 'the controller\'s goal changed to ' .. tostring(st.ac_goal_name) end
        if st.ac_site ~= nil and st.ac_site ~= run.site_id then return 'bad', 'the controller\'s site changed to ' .. tostring(st.ac_site) end
        local G = GOALS[run.goal] or {}
        if G.squads then
            if st.ac_squads == nil then return 'bad', 'the controller\'s squads can\'t be read' end
            for _, sid in ipairs(run.squad_ids or {}) do
                if not contains(st.ac_squads, sid) then return 'bad', 'squad ' .. sid .. ' is no longer on the mission' end
            end
        end
        -- (0.105.47, live 17:07) after Done assigning the raiding squad's
        -- order on DF's Squads screen read "Raid Crackeddreamed": each squad
        -- must hold a raid order for the site (squad.orders, a
        -- squad_order_raid_sitest / RAID_SITE with its site_id) before the
        -- run counts the mission set up; orders that can't be read are
        -- written down (run.order_unverified), not taken for an answer
        if G.squads and G.df == 'SITE_INVASION' then
            for _, sid in ipairs(run.squad_ids or {}) do
                local has = squad_raid_order(sid, run.site_id)
                if has == false and ERRANDS and G.intent == 'EXPLORE' then has = nil end     -- (0.110) an exploration's order was never seen
                if has == false then return 'wait', 'squad ' .. sid .. ' has no raid order for site ' .. run.site_id end
                if has == nil then run.order_unverified = true end
            end
        end
        if G.envoy and st.ac_epp ~= nil and #st.ac_epp == 0 then
            return 'bad', 'the mission has no messenger after Done assigning'
        end
        if G.intent and st.intent ~= nil and st.intent ~= G.intent then
            run.intent_mismatch = 'the mission\'s intent reads ' .. st.intent .. ', not ' .. G.intent
        end
        run.squads_sent = st.ac_squads and #st.ac_squads or nil
        return 'ok'
    end}

-- every step each goal's mission takes, in order
local INVASION = {'open', 'site', 'goal', 'intent', 'squads', 'details', 'confirm'}
RECIPES = {
    make_contact     = {'open', 'site', 'goal', 'make_contact', 'messenger', 'confirm'},
    rescue           = {'open', 'site', 'goal', 'target', 'squads', 'details', 'confirm'},
    recover_artifact = {'open', 'site', 'goal', 'target', 'squads', 'details', 'confirm'},
    open_trade       = {'open', 'site', 'goal', 'topic', 'messenger', 'confirm'},
    improve_trade    = {'open', 'site', 'goal', 'topic', 'messenger', 'confirm'},
    request_peace    = {'open', 'site', 'goal', 'topic', 'messenger', 'confirm'},
    explore = INVASION, raid = INVASION, pillage = INVASION, tribute = INVASION, conquer = INVASION,
}
-- the steps recorded (seen, with an act in STEP_DEFS), per goal. (0.105.39
-- review) Only Diplomacy's goal button was ever seen pressed: the other
-- goals' runs stop before their goal button (a button nobody saw pressed is
-- never pressed)
RECORDED = {}
for g in pairs(GOALS) do RECORDED[g] = {'open', 'site'} end
RECORDED.make_contact = {'open', 'site', 'goal'}
-- (0.105.47) recorded 14 Nov end to end: Make contact, and the Raid (Attack,
-- the intent left at Raid, a squad ticked, Done assigning). Pillage, tribute,
-- conquer and explore share every screen but their intent's row, which is
-- pressed only where its word is read (and checked on the controller).
-- Rescue and recover_artifact stay at the site: their goal button and
-- target lists were never seen.
RECORDED.make_contact = {'open', 'site', 'goal', 'make_contact', 'messenger', 'confirm'}
for _, g in ipairs({'raid', 'pillage', 'tribute', 'conquer', 'explore'}) do
    RECORDED[g] = {'open', 'site', 'goal', 'intent', 'squads', 'details', 'confirm'}
end

-- (0.106 missions) the messenger's other errands: their topic's row was never seen pressed (ENVOY_GOALS)
for _, g in ipairs({'open_trade', 'improve_trade', 'request_peace'}) do RECORDED[g] = RECIPES[g] end

-- a goal's steps: the recorded ones from STEP_DEFS, the rest bare (no act)
function steps_for(goal)
    local rec = {}
    for _, n in ipairs(RECORDED[goal] or {}) do rec[n] = true end
    local out = {}
    for _, n in ipairs(RECIPES[goal] or {}) do
        local d = STEP_DEFS[n]
        if rec[n] and d and d.act then table.insert(out, d) else table.insert(out, {name = n}) end
    end
    return out
end

-- the last recorded step of a goal (the step before the run stops)
function last_recorded(goal)
    local last
    for _, st in ipairs(steps_for(goal)) do
        if not st.act then break end
        last = st.name
    end
    return last
end

STEPS = steps_for('make_contact')      -- (0.105.24) the Make contact steps, as before

function step_names(goal)
    local out = {}
    for _, s in ipairs(goal and steps_for(goal) or STEPS) do table.insert(out, s.name) end
    return out
end

-- (r9) this part's locals the next part uses
PART_LOCALS.first_name, PART_LOCALS.contains, PART_LOCALS.shown_names, PART_LOCALS.index_of = first_name, contains, shown_names, index_of
