"""(0.109.5) Stone the masons turn down is no stone (brain/planner_stone_word.py), with the numbers of the
fort of 24 Dec: 22 boulders counted, 27 stone carvers, every stone job dropped, no quarry, the tables cancelled.

    python tests/test_1095_stone_word.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))
from harness import finish, test  # noqa: E402

from order_check import order_feasible  # noqa: E402
from planner import note_cycle  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402
from planner_industry_stone import _stone_rule  # noqa: E402

DAY = 1200
WHY = "Needs non-economic hard stone boulders"


def fort(day=100, usable=22, n=2, ago=1, kaolin=112, **su):
    s = {"date": {"year": 258, "tick": day * DAY}, "bridge_version": "0.109.5",
         "stone_use": {"usable": usable, "in_job": 0, "forbidden": 0,
                       "economic": {"KAOLINITE": {"n": kaolin}, "HEMATITE": {"n": 20, "ore": True}}, **su},
         "stocks": {"boulders": 340}, "labor": {"dig": 5}, "orders": [], "mood_help": {},
         "buildings": {"workshops": {"Masons": 3}}, "dwarves": {"total": 105}}
    if n:
        s["mood_help"]["cancels"] = [{"job": "Make rock table", "n": n, "why": WHY, "tick": abs_tick(s) - ago * DAY}]
    return s


def rule(s, m, cfg=PLANNER_CONFIG):
    out, notes = [], []
    _stone_rule(s, m, cfg, out, notes)
    return [p.action for p in out]


@test("22 boulders counted and every stone job dropped: none usable; the economic stone nothing else needs is allowed, "
      "or a quarry dug; a table order is held for want of stone, not of a worker")
def _():
    s, m = fort(), Memory()
    notes = note_cycle(s, m)
    assert s["stone_use"]["usable"] == 0 and s["stone_use"]["counted"] == 22, s["stone_use"]
    assert any("none the masons can use" in x for x in notes), notes
    assert {"type": "allow_stone", "stone": "KAOLINITE"} in rule(s, m), rule(s, m)
    chk = order_feasible("stone_table", s)
    assert chk.get("missing") == "inputs", chk
    s, m = fort(kaolin=0), Memory()
    note_cycle(s, m)
    assert [a["type"] for a in rule(s, m)][:1] == ["quarry"], rule(s, m)


@test("stone that comes after counts; the same report read twice changes nothing; no refusal for 28 days: the count again")
def _():
    m = Memory()
    note_cycle(fort(), m)
    s = fort(day=104, usable=30, n=0)
    note_cycle(s, m)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 8 and s["stone_use"]["counted"] == 30, s["stone_use"]
    assert order_feasible("stone_table", s)["ok"]
    s = fort(day=130, n=0)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 22, s["stone_use"]


@test("a boulder dug since the refusal is not one refused")
def _():
    m = Memory()
    note_cycle(fort(n=0), m)
    s = fort(day=102, usable=28)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 6, s["stone_use"]


@test("one dropped job (another took the boulder), another material, or the switch off: the count as it is")
def _():
    for s, cfg in ((fort(n=1), PLANNER_CONFIG), (fort(n=0), PLANNER_CONFIG),
                   (fort(), {**PLANNER_CONFIG, "orders_stone_word_on": False})):
        note_cycle(s, Memory(), cfg)
        assert s["stone_use"]["usable"] == 22 and "counted" not in s["stone_use"], s["stone_use"]
    s = fort()
    s["mood_help"]["cancels"][0]["why"] = "Needs plump helmet spawn"
    note_cycle(s, Memory())
    assert s["stone_use"]["usable"] == 22


@test("the switch turned off later gives the count back")
def _():
    s, m = fort(), Memory()
    note_cycle(s, m)
    note_cycle(s, m, {**PLANNER_CONFIG, "orders_stone_word_on": False})
    assert s["stone_use"]["usable"] == 22 and "counted" not in s["stone_use"], s["stone_use"]


@test("review: refused while the civilians were kept in (the alarm): the stone lies outside, it isn't gone; refused later: it is")
def _():
    m = Memory()
    s = fort(day=100, usable=22, n=9)
    s["civ_alert"] = True
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 22, s["stone_use"]
    s = fort(day=102, n=9, ago=2)                  # over; the bridge's row still holds its refusals
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 22, s["stone_use"]
    s = fort(day=106, n=2)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 0, s["stone_use"]


@test("review: one shop's refusals in a fort full of stone: only what no dwarf can walk to is left out, no other stone allowed")
def _():
    for su, left in (({"reach": 300}, 300), ({}, 322)):
        s, m = fort(usable=322, n=9, **su), Memory()
        note_cycle(s, m)
        assert s["stone_use"]["usable"] == left, s["stone_use"]
        assert not any(a["type"] in ("allow_stone", "quarry") for a in rule(s, m)), rule(s, m)
    # the fort of 24 Dec after kaolinite was allowed, one shop still refusing: not written off in its turn
    m = Memory()
    note_cycle(fort(), m)
    note_cycle(fort(day=102, usable=134, n=0), m)
    s = fort(day=104, usable=134, reach=112)
    note_cycle(s, m)
    assert s["stone_use"]["usable"] == 112, s["stone_use"]


@test("review: a refusal between a quarry's start and its count is no failed quarry")
def _():
    m = Memory()
    note_cycle(fort(n=0), m)
    m.quarry_seen = {"tick": abs_tick(fort(n=0)), "tiles": 30, "before": 22, "forbidden_before": 0, "settled": False,
                     "strikes": 0, "pauses": 0}
    s = fort(day=101, usable=30, quarry={"pending": 0, "dug": 30, "tiles": 30})
    note_cycle(s, m)
    assert m.quarry_seen["gain"] == 8 and m.quarry_seen["strikes"] == 0, m.quarry_seen


REACH = r"""
local env, H = ...
local df = H.df
df.global.plotinfo.economic_stone = {}
local function boulder(x) return {flags = {}, mat_type = 0, mat_index = 0, at = x, getStackSize = function() return 1 end,
    getMaterial = function() return 0 end, getMaterialIndex = function() return 0 end} end
df.global.world.items = {other = {BOULDER = {boulder(1), boulder(2), boulder(3)}}}
df.global.world.raws.inorganics.all = {[0] = {id = 'GRANITE', metal_ore = {mat_index = {}}, material = {reaction_class = {}}}}
H.dfhack.items = H.dfhack.items or {}
H.dfhack.items.getPosition = function(it) return it.at, 5, 6 end
H.dfhack.maps = H.dfhack.maps or {}
H.dfhack.maps.getWalkableGroup = function(p) return p.x == 1 and 7 or 9 end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.citizen_walk_groups = function() return {[7] = true} end
env.REPORT_MEMO = nil
local u = env.get_stone_use()
return u.usable, u.reach, u.far and #u.far, u.far and u.far[1].group
"""


@test("the bridge: how much of the ordinary stone lies where a citizen can walk to, and where the rest lies")
def _():
    import test_r33_bridge as R
    got = R.LUA.execute(REACH, R.H.module(), R.H)
    assert tuple(got) == (3, 1, 2, 9), got


if __name__ == "__main__":
    finish()
