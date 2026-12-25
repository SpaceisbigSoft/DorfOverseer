-- ai-bridge-actions-lore: the actions that keep things in the save: the ledger, the run's mark, the culture, what was learned, the memory.
--
-- (0.112) A part of ai-bridge, not a script of its own: ai-bridge.lua runs it in its own environment on every
-- command, right after ai-bridge-actions. What is global here is the bridge's.

if not BRIDGE_VERSION then qerror('ai-bridge-actions-lore is a part of ai-bridge; run ai-bridge') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-actions-lore'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local json, utils, MEMORY_TO_SAVE, project_id, CULTURE_ENUMS, clean_text = ACTIONS_PART_LOCALS.json, ACTIONS_PART_LOCALS.utils, ACTIONS_PART_LOCALS.MEMORY_TO_SAVE, ACTIONS_PART_LOCALS.project_id, ACTIONS_PART_LOCALS.CULTURE_ENUMS, ACTIONS_PART_LOCALS.clean_text   -- the hub's locals

-- (0.104.0) The AI's ledger: the few things it must remember that the game
-- can't tell it (it raised the alert, it closed the gate, it banned cooking
-- brewables, the memorials it built...). Written into the save the moment
-- they change, so a save always holds the ledger that goes with its game:
-- the memory the overseer writes only once a game week could be older than
-- the game it was saved with (a reload lost the stop-gap temple, 0.103.13).
LEDGER_KEY = 'ai-overseer/ledger'
LEDGER_FIELDS = {
    ai_alert_raised = true, gate_closed_by_ai = true, kitchen_ban = true, farm_steer = true, farm_crops_player = true,
    tree_year = true, libraries_imported = true, squads_trained = true, squads_rested = true,
    tools_seen_on = true, tools_player_disabled = true, stuck_cancelled = true, wishes_agreed = true,
    last_expel_tick = true, last_memorial_tick = true, last_garden_tick = true, gardens_built = true,
    memorials_built = true, quick_locations = true, at = true,
    fort_run = true,   -- (0.105.48, K8) the run id (brain/fort_run.py): a fresh embark has none
}
-- (0.105.0) the AI's own work orders' day counts, and its gate, door and trap
-- records: a reload restarted the first and lost the second
LEDGER_FIELDS.order_watch, LEDGER_FIELDS.gate_records = true, true
LEDGER_MAX_ITEMS = 3000       -- (0.105.0, was 600) room for 40 orders and 40 gate records besides

local function ledger_clean(v, depth, budget)
    if budget.n <= 0 then return nil end
    budget.n = budget.n - 1
    local t = type(v)
    if t == 'boolean' then return v end
    if t == 'number' then
        if v ~= v or v == math.huge or v == -math.huge then return nil end
        return math.tointeger(v) or v
    end
    if t == 'string' then return (v:gsub('%c', '')):sub(1, 120) end   -- (names may carry accents)
    if t ~= 'table' or depth >= 3 then return nil end
    local out = {}
    for k, x in pairs(v) do
        local key = type(k) == 'number' and math.tointeger(k) or (type(k) == 'string' and (k:gsub('%c', '')):sub(1, 120))
        if key ~= nil and key ~= false then
            local c = ledger_clean(x, depth + 1, budget)
            if c ~= nil then out[key] = c end
        end
    end
    return out
end

function ledger_data()
    local ok, d = pcall(dfhack.persistent.getSiteData, LEDGER_KEY, {})
    return ok and type(d) == 'table' and d or {}
end

-- (0.105.0) A scenario copy's mark: a run id in the save's site data. A test
-- copy shared its logs folder and log memory with the real fort (the key is
-- world and site, and DF's autosave renames the loaded save); with the mark
-- the fort section reports run_id and the brain logs the copy apart.
RUN_KEY = 'ai-overseer/run'
function run_mark()
    local ok, d = pcall(dfhack.persistent.getSiteData, RUN_KEY, {})
    return ok and type(d) == 'table' and type(d.id) == 'string' and d.id or nil
end

function act_mark_run(a)
    local id = type(a.run_id) == 'string' and a.run_id:gsub('[^%w%-_]', ''):sub(1, 40) or ''
    if id == '' then return reject('mark_run needs run_id (letters, digits, - and _)') end
    local had = run_mark()
    if had and had ~= id then return reject('this save is already marked as run ' .. had) end
    if a.dry_run then return {ok = true, dry_run = true} end
    if not pcall(dfhack.persistent.saveSiteData, RUN_KEY, {id = id}) then
        return {ok = false, error = 'the run id could not be kept with the fort'}
    end
    return {ok = true, run_id = id}
end

function act_ledger_set(a)
    if type(a.values) ~= 'table' then return reject('ledger_set needs values') end
    local out, budget = {}, {n = LEDGER_MAX_ITEMS}
    for k, v in pairs(a.values) do
        if type(k) ~= 'string' or not LEDGER_FIELDS[k] then
            return reject(('ledger_set: %s is not a ledger field'):format(tostring(k)))
        end
        local c = ledger_clean(v, 0, budget)
        if c ~= nil then out[k] = c end
    end
    if budget.n <= 0 then return reject('ledger_set: too much to keep') end
    if a.dry_run then return {ok = true, dry_run = true} end
    local ok = pcall(dfhack.persistent.saveSiteData, LEDGER_KEY, out)
    if not ok then return {ok = false, error = 'the ledger could not be saved with the fort'} end
    return {ok = true}
end

function act_set_culture(a)
    local c = type(a.culture) == 'table' and a.culture or nil
    if not c then return reject('set_culture needs a culture object') end
    local pr = type(c.profile) == 'table' and c.profile or {}
    local profile = {}
    for k, allowed in pairs(CULTURE_ENUMS) do
        if pr[k] ~= nil then
            if not allowed[pr[k]] then return reject(('culture.profile.%s is not allowed'):format(k)) end
            profile[k] = pr[k]
        end
    end
    profile.smooth = int_in(pr.smooth or 0, 0, 3)
    profile.statues = int_in(pr.statues or 0, 0, 4)
    if profile.smooth == nil or profile.statues == nil then return reject('culture.profile numbers out of range') end
    profile.entry_doors = pr.entry_doors == true
    local memorials = {}
    for _, m in ipairs(type(pr.memorials) == 'table' and pr.memorials or {}) do
        local t = clean_text(m, 40)
        if t and #memorials < 12 then table.insert(memorials, t) end
    end
    profile.memorials = memorials
    local eras = {}
    for _, e in ipairs(type(c.eras) == 'table' and c.eras or {}) do
        if type(e) == 'table' and #eras < 12 then
            table.insert(eras, {year = whole_number(e.year) or 0, title = clean_text(e.title, 60) or ''})
        end
    end
    -- the weights engine's choices and the fort's quirks (display only)
    local function says(v, max) return type(v) == 'string' and (v:gsub('[^%w %.,;:\'%(%)!%?%-%+]', '')):sub(1, max) or nil end
    local choices = {}
    for _, ch in ipairs(type(c.choices) == 'table' and c.choices or {}) do
        if type(ch) == 'table' and #choices < 16 then
            table.insert(choices, {name = says(ch.name, 30) or '?', choice = says(ch.choice, 50) or '?',
                                   why = says(ch.why, 160) or '', by_ai = ch.by_ai == true,
                                   later = says(ch.later, 100)})
        end
    end
    local quirks = {}
    for _, q in ipairs(type(c.quirks) == 'table' and c.quirks or {}) do
        if type(q) == 'table' and #quirks < 6 then
            table.insert(quirks, {name = says(q.name, 30) or '?', since = whole_number(q.since) or 0,
                                  why = says(q.why, 160) or '', does = says(q.does, 200) or '',
                                  fade = says(q.fade, 160) or ''})
        end
    end
    -- the master plan in words, and the fort's current phase (display only)
    local plan = {}
    for _, s in ipairs(type(c.plan) == 'table' and c.plan or {}) do
        local t = says(s, 160)
        if t and #plan < 8 then table.insert(plan, t) end
    end
    -- (D0) the design language in words (brain/design.py lines), for the panel
    local design = {}
    for _, x in ipairs(type(c.design) == 'table' and c.design or {}) do
        local t = says(x, 160)
        if t and #design < 6 then table.insert(design, t) end
    end
    -- (0.94) what each slider does now (brain/temperament.py), for the panel
    local effects = {}
    for k, v in pairs(type(c.effects) == 'table' and c.effects or {}) do
        if type(k) == 'string' and k:match('^[%l_]+$') and #k <= 20 and type(v) == 'string' then
            effects[k] = (v:gsub("[^%w %.,;:'%(%)!%?%-%+%%/]", '')):sub(1, 140)
        end
    end
    -- (0.95) what leans each slider beyond your setting (brain/leanings.py)
    local leanings = {}
    for k, v in pairs(type(c.leanings) == 'table' and c.leanings or {}) do
        if type(k) == 'string' and k:match('^[%l_]+$') and #k <= 20 and type(v) == 'string' then
            leanings[k] = (v:gsub("[^%w %.,;:'%(%)!%?%-%+%%/]", '')):sub(1, 110)
        end
    end
    local data = {
        choices = choices, quirks = quirks, effects = effects, leanings = leanings,
        plan = plan, phase = says(c.phase, 120),
        design = #design > 0 and design or nil,     -- (D0)
        guide = clean_text(c.guide, 400) or '',
        stone = clean_text(c.stone, 40),
        profile = profile, eras = eras,
        beasts_slain = whole_number(c.beasts_slain) or 0,
        sieges = whole_number(c.sieges) or 0,
        updated = get_date(),
    }
    local ok = pcall(dfhack.persistent.saveSiteData, CULTURE_KEY, data)
    return ok and {ok = true} or {ok = false, error = 'could not save the culture with the fort'}
end

-- What the AI has learned (your preferences and lessons, self-tuned targets,
-- the outcome log's verdicts), for the panel's Culture tab (Shift-V). Display
-- only: nothing in the game reads it.
LEARNED_KEY = 'ai-overseer/learned'

local function says(v, max)
    return type(v) == 'string' and (v:gsub('[^%w %.,;:\'"%(%)!%?%-%+%%/>]', '')):sub(1, max) or nil
end

local function says_list(v, n, max)
    local out = {}
    for _, s in ipairs(type(v) == 'table' and v or {}) do
        local t = says(s, max)
        if t and #out < n then table.insert(out, t) end
    end
    return out
end

function act_set_learned(a)
    local l = type(a.learned) == 'table' and a.learned or nil
    if not l then return reject('set_learned needs a learned object') end
    local prefs = {}
    for _, p in ipairs(type(l.prefs) == 'table' and l.prefs or {}) do
        if type(p) == 'table' and #prefs < 12 then
            table.insert(prefs, {text = says(p.text, 60) or '?', weight = tonumber(p.weight) or 0,
                                 lesson = p.lesson == true, inherited = p.inherited == true,
                                 how = says(p.how, 240) or '', effect = says(p.effect, 60) or ''})
        end
    end
    local tuned = {}
    for _, t in ipairs(type(l.tuned) == 'table' and l.tuned or {}) do
        if type(t) == 'table' and #tuned < 8 then
            table.insert(tuned, {name = says(t.name, 50) or '?', value = tonumber(t.value) or 0,
                                 default = tonumber(t.default) or 0, why = says(t.why, 160) or '',
                                 date = says(t.date, 30) or ''})
        end
    end
    local data = {
        prefs = prefs, tuned = tuned,
        verdicts = says_list(l.verdicts, 6, 200), waiting = says_list(l.waiting, 4, 200),
        lessons = says_list(l.lessons, 6, 120), log = says_list(l.log, 6, 200),
        trends = says_list(l.trends, 6, 160), places = says_list(l.places, 4, 160),
        story = says_list(l.story, 4, 160),
        updated = get_date(),
    }
    local ok = pcall(dfhack.persistent.saveSiteData, LEARNED_KEY, data)
    return ok and {ok = true} or {ok = false, error = 'could not save what the AI learned with the fort'}
end

function act_engrave_project(a)
    local id = project_id(a)
    if not id then return reject('project_id must be a whole number') end
    return reqscript('ai-builder').engrave_project(id)
end

-- Idle hands: the next finished level smoothed, then engraved (lua/ai-builder.lua).
function act_polish(a)
    return reqscript('ai-builder').polish_next(a.dry_run == true)
end

function act_cancel_project(a)
    local id = project_id(a)
    if not id then return reject('project_id must be a whole number') end
    return reqscript('ai-builder').cancel_project(id, a.unreached == true)   -- (0.105.22)
end

-- The overseer's memory (cooldowns, culture history, token bank...), kept in
-- the save so it matches whichever save is loaded. The file holds
-- {fort, kinds = {working = "<json text>", ...}, drop_legacy}: each kind is
-- stored as text, untouched, under its own key (only changed kinds are sent).
-- An older brain's {fort, memory} still goes to the old single key.
local function drop_legacy_memory()
    local del = dfhack.persistent.deleteSiteData
    if type(del) == 'function' and pcall(del, MEMORY_KEY) then return end
    -- no delete in this DFHack: leave a marker cmd_memory reads as absent
    pcall(dfhack.persistent.saveSiteData, MEMORY_KEY, {dropped = true})
end

function act_save_memory(a)
    local ok, data = pcall(json.decode_file, MEMORY_TO_SAVE)
    if not ok or type(data) ~= 'table' or type(data.fort) ~= 'string' then
        return reject('the memory file is missing or not valid')
    end
    if data.kinds == nil and data.memory ~= nil then
        local saved = pcall(dfhack.persistent.saveSiteData, MEMORY_KEY, data)
        return saved and {ok = true, saved = {'legacy'}}
            or {ok = false, error = 'could not store the memory with the fort'}
    end
    -- (0.104.44) the texts in files of their own, as they are (the Lua JSON
    -- decoder took ~5 s on 60 KB)
    if type(data.kinds_files) == 'table' then
        data.kinds = data.kinds or {}
        for kind, name in pairs(data.kinds_files) do
            if type(name) ~= 'string' or not name:match('^memory%-to%-save%.[%a_]+%.txt$') then
                return reject('bad memory file name')
            end
            local f = io.open(OUT_DIR .. '/' .. name, 'rb')
            if not f then return reject('the memory file for ' .. tostring(kind) .. ' is missing') end
            data.kinds[kind] = f:read('*a')
            f:close()
        end
    end
    if type(data.kinds) ~= 'table' then return reject('the memory file has no kinds') end
    local allowed = utils.invert(MEMORY_KINDS)
    local names = {}
    for kind, text in pairs(data.kinds) do
        if not allowed[kind] then return reject(('unknown memory kind: %s'):format(tostring(kind))) end
        if type(text) ~= 'string' then return reject(('memory kind %s must be text'):format(kind)) end
        table.insert(names, kind)
    end
    table.sort(names)
    local saved = {}
    for _, kind in ipairs(names) do
        local done = pcall(dfhack.persistent.saveSiteData, MEMORY_KIND_PREFIX .. kind,
                           {fort = data.fort, text = data.kinds[kind]})
        if not done then
            return {ok = false, saved = saved, error = ('could not store the %s memory with the fort'):format(kind)}
        end
        table.insert(saved, kind)
    end
    if data.drop_legacy == true then drop_legacy_memory() end
    return {ok = true, saved = saved}
end

-- The overseer's report for the on-screen panel (memory only, not the save).
function act_report_status(a)
    local ok, err = reqscript('ai-status').set_status(a.status)
    if not ok then return reject(err) end
    -- (0.104.88) the camera director starts (or keeps running) while an
    -- unattended keeper reports; it says what it shows
    local okc, cam = pcall(function()
        local C = reqscript('ai-camera')
        -- (0.104.90) the keeper's places: the plan's districts, its newest work's reasons
        if type(a.status) == 'table' and type(a.status.camera) == 'table' then C.set_brain(a.status.camera) end
        C.ensure()
        local st = C.status()
        return {mode = st.mode, showing = st.showing, kind = st.kind, held = st.held, queued = st.queued,
                tour_stops = st.tour_stops, shown = st.shown, error = st.error, pinned = st.pinned}
    end)
    return {ok = true, camera = okc and cam or {error = tostring(cam):sub(1, 120)}}
end
