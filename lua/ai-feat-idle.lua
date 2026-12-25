--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-idle (0.110 4.8, brain/features/f_idle.py): what came of the writes asked of this bridge.

-- (0.112 4.8) known: what an action would answer, counted by the action's own test, so that the brain knows before it
-- asks (brain/planner_known.py). staff_free: dwarves who could take a post in a location. Read again after half a day.
KNOWN = KNOWN or {}
local function known()
    local U = reqscript('ai-util')
    local now, site = U.now_tick(), U.fort_id and select(2, pcall(U.fort_id)) or nil
    if KNOWN.out and KNOWN.site == site and now >= KNOWN.at and now - KNOWN.at < 600 then return KNOWN.out end
    local ok, n = pcall(function() return reqscript('ai-society').staff_free() end)
    KNOWN = {at = now, site = site, out = {staff_free = ok and n or nil, error_staff = not ok and tostring(n):sub(1, 120) or nil}}
    return KNOWN.out
end

FEATURE = {
    name = 'idle',
    sections = {action_book = function() return reqscript('ai-action-book').report() end, known = known},
}
