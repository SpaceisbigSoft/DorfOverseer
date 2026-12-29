--@module = true
PART_VERSION = '0.110.0'
-- (0.106 caverns) The cavern rules' switches and what the bridge says of them:
-- the last survey of the ways between the cavern and the fort, the stairs'
-- feet (lua/ai-cavern-ways.lua, ai-cavern-feet.lua).

local function ways() return reqscript('ai-cavern-ways') end

local function section()
    local sw = {}
    for _, k in ipairs({'feet', 'breach', 'resite', 'sealed', 'cages', 'open', 'apart', 'plug', 'plugwells', 'cut', 'cutlids', 'lids', 'lidstair', 'lost', 'far', 'breachlids'}) do sw[k] = ways().switch(k) end
    local out = {switches = sw}
    local ok, r = pcall(function() return reqscript('ai-cavern-feet').report() end)
    if ok then out.feet = r else out.feet_error = tostring(r):sub(1, 120) end
    local okc, c = pcall(function() return reqscript('ai-choke').report() end)      -- (0.110 5.9)
    if okc then out.choke = c else out.choke_error = tostring(c):sub(1, 120) end
    return out
end

FEATURE = {
    name = 'caverns',
    actions = {cavern_choke = function(a) return reqscript('ai-choke').act(a) end,
               caverns_switches = function(a) return ways().set_switches(a, a.dry_run == true) end,
               -- (0.109 u4) reads and counts only: a part of a cavern closed in, what it would take
               cavern_garden_plan = function(a) return reqscript('ai-cavern-garden').act(a) end},
    dry_ok = {'cavern_choke', 'caverns_switches', 'cavern_garden_plan'},
    halted_ok = {'cavern_garden_plan'},
    sections = {caverns = section},
    pulse = {'caverns'},
}
