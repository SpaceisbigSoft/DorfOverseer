--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-idle (0.110 4.8, brain/features/f_idle.py): what came of the writes asked of this bridge.
FEATURE = {
    name = 'idle',
    sections = {action_book = function() return reqscript('ai-action-book').report() end},
}
