-- ai-bridge-report: the fort report's readers (dwarves, needs, stocks,
-- supplies, the dead, moods, society, health, justice, hazards, the deep,
-- others on the map...) and the event feed.
--
-- A part of ai-bridge.lua (13c, when the 409 KB file was split), loaded by it
-- into its own environment: what is global here is the bridge's (reachable as
-- reqscript('ai-bridge').<name>), and the bridge's shared helpers (txt,
-- reject, int_in, whole_number, sorted_keys, abs_tick, translate_name,
-- in_fort, NOT_IN_FORT, OUT_DIR) are at hand. Not a command of its own.

if not BRIDGE_VERSION then qerror('ai-bridge-report is a part of ai-bridge; run ai-bridge') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-report'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local utils = require('utils')

local TICKS_PER_DAY = 1200
local TICKS_PER_MONTH = 33600 -- 28 days
local MONTHS = {
    'Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena',
    'Limestone', 'Sandstone', 'Timber', 'Moonstone', 'Opal', 'Obsidian',
}
local SEASONS = {'spring', 'summer', 'autumn', 'winter'}
-- dfhack.units.getStressCategory: 0 = most stressed ... 6 = least
local STRESS_LABELS = {
    [0] = 'miserable', [1] = 'very_unhappy', [2] = 'unhappy', [3] = 'fine',
    [4] = 'content', [5] = 'happy', [6] = 'ecstatic',
}

-- Item stock categories reported to the AI: label -> DF item list.
STOCK_CATEGORIES = {
    {'drink', 'DRINK'},
    {'prepared_meals', 'FOOD'},
    {'meat', 'MEAT'},
    {'fish', 'FISH'},
    {'plants', 'PLANT'},
    {'plant_growths', 'PLANT_GROWTH'},   -- fruit, leaves, nuts: much of what gathering brings in
    {'cheese', 'CHEESE'},
    {'eggs', 'EGG'},
    {'raw_fish', 'FISH_RAW'},            -- caught, not yet cleaned at a fishery
    {'seeds', 'SEEDS'},
    {'wood', 'WOOD'},
    {'boulders', 'BOULDER'},
    {'blocks', 'BLOCKS'},
    {'metal_bars', 'BAR'},
    {'cloth', 'CLOTH'},
    {'thread', 'THREAD'},
    {'leather', 'SKIN_TANNED'},
    {'rough_gems', 'ROUGH'},
    {'cut_gems', 'SMALLGEM'},          -- (cut gems are SMALLGEM; GEM is a large gem)
    {'weapons', 'WEAPON'},
    {'armor', 'ARMOR'},
    {'ammo', 'AMMO'},
    {'barrels', 'BARREL'},
    {'mechanisms', 'TRAPPARTS'},
    {'chains', 'CHAIN'},                 -- ropes and chains (a well needs one)
    {'bins', 'BIN'},
}

local function inc(t, key, n)
    t[key] = (t[key] or 0) + (n or 1)
end

---------------------------------------------------------------------------
-- Sections of the report
---------------------------------------------------------------------------

function get_date()
    local tick = df.global.cur_year_tick
    local month = tick // TICKS_PER_MONTH -- 0..11
    return {
        year = df.global.cur_year,
        tick = tick,
        month = MONTHS[month + 1],
        day = (tick % TICKS_PER_MONTH) // TICKS_PER_DAY + 1,
        season = SEASONS[month // 3 + 1],
    }
end

local function top_skills(unit, n)
    local soul = unit.status.current_soul
    if not soul then return {} end
    local skills = {}
    for _, s in ipairs(soul.skills) do
        if s.rating > 0 then
            local attrs = df.job_skill.attrs[s.id]
            table.insert(skills, {
                skill = (attrs and attrs.caption) or df.job_skill[s.id] or tostring(s.id),
                level = s.rating,
            })
        end
    end
    table.sort(skills, function(a, b) return a.level > b.level end)
    local out = {}
    for i = 1, math.min(n, #skills) do out[i] = skills[i] end
    return out
end

-- (0.105.46) The craft skills, for "legendary at a craft": the skills a
-- strange mood can take (the dwarf makes an artifact at them: brain's
-- MOOD_WORKSHOPS and ai-homes' CRAFT_SHOP) and the other makers of quality
-- goods (furniture forging, engraving, pottery, glazing, wax, siege
-- engines). Not mining, woodcutting, farming, cooking, brewing, fighting,
-- talking, nursing or hauling: they make nothing an artisan would sign.
CRAFT_SKILLS = {}
for _, k in ipairs({'WOODCRAFT', 'STONECRAFT', 'BONECARVE', 'CARPENTRY', 'MASONRY', 'CUTGEM', 'ENCRUSTGEM',
                    'FORGE_WEAPON', 'FORGE_ARMOR', 'FORGE_FURNITURE', 'METALCRAFT', 'CLOTHESMAKING', 'WEAVING',
                    'LEATHERWORK', 'TANNER', 'GLASSMAKER', 'BOWYER', 'MECHANICS', 'SIEGECRAFT', 'DETAILSTONE',
                    'POTTERY', 'GLAZING', 'WAX_WORKING'}) do CRAFT_SKILLS[k] = true end

function get_dwarves(include_units)
    local summary = {
        total = 0, adults = 0, children = 0, legendary = 0,
        legendary_craft = 0,      -- (0.105.46) adults legendary at a craft skill (CRAFT_SKILLS)
        idle_adults = 0, in_squads = 0, needs_medical_care = 0,
        -- (0.105.33) idle_adults split: in a social activity (praying, the
        -- tavern, a performance, reading: DF's u.social_activities, not a
        -- job) and truly free (no job, no activity). in_activity + idle_free
        -- == idle_adults; soldiers are in neither (they are never idle here)
        in_activity = 0, idle_free = 0,
        -- (r33c) the idle with an excuse, apart from idle_free: the AI's
        -- recreation burrow's members (labours off on purpose), the unfit
        -- (insane, caged or chained), DF's break. in_activity + idle_free +
        -- the excused == idle_adults. work_capable: the adults outside the
        -- squads but the recreation members and the unfit (the base of the
        -- truly idle share; a dwarf on break works otherwise)
        idle_excused = {recreation = 0, unfit = 0, on_break = 0}, work_capable = 0,
        -- (0.114) every grown dwarf outside the squads who is off work, once, by why: `burrow` the recreation burrow,
        -- `study`, `unfit`, `hospital` (resting, or waiting for care with nothing to do). brain/planner_workforce.py
        off_work = {burrow = 0, study = 0, hospital = 0, unfit = 0},
        stress = {},
        professions = {},
    }
    for _, label in pairs(STRESS_LABELS) do summary.stress[label] = 0 end

    local units = {}
    -- (r33c) ai-labor's idle_excuse and the recreation burrow's members
    local LAB, rec = nil, {}
    pcall(function() local L = reqscript('ai-labor'); rec = L.rec_member_ids() or {}; LAB = L end)      -- (both, or neither)
    local studying = {}
    pcall(function() studying = reqscript('ai-society-study').member_ids() or {} end)
    -- unread: the brain reckons them from the other sections (it can't while work_capable counts everybody as fit)
    if not LAB then summary.off_work, summary.work_capable = nil, nil end
    -- (0.115) a vampire walled in for good: a head of the fort, and in no count of the adults, the work or the moods
    local walled = {}
    pcall(function() walled = reqscript('ai-lurkers').walled_ids() end)
    for _, u in ipairs(report_citizens()) do
        if walled[u.id] then
            summary.total = summary.total + 1
            summary.walled_in = (summary.walled_in or 0) + 1
            goto next_one
        end
        local is_child = dfhack.units.isChild(u) or dfhack.units.isBaby(u)
        local job = u.job.current_job
        local in_squad = u.military.squad_id >= 0
        -- DF's own hospital flag. (u.body.wounds also holds old scars, so
        -- counting wounds overstates injuries badly.)
        local needs_care = u.health ~= nil and u.health.flags.needs_healthcare
        local stress = STRESS_LABELS[dfhack.units.getStressCategory(u)] or 'unknown'
        local profession = txt(dfhack.units.getProfessionName(u))

        summary.total = summary.total + 1
        if is_child then
            summary.children = summary.children + 1
        else
            summary.adults = summary.adults + 1
            -- (r33c) why a dwarf outside the squads isn't one to put to work
            local excuse = nil
            if not in_squad and LAB then
                local oke, e = pcall(LAB.idle_excuse, u, rec)
                excuse = oke and e or nil
            end
            if not in_squad and LAB and excuse ~= 'recreation' and excuse ~= 'unfit' then
                summary.work_capable = summary.work_capable + 1
            end
            if not in_squad and summary.off_work then
                local why = excuse == 'recreation' and (studying[u.id] and 'study' or 'burrow') or excuse == 'unfit' and 'unfit' or nil
                if not why and (needs_care and not job or job and job.job_type == df.job_type.Rest) then why = 'hospital' end
                if why then summary.off_work[why] = summary.off_work[why] + 1 end
            end
            if not job and not in_squad then
                summary.idle_adults = summary.idle_adults + 1
                local oka, busy = pcall(function() return #u.social_activities > 0 end)
                if oka and busy then
                    summary.in_activity = summary.in_activity + 1
                elseif excuse then
                    summary.idle_excused[excuse] = (summary.idle_excused[excuse] or 0) + 1
                else
                    summary.idle_free = summary.idle_free + 1
                end
            end
        end
        if in_squad then summary.in_squads = summary.in_squads + 1 end
        -- (0.103.6) a dwarf legendary at some skill (rating 15+), for quirks
        pcall(function()
            for _, sk in ipairs(u.status.current_soul.skills) do
                if sk.rating >= 15 then summary.legendary = summary.legendary + 1 break end
            end
        end)
        -- (0.105.46) legendary at a craft (CRAFT_SKILLS): the scorecard's
        -- Craftsmanship line (any skill counted miners, fighters, talkers)
        if not is_child then
            pcall(function()
                for _, sk in ipairs(u.status.current_soul.skills) do
                    if sk.rating >= 15 and CRAFT_SKILLS[df.job_skill[sk.id] or ''] then
                        summary.legendary_craft = summary.legendary_craft + 1
                        break
                    end
                end
            end)
        end
        if needs_care then summary.needs_medical_care = summary.needs_medical_care + 1 end
        inc(summary.stress, stress)
        inc(summary.professions, profession)

        if include_units then
            table.insert(units, {
                id = u.id,
                name = txt(dfhack.units.getReadableName(u, true)),
                profession = profession,
                age = math.floor(dfhack.units.getAge(u) or 0),
                child = is_child,
                job = job and txt(dfhack.job.getName(job)) or nil,
                in_squad = in_squad,
                needs_medical_care = needs_care,
                stress = stress,
                top_skills = top_skills(u, 3),
            })
        end
        ::next_one::
    end
    -- (0.109.1) the soldiers out and off the map, by id, read with the total (nil: unread)
    pcall(function() summary.away = reqscript('ai-missions').off_map() end)
    return summary, include_units and units or nil
end

-- What the dwarves miss: for each need (df.need_type), how many citizens
-- are distracted by it (focus at or under DISTRACTED, as DFHack's allneeds
-- grades it) and badly (BADLY); prayer by deity; and the most stressed
-- dwarves with their worst unmet needs.
DISTRACTED, BADLY = -1000, -10000
BONE_COUNTS_ON = true

function get_needs(txt_fn)
    local t = txt_fn or txt
    local out = {needs = {}, deities = {}, deity_ids = {}, stressed = {}, worship = {}, content_ids = {}}
    local stress_cat = {}       -- (0.105.51) each listed row's stress category, for the sort
    local deity_names = {}
    -- (0.105.23) a deity's name, looked up once a report
    local function deity_name(id)
        local key = tostring(id)
        if deity_names[key] == nil then
            local okd, nm = pcall(function()
                return t(translate_name(df.historical_figure.find(id).name, true))
            end)
            deity_names[key] = (okd and nm and nm ~= '') and nm or ('deity ' .. key)
        end
        return deity_names[key]
    end
    -- (0.104.168) the keen the fill could draft in a crisis (ai-military's
    -- test, strict): the keen lift is sized on these, not on nobles, nursing
    -- mothers, patients or the breaking-down, whom the fill passes over
    local okd, MIL = pcall(reqscript, 'ai-military')
    local okmo, mothers = false, nil
    if okd then okmo, mothers = pcall(MIL.nursing_mothers) end
    if not okmo then okd = false end
    if okd then out.keen_draftable = 0 end      -- (none read: missing, and the brain uses keen_civilians)
    local walled = {}                            -- (0.115) a vampire behind his wall for good: no need of his can be met
    pcall(function() walled = reqscript('ai-lurkers').walled_ids() end)
    for _, u in ipairs(report_citizens()) do
        local okn, needs = pcall(function() return u.status.current_soul.personality.needs end)
        if okn and needs and not walled[u.id] then
            local worst = {}
            -- (0.104.64) soldiers counted apart: on constant training they
            -- have little free time for the other needs
            local soldier, leader = false, false
            pcall(function() soldier, leader = u.military.squad_id ~= -1, u.military.squad_position == 0 end)
            local fight_focus, badly_other = nil, {}
            for _, nd in ipairs(needs) do
                local name = df.need_type[nd.id] or tostring(nd.id)
                local r = out.needs[name] or {have = 0, distracted = 0, badly = 0}
                out.needs[name] = r
                r.have = r.have + 1
                if nd.focus_level <= DISTRACTED then
                    r.distracted = r.distracted + 1
                    if nd.focus_level <= BADLY then
                        r.badly = r.badly + 1
                        if soldier then r.badly_soldiers = (r.badly_soldiers or 0) + 1 end
                        if name ~= 'Fight' and name ~= 'MartialTraining' then table.insert(badly_other, name) end
                    end
                    table.insert(worst, {name = name, focus = nd.focus_level})
                    if name == 'PrayOrMeditate' and nd.deity_id >= 0 then
                        local nm = deity_name(nd.deity_id)
                        out.deities[nm] = (out.deities[nm] or 0) + 1
                        out.deity_ids[nm] = nd.deity_id   -- (0.102.1) for a temple to that god
                    end
                end
                -- (0.105.23, 14.1 step 4b) every citizen who prays to a god, met
                -- or not: the Monastery raises a temple to each god most worship
                -- (the distracted alone said nothing once a temple to all gods stood)
                if name == 'PrayOrMeditate' and nd.deity_id >= 0 then
                    local nm = deity_name(nd.deity_id)
                    out.worship[nm] = (out.worship[nm] or 0) + 1
                    out.deity_ids[nm] = nd.deity_id
                end
                -- (0.104.64) the training need's worst level for this dwarf
                if name == 'Fight' or name == 'MartialTraining' then
                    fight_focus = math.min(fight_focus or nd.focus_level, nd.focus_level)
                end
            end
            -- (0.104.64) soldiers whose training is met while two or more other
            -- needs go badly unmet (constant training leaves them no time),
            -- and civilians who badly want to train: the AI swaps them
            if soldier and not leader and #badly_other >= 2 and (fight_focus == nil or fight_focus > DISTRACTED) then
                out.starved_soldiers = out.starved_soldiers or {}
                out.starved_soldiers_total = (out.starved_soldiers_total or 0) + 1   -- (0.104.138, 12j)
                if #out.starved_soldiers < 8 then
                    table.insert(out.starved_soldiers, {id = u.id, name = t(dfhack.units.getReadableName(u)),
                                                        unmet = badly_other})
                end
            elseif not soldier and fight_focus and fight_focus <= BADLY and dfhack.units.isAdult(u) then
                out.keen_civilians = (out.keen_civilians or 0) + 1
                if okd and MIL.draftable(u, mothers, 'keen') then   -- (0.104.168; 0.105.21 the very unhappy keen too)
                    out.keen_draftable = (out.keen_draftable or 0) + 1
                end
            end
            local cat = dfhack.units.getStressCategory(u)
            -- (0.105.51) the plain unhappy (2) listed too, after the worse:
            -- E's bulk (17-30 dwarves) sat there, and stress care and the
            -- recreation burrow reach them when the fort's unhappy share is high
            if cat <= 2 then
                table.sort(worst, function(a, b) return a.focus < b.focus end)
                local w = {}
                for i = 1, math.min(3, #worst) do w[i] = worst[i].name end
                -- (0.102.4) what the AI can do for them: a bedroom of their
                -- own, out of a squad (DF wiki, Keeping your dwarves unstressed)
                local bedroom = false
                pcall(function()
                    for _, b in ipairs(u.owned_buildings) do
                        if df.building_civzonest:is_instance(b) and df.civzone_type[b.type] == 'Bedroom' then bedroom = true end
                    end
                end)
                local squad, leader = u.military.squad_id ~= -1, u.military.squad_position == 0
                -- (0.104.38) one who longs to fight or train (the military
                -- module keeps them in the squad: 412 releases asked and refused)
                local fight = fight_focus ~= nil and fight_focus <= DISTRACTED
                -- (0.105.48) one row a dwarf: a merge left a second insert here
                local row = {id = u.id, name = t(dfhack.units.getReadableName(u)),
                             stress = STRESS_LABELS[cat], unmet = w, bedroom = bedroom,
                             squad = squad or nil, leader = (squad and leader) or nil,
                             wants_fight = fight or nil,
                             -- (0.105.47) the need is theirs at all (met in a squad,
                             -- or not): stress care keeps them training, never releases
                             fight_need = fight_focus ~= nil or nil}
                -- (0.105.47, I7b) a child (no bedroom of their own is theirs to
                -- get: a baby was asked one four times), the long-term stress
                -- (DF's stress category follows it; it drains slowly), born
                pcall(function() if not dfhack.units.isAdult(u) then row.child = true end end)
                pcall(function() row.longterm = u.status.current_soul.personality.longterm_stress end)
                pcall(function() row.born = u.birth_year; row.hf = u.hist_figure_id end)
                table.insert(out.stressed, row)
                stress_cat[row] = cat
            end
            -- (0.105.47) the content or better (category 4+): the AI's "never
            -- draft" memory forgets one whose mood rose that far
            if cat >= 4 and #out.content_ids < 300 then table.insert(out.content_ids, u.id) end
        end
    end
    -- (0.105.51) by DF's category, the worst first (the labels sorted as
    -- words put 'unhappy' before 'very_unhappy'), then the long-term stress
    table.sort(out.stressed, function(a, b)
        local ca, cb = stress_cat[a] or 9, stress_cat[b] or 9
        if ca ~= cb then return ca < cb end
        return (tonumber(a.longterm) or 0) > (tonumber(b.longterm) or 0)
    end)
    while #out.stressed > 8 do table.remove(out.stressed) end
    -- (0.107.2 minds) what weighs on each, by his own thoughts, and DF's short-term stress
    for _, r in ipairs(out.stressed) do
        pcall(function()
            local u = df.unit.find(r.id)
            r.stress_now = u.status.current_soul.personality.stress
            r.why = reqscript('ai-society').own_causes(u, 3)
        end)
    end
    -- (0.105.47, I7b) the year each of the listed came to the fort (lua/ai-welfare.lua)
    pcall(function()
        local hfs = {}
        for _, r in ipairs(out.stressed) do if r.hf and r.hf >= 0 then table.insert(hfs, r.hf) end end
        local years = reqscript('ai-welfare').arrivals(hfs)
        for _, r in ipairs(out.stressed) do if r.hf and years[r.hf] then r.arrived = years[r.hf] end end
    end)
    -- (D0) each god's spheres (up to 4 words), beside deity_ids: the Design
    -- track's symbols. [verify] DF 53: hf.info.spheres, a list of sphere_type
    -- (or a struct holding it as .spheres)
    out.deity_spheres = {}
    for nm, id in pairs(out.deity_ids) do
        pcall(function()
            local sp = df.historical_figure.find(id).info.spheres
            local okl, inner = pcall(function() return sp.spheres end)
            local list = (okl and inner) or sp
            local words = {}
            for _, s in ipairs(list) do
                if #words < 4 then table.insert(words, (tostring(df.sphere_type[s] or s):lower():gsub('_', ' '))) end
            end
            if #words > 0 then out.deity_spheres[nm] = words end
        end)
    end
    -- (0.104.7, a probe for Be with friends) the game's activities under way by
    -- kind (socialising is an activity, not a job), how many citizens are in
    -- one, the idle ones and where they stand (a meeting hall, dining hall,
    -- tavern or temple zone, or elsewhere), and how many have a friend
    pcall(function()
        local soc = {activities = {}, in_activity = 0, idle = 0, idle_in_zone = 0, idle_elsewhere = 0,
                     citizens = 0}
        for _, act in ipairs(df.global.world.activities.all) do
            local okk, k = pcall(function() return df.activity_entry_type[act.type] end)
            k = okk and k or '?'
            soc.activities[k] = (soc.activities[k] or 0) + 1
        end
        local SOCIAL_ZONES = {MeetingHall = true, DiningHall = true}
        -- (0.104.61) the zones of the fort's locations (tavern, temple,
        -- library...), from each location's own list: a zone's location_id
        -- isn't readable here, so idle dwarves in a tavern counted as elsewhere
        local loc_zone = {}
        pcall(function()
            for _, b in ipairs(dfhack.world.getCurrentSite().buildings) do
                pcall(function()
                    local typ = df.abstract_building_type[b:getType()] or '?'
                    for _, bid in ipairs(b:getContents().building_ids) do loc_zone[bid] = typ end
                end)
            end
        end)
        soc.idle_at, soc.idle_spots = {}, {}
        -- (0.104.28) what the citizens are doing right now, by job (the queued
        -- jobs say little: Enxah, 51 of 60 at a job, 127 queued, 34 badly
        -- wanting friends), soldiers apart
        soc.doing, soc.soldiers = {}, 0
        for _, u in ipairs(report_citizens()) do
            soc.citizens = soc.citizens + 1
            pcall(function()
                if u.military.squad_id ~= -1 then soc.soldiers = soc.soldiers + 1 end
                local j = u.job.current_job
                if j then
                    local k = df.job_type[j.job_type] or '?'
                    soc.doing[k] = (soc.doing[k] or 0) + 1
                end
            end)
            pcall(function() if #u.social_activities > 0 then soc.in_activity = soc.in_activity + 1 end end)
            if not u.job.current_job and #u.social_activities == 0 and dfhack.units.isAdult(u)
                    and u.military.squad_id == -1 then
                soc.idle = soc.idle + 1
                local here, where = false, nil
                pcall(function()
                    for _, z in ipairs(dfhack.buildings.findCivzonesAt(u.pos) or {}) do
                        local zt = df.civzone_type[z.type]
                        if SOCIAL_ZONES[zt] then here, where = true, where or zt end
                        if loc_zone[z.id] then here, where = true, loc_zone[z.id] end
                        where = where or zt
                    end
                end)
                where = where or 'no zone'
                soc.idle_at[where] = (soc.idle_at[where] or 0) + 1
                -- (0.104.61) where the idle outside any zone stand, and can they walk to a tavern
                if where == 'no zone' and #soc.idle_spots < 6 then
                    local spot = ('%d,%d,%d'):format(u.pos.x, u.pos.y, u.pos.z)
                    pcall(function()
                        for zid, typ in pairs(loc_zone) do
                            if typ == 'INN_TAVERN' then
                                local z = df.building.find(zid)
                                if z then
                                    local zp = xyz2pos(z.centerx, z.centery, z.z)
                                    spot = spot .. (' tavern#%d %s'):format(zid,
                                        dfhack.maps.canWalkBetween(u.pos, zp) and 'reach' or 'NO-REACH')
                                end
                            end
                        end
                    end)
                    table.insert(soc.idle_spots, spot)
                end
                if here then soc.idle_in_zone = soc.idle_in_zone + 1 else soc.idle_elsewhere = soc.idle_elsewhere + 1 end
            end
        end
        out.social = soc
    end)
    local okc, ic = pcall(function() return reqscript('ai-society').idle_crafting_status() end)
    out.idle_crafting = okc and ic or nil
    -- free trinkets the AI can give dwarves who want to own things, and the craft shops
    pcall(function() out.trinkets = #reqscript('ai-society').free_trinkets(500) end)
    -- (0.104.141) where the trinkets made went (owned, free, in jobs, at the
    -- depot...) and the bones a craftsdwarf could carve: Teacheroar made ~15
    -- of each 20 ordered and the AI never saw one free
    pcall(function() out.trinket_census = reqscript('ai-society').trinket_census() end)
    local ok_bones, bones, units
    if BONE_COUNTS_ON then
        ok_bones, bones, units = pcall(function() return reqscript('ai-society').free_bone_counts(2000) end)
    end
    if ok_bones then
        out.bones = bones
        out.bone_units = units
    else
        pcall(function() out.bones = reqscript('ai-society').free_bones(2000) end)
        pcall(function() out.bone_units = reqscript('ai-society').free_bones(2000, true) end)  -- (0.114)
    end
    -- (0.104.157) what stresses the fort (DF's thoughts) and the citizens' clothes
    pcall(function() out.stress_causes = reqscript('ai-society').stress_census() end)
    pcall(function() out.clothing = reqscript('ai-society').clothing_census() end)
    pcall(function() out.craft_shops = reqscript('ai-society').craft_shops() end)
    -- (0.104.168) the cats (vermin hunters) and how many are safe from the butcher
    pcall(function() out.vermin_hunters = reqscript('ai-society').vermin_hunters() end)
    -- petitions the fort agreed to and hasn't fulfilled (DFHack's list-agreements)
    pcall(function()
        local la = reqscript('list-agreements')
        local temples, guilds = la.get_fort_agreements(true)
        out.petitions = {temples = {}, guildhalls = {}}
        for _, agr in ipairs(temples) do
            local okn, nm = pcall(la.get_deity_name, agr)
            table.insert(out.petitions.temples, t(okn and nm or '?'))
        end
        for _, agr in ipairs(guilds) do
            local okn, nm = pcall(la.get_guildhall_profession, agr)
            table.insert(out.petitions.guildhalls, t(okn and nm or '?'))
        end
    end)
    return out
end

-- Same exclusions as DFHack's own autofish tool, plus items built into
-- buildings or constructions. Note: in_inventory is NOT excluded, because DF
-- sets it for items inside barrels and bins too, not just items held by units.
-- (0.105.151 item13) a trader's item, or one in a trader's bin; fails open (false). (0.118) What was bought
-- keeps DF's `foreign` flag and is the fort's (ai-moods traders_item says how that is known)
function traders_goods(item)
    local ok, yes = pcall(function()
        if item.flags.trader then return true end
        local c = dfhack.items.getContainer(item)
        if c ~= nil and c.flags.trader == true then return true end
        return (item.flags.foreign or c ~= nil and c.flags.foreign == true) and not reqscript('ai-moods').imports_ours()
    end)
    return ok and yes == true
end

local function flags_usable(f)
    return not (f.forbid or f.garbage_collect or f.rotten or f.trader
        or f.hostile or f.removed or f.dump or f.on_fire or f.encased
        or f.spider_web or f.owned or f.in_building or f.construction)
end
-- (0.106 speed) asked once per distinct set of flags in a report (ai-util
-- by_flags): the stocks and supplies read up to 13 flags of every item
local function usable(item)
    local c = REPORT_CTX
    local U = c and c.util
    if not (U and U.by_flags) then return flags_usable(item.flags) end
    local kept = c.usable_by_flags
    if not kept then kept = {}; c.usable_by_flags = kept end
    return U.by_flags(kept, item.flags, flags_usable)
end

-- (13c) What one report reads more than once is read once: build_state sets
-- REPORT_MEMO for the length of a report; nil outside one (and set so at
-- each run of the script), so an action or a test reads afresh.
REPORT_MEMO = nil

-- (0.105.40 E3) The per-report shared walks: REPORT_CTX for the length of a
-- report (build_state), nil outside one. The table is ai-util's REPORT_CTX
-- too (report_begin there), so the modules' sections (threats, military,
-- health...) share the same walks as the bridge's own. Without ai-util (a
-- test's stub bridge) each call walks afresh, as before.
REPORT_CTX = nil

function report_ctx_begin()
    REPORT_CTX = {walks = {units = 0, items = 0, citizens = 0}}
    local ok, U = pcall(reqscript, 'ai-util')
    if ok and type(U) == 'table' and type(U.report_begin) == 'function' then
        U.report_begin(REPORT_CTX)
        REPORT_CTX.util = U
    end
    return REPORT_CTX
end

function report_ctx_end()
    local c = REPORT_CTX
    REPORT_CTX = nil
    if c and c.util then pcall(c.util.report_end) end
    return c
end

-- dfhack.units.getCitizens(...), once a report for each set of arguments
-- (r6) This and report_units are the bridge's own, not copies of the modules'
-- report_citizens/report_units (those read ai-util's REPORT_CTX): these read
-- the bridge's REPORT_CTX and hand the call to its ai-util (.util: U.citizens,
-- U.units_active), so a test's stub bridge without ai-util walks afresh. Kept.
function report_citizens(...)
    local c = REPORT_CTX
    if c and c.util then return c.util.citizens(...) end
    return dfhack.units.getCitizens(...)
end

-- world.units.active: walked once a report (the same units, same order)
function report_units()
    local c = REPORT_CTX
    if c and c.util then return c.util.units_active() end
    return df.global.world.units.active
end

-- (0.106 speed) The buildings of one type, in the game's order: inside a
-- report from the one walk of ai-util buildings_of, else a walk of its own.
function report_buildings(btype)
    local c = REPORT_CTX
    if c and c.util and c.util.SPEED_ON == true and c.util.buildings_of then return c.util.buildings_of(btype) end
    local out = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == btype then out[#out + 1] = b end
    end
    return out
end

-- (13c) The loose boulders, walked once a report (the stocks, stone_types,
-- stone_use and supplies sections each walked them): usable ones' count and
-- the free ones' (no job holds them), the free stone by inorganic index, and
-- the free items by material ('type:index').
function boulder_census()
    local memo = REPORT_MEMO
    if memo and memo.boulders then return memo.boulders end
    local c = {count = 0, free = 0, free_items = 0, stone = {}, by_mat = {}, stone_job = {}, stone_forbid = {}, loose = {}}
    for _, item in ipairs(df.global.world.items.other.BOULDER) do
        if usable(item) then
            local n = item:getStackSize()
            c.count = c.count + n
            if not item.flags.in_job then
                c.free, c.free_items = c.free + n, c.free_items + 1
                if item.mat_type == 0 then
                    c.stone[item.mat_index] = (c.stone[item.mat_index] or 0) + n
                    table.insert(c.loose, item)
                end
                local key = item:getMaterial() .. ':' .. item:getMaterialIndex()
                c.by_mat[key] = (c.by_mat[key] or 0) + 1
            elseif item.mat_type == 0 then
                -- (item7) taken by a job (a mason's, a hauler's): the quarry's stone in use
                c.stone_job[item.mat_index] = (c.stone_job[item.mat_index] or 0) + item:getStackSize()
            end
        elseif item.flags.forbid and item.mat_type == 0 and not (item.flags.garbage_collect
                or item.flags.removed or item.flags.construction or item.flags.in_building) then
            -- (item7) forbidden stone: a quarry adds nothing the masons may take
            c.stone_forbid[item.mat_index] = (c.stone_forbid[item.mat_index] or 0) + item:getStackSize()
        end
    end
    if memo then memo.boulders = c end
    return c
end

-- (13c) One stock list (a df.items_other_id name) walked once a report:
-- usable items' count, the free ones' count (stack sizes) and free items.
function stock_walk(list_name)
    if list_name == 'BOULDER' then return boulder_census() end
    local memo = REPORT_MEMO
    local w = memo and memo.stock and memo.stock[list_name]
    if w then return w end
    w = {count = 0, free = 0, free_items = 0}
    -- (0.105.151 item13) leather: a trader's or one in a trader's bin is no
    -- fort's either (D, 5 Dec: a mood's "70 leather" were a caravan's goods)
    local skin = list_name == 'SKIN_TANNED'
    for _, item in ipairs(df.global.world.items.other[df.items_other_id[list_name]]) do
        if usable(item) and not (skin and traders_goods(item)) then
            local n = item:getStackSize()
            w.count = w.count + n
            if not item.flags.in_job then w.free, w.free_items = w.free + n, w.free_items + 1 end
        end
    end
    if memo then
        memo.stock = memo.stock or {}
        memo.stock[list_name] = w
    end
    return w
end

-- Is stone `idx` "economic" (plotinfo.economic_stone holds 0/1 numbers, and
-- 0 is truthy in Lua, so the value itself must be checked)?  0.105.33: the
-- stone list tested only `economic[idx]` and so was always empty.
local function stone_is_economic(economic, idx)
    return idx < #economic and economic[idx] ~= nil and economic[idx] ~= 0
        and economic[idx] ~= false
end

-- Stone in stock, for the culture's material picker: the commonest stone
-- types among loose boulders, with their colour (0-1 RGB) and base value.
function get_stone_types()
    local counts = boulder_census().stone
    local colors = df.global.world.raws.descriptors.colors
    local economic = df.global.plotinfo.economic_stone
    local out = {}
    for idx, n in pairs(counts) do
        local mi = dfhack.matinfo.decode(0, idx)
        -- ores and other "economic" stone are kept for their real use
        if mi and mi.material and mi.material.flags.IS_STONE
                and not stone_is_economic(economic, idx) then
            local ci = mi.material.state_color.Solid
            local c = (ci >= 0 and ci < #colors) and colors[ci] or nil
            table.insert(out, {
                token = mi:getToken(), name = txt(mi.material.state_name.Solid), count = n,
                value = mi.material.material_value,
                rgb = c and {c.red, c.green, c.blue} or nil,
            })
        end
    end
    table.sort(out, function(a, b) return a.count > b.count end)
    while #out > 12 do table.remove(out) end
    return out
end

-- Coal: made into coke at the smelter (bituminous coal 9 bars, lignite 5),
-- the smelter's fuel; never for furniture.
FUEL_STONES = {COAL_BITUMINOUS = 'coke_bituminous', LIGNITE = 'coke_lignite'}

-- Stone the masons and crafters may use: loose boulders of non-"economic"
-- stone (DF keeps economic stone, ores, flux and the like, from ordinary
-- jobs unless it's allowed in the stone settings), and the economic stone
-- lying about by kind: {usable = n, economic = {TOKEN = {n, ore, flux}}}.
-- region2 ran out of usable stone in y52 and every stone order stood still.
function get_stone_use()
    local economic = df.global.plotinfo.economic_stone
    local census = boulder_census()
    local counts = census.stone
    local out = {usable = 0, economic = {}, fuel_free = {}, in_job = 0, forbidden = 0}
    -- (item7) ordinary stone held by a job or forbidden, and the newest
    -- quarry's tiles (still to dig, mark dropped, dug): the quarry rule waits
    -- for one to be dug and counted before the next, and stops when the
    -- stone it brings never reaches the masons
    for idx, n in pairs(census.stone_job or {}) do
        if not stone_is_economic(economic, idx) then out.in_job = out.in_job + n end
    end
    for idx, n in pairs(census.stone_forbid or {}) do
        if not stone_is_economic(economic, idx) then out.forbidden = out.forbidden + n end
    end
    pcall(function() out.quarry = reqscript('ai-industry').quarry_status() end)
    pcall(function() out.way = reqscript('ai-builder').quarry_way_status() end)      -- (0.119) the way to new rock
    -- (0.109.5) of the ordinary stone, how much lies where a citizen can walk to, and where the first
    -- others lie (24 Dec: 22 counted for half a year, the masons refused every one)
    local econ_reach = {}               -- (0.111) and of each economic one
    pcall(function()
        local groups = main_walk_groups() or citizen_walk_groups()     -- (0.111) not where one dwarf is cut off
        if not groups then return end
        local n, far = 0, {}
        for _, it in ipairs(census.loose) do
            local x, y, z = dfhack.items.getPosition(it)
            local g = x and dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0
            if groups[g] then econ_reach[it.mat_index] = (econ_reach[it.mat_index] or 0) + it:getStackSize() end
            if not stone_is_economic(economic, it.mat_index) then
                if groups[g] then n = n + it:getStackSize()
                elseif #far < 5 then far[#far + 1] = {x = x, y = y, z = z, group = g} end
            end
        end
        out.reach, out.far = n, #far > 0 and far or nil
    end)
    for idx, n in pairs(counts) do
        local inorg = df.global.world.raws.inorganics.all[idx] or df.global.world.raws.inorganics[idx]
        if inorg then
            local econ = stone_is_economic(economic, idx)
            local fuel = FUEL_STONES[inorg.id] or false
            if not econ and fuel then
                out.fuel_free[inorg.id] = n           -- coal the masons may use: should be coke
            elseif not econ then
                out.usable = out.usable + n
            else
                local ore = #inorg.metal_ore.mat_index > 0
                local flux = false
                pcall(function()
                    for _, rc in ipairs(inorg.material.reaction_class) do
                        local v = type(rc) == 'string' and rc or rc.value
                        if v == 'FLUX' then flux = true end
                    end
                end)
                out.economic[inorg.id] = {n = n, ore = ore or nil, flux = flux or nil, fuel = fuel or nil,
                                          reach = out.reach and (econ_reach[idx] or 0) or nil}
            end
        end
    end
    return out
end

-- (0.87) Petitions: the ones waiting for an answer (plotinfo.petitions,
-- unapproved agreements: residency and citizenship by visitors, temples and
-- guildhalls by groups) and DF's own standing orders that answer residency
-- and citizenship petitions by themselves (the standing orders screen;
-- read before they're ever changed: 0 or 1 each).
PETITION_ORDERS = {'performer', 'scholar', 'monster_hunter', 'mercenary', 'sanctuary', 'citizenship'}

function petition_order_name(k)
    return k == 'citizenship' and 'standing_orders_petition_citizenship' or ('standing_orders_petition_resident_' .. k)
end

-- (0.89) What a location petition asks for: a temple (to a deity or a
-- religion's first deity) or a guildhall (for a profession), its tier (1 a
-- temple or guildhall, 2 a temple complex or grand guildhall) and how many
-- days since it was made (an agreed one lapses after a year).
function location_wish(a)
    local d = a.details[0]
    local L = d.data.Location
    local e = {loc = df.abstract_building_type[L.type] or tostring(L.type), tier = L.tier}
    pcall(function()
        local dt = df.religious_practice_type[L.deity_type]
        if dt == 'WORSHIP_HFID' then e.deity_hf = L.deity_data.Deity
        elseif dt == 'RELIGION_ENID' then
            e.religion = L.deity_data.Religion
            local ent = df.historical_entity.find(L.deity_data.Religion)
            if ent and #ent.relations.deities > 0 then e.deity_hf = ent.relations.deities[0] end
        end
        local hf = e.deity_hf and df.historical_figure.find(e.deity_hf)
        if hf then e.deity = txt(translate_name(hf.name, true)) end
    end)
    pcall(function()
        if e.loc == 'GUILDHALL' and L.profession >= 0 then e.profession = df.profession[L.profession] end
        for _, p in ipairs(a.parties) do                  -- (0.119) whose wish: the guild's own number
            if p.id == L.applicant and #p.entity_ids > 0 then e.by = p.entity_ids[0] end
        end
        if e.loc == 'GUILDHALL' and e.by then             -- (0.119) and how many of the fort's own are in it, now
            local n = 0
            for _, id in ipairs(df.historical_entity.find(e.by).histfig_ids) do
                local hf = df.historical_figure.find(id)
                local u = hf and hf.unit_id >= 0 and df.unit.find(hf.unit_id)
                if u and dfhack.units.isCitizen(u) and not dfhack.units.isDead(u) then n = n + 1 end
            end
            e.members = n
        end
    end)
    pcall(function()
        e.days = math.floor(((df.global.cur_year - d.year) * 403200 + df.global.cur_year_tick - d.year_tick) / 1200)
    end)
    return e
end

function get_petitions()
    local out = {pending = {}, orders = {}}
    -- (r10 p1) Windows: DF's names for the orders (ai-bridge-report-fort)
    pcall(function() out.orders_via, out.orders_why = petition_orders_bind() end)
    pcall(function() out.screen_busy = petitions_screen_busy() end)
    for _, k in ipairs(PETITION_ORDERS) do
        pcall(function() out.orders[k] = df.global[petition_order_name(k)] end)
    end
    pcall(function()
        for _, id in ipairs(df.global.plotinfo.petitions) do
            local a = df.agreement.find(id)
            local d = a and #a.details > 0 and a.details[0] or nil
            if d then
                local e = {id = id, type = df.agreement_details_type[d.type] or tostring(d.type)}
                -- (0.89.1) every waiting petition's age and applicant: the
                -- player's petitions screen showed 2 where the report had 11
                pcall(function()
                    e.days = math.floor(((df.global.cur_year - d.year) * 403200 + df.global.cur_year_tick - d.year_tick) / 1200)
                end)
                pcall(function()
                    local data = d.data[e.type]
                    local party = data and data.applicant
                    for _, pt in ipairs(a.parties) do
                        if pt.id == party then
                            local hfid = #pt.histfig_ids > 0 and pt.histfig_ids[0] or nil
                            local hf = hfid and df.historical_figure.find(hfid)
                            e.applicant = {hf = hfid, entities = #pt.entity_ids}
                            if hf then
                                local u = df.unit.find(hf.unit_id)
                                e.applicant.unit = u and u.id or nil
                                e.applicant.on_map = u and dfhack.units.isActive(u) or false
                                e.applicant.dead = (u and dfhack.units.isDead(u)) or (hf.died_year ~= -1) or nil
                                if u then
                                    e.name = txt(dfhack.units.getReadableName(u))
                                    pcall(function() e.vampire = dfhack.units.isBloodsucker(u) or nil end)
                                end
                            end
                        end
                    end
                    if data and data.end_year ~= nil then e.end_year = data.end_year end
                end)
                if e.type == 'Location' then
                    local okw, w = pcall(location_wish, a)
                    if okw then for k, v in pairs(w) do e[k] = v end end
                end
                pcall(function()
                    local data = d.data[e.type]
                    if data and data.reason ~= nil then e.reason = df.history_event_reason[data.reason] end
                end)
                pcall(function() reqscript('ai-guests').petition(e, a, d) end)      -- (0.112) an artifact asked for, a service
                table.insert(out.pending, e)
            end
        end
    end)
    if #out.pending == 0 then out.pending = nil end
    pcall(function() out.answered = reqscript('ai-guests').answered() end)      -- (0.118) how DF's own orders answered
    -- (0.105.9) DF's residents on the map (unit ids, 200 at most): an agreed
    -- residency petition is seen to work when its applicant shows here
    pcall(function()
        if not dfhack.units.isResident then return end
        local res = {}
        for _, u in ipairs(report_units()) do
            if #res < 200 and dfhack.units.isAlive(u) and dfhack.units.isResident(u)
                    and not dfhack.units.isCitizen(u) then table.insert(res, u.id) end
        end
        out.residents = res
        out.residents_n = #res
    end)
    -- (0.89) location petitions agreed to, not yet fulfilled, under a year old
    pcall(function()
        local site_id = df.global.plotinfo.site_id
        local waiting = {}
        for _, id in ipairs(df.global.plotinfo.petitions) do waiting[id] = true end
        for _, a in ipairs(df.agreement.get_vector()) do
            local d = #a.details > 0 and a.details[0] or nil
            if d and df.agreement_details_type[d.type] == 'Location' and d.data.Location.site == site_id
                    and not waiting[a.id] and not a.flags.petition_not_accepted
                    and not a.flags.convicted_accepted then
                local w = location_wish(a)
                if w.days and w.days < 336 then
                    w.id = a.id
                    out.agreed = out.agreed or {}
                    table.insert(out.agreed, w)
                end
            end
        end
    end)
    return out
end

-- (0.89) The elves' tree quota: DF counts the trees the fort has removed
-- (plotinfo.trees_removed) and the elves mind past the difficulty's cap
-- (plotinfo.main.custom_difficulty.tree_fell_count, a higher one for savage
-- land). elves: an elven civilisation's caravan has come (they set the quota).
function get_diplomacy()
    local out = {}
    pcall(function() out.trees_removed = df.global.plotinfo.trees_removed end)
    pcall(function()
        local d = df.global.plotinfo.main.custom_difficulty
        out.tree_cap, out.tree_cap_savage = d.tree_fell_count, d.tree_fell_count_savage
    end)
    pcall(function()
        for _, c in ipairs(df.global.plotinfo.caravans) do
            local ent = df.historical_entity.find(c.entity)
            local cr = ent and df.creature_raw.find(ent.race)
            if cr and cr.creature_id == 'ELF' then out.elves = true end
        end
    end)
    -- (0.89.1) the fort's civilisation's relations with the other
    -- civilisations (its diplomacy states): elves at peace set a tree quota
    -- whether or not their caravan is on the map now
    pcall(function()
        local civ = df.historical_entity.find(df.global.plotinfo.civ_id)
        out.civs = {}
        for _, st in ipairs(civ.relations.diplomacy.state) do
            local ent = df.historical_entity.find(st.group_id)
            if ent and df.historical_entity_type[ent.type] == 'Civilization' then
                local cr = df.creature_raw.find(ent.race)
                local race = cr and cr.creature_id or '?'
                local rel = df.diplomacy_state_type[st.relation] or tostring(st.relation)
                table.insert(out.civs, {id = ent.id, race = race, relation = rel,
                                        name = txt(translate_name(ent.name, true))})
                if race == 'ELF' and rel ~= 'TotalWar' and rel ~= 'NoContact' then out.elves = true end
            end
        end
        if #out.civs == 0 then out.civs = nil end
    end)
    return out
end

ANNOUNCEMENT_TAIL_ON = true

function get_recent_announcements(n)
    local list = df.global.world.status.announcements
    local size = #list
    local use_tail = ANNOUNCEMENT_TAIL_ON and math.type(n) == 'integer' and n >= 0
    local first = 0
    if use_tail then
        -- Count whole chains from the end, then decode in the old order.
        first = size
        local left = n
        while first > 0 and left > 0 do
            first = first - 1
            if first == 0 or not list[first].flags.continuation then left = left - 1 end
        end
    end
    local merged = {}
    for i = first, size - 1 do
        local r = list[i]
        if r.flags.continuation and #merged > 0 then
            merged[#merged].text = merged[#merged].text .. ' ' .. txt(r.text)
        else
            table.insert(merged, {
                text = txt(r.text),
                type = df.announcement_type[r.type] or tostring(r.type),
                year = r.year,
            })
        end
    end
    if use_tail then return merged end
    local out = {}
    for i = math.max(1, #merged - n + 1), #merged do
        table.insert(out, merged[i])
    end
    return out
end

-- (0.105.119) the meetings, answer_petition, the locations and the stocks: in
-- ai-bridge-report-civic.lua (loaded right after this file)

-- (r6) The local helpers this file's parts (ai-bridge-report-supplies, -fort,
-- -world, loaded after it) use too: the same functions, handed on.
REPORT_PART_LOCALS = {inc = inc, usable = usable, TICKS_PER_DAY = TICKS_PER_DAY}
