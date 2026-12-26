--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-health (0.110): the bodies about the fort (ai-bodies), the wounded's wait for a bed (ai-wounded) and what is
-- put by for a strange mood (ai-mood-keep), plugged into the bridge. The brain's half: brain/features/f_health.py.

local function of(script, fn) return function(a) return reqscript(script)[fn](a) end end

FEATURE = {
    name = 'health',
    actions = {
        bodies_clear = of('ai-bodies', 'clear'), bodies_mode = of('ai-bodies', 'mode'),
        wounded_first = of('ai-wounded', 'first'), mood_keep = of('ai-mood-keep', 'keep'),
        child_chores = of('ai-children', 'chores'),    -- (0.115)
    },
    dry_ok = {'bodies_clear', 'wounded_first', 'mood_keep', 'child_chores'},
    sections = {
        bodies = of('ai-bodies', 'report'), wounded = of('ai-wounded', 'report'), mood_keep = of('ai-mood-keep', 'report'),
        minds_why = of('ai-minds-why', 'report'),      -- (0.111) what keeps the few unhappy for years
        minds_moves = of('ai-minds-moves', 'report'),  -- (0.114) who rose or fell within a week, and what he felt
        children = of('ai-children', 'report'),        -- (0.115) their chores, where they are, what weighs on them
    },
    ensure = function() reqscript('ai-mood-keep').ensure() end,
}
