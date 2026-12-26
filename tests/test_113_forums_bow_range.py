"""(0.113 forums) A crossbow squad trains at its range alone (brain/planner_bow_range.py, lua gear_bow_barracks).
Fort B's squad 200 of the long game of 25 Dec: ranges 505 and 1138, barracks 249, 30 practice bolts beyond the reserve.

    python tests/test_113_forums_bow_range.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import test_106_gear as G  # noqa: E402
import test_1091_drafts as D  # noqa: E402
import test_1095_barracks as B  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_bow_range import practice_bolts  # noqa: E402
from features.f_gear import FEATURE as GEAR  # noqa: E402
from effects import forums_bow_range as E  # noqa: E402

CFG = D.PLANNER_CONFIG


def fort_b(day=0, barracks=True, bolts=317, **kw):
    q = D.squad(200, 10)
    q.update(ai_uniform="Crossbows, metal armor", routine="Constant training", orders=0, ai_orders=0,
             ammo={"units": bolts, "reserve_units": 287, "reserve": 400, "specs": 2, "wanted": 500})
    q.update(kw)
    m = D.squad(215, 10)
    m["ai_uniform"] = "Melee, metal armor"
    s = D.at(124, [q, m], total=99, adults=95)
    s["military"]["barracks"] = [{"id": 249, "squads": [200, 215] if barracks else [215], **({} if barracks else {"left": [200]})}]
    s["military"]["ranges"] = [{"id": 505, "squads": [200]}, {"id": 1138, "squads": [200]}]
    s["army"] = {"trades": True, "squads": [{"id": i, "here": 10, "vets": 0, "walks": [], "no_walk": []} for i in (200, 215)]}
    s["date"] = dict(s["date"], year=258 + day // 336, tick=(day % 336) * D.DAY)
    return s


def rooms(s, m=None):
    m = m or Memory()
    GEAR["note_cycle"](s, m, CFG)                      # (the overseer runs it before planning)
    return [p.action for p in plan(s, m)[0] if p.action.get("type") in ("gear_bow_barracks", "squad_barracks")]


@test("B's crossbow squad leaves the barracks and is not given it back; the melee squad stays")
def _():
    assert practice_bolts(fort_b()["military"]["squads"][0]) == 30
    assert rooms(fort_b()) == [{"type": "gear_bow_barracks", "squad_id": 200, "zone_id": 249}], rooms(fort_b())
    assert rooms(fort_b(barracks=False)) == []


@test("not under orders, off duty, without bolts or bolts unread, with no range it can walk to, or in an alarm")
def _():
    assert rooms(fort_b(orders=1)) == [] == rooms(fort_b(bolts=290))
    s = fort_b()
    s["military"]["squads"][0]["routine"] = "Ready"
    assert rooms(s) == []
    s = fort_b()
    s["military"]["squads"][0].pop("ammo")
    assert rooms(s) == []
    s = fort_b()
    s["army"]["squads"][0]["no_walk"] = [505, 1138]
    assert not [a for a in rooms(s) if a["type"] == "gear_bow_barracks"]
    s = fort_b()
    s["civ_alert"] = True
    assert rooms(s) == []


@test("nothing to shoot for 28 days: a barracks again; a few bolts change nothing; switch off: as before")
def _():
    m = Memory()
    assert rooms(fort_b(0, barracks=False, bolts=287), m) == []
    assert rooms(fort_b(20, barracks=False, bolts=292), m) == []          # 5 bolts: neither dry nor enough
    back = [{"type": "squad_barracks", "squad_id": 200, "zone_id": 249, "walk": True}]
    assert rooms(fort_b(29, barracks=False, bolts=287), m) == back
    assert rooms(fort_b(40, bolts=317), m)[0]["type"] == "gear_bow_barracks"
    CFG["gear_bow_range_on"] = False
    try:
        assert rooms(fort_b()) == [] and rooms(fort_b(barracks=False)) == back
    finally:
        CFG["gear_bow_range_on"] = True


@test("the effect: seen once the barracks' list is without the squad")
def _():
    act = {"type": "gear_bow_barracks", "squad_id": 200, "zone_id": 249}
    f = E.EFFECTS[0]["check"]
    assert f(None, fort_b(), act, {}) is False and f(None, fort_b(barracks=False), act, {}) is True
    assert f(None, {}, act, {}) is None
    s = fort_b()
    s["military"]["squads"][0]["power"] = {"bow": 4.6}
    assert E.MEASURES[0]["read"](s) == 4.6


LUA = B.CASE.split("assert(MIL.assign_barracks(10, 1).ok")[0] + r"""
local bow = F.FEATURE.actions.gear_bow_barracks
zones[3].type = 2
base.df.global.world.buildings.other.ZONE_BARRACKS = zl(zones[1], zones[2])
base.df.global.world.buildings.other.ACTIVITY_ZONE = zl(zones[1], zones[2], zones[3])
assert(MIL.assign_barracks(10, 1).ok and rooms[1] == 14)
assert(bow({squad_id = 10, zone_id = 1}).rejected and rooms[1] == 14, 'no range: it keeps its barracks')
assert(MIL.assign_barracks(10, 3).ok and rooms[3] == 2)
assert(bow({squad_id = 10, zone_id = 3}).rejected and rooms[3] == 2, 'a range is no barracks')
assert(bow({squad_id = 10, zone_id = 1, dry_run = true}).dry_run and rooms[1] == 14)
base.dfhack.maps.canWalkBetween = function() return false end
assert(bow({squad_id = 10, zone_id = 1}).rejected and rooms[1] == 14, 'a range out of reach')
base.dfhack.maps.canWalkBetween = function() return true end
local r = bow({squad_id = 10, zone_id = 1})
assert(r.ok and rooms[1] == 12 and rooms[3] == 2, r.error)
local b = MIL.barracks_report()
assert(#b[1].squads == 0 and b[1].left[1] == 10)
assert(bow({squad_id = 10, zone_id = 1}).rejected, 'done once')
assert(MIL.assign_barracks(10, 1).ok and rooms[1] == 14, 'given back, its gear use kept')
return 'ok'
"""


@test("lua: only the training use goes, and only while a range it can walk to has the squad")
def _():
    feat = (ROOT / "lua" / "ai-feat-gear.lua").read_text(encoding="utf-8")
    assert G.lua(LUA, module_src("ai-military.lua"), feat) == "ok"


if __name__ == "__main__":
    raise SystemExit(finish())
