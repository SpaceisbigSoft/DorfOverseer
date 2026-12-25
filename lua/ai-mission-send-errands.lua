-- ai-mission-send-errands (0.110): a citizen rescued and an artifact recovered, from DF's own
-- lists of them.
--
-- Neither has a button on New mission: they begin on the World screen's right side (read off
-- the screen 24 Dec: "Missing citizens" and "Artifacts", under "Civilizations"), each a list
-- (view modes CITIZENS and ARTIFACTS; the screen's own vectors `hf` and `artifact`, their
-- scroll positions beside them: df-structures 53.17-r1) whose row makes the mission. What a
-- row's button looks like nobody has recorded, so nothing is taken on trust:
--   list   the words pressed; the view mode must read the list's
--   pick   the row found by its own name (the list scrolled to it first); a spot in that row
--          is clicked, one at a time, never past the right side's own buttons; it is right only
--          when Mission details shows a new controller whose goal is ours and whose data names
--          this very figure or artifact (goal_rescue_hf.hfid, goal_recover_artifact.artifact_id)
--   then the squads, the side orders and "Done assigning" as for a raid.
-- Anything else stops the run, and DF's Remove takes the empty mission away, as before.
-- ERRANDS false (the brain's missions_errands_on, action mission_opts): both stop at the site, as before.
--
-- A part of ai-mission-send, not a script of its own (see ai-mission-send.lua).

if not PART_LOCALS then qerror('ai-mission-send-errands is a part of ai-mission-send; run ai-mission-send') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-mission-send-errands'] = '0.110.0'

local click, shown_names, index_of = PART_LOCALS.click, PART_LOCALS.shown_names, PART_LOCALS.index_of   -- (r9) the hub's and earlier parts' locals

if ERRANDS == nil then ERRANDS = false end
LISTS = {
    rescue = {words = {'Missing citizens'}, mode = 'CITIZENS', vec = 'hf', scroll = 'scroll_position_citizens',
              id = 'hf_id', what = 'the missing citizen', data = 'goal_rescue_hf', field = 'hfid'},
    recover_artifact = {words = {'Artifacts'}, mode = 'ARTIFACTS', vec = 'artifact', scroll = 'scroll_position_artifacts',
              id = 'artifact_id', what = 'the artifact', data = 'goal_recover_artifact', field = 'artifact_id'},
}
-- the right side's own words, where a row's clicks end
SIDE_WORDS = {'Center on fort', 'Missions', 'News and rumors', 'Civilizations', 'Missing citizens', 'Artifacts', 'Reports'}
PICK_WAIT, PICK_CLICKS = 8, 24          -- frames a click has to show; clicks at a row, at most

-- Pure: the first column of the right side's buttons, or nil when none is read
function side_edge(rows)
    local x
    for _, w in ipairs(SIDE_WORDS) do
        local m = pick_word(find_words(rows, w))
        if m and (x == nil or m.x < x) then x = m.x end
    end
    return x
end

STEP_DEFS.list = {name = 'list', read_retry = true,
    expect = function(st) return st.world and st.mode == 'NORMAL', 'not on world/NORMAL' end,
    act = function(run)
        local L = LISTS[run.goal]
        if not L or not run[L.id] then return false, 'no_target', 'the mission names nobody to go for' end
        return press_word(L.words[1])
    end,
    check = function(st, run)
        local L = LISTS[run.goal]
        if not st.world then return 'bad', 'the World screen closed' end
        if st.mode == L.mode then return 'ok' end
        if st.mode == 'NORMAL' then return 'wait', 'still on world/NORMAL after "' .. L.words[1] .. '"' end
        return 'bad', '"' .. L.words[1] .. '" led to world/' .. tostring(st.mode) .. ', not ' .. L.mode
    end}

-- the spots of a row, best first: what stands out right of the name (a button), the name itself, then a sweep
local function pick_spots(rows, m)
    local out, had = {}, {}
    local edge = side_edge(rows)
    if not edge then return out end                 -- where the right side begins isn't known: no click
    local last = edge - 5
    local function add(x) if x >= 0 and x <= last and not had[x] and #out < PICK_CLICKS then had[x] = true; out[#out + 1] = {x, m.y} end end
    local sig, count, common = {}, {}, nil
    for x = m.x_end + 2, last do
        local ok, t = pcall(function() return dfhack.screen.readTile(x, m.y) end)
        local k = ok and t and (tostring(tonumber(t.tile) or 0) .. '/' .. tostring(tonumber(t.ch) or 0)) or '?'
        sig[x], count[k] = k, (count[k] or 0) + 1
        if common == nil or count[k] > count[common] then common = k end
    end
    local x = m.x_end + 2
    while x <= last do
        local e = x
        while e <= last and sig[e] ~= common do e = e + 1 end
        if e - x >= 2 and e - x <= 6 then add(x + (e - x) // 2) end
        x = math.max(e, x) + 1
    end
    add(m.cx)
    for xx = m.x_end + 3, last, 4 do add(xx) end
    return out
end

local function pick_click(run)
    local P = run.pick
    P.waited = 0
    local ok, err = pcall(click, P.spots[P.try][1], P.spots[P.try][2])
    if not ok then return false, 'the click failed: ' .. tostring(err):sub(1, 160) end
    return true
end

-- the figure or artifact the controller's own data names (its union read only while the goal is ours)
local function target_of(run, L)
    local ok, v = pcall(function()
        local c = df.army_controller.find(run.ac_id)
        if c.goal ~= run.df_goal then return nil end
        return c.data[L.data][L.field]
    end)
    return ok and v or nil
end

STEP_DEFS.pick = {name = 'pick', read_retry = true, wait = PICK_WAIT * (PICK_CLICKS + 2),
    expect = function(st, run) return st.world and st.mode == LISTS[run.goal].mode, 'not on DF\'s list of them' end,
    act = function(run)
        local L, scr = LISTS[run.goal], world_screen()
        if not scr then return false, 'gone', 'the World screen closed' end
        local idx = index_of(scr[L.vec], run[L.id])
        if not idx then return false, 'not_listed', L.what .. ' isn\'t on DF\'s list' end
        local rec = scr[L.vec][idx]
        local names = shown_names(rec.name, {})
        local rows = screen_rows()
        if not rows then return false, 'unreadable', TEXT_WHY end
        local m = name_row(rows, names)
        if not m then
            -- the list scrolled to its row; a few rows less each look, where DF shows less than a page at its end
            local back = run.read_tries or 0
            pcall(function() scr[L.scroll] = math.max(0, idx - back) end)
            return false, 'not_found', L.what .. ': none of ' .. table.concat(names, ' / ') .. ' is on the screen'
        end
        local spots = pick_spots(rows, m)
        if #spots == 0 then return false, 'not_found', L.what .. ': no safe spot in its row' end
        run.pick = {spots = spots, try = 1, y = m.y}
        local ok, err = pick_click(run)
        if not ok then return false, 'click_failed', err end
        return true
    end,
    check = function(st, run)
        local L, P = LISTS[run.goal], run.pick
        if not st.world then return 'bad', 'the World screen closed' end
        if st.mode == 'MISSION_DETAILS' then
            if not st.ac_id or run.ac_before.ids[st.ac_id] then return 'wait', 'no new army controller on Mission details' end
            if st.ac_goal ~= run.df_goal then return 'bad', 'the new mission\'s goal is ' .. tostring(st.ac_goal_name) end
            run.ac_id, run.selected_ac = st.ac_id, st.selected_ac
            local got = target_of(run, L)
            if got ~= run[L.id] then return 'bad', 'the mission is for ' .. tostring(got) .. ', not ' .. tostring(run[L.id]), 'wrong_row' end
            -- DF sends them elsewhere than the brain judged (its peace, its dangers): the brain looks again
            if type(st.ac_site) == 'number' and st.ac_site >= 0 and st.ac_site ~= run.site_id then
                return 'bad', L.what .. ' is at site ' .. st.ac_site .. ' by DF, not ' .. tostring(run.site_id), 'other_site'
            end
            run.picked = P.spots[P.try]
            return 'ok'
        end
        if st.mode ~= L.mode then return 'bad', 'the click led to world/' .. tostring(st.mode) .. ', not Mission details' end
        P.waited = P.waited + POLL_FRAMES
        if P.waited < PICK_WAIT then return 'wait', 'no mission yet' end
        P.try = P.try + 1
        if not P.spots[P.try] then return 'bad', L.what .. ': no mission after ' .. #P.spots .. ' click(s) in its row (y' .. P.y .. ')' end
        local ok, err = pick_click(run)
        if not ok then return 'bad', err, 'click_failed' end
        return 'wait', L.what .. ': no mission yet'
    end}

local OLD = {rescue = RECIPES.rescue, recover_artifact = RECIPES.recover_artifact}
local OLD_REC = {rescue = RECORDED.rescue, recover_artifact = RECORDED.recover_artifact}
function errands_set(on)
    ERRANDS = on == true
    for g, L in pairs(LISTS) do
        RECIPES[g] = ERRANDS and {'open', 'list', 'pick', 'squads', 'details', 'confirm'} or OLD[g]
        RECORDED[g] = ERRANDS and RECIPES[g] or OLD_REC[g]
        GOALS[g].words = ERRANDS and L.words or nil
    end
end
errands_set(ERRANDS)
