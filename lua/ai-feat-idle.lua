--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-idle (0.110 4.8, brain/features/f_idle.py): what came of the writes asked of this bridge.

-- (0.112 4.8) known: what an action would answer, counted by the action's own test, so that the brain knows before it
-- asks (brain/planner_known.py). staff_free: dwarves who could take a post in a location. refused: {action = why} of
-- those whose own dry run says no (32 asks refused in the four forts of 24 Dec). Read again after half a day.
ASK = {'make_squad', 'train_cook'}
KNOWN = KNOWN or {}
local function known()
    local U = reqscript('ai-util')
    local now, site = U.now_tick(), U.fort_id and select(2, pcall(U.fort_id)) or nil
    if KNOWN.out and KNOWN.site == site and now >= KNOWN.at and now - KNOWN.at < 600 then return KNOWN.out end
    local ok, n = pcall(function() return reqscript('ai-society').staff_free() end)
    local out = {staff_free = ok and n or nil, staff_error = not ok and tostring(n):sub(1, 120) or nil}
    for _, t in ipairs(ASK) do
        local okr, r = pcall(function() return reqscript('ai-bridge').run_action({type = t, dry_run = true}) end)
        if okr and type(r) == 'table' and r.ok == false and r.rejected and not r.waiting and not r.halted then
            out.refused = out.refused or {}
            out.refused[t] = tostring(r.error):sub(1, 120)
        end
    end
    KNOWN = {at = now, site = site, out = out}
    return KNOWN.out
end

FEATURE = {
    name = 'idle',
    sections = {action_book = function() return reqscript('ai-action-book').report() end, known = known},
}
