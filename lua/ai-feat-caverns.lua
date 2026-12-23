--@module = true
PART_VERSION = '0.105.152'
-- (0.106 caverns) The cavern rules' switches and what the bridge says of them:
-- the last survey of the ways between the cavern and the fort, the stairs'
-- feet (lua/ai-cavern-ways.lua, ai-cavern-feet.lua).

local function ways() return reqscript('ai-cavern-ways') end

local function section()
    local sw = {}
    for _, k in ipairs({'feet', 'breach', 'resite', 'sealed', 'cages'}) do sw[k] = ways().switch(k) end
    local out = {switches = sw}
    local ok, r = pcall(function() return reqscript('ai-cavern-feet').report() end)
    if ok then out.feet = r else out.feet_error = tostring(r):sub(1, 120) end
    return out
end

FEATURE = {
    name = 'caverns',
    actions = {caverns_switches = function(a) return ways().set_switches(a, a.dry_run == true) end},
    dry_ok = {'caverns_switches'},
    halted_ok = {},
    sections = {caverns = section},
    pulse = {'caverns'},
}
