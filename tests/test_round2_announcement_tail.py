"""Read the last complete announcement chains through the real bridge."""

import json

from bridge_behaviour import hub, lua
from harness import finish, test


def announcements(*, long_history=False, empty=False):
    bridge = hub()
    count = lua().execute(r"""
local bridge, long_history, empty = ...
local rows, decoded = {}, 0
local function row(text, kind, year, continuation)
    table.insert(rows, {text = text, type = kind, year = year, flags = {continuation = continuation}})
end
if not empty then
    row('early', 1, 250, true)
    row('', 2, 251, true)
    if long_history then
        for i = 1, 800 do row('old ' .. i, 1, 250, false) end
    end
    row('middle', 2, 252, false)
    row(string.char(130), 77, 253, false)
    row('end', 1, 254, true)
    row('', 2, 255, true)
end
bridge.df.announcement_type = {[1] = 'Early', [2] = 'Middle'}
bridge.df.global.world.status = {
    announcements = setmetatable({}, {
        __len = function() return #rows end,
        __index = function(_, i) return rows[i + 1] end,
    }),
}
bridge.dfhack.df2utf = function(s)
    decoded = decoded + 1
    return (s:gsub(string.char(130), utf8.char(233)))
end
return function() return decoded end
""", bridge, long_history, empty)
    return bridge, count


def serialized(bridge, on, limit):
    bridge.ANNOUNCEMENT_TAIL_ON = on
    rows = bridge.get_recent_announcements(limit)
    return json.dumps([dict(rows[i]) for i in range(1, len(rows) + 1)],
                      sort_keys=True, ensure_ascii=False).encode()


@test("announcement tail decodes just the retained rows from a long history")
def _():
    bridge, count = announcements(long_history=True)
    old = serialized(bridge, False, 1)
    before = count()
    assert before == 806
    assert serialized(bridge, True, 1) == old
    assert count() - before == 3


@test("announcement tail preserves chain heads, spaces, encoding, order and limits")
def _():
    bridge, _ = announcements()
    for limit in (0, 1, 2, 15, -1, -(2**63), 2.0, 2.5, "2"):
        assert serialized(bridge, True, limit) == serialized(bridge, False, limit)
    assert json.loads(serialized(bridge, True, 0)) == []
    assert json.loads(serialized(bridge, True, 15)) == [
        {"text": "early ", "type": "Early", "year": 250},
        {"text": "middle", "type": "Middle", "year": 252},
        {"text": "é end ", "type": "77", "year": 253},
    ]
    empty, decode_count = announcements(empty=True)
    assert serialized(empty, True, 1) == serialized(empty, False, 1) == b"[]"
    assert decode_count() == 0


if __name__ == "__main__":
    finish()
