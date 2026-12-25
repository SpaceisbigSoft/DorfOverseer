-- ai-overseer-settings: the player's settings for the AI overseer.
--
-- Shared by the in-game panel (gui/ai-overseer) and the bridge (ai-bridge),
-- which hands them to the AI. Saved per fortress in the save file
-- (dfhack.persistent), so each fort keeps its own personality.
--
-- Run on its own, it prints the current settings as one line of JSON.
--@ module = true

local json = require('json')

SETTINGS_KEY = 'ai-overseer/settings'
SETTINGS_VERSION = 2   -- 2 (0.94): Hostility and Hospitality became Outsiders
-- (r10 p3, the player 22 Nov 00:51: every fort makes initial contact, then the
-- AI decides how much contact, raids included) the contact defaults' revision.
-- A save without it (or older) was written when the messenger, the missions'
-- sending and the raids were off by default: the stored settings can't tell
-- the player's own "off" from the old default, so those values (send_messenger
-- false, send_missions false, raid_policy 'off', missions 'rescue') read as the
-- new defaults once; anything else the save holds is kept. From then on the
-- save carries contact_rev and the player's choice is kept as it is.
CONTACT_REV = 1
TRAIT_MIN, TRAIT_MAX, TRAIT_STEP = -100, 100, 10
PRESET_DIR = dfhack.getDFPath() .. '/dfhack-config/ai-overseer/presets'

-- Each trait: id, name, what -100 and +100 mean. Grouped by tab.
TRAIT_GROUPS = {
    {name = 'Temperament', traits = {
        {id = 'caution', name = 'Caution',
         low = 'Bold, accepts big risks', high = 'Careful: plays safe, a second stairwell'},
        {id = 'outsiders', name = 'Outsiders',
         low = 'Closed: no residents, no new citizens', high = 'Welcoming: guests, residents, a bigger tavern'},
        {id = 'greed', name = 'Greed',
         low = 'Generous: pays well, sets gems into goods', high = 'Grasping: hard bargains, gems hoarded'},
        {id = 'piety', name = 'Piety',
         low = 'Ignores religion', high = 'Devout: temples and shrines'},
        {id = 'industriousness', name = 'Industry',
         low = 'Leisurely: leaves stone where it lies', high = 'Driven: busy, tidy, polished'},
        {id = 'craftsmanship', name = 'Craft',
         low = 'Practical: quantity over quality', high = 'Masterwork: fine materials, fine work'},
        {id = 'justice', name = 'Justice',
         low = 'Lenient: no jail', high = 'Harsh: an early, big jail'},
    }},
    {name = 'Construction', traits = {
        {id = 'surface', name = 'Surface vs underground',
         low = 'Underground: few woodcutters', high = 'Surface: a keep, more woodcutters'},
        {id = 'size', name = 'Room size',
         low = 'Small rooms (2x2)', high = 'Large rooms (4x4)'},
        {id = 'spacing', name = 'Spacing',
         low = 'Tightly packed, new halls hug the fort', high = 'Spread far apart, long halls between'},
        {id = 'verticality', name = 'Depth',
         low = 'Wide and flat', high = 'Deep: tall stacks of levels'},
        {id = 'grandeur', name = 'Grandeur',
         low = 'Rough rock is fine', high = 'Smoothed, engraved, statues everywhere'},
        {id = 'fortification', name = 'Fortification',
         low = 'Open layout', high = 'Walls, moats, drawbridges, traps'},
        {id = 'mining', name = 'Mining ambition',
         low = 'Only what it needs, metal by trade', high = 'Big veins and quarries'},
        {id = 'engineering', name = 'Engineering',
         low = 'Simple: a cistern late or never', high = 'Mechanical: traps, spare mechanisms, early cistern'},
    }},
    {name = 'Economy', traits = {
        {id = 'trade', name = 'Trade focus',
         low = 'Keep the surplus (self-sufficient)', high = 'Trade the surplus away (trading hub)'},
        {id = 'stockpile', name = 'Reserves',
         low = 'Lives hand to mouth', high = 'Large reserves of everything'},
        {id = 'agriculture', name = 'Farming',
         low = 'Hunt and gather', high = 'Big farms'},
        {id = 'husbandry', name = 'Animals',
         low = 'Few animals', high = 'Large herds'},
    }},
    {name = 'Society', traits = {
        {id = 'militarism', name = 'Militarism',
         low = 'Small army: 5% soldiers (Extreme: down to none)', high = 'Large army: 40% (Extreme: up to 90%)'},
        {id = 'growth', name = 'Growth',
         low = 'Low: about 25 dwarves (Extreme: dwarves slowly sent away)',
         high = 'High: about 250 (Extreme: up to no cap); 0 = about 100'},
        {id = 'welfare', name = 'Welfare',
         low = 'Ignore happiness', high = 'Pamper the dwarves'},
        {id = 'deference', name = 'Noble deference',
         low = 'Ignore nobles: no mandates, no rooms', high = 'Indulge them: every room, suites early'},
    }},
}

TRAITS_BY_ID = {}
for _, group in ipairs(TRAIT_GROUPS) do
    for _, t in ipairs(group.traits) do
        t.group = group.name
        TRAITS_BY_ID[t.id] = t
    end
end

-- The AI's two sliders (the AI & tokens tab), -100..100 like the traits, with
-- Extreme doubling them. Not traits: they set how the strategist works, not
-- what the fort is like. Their words: Very rare / Rare / Normal / Often / Very often.
AI_SLIDERS = {
    {id = 'ai_frequency', name = 'How often it reviews', group = 'AI & tokens',
     low = 'Rare', high = 'Often', xlow = 'Very rare', xhigh = 'Very often',
     words = {'Very rare', 'Rare', 'Normal', 'Often', 'Very often'}},
    {id = 'ai_effort', name = 'How long it thinks', group = 'AI & tokens',
     low = 'Short', high = 'Long', xlow = 'Very short', xhigh = 'Very long',
     words = {'Very short', 'Short', 'Normal', 'Long', 'Very long'}},
}
AI_SLIDERS_BY_ID = {}
for _, a in ipairs(AI_SLIDERS) do AI_SLIDERS_BY_ID[a.id] = a end
STORY_TOKENS = 1000   -- about what one AI-written season story costs (brain/storyteller.py)
REAL_DAY_CAP_OPTIONS = {0, 100000, 250000, 500000, 1000000, 2000000} -- 0 = no cap

-- One of the 5 words for an effective value (-200..200).
function slider_word(def, v)
    local i = v <= -150 and 1 or v <= -50 and 2 or v < 50 and 3 or v < 150 and 4 or 5
    return def.words[i]
end

-- What the two sliders mean, in numbers (the same formula as brain/tokens.py
-- ai_plan; tests/test_strategist.py checks they agree). f, e: effective values.
function ai_plan(f, e)
    local interval = math.max(1, math.floor(14 * 2 ^ (-f / 100) + 0.5))
    local events = 2 ^ (f / 100)
    local think_r = (e * 20 >= 1024) and math.floor(e * 20) or 0
    local think_e = (e * 30 >= 1024) and math.floor(e * 30) or 0
    local base = math.floor(3100 * 2 ^ (e / 200))
    local est_r, est_e = base + think_r, base + think_e
    local routine_year, events_year = 336 / interval, 12 * events
    return {
        interval_days = interval, events_per_month = events,
        model_routine = e >= 100 and 'large' or 'small',
        model_events = e <= -100 and 'small' or (e >= 200 and 'top' or 'large'),
        thinking_routine = think_r, thinking_events = think_e,
        est_routine = est_r, est_event = est_e,
        reviews_per_year = math.floor(routine_year + events_year + 0.5),
        tokens_per_year = math.floor(routine_year * est_r + events_year * est_e),
    }
end

-- How much the AI may do on its own (the overseer must also be started with
-- --autopilot before it acts at all):
--   advisor:   only suggests (shown in the on-screen panel)
--   copilot:   routine actions on its own; asks you before big moves
--   autopilot: does everything on its own
MODES = {'advisor', 'copilot', 'autopilot'}
MODE_NAMES = {advisor = 'Advisor (suggests only)', copilot = 'Co-pilot (asks before big moves)',
              autopilot = 'Autopilot (does everything)'}

-- What the planner may build and do on its own (the Rules tab).
MEMORIAL_PACES = {'every', 'season', 'year', 'never'}
MEMORIAL_PACE_NAMES = {every = 'one for every slain beast', season = 'at most one per season',
                       year = 'at most one per year', never = 'never'}
ATTACK_POLICIES = {'ordinary', 'all', 'never'}
-- (0.88) the alert icons down the left of the screen: which the AI clears
CLEAR_ALERTS = {'quiet', 'all', 'none'}
-- (0.104.88) the camera director (lua/ai-camera.lua), while the keeper runs unattended
CAMERA_MODES = {'on', 'tour', 'off'}
CAMERA_NAMES = {on = 'follows what happens, tours between', tour = 'tours the fort only', off = 'off (the view is yours)'}
-- (0.104.90) how long the camera stays at each place
CAMERA_PACES = {'normal', 'slow', 'fast'}
CAMERA_PACE_NAMES = {normal = 'normal (20-40 s a place)', slow = 'slow (longer at each place)', fast = 'fast (shorter stops)'}
-- (0.105.0) what the AI answers when a civilisation asks the fort for tribute
TRIBUTE_CHOICES = {'small', 'pay', 'refuse'}
-- (0.105.48 r2) 'small' refuses every tribute until the sum asked can be read
-- (ai-diplomacy TRIBUTE_SUM_KNOWN: DF gives a topic index, not a sum)
TRIBUTE_NAMES = {small = "refuse (sum not known yet)", pay = 'always pay', refuse = 'always refuse'}
-- (0.105.41, item 8) what the AI answers when a civilisation's diplomat
-- proposes peace (DF gives the fort no way to offer it): the AI decides
-- (the default: yes from a civ that has besieged the fort twice or more and
-- that the fort hasn't attacked; Militarism and Caution move the bar),
-- always accept, always refuse
PEACE_CHOICES = {'ai', 'accept', 'refuse'}
PEACE_NAMES = {ai = 'AI decides', accept = 'always accept', refuse = 'always refuse'}
PEACE_HELP = 'AI: after 2+ sieges, not if we raided them'
CLEAR_ALERTS_NAMES = {quiet = 'old ones; dangers kept a week', all = 'all once a day old', none = 'none (yours)'}
ATTACK_POLICY_NAMES = {ordinary = 'ordinary enemies, not great beasts', all = 'everything that can reach us',
                       never = 'never (alert and gate only)'}
-- (0.105.0) round 3: what becomes of invaders caught in cages. (item6) kill:
-- invaders and thieves to the AI's pit (brain/planner_captives.py); release
-- can't be done safely through DFHack: said, and the prisoners kept
PRISONER_CHOICES = {'keep', 'release', 'kill'}
PRISONER_NAMES = {keep = 'keep them caged', release = 'release (not possible: kept caged)',
                  kill = 'put to death in the AI pit'}
-- (0.105.27) forbidden items and junk: what the AI does with them. Each level
-- does everything the ones before it do: store (unforbid what is useful),
-- melt (and mark surplus metal for melting), dump (and junk to a garbage
-- dump), destroy (and DFHack removes what piles up in the dump)
DISPOSAL_CHOICES = {'store', 'melt', 'dump', 'destroy'}
DISPOSAL_NAMES = {store = 'store what is useful', melt = 'store, melt surplus metal',
                  dump = 'store, melt, dump the junk', destroy = 'all, and empty a full dump'}
-- (v35 fix) a cavern well into an unfound cavern: the AI decides (the
-- default), always, or never. Old saves' true is always, false the AI decides.
OPEN_CAVERNS_CHOICES = {'ai', 'always', 'never'}
OPEN_CAVERNS_NAMES = {ai = 'AI decides', always = 'Always', never = 'Never'}
function open_caverns_choice(v)
    if v == true then return 'always' end
    if v == false or v == nil then return 'ai' end
    for _, o in ipairs(OPEN_CAVERNS_CHOICES) do if o == v then return v end end
    return 'ai'
end
-- (D0, the Design track) who designs how the fort looks (the AI & tokens tab):
--   scripts:   the layout library and the customs, as before
--   guided:    a design language for the fort (from rules, or the AI with --ai)
--   architect: guided, plus landmarks now and then (library ones without --ai)
-- A new fort starts at Guided (DESIGN_NEW, the decision of 11 Nov); a save
-- whose settings carry no design (every fort started before) reads Scripts,
-- as does an unknown value. Presets don't set it, but (0.105.47, D1) the
-- keeper's --preset (apply_preset by 'keeper') takes a Scripts fort to Guided:
-- the six test forts were founded before the setting and read Scripts.
DESIGN_MODES = {'scripts', 'guided', 'architect'}
DESIGN_NAMES = {scripts = 'Scripts', guided = 'Guided', architect = 'Architect'}
DESIGN_WORDS = {
    scripts = 'the layout library builds as it always has; no design language',
    guided = 'a design language for the fort: hall shapes, motifs, stone, names; a library landmark now and then',
    architect = 'Guided, plus a landmark now and then (library ones without --ai)',
}
DESIGN_TOKENS = 'Guided ~4k tokens an era; Architect ~5-15k a landmark; none without --ai'
DESIGN_DEFAULT = 'scripts'    -- what a missing or unknown value reads as
DESIGN_NEW = 'guided'         -- what a new fort starts with (defaults())
-- (D0) how often an Architect fort starts a landmark (the Rules tab)
LANDMARK_PACES = {'season', 'year', 'never'}
LANDMARK_PACE_NAMES = {season = 'one a season', year = 'one a year', never = 'never'}
-- (0.105.39, 13b) missions the AI may send out (the Army tab). Each level
-- takes in the ones before it: rescue (a kidnapped citizen rescued, a stolen
-- artifact recovered), explore (and ruins explored), all (and raids, pillage,
-- tribute demanded, conquest: these can start a war). Off: none.
MISSION_CHOICES = {'off', 'rescue', 'explore', 'all'}
MISSION_NAMES = {off = 'none', rescue = 'rescue and recover', explore = 'rescue, recover, explore',
                 all = 'all, raids too (war)'}
MISSION_GOALS = {off = {}, rescue = {'rescue', 'recover_artifact'},
                 explore = {'rescue', 'recover_artifact', 'explore'},
                 all = {'rescue', 'recover_artifact', 'explore', 'raid', 'pillage', 'tribute', 'conquer'}}
MISSION_HELP = 'rescue: citizens, artifacts; explore: + ruins; all: + raids, pillage, tribute, conquest (war)'
-- (0.105.40, 13e) world cleanup (lua/ai-cleanup.lua, brain/planner_cleanup.py):
-- what no dwarf can clean up, taken off the map past the AI's thresholds.
-- off: nothing; safe (the default): spatter, old dead-unit records, and of
-- the items no citizen has reached for a year only the low-value kinds
-- (remains, body parts, unnamed corpses, vermin, rotten things, cloth and
-- clothing worn to rags); full: lost items of any kind too, and hostile or
-- wild creatures no citizen can reach for a season. Never artifacts, named,
-- owned, stored or the player's things, nothing on an unexplored tile or
-- behind the AI's own cavern seal; never citizens, pets, visitors,
-- prisoners or historical figures.
WORLD_CLEANUP_CHOICES = {'off', 'safe', 'full'}
WORLD_CLEANUP_NAMES = {off = 'off', safe = 'safe: spatter, dead, lost junk',
                       full = 'full: + lost goods, foes'}
-- (0.105.45) hunting threats the squads can beat (brain/planner_hunt.py): off;
-- small (thieves, ambushes near workers, wounded visitors); ai (the default:
-- forgotten beasts, titans and megabeasts too, by Militarism and Caution).
-- A reserve always stays home, and a hunt going badly is called back
HUNT_CHOICES = {'off', 'small', 'ai'}
HUNT_NAMES = {off = 'off', small = 'thieves, ambushes', ai = 'AI decides (beasts too)'}
-- (layout B) how new levels are placed: hallway (the default, new and running forts alike: on each floor
-- a 3-wide main hall from the central stair, rooms and workshops in rows along it; lua/ai-floorplan.lua),
-- classic (each level on its own near a stair, as up to 0.105.54)
FLOOR_LAYOUT_CHOICES = {'hallway', 'classic'}
FLOOR_LAYOUT_NAMES = {hallway = 'along a main hall on each floor', classic = 'each on its own (classic)'}
-- (0.105.47, J17) raids (brain/planner_raids.py), inside `missions` = all:
-- ai (the default: by the sliders: high Militarism aggressive, else
-- reactive, very low Militarism only sure wins); aggressive (any civ's site
-- but the fort's friends: its own civ, traders, allies, a peace pending);
-- reactive (only a civ that attacked the fort, or a hostile camp setting up
-- close by); off (no raid, pillage, tribute demand or conquest at all)
RAID_POLICY_CHOICES = {'ai', 'aggressive', 'reactive', 'off'}
RAID_POLICY_NAMES = {ai = 'AI decides (sliders)', aggressive = 'aggressive', reactive = 'strike back only',
                     off = 'never'}
-- (0.105.27) the cycles set_rules may set from outside the window (key -> choices)
RULE_CHOICES = {disposal = DISPOSAL_CHOICES, open_caverns = OPEN_CAVERNS_CHOICES,
                design = DESIGN_MODES, landmark_pace = LANDMARK_PACES,    -- (D0)
                missions = MISSION_CHOICES,                               -- (0.105.39)
                peace = PEACE_CHOICES,                                    -- (0.105.41, item 8)
                hunt = HUNT_CHOICES,                                      -- (0.105.45)
                raid_policy = RAID_POLICY_CHOICES,                        -- (0.105.47, J17)
                floor_layout = FLOOR_LAYOUT_CHOICES,                      -- (layout B)
                world_cleanup = WORLD_CLEANUP_CHOICES}                    -- (0.105.40)
GEAR_WEAPONS = {'axe', 'spear', 'mace'}
GEAR_WEAPON_NAMES = {axe = 'battle axes', spear = 'spears', mace = 'maces'}
OPTIONAL_LEVELS = {
    {id = 'tombs', name = 'Tombs (coffins for the dead)'},
    {id = 'hospital', name = 'Hospital'},
    {id = 'tavern', name = 'Tavern'},
    {id = 'library', name = 'Library'},
    {id = 'barracks', name = 'Barracks (militant forts)'},
    {id = 'archery', name = 'Archery range (crossbow squads)'},
    {id = 'garden', name = 'Statue gardens (in good times)'},
    {id = 'jail', name = 'Jail (cells for the sheriff)'},
    {id = 'temple', name = 'Temple (devout forts)'},
}

-- What the fort works toward:
--   expand:   grow toward the Growth target (bedrooms ahead of migrants,
--             new halls)
--   maintain: hold the population where it is (no new migrants) and keep
--             everything running; no new prestige halls
FORT_GOALS = {'expand', 'maintain'}
FORT_GOAL_NAMES = {expand = 'Expand toward the Growth target', maintain = 'Maintain: keep it as it is'}

-- The population the Growth slider stands for (same numbers as the planner,
-- brain/planner.py growth_mode), from the effective value (Extreme doubles it,
-- as on every slider since 0.94): 25 at -100, 100 at 0, 250 at +100, rising
-- past +100 to no cap at +200; past -100 no newcomers, and every
-- SHRINK_DAYS * 100/(|v|-100) in-game days one dwarf is sent away.
GROWTH_POINTS = {low = 25, average = 100, high = 250}
SHRINK_DAYS = 28

function growth_target(t)
    local v = effective(t)
    local p = GROWTH_POINTS
    if v >= 200 or v < -100 then return nil end
    if v > 100 then return math.floor(p.high * 4 ^ ((v - 100) / 100) + 0.5) end
    local edge = v >= 0 and p.high or p.low
    return math.floor(p.average + (edge - p.average) * math.abs(v) / 100 + 0.5)
end

function growth_text(t)
    local v = effective(t)
    if v >= 200 then return 'no population cap' end
    if v < -100 then
        return ('shrinking: one dwarf sent away every %d days'):format(math.floor(SHRINK_DAYS * 100 / (math.abs(v) - 100) + 0.5))
    end
    return ('target: about %d dwarves'):format(growth_target(t))
end

function defaults()
    local traits = {}
    for id in pairs(TRAITS_BY_ID) do
        traits[id] = {value = 0, extreme = false}
    end
    return {
        version = SETTINGS_VERSION,
        traits = traits,
        ai_sliders = {ai_frequency = {value = 0, extreme = false},
                      ai_effort = {value = 0, extreme = false}},
        real_day_token_cap = 0,
        mode = 'autopilot',
        save_before_projects = false,
        memorial_pace = 'season',
        design = DESIGN_NEW,       -- (D0) who designs the look (DESIGN_MODES); an old save reads scripts
        landmark_pace = 'season',  -- (D0) landmarks at Guided and Architect (LANDMARK_PACES; 0.105.47: Guided too)
        levels = (function()
            local out = {}
            for _, l in ipairs(OPTIONAL_LEVELS) do out[l.id] = true end
            return out
        end)(),
        order_supplies = true,     -- containers, bags, hospital supplies
        mood_workshops = true,     -- build the workshop a strange mood needs
        attack_policy = 'ordinary',
        fill_squads = true,
        train_squads = true,
        appoint_nobles = true,     -- appoint the manager, bookkeeper, broker, chief medical dwarf
        gate_lever = true,
        make_gear = true,
        gear_weapon = 'axe',
        engrave_slabs = true,      -- DFHack autoslab for ghosts, and blank slabs for it
        import_smelting = true,    -- DFHack's smelting orders when metal runs low
        alert_shelter = true,      -- make an "AI shelter" burrow for the civilian alert
        pasture_animals = true,    -- put grazing animals into an existing pasture
        build_gate_doors = true,   -- doors across an entrance that has nothing to close it
        fortify_entrances = true,  -- wall wide entrances down to a gate in the fort's own style
        fort_goal = 'expand',
        set_pop_cap = true,        -- set DF's population cap from Growth / Maintain
        ai_chronicle = false,
        give_trinkets = true,      -- a free trinket for dwarves who badly want something to own
        water_works = true,        -- cisterns and other water works the AI decides on
        accept_visitors = true,    -- (0.87) let useful visitors stay (DF's petition standing orders)
        clear_alerts = 'quiet',    -- (0.88) the alert icons the AI clears (CLEAR_ALERTS)
        camera = 'on',             -- (0.104.88) the camera director, when the keeper runs unattended (CAMERA_MODES)
        camera_pace = 'normal',    -- (0.104.90) how long it stays at each place (CAMERA_PACES)
        answer_locations = true,   -- (0.89) agree to and build the temples and guildhalls petitions ask for
        hospital_burrow = true,    -- (0.104.168) keep the wounded in the "AI hospital" burrow (off: all let out)
        syndrome_care = true,      -- (0.105.41, item 11) contact-syndrome carriers kept in the hospital burrow, the material cleaned off
        calm_burrow = true,        -- (0.104.169) a dwarf in a tantrum kept in a free bedroom till calm (off: all let out)
        fight_watch = true,        -- (item1) a fight among citizens capped at a brawl and broken up in the game
        end_tantrums = true,       -- (item3) a tantrum that attacks a citizen ended in the game
        spare_beatings = true,     -- (R29 W8) DF's beating of a convict spared by the fight watcher (off: DF's own)
        prisoners = 'keep',        -- (0.105.0) caged invaders: keep | release | kill (PRISONER_CHOICES)
        moon_cells = true,         -- (0.105.0) werebeast citizens locked in a cell round the full moon
        seal_caverns = true,       -- (0.105.0) the way down locked while a beast the squads can't take is in a cavern
        cavern_way = true,         -- (item3) one guarded way onto the first cavern's floor, its gate opened for a job
        tribute = 'small',         -- (0.105.0) tribute a civilisation asks (TRIBUTE_CHOICES)
        peace = 'ai',              -- (0.105.41, item 8) a peace proposal answered (PEACE_CHOICES)
        make_contact = true,       -- (0.105.0, 13b) a messenger appointed and sent to sites not in contact
        -- (0.105.24, 13b) the messenger actually sent, by the AI driving DF's World
        -- screen (lua/ai-mission-send.lua): off by default until its last steps
        -- are recorded; off, the AI only names the site for the player to send.
        -- (0.105.47) every step recorded 14 Nov: on, the AI sends it end to end.
        -- (r10 p3, the player 22 Nov) on by default: every fort makes initial
        -- contact, then contact goes by its character (brain/planner_contact.py);
        -- off: never sent (the AI names the site for you)
        send_messenger = true,
        -- (0.105.39, 13b) missions sent out (MISSION_CHOICES). (r10 p3) 'all' by
        -- default: the raid policy (raid_policy, the sliders) decides the raids;
        -- 'rescue' / 'explore' / 'off' are the player's limits
        missions = 'all',
        -- (0.105.39) the World screen driven to send a mission. (r10 p3) on by
        -- default; off: the AI names the target and the squads for you
        send_missions = true,
        contact_rev = CONTACT_REV,     -- (r10 p3) see CONTACT_REV
        -- (0.105.24) after an artifact heist (or a visitor killing a citizen) the
        -- tavern, temples and library shut to visitors a while; off: never (a lockout lifted)
        heist_lockout = true,
        -- (0.105.24) the same locations shut to visitors a while when the mayor's
        -- meetings are mostly with visitors and citizens go unheard
        shut_to_visitors = true,
        -- (0.105.30) construction: the surface hall, gate wings, soil floors and their
        -- blocks (brain/planner_construct.py); off: none of these is started
        construct = true,
        -- (item 12) the fort's artifacts (made since the AI came) shown on pedestals
        -- in the AI's own rooms behind doors (lua/ai-artifacts.lua); off: left in store
        display_artifacts = true,
        -- (0.105.27) forbidden items and junk (DISPOSAL_CHOICES); items forbidden
        -- for no reason the game gives count as the player's and are left alone
        -- unless disposal_player_items; keep_enemy_gear: invaders' gear never melted
        disposal = 'destroy',
        disposal_player_items = false,
        keep_enemy_gear = false,
        -- (item10) cavern trees felled while wood is short and the caverns' ways in
        -- are watched (brain/planner_forestry.py); off: the woodcutters stay out of them
        cavern_logging = true,
        -- (0.105.40, 13e) world cleanup for the game's speed (WORLD_CLEANUP_CHOICES)
        world_cleanup = 'safe',
        hunt = 'ai',               -- (0.105.45) hunting (HUNT_CHOICES)
        floor_layout = 'hallway',  -- (layout B) how new levels are placed (FLOOR_LAYOUT_CHOICES)
        -- (0.105.47, J17) raids by the sliders (RAID_POLICY_CHOICES); (0.105.48, K9)
        -- 'off' by default until watched live; (r10 p3, the player 22 Nov) 'ai' by
        -- default: the fort's character decides (brain/planner_raids.py); 'off': never
        raid_policy = 'ai',
        -- (0.105.41, 13e) traffic zones on the AI's own finished levels: high on its
        -- stairs and corridors, low on its rooms and fields (lua/ai-traffic.lua)
        traffic = true,
        -- (0.105.0) water works: a moat from the river (only where one is found), magma workshops, a muddied farm level
        moat = true, magma_workshops = true, irrigation = true,
        -- (0.105.41, item 7) spilt magma that cooled: the walls it left where the
        -- dwarves walk (obsidian) dug out (lua/ai-hazards.lua magma_reclaim; never
        -- one beside liquid); off: the paths are only opened again
        magma_reclaim = true,
        -- (0.105.4 review) a cavern well may break into a cavern layer the dwarves
        -- haven't found yet (the first breach brings forgotten beasts). (v35 fix)
        -- 'ai' (the default): the AI decides, only when the fort is short of
        -- water and has armed soldiers for what comes out; 'always'; 'never'
        open_caverns = 'ai',
        squads_shelter = true,     -- (0.105.0) while the AI hides from a great danger, the squads wait in the shelter
                                   -- (0.105.45) ...now between the threat and the shelter (a choke, else the barracks)
        -- (0.105.41, item 2) the AI's feeder piles linked to the AI's own workshops (lua/ai-pile-links.lua)
        link_feeders = true,
        -- (0.105.45) a great beast sealed in a cavern lured into a pocket behind a cavern
        -- door and caught in cage traps or shut in (lua/ai-lure.lua, brain/planner_lure.py)
        lure_beasts = true,
        -- (item5) siege works and the field guard (lua/ai-siege.lua, brain/planner_siege.py):
        -- ballistae at the gates (only with Fortification or Engineering high), crossbows
        -- posted behind fortifications in a siege, a squad out to a caravan under attack,
        -- dangerous wild animals near the dwarves outside hunted
        siege_engines = true, archer_posts = true, caravan_guard = true, wildlife_hunts = true,
        -- (0.105.45) kill zones at the gates and cavern openings (lua/ai-killzone.lua,
        -- brain/planner_killzone.py): traps in the narrow way in, a drawbridge over a drop
        killzones = true,
        -- (0.105.47) a training-only squad for the civilians who badly want to fight,
        -- at high Welfare even at low Militarism (lua/ai-training-squad.lua, brain/planner_training.py)
        training_squad = true,
        -- (0.105.46, I4) a fallen fort DF sends no migrants to: the AI calls a wave
        -- (DFHack's force Migrants; lua/ai-recovery.lua, brain/planner_recovery.py)
        call_migrants = true,
        -- (0.105.48) Verticality's stair through a cavern layer (brain/planner_descent.py):
        -- off by default until it is seen to work (the audit: no hatch, maybe unbuildable
        -- in cavern air); no preset turns it on
        deep_descent = false,
        -- (0.105.40b) raw adamantine mined: kept for a sealed breach plan that
        -- isn't built yet. On or off, the dig guard (ai-util dig_forbidden)
        -- leaves adamantine, the spire and the underworld alone
        mine_adamantine = false,
        -- (0.105.41, item 4) a hunter or two through the work detail while no danger is
        -- about (off: the AI's own hunters called in); farm plots on a cavern's soil
        -- near the fort's way in while no beast is in the caverns
        hunting = true, cavern_farms = true,
        expel_vampires = true,     -- a vampire found among the citizens is sent away      -- with --ai: a short AI-written story of each season (costs tokens)
        -- "Wipe what the AI learned" (Culture tab, Shift-V): each press adds 1;
        -- the overseer wipes when it sees the number go up
        wipe_learned = 0,          -- this fort only
        wipe_learned_all = 0,      -- this fort and the lessons shared by all your forts
    }
end

local function clamp_trait(v)
    v = math.tointeger(tonumber(v)) or 0
    return math.max(TRAIT_MIN, math.min(TRAIT_MAX, v))
end

local function one_of(v, options, default)
    for _, o in ipairs(options) do
        if o == v then return v end
    end
    return default
end

-- Repair whatever was loaded (old versions, hand edits, missing traits).
function sanitize(s)
    local d = defaults()
    if type(s) ~= 'table' then d.design = DESIGN_DEFAULT; return d end
    local out = d
    if type(s.traits) == 'table' then
        for id in pairs(TRAITS_BY_ID) do
            local t = s.traits[id]
            if type(t) == 'table' then
                out.traits[id] = {value = clamp_trait(t.value), extreme = t.extreme == true}
            end
        end
        -- (0.94) an older save: Hospitality minus Hostility, halved, becomes Outsiders
        if type(s.traits.outsiders) ~= 'table'
                and (type(s.traits.hostility) == 'table' or type(s.traits.hospitality) == 'table') then
            local function eff(t) return type(t) == 'table' and effective({value = clamp_trait(t.value), extreme = t.extreme == true}) or 0 end
            local v = (eff(s.traits.hospitality) - eff(s.traits.hostility)) / 2
            local extreme = math.abs(v) > TRAIT_MAX
            local slider = extreme and v / 2 or v
            out.traits.outsiders = {value = clamp_trait(math.floor(slider / 10 + 0.5) * 10), extreme = extreme}
        end
    end
    if type(s.ai_sliders) == 'table' then
        for _, a in ipairs(AI_SLIDERS) do
            local t = s.ai_sliders[a.id]
            if type(t) == 'table' then
                out.ai_sliders[a.id] = {value = clamp_trait(t.value), extreme = t.extreme == true}
            end
        end
    elseif tonumber(s.activity) then
        -- a save from before the two sliders: its activity % (50 = Normal,
        -- 100 = twice as often, 10 = about Very rare) becomes How often
        local v = 100 * math.log(math.max(10, math.min(100, tonumber(s.activity))) / 50, 2)
        local extreme = math.abs(v) > 100
        local slider = extreme and v / 2 or v
        out.ai_sliders.ai_frequency = {value = clamp_trait(math.floor(slider / 10 + 0.5) * 10), extreme = extreme}
    end
    out.real_day_token_cap = one_of(math.tointeger(tonumber(s.real_day_token_cap)),
        REAL_DAY_CAP_OPTIONS, d.real_day_token_cap)
    out.mode = one_of(s.mode, MODES, d.mode)
    out.save_before_projects = s.save_before_projects == true
    out.memorial_pace = one_of(s.memorial_pace, MEMORIAL_PACES, d.memorial_pace)
    -- (D0) a save without them (or a bad value): Scripts, one a season
    out.design = one_of(s.design, DESIGN_MODES, DESIGN_DEFAULT)
    out.landmark_pace = one_of(s.landmark_pace, LANDMARK_PACES, d.landmark_pace)
    if type(s.levels) == 'table' then
        for _, l in ipairs(OPTIONAL_LEVELS) do
            if s.levels[l.id] ~= nil then out.levels[l.id] = s.levels[l.id] == true end
        end
    end
    if s.order_supplies ~= nil then out.order_supplies = s.order_supplies == true end
    if s.mood_workshops ~= nil then out.mood_workshops = s.mood_workshops == true end
    out.attack_policy = one_of(s.attack_policy, ATTACK_POLICIES, d.attack_policy)
    out.fort_goal = one_of(s.fort_goal, FORT_GOALS, d.fort_goal)
    out.clear_alerts = one_of(s.clear_alerts, CLEAR_ALERTS, d.clear_alerts)
    out.tribute = one_of(s.tribute, TRIBUTE_CHOICES, d.tribute)      -- (0.105.0)
    out.peace = one_of(s.peace, PEACE_CHOICES, d.peace)              -- (0.105.41, item 8)
    out.camera = one_of(s.camera, CAMERA_MODES, d.camera)
    out.camera_pace = one_of(s.camera_pace, CAMERA_PACES, d.camera_pace)
    for _, k in ipairs({'fill_squads', 'train_squads', 'appoint_nobles', 'gate_lever', 'make_gear', 'engrave_slabs',
                        'import_smelting', 'alert_shelter', 'pasture_animals', 'build_gate_doors',
                        'fortify_entrances', 'set_pop_cap', 'ai_chronicle', 'give_trinkets', 'water_works', 'expel_vampires', 'accept_visitors', 'answer_locations',
                        'hospital_burrow',          -- (0.104.168) the hospital burrow's switch
                        'syndrome_care',            -- (0.105.41, item 11) syndrome carriers kept apart, cleaned
                        'calm_burrow',              -- (0.104.169) the calm-down burrows' switch
                        'fight_watch',              -- (item1) the in-game fight watcher's switch
                        'end_tantrums',             -- (item3) a tantrum that attacks a citizen ended
                        'spare_beatings',           -- (R29 W8) DF's beatings of convicts spared
                        'moon_cells', 'seal_caverns',   -- (0.105.0) round 3's switches
                        'cavern_way',               -- (item3) the guarded cavern way
                        'make_contact',             -- (0.105.0) the messenger and Make contact
                        'send_messenger',           -- (0.105.24) the World screen driven to send it
                        'send_missions',            -- (0.105.39) ... and a mission
                        'heist_lockout', 'shut_to_visitors',   -- (0.105.24) locations shut to visitors a while
                        'construct',                -- (0.105.30) building above ground (hall, wings, floors)
                        'display_artifacts',        -- (item 12) artifacts shown in the AI's rooms
                        'moat', 'magma_workshops', 'irrigation',   -- (0.105.0) the water works' switches
                        'magma_reclaim',            -- (0.105.41, item 7) cooled magma's walls dug out
                        'disposal_player_items', 'keep_enemy_gear',   -- (0.105.27) disposal
                        'cavern_logging',           -- (item10) cavern trees felled when safe
                        'squads_shelter',           -- (0.105.0) the squads hide in the shelter too
                        'link_feeders',             -- (0.105.41, item 2) feeder piles linked to their workshops
                        'lure_beasts',              -- (0.105.45) a sealed beast lured into a pocket
                        'hunting', 'cavern_farms',  -- (0.105.41, item 4) provisions
                        'siege_engines', 'archer_posts', 'caravan_guard', 'wildlife_hunts',   -- (item5)
                        'killzones',                -- (0.105.45) kill zones at the gates and cavern openings
                        'training_squad',           -- (0.105.47) a training-only squad for the keen
                        'call_migrants',            -- (0.105.46, I4) a migrant wave called to a fallen fort
                        'deep_descent',             -- (0.105.48) the stair through a cavern layer (off)
                        'mine_adamantine',          -- (0.105.40b) reserved: still refused (not built yet)
                        'traffic'}) do              -- (0.105.41) traffic zones on the AI's levels
        if s[k] ~= nil then out[k] = s[k] == true end
    end
    out.gear_weapon = one_of(s.gear_weapon, GEAR_WEAPONS, d.gear_weapon)
    out.prisoners = one_of(s.prisoners, PRISONER_CHOICES, d.prisoners)   -- (0.105.0)
    out.disposal = one_of(s.disposal, DISPOSAL_CHOICES, d.disposal)       -- (0.105.27)
    out.open_caverns = open_caverns_choice(s.open_caverns)               -- (v35 fix) three-state
    out.missions = one_of(s.missions, MISSION_CHOICES, d.missions)        -- (0.105.39)
    out.world_cleanup = one_of(s.world_cleanup, WORLD_CLEANUP_CHOICES, d.world_cleanup)   -- (0.105.40)
    out.hunt = one_of(s.hunt, HUNT_CHOICES, d.hunt)                       -- (0.105.45)
    out.floor_layout = one_of(s.floor_layout, FLOOR_LAYOUT_CHOICES, d.floor_layout)   -- (layout B)
    out.raid_policy = one_of(s.raid_policy, RAID_POLICY_CHOICES, d.raid_policy)   -- (0.105.47, J17)
    -- (r10 p3) a save from before the contact defaults (CONTACT_REV): the
    -- values that were only the old defaults become the new ones, once
    local rev = math.tointeger(tonumber(s.contact_rev))
    if rev == nil or rev < CONTACT_REV then
        -- send_messenger and send_missions: false was the old default (true the
        -- player's own choice), so both read as on
        out.send_messenger, out.send_missions = true, true
        local nd = defaults()      -- (d is out itself by now: its values are the save's)
        if s.raid_policy == nil or s.raid_policy == 'off' then out.raid_policy = nd.raid_policy end
        if s.missions == nil or s.missions == 'rescue' then out.missions = nd.missions end
    end
    out.contact_rev = CONTACT_REV
    for _, k in ipairs({'wipe_learned', 'wipe_learned_all'}) do
        local n = math.tointeger(tonumber(s[k]))
        out[k] = (n and n >= 0) and n or 0
    end
    return out
end

-- (D0) A fort with no settings saved is a new one: defaults(), so Guided.
-- Saved settings without a design (every fort set up before the Design
-- track) read Scripts through sanitize. Nothing is written here (a dry run
-- writes nothing into the save).
function load_settings()
    if not dfhack.isMapLoaded() then return defaults() end
    return sanitize(dfhack.persistent.getSiteData(SETTINGS_KEY, defaults()))
end

function save_settings(s)
    dfhack.persistent.saveSiteData(SETTINGS_KEY, sanitize(s))
end

-- What a trait actually means to the AI: the slider value, doubled if Extreme.
function effective(trait_setting)
    local v = trait_setting.value or 0
    return trait_setting.extreme and v * 2 or v
end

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

---------------------------------------------------------------------------
-- Presets: named trait sets shared between forts, stored as JSON files.
---------------------------------------------------------------------------

local function preset_path(name)
    return PRESET_DIR .. '/' .. name .. '.json'
end

function valid_preset_name(name)
    return type(name) == 'string' and name:match('^[%w _%-]+$') ~= nil and #name <= 40
end

-- Ready-made fort characters (effective values, -200..200; past 100 is the
-- slider's extreme). A saved preset of the same name takes their place.
-- (0.99) Rebuilt on the graded sliders (0.96) so each is unmistakable, in
-- opposite pairs (War-hold and Monastery, Merchant city and Hermit hold,
-- Deep mine and Garden fort), and each carries the Rules choices that go
-- with it (BUILTIN_PRESET_RULES).
BUILTIN_PRESETS = {
    ['War-hold'] = {militarism = 124, fortification = 120, caution = 60, engineering = 60, justice = 80,
                    deference = 40, outsiders = -80, grandeur = -40, welfare = -40, piety = -30,
                    spacing = -60, mining = 40},
    ['Monastery'] = {piety = 150, welfare = 80, outsiders = 60, grandeur = 60, craftsmanship = 40,
                     militarism = -60, justice = -60, greed = -60, trade = -30, industriousness = -20,
                     size = -50},   -- (0.105.115) cells
    ['Merchant city'] = {trade = 120, greed = 80, outsiders = 100, craftsmanship = 60, stockpile = 40,
                         growth = 60, surface = 40, deference = 40,
                         size = 50},    -- (0.105.115) roomy suites
    ['Hermit hold'] = {outsiders = -150, trade = -100, growth = -60, caution = 60, surface = -60, fortification = 100,
                       deference = -60, greed = 40, stockpile = 60},
    ['Deep mine'] = {mining = 150, verticality = 120, surface = -100, engineering = 60, industriousness = 60,
                     caution = -40, spacing = -30, agriculture = -20},
    ['Garden fort'] = {agriculture = 120, husbandry = 80, surface = 80, welfare = 40, grandeur = 40,
                       piety = 20, mining = -60, militarism = -30},
}

-- (0.99) The Rules choices a preset brings (anything not named is left as
-- it is). Saved presets keep the same keys.
PRESET_RULE_KEYS = {'attack_policy', 'fill_squads', 'train_squads', 'gate_lever', 'fortify_entrances',
                    'build_gate_doors', 'accept_visitors', 'answer_locations', 'pasture_animals', 'make_gear',
                    'water_works', 'fort_goal',
                    'shut_to_visitors'}     -- (0.105.24)
table.insert(PRESET_RULE_KEYS, 'keep_enemy_gear')   -- (0.105.27) invaders' gear kept (War-hold)
-- (0.105.47) missions by the World screen, recorded live 14 Nov.
-- (0.105.47, J17) the missions level ('all') and the raid policy are kept with
-- a preset. (0.105.48, K9, the audit's "switch off until fixed") no built-in
-- preset turns the messenger, the missions or the raids on: send_messenger,
-- send_missions and raid_policy stay as the Rules tab has them; a preset the
-- player saved still carries the player's own choice. (r10 p3, the player 22
-- Nov) those three are on / 'ai' by default now, in every preset the Hermit
-- hold included (initial contact for all, then the character decides); a
-- preset saved before CONTACT_REV drops the values that were only the old
-- defaults (load_preset), so loading it doesn't switch them off again
table.insert(PRESET_RULE_KEYS, 'send_messenger')
table.insert(PRESET_RULE_KEYS, 'send_missions')
table.insert(PRESET_RULE_KEYS, 'missions')
table.insert(PRESET_RULE_KEYS, 'raid_policy')
BUILTIN_PRESET_RULES = {
    ['War-hold'] = {attack_policy = 'all', fill_squads = true, train_squads = true, gate_lever = true,
                    fortify_entrances = true, levels = {garden = false},
                    keep_enemy_gear = true,      -- (0.105.27) invaders' gear kept, not melted
                    missions = 'all'},
    ['Monastery'] = {attack_policy = 'never', taverns = 'open', levels = {barracks = false, archery = false, jail = false},
                     missions = 'all'},
    -- (0.105.24) visitors are the Merchant city's point: never shut out for the mayor's sake
    ['Merchant city'] = {missions = 'all',
                         accept_visitors = true, answer_locations = true, shut_to_visitors = false},
    -- the closed hold
    ['Hermit hold'] = {accept_visitors = false, answer_locations = false, fortify_entrances = true,
                       missions = 'all'},
    ['Deep mine'] = {water_works = true, levels = {garden = false},
                     missions = 'all'},
    ['Garden fort'] = {pasture_animals = true, levels = {archery = false},
                       missions = 'all'},
}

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

-- (R29 W2) "Invite a siege (test)" (Army tab): off by default; on, the AI has
-- DFHack's force call one army at this fort (lua/ai-siege.lua invite_siege),
-- once: the action records it in the site data and turns the switch off. A
-- block of its own over defaults/sanitize/for_ai (set_rules takes it as an
-- on/off switch: its default is false; no preset carries it).
do
    local base_defaults, base_sanitize, base_for_ai = defaults, sanitize, for_ai
    function defaults() local d = base_defaults(); d.invite_siege = false; return d end
    function sanitize(s)
        local out = base_sanitize(s)
        out.invite_siege = type(s) == 'table' and s.invite_siege == true
        return out
    end
    function for_ai(s) local out = base_for_ai(s); out.invite_siege = sanitize(s).invite_siege; return out end
end

-- (0.105.142) "Invite a forgotten beast (test)": off by default; on, one of the
-- world's forgotten beasts is set down in the cavern beyond the AI cavern way
-- (lua/ai-beast-invite.lua), once: the switch then turns itself off. Set by
-- logs/rules-request.json {"rules": {"invite_beast": true}}; no preset carries it.
do
    local base_defaults, base_sanitize, base_for_ai = defaults, sanitize, for_ai
    function defaults() local d = base_defaults(); d.invite_beast = false; return d end
    function sanitize(s)
        local out = base_sanitize(s)
        out.invite_beast = type(s) == 'table' and s.invite_beast == true
        return out
    end
    function for_ai(s) local out = base_for_ai(s); out.invite_beast = sanitize(s).invite_beast; return out end
end

-- (0.110) Who may come into the taverns (brain/planner_taverns.py): private (citizens only, as every
-- other room), one more tavern open to visitors, or the whole fort open (the Monastery).
TAVERN_CHOICES = {'private', 'public', 'open'}
TAVERN_NAMES = {private = 'private', public = 'private and one public', open = 'open to all visitors'}
RULE_CHOICES.taverns = TAVERN_CHOICES
table.insert(PRESET_RULE_KEYS, 'taverns')
do
    local base_defaults, base_sanitize, base_for_ai = defaults, sanitize, for_ai
    function defaults() local d = base_defaults(); d.taverns = 'private'; return d end
    function sanitize(s)
        local out = base_sanitize(s)
        out.taverns = one_of(type(s) == 'table' and s.taverns, TAVERN_CHOICES, 'private')
        return out
    end
    function for_ai(s) local out = base_for_ai(s); out.taverns = sanitize(s).taverns; return out end
end

if dfhack_flags.module then
    return
end

print(json.encode({ok = true, settings = for_ai(load_settings())}, {pretty = false}))
