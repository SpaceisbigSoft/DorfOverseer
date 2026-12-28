"""(0.119 night archers) The crossbow squad gets its men, and no squad lays its axes down for crossbows the fort has not.

War-hold, night of 28 Dec (scn-20261228005700-7bb2): squad 196 had 1 man of 10 from winter 251 to spring 254, one crossbow
in the fort, while squads 204, 206, 213, 217 and 220 were raised; 4 Obsidian 253 four birds made the ten axemen of 217 a
second crossbow squad (1 crossbow, 15 bolts). Monastery (bb17), 8 Slate 253, day 14 of an ettin alarm: squad 180, ten men,
made a crossbow squad (0 crossbows, 0 bolts) because the new squad 208 of one dwarf counted as the melee squad that stays.
Lolor, Surgeon, drafted 173 ticks after the migrants came: no labour switched on yet, so no healer for the draft.

    python tests/test_119_narchers_squads.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

from planner import Memory, PLANNER_CONFIG as CFG, plan  # noqa: E402
from planner_core import abs_tick, player_rules  # noqa: E402
import planner_gear_arms as GA  # noqa: E402
from planner_military_squads import _ranged_squad_rule  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
TEMPLATES = ["Melee, leather armor", "Melee, metal armor", "Crossbows, leather armor", "Crossbows, metal armor"]
AXES, BOWS = "Melee, metal armor |weapon:ITEM_WEAPON_AXE_BATTLE", "Crossbows, metal armor"
DAY = 1200


def sq(i, members, bows=False, power=60.0, armed=None):
    armed = members if armed is None else armed
    return {"id": i, "name": f"squad {i}", "members": members, "size": 10, "leader": members > 0, "uniform": True, "orders": 0,
            "ai_orders": 0, "ai_uniform": BOWS if bows else AXES, "routine": "Constant training",
            "power": {"armed": armed, "armored": armed, "in_hand": armed, "power": power, "melee_power": power}}


def fort(squads, mil=124, day=30, wood=200, bowyer=True, adults=95, **gear):
    s = copy.deepcopy(BASE)
    s["date"] = dict(s["date"], tick=day * DAY)
    s["orders"], s["civ_alert"] = [], False
    s["settings"]["traits"] = {"militarism": mil}
    s["dwarves"].update(total=adults, adults=adults)
    s["others_on_map"].update(threats=[], threats_that_can_reach_dwarves=0)
    s["stocks"] = dict(s.get("stocks") or {}, wood=wood)
    s["buildings"]["workshops"] = dict(s["buildings"].get("workshops") or {}, Bowyers=int(bowyer), MetalsmithsForge=1)
    n = sum(q["members"] for q in squads)
    shooters = sum(q["members"] for q in squads if "Crossbow" in q["ai_uniform"])
    g = {"soldiers": n, "on_duty": n, "armed": n, "ranged_armed": shooters, "spare_crossbows": 0, "crossbows_total": shooters,
         "melee_given": n - shooters, "bolts": 50, "forges": 1, "weapon_gaps": 0, "bars": {}, "spare_weapons": {}, "spare": {}}
    g.update(gear)
    s["military"] = dict(s["military"], squads=squads, soldiers=n, gear=g, uniform_templates=list(TEMPLATES))
    return s


def rule(s, made, peaceful=False, more=0, memory=None):
    p = []
    _ranged_squad_rule(s, s["military"]["gear"], s["military"]["squads"], TEMPLATES, CFG, p, list(made), peaceful,
                       memory or Memory(), s["settings"]["traits"], **({"more": more} if more else {}))
    return p


def turned(p):
    return [x.action["squad_id"] for x in p if x.action.get("type") == "set_uniform"]


def ordered(p, recipe="wooden_crossbow"):
    return [x.action["amount"] for x in p if x.action.get("recipe") == recipe]


def warhold(**kw):
    """Spring 252: 178 full, the lone archer of 196, 197 full, axes to spare."""
    return fort([sq(178, 10), sq(196, 1, True), sq(197, 10)], **dict({"spare_weapons": {"ITEM_WEAPON_AXE_BATTLE": 12},
                                                                     "bars": {"IRON": 67}}, **kw))


@test("War-hold: 1 archer of 10 and more soldiers wanted: crossbows for the empty places, five at a time, never past the need")
def _():
    s = warhold()
    assert ordered(rule(s, [196, 197], more=9)) == [5] and ordered(rule(s, [196, 197], more=2)) == [2]
    assert ordered(rule(s, [196, 197])) == []                             # nobody more is wanted: none lie about
    s["orders"] = [{"id": 1, "recipe": "wooden_crossbow", "amount_left": 5, "by_ai": True}]
    assert ordered(rule(s, [196, 197], more=9)) == [4]
    s["military"]["gear"]["crossbows_total"] = 6
    assert ordered(rule(s, [196, 197], more=9)) == []                     # 6 there and 5 on order: ten men and one


@test("the whole plan: no further squad beside the archer's empty places; the crossbows on order, the draft fills them; "
      "nothing to make them of, or 28 days without another man: a squad as before")
def _():
    def ask(s, m=None):
        p, notes = plan(s, m or Memory())[:2]
        return {x.rule for x in p} & {"squad_make", "squad_fill"}, ordered(p), p, notes
    s = warhold()
    got, bows, _p, notes = ask(s)
    assert got == set() and bows == [5] and any("before another squad is raised" in n for n in notes), (got, bows, notes)
    s["orders"] = [{"id": 1, "recipe": "wooden_crossbow", "amount_left": 5, "amount_total": 5, "by_ai": True}]
    assert GA.draft_pace(s, Memory(), CFG, player_rules(s), 95, s["military"]["squads"])[2][True] == 5
    got, _b, p, _n = ask(s)
    assert got == {"squad_fill"} and {x.action["squad_id"] for x in p if x.rule == "squad_fill"} == {196}, got
    assert ask(warhold(wood=0, bowyer=False, bars={}))[0] == {"squad_make"}
    m, seen = Memory(), {}
    for d in range(0, 40, 3):
        seen[d] = ask(warhold(day=30 + d), m)[0]
    assert seen[0] == seen[27] == set() and seen[30] == seen[39] == {"squad_make"}, seen


@test("War-hold, 4 Obsidian 253: four birds, one crossbow, 15 bolts: the ten axemen of 217 keep their axes")
def _():
    birds = [{"id": i, "name": "Agitated Giant Tiercel Peregrine", "agitated": True, "animal": True, "flier": True, "size": 20112,
              "attacks": {"best": "edged", "count": 3, "edge": 3}, "facts": 1, "facts_v": 2, "hostile": True, "invader": False,
              "distance_to_nearest_dwarf": 8, "pos": {"x": 110, "y": 100, "z": 172}} for i in (1, 2, 3, 4)]

    def four(first, near=False, **g):
        s = fort([sq(178, 10, power=120.0), sq(196, first, True), sq(197, 10, power=110.0), sq(204, 10, power=110.0),
                  sq(217, 10, power=20.0)], **g)
        s["others_on_map"]["threats"] = copy.deepcopy(birds) if near else []
        return s
    made = [196, 197, 204, 217]
    m = Memory()
    assert turned(rule(four(1, True, bolts=15), made, memory=m)) == [] and m.ext["birds"]["tick"]      # a second squad is wanted for a year
    assert turned(rule(four(10, True, bolts=600, crossbows_total=30), made, memory=m)) == []         # not with the birds about
    assert turned(rule(four(1, bolts=15), made, memory=m)) == []
    s = four(1, bolts=600, crossbows_total=30)                            # plenty, and the first still has nine empty places
    assert turned(rule(s, made, memory=m)) == []
    s = four(10, bolts=200, crossbows_total=12)                           # the first full: the crossbows first, the change later
    p = rule(s, made, memory=m)
    assert turned(p) == [] and ordered(p) == [5], [x.action for x in p]
    s = four(10, bolts=200, crossbows_total=20)
    assert turned(rule(s, made, memory=m)) == [217]


def monastery(**kw):
    return fort([sq(180, 10), sq(208, 1, armed=0)], mil=-60, adults=80, **dict({"bolts": 0, "crossbows_total": 0}, **kw))


@test("Monastery, 8 Slate 253: the only real squad is never disarmed, alarm or none; a squad of one unarmed man is no melee squad")
def _():
    rich = {"crossbows_total": 30, "bolts": 900}
    for s in (monastery(), monastery(**rich)):
        for alert in (True, False):
            s["civ_alert"] = alert
            assert 180 not in turned(rule(s, [180, 208], True)), alert
    s = monastery()
    p = rule(s, [180, 208], True)                                         # the lone man learns to shoot: his crossbow first
    assert turned(p) == [] and ordered(p) == [1]
    assert turned(rule(monastery(**rich), [180, 208], True)) == [208]
    s = monastery(**rich)
    s["civ_alert"] = True
    assert turned(rule(s, [180, 208], True)) == [] and turned(rule(s, [180, 208])) == []


@test("a first crossbow squad: crossbows, then bolts, then the change; in an alarm nothing changes, a second squad's way back neither")
def _():
    two = [sq(1, 10), sq(2, 6)]
    p = rule(fort(two, bolts=0, crossbows_total=0), [2])
    assert turned(p) == [] and ordered(p) == [5]
    p = rule(fort(two, bolts=0, crossbows_total=6), [2])
    assert turned(p) == [] and not ordered(p) and any(str(x.action.get("recipe")).endswith("_bolts") for x in p), p
    s = fort(two, bolts=60, crossbows_total=6)
    assert turned(rule(s, [2])) == [2]
    s["civ_alert"] = True
    assert turned(rule(s, [2])) == []
    s = fort([sq(1, 10), sq(2, 10, True), sq(3, 10, True)])
    assert turned(rule(s, [2, 3])) == [2]
    s["civ_alert"] = True
    assert turned(rule(s, [2, 3])) == []


@test("weapons that weren't read are no weapons in store")
def _():
    s = fort([sq(1, 10), sq(2, 6)])
    s["military"]["gear"] = {"error": "x"}
    assert turned(rule(s, [2])) == []


@test("lua: a surgeon off the road, no labour on yet, is kept from the draft; a dabbler without the labour isn't")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    import test_110_army_size as A
    head = A.LUA[:A.LUA.index("local K = env.kept_trades()")]
    out = LuaRuntime(unpack_returned_tuples=True).execute(head + """
for i = 1, 40 do for _, l in ipairs({labors.SURGERY, labors.DIAGNOSE}) do units[i].status.labors[l] = false end end
units[9].skills, units[10].skills, units[11].skills = {SURGERY = 6}, {SURGERY = 2}, {SURGERY = 4}
local K = env.kept_trades()
assert(K[9] == 'surgeon', 'the surgeon is free to go')
assert(K[11] == 'surgeon', 'the second best too')
assert(not K[10], 'a dabbler kept')
return 'ok'""", (ROOT / "lua" / "ai-army.lua").read_text(encoding="utf-8"))
    assert out == "ok"


@test("lua: a soldier without a helm on is told with what his head wears and where the helm given to him lies")
def _():
    need_lua()
    import test_118s_ore as O
    r = O.report()
    b = r.bare_heads
    assert b.n == r.soldiers - r.held.helmed > 0, (b.n, r.soldiers)
    assert sum(b.on.values()) >= b.n and sum(b.given.values()) >= b.n, (dict(b.on), dict(b.given))


finish()
