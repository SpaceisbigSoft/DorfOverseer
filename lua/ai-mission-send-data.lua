-- ai-mission-send-data: the messenger put on his mission in DF's own data, and
-- what each screen of a run held kept in full (mission-send.json `shots`).
--
-- (0.107) Mission details is DF's drawing of two lists: the screen's
-- messenger_epp / messenger_ent (who can go) and the controller's
-- assigned_epp_epp_id / assigned_epp_entity_id (who goes; df-structures
-- 53.17-r1, df.army_controller.xml). The controller itself is made by DF (the
-- Diplomacy press: 29 of 29 runs of 5 Dec got that far); what failed in all of
-- them is finding a box on the screen. So the messenger's pair of ids is
-- written there, as a tick does, and read back over DATA_SETTLE frames with
-- DF's screen running. A list that can't be read, one that isn't as DF makes
-- it, or a pair DF takes off again: the row's box is clicked as before
-- (ai-mission-send-steps). The mission stands without "Done assigning" too
-- (5 Dec: every controller outlived the screen's Esc), so where those words
-- never show, the screen is just left and the controller checked once more.
-- Squads are still ticked on the screen: their tick also makes a raid order
-- with a way off the map, which only DF can work out.
--
-- A part of ai-mission-send, not a script of its own (see ai-mission-send.lua).

if not PART_LOCALS then qerror('ai-mission-send-data is a part of ai-mission-send; run ai-mission-send') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-mission-send-data'] = '0.107.0'

local id_of, contains = PART_LOCALS.id_of, PART_LOCALS.contains   -- (r9) the hub's and earlier parts' locals

if DATA_TICK == nil then DATA_TICK = true end   -- the brain's missions_data (action mission_opts)
DATA_SETTLE = 10            -- frames the pair must stay in the data before it counts
SHOTS_MAX = 8               -- screens kept of one run
SHOT_ROWS = 45              -- rows kept of each (a stopped run's last screen is kept whole, `screen`)

-- ---------------------------------------------------------------------------
-- what the screen held, step by step

local function id_list(v, get)
    local out
    pcall(function()
        local n = #v
        out = {}
        for i = 0, math.min(n, 20) - 1 do
            local ok, x = pcall(get or function(y) return y end, v[i])
            if not ok or x == nil then x = '?' end
            out[#out + 1] = x
        end
    end)
    return out
end

local function run_controller(run)
    local ok, c = pcall(function() return run.ac_id and df.army_controller.find(run.ac_id) end)
    return ok and c or nil
end

-- The values a messenger's (or squads') step stands on: the screen's lists and
-- the controller's, as they are now. A list that can't be read is left out.
function mission_values(run)
    local out = {}
    local scr = world_screen()
    if scr then
        pcall(function() out.view_mode = scr.view_mode end)
        pcall(function() out.selected_ac = scr.selected_ac end)
        pcall(function() out.candidate = scr.focus_site_messenger_candidate end)
        pcall(function() out.scroll = scr.scroll_position_messenger end)
        out.messenger_epp = id_list(scr.messenger_epp, function(a) return id_of(a) end)
        out.messenger_hf = id_list(scr.messenger_epp, function(a) return a.histfig end)
        out.messenger_ent = id_list(scr.messenger_ent, function(e) return id_of(e) end)
        out.locked = id_list(scr.messenger_flag, function(f) return f.LOCKED_IN and true or false end)
        out.squads = id_list(scr.squad, function(s) return id_of(s) end)
    end
    local c = run_controller(run)
    if c then
        out.ac = {id = run.ac_id}
        for k, f in pairs({goal = 'goal', site = 'site_id', entity = 'entity_id', master = 'master_hf',
                           year = 'year', tick = 'year_tick'}) do
            pcall(function() local v = c[f]; if type(v) == 'number' then out.ac[k] = v end end)
        end
        out.ac.epp = id_list(c.assigned_epp_epp_id)
        out.ac.ent = id_list(c.assigned_epp_entity_id)
        out.ac.squads = id_list(c.assigned_squads)
        pcall(function() out.ac.flag = c.flag.whole end)
        pcall(function()
            local d = c.data.goal_diplomacy
            if GOALS[run.goal].envoy and d then
                out.ac.topic, out.ac.topic_id1, out.ac.topic_id2 = id_list(d.topic), id_list(d.topic_id1), id_list(d.topic_id2)
            end
        end)
    end
    return out
end

-- One screen kept: {step, frame, rows, held}; the same step's again takes the
-- first one's place (DF draws a panel some frames after its mode changes).
-- Never an error.
function shot(run, name)
    pcall(function()
        run.shots = run.shots or {}
        local at = #run.shots + 1
        for i, s in ipairs(run.shots) do if s.step == name then at = i end end
        if at > SHOTS_MAX then return end
        local rows, src = {}, screen_rows()
        for y = 0, 200 do
            local r = src and src[y]
            if type(r) == 'string' and r:find('%a') and #rows < SHOT_ROWS then
                rows[#rows + 1] = ('%02d|'):format(y) .. (r:gsub('%s+$', ''))
            end
        end
        run.shots[at] = {step = name, frame = run.frames, rows = rows, unread = src == nil or nil,
                         held = mission_values(run)}
    end)
end

-- ---------------------------------------------------------------------------
-- the pair of ids

-- Where the pair (entity, assignment) stands in the controller's two lists, or nil
local function pair_at(c, ent, epp)
    local ok, at = pcall(function()
        for i = 0, #c.assigned_epp_epp_id - 1 do
            if c.assigned_epp_epp_id[i] == epp and c.assigned_epp_entity_id[i] == ent then return i end
        end
        return nil
    end)
    return ok and at or nil
end

-- The run's messenger written on the run's own controller: true, or nil and why
-- (nothing written then). Only on a controller DF made in this run, for this
-- site, with nobody on it, and only one of the fort's own messengers that DF
-- itself lists and hasn't locked into another mission.
function data_put(run)
    local scr, c = world_screen(), run_controller(run)
    if not scr or not c then return nil, 'the World screen or the controller is gone' end
    local ok, r, why = pcall(function()
        if run.ac_before.ids[run.ac_id] then return nil, 'the controller is not this run\'s' end
        if c.goal ~= run.df_goal or c.site_id ~= run.site_id then return nil, 'the controller is for something else' end
        if #c.assigned_epp_epp_id ~= 0 or #c.assigned_epp_entity_id ~= 0 then return nil, 'somebody is on the controller' end
        if #scr.messenger_ent ~= #scr.messenger_epp then return nil, 'DF\'s two messenger lists differ in length' end
        local idx
        for i = 0, #scr.messenger_epp - 1 do
            if scr.messenger_epp[i].histfig == run.messenger_hf then idx = i; break end
        end
        if not idx then return nil, 'the messenger isn\'t on DF\'s list' end
        if scr.messenger_flag[idx].LOCKED_IN then return nil, 'DF has the messenger locked into another mission' end
        local epp, ent = id_of(scr.messenger_epp[idx]), id_of(scr.messenger_ent[idx])
        local ours = fort_entities()
        if not epp or not ent or not ours or not ours[ent] then return nil, 'the messenger\'s post is not the fort\'s own' end
        run.data = {epp = epp, ent = ent}
        c.assigned_epp_entity_id:insert('#', ent)
        c.assigned_epp_epp_id:insert('#', epp)
        return true
    end)
    if ok and r then
        if pair_at(c, run.data.ent, run.data.epp) then return true end
        why = 'the pair written is not read back'
    elseif not ok then why = 'error: ' .. tostring(r):sub(1, 120) end
    data_take(run)
    return nil, why
end

-- The run's own pair taken off again (a stopped run, a half-written one): true when none is left
function data_take(run)
    local d, c = run.data, run_controller(run)
    run.data = nil
    if not d or not c then return true end
    local i = pair_at(c, d.ent, d.epp)
    pcall(function()
        if i then
            c.assigned_epp_entity_id:erase(i)
            c.assigned_epp_epp_id:erase(i)
        elseif #c.assigned_epp_entity_id > #c.assigned_epp_epp_id then       -- only the first half was written
            local n = #c.assigned_epp_entity_id - 1
            if c.assigned_epp_entity_id[n] == d.ent then c.assigned_epp_entity_id:erase(n) end
        end
    end)
    return pair_at(c, d.ent, d.epp) == nil
end

-- A sent messenger's mission looked at once the screen is shut: nil when it
-- stands, else what is wrong. What can't be read is no fault.
function envoy_lost(run)
    if not (GOALS[run.goal] or {}).envoy or not run.ac_id then return nil end
    local ok, c = pcall(function() return df.army_controller.find(run.ac_id) end)
    if not ok then return nil end
    if c == nil then return 'the mission is gone once the World screen was shut' end
    local epp = id_list(c.assigned_epp_epp_id)
    if epp and #epp == 0 then return 'nobody is on the mission once the World screen was shut' end
    return nil
end

-- ---------------------------------------------------------------------------
-- the messenger's step, and the confirm

local N = STEP_DEFS.goal
local goal_act = N.act
N.act = function(run)
    shot(run, 'new_mission')
    return goal_act(run)
end

local M = STEP_DEFS.messenger
local click_act, click_check = M.act, M.check

M.act = function(run)
    shot(run, 'messenger_before')
    if DATA_TICK and not run.data_off then
        local st = read_state(run)
        if st.ac_epp ~= nil and #st.ac_epp == 0 then
            local ok, why = data_put(run)
            if ok then return true end
            run.data_why = why
        end
    end
    return click_act(run)
end

M.check = function(st, run)
    local d = run.data
    if not d then return click_check(st, run) end
    local ok, why = M.expect(st, run)
    if not ok then return 'bad', why end
    if pair_at(run_controller(run) or {}, d.ent, d.epp) then
        if run.waited < DATA_SETTLE then return 'wait', 'the messenger written on the mission' end
        run.tick_by = {{id = d.epp, by = 'data'}}
        shot(run, 'messenger_on')
        return 'ok'
    end
    -- DF took him off again: his row's box, as before
    run.data_lost = true
    run.data, run.data_off, run.data_why = nil, true, 'DF took the messenger off the mission again'
    local okc, reason, err = click_act(run)
    if not okc then return 'bad', err or reason, reason end
    return 'wait', 'the messenger\'s box clicked instead'
end

local C = STEP_DEFS.confirm
local done_act, done_check = C.act, C.check

C.act = function(run)
    shot(run, 'confirm_before')
    local d = run.data
    if d and not pair_at(run_controller(run) or {}, d.ent, d.epp) then      -- (DF took him off since)
        run.data_lost = true
        return false, 'lost', 'the messenger is no longer on the mission'
    end
    local ok, reason, why = done_act(run)
    if ok or not run.data or not READ_RETRY[reason] or (run.read_waited or 0) < READ_WAIT_FRAMES then
        return ok, reason, why
    end
    run.confirm_by = 'left'                    -- the words never showed: the mission stands as it is
    return true
end

C.check = function(st, run)
    if run.confirm_by ~= 'left' then return done_check(st, run) end
    local d = run.data
    if d and pair_at(run_controller(run) or {}, d.ent, d.epp) then return 'ok' end
    run.data_lost = true
    return 'bad', 'the messenger is no longer on the mission'
end
