-- ai-overseer-settings-presets: for_ai (what the AI reads) and the presets: the list, saving, loading and applying one, the War-hold upgrade.
--
-- (0.113) A part of ai-overseer-settings, not a script of its own: ai-overseer-settings.lua loads it into its own environment, so
-- every name here is reqscript('ai-overseer-settings').name and the names defined there are in reach. Split off ai-overseer-settings.

if not SETTINGS_PART_LOCALS then qerror('ai-overseer-settings-presets is a part of ai-overseer-settings; run ai-overseer-settings') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-overseer-settings-presets'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local json, preset_path = SETTINGS_PART_LOCALS.json, SETTINGS_PART_LOCALS.preset_path   -- the locals of ai-overseer-settings

-- The compact form the AI reads: only traits that differ from neutral.
function for_ai(s)
    s = sanitize(s)
    local traits, extreme = {}, {}
    for id, t in pairs(s.traits) do
        local e = effective(t)
        if e ~= 0 then traits[id] = e end
        if t.extreme and t.value ~= 0 then table.insert(extreme, id) end
    end
    table.sort(extreme)
    return {
        traits = traits, -- effective values, -200..200; missing = 0 (balanced)
        extreme = extreme, -- traits with Extreme on (some rules read the slider and the switch apart)
        ai_frequency = effective(s.ai_sliders.ai_frequency),   -- the two AI sliders, -200..200
        ai_effort = effective(s.ai_sliders.ai_effort),
        real_day_token_cap = s.real_day_token_cap,
        mode = s.mode,
        save_before_projects = s.save_before_projects,
        memorial_pace = s.memorial_pace,
        design = s.design,                         -- (D0) scripts | guided | architect
        landmark_pace = s.landmark_pace,           -- (D0) season | year | never
        levels = s.levels,
        order_supplies = s.order_supplies,
        mood_workshops = s.mood_workshops,
        attack_policy = s.attack_policy,
        fill_squads = s.fill_squads,
        train_squads = s.train_squads,
        appoint_nobles = s.appoint_nobles,
        gate_lever = s.gate_lever,
        make_gear = s.make_gear,
        gear_weapon = s.gear_weapon,
        engrave_slabs = s.engrave_slabs,
        import_smelting = s.import_smelting,
        alert_shelter = s.alert_shelter,
        pasture_animals = s.pasture_animals,
        build_gate_doors = s.build_gate_doors,
        fortify_entrances = s.fortify_entrances,
        fort_goal = s.fort_goal,
        set_pop_cap = s.set_pop_cap,
        ai_chronicle = s.ai_chronicle,
        give_trinkets = s.give_trinkets,
        water_works = s.water_works,
        expel_vampires = s.expel_vampires,
        accept_visitors = s.accept_visitors,
        clear_alerts = s.clear_alerts,
        camera = s.camera,
        camera_pace = s.camera_pace,
        answer_locations = s.answer_locations,
        hospital_burrow = s.hospital_burrow,       -- (0.104.168)
        syndrome_care = s.syndrome_care,           -- (0.105.41, item 11)
        calm_burrow = s.calm_burrow,               -- (0.104.169)
        fight_watch = s.fight_watch,               -- (item1)
        end_tantrums = s.end_tantrums,             -- (item3)
        spare_beatings = s.spare_beatings,         -- (R29 W8)
        prisoners = s.prisoners,                   -- (0.105.0) round 3
        moon_cells = s.moon_cells,
        seal_caverns = s.seal_caverns,
        cavern_way = s.cavern_way,                 -- (item3)
        tribute = s.tribute,                       -- (0.105.0)
        peace = s.peace,                           -- (0.105.41, item 8) ai | accept | refuse
        make_contact = s.make_contact,             -- (0.105.0)
        send_messenger = s.send_messenger,         -- (0.105.24)
        missions = s.missions,                     -- (0.105.39) off | rescue | explore | all
        send_missions = s.send_missions,           -- (0.105.39)
        heist_lockout = s.heist_lockout,           -- (0.105.24)
        shut_to_visitors = s.shut_to_visitors,     -- (0.105.24)
        construct = s.construct,                   -- (0.105.30)
        display_artifacts = s.display_artifacts,   -- (item 12)
        disposal = s.disposal,                     -- (0.105.27)
        disposal_player_items = s.disposal_player_items,
        keep_enemy_gear = s.keep_enemy_gear,
        cavern_logging = s.cavern_logging,         -- (item10)
        world_cleanup = s.world_cleanup,           -- (0.105.40) off | safe | full
        floor_layout = s.floor_layout,              -- (layout B) hallway | classic
        hunt = s.hunt,                             -- (0.105.45) off | small | ai
        raid_policy = s.raid_policy,               -- (0.105.47, J17) ai | aggressive | reactive | off
        traffic = s.traffic,                       -- (0.105.41) traffic zones on the AI's levels
        moat = s.moat, magma_workshops = s.magma_workshops, irrigation = s.irrigation,   -- (0.105.0)
        magma_reclaim = s.magma_reclaim,           -- (0.105.41, item 7)
        open_caverns = s.open_caverns,             -- (0.105.4 review)
        squads_shelter = s.squads_shelter,         -- (0.105.0)
        link_feeders = s.link_feeders,             -- (0.105.41, item 2)
        lure_beasts = s.lure_beasts,               -- (0.105.45)
        siege_engines = s.siege_engines, archer_posts = s.archer_posts,       -- (item5)
        caravan_guard = s.caravan_guard, wildlife_hunts = s.wildlife_hunts,
        killzones = s.killzones,                   -- (0.105.45)
        training_squad = s.training_squad,         -- (0.105.47)
        call_migrants = s.call_migrants,           -- (0.105.46, I4)
        deep_descent = s.deep_descent,             -- (0.105.48) off unless the player turns it on
        mine_adamantine = s.mine_adamantine,       -- (0.105.40b) reserved: adamantine still left alone
        hunting = s.hunting, cavern_farms = s.cavern_farms,   -- (0.105.41, item 4)
        wipe_learned = s.wipe_learned,
        wipe_learned_all = s.wipe_learned_all,
    }
end
-- (applied: an optional table that gets the rules actually set, for apply_preset's answer)
local function apply_rules(merged, rules, applied)
    if type(rules) ~= 'table' then return merged end
    for _, k in ipairs(PRESET_RULE_KEYS) do
        local v = rules[k]
        if v ~= nil and type(v) == type(merged[k]) then
            merged[k] = v
            if applied then applied[k] = v end
        end
    end
    if type(rules.levels) == 'table' and type(merged.levels) == 'table' then
        for k, v in pairs(rules.levels) do
            if type(v) == 'boolean' and merged.levels[k] ~= nil then
                merged.levels[k] = v
                if applied then applied.levels = applied.levels or {}; applied.levels[k] = v end
            end
        end
    end
    return sanitize(merged)
end

local function rules_of(s)
    local out = {levels = {}}
    for _, k in ipairs(PRESET_RULE_KEYS) do out[k] = s[k] end
    for k, v in pairs(s.levels or {}) do out.levels[k] = v end
    return out
end

-- A built-in preset as stored traits: {id = {value, extreme}}.
function builtin_traits(name)
    local b = BUILTIN_PRESETS[name]
    if not b then return nil end
    local out = {}
    for id, v in pairs(b) do
        if math.abs(v) > TRAIT_MAX then
            out[id] = {value = v // 2, extreme = true}
        else
            out[id] = {value = v, extreme = false}
        end
    end
    return out
end

function list_presets()
    local out, seen = {}, {}
    if dfhack.filesystem.isdir(PRESET_DIR) then
        for _, f in ipairs(dfhack.filesystem.listdir(PRESET_DIR) or {}) do
            local name = f:match('^(.*)%.json$')
            if name and not seen[name] then table.insert(out, name); seen[name] = true end
        end
    end
    for name in pairs(BUILTIN_PRESETS) do
        if not seen[name] then table.insert(out, name); seen[name] = true end
    end
    table.sort(out)
    return out
end

function save_preset(name, s)
    if not valid_preset_name(name) then return false, 'use letters, numbers, spaces, - or _' end
    dfhack.filesystem.mkdir_recursive(PRESET_DIR)
    local data = sanitize(s)
    json.encode_file({version = SETTINGS_VERSION, contact_rev = CONTACT_REV, traits = data.traits,
                      rules = rules_of(data)}, preset_path(name))
    return true
end

-- (r10 p3) a preset file saved before CONTACT_REV: the contact values that
-- were only the old defaults (send_messenger / send_missions false,
-- raid_policy 'off', missions 'rescue') are left out, so the fort keeps the new
-- defaults; any other value the file holds is applied as before
function preset_rules_upgrade(data)
    local rules = type(data) == 'table' and data.rules or nil
    if type(rules) ~= 'table' or (math.tointeger(tonumber(data.contact_rev)) or 0) >= CONTACT_REV then return rules end
    local out = {}
    for k, v in pairs(rules) do out[k] = v end
    if out.send_messenger == false then out.send_messenger = nil end
    if out.send_missions == false then out.send_missions = nil end
    if out.raid_policy == 'off' then out.raid_policy = nil end
    if out.missions == 'rescue' then out.missions = nil end
    return out
end

-- Applies a preset's traits and (0.99) the Rules choices it carries; keeps
-- the current activity and token settings.
function load_preset(name, s, applied)
    if not valid_preset_name(name) then return nil, 'bad preset name' end
    local ok, data = pcall(json.decode_file, preset_path(name))
    if (not ok or type(data) ~= 'table') and BUILTIN_PRESETS[name] then
        ok, data = true, {traits = builtin_traits(name), rules = BUILTIN_PRESET_RULES[name],
                    contact_rev = CONTACT_REV}
    end
    if not ok or type(data) ~= 'table' then return nil, 'could not read preset' end
    data.rules = preset_rules_upgrade(data)
    local merged = sanitize(s)
    merged.traits = sanitize({traits = data.traits}).traits
    return apply_rules(merged, data.rules, applied)
end

-- (0.105.4) The preset this fort was last given (the window's Load preset, or
-- the bridge's apply_preset for keeper.py --preset), kept beside the settings
-- in the fort's site data: {name, by}. Moving a slider afterwards keeps it.
PRESET_NAME_KEY = 'ai-overseer/preset'

function current_preset()
    if not dfhack.isMapLoaded() then return nil end
    local d = dfhack.persistent.getSiteData(PRESET_NAME_KEY, {})
    return type(d) == 'table' and type(d.name) == 'string' and d.name or nil
end

-- (0.119) The Rules lines set by hand (the window, a rules request) since the preset was applied: {[rule] = true}. A preset's own
-- "never attack" gives way to a week shut in at good odds (brain/planner_shut_in.py), the player's never does.
OWN_RULES_KEY = 'ai-overseer/own-rules'
function own_rules()
    if not dfhack.isMapLoaded() then return {} end
    local d = dfhack.persistent.getSiteData(OWN_RULES_KEY, {})
    return type(d) == 'table' and d or {}
end
function own_rule(name)
    if not dfhack.isMapLoaded() then return end
    local d = own_rules()
    d[name] = true
    dfhack.persistent.saveSiteData(OWN_RULES_KEY, d)
end

function preset_known(name)
    local names = list_presets()
    for _, n in ipairs(names) do
        if n == name then return true, names end
    end
    return false, names
end

-- Applies a preset exactly as the window's Load preset does (load_preset:
-- traits with Extreme, and the Rules it carries) to s (default: the fort's
-- saved settings), saves the result and the preset's name in the fort's
-- site data. dry_run: nothing saved. Returns the new settings and the rules
-- set, or nil and why (an unknown name lists the known ones).
function apply_preset(name, s, by, dry_run)
    local known, names = preset_known(name)
    if not known then
        return nil, ('unknown preset: %s (known: %s)'):format(tostring(name), table.concat(names, ', '))
    end
    local applied = {}
    local merged, err = load_preset(name, s or load_settings(), applied)
    if not merged then return nil, err end
    -- (0.105.47, D1) the keeper's --preset: a fort at Scripts (every fort
    -- founded before the Design track reads Scripts) goes to Guided, so its
    -- new levels follow a design language; Architect stays Architect
    if by == 'keeper' and merged.design == 'scripts' then
        merged.design = 'guided'
        applied.design = 'guided'
    end
    if not dry_run then
        save_settings(merged)
        dfhack.persistent.saveSiteData(PRESET_NAME_KEY, {name = name, by = by or 'window'})
        if applied.attack_policy ~= nil then dfhack.persistent.saveSiteData(OWN_RULES_KEY, {}) end      -- (0.119)
    end
    return merged, applied
end

-- (0.109.1, the owner, 24 Dec) War-hold's Militarism 150 -> 125 (62 with Extreme:
-- 124): a fort given the preset before keeps its sliders, so this one slider is
-- moved once, only where it stands at the old preset's 150. Marked in the site
-- data either way: a player's own 150 set later stays.
PRESET_UPGRADE_KEY = 'ai-overseer/preset-upgrades'
function upgrade_preset(dry_run)
    if not dfhack.isMapLoaded() or current_preset() ~= 'War-hold' then return {done = false, why = 'no War-hold'} end
    local d = dfhack.persistent.getSiteData(PRESET_UPGRADE_KEY, {})
    d = type(d) == 'table' and d or {}
    if d.war_hold_124 then return {done = false, why = 'looked at before'} end
    local s, out = load_settings(), {done = false}
    local was = effective(s.traits.militarism)
    local okp, own = pcall(json.decode_file, preset_path('War-hold'))
    if okp and type(own) == 'table' then out.why = "the player's own War-hold preset"
    elseif was ~= 150 then out.why = ('Militarism is %d'):format(was)
    else
        s.traits.militarism = builtin_traits('War-hold').militarism
        out = {done = true, was = was, now = effective(s.traits.militarism)}
        if not dry_run then save_settings(s) end
    end
    if not dry_run then
        d.war_hold_124 = out.done and 'moved' or 'left'
        dfhack.persistent.saveSiteData(PRESET_UPGRADE_KEY, d)
    end
    return out
end
