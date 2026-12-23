"""(0.107.3) War rules that cancelled each other: each passed its own tests, and together a
squad stood still, ran to and fro, or a rule never got its turn. The states are the real
forts of 5 Dec (tests/fixtures/f106/states) and B on the bench (f1062), with the danger put in.

    python tests/test_1073_clash_war.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

import planner_army  # noqa: E402
import planner_upkeep as UP  # noqa: E402
from digest import normalize  # noqa: E402
from features import f_alarm  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan, select  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY, abs_tick  # noqa: E402
from planner_draft_guard import may_train  # noqa: E402
from planner_military_few import few_rule  # noqa: E402
from planner_military_weres import done_order, live_kills  # noqa: E402

CFG = dict(PLANNER_CONFIG)


def state(name):
    p = ROOT / ("tests/fixtures/f1062/b11_spring251.json.gz" if name == "bench" else f"tests/fixtures/f106/states/{name}.json.gz")
    s = json.loads(gzip.decompress(p.read_bytes()))
    s.pop("_run", None)
    return s


def foe(i, reach=True, **k):
    return dict({"id": 17900 + i, "name": "Goblin", "race": "GOBLIN", "invader": True, "hostile": True, "size": 60000,
                 "layer": "upper_levels", "can_reach_dwarves": reach, "distance_to_nearest_dwarf": 30,
                 "pos": {"x": 80, "y": 170, "z": 169}}, **k)


def titan(i=0, **k):
    return foe(i, name="Titan", race="TITAN", invader=False, great_danger=True, kinds=["Titan"], size=9_000_000, **k)


def fort(name, threats=(), inside=(), alarm=True, berserk=(), **squads):
    s = copy.deepcopy(state(name))
    s["others_on_map"].update(threats=list(threats),
                              threats_that_can_reach_dwarves=sum(1 for t in threats if t["can_reach_dwarves"]))
    s["entrances"].update(intruders_inside=list(inside), armed=bool(threats))
    s["civ_alert"], s["hazards"]["berserk"] = alarm, list(berserk)
    s["threats"]["were"]["list"] = []
    for q in s["military"]["squads"]:
        for k in ("kill_ids", "stationed", "sheltering", "guarding", "kill_dead", "kill_spared", "parched"):
            q.pop(k, None)
        q.update(ai_orders=0, orders=0)
        q.update(copy.deepcopy(squads))
        if squads:
            q.update(ai_orders=1, orders=1)
    return normalize(s)


def orders(s, m=None, sel=True):
    m = m or Memory()
    m.ai_alert_raised = True
    props, notes = plan(s, m, CFG)
    if sel:
        props, _held = select(props, s, m, CFG)
    return props, notes


def on_squads(props):
    """[(squad id, "kill" ids | "clear" | action type)]"""
    out = []
    for p in props:
        a = p.action
        for i in ([a["squad_id"]] if a.get("squad_id") is not None and a["type"].startswith("squad_o") else
                  a.get("squads") or [] if a["type"] in ("shelter_squads", "guard_gate") else []):
            out.append((i, "clear" if a.get("clear") else sorted(a["kill"]) if a.get("kill") else a["type"]))
    return out


# --- 1. the gate guard and the enemy behind it ---------------------------------------------

@test("two goblins inside, 28 held off outside, every squad on the gate guard: one leaves for them, the others keep "
      "the gate (52 soldiers stood at the shut gate for as long as it went on)")
def _():
    gate = {"guarding": True, "stationed": {"x": 108, "y": 149, "z": 170}}
    ins = [17900, 17901]
    s = fort("a-y254-summer", [foe(i, reach=i < 2, distance_to_nearest_dwarf=3 if i < 2 else 40) for i in range(30)], ins, **gate)
    go = [(i, k) for i, k in on_squads(orders(s)[0]) if k == ins]
    n = len([q for q in s["military"]["squads"] if q["members"] >= 3])
    assert go and len(go) < n, (go, n)
    CFG["gear_guards_in_on"] = False
    try:
        assert not [x for x in on_squads(orders(s)[0]) if x[1] == ins]          # as it was
    finally:
        CFG.pop("gear_guards_in_on")
    # nobody inside: the guard stays whole
    s = fort("a-y254-summer", [foe(i, reach=False) for i in range(30)], **gate)
    assert not [x for x in on_squads(orders(s)[0]) if isinstance(x[1], list)]


@test("one of the fort's own changed into a beast while every squad guards the gate: guards go for it, one squad stays")
def _():
    s = fort("a-y254-summer", [foe(i, reach=False) for i in range(20)], berserk=[{"id": 17424, "name": "Cog", "changed": True}],
             guarding=True, stationed={"x": 108, "y": 149, "z": 170})
    go = [x for x in on_squads(orders(s)[0]) if x[1] == [17424]]
    assert go and len(go) < len(s["military"]["squads"]), go


# --- 2. "attack everything" and the beast past the squads -----------------------------------

@test("under 'attack everything' a titan the squads are not sent at is hidden from: they hold the choke or the shelter "
      "(they stayed on their training, neither fighting nor holding)")
def _():
    s = fort("b-y251-summer", [titan(distance_to_nearest_dwarf=5)], [17900])
    s["settings"]["attack_policy"] = "all"
    got = on_squads(orders(s)[0])
    assert planner_army.hiding(s, Memory(), CFG) == (True, []), planner_army.hiding(s, Memory(), CFG)
    assert any(k == "shelter_squads" for _i, k in got) and not any(isinstance(k, list) for _i, k in got), got


# --- 3. a cycle each way ---------------------------------------------------------------------

def small(kill, held=2, **k):
    p = {"armed": held, "power": 1.5 * held, "melee_power": 1.5 * held, "ranged_power": 0.0, "weapons": {"iron": held}}
    return dict({"id": 300, "name": "Guard", "members": held, "size": 10, "routine": "Ready", "orders": 1, "ai_orders": 1,
                 "power": p, "kill_ids": kill}, **k)


@test("two armed soldiers after a beast inside are not called to the shelter for goblins outside (and back, a cycle each); "
      "nor by the hiding rule")
def _():
    cog = [{"id": 17424, "name": "Cog", "changed": True}]
    s = fort("bench", [foe(0), foe(1), foe(2)], berserk=cog)
    s["military"]["squads"] = [small([17424])]
    got = on_squads(orders(s)[0])
    assert not [x for x in got if x[1] == "shelter_squads"], got
    s = fort("bench", [titan()], berserk=cog)
    s["military"]["squads"] = [small([17424], held=4)]
    got = on_squads(orders(s)[0])
    assert not [x for x in got if x[1] == "shelter_squads"], got


@test("the few on an enemy inside stay on it as it steps from 5 tiles to 6 off a dwarf (they turned to the choke and back)")
def _():
    import planner_matchup
    s = fort("bench", [foe(0, distance_to_nearest_dwarf=9), foe(1), foe(2)], [17900])
    t = {x["id"]: x for x in s["others_on_map"]["threats"]}
    old, planner_matchup.matchup = planner_matchup.matchup, lambda *a, **k: (0.7, "")
    try:
        p: list = []
        few_rule(s, CFG, [small([17900])], list(t), t, {17900}, p, [])
        assert not p, [x.action for x in p]
        few_rule(s, CFG, [small([], ai_orders=0, orders=0)], list(t), t, {17900}, p, [])
        assert not any(x.action.get("kill") for x in p)            # not sent out at those odds from the start
    finally:
        planner_matchup.matchup = old


@test("a squad whose targets are dead goes at the next enemy in the same cycle, no recall first")
def _():
    old, new = 17800, foe(5, distance_to_nearest_dwarf=2)
    s = fort("a-y254-summer", [new], [new["id"]], kill_ids=[old], kill_dead=[old])
    got = on_squads(orders(s)[0])
    assert any(isinstance(k, list) and new["id"] in k for _i, k in got), got
    # nobody about: the recall goes as before
    got = on_squads(orders(fort("a-y254-summer", kill_ids=[old], kill_dead=[old]))[0])
    assert got and all(k == "clear" for _i, k in got), got


@test("live_kills and done_order: the dead, the spared and the ones off the map are no targets; a guard is not free")
def _():
    s = fort("bench", [foe(0)])
    q = small([17900, 17800, 17801], kill_dead=[17800])
    assert live_kills(s, q) == [17900] and not done_order(q)
    assert done_order(small([17800], kill_dead=[17800])) and not done_order(small([17800], kill_dead=[17800], guarding=True))
    assert not done_order(small([]))


# --- 4. never its turn ------------------------------------------------------------------------

@test("the near-gates burrow let go takes no slot of the action limit (it waited behind three others for good); a taking up, "
      "and an expansion step, do")
def _():
    s = state("a-y254-summer")
    m = Memory()
    sl = UP.Slots(m, s, CFG, lambda p: p.rule)
    off = Proposal("near_gates", {"type": "near_gates", "on": False}, "over", 4)
    on = Proposal("near_gates", {"type": "near_gates", "on": True, "radius": 25}, "a titan", 1)
    sl.ordinary = CFG["max_actions_per_cycle"]
    assert not sl.full(off, sl.ordinary) and sl.full(on, sl.ordinary)
    before = sl.ordinary
    sl.take(off, before)
    assert sl.ordinary == before
    assert sl.full(Proposal("grove", {"type": "keep_grove", "on": False}, "x", 6), sl.ordinary)


@test("a small fort's squad on the AI's own Ready trains while hands are idle (it read as sent off duty by the player: never)")
def _():
    s = state("bench")
    now = abs_tick(s)
    m = Memory(squads_trained=[300])
    m.ext["gear"] = {"rested_at": {"300": now - 40 * TICKS_PER_DAY}}
    q = {"id": 300, "members": 3, "routine": "Ready"}
    assert may_train(s, m, CFG, q, True, 0) and not may_train(s, m, CFG, q, False, 0)
    assert not may_train(s, m, CFG, dict(q, routine="Off duty"), True, 0)      # the player's own off duty stays


# --- 5. the alarm -----------------------------------------------------------------------------

@test("a new titan raises the alarm though it came down 20 seconds ago; the same one flickering waits the hold")
def _():
    from planner_alarm import ON, _alarm_switch
    for was, up in (([], True), ([17900], False)):
        m = Memory()
        m.switches = {"alarm": {"on": False, "at": 1_000_000.0, "c": 0, "by": "rule"}}
        m.ext["alarm"] = {"was": was}
        s = fort("a-y254-summer", [titan(distance_to_nearest_dwarf=40)], alarm=False)
        s["wall_time"] = 1_000_020.0
        p = [Proposal("threat_alert", dict(ON), "1 threat(s) can reach the dwarves", 0)]
        _alarm_switch(s, m, CFG, p, [], False)
        assert bool(p) is up, (was, p)


@test("the food work goes into the shelter after the redraw of the same cycle, which drops it")
def _():
    from types import SimpleNamespace
    s = fort("a-y254-summer")
    s.update(civ_alert_shelter="ai", alarm_foes={"n": 1, "lurk": 0, "watch": {}})
    m = Memory()
    m.ext["alarm"] = {"up": {"t": abs_tick(s) - 9 * TICKS_PER_DAY, "foes": {}}}
    p: list = []
    f_alarm.work_rule(s, SimpleNamespace(memory=m, cfg=CFG), p, [])
    assert p and p[0].priority > 2, p


if __name__ == "__main__":
    finish()
