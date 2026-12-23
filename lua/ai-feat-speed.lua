-- ai-feat-speed: (0.106) the report's shared reads (lua/ai-util.lua, "(0.106
-- speed)") seen and switched: the `speed` section says what they saved since
-- the last full report, and the speed_tuning action turns them on or off (the
-- brain's speed_on: brain/features/f_speed.py).
--@module = true

PART_VERSION = '0.105.152'

local function util() return reqscript('ai-util') end

-- decoded/kept: the save's records decoded, and handed out again as the text
-- was the same; saved/same: written, and not written as nothing had changed;
-- lua_kb: the memory DFHack's Lua holds; pace: each sliced walk's ms a report now
function speed_section()
    local U = util()
    local n = U.SPEED_N or {}
    local out = {on = U.SPEED_ON == true, decoded = n.decoded, kept = n.kept, saved = n.saved, same = n.same, pace = {}}
    U.SPEED_N = {decoded = 0, kept = 0, saved = 0, same = 0}
    for _, p in ipairs(U.PACE or {}) do
        pcall(function() out.pace[p[1] .. '.' .. p[2]] = (p[1] == 'ai-util' and U or reqscript(p[1]))[p[2]] end)
    end
    pcall(function() out.lua_kb = math.floor(collectgarbage('count') + 0.5) end)
    return out
end

function speed_tuning(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'on must be true or false'} end
    if a.dry_run then return {ok = true, dry_run = true, on = a.on} end
    return {ok = true, on = util().speed_set(a.on)}
end

FEATURE = {
    name = 'speed',
    actions = {speed_tuning = speed_tuning},
    dry_ok = {'speed_tuning'},
    sections = {speed = speed_section},
}
