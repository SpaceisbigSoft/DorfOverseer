"""(0.105.39, phase 13b offence) The missions brain (brain/planner_missions.py)
on the real test fort: the reserve, the guard, a threat near, one mission at
a time, the Rules switch's levels, raids only against the hostile and only
at 'all', the retry after a stopped run, a mission followed to its return,
game text quoted and cut short, and the plan without `missions.targets`
the same as main's.

    python tests/test_r39_missions_brain.py
"""

from __future__ import annotations

import atexit
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
from snapshots import plan_cases, snapshot  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

from planner import Memory, PLANNER_CONFIG, TICKS_PER_YEAR, abs_tick, note_cycle, plan, player_rules  # noqa: E402
import planner_missions as PM  # noqa: E402
import digest  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = PLANNER_CONFIG
# (0.106 missions) these cases hold the rules as they are with the missions feature off;
# with it on (no raid at peace, a third away, one messenger first, no yearly wait): test_106_missions
PLANNER_CONFIG["missions_on"] = False


def target(goal="rescue", site_id=101, dist=5, **kw) -> dict:
    t = {"goal": goal, "site_id": site_id, "site": f"Site{site_id}", "dist": dist, "civ_id": 7, "civ": "The Goblins",
         "why": "held there", "hostile": False, "at_war": False}
    if goal in ("raid", "pillage", "tribute", "conquer"):
        t["type"] = "Town"          # (0.105.48, K9) only sites people live in are attacked
    if goal == "rescue":
        t.update(hf_id=900 + site_id, hf="Urist McHeld")
    if goal == "recover_artifact":
        t.update(artifact_id=500 + site_id, artifact="The Gem of Ages")
    t.update(kw)
    return t


def fort(targets=None, militarism=0, send=None, **rules) -> dict:
    s = copy.deepcopy(BASE)
    s["settings"]["traits"] = {"militarism": militarism}
    s["settings"]["raid_policy"] = "ai"      # (0.105.48, K9) 'off' by default now: these tests had 'ai'
    s["settings"].update(rules)
    for q in s["military"]["squads"]:
        q["power"] = {"power": 10.0, "armed": q["members"], "armored": 0}
    s["missions"] = {"controllers": [], "reports": {"n": 0, "unviewed": 0}, "spoils": {"n": 0}, "sites": {},
                     "unknown": [], "squads": [{"id": q["id"], "name": q["name"], "members": q["members"], "away": 0}
                                               for q in s["military"]["squads"]],
                     "targets": [target()] if targets is None else targets,
                     # (r9, A8 #23) the raid policy's rows read (none of their own): without
                     # raid_sites no site is "clearly beaten"
                     "raid_sites": {"rows": []}}
    if send is not None:
        s["missions"]["send"] = send
    return s


def button(*goals, last=None) -> dict:
    d = {"on": True, "buttons": ["World", "Diplomacy"], "goals": {g: {"button": True, "recorded": "confirm"} for g in goals}}
    if last is not None:
        d["last"] = last
    return d


def rule(s, memory=None):
    props, notes = [], []
    from digest import normalize
    s = normalize(s)
    PM._mission_rule(s, CFG, props, notes, memory)
    return props, notes


def needs(notes):
    return [n for n in notes if n.startswith("[you] ")]


# --- the reserve and the guard ---------------------------------------------------------

@test("the reserve follows Militarism: three quarters home at -100, half at 0, a quarter at +100, never under 3")
def _():
    s = fort()
    assert PM.mission_reserve(s) == 10
    assert PM.mission_reserve(fort(militarism=-100)) == 15
    assert PM.mission_reserve(fort(militarism=100)) == 5
    assert PM.mission_reserve(fort(militarism=200)) == 5          # Extreme counts as 100
    assert PM.mission_reserve(fort(militarism=-50)) == 13         # 0.625 x 20 = 12.5 -> 13
    s["military"]["soldiers"] = 4
    assert PM.mission_reserve(s) == 3                             # the guard, whatever the share
    # -100: 20 soldiers, 15 stay: one squad of 10 would leave 10 home -> nothing sendable
    sq, sent, res = PM.sendable_squads(fort(militarism=-100))
    assert sq == [] and res == 15
    # 0: one squad goes, the other stays (10 home = the reserve)
    sq, sent, res = PM.sendable_squads(fort())
    assert len(sq) == 1 and sent == 10 and res == 10
    # +100: still one squad: both would leave nobody home
    sq, sent, _ = PM.sendable_squads(fort(militarism=100))
    assert len(sq) == 1 and sent == 10


@test("the guard rule holds after sending: a small army keeps 3 home, and too few free soldiers send nobody")
def _():
    s = fort(militarism=100)
    s["military"]["squads"] = [{"id": 1, "name": "A", "members": 3, "orders": 0, "power": {"armed": 3}},
                               {"id": 2, "name": "B", "members": 2, "orders": 0, "power": {"armed": 2}}]
    s["military"]["soldiers"] = 5
    s["missions"]["squads"] = [{"id": 1, "members": 3, "away": 0}, {"id": 2, "members": 2, "away": 0}]
    sq, sent, res = PM.sendable_squads(s)
    assert res == 3 and [q["id"] for q in sq] == [2] and sent == 2      # 3 home after: the guard holds
    s["military"]["squads"][1]["members"] = 1
    s["military"]["soldiers"] = 4
    sq, sent, res = PM.sendable_squads(s)
    assert sq == [], sq                                                 # 1 sendable < 2: no mission
    p, notes = rule(s)
    assert not p and any("too few soldiers are free" in n for n in notes), notes


@test("squads on orders, hiding, in a fight, away or not all armed don't go")
def _():
    for change, why in [({"orders": 1}, "on duty"), ({"sheltering": True}, "hiding"), ({"kill_ids": [5]}, "in a fight"),
                        ({"power": {"armed": 9}}, "not all armed"), ({"power": None}, "not all armed")]:
        s = fort(militarism=100)
        s["military"]["squads"][0].update(change)
        s["military"]["squads"][1].update(change)
        assert PM.sendable_squads(s)[0] == [], why
    s = fort(militarism=100)
    s["missions"]["squads"][0]["away"] = 2
    sq = PM.sendable_squads(s)[0]
    assert [q["id"] for q in sq] == [12], sq


# --- when and what ---------------------------------------------------------------------

@test("a threat near, a siege or the alarm: no mission, said in a note")
def _():
    s = fort(send=button("rescue"), send_missions=True)
    s["others_on_map"]["threats"][0]["can_reach_dwarves"] = True
    p, notes = rule(s)
    assert not p and any("not while a threat is near" in n for n in notes), notes
    s = fort(send=button("rescue"), send_missions=True)
    s["world"] = {"sieges": [{"id": 3, "active": True}]}
    assert not rule(s)[0]
    s = fort(send=button("rescue"), send_missions=True)
    s["world"] = {"active_no_civ": True}                                # (inbox2) an invasion of no civ
    assert not rule(s)[0]
    s = fort(send=button("rescue"), send_missions=True)
    s["civ_alert"] = True
    assert not rule(s)[0]


@test("one at a time: a mission out, or the World screen being driven, or the messenger sent this cycle")
def _():
    s = fort(send=button("rescue"), send_missions=True)
    p, _ = rule(s)
    assert p and p[0].action["type"] == "send_mission" and p[0].action["goal"] == "rescue"
    assert p[0].action["squad_ids"] == [11] and p[0].action["hf_id"] == 1001 and p[0].action["site_id"] == 101
    s = fort(send=button("rescue"), send_missions=True)
    s["missions"]["controllers"] = [{"id": 55, "goal": "RESCUE", "site_id": 9, "site": "Far", "squads": [12], "away": 10}]
    p, notes = rule(s)
    assert not p and any("one mission at a time" in n for n in notes), notes
    # the messenger's mission out (DIPLOMACY) doesn't count
    s["missions"]["controllers"] = [{"id": 56, "goal": "DIPLOMACY", "site_id": 9, "squads": [], "away": 0}]
    assert rule(s)[0]
    s = fort(send=dict(button("rescue"), running={"step": "site"}), send_missions=True)
    assert not rule(s)[0]
    from planner import Proposal
    props, notes = [Proposal("contact", {"type": "send_mission", "goal": "make_contact", "site_id": 3}, "x", 7)], []
    PM._mission_rule(digest.normalize(fort(send=button("rescue"), send_missions=True)), CFG, props, notes)
    assert len(props) == 1


@test("the switch's levels filter the goals, in the goal order, nearest first on a tie")
def _():
    ts = [target("explore", 1, dist=1), target("recover_artifact", 2, dist=9), target("rescue", 3, dist=20),
          target("rescue", 4, dist=12), target("raid", 5, dist=1, hostile=True)]
    send = button(*PM.MISSION_GOALS)

    def pick(level):
        p, _ = rule(fort(ts, send=send, send_missions=True, missions=level))
        return (p[0].action["goal"], p[0].action["site_id"]) if p else None
    assert pick("rescue") == ("rescue", 4)
    assert pick("explore") == ("rescue", 4)
    assert pick("all") == ("rescue", 4)
    assert pick("off") is None
    only = [t for t in ts if t["goal"] in ("explore", "raid")]
    p, _ = rule(fort(only, send=send, send_missions=True, missions="rescue"))
    assert not p
    p, _ = rule(fort(only, send=send, send_missions=True, missions="explore"))
    assert p[0].action["goal"] == "explore"
    # (r10 p3, the player 22 Nov) 'all' and on by default: the raid policy decides the raids
    assert player_rules({"settings": {}})["missions"] == "all" and player_rules({"settings": {}})["send_missions"] is True
    assert player_rules({"settings": {"missions": "bogus"}})["missions"] == "all"


@test("raids only against a hostile or at-war civ, and only at 'all'; a target DF's screen refused is passed over")
def _():
    _fort = globals()["fort"]
    def fort(*a, **kw):      # (r9, A8 #23) squads that clearly beat a site of unknown size (raid_unknown_pop)
        f = _fort(*a, **kw)
        for q in f["military"]["squads"]:
            q["power"]["power"] = 100.0
        return f
    send = button(*PM.MISSION_GOALS)
    for level in ("rescue", "explore"):
        assert not rule(fort([target("raid", 5, hostile=True)], send=send, send_missions=True, missions=level))[0]
    # (0.105.47, J17) the aggressive policy (the switch) keeps the old rule on the targets list:
    # its hostile sites only (the raid policy's own rows, raid_sites, are tests/test_r47_raids.py's)
    agg = {"raid_policy": "aggressive"}

    # reactive (the sliders at 0): never a civ that hasn't attacked nor sits close and hostile
    assert not rule(fort([target("raid", 5, dist=20), target("pillage", 6, dist=20), target("tribute", 7, dist=20)],
                         send=send, send_missions=True, missions="all"))[0]
    # aggressive: a civ that isn't hostile too, unless it is a friend (here an ally)
    p, _ = rule(fort([target("raid", 5), target("pillage", 6, at_war=True, civ_id=8)], send=send, send_missions=True,
                     missions="all", **agg))
    assert p and p[0].action["goal"] == "raid" and p[0].action["policy"] == "aggressive"
    f = fort([target("raid", 5), target("pillage", 6, at_war=True, civ_id=8)], send=send, send_missions=True,
             missions="all", **agg)
    f["world"] = {"civs": [{"id": 7, "name": "The Goblins", "relation": "Peace", "allies": True}]}
    p, _ = rule(f)
    assert p and p[0].action["goal"] == "pillage" and p[0].action["policy"] == "aggressive"
    p, _ = rule(fort([target("tribute", 8, hostile=True), target("raid", 5, hostile=True)], send=send,
                     send_missions=True, missions="all", **agg))
    assert p[0].action["goal"] == "tribute"                       # goal order: tribute before raid
    p, _ = rule(fort([target("rescue", 3, ready="too far"), target("rescue", 4, dist=30)], send=send, send_missions=True))
    assert p[0].action["site_id"] == 4


@test("send_missions off or the goal's buttons unshown: a note names target and squads, and one Needs you")
def _():
    p, notes = rule(fort(send_missions=False))          # (r10 p3) on by default: the player's off
    assert not p
    named = [n for n in notes if "rescue Urist McHeld from Site101" in n]
    assert named and "The Axes of Iron" in named[0] and '"Send missions by the World screen" is off' in named[0], notes
    nd = needs(notes)
    assert len(nd) == 1 and "probe_missions.py --watch" in nd[0] and "meanwhile" in nd[0], nd
    p, notes = rule(fort(send=button("explore"), send_missions=True))
    assert not p and len(needs(notes)) == 1 and any("hasn't been shown" in n for n in notes), notes
    # the same words every cycle (the Needs you list shows a change only)
    assert needs(rule(fort(send_missions=False))[1]) == needs(rule(fort(militarism=100, send_missions=False))[1])
    # no targets: nothing at all
    assert rule(fort([]))[0] == [] and rule(fort([]))[1] == []


@test("a stopped run is not tried again for a year for that goal; another goal may go")
def _():
    now = abs_tick(BASE)
    last = {"goal": "rescue", "result": "stopped", "step": "messenger", "tick": now - 100}
    s = fort([target("rescue", 3), target("recover_artifact", 4)], send=button("rescue", "recover_artifact", last=last),
             send_missions=True)
    p, _ = rule(s)
    assert p and p[0].action["goal"] == "recover_artifact", p
    p, notes = rule(fort([target("rescue", 3)], send=button("rescue", last=last), send_missions=True))
    assert not p and any("tried again in a year" in n for n in notes), notes
    last["tick"] = now - TICKS_PER_YEAR - 1
    assert rule(fort([target("rescue", 3)], send=button("rescue", last=last), send_missions=True))[0]
    # sent lately: not proposed again while its controller is still to show
    sent = {"goal": "rescue", "result": "sent", "tick": now - 1000, "site_id": 3}
    assert not rule(fort([target("rescue", 3)], send=button("rescue", last=sent), send_missions=True))[0]
    # a mission's stopped run doesn't read as the messenger's (planner_world _contact_rule)
    from planner_world import _contact_rule
    s = digest.normalize(fort(send=dict(button("rescue", last=last), buttons=["World", "Diplomacy"]),
                              send_messenger=True))
    s["offices"] = {"offices": {"MESSENGER": {"held": ["Mafol"]}}}
    s["missions"]["sites"] = {"nearest": [{"id": 77, "name": "Near", "dist": 3, "relation": "NoContact"}]}
    props, notes = [], []
    _contact_rule(s, CFG, props, notes, Memory())
    assert props and props[0].action["goal"] == "make_contact", notes


@test("through plan(): the mission proposed with the other rules, its label, and the strategist can't raise it")
def _():
    props, _ = plan(fort(send=button("rescue"), send_missions=True), Memory())
    m = [p for p in props if p.rule == "mission"]
    assert m and m[0].action["goal"] == "rescue", [p.rule for p in props]
    from overseer import short as describe
    assert describe(m[0].action).startswith("send 1 squad to rescue at site 101")
    assert describe({"type": "send_mission", "goal": "make_contact", "site_id": 4}) == \
        "send the messenger to make contact with site 4 (World screen)"
    assert describe({"type": "send_mission", "site_id": 4}) == "send the messenger to make contact with site 4 (World screen)"
    import strategist
    act, why = strategist._check_steer({"type": "raise", "rule": "mission", "why": "go"}, {"mission"})
    assert act is None and "can't be raised" in why


@test("the review's Rules line names the missions keys only once the player changes them")
def _():
    import strategist
    line = strategist.rules_line(player_rules({"settings": {}}))
    assert "missions" not in line, line
    # (r10 p3) 'all' and on are the defaults now: the player's 'rescue' and off are named
    line = strategist.rules_line(player_rules({"settings": {"missions": "rescue", "send_missions": False}}))
    assert "missions=rescue" in line and "switched off by the player: send_missions" in line, line


# --- following a mission home ----------------------------------------------------------

@test("note_missions follows a mission out and back: journal, chronicle and the counts in memory")
def _():
    m = Memory()
    s = fort([target("rescue", 3)])
    s["missions"]["send"] = {"last": {"goal": "rescue", "result": "sent", "site_id": 3, "tick": abs_tick(s)}}
    s["missions"]["controllers"] = [{"id": 70, "goal": "RESCUE_HF", "site_id": 3, "site": "Site3", "squads": [11],
                                     "away": 10}]
    s["missions"]["squads"][0].update(away=10, controller=70)
    s["missions"]["reports"] = {"n": 2, "unviewed": 0}
    notes = note_cycle(copy.deepcopy(s), m)
    assert any('a mission went out: rescue "Site3"' in n for n in notes), notes
    assert m.missions_seen["missions_sent"] == 1 and m.missions_seen["out"]["70"]["hf_id"] == 903
    j = PM.mission_journal(m)
    assert j and j[0]["event"] == "out" and j[0]["goal"] == "rescue" and PM.mission_journal(m) == []
    # still out next cycle: nothing new
    assert not [n for n in note_cycle(copy.deepcopy(s), m) if "mission" in n]
    assert m.missions_seen["missions_sent"] == 1
    # back: the controller gone, a report and spoils came, the citizen no longer a target
    s2 = copy.deepcopy(s)
    s2["date"]["tick"] += 20 * 1200
    s2["missions"]["controllers"] = []
    s2["missions"]["squads"][0].update(away=0, controller=None)
    s2["missions"]["targets"] = []
    s2["missions"]["reports"] = {"n": 3, "last": {"title": 'The rescue of "Urist" [at] {Site3} ' + "x" * 80, "year": 148}}
    s2["missions"]["spoils"] = {"n": 1, "last": {"kind": "spoils", "items": 4}}
    s2["missions"]["status_of"] = {"hf": {"903": "home"}, "artifact": []}
    notes = note_cycle(s2, m)
    back = [n for n in notes if "came back" in n]
    assert back and "the citizen is home again" in back[0] and "spoils: 4 item(s)" in back[0], notes
    ms = m.missions_seen
    assert (ms["missions_back"], ms["rescued"], ms["artifacts_recovered"]) == (1, 1, 0) and ms["out"] == {}
    e = PM.mission_journal(m)[0]
    assert e["event"] == "back" and e["outcome"] == "rescued" and e["days"] == 20 and e["spoils"]["items"] == 4
    # game text: one line, no brackets or braces, cut short, and quoted in the chronicle line
    assert len(e["report"]) <= 60 and not set("[]{}") & set(e["report"]) and e["report"].endswith("…"), e["report"]
    assert f'its report: "{e["report"]}"' in back[0]
    ch = [x for x in m.chronicle["entries"] if x["k"] == "mission"]
    assert ch and "came back" in ch[0]["t"]
    # not counted twice if DF keeps the controller listed a while
    s3 = copy.deepcopy(s)
    note_cycle(s3, m)
    assert m.missions_seen["missions_sent"] == 1


@test("note_missions: squads home under a lingering controller count as back; an artifact recovered; others' armies ignored")
def _():
    m = Memory()
    s = fort([target("recover_artifact", 4)])
    s["missions"]["controllers"] = [{"id": 80, "goal": "RECOVER_ARTIFACT", "site_id": 4, "squads": [12], "away": 10},
                                    {"id": 81, "goal": "SITE_INVASION", "site_id": 99, "squads": [], "away": 0}]
    s["missions"]["squads"][1].update(away=10, controller=80)
    note_cycle(copy.deepcopy(s), m)
    assert list(m.missions_seen["out"]) == ["80"] and m.missions_seen["out"]["80"]["goal"] == "recover_artifact"
    s["missions"]["controllers"][0].update(away=0, returning=True)
    s["missions"]["squads"][1].update(away=0)
    s["missions"]["targets"] = []
    s["missions"]["status_of"] = {"hf": [], "artifact": {"504": "fort"}}
    notes = note_cycle(copy.deepcopy(s), m)
    assert any("came back" in n and "the artifact is back in the fort" in n for n in notes), notes
    assert m.missions_seen["artifacts_recovered"] == 1 and m.missions_seen["missions_back"] == 1


# --- (0.105.39 review) ------------------------------------------------------------------

@test("(0.105.39 review) the retry block per goal: a Make contact run doesn't hide a stopped rescue, and the "
      "messenger keeps its own stopped run (no weekly alternation); an older bridge's single last read by its goal")
def _():
    from planner_world import _contact_rule
    now = abs_tick(BASE)
    rescue = {"goal": "rescue", "result": "stopped", "step": "goal", "tick": now - 100, "site": "Site3", "site_id": 3,
              "why": "never recorded", "controller_left": True}
    contact = {"goal": "make_contact", "result": "stopped", "step": "make_contact", "tick": now - 50, "site_id": 77}
    send = button("rescue", last=contact)
    send["last_by_goal"] = {"rescue": rescue, "make_contact": contact}
    p, notes = rule(fort([target("rescue", 3)], send=send, send_missions=True))
    assert not p and any("tried again in a year" in n for n in notes), notes
    # the stopped run's Needs you: where it stopped, the controller left behind, what the AI does meanwhile
    nd = needs(notes)
    assert len(nd) == 1 and '"Site3"' in nd[0] and '"goal" step' in nd[0] and "left behind" in nd[0] \
        and "the soldiers stay home" in nd[0], nd
    assert needs(rule(fort([target("rescue", 3)], send=send, send_missions=True))[1]) == nd     # same words: once
    # the messenger: its own stopped run still holds although the rescue's came after it
    send2 = dict(send, last=rescue)
    s = digest.normalize(fort(send=dict(send2, buttons=["World", "Diplomacy"]), send_messenger=True))
    s["offices"] = {"offices": {"MESSENGER": {"held": ["Mafol"]}}}
    s["missions"]["sites"] = {"nearest": [{"id": 77, "name": "Near", "dist": 3, "relation": "NoContact"}]}
    props, notes = [], []
    _contact_rule(s, CFG, props, notes, Memory())
    assert not props, props
    # an older bridge (no last_by_goal): `last` counts only for its own goal
    assert PM.last_of_goal({"last": {"result": "stopped"}}, "make_contact") == {"result": "stopped"}
    assert PM.last_of_goal({"last": {"result": "stopped", "goal": "rescue"}}, "make_contact") == {}
    assert PM.last_of_goal({"last": {"result": "stopped", "goal": "rescue"}}, "rescue")["result"] == "stopped"
    assert PM.last_of_goal({"last_by_goal": {"rescue": rescue}, "last": contact}, "make_contact") == {}


@test("(0.105.39 review) a failed others_on_map, world or civ_alert read is no 'no threat'; the alarm held "
      "(alarm_held: a fire, a berserk dwarf...) keeps the soldiers home too")
def _():
    for key in ("others_on_map", "world", "civ_alert"):
        s = fort(send=button("rescue"), send_missions=True)
        s[key] = {"error": "boom"}
        p, notes = rule(s)
        assert not p and any("couldn't be read" in n and key.replace("_", " ") in n for n in notes), (key, notes)
        s = fort(send=button("rescue"), send_missions=True)
        s["_errors"] = {key: "boom"}
        assert not rule(s)[0], key
    s = fort(send=button("rescue"), send_missions=True)
    s["hazards"] = {"fire_near": 2}
    p, notes = rule(s)
    assert not p and any("not while a threat is near (the soldiers stay home): fire 2 tiles" in n for n in notes), notes


@test("(0.105.39 review) a rescue or recovery counted only when status_of says home / fort; a partial target "
      "list or a gone target is no success")
def _():
    def back(status_of, partial=False, goal="rescue"):
        m = Memory()
        tg = target(goal, 3)
        s = fort([tg])
        df_goal = "RESCUE_HF" if goal == "rescue" else "RECOVER_ARTIFACT"
        s["missions"]["controllers"] = [{"id": 70, "goal": df_goal, "site_id": 3, "site": "Site3", "squads": [11],
                                         "away": 10}]
        s["missions"]["squads"][0].update(away=10, controller=70)
        note_cycle(copy.deepcopy(s), m)
        s["missions"]["controllers"] = []
        s["missions"]["squads"][0].update(away=0, controller=None)
        s["missions"]["targets"] = []
        if partial:
            s["missions"]["targets_partial"] = True
        if status_of is not None:
            s["missions"]["status_of"] = status_of
        notes = note_cycle(s, m)
        return m.missions_seen, [n for n in notes if "came back" in n]
    seen, lines = back(None)
    assert seen["rescued"] == 0 and seen["missions_back"] == 1 and "isn't known" in lines[0], lines
    seen, lines = back({"hf": {"903": "held"}})
    assert seen["rescued"] == 0 and "still held" in lines[0], lines
    seen, lines = back({"hf": {"903": "home"}}, partial=True)
    assert seen["rescued"] == 0, seen
    seen, lines = back({"hf": {"903": "home"}})
    assert seen["rescued"] == 1 and "home again" in lines[0]
    seen, lines = back({"artifact": {"503": "away"}}, goal="recover_artifact")
    assert seen["artifacts_recovered"] == 0 and "still away" in lines[0], lines
    seen, lines = back({"artifact": {"503": "fort"}}, goal="recover_artifact")
    assert seen["artifacts_recovered"] == 1


@test("(0.105.39 review) the Needs you names the probe command for the button not shown, the target and the "
      "squads; a squad missing from missions.squads isn't free")
def _():
    p, notes = rule(fort(send=button("explore"), send_missions=True))
    nd = needs(notes)
    assert len(nd) == 1 and "probe_missions.py --here Rescue" in nd[0] and "Urist McHeld" in nd[0] \
        and "The Axes of Iron" in nd[0] and "meanwhile" in nd[0], nd
    s = fort(militarism=100)
    s["missions"]["squads"] = s["missions"]["squads"][:1]
    sq = PM.sendable_squads(s)[0]
    assert sq == [], sq              # (0.110 r3) nor is one nobody can place a guard at home: the other stays too
    assert PM._squad_free(s["military"]["squads"][1], PM._away_squads(s)) == "not in the missions report"


@test("(0.105.39 review) a SITE_INVASION controller's goal by its intent, else 'invasion' (never guessed a raid); "
      "site names quoted in the journal and chronicle")
def _():
    assert PM._goal_of({"goal": "SITE_INVASION", "intent": "EXPLORE"}, {}) == "explore"
    assert PM._goal_of({"goal": "SITE_INVASION", "intent": "DEMAND_TRIBUTE"}, {}) == "tribute"
    assert PM._goal_of({"goal": "SITE_INVASION", "intent": "TAKE_OVER_SITE"}, {}) == "conquer"
    assert PM._goal_of({"goal": "SITE_INVASION"}, {}) == "invasion"
    assert PM._goal_of({"goal": "RESCUE_HF"}, {}) == "rescue"
    sent = {"last_by_goal": {"explore": {"goal": "explore", "result": "sent", "site_id": 4},
                             "make_contact": {"goal": "make_contact", "result": "stopped", "site_id": 9}}}
    assert PM._goal_of({"goal": "SITE_INVASION", "site_id": 4}, sent) == "explore"
    m = Memory()
    s = fort([])
    s["missions"]["controllers"] = [{"id": 90, "goal": "SITE_INVASION", "intent": "RAID", "site_id": 4,
                                     "site": 'Evil "Keep" [x]', "squads": [11], "away": 10}]
    s["missions"]["squads"][0].update(away=10, controller=90)
    note_cycle(copy.deepcopy(s), m)
    j = PM.mission_journal(m)
    assert j[0]["goal"] == "raid" and j[0]["site"] == "\"Evil 'Keep' x\"", j
    s["missions"]["controllers"] = []
    s["missions"]["squads"][0].update(away=0, controller=None)
    note_cycle(s, m)
    ch = [x for x in m.chronicle["entries"] if x["k"] == "mission"]
    assert ch and "the mission to raid \"Evil 'Keep' x\" came back" in ch[0]["t"], ch


@test("(0.105.39 review 2) a run the player interrupted (player_busy, timeout, stale) is tried again after a day, "
      "with a short note and no Needs you; not_recorded / unexpected keep the year")
def _():
    from planner_world import _contact_rule
    now = abs_tick(BASE)
    for reason in ("player_busy", "timeout", "stale"):
        last = {"goal": "rescue", "result": "stopped", "step": "site", "reason": reason, "tick": now - 100,
                "why": "another screen"}
        send = button("rescue")
        send["last_by_goal"] = {"rescue": last}
        p, notes = rule(fort([target("rescue", 3)], send=send, send_missions=True))
        assert not p and any("interrupted by the player; tried again in 1 day" in n for n in notes), notes
        assert not needs(notes), needs(notes)
        last["tick"] = now - 1201                                     # a day and more ago
        p, _ = rule(fort([target("rescue", 3)], send=send, send_missions=True))
        assert p and p[0].action["goal"] == "rescue", reason
    for reason in ("not_recorded", "unexpected"):
        last = {"goal": "rescue", "result": "stopped", "step": "goal", "reason": reason, "tick": now - 5 * 1200}
        send = button("rescue")
        send["last_by_goal"] = {"rescue": last}
        p, notes = rule(fort([target("rescue", 3)], send=send, send_missions=True))
        assert not p and any("tried again in a year" in n for n in notes) and needs(notes), notes
    # the messenger: the same
    def contact(last, controllers=()):
        send = dict(button(), buttons=["World", "Diplomacy"], last_by_goal={"make_contact": last})
        s = digest.normalize(fort(send=send, send_messenger=True))
        s["offices"] = {"offices": {"MESSENGER": {"held": ["Mafol"]}}}
        s["missions"]["sites"] = {"nearest": [{"id": 77, "name": "Near", "dist": 3, "relation": "NoContact"}]}
        s["missions"]["controllers"] = list(controllers)
        props, notes = [], []
        _contact_rule(s, CFG, props, notes, Memory())
        return props, notes
    last = {"goal": "make_contact", "result": "stopped", "step": "site", "reason": "player_busy", "tick": now - 100}
    props, notes = contact(last)
    assert not props and any("interrupted by the player" in n for n in notes) and not needs(notes), notes
    last["tick"] = now - 2 * 1200
    props, notes = contact(last)
    assert props and props[0].action["goal"] == "make_contact", notes
    # (9) a Diplomacy controller the stopped run left behind doesn't count as the messenger out
    last = {"goal": "make_contact", "result": "stopped", "step": "make_contact", "reason": "not_recorded",
            "tick": now - 2 * 1200 * 400, "left_ids": [901], "controller_left": True}
    props, notes = contact(last, [{"id": 901, "goal": "DIPLOMACY", "squads": [], "away": 0}])
    assert props and props[0].action["goal"] == "make_contact", notes
    props, notes = contact(last, [{"id": 902, "goal": "DIPLOMACY", "squads": [], "away": 0}])
    assert not props and any("Make contact): one mission at a time" in n for n in notes), notes


@test("(0.105.39 review 2) the World screen left open under the player's window: one Needs you while it is open")
def _():
    send = button("rescue")
    send["last_by_goal"] = {"rescue": {"goal": "rescue", "result": "stopped", "reason": "player_busy", "left_open": True,
                                       "tick": abs_tick(BASE) - 10}}
    s = fort(send=send, send_missions=True)
    s["missions"]["screen"] = {"view_mode": "NORMAL", "allowed": {}}
    p, notes = rule(s)
    nd = needs(notes)
    assert len(nd) == 1 and "left open under your window" in nd[0], nd
    s["missions"]["screen"] = None
    assert not needs(rule(s)[1])


# --- the digest -------------------------------------------------------------------------

@test("the digest's MISSIONS line: targets and missions out, no coordinates; none without either")
def _():
    s = fort([target("rescue", 3, pos={"x": 10, "y": 20}), target("raid", 5, hostile=True)])
    s["missions"]["controllers"] = [{"id": 70, "goal": "RAID", "site": "Site9", "squads": [11], "away": 10}]
    s["missions"]["squads"][0]["away"] = 10
    line = [ln for ln in digest.digest(s).splitlines() if ln.startswith("MISSIONS")]
    assert line and "rescue Site3 (The Goblins) d5" in line[0] and "raid Site5" in line[0] and "hostile" in line[0], line
    assert "out 1: raid to Site9" in line[0]
    assert "10" not in line[0] and "20" not in line[0]
    assert not [ln for ln in digest.digest(fort([])).splitlines() if ln.startswith("MISSIONS")]
    s = copy.deepcopy(BASE)
    s["missions"] = {"controllers": []}
    assert digest.normalize(s)["missions"]["targets"] == []


# --- scripts identity: without targets, plan() is main's -----------------------------------

PROBE = r'''
import copy, json, sys
from pathlib import Path
brain = Path(sys.argv[1]); sys.path.insert(0, str(brain))
fixtures = Path(sys.argv[2])
from digest import normalize
from planner import Memory, plan, record, select, note_cycle, TICKS_PER_DAY
# (0.105.48) no rule switched off: the plan as the game runs it, against the snapshot
out = {}
for path in [fixtures / "test_fort.json"] + sorted((fixtures / "real").glob("*.json")):
    base = json.loads(path.read_text(encoding="utf-8"))
    for variant in ("none", "section"):
        s = copy.deepcopy(base)
        if variant == "section":
            sq = [q for q in (s.get("military") or {}).get("squads") or [] if isinstance(q, dict)]
            s["missions"] = {"controllers": [], "reports": {"n": 0, "unviewed": 0}, "spoils": {"n": 0},
                             "squads": [{"id": q.get("id"), "members": q.get("members"), "away": 0} for q in sq],
                             "sites": {"nearest": []}, "unknown": []}
            s.setdefault("settings", {})["missions"] = "all"
            s["settings"]["send_missions"] = True
        s = normalize(s)
        m = Memory()
        cycles = []
        for _ in range(3):
            n = note_cycle(copy.deepcopy(s), m)
            props, notes = plan(copy.deepcopy(s), m)
            cycles.append({"props": [[p.rule, json.dumps(p.action, sort_keys=True, default=str), p.reason,
                                      p.priority] for p in props], "notes": notes, "cycle": n})
            allowed, _ = select(props, s, m)
            record([(p, {"ok": False, "error": "refused (test)"}) for p in allowed], s, m)
            s["date"]["tick"] = s["date"].get("tick", 0) + TICKS_PER_DAY
        out[f"{path.name}:{variant}"] = cycles
print(json.dumps(out, sort_keys=True))
'''



def probe(brain: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "probe.py"
        p.write_text(PROBE, encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", str(p), str(brain), str(ROOT / "tests" / "fixtures")],
                           capture_output=True, text=True, env=dict(os.environ, DFAI_LOG_DIR=tmp), cwd=tmp)
    assert r.returncode == 0, r.stderr[-1500:]
    return r.stdout.strip().splitlines()[-1]


@test("no missions.targets in the report: plan() and note_cycle() are main's, byte for byte (7 fixtures, with and "
      "without a missions section, 3 cycles)")
def _():
    # (0.105.48) was compared with `git archive main`: main moves (and in a clone where
    # it is HEAD this compared the tree with itself), and without it the test passed.
    # Now with the plan of 0.105.47 (main then) under the same switches, committed in
    # tests/fixtures/snapshots/r39_missions_brain_main_plan.json. A change of the plan on purpose: record
    # it again (DFAI_SNAPSHOT_WRITE=1) and say so.
    snapshot("r39_missions_brain_main_plan", plan_cases(probe(ROOT / "brain")))


finish()
