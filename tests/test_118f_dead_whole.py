"""(0.118f, 2.4) The fort's own dead traced whole: who lies there, a tomb for a pet, those outside, a slab for the long unburied.

    python tests/test_118f_dead_whole.py

The games of 26 and 27 Dec: "our own dead indoors up to 710 days" was item 61029 in B's hospital, Kogan, a cavy sow (states/256-spring.json
`miasma.items`: "Kogan Nåzomsazir's corpse", journal: died of hunger in 255, tame). B's two outside had a tomb and no job for a year while the
order to gather from outside was off; it on, they were buried within 40 days. Stâkud of the new Deep mine lay 205 days in reach and rose as a ghost.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

from effects import health_bodies as EB  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_industry import _disposal_rules  # noqa: E402
from planner_core import player_rules  # noqa: E402
import test_110_health_bodies as TB  # noqa: E402
import test_118_bodies_own as OWN  # noqa: E402
import test_r47_welfare as TW  # noqa: E402
import test_r99_bodies_dump as TD  # noqa: E402

TOMBS = r'''
local env, W = ...
local U, old = env.reqscript('ai-util'), env.reqscript
U.corpse_side = function(it) return it.side or 'own' end
U.corpse_was_pet = function(it) return it.pet == true end
W.zones = {}
function W.tomb(id, o)
  o = o or {}
  local z = {id = id, free = not o.full, zone_settings = {tomb = {flags = {no_pets = o.pets ~= true, no_citizens = false}}}}
  W.zones[#W.zones + 1] = z
  return z
end
env.df.global.world.buildings.other.ZONE_TOMB = W.zones
env.reqscript = function(n)
  if n == 'ai-welfare' then return {tomb_owners = function() return {[77] = true} end, tomb_free = function(z) return z.free and {centerx = 1, centery = 1, z = 1} end,
                                    tomb_state_of = function() return 'other', true end} end
  if n == 'ai-bridge' then return {in_ai_tombs = function() return true end} end
  return old(n)
end
'''


def world():
    env, w, add, clear, bury = OWN.world()
    lua_run = env.load(TOMBS, "tombs")
    (lua_run[0] if isinstance(lua_run, tuple) else lua_run)(env, w)
    return env, w, add, clear, bury


@test("lua: a pet and a stranger are not the fort's own dead; ours first in the list; what stands in the tomb of one with no job")
def _():
    env, w, add, _c, _b = world()
    kogan, visitor, out = add(61029, "CORPSE", 5, own=True), add(2, "CORPSE", 150, own=True), add(3, "CORPSE", 151, own=True)
    kogan.side, kogan.pet, visitor.side, out.unit_id = "other", True, "other", 77
    env.report()
    w.now += 4 * 1200
    o = env.report().own
    assert (o.n, o.indoors, o.indoors3, o.oldest_days, o.others, o.tomb_no_job) == (1, 0, 0, 0, 1, 1), dict(o)
    assert (o.pets.n, o.pets.indoors3, o.pets.oldest_days) == (1, 1, 4), dict(o.pets)
    assert (o.outside, o.outside_tomb) == (1, 1), dict(o)
    assert [(r.id, r.who) for r in o.list.values()] == [(3, None), (61029, "pet"), (2, "other")], "(0.119) ours first"
    row = [r for r in o.list.values() if r.id == 3][0]
    assert (row.coffin, row.walk, row.who) == ("other", True, None), dict(row)


@test("lua: a tomb is opened for a pet that waits; the dwarves keep three; one open already is enough; a dry run and an alert open none")
def _():
    env, w, add, clear, _b = world()
    ewe = add(1, "CORPSE", 5, own=True)
    ewe.side, ewe.pet = "other", True
    zones = [w.tomb(i) for i in range(3)]
    env.report()
    w.now += 3 * 1200
    assert env.report().own.pets.want == 0, "the dwarves' last three stay theirs"
    zones.append(w.tomb(9))
    assert env.report().own.pets.want == 1
    clear(pets=True, dry_run=True), clear(pets=True, haul=False), clear()
    assert all(z.zone_settings.tomb.flags.no_pets for z in zones)
    r = clear(pets=True)
    assert r.ok and r.pet_tombs == 1 and sum(not z.zone_settings.tomb.flags.no_pets for z in zones) == 1
    p = env.report().own.pets
    assert (p.open, p.want) == (1, 0)


@test("lua: ours outside: not beside a danger, not after 56 days (the order would stand open for good)")
def _():
    env, w, add, _c, bury = world()
    add(1, "CORPSE", 150, own=True), bury(11, add(2, "CORPSE", 150, own=True))
    assert env.report().own.outside == 2, "one whose job waits is still to be fetched"
    w.danger = 150
    assert env.report().own.outside == 0
    w.danger = None
    w.now += 56 * 1200
    assert env.report().own.outside == 1, "(0.118y) only the one whose job still stands"
    w.now += 280 * 1200
    assert env.report().own.outside == 0


PETS = dict(OWN.B256, indoors3=0, first=0, pets={"n": 1, "indoors": 1, "indoors3": 1, "oldest_days": 710, "open": 0, "want": 1})


@test("brain: a waiting pet asks for its tomb; switched off, in an alert or with none to open: not; measured apart")
def _():
    quiet = dict(TB.BODIES, mark=0, unmark=0, first=0, rot=0)
    acts, notes = TB.rules(TB.real(bodies=dict(quiet, own=PETS)))
    assert [a["type"] for a in acts] == ["bodies_clear"] and acts[0]["pets"] is True, acts
    assert any("1 dead pet(s)" in n and "710 days" in n for n in notes) and not any("fort's own dead have" in n for n in notes), notes
    assert TB.rules(TB.real(bodies=dict(quiet, own=PETS)), health_bodies_pets_on=False)[0] == []
    assert TB.rules(TB.real(bodies=dict(quiet, own=PETS), civ_alert=True))[0] == []
    read = {m["name"]: m["read"] for m in EB.MEASURES}
    r = {"bodies": {"own": PETS}}
    assert read["the fort's own dead indoors over 3 days"](r) == 0 and read["dead pets indoors over 3 days"](r) == 1
    assert read["dead pets indoors over 3 days"]({"bodies": {"own": OWN.B256}}) is None


def ask(own, standing=0, m=None, cfg=None, **dead):
    s = TD.st(disposal=dict(TD.B_DISPOSAL, marked_dump_outside=0), **dead)
    s["dead"]["standing"]["gather_refuse_outside"] = standing
    s["bodies"] = {"own": own}
    props = []
    _disposal_rules(s, dict(PLANNER_CONFIG, **(cfg or {})), props, [], m or Memory(), player_rules(s))
    return {p.rule: p for p in props}


@test("brain: B's two outside with a tomb and nothing marked: the order goes on, and stays on while they lie there")
def _():
    two = {"outside": 2, "outside_tomb": 2}
    p = ask(two).get("disposal_outside")
    assert p and p.action["orders"] == {"gather_refuse_outside": 1} and "2 of the fort's own dead lie outside" in p.reason, p
    assert "disposal_outside" not in ask({"outside": 0, "outside_tomb": 0})
    assert "disposal_outside" not in ask(two, cfg={"health_bodies_fetch_on": False})
    assert "disposal_outside" not in ask({"outside": 1, "outside_tomb": 0}, free_tombs=0), "no tomb for him: nobody is sent"
    m = Memory()
    m.last_fired["disposal_outside"] = 264 * 403200 + 290000
    assert "disposal_outside_off" in ask({"outside": 0}, 1, m) and "disposal_outside_off" not in ask(two, 1, m)


@test("lua: one in reach, dead a month and in no coffin, gets a slab when asked for (lying); a fresh one, or not asked: not")
def _():
    lua, env, w = TW.lua_world()
    TW.dead_fort(lua, w)
    w.byid[8].counters = TW.T(lua, {"death_id": 5})
    env.df.incident = TW.T(lua, {"find": lambda i: TW.T(lua, {"event_year": 261, "event_time": 403200 - 20 * 1200})})
    assert env.dead_scan(True).lying == 0
    env.df.incident.find = lambda i: TW.T(lua, {"event_year": 261, "event_time": 403200 - 28 * 1200})
    d = env.dead_scan(True)
    assert (d.lying, d.total, d.wanting) == (1, 4, 2), (d.lying, d.total, d.wanting)
    assert "Lying" not in TW.py(env.engrave_memorials(5, True))["ordered"]
    assert TW.py(env.engrave_memorials(5, True, False, True))["ordered"][-1] == "Lying"


@test("brain: the long unburied lead to slabs ahead, lying asked for; switched off, or none: as before")
def _():
    dead = {"unburied": 1, "free_tombs": 5, "unreachable_dead": 0, "memorials_wanted": 0, "memorials_lying": 1, "ghosts": 0}
    got = TW.by(TW.run(TW.st(dead, stocks={"wood": 0, "stone_usable": 500}), Memory())[0], "slabs_ahead")
    assert got and got[0].action == {"type": "engrave_memorials", "max": 1, "lying": True} and "1 of the fort's dead have lain" in got[0].reason, got
    assert not TW.by(TW.run(TW.st(dict(dead, memorials_lying=0)), Memory())[0], "slabs_ahead")
    old = PLANNER_CONFIG["burial_lying_slab_on"]
    try:
        PLANNER_CONFIG["burial_lying_slab_on"] = TW.CFG["burial_lying_slab_on"] = False
        assert not TW.by(TW.run(TW.st(dead), Memory())[0], "slabs_ahead")
    finally:
        PLANNER_CONFIG["burial_lying_slab_on"] = TW.CFG["burial_lying_slab_on"] = old


if __name__ == "__main__":
    finish()
