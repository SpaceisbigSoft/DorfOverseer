--@module = true
PART_VERSION = '0.110.0'

FEATURE = {
    name = 'sheltered_hives',
    sections = {sheltered_hives = function() return reqscript('ai-feat-bees').shelter_report() end},
}
