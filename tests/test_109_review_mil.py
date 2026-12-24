"""(0.109, review of the merged soldier and alarm changes) Changes of round 1 that were right alone and
wrong together: a weapon given but not in hand and the unarmed squads' shelter; the outdoor jobs really
dropped and the soldier fetching his weapon; the berserk's look and the marks of a dig; the longer alarm
and a fort with no food, or whose forge stands by an open way in.

    python tests/test_109_review_mil.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain", "tools"):
    sys.path.insert(0, str(ROOT / d))
import harness  # noqa: E402
from harness import finish, test  # noqa: E402

harness.finish = lambda *a: None
import test_106_alarm as TA  # noqa: E402
import test_109_berserk as TB  # noqa: E402
import test_109_clash as TC  # noqa: E402
import test_109_fields2 as TF  # noqa: E402
import test_inbox2_military as TI  # noqa: E402
from features import f_alarm  # noqa: E402
from planner_military_few import bare_last  # noqa: E402

harness.finish = finish
TW = TC.TW


def given(i, n=3):
    """A squad whose weapons are given and in nobody's hands (the bench's goblins, 23 Dec)."""
    q = TC.squad(i, 0, n)
    q["power"]["armed"] = n
    return q


@test("weapons given and none in hand, goblins in reach: into the shelter (the kill order the odds dropped read as sent)")
def _():
    for foes in (TC.GOBLINS, TC.GOBLINS[:1]):
        got = TC.play([given(300)], foes)[0][300]
        assert got.startswith("SSS") and "S-S" not in got, got                     # (old code: --------)
    got = TC.play([given(300), TC.squad(301, 3, 3)], TC.GOBLINS)[0]
    assert got[300].startswith("SSS"), got


@test("held off at the gate: the armed squad is posted there, the one with nothing in hand shelters; no alarm: as before")
def _():
    def go(alarm=True, held=0, guarding=False, **cfg):
        q = given(300)
        if held:
            q["power"].update(TC.squad(0, held, 3)["power"])
        if guarding:
            q.update(guarding=True, stationed={"x": 1, "y": 1, "z": 1}, ai_orders=1, orders=1)
        s = {"civ_alert": alarm, "civ_alert_ready": True, "settings": {}, "military": {"squads": [q, TC.squad(301, 3, 3)]},
             "date": {"year": 251, "tick": 0}}
        props = [] if guarding else [TW.Proposal("gate_guard", {"type": "guard_gate", "x": 1, "y": 1, "z": 1, "squads": [300, 301]}, "x", 0)]
        bare_last(s, None, dict(TW.CFG, **cfg), props, [])
        return [(p.action["type"], p.action["squads"]) for p in props]
    assert go() == [("guard_gate", [301]), ("shelter_squads", [300])]
    assert go(guarding=True) == [("shelter_squads", [300])]
    for kw in ({"alarm": False}, {"held": 3}, {"gear_bare_in_on": False}):
        assert go(**kw) == [("guard_gate", [300, 301])], kw


@test("the plan with a gate and five goblins held off: sheltered, let out to eat, sheltered; never posted bare-handed")
def _():
    real = TW.fort

    def gated(*a, **k):
        s = real(*a, **k)
        s["entrances"].update(scanned=True, entrances=[{"id": 1, "x": 108, "y": 149, "z": 170, "kind": "surface", "sealed": True,
                                                        "closed": True, "equipment": [{"id": 1}]}])
        return s
    TW.fort = gated
    try:
        got = TC.play([given(300), TC.squad(301, 3, 3)], [TW.foe(i, reach=False) for i in range(5)])[0]
    finally:
        TW.fort = real
    assert "G" not in got[300] and "SSS" in got[300] and "GGG" in got[301], got     # (old code: both G)


@test("lua: the order to the gate or the shelter, and the call at an arrival, leave a soldier at his weapon a few tiles off")
def _():
    lua, R = TF.rig()
    lua.execute("""local env = ...; env.df.job_type[7] = 'PickupEquipment'
        env.dfhack.items = {getPosition = function(it) if not it.x then error('unread') end return it.x, 1, 1 end}""",
                lua.eval("function(f) local i = 1 while true do local n, v = debug.getupvalue(f, i) if n == '_ENV' then return v end i = i + 1 end end")(R.drop))

    def one(x):
        u = R.unit(7)
        u.job.current_job["items"] = lua.execute("return {[0] = {item = {x = ...}}}", x)
        return u
    row = lambda u: lua.table_from([lua.table_from({"u": u, "d": 30, "soldier": True, "recruit": True})])  # noqa: E731
    for x, dropped in ((4, 0), (None, 0), (60, 1)):                                 # (old code: 1 for each)
        u = one(x)
        assert R.send(u) == dropped and (u.job.current_job is None) == bool(dropped), x
        assert R.call(row(one(x)), 0, True) == dropped, x
    assert R.send(R.unit(TF.FISH)) == 1


@test("lua: a drafted miner off his dig to fetch his weapon: the tile keeps its mark; a weapon nobody can walk to is swapped")
def _():
    TB.need()
    w = TB.World(soldiers=None)
    TB.give(w, TB.MAD, "ITEM_WEAPON_AXE_BATTLE")
    TB.give(w, 16787)
    w.squad(TB.MIL, TB.POT)
    w.lua.execute(r"""
        local W, helpers = ...
        local env, u = W.env, W.units[16786]
        env.df.job_type = {PickupEquipment = 1, Rest = 2, Drink = 3, Eat = 4, Dig = 9, [9] = 'Dig'}
        env.df.tile_dig_designation = {No = 0, Default = 1}
        W.des, W.block = {dig = 0}, {flags = {designated = false}}
        env.dfhack.maps.getTileFlags = function() return W.des end
        env.dfhack.maps.getTileBlock = function() return W.block end
        env.dfhack.job = {removeWorker = function() return false end, removeJob = function() u.job.current_job = nil return true end}
        W.M.assign_weapons = function(dry, n, away) W.away = away return {ok = true, assigned = 0} end
        for _, v in pairs(W.units) do v.job = v.job or {} end
        u.job = {current_job = {job_type = 9, pos = {x = 1, y = 2, z = 3}}}
        local H = setmetatable({PARTS = {}}, {__index = env})
        assert(load(helpers, 'helpers', 't', H))()
        W.mods['ai-util'].drop_job = H.drop_job""", w.W, (ROOT / "lua/ai-util-helpers.lua").read_text(encoding="utf-8"))
    w.mad()
    w.W.look(2)
    assert w.W.units[TB.MIL].job.current_job is None and w.W.des.dig == 1 and w.W.block.flags.designated is True
    assert w.W.away is True


@test("the alarm is not held on for an enemy that comes and goes with less than a meal a dwarf left (the food comes from outside)")
def _():
    base = TI.AR.BASE
    old = copy.deepcopy(base["stocks"])
    far = lambda d: 22 if d < 9 else 60  # noqa: E731
    try:
        for k in TI.planner.ALL_FOOD:
            base["stocks"][k] = 0
        assert TI.alarms(far, 5, days=14) == [(0, True), (10, False)]               # (old code: still up on day 13)
        base["stocks"]["prepared_meals"] = 1000
        assert TI.alarms(far, 5, days=14) == [(0, True), (13, False)]
    finally:
        base["stocks"] = old


@test("a long alarm with an unarmed soldier: the forges and furnaces are let into the shelter too, asked again when one is built")
def _():
    day = lambda d: d * TA.TICKS_PER_DAY / 100  # noqa: E731

    def ask(m, d, held=0, forges=1, cfg=None):
        out = []
        s = TA.fort(day(d), buildings={"workshops": {"Still": 1, "MetalsmithsForge": forges}, "stockpiles": 6})
        s["military"] = {"squads": [given(300)]}
        s["military"]["squads"][0]["power"].update(TC.squad(0, held, 3)["power"])
        f_alarm.work_rule(s, SimpleNamespace(memory=m, cfg=dict(TA.CFG, **(cfg or {}))), out, [])
        return [p.action for p in out]
    m = TA.raised()
    plain = {"type": "alarm_work_in", "clear": 40}
    assert ask(TA.raised(), 3, held=3) == [plain] and ask(TA.raised(), 3, cfg={"alarm_work_smithy_on": False}) == [plain]
    assert ask(m, 3) == [dict(plain, smithy=True)]
    f_alarm.record(plain, {"ok": True, "near_enemy": 0, "added": 9}, m, TA.R.abs_tick(TA.fort(day(3))))
    assert ask(m, 5) == [] and ask(m, 5, forges=2) == [dict(plain, smithy=True)]


@test("lua alarm_work_in: with smithy the forge and the smelter by the way in too, never near an enemy; without it, as before")
def _():
    def go(setup="", **a):
        L, E = TA.lua_world()
        L.globals().E = E
        L.execute("E.df.workshop_type[10] = 'MetalsmithsForge'; E.df.building_type.Furnace = 3; E.df.furnace_type = {[1] = 'Smelter', [2] = 'Kiln'};"
                  "E.unit(1, {citizen = true}); E.building(1, 10, 20, 20, 10); E.building(3, 1, 30, 30, 10); E.building(3, 2, 40, 40, 10);" + setup)
        return E.FEATURE.actions.alarm_work_in(L.table_from(a)), dict(E.tiles)
    r, tiles = go()
    assert r.ok and r.added == 0 and not tiles
    r, tiles = go(smithy=True)
    assert r.forges == 1 and tiles["21,21,10"] and tiles["31,31,10"] and "41,41,10" not in tiles
    r, tiles = go("E.unit(2, {danger = true, x = 25, y = 25})", smithy=True)
    assert r.added == 0 and not tiles


if __name__ == "__main__":
    finish()
