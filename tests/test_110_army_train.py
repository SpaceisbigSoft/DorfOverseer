"""(0.110 1.7) Every squad trains (brain/planner_squads_train.py): a room it can walk to, the empty
ranges used, each squad's skill in the journal.

    python tests/test_110_army_train.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_squads_train as ST  # noqa: E402
from planner import Memory, plan  # noqa: E402
import test_110_army_size as A  # noqa: E402
import test_1091_drafts as D  # noqa: E402

CFG = D.PLANNER_CONFIG


def fort(day=0, rooms=None, no_walk=None):
    """Fort A's eight squads; `rooms` {zone: [squads]}, `no_walk` {squad: [zones]}."""
    s = A.fort_a(day)
    mil = s["military"]
    for b in mil["barracks"]:
        b.pop("drill", None)
        b["squads"] = [i for i, z in (rooms or {}).items() if z == b["id"]] if rooms is not None else b["squads"]
    for r in s["army"]["squads"]:
        r["no_walk"] = list((no_walk or {}).get(r["id"], []))
    return s


ALL = {189: 256, 207: 256, 210: 392, 211: 718, 213: 392, 214: 718, 218: 1148, 233: 1148}


def given(s, m=None):
    return [p.action for p in plan(s, m or Memory())[0] if p.action.get("type") == "squad_barracks"]


@test("a squad without a barracks gets the emptiest it can walk to; none it can walk to: not asked")
def _():
    rooms = {k: v for k, v in ALL.items() if k != 211}
    near = given(fort(rooms=rooms))
    assert near == [{"type": "squad_barracks", "squad_id": 211, "zone_id": 234, "walk": True}], near
    s = fort(rooms=rooms, no_walk={211: [234, 256, 718]})
    assert given(s)[0]["zone_id"] == 392
    s = fort(rooms=rooms, no_walk={211: [234, 256, 392, 718, 1148]})
    assert not [a for a in given(s) if a["squad_id"] == 211]
    CFG["gear_walk_on"] = False
    try:
        assert given(s) == [{"type": "squad_barracks", "squad_id": 211, "zone_id": 234}]
    finally:
        CFG["gear_walk_on"] = True


@test("its barracks out of reach for three days on end: another; for a day: nothing")
def _():
    m, cut = Memory(), {211: [718]}
    for day, want in ((0, 0), (1, 0), (4, 1)):
        s = fort(day, ALL, cut)
        ST.note_skill(s, m, CFG)
        got = [a for a in given(s, m) if a["squad_id"] == 211]
        assert len(got) == want, (day, got)
    ST.note_skill(fort(5, ALL), m, CFG)                          # joined again
    s = fort(6, ALL, cut)
    ST.note_skill(s, m, CFG)
    assert not [a for a in given(s, m) if a["squad_id"] == 211]


@test("review: a room the game refused is not asked again for weeks: another, then the next squad's turn")
def _():
    m, s = Memory(), None
    for day in (0, 4):
        s = fort(day, ALL, {211: [718], 214: [718]})
        ST.note_skill(s, m, CFG)
    seen = []
    for _i in range(6):
        a = given(s, m)
        if not a:
            break
        seen.append((a[0]["squad_id"], a[0]["zone_id"]))
        ST.book_room(a[0], {"ok": False}, m, D.abs_tick(s))
    assert len(set(seen)) == len(seen) and {i for i, _z in seen} >= {211, 214}, seen


@test("review: the only barracks out of a squad's reach for days: a training ground in a hall for it, not for a day")
def _():
    m = Memory()
    for day, want in ((0, []), (4, [211])):
        s = fort(day, {k: 256 for k in ALL}, {211: [256], 189: []})
        s["military"]["barracks"] = [b for b in s["military"]["barracks"] if b["id"] == 256]
        ST.note_skill(s, m, CFG)
        got = [p.action["squad_id"] for p in plan(s, m)[0] if p.action.get("type") == "gear_drill_zone"]
        assert got == want, (day, got)
    s["military"]["barracks"].append({"id": 999, "squads": [211], "drill": True})     # it has one: not moved to what it can't reach
    p = plan(s, m)[0]
    assert not [x.action for x in p if x.action.get("type") in ("gear_drill_zone", "gear_barracks_move")
                and x.action["squad_id"] == 211]


@test("run200: three of four ranges empty: the crossbow squad gets a second one, not a third")
def _():
    s = fort(0, ALL)
    got = given(s)
    assert got == [{"type": "squad_barracks", "squad_id": 207, "zone_id": 1186, "walk": True}], got
    s["military"]["ranges"][1]["squads"] = [207]
    assert given(s) == []


@test("the journal: skill, gain and days without a room for each squad once a month; the flat one named")
def _():
    from features.f_gear import FEATURE
    m, lines = Memory(), []
    rooms = {k: v for k, v in ALL.items() if k != 218}
    for day in range(0, 120, 4):
        s = fort(day, rooms)
        for q in s["military"]["squads"]:
            if q["id"] == 189:
                q["power"]["skill"] = round(1.3 + day * 0.05, 1)
        FEATURE["note_cycle"](s, m, CFG)
        lines += [x for x in FEATURE["journal"](s, m) if x["kind"] == "army_skill"]
    assert len(lines) == 5, len(lines)
    r = {x["id"]: x for x in lines[-1]["squads"]}
    assert r[189]["gain"] == 4.2 and r[211]["gain"] == 0.0 and r[218]["days_without"] == 112, r
    assert "218: skill 0" in lines[-1]["text"] and "112 days without" in lines[-1]["text"], lines[-1]["text"]
    notes = []
    ST.flat_squads(s, SimpleNamespace(cfg=CFG, memory=m), [], notes)
    assert len(notes) == 2 and "211" in notes[1], notes              # (218 has no room: said by the line)


@test("lua: an empty row at a range is no squad; no walk, no room")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-military-duty.lua").read_text(encoding="utf-8")
    a, b = src.index("BARRACKS_FLAGS = "), src.index("-- --- the defence test")
    assert LuaRuntime(unpack_returned_tuples=True).execute(r"""
    local src = ...
    local walk, given = false, 0
    local zone = {id = 5, type = 2, squad_room_info = {{squad_id = 1, mode = {whole = 0}}, {squad_id = 2, mode = {whole = 2}}}}
    local env = setmetatable({df = {civzone_type = {ArcheryRange = 2, Barracks = 1}, squad = {find = function() return {} end},
        building = {find = function() return zone end}, global = {world = {buildings = {other = {ACTIVITY_ZONE = {zone}}}}}},
        dfhack = {military = {updateRoomAssignments = function() given = given + 1; zone.squad_room_info[1].mode.whole = 2 end}},
        reqscript = function() return {squad_walks = function() return walk end} end}, {__index = _G})
    assert(load(src, 'duty', 't', env))()
    local r = env.ranges_report()[1]
    assert(#r.squads == 1 and r.squads[1] == 2 and r.left[1] == 1)
    assert(env.assign_barracks(1, 5, false, true).error:find('cannot walk') and given == 0)
    walk = nil                                              -- nobody of them on the map: not known
    assert(env.assign_barracks(1, 5, false, true).ok and given == 1)
    return 'ok'
    """, src[a:b]) == "ok"


if __name__ == "__main__":
    raise SystemExit(finish())
