"""(0.118w) The world outside: a site DF says no to, the posts held by those who left, the mad who are off the map.

    python tests/test_118w_world_outside.py

Ten sends in the games of 26 and 27 Dec stopped with "DF offers no contact there: Too hostile". By the code the next site then waited out
the refused send's own stamp (contact_said, 14 days or more); in those ten games the refused site was the last on the list, so none showed it.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

from planner import Memory, PLANNER_CONFIG as CFG, Proposal, TICKS_PER_DAY, abs_tick  # noqa: E402
import planner_world as W  # noqa: E402
import test_106_missions as T6  # noqa: E402
import test_bridge_memory as TBM  # noqa: E402

LAST = {"goal": "make_contact", "result": "stopped", "step": "make_contact", "reason": "unavailable", "site_id": 9, "site": "Skinneddoor",
        "why": "DF offers no contact there: Too hostile"}


def asked(outcome, later=200):
    """The Make contact proposals `later` ticks after a send to site 9 that ended so."""
    s = T6.fort([])
    s["offices"] = {"offices": {"MESSENGER": {"held": ["Led"], "vacant": 0}}}
    s["missions"]["sites"] = {"nearest": [
        {"id": 9, "name": "Skinneddoor", "dist": 5, "relation": "NoContact", "type": "Town", "owner_civ": 20},
        {"id": 11, "name": "Pantswordy", "dist": 8, "relation": "NoContact", "type": "Town", "owner_civ": 21}]}
    m, now = Memory(), abs_tick(s)
    T6.note_cycle(copy.deepcopy(s), m)
    W.note_contact_sent(Proposal("contact", {"type": "send_mission", "goal": "make_contact", "site_id": 9}, "", 7),
                        {"ok": True, "sending": True}, s, m)
    s = copy.deepcopy(s)
    s["missions"]["send"]["last_by_goal"] = {"make_contact": dict(LAST, tick=now + 20, **outcome)}
    s["date"]["tick"] += later
    T6.note_cycle(s, m)
    props, notes = [], []
    W._contact_rule(s, CFG, props, notes, m)
    return [p.action["site_id"] for p in props if p.rule == "contact"], notes


@test("a site DF says no to (too hostile, out of reach): the next one is tried at once; one sent keeps its gap")
def _():
    for reason in ("unavailable", "inaccessible"):
        got, notes = asked({"reason": reason})
        assert got == [11], (reason, got, notes)
    assert asked({"result": "sent", "reason": None})[0] == []
    assert asked({"result": "sent", "reason": None}, 13 * TICKS_PER_DAY)[0] == []


@test("Make contact off: a manager's post held by one who left the fort is freed all the same, the messenger's is not")
def _():
    gone = {"holder_hf": 5, "name": "Urist", "entity": 7, "goal": "CAMP"}
    s = T6.fort([])
    s["offices"] = {"offices": {}, "stale": {"MANAGER": gone}, "messenger": {"stale": dict(gone, holder_hf=6)}}
    rules = W.player_rules

    def ask(**kw):
        W.player_rules = lambda s_: {**rules(s_), **kw}
        try:
            props = []
            W._messenger_rule(s, CFG, props, [], None)
            return [p.action["office"] for p in props if p.rule == "office_free"]
        finally:
            W.player_rules = rules
    assert ask(make_contact=False, appoint_nobles=True) == ["MANAGER"]
    assert ask(make_contact=True, appoint_nobles=True, send_messenger=True) == ["MESSENGER"]
    assert ask(make_contact=False, appoint_nobles=False) == []


@test("hazards: a berserk dwarf and one in beast's shape count while they are on the map, not once they are off it")
def _():
    H, M = TBM.H, TBM.H.module()
    TBM.LUA.execute("""local M, H = ...
      H.df.flow_type, H.df.mood_type = {}, {Berserk = 7}
      H.df.global.flows, H.df.global.plotinfo = {}, {civ_id = 1}
      local function u(id, mood, race, away)
        return {id = id, mood = mood, race = race, civ_id = 1, away = away, enemy = {normal_race = 5, were_race = -1}, flags1 = {}, pos = {x = 1, y = 1, z = 1}}
      end
      H.dfhack.units = {getCitizens = function() return {} end, getReadableName = function(x) return 'D' .. x.id end,
                        isCitizen = function() return false end, isActive = function(x) return not x.away end, isDead = function() return false end,
                        isOwnGroup = function() return true end, isInvader = function() return false end, isDanger = function() return false end}
      H.dfhack.maps.getTileFlags = function() return {flow_size = 0} end
      H.df.global.world.units = {active = {u(1, 7, 5), u(2, 7, 5, true), u(3, -1, 9), u(4, -1, 9, true)}}
      M.txt = function(x) return x end
    """, M, H)
    got = sorted(b.id for b in M.get_hazards().berserk.values())
    assert got == [1, 3], got


if __name__ == "__main__":
    finish()
