"""Sheltered bee work keeps the base trial gate and checks the live way home."""

from harness import finish, test
from test_111_crafts_bees_potash import ROOT, act, bees, rep, world


@test("Garden sites ask for shelter only with the preference on")
def _():
    s = rep({"hive_items": 1})
    s["settings"] = {"preset": "Garden fort", "traits": {"husbandry": 80}}
    s["sheltered_hives"] = {"wild_near": 1}
    assert bees(s)[0].get("sheltered") is True
    assert "sheltered" not in bees(s, sheltered_hives_on=False)[0]
    s["settings"] = {"preset": "Monastery", "traits": {"husbandry": 39}}
    assert "sheltered" not in bees(s)[0]
    s["settings"]["traits"]["husbandry"] = 40
    assert bees(s)[0].get("sheltered") is True


@test("a missing or zero sheltered colony count cannot borrow the ordinary count")
def _():
    s = rep({"hive_items": 1, "wild_near": 1, "colonies": 0, "hives": 0})
    s["settings"] = {"preset": "Garden fort"}
    for report in ({}, {"wild_near": 0}):
        s["sheltered_hives"] = report
        assert bees(s) == []
        assert bees(s, sheltered_hives_on=False) == [{"type": "bees_place", "max": 2}]
    s["sheltered_hives"] = {"wild_near": 1}
    assert bees(s) == [{"type": "bees_place", "max": 2, "sheltered": True}]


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
    if w.zone_read == 'claimed' then return {pen} end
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
B.court_data = function() if not w.no_court then return court end end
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


@test("the open-sky fallback refuses claimed ground and accepts it once released")
def _():
    lua, w = surface()
    w.no_court = True
    w.zone_read = "claimed"
    result = act(lua, w, "bees", "bees_place", "{sheltered=true}")
    assert result.rejected and not len(w.bld), dict(result)
    assert result.error == "the hive site belongs to another work"
    w.zone_read = "none"
    placed = act(lua, w, "bees", "bees_place", "{sheltered=true}")
    assert placed.ok and placed.shelter is None and len(w.bld) == 1, dict(placed)


@test("the sheltered report checks colony safety before the first hive stands")
def _():
    lua, w = surface()
    w.colony(7, 74, 47)
    w.colony(7, 80, 50)
    w.flood = True
    report = w.bees.shelter_report()
    assert report.hives == 0 and report.wild_near == 0
    w.flood = False
    report = w.bees.shelter_report()
    assert report.hives == 0 and report.wild_near == 2


@test("an empty hive needs another hive ready to split")
def _():
    lua, w = surface()
    assert act(lua, w, "bees", "bees_place", "{sheltered=true}").ok
    b = w.bld[1]
    b.hive_flags.ready_split = True
    assert w.bees.shelter_report().tend == 0
    donor = w.hive(2, 66, 50)
    donor.split_timer = 1
    donor.hive_flags.ready_split = True
    result = act(lua, w, "bees", "bees_tend", "{sheltered=true, safe=true}")
    assert result.ok and b.hive_flags.do_install, dict(result)


@test("losing the last safe replacement cancels an existing honeycomb job")
def _():
    lua, w = surface()
    assert act(lua, w, "bees", "bees_place", "{sheltered=true}").ok
    b = w.bld[1]
    b.activity_timer = w.bees.COMB_TICKS
    b.hive_flags.do_gather = True
    w.job(b, "CollectHiveProducts")
    w.colony(7, 80, 50)
    assert w.bees.shelter_report().stop == 0
    w.flood = True
    assert w.bees.shelter_report().stop == 1
    result = act(lua, w, "bees", "bees_tend", "{sheltered=true, safe=true, recall_only=true}")
    assert result.ok and result.cancelled == 1, dict(result)
    assert not b.hive_flags.do_gather and not len(b.jobs)


@test("recall alone removes stale work without starting eligible installation or gathering")
def _():
    lua, w = surface()
    assert act(lua, w, "bees", "bees_place", "{sheltered=true}").ok
    b = w.bld[1]
    full = w.hive(2, 66, 50)
    w.site["ai-overseer/hives"]["2"] = True
    full.activity_timer = w.bees.COMB_TICKS
    w.item("TOOL", None, "ITEM_TOOL_JUG")
    w.colony(7, 74, 47)
    w.job(b, "CollectHiveProducts")
    result = act(lua, w, "bees", "bees_tend", "{sheltered=true, safe=true, recall_only=true}")
    assert result.ok and result.cancelled == 1 and not len(b.jobs), dict(result)
    assert not b.hive_flags.do_install and not full.hive_flags.do_gather
    result = act(lua, w, "bees", "bees_tend", "{sheltered=true, safe=true}")
    assert result.ok and b.hive_flags.do_install and full.hive_flags.do_gather, dict(result)


@test("direct sheltered tending refreshes the ordinary report immediately after a real change")
def _():
    lua, w = surface()
    assert act(lua, w, "bees", "bees_place", "{sheltered=true}").ok
    w.colony(7, 74, 47)
    before = w.bees.report()
    assert before.tend_shut == 0
    assert w.bees.tend(lua.eval("{sheltered=true, safe=true, dry_run=true}")).ok
    assert lua.eval("rawequal")(before, w.bees.report())
    assert not w.bld[1].hive_flags.do_install
    assert w.bees.tend(lua.eval("{sheltered=true, safe=true}")).ok
    assert w.bld[1].hive_flags.do_install and w.bees.report().tend_shut == 1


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
    assert bees(s) == [{"type": "bees_tend", "safe": False, "sheltered": True, "recall_only": True}]
    assert bees(s, sheltered_hives_on=False) == []


@test("a live zero recall overrides stale ordinary flags during danger")
def _():
    s = rep({"hives": 1, "tend_shut": 1}, civ_alert=True)
    s["settings"] = {"preset": "Garden fort"}
    s["sheltered_hives"] = {"recall": 0}
    assert bees(s) == []
    assert bees(s, sheltered_hives_on=False) == [{"type": "bees_tend", "safe": False}]
    del s["sheltered_hives"]["recall"]
    assert bees(s) == [{"type": "bees_tend", "safe": False, "sheltered": True, "recall_only": True}]


@test("with bees off a live zero suppresses repeated recall but a missing count falls back")
def _():
    from types import SimpleNamespace
    from planner_bees import off_rule

    s = rep({"hives": 1, "tend_shut": 1})
    s["settings"] = {"preset": "Garden fort"}
    s["sheltered_hives"] = {"recall": 0}
    ctx = SimpleNamespace(cfg={"bees_on": False, "sheltered_hives_on": True}, traits={"husbandry": 80})
    proposals = []
    off_rule(s, ctx, proposals, [])
    assert proposals == []
    del s["sheltered_hives"]["recall"]
    off_rule(s, ctx, proposals, [])
    assert len(proposals) == 1


@test("a local stop gets recall alone until ordinary tending can resume")
def _():
    s = rep({"hives": 2, "tend_safe": 0}, civ_alert=False)
    s["settings"] = {"preset": "Garden fort"}
    s["sheltered_hives"] = {"recall": 1, "tend": 2, "stop": 1}
    assert bees(s) == [{"type": "bees_tend", "safe": True, "sheltered": True, "recall_only": True}]
    s["sheltered_hives"].update(recall=0, tend=1, stop=0)
    assert bees(s) == [{"type": "bees_tend", "safe": True, "sheltered": True}]


if __name__ == "__main__":
    finish()
