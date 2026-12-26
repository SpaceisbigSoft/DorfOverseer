-- ai-feat-speed: (0.106) the report's shared reads (lua/ai-util.lua, "(0.106
-- speed)") seen and switched: the `speed` section says what they saved since
-- the last full report, and the speed_tuning action turns them on or off (the
-- brain's speed_on: brain/features/f_speed.py).
--@module = true

PART_VERSION = '0.110.0'

local UNAVAILABLE = 'speed tuning unavailable: ai-util is of another version'
-- ai-util, or nil when it has no switch (an older file beside this one)
local function util()
    local U = reqscript('ai-util')
    if type(U.SPEED_ON) ~= 'boolean' or type(U.speed_set) ~= 'function' then return nil end
    return U
end

-- decoded/kept: the save's records decoded, and handed out again as the text
-- was the same; saved/same: written, and not written as nothing had changed;
-- lua_kb: the memory DFHack's Lua holds; pace: each sliced walk's ms a report now
function speed_section()
    local U = util()
    if not U then return {error = UNAVAILABLE} end
    local n = U.SPEED_N or {}
    local out = {on = U.SPEED_ON == true, decoded = n.decoded, kept = n.kept, saved = n.saved, same = n.same, pace = {}}
    U.SPEED_N = {decoded = 0, kept = 0, saved = 0, same = 0}
    for _, p in ipairs(U.PACE or {}) do
        pcall(function() out.pace[p[1] .. '.' .. p[2]] = (p[1] == 'ai-util' and U or reqscript(p[1]))[p[2]] end)
    end
    -- (0.114) food piles filled the short way since the last full report, their ms, and how many went DFHack's slow way
    pcall(function()
        local B = reqscript('ai-builder')
        local p = B.FOOD_FILLED
        if p.n + p.old > 0 then
            out.food_piles, out.food_pile_ms, out.food_piles_slow = p.n, math.floor(p.ms + 0.5), p.old
            B.FOOD_FILLED = {n = 0, ms = 0, old = 0}
        end
    end)
    pcall(function() out.lua_kb = math.floor(collectgarbage('count') + 0.5) end)
    return out
end

function speed_tuning(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'on must be true or false'} end
    local U = util()
    if not U then return {ok = false, rejected = true, error = UNAVAILABLE} end
    if a.dry_run then return {ok = true, dry_run = true, on = a.on} end
    return {ok = true, on = U.speed_set(a.on)}
end

FEATURE = {
    name = 'speed',
    actions = {speed_tuning = speed_tuning},
    dry_ok = {'speed_tuning'},
    sections = {speed = speed_section},
}
