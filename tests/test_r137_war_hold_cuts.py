"""(0.105.137, the player 28 Nov) "attack everything" keeps the safety cuts.

F (War-hold, attack everything), 28 Nov 18:37: all five squads, recruits and
wrestlers among them, were sent at the forgotten beast "Baitinsects": 29 dead
in two minutes. Under `all` the planner skipped the great-danger odds and the
no-melee cuts (fire, breath, dust, webs). Now `all` still attacks every
ordinary enemy, but a great danger only when the squads are judged strong
enough, and never with melee at a fire breather or a beast whose breath, dust
or webs make closing in suicidal.

    python tests/test_r137_war_hold_cuts.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

from planner import Memory, plan  # noqa: E402
import planner_military_threats as PMT  # noqa: E402


def by_rule(props, rule):
    return [p for p in props if p.rule == rule]


def fort(policy, threat, power=10):
    from test_k48_squad_orders import fort as kfort
    s = kfort()
    s["others_on_map"]["threats"] = [dict({"id": 900, "name": "Baitinsects", "can_reach_dwarves": True}, **threat)]
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
    for q in s["military"]["squads"]:
        q["power"] = {"power": power, "armored": 10, "skill": 10}
    s["military"]["soldiers"] = 20
    s["civ_alert_ready"] = True
    s["settings"]["attack_policy"] = policy
    return s


BEAST = {"great_danger": True, "kinds": ["Forgotten Beast"], "size": 2_500_000}


@test("attack everything: a forgotten beast the squads can't beat is not attacked; the same beast, strong squads: sent")
def _():
    assert not by_rule(plan(fort("all", BEAST), Memory())[0], "squad_attack")
    assert by_rule(plan(fort("all", BEAST, power=100), Memory())[0], "squad_attack")


@test("attack everything: an ordinary enemy is still attacked at once")
def _():
    s = fort("all", {"name": "goblin", "kinds": ["Goblin"], "invader": True, "size": 60_000})
    assert by_rule(plan(s, Memory())[0], "squad_attack")


@test("attack everything: no melee at a great beast with webs or dust (no_melee_great ignores the policy)")
def _():
    for extra in ({"webs": True}, {"fire_breather": True}):
        threats = {900: dict({"id": 900, "great_danger": True}, **extra)}
        assert PMT.no_melee_great(threats, [900], "all") == {900}, extra
    s = fort("all", dict(BEAST, webs=True), power=100)
    att = [p for p in by_rule(plan(s, Memory())[0], "squad_attack") if 900 in (p.action.get("kill") or [])]
    assert not att, [(p.rule, p.action) for p in att]


finish()
