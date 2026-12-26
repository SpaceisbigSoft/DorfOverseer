"""(0.109.5) What the fort has shut away pauses no work of the ruler's. The bench of 24 Dec (0.109.4, slot D):
the House of Ink, a library hall, was suspended and resumed 8 times in 70 days, for a forgotten beast 800 days
behind the cavern seal and for the fort's two cursed dwarves, walled in before each full moon.

    python tests/test_1095_ruler_pauses.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
from ruler_fake import World, unlive  # noqa: E402
import game_speed  # noqa: E402
import ruler_place as RP  # noqa: E402
import test_109_ruler_place as TP  # noqa: E402
from planner_config import PLANNER_CONFIG  # noqa: E402

QUEEN, PLANTER, ARSTRUK = 17598, 17794, 16704
# the run's own report of 1 Granite 258: both walled in, the moon just past
WERE = {"count": 2, "moon_phase": 1, "changes": [{"phase": 27, "tick": 103993651}, {"phase": 27, "tick": 104024596}], "cells": [],
        "list": [{"by_syndrome": True, "cell": True, "cell_kind": "vault", "id": i, "locked": True, "sealed": True, "name": n}
                 for i, n in ((QUEEN, "Monom, queen"), (PLANTER, "Led, Planter"))]}
BEAST = {"id": ARSTRUK, "name": "Arstruk, Forgotten Beast", "kinds": ["ForgottenBeast"], "great_danger": True, "hostile": True,
         "flier": True, "destroyer": True, "invader": False, "layer": "Cavern1", "distance_to_nearest_dwarf": 112,
         "pos": {"x": 138, "y": 211, "z": 123}}


def report(**more) -> dict:
    return {"others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0}, "civ_alert": False,
            "threats": {"were": copy.deepcopy(WERE)}, "world": {}, "tantrums": {"loose": 0, "berserk": 0},
            "hazards": {"berserk": []}, "military": {}, "projects": {"open": []}, **more}


def beast(below=True, **row) -> dict:
    return report(others_on_map={"threats": [dict(BEAST, **row)], "threats_that_can_reach_dwarves": 0},
                  projects={"open": [], **({"ruler_below": [ARSTRUK]} if below else {})})


def changed(**row) -> dict:
    s = report(hazards={"berserk": [{"id": QUEEN, "name": "Monom, Werepanther queen", "changed": True}]})
    s["threats"]["were"]["list"][0].update(row)
    return s


def near_moon() -> dict:
    s = report()
    s["threats"]["were"]["moon_phase"] = 26
    for x in s["threats"]["were"]["list"]:
        x.pop("sealed"), x.pop("locked")
    return s


@test("the bench's three causes stop his work no more; the fort's own reading (the game's speed) is as it was: "
      "(0.115) but for the changed in a sealed and locked cell, no berserk dwarf loose for anybody")
def _():
    assert game_speed.danger(changed()) == "" == RP.danger(changed())
    for loose in (dict(sealed=None), dict(sealed=False), dict(locked=None), dict(locked=False)):      # a cell not known to hold
        assert game_speed.danger(changed(**loose)) in ("a berserk dwarf loose", "a werebeast is loose"), (loose, game_speed.danger(changed(**loose)))
    mad = report(hazards={"berserk": [{"id": 5, "name": "Urist"}]})
    assert game_speed.danger(mad) == "a berserk dwarf loose", "a berserk dwarf in no cell"
    for s, words in ((beast(), "a great danger on the map"), (near_moon(), "a cursed dwarf near the change")):
        assert game_speed.danger(s) == words, (words, game_speed.danger(s))
        assert RP.danger(s) == "", (words, RP.danger(s))
        PLANNER_CONFIG["ruler_shut_danger_on"] = False
        try:
            assert RP.danger(s) == words
        finally:
            PLANNER_CONFIG["ruler_shut_danger_on"] = True


@test("a true danger still stops it: the beast near, unsealed, its way open or up in the fort; an invader; the alarm; "
      "the cursed changed and loose, a berserk dwarf, a cursed list or a moon unread; the seal's recall")
def _():
    recall = near_moon()
    recall["threats"]["cavern_recall"] = {"on": True}
    unread = near_moon()
    unread["threats"]["were"]["moon_phase"] = None
    mad = report(hazards={"berserk": [{"id": 5, "name": "Urist"}]})
    for s in (beast(distance_to_nearest_dwarf=40), beast(distance_to_nearest_dwarf=None), beast(below=False),
              beast(can_reach_dwarves=True), beast(layer="upper_levels"), beast(invader=True), dict(beast(), civ_alert=True),
              changed(sealed=None), changed(locked=None), mad, unread, recall,
              report(threats={"were": "?"})):
        assert RP.danger(s), s
    two = beast()
    two["others_on_map"]["threats"].append(dict(BEAST, id=7))
    assert RP.danger(two) == "a great danger on the map"


@test("a lease through the bench's months (the beast in and out of sight, the moon): no pause; loose: paused, then resumed")
def _():
    state, now = World.state, {"like": None}

    def with_danger(self, *a, **k):
        s = state(self, *a, **k)
        if now["like"]:
            for key in ("others_on_map", "hazards"):
                s[key] = copy.deepcopy(now["like"][key])
            s["threats"] = dict(s.get("threats") or {}, were=copy.deepcopy(now["like"]["threats"]["were"]))
            s.setdefault("projects", {})["ruler_below"] = now["like"]["projects"].get("ruler_below")
        return s
    World.state = with_danger
    try:
        w = World().install()
        w.run(3)
        assert w.book["leases"][0]["state"] == "open"
        for like in (near_moon(), changed(), None, beast(), None, beast(), changed(), None):
            now["like"] = like
            w.run(1)
            assert not w.what("suspended"), like
        now["like"] = changed(sealed=None)
        w.run(1)
        assert len(w.what("suspended")) == 1 and w.what("resumed") == []
        now["like"] = None
        w.run(3)
        assert len(w.what("suspended")) == len(w.what("resumed")) == 1
    finally:
        World.state = state
        unlive()


FORT = """
  df = {global = {plotinfo = {alerts = {civ_alert_idx = 0}}, world = {units = {active = {}}}}, mood_type = {Berserk = 6}}
  local S
  df.building = {find = function(id) return S.doors[id] end}
  local function flag(k) return function(u) return u[k] == true end end
  dfhack.units = {isDead = flag('dead'), isCitizen = flag('citizen'), isInvader = flag('invader'), isHidden = flag('hidden'),
    isDanger = function() return true end, isGreatDanger = flag('great'), isAgitated = flag('agitated'),
    getPosition = function(u) return u.x, u.y, u.z end}
  dfhack.maps = dfhack.maps or {}
  dfhack.maps.getTileFlags = function(x, y, z) return {feature_global = z <= 146} end
  dfhack.maps.getTileBlock = function(x, y, z) return {global_feature = z <= 146 and 3 or -1} end
  local T = {load_state = function() return {cells = S.cells, sealed = S.sealed} end,
    cell_sealed = function(c, u) return c.shut == true end, cavern_gids = function() return S.gids end,
    on_cavern_tile = function(x, y, z, gids) return z <= 146 end}
  reqscript = function(n) return n == 'ai-threats' and T or error('no script of that name: ' .. n) end
  return function(B, unit, set)
    S = {doors = {[1] = {door_flags = {forbidden = true}}, [2] = {door_flags = {closed = true}}},
         sealed = {['all caverns'] = {ids = {1}, pulled = {['2'] = 9}}}, gids = {[3] = true}, cells = {}, dwarf = {x = 138, y = 180, z = 158}}
    if set then set(S) end
    B.citizen_positions = function() return {S.dwarf} end
    B.citizen_groups = function() return {[1] = true} end
    B.walk_group = function() return unit.g or 0 end
    unit.id, unit.flags1 = 16704, {}
    unit.enemy = {normal_race = unit.were and 1 or -1, race = 1, caste_flags = {FLIER = true}}
    unit.race = unit.were and 2 or 1
    df.global.world.units.active = {unit}
    return B.ruler_danger(), #B.ruler_below()
  end"""


def fort():
    lua, B, _W, _go = TP.builder(None)
    run = lua.execute(FORT)
    return lambda unit, change="": run(B, lua.eval("{" + unit + "}"), lua.eval(f"function(S) {change} end"))


DEEP = "great = true, x = 138, y = 211, z = 123, "


@test("lua: the beast behind the standing seal is no danger, in sight or not; near, unsealed, a door open or gone, a dwarf "
      "below, off the caverns' ground or anything unread: one")
def _():
    ask = fort()
    assert ask(DEEP) == (None, 1) and ask(DEEP + "hidden = true") == (None, 1)
    for unit, change in (
            (DEEP + "invader = true", ""), (DEEP + "g = 1", ""), ("great = true, x = 138, y = 180, z = 150", ""),
            ("great = true, x = 10, y = 10, z = 147", ""), (DEEP.replace("great = true, ", ""), ""),
            (DEEP, "S.sealed = {}"), (DEEP, "S.sealed['all caverns'].opening = true"), (DEEP, "S.doors[1].door_flags.forbidden = false"),
            (DEEP, "S.doors[2].door_flags.closed = false"), (DEEP, "S.doors[1] = nil"), (DEEP, "S.sealed['all caverns'] = {}"),
            (DEEP, "S.gids = nil"), (DEEP, "S.dwarf.z = 140"), (DEEP, "S.dwarf = nil")):
        assert ask(unit, change) == ("a danger is about", 0), (unit, change, ask(unit, change))


@test("lua: once near it counts until it is 20 farther: no flapping at the line")
def _():
    ask = fort()
    at = "great = true, z = 146, x = 138, y = 180 + "                       # (12 levels: 36)
    assert ask(at + "8")[0] is None and ask(at + "4")[0]
    assert ask(at + "8")[0] and ask(at + "24")[0]
    assert ask(at + "25")[0] is None and ask(at + "8")[0] is None


@test("lua: a cursed dwarf in beast form: no danger sealed in his cell; loose, in a cell that does not hold, or unlocked: one")
def _():
    ask = fort()
    were = "citizen = true, were = true, x = 111, y = 166, z = 169"
    cell = "S.cells['16704'] = {locked = %s, shut = %s}"
    assert ask(were, cell % ("true", "true"))[0] is None
    for change in ("", cell % ("true", "false"), cell % ("nil", "true"), "S.cells = nil"):
        assert ask(were, change)[0] == "a danger is about", change
    assert ask("citizen = true, mood = 6, x = 1, y = 1, z = 1", cell % ("true", "true"))[0]     # (berserk: as before)


if __name__ == "__main__":
    sys.exit(finish())
