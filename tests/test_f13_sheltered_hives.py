"""Sheltered bee work keeps the base trial gate and checks the live way home."""

from harness import finish, test
from test_111_crafts_bees_potash import ROOT, act, bees, rep, world


@test("Garden sites ask for shelter only with the preference on")
def _():
    s = rep({"hive_items": 1})
    s["settings"] = {"preset": "Garden fort", "traits": {"husbandry": 80}}
    assert bees(s)[0].get("sheltered") is True
    assert "sheltered" not in bees(s, sheltered_hives_on=False)[0]
    s["settings"] = {"preset": "Monastery", "traits": {"husbandry": 39}}
    assert "sheltered" not in bees(s)[0]
    s["settings"]["traits"]["husbandry"] = 40
    assert bees(s)[0].get("sheltered") is True


SURFACE = r"""
local w, source = ...
local e = w.bees
local old = e.reqscript
local B, G, U = old('ai-builder'), old('ai-gates'), old('ai-util')
local df, hack = e.df, e.dfhack
local S = setmetatable({}, {__index = e})
e.reqscript = function(n)
    if n == 'ai-sheltered-hives' then return S end
    if n == 'ai-walled-yards' then return {hive_yards = function() return {} end} end
    if n == 'ai-gates' then return G end
    return old(n)
end
assert(load(source, 'sheltered-hives', 't', S))()

local court = {x = 60, y = 50, z = 9, r = 4, secured = true, door = {x = 56, y = 50}}
local zone, pen = {id = 8}, {id = 9}
df.global.plotinfo = {alerts = {civ_alert_idx = 0}}
df.job_type = {InstallColonyInHive = 1, CollectHiveProducts = 2, ConstructBuilding = 3}
hack.job = {removeJob = function(j)
    for i, v in ipairs(j.owner.jobs) do if v == j then table.remove(j.owner.jobs, i); return true end end
    return false
end}
hack.maps = {canWalkBetween = function() return true end}
hack.buildings.findCivzonesAt = function(p)
    if p.x == 57 and p.y == 47 then return {zone, pen} end
    if w.zone_read == 'none' then return nil end
    if w.zone_read == 'throws' then error('could not read civic zones') end
    if w.zone_read == 'malformed' then return false end
    if p.x > 56 and p.x < 64 and p.y > 46 and p.y < 54 then return {zone} end
    return {}
end
function U.danger_spots_read() return w.enemy and {{x = 70, y = 50, z = 9}} or {}, 0 end
w.gate.id, w.gate.kind = 1, 'surface'
G.GATES.closed = {}
G.fort_interior = function() return {x = 50, y = 50, z = 8, group = 1} end
B.court_data = function() return court end
B.court_zone = function() return zone end
B.court_secure_scan = function() return {secured = w.breach ~= true} end
B.court_door_locked = function() return w.locked == true end
B.work_at = function() return nil end
B.wagon_way_at = function() return false end
local tile = B.tile_info
B.tile_info = function(x, y, z)
    local t = tile(x, y, z)
    if w.flood and math.abs(x - 80) <= 1 and math.abs(y - 50) <= 1 then t.liquid = true end
    return t
end
for x = 56, 64 do w.floor[x .. ',46'], w.floor[x .. ',54'] = 'WALL', 'WALL' end
for y = 47, 53 do w.floor['56,' .. y], w.floor['64,' .. y] = 'WALL', 'WALL' end
w.floor['56,50'] = nil
local hive = w.hive
w.hive = function(...)
    local b = hive(...)
    b.jobs = {}
    b.getBuildStage, b.getMaxBuildStage = function() return 1 end, function() return 1 end
    return b
end
w.job = function(b, kind) table.insert(b.jobs, {owner = b, job_type = df.job_type[kind]}) end
w.shut = function() G.GATES.closed[1] = true end
w.alarm = function() df.global.plotinfo.alerts.civ_alert_idx = 1 end
"""


def surface():
    lua, w = world()
    source = (ROOT / "lua/ai-sheltered-hives.lua").read_text(encoding="utf-8")
    lua.execute(SURFACE, w, source)
    w.item("TOOL", None, "ITEM_TOOL_HIVE")
    return lua, w


@test("shelter placement uses a live flank, honors pen claims and leaves the original open-sky option")
def _():
    lua, w = surface()
    trial = act(lua, w, "bees", "bees_place", "{sheltered=true, dry_run=true}")
    assert trial.ok and trial.shelter == "garden court" and not len(w.bld), dict(trial)
    assert trial.x != 60 and trial.y != 50 and (trial.x, trial.y) != (57, 47)
    assert abs(trial.x - 60) < 4 and abs(trial.y - 50) < 4
    placed = act(lua, w, "bees", "bees_place", "{sheltered=true}")
    assert placed.ok and (placed.x, placed.y) == (trial.x, trial.y), dict(placed)
    assert not w.bld[1].hive_flags.do_install and not w.bld[1].hive_flags.do_gather
    assert w.site["ai-overseer/hives"]["1"].shelter == "garden court"

    lua, w = surface()
    plain = act(lua, w, "bees", "bees_place", "{dry_run=true}")
    off = act(lua, w, "bees", "bees_place", "{sheltered=false, dry_run=true}")
    assert dict(plain) == dict(off) and off.shelter is None


@test("a locked yard, breached perimeter, closed fort gate or roof without sky refuses placement")
def _():
    for fault in ("locked", "breach", "shut", "roof"):
        lua, w = surface()
        if fault == "shut":
            w.shut()
        else:
            w[fault] = True
        result = act(lua, w, "bees", "bees_place", "{sheltered=true}")
        assert not result.ok and not len(w.bld), (fault, dict(result))


@test("a native nil zone read allows a free flank in preview and placement")
def _():
    lua, w = surface()
    w.zone_read = "none"
    preview = act(lua, w, "bees", "bees_place", "{sheltered=true, dry_run=true}")
    assert preview.ok and not len(w.bld), dict(preview)
    assert (preview.x, preview.y) != (57, 47)
    placed = act(lua, w, "bees", "bees_place", "{sheltered=true}")
    assert placed.ok and placed.shelter == "garden court", dict(placed)
    assert (placed.x, placed.y, placed.z) == (preview.x, preview.y, preview.z)


@test("an unreadable native zone result refuses sheltered placement")
def _():
    for problem in ("throws", "malformed"):
        lua, w = surface()
        w.zone_read = problem
        result = act(lua, w, "bees", "bees_place", "{sheltered=true}")
        assert result.rejected and not len(w.bld), dict(result)
        assert result.error == "the sheltered hive ground could not be read", dict(result)


@test("a nearby unsafe colony holds gathering and recall clears only owned hive work")
def _():
    lua, w = surface()
    assert act(lua, w, "bees", "bees_place", "{sheltered=true}").ok
    b = w.bld[1]
    w.colony(7, 80, 50)
    w.colony(7, 74, 47)
    w.flood = True
    result = act(lua, w, "bees", "bees_tend", "{sheltered=true, safe=true}")
    assert not result.ok and not b.hive_flags.do_install
    w.flood = False
    result = act(lua, w, "bees", "bees_tend", "{sheltered=true, safe=true}")
    assert result.ok and b.hive_flags.do_install, dict(result)
    player = w.hive(2, 66, 50)
    player.hive_flags.do_install = True
    w.job(player, "InstallColonyInHive")
    for job in ("InstallColonyInHive", "CollectHiveProducts", "ConstructBuilding"):
        w.job(b, job)
    w.alarm()
    trial = act(lua, w, "bees", "bees_tend", "{sheltered=true, safe=true, dry_run=true}")
    assert trial.ok and not trial.cancelled and len(b.jobs) == 3 and b.hive_flags.do_install
    w.bees.recall_sheltered()
    assert not b.hive_flags.do_install and not b.hive_flags.do_gather and len(b.jobs) == 1 and b.jobs[1].job_type == 3
    assert player.hive_flags.do_install and len(player.jobs) == 1


@test("the planner recalls owned beekeepers even when only their old jobs remain")
def _():
    s = rep({"hives": 1, "tend_shut": 0}, civ_alert=True)
    s["settings"] = {"preset": "Garden fort"}
    s["sheltered_hives"] = {"recall": 1, "tend": 1}
    assert bees(s) == [{"type": "bees_tend", "safe": False, "sheltered": True}]
    assert bees(s, sheltered_hives_on=False) == []


if __name__ == "__main__":
    finish()
