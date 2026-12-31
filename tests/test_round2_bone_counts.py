"""Compare both needs counts through the real society reader and bridge."""

import json

from bridge_behaviour import hub, lua, to_py
from harness import ROOT, finish, test


SOURCE = (ROOT / "lua" / "ai-society-needs.lua").read_text(encoding="utf-8")


def needs_report(case, on):
    bridge = hub()
    bridge.BONE_COUNTS_ON = on
    count = lua().execute(r"""
local bridge, src, case = ...
local walks, rows = 0, {}
local function bone(amount, flags, corpse_flags)
    table.insert(rows, {flags = flags or {}, corpse_flags = corpse_flags or {bone = true},
        material_amount = {Bone = amount}})
end
if case == 'mixed' or case == 'cap' or case == 'unread' then
    bone(2500)
    bone(0)
    bone(2)
    for _, flag in ipairs({'forbid', 'in_job', 'removed', 'garbage_collect', 'dump', 'in_inventory', 'rotten'}) do
        bone(99, {[flag] = true})
    end
    bone(99, nil, {bone = true, unbutchered = true})
    bone(99, nil, {})
end
if case == 'cap' then
    for i = 4, 1999 do bone(1) end
    bone(4000)
    bone(nil)
elseif case == 'unread' then
    bone(nil)
end
local society = setmetatable({
    SOCIETY_PART_LOCALS = {},
    df = {global = {world = {items = {other = {CORPSEPIECE = case ~= 'missing' and rows or nil}}}}},
    ipairs = function(t)
        if t == rows then walks = walks + 1 end
        return ipairs(t)
    end,
}, {__index = _G})
assert(load(src, 'ai-society-needs', 't', society))()
if case == 'absent' then society.free_bone_counts = nil end
if case == 'stack error' or case == 'unit error' then
    society.free_bone_counts = function() error('combined read failed') end
    society.free_bones = function(_, units)
        if (units == true) == (case == 'unit error') then error('legacy read failed') end
        return 3
    end
end
bridge.dfhack.units.getCitizens = function() return {} end
local reqscript = bridge.reqscript
bridge.reqscript = function(name)
    if name == 'ai-society' then return society end
    return reqscript(name)
end
return function() return walks end
""", bridge, SOURCE, case)
    report = to_py(bridge.get_needs())
    return json.dumps(report, sort_keys=True).encode(), count()


@test("a needs report walks eligible bone stock once when both fields are requested")
def _():
    before, old_walks = needs_report("cap", False)
    after, new_walks = needs_report("cap", True)
    assert before == after
    assert old_walks == 2 and new_walks == 1, (old_walks, new_walks)


@test("bone counts keep the stack cap, full quantities, exclusions and independent omissions")
def _():
    for case, expected in [
        ("empty", (0, 0)), ("missing", (0, None)), ("mixed", (3, 2503)),
        ("cap", (2000, 8499)), ("unread", (4, None)), ("absent", (0, 0)),
        ("stack error", (None, 3)), ("unit error", (3, None)),
    ]:
        before, _ = needs_report(case, False)
        after, _ = needs_report(case, True)
        assert before == after, case
        report = json.loads(after)
        assert (report.get("bones"), report.get("bone_units")) == expected, case


if __name__ == "__main__":
    finish()
