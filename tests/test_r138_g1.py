"""(r138 G1, the player 29 Nov) A great beast INSIDE the fort is fought.

Overnight 28-29 Nov: dust, cloud and fireball beasts walked among the
civilians (A, C, E, F, D) while every squad was held by the safety cuts
(no melee at dust/cloud/webs/fire) and a 2x bar; "the shelter stays the whole
fort": hiding was impossible, and a lone axedwarf killed the beast in a brawl.
Now inside the fort (planner_military_threats.beast_inside) a dust/cloud/web
beast is judged as any great danger at about even odds; a fire breather inside
gets melee only when the shelter can't separate the civilians from it
(no_refuge). Outside the fort everything stays as 0.105.137.

    python tests/test_r138_g1.py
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
import planner_inside_beast as PIB  # noqa: E402
from planner_matchup import judge  # noqa: E402

BEAST = {"id": 900, "name": "Baitinsects", "can_reach_dwarves": True, "great_danger": True,
         "kinds": ["Forgotten Beast"], "size": 2_500_000, "facts": True}
# outside rows carry the bridge's layer_at too: `upper_levels` is the surface as well
DUST = dict(BEAST, breath=["dust"], layer="upper_levels")
CLOUD = dict(BEAST, breath=["poison_gas"], layer="upper_levels")
FIRE = dict(BEAST, breath=["fire"], fire_breather=True, fire_how="fireball", layer="upper_levels")
INSIDE = {"inside": True}


def squads_for(row: dict, ratio: float) -> float:
    """A melee squad power (two squads) at which the judge gives `ratio`: the
    outside weights, or at a fire breather (melee counts nothing there) the
    inside ones (PIB._lifted: its breath counted once)."""
    sq = [{"power": {"power": 1.0, "melee_power": 1.0, "ranged_power": 0.0}} for _ in range(2)]
    j = judge([row], sq)
    if not j["army"]:
        j = dict(j, ratio=judge([PIB._lifted(row)], sq)["army"] / max(1.0, j["need"]))
    return ratio / j["ratio"]


def fort(threat: dict, ratio: float, shelter: dict | None = None, kill=None):
    from test_k48_squad_orders import fort as kfort
    s = kfort()
    s["others_on_map"]["threats"] = [dict(threat)]
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
    p = squads_for(dict(threat), ratio)
    for q in s["military"]["squads"]:
        q["power"] = {"power": p, "melee_power": p, "ranged_power": 0.0, "armored": 10, "skill": 10}
    if kill:
        q = s["military"]["squads"][0]
        q.update(ai_orders=1, orders=1, kill_ids=list(kill))
    s["military"]["soldiers"] = 20
    s["civ_alert_ready"] = True
    s["settings"]["attack_policy"] = "all"
    if shelter is not None:
        s["shelter_plan"] = shelter
    return s


def run(s):
    r = plan(s, Memory())
    return r[0], [n for n in (r[1] if len(r) > 1 else []) if isinstance(n, str)]


def melee_at(props, i=900):
    return [p for p in props if p.action.get("type") == "squad_orders" and i in (p.action.get("kill") or [])]


def recalls(props):
    return [p for p in props if p.action.get("type") == "squad_orders" and p.action.get("clear")]


CAND = {"z": 100, "civ_reached": 194, "d_threat": None, "civ_p90": 10, "tiles": 900, "drink": 900, "wells": 2,
        "food": 900}
DANGER = {"id": 900, "name": "Baitinsects", "inside": True, "to_shelter": 0}
WHOLE_FORT = {"danger": True, "current": {"levels": []}, "dangers": [DANGER], "candidates": []}   # no level holds them
REFUGE = {"danger": True, "current": {"levels": []}, "dangers": [DANGER], "candidates": [CAND]}


@test("beast_inside: intruders inside, the row's inside; not layer upper_levels alone (the surface is that too)")
def _():
    from test_k48_squad_orders import fort as kfort
    s = kfort()
    assert PIB.beast_inside(s, {"id": 1, "inside": True})
    assert not PIB.beast_inside(s, {"id": 2, "layer": "upper_levels"})
    assert PIB.beast_not_below(s, {"id": 2, "layer": "upper_levels"})
    s["entrances"]["intruders_inside"] = [3]
    assert PIB.beast_inside(s, {"id": 3})
    assert not PIB.beast_inside(s, {"id": 4, "layer": "surface"})
    assert not PIB.beast_inside(s, {"id": 5, "layer": "Cavern1", "inside": False})


@test("no_refuge: the shelter stays the whole fort / no level away holds them -> True; a refuge level -> False")
def _():
    from test_k48_squad_orders import fort as kfort
    s = kfort()
    assert not PIB.no_refuge(s, {})                    # no plan: nothing known, as before
    s["shelter_plan"] = WHOLE_FORT
    assert PIB.no_refuge(s, {})
    s["shelter_plan"] = REFUGE
    assert not PIB.no_refuge(s, {})
    # a picked shelter, the danger inside 0 steps from it, no other level: none
    s["shelter_plan"] = dict(REFUGE, current={"levels": [100]}, dangers=[dict(DANGER, to_shelter=0)])
    assert PIB.no_refuge(s, {})
    # a picked shelter, the danger far from it: a refuge
    s["shelter_plan"] = dict(REFUGE, current={"levels": [100]}, dangers=[dict(DANGER, to_shelter=200)])
    assert not PIB.no_refuge(s, {})
    s["shelter_plan"] = WHOLE_FORT
    s["civ_alert_shelter"] = "player"
    assert not PIB.no_refuge(s, {})                    # the player's own burrow


@test("A: a dust beast inside, the squads 59 against 70: sent; the same beast outside: held as 0.105.137")
def _():
    props, notes = run(fort(dict(DUST, **INSIDE), 59 / 70))
    assert melee_at(props), notes
    props, notes = run(fort(DUST, 59 / 70))
    assert not melee_at(props), [(p.rule, p.action) for p in props]


@test("C: a dust beast inside, 208 against 191: sent; outside: held")
def _():
    props, notes = run(fort(dict(DUST, **INSIDE), 208 / 191))
    assert melee_at(props), notes
    assert not melee_at(run(fort(DUST, 208 / 191))[0])


@test("E: a dust beast inside, 161 against 129, a squad already on it: not recalled by _no_melee_beasts; outside: recalled")
def _():
    props, notes = run(fort(dict(DUST, **INSIDE), 161 / 129, kill=[900]))
    assert not recalls(props), [(p.rule, p.reason) for p in recalls(props)]
    props, notes = run(fort(DUST, 161 / 129, kill=[900]))
    assert recalls(props), notes


@test("E: _no_melee_beasts itself calls no melee squad back from a beast inside")
def _():
    s = fort(dict(DUST, **INSIDE), 161 / 129, kill=[900])
    threats = {900: s["others_on_map"]["threats"][0]}
    props, notes = [], []
    PMT._no_melee_beasts(s, Memory(), {"min_squad_to_fight": 1}, threats, {900}, s["military"]["squads"],
                         props, notes)
    assert not props and not notes


@test("F: a cloud breather inside, the shelter the whole fort, 100 against 198: sent; outside: held")
def _():
    props, notes = run(fort(dict(CLOUD, **INSIDE), 100 / 198, shelter=WHOLE_FORT))
    assert melee_at(props), notes
    assert not melee_at(run(fort(CLOUD, 100 / 198, shelter=WHOLE_FORT))[0])


@test("D: a fireball beast inside with no refuge: melee sent; with a refuge: no melee (crossbows only as before)")
def _():
    props, notes = run(fort(dict(FIRE, **INSIDE), 1.5, shelter=WHOLE_FORT))
    assert melee_at(props), notes
    props, notes = run(fort(dict(FIRE, **INSIDE), 1.5, shelter=REFUGE))
    assert not melee_at(props), [(p.rule, p.action) for p in melee_at(props)]
    # outside, no refuge or not: no melee
    assert not melee_at(run(fort(FIRE, 5.0, shelter=WHOLE_FORT))[0])


@test("D: a melee squad on the fire breather inside with no refuge isn't called back by the fire rule")
def _():
    props, notes = run(fort(dict(FIRE, **INSIDE), 1.5, shelter=WHOLE_FORT, kill=[900]))
    assert not [p for p in recalls(props) if p.rule == "squad_recall" and "fire" in p.reason], \
        [(p.rule, p.reason) for p in recalls(props)]
    props, notes = run(fort(dict(FIRE, **INSIDE), 1.5, shelter=REFUGE, kill=[900]))
    assert recalls(props), notes


@test("fight_or_hide inside=True: the bar is about even (a fire breather's 2x too)")
def _():
    s = fort(dict(FIRE, **INSIDE), 1.05, shelter=WHOLE_FORT)
    able = s["military"]["squads"]
    info: dict = {}
    from planner import PLANNER_CONFIG
    ok, words = PMT.fight_or_hide(s, Memory(), dict(PLANNER_CONFIG), [s["others_on_map"]["threats"][0]], able,
                                  info=info, inside=True)
    assert ok and info["bar"] <= 1.0, (words, info)
    ok, words = PMT.fight_or_hide(s, Memory(), dict(PLANNER_CONFIG), [FIRE], able)
    assert not ok, words


@test("fight_or_hide inside=True hands over to planner_matchup.fight_or_hide(inside=True) when it exists (G4)")
def _():
    import planner_matchup as PM
    seen = []
    had = getattr(PM, "fight_or_hide", None)
    PM.fight_or_hide = lambda *a, **k: seen.append(k.get("inside")) or (True, "stub")
    try:
        props, notes = run(fort(dict(DUST, **INSIDE), 0.1))
        assert seen and all(seen) and melee_at(props), (seen, notes)
        seen.clear()
        run(fort(DUST, 5.0))
        assert not seen                      # outside: the old judgement, not the inside one
    finally:
        if had is None:
            del PM.fight_or_hide
        else:
            PM.fight_or_hide = had


@test("near gates: unbeatable() at about even for a beast inside, fight_ratio 2.0 outside")
def _():
    from planner_near_gates import unbeatable
    from planner import PLANNER_CONFIG
    cfg = dict(PLANNER_CONFIG)
    s = fort(dict(DUST, **INSIDE), 1.3)
    assert not unbeatable(s, Memory(), cfg, [s["others_on_map"]["threats"][0]])[0]
    s = fort(DUST, 1.3)
    assert unbeatable(s, Memory(), cfg, [s["others_on_map"]["threats"][0]])[0]


@test("_beast_hunt: a beast inside is never 'kept sealed ... holding it'; the lure leaves it alone")
def _():
    import planner_threats as PT
    import planner_lure as PL
    from planner import PLANNER_CONFIG
    s = fort(dict(DUST, **INSIDE), 0.3)
    s.setdefault("threats", {})["sealed"] = {PT.ALL_CAVERNS: {"days": 9}}
    notes, props = [], []
    b = {"id": 900, "name": "Baitinsects", "kind": "forgotten beast"}
    m = Memory()
    r = PT._beast_hunt(s, dict(PLANNER_CONFIG), m, {}, [b], [], [], {PT.ALL_CAVERNS: {}}, False, props, notes)
    assert r is False and not props
    assert not any("kept sealed" in n or "holding it" in n for n in notes), notes
    assert any("not down in the caverns" in n for n in notes), notes
    s["lures"] = {"lures": [], "beasts": [b]}
    assert PL._loose_beasts(s) == []
    s["others_on_map"]["threats"][0] = dict(DUST, layer="Cavern1")
    assert [x["id"] for x in PL._loose_beasts(s)] == [900]


finish()
