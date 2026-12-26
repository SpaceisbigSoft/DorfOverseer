"""(0.109.5 greens) A squad moved to another barracks trains there, and the squads that lost
theirs to a failed move are given one again (forts A and B, 24 Dec: six squads in none, skill 0.0).

    python tests/test_1095_barracks.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from lua_modules_util import module_src  # noqa: E402
from planner import Memory, plan  # noqa: E402
import test_1091_drafts as D  # noqa: E402
import test_106_gear as G  # noqa: E402

# updateRoomAssignments as DFHack 53.17-r1 has it (library/modules/Military.cpp): uses 0 take the
# room off the squad's list and leave the zone's row, its mode 0
CASE = r"""
local mil_src, feat_src, shelter_src = ...
local function zl(...)
    local t = {n = select('#', ...)}
    for i = 1, t.n do t[i - 1] = (select(i, ...)) end
    return setmetatable(t, {__len = function(s) return s.n end})
end
local function zipairs(t)
    if getmetatable(t) == nil then return ipairs(t) end
    local i = -1
    return function() i = i + 1; if i < #t then return i, t[i] end end
end
local rooms, zones, broken = {}, {}, false
local function zone(id) zones[id] = {id = id, type = 1, name = '', squad_room_info = zl(), x1 = 5, x2 = 6, y1 = 5, y2 = 6, z = 1} end
for id = 1, 3 do zone(id) end
local sq = {id = 10, orders = zl(), positions = zl({occupant = 7})}
local base = setmetatable({}, {__index = _G})
base.ipairs = zipairs
base.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
base.df = {squad = {find = function(id) return id == 10 and sq or nil end}, unit = {find = function() return {id = 7} end},
    historical_figure = {find = function() return {unit_id = 7} end}, building = {find = function(id) return zones[id] end},
    civzone_type = {Barracks = 1, ArcheryRange = 2}, need_type = {}, unit_labor = {}, soldier_mood_type = {}, job_skill = {},
    global = {plotinfo = {group_id = 1}, cur_year = 100, cur_year_tick = 5,
              world = {buildings = {other = {ZONE_BARRACKS = zl(zones[1], zones[2], zones[3])}}}},
    historical_entity = {find = function() return {squads = zl(10)} end}}
base.dfhack = {persistent = {getSiteData = function(k, d) return d end, saveSiteData = function() end},
    units = {getPosition = function() return 1, 1, 1 end}, maps = {canWalkBetween = function() return true end},
    buildings = {containsTile = function() return true end},
    military = {updateRoomAssignments = function(sid, zid, flags)
        if type(flags) == 'table' then flags = flags.whole or next(flags) and 14 or 0 end
        if broken and flags == 0 and zid == 1 then error('kept') end
        local row
        for _, i in zipairs(zones[zid].squad_room_info) do if i.squad_id == sid then row = i end end
        if flags == 0 and not rooms[zid] and not row then return end
        if not row then
            local v = zones[zid].squad_room_info
            row = {squad_id = sid}; v[v.n] = row; v.n = v.n + 1
        end
        row.mode = {whole = flags}
        rooms[zid] = flags ~= 0 and flags or nil
    end}}
local MIL
base.reqscript = function(name)
    if name == 'ai-military' then return MIL end
    if name == 'ai-util' then return {fort_entity = function() return {squads = zl(10)} end} end
    error('no module ' .. name)
end
MIL = setmetatable({}, {__index = base})
assert(load(mil_src, 'ai-military', 't', MIL))()
local F = setmetatable({}, {__index = base})
assert(load(feat_src, 'ai-feat-gear', 't', F))()
local move = F.FEATURE.actions.gear_barracks_move

assert(MIL.assign_barracks(10, 1).ok and rooms[1] == 14)
local r = move({squad_id = 10, from = 1, to = 2})
assert(rooms[2] == 14 and not rooms[1], 'the squad has no barracks after the move')
assert(r.ok and r.left_old, r.error)
local b = MIL.barracks_report()
assert(#b[1].squads == 0 and b[1].left[1] == 10 and b[2].squads[1] == 10 and b[2].left == nil)

-- the old one really keeps it: undone, still in the old one
assert(move({squad_id = 10, from = 2, to = 1}).ok and rooms[1] == 14 and not rooms[2])
broken = true
r = move({squad_id = 10, from = 1, to = 2})
assert(not r.ok and rooms[1] == 14 and not rooms[2] and not r.in_both, r.error)
broken = false

-- as the forts stand now: rows left in both, no room at all; it is given one again
base.dfhack.military.updateRoomAssignments(10, 1, 0)
assert(not next(rooms))
assert(#MIL.barracks_report()[1].squads == 0)
r = MIL.assign_barracks(10, 1)
assert(r.ok and rooms[1] == 14, r.error)
assert(MIL.assign_barracks(10, 1).rejected, 'it uses it')
-- (0.110) a row for its gear alone: no room to train in; given one, and the gear stays
zones[3].squad_room_info = zl({squad_id = 10, mode = {whole = 9}})
b = MIL.barracks_report()
assert(#b[3].squads == 0 and b[3].left[1] == 10)
r = MIL.assign_barracks(10, 3)
assert(r.ok and rooms[3] == 15, tostring(r.error or rooms[3]))
zones[1].squad_room_info[0].mode = nil                       -- a mode that can't be read: in use, as before
assert(MIL.barracks_report()[1].squads[1] == 10)
return 'ok'
"""


@test("lua: a move leaves the squad in the new barracks; a real refusal keeps the old; a lost squad is given one again")
def _():
    feat = (ROOT / "lua" / "ai-feat-gear.lua").read_text(encoding="utf-8")
    assert G.lua(CASE, module_src("ai-military.lua"), feat) == "ok"


def fort_a(own=()):
    """Fort A, 3 Moonstone 257, as the bridge reports it now: 189, 211 and 218 in rows left behind."""
    qs = [D.squad(i, 9) for i in (189, 211, 218, 214)]
    for q in qs:
        q["ai_uniform"] = None if q["id"] in own else "Melee, metal armor"
    s = D.at(124, qs, total=105, adults=101)
    s["military"]["barracks"] = [{"id": 256, "squads": [207], "left": [189, 211, 218]},
                                 {"id": 718, "squads": [214], "left": [189, 211]},
                                 {"id": 1148, "squads": [], "left": [189, 211, 218]}]
    return s


def given(s):
    p = plan(s, Memory())[0]
    return [x.action for x in p if x.action.get("type") == "squad_barracks"]


@test("the brain: a squad with only rows left behind is given the emptiest barracks; not the owner's; switch off: as before")
def _():
    assert given(fort_a()) == [{"type": "squad_barracks", "squad_id": 189, "zone_id": 1148, "walk": True}], given(fort_a())
    assert given(fort_a(own=(189,)))[0]["squad_id"] == 211
    assert given(fort_a(own=(189, 211, 218))) == []
    D.PLANNER_CONFIG["barracks_left_on"] = False
    try:
        assert given(fort_a()) == []
    finally:
        D.PLANNER_CONFIG["barracks_left_on"] = True


if __name__ == "__main__":
    raise SystemExit(finish())
