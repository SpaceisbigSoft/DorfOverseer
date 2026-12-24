--@module = true
PART_VERSION = '0.108.1'
-- ai-feat-grandplan (0.109): the fort's own plan of its whole self (lua/ai-builder-grandplan.lua does the work).
--
--   action grand_plan   {step = 'compose', seed, n, room, lean}: the search for a place and a composition, a
--                       quarter of a second a call; {step = 'void'}: the next ring of the next void cut
--   section grand_plan  {step = 'compose' | 'build' | 'void' | 'none', why, levels = {{family, elevation, used, free}},
--                       genes, void, likeness}
-- The rooms themselves are start_project's {grand = true}.

local function B() return reqscript('ai-builder') end

local function grand_plan(a)
    if a.step == 'compose' then return B().grand_compose(a, nil, a.dry_run == true) end
    if a.step == 'void' then return B().grand_step(a.dry_run == true) end
    return {ok = false, rejected = true, error = 'grand_plan needs step "compose" or "void"'}
end

FEATURE = {
    name = 'grandplan',
    actions = {grand_plan = grand_plan},
    dry_ok = {'grand_plan'},
    on_unload = function() B().GRAND_JOB = nil end,
    sections = {grand_plan = function() return B().grand_report() end},
}
