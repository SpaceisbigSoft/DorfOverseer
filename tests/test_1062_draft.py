"""(0.106.2) Soldiers in a fort too small for the civilian cap (brain/planner_draft_guard.py).

Real data: tests/fixtures/f1062/b11_spring251.json.gz, trimmed from B on the bench, 23
Dec: 11 adults (9 of them with an office), no squad, 16 iron bars and a forge. The
five goblins, the marmot and the curse are put in here. `gear_guard_on` False: before.

    python tests/test_1062_draft.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

import planner  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import _traits  # noqa: E402
from planner_military import _military_rules, soldiers_wanted  # noqa: E402
import planner_draft_guard as DG  # noqa: E402

REAL = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1062/b11_spring251.json.gz").read_bytes()))
CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, gear_guard_on=False, gear_floor_by_type_on=False)      # (0.114: and one floor of workers for every fort)
MARMOT = {"id": 5, "name": "Giant Hoary Marmot", "animal": True, "hostile": True, "size": 90000,
          "can_reach_dwarves": True}


def goblins(reach=True, n=5):
    return [{"id": 17055 + i, "name": "Goblin", "invader": True, "hostile": True, "size": 6000,
             "layer": "upper_levels", "can_reach_dwarves": reach, "pos": {"x": 80, "y": 170, "z": 169}}
            for i in range(n)]


def fort(threats=(), day=0, adults=11, mil=0, soldiers=0, bars=16, cursed=0, alarm=False):
    s = copy.deepcopy(REAL)
    # (0.107 x3) the embark's mace and sword arm two by themselves now (test_1072_army.py): here the axes decide
    for k in ("ITEM_WEAPON_MACE", "ITEM_WEAPON_SWORD_SHORT"):
        s["military"]["gear"]["spare_weapons"].pop(k, None)
    t = 208 + day * 1200
    s["date"].update(year=251 + t // 403200, tick=t % 403200)
    s["others_on_map"].update(threats=list(threats), threats_that_can_reach_dwarves=sum(
        1 for x in threats if x.get("can_reach_dwarves")))
    s["dwarves"].update(adults=adults, total=adults)
    s["settings"].setdefault("traits", {})["militarism"] = mil
    s["military"]["gear"]["bars"] = {"IRON": bars} if bars else {}
    s["threats"]["were"]["list"] = [{"id": 900 + i, "name": "x", "by_syndrome": True} for i in range(cursed)]
    s["civ_alert"] = alarm
    if soldiers:
        s["military"].update(soldiers=soldiers, squads=[squad(soldiers)])
        s["military"]["gear"].update(soldiers=soldiers, melee_given=soldiers, armed=soldiers)
    return normalize(s)


def squad(n, routine="Off duty"):
    return {"id": 300, "name": "Guard", "members": n, "size": 10, "leader": True, "routine": routine, "orders": 0,
            "ai_orders": 0, "power": {"armed": n, "power": 4 * n}}


def want(s, m=None, cfg=CFG):
    return soldiers_wanted(s, s["dwarves"]["total"], cfg, memory=m)


def run(s, m, cfg=CFG):
    p, n = [], []
    _military_rules(s, m, cfg, _traits(s), s["dwarves"]["total"], p, n, gate_rules=False)
    return p, n


def of(p, kind):
    return [x for x in p if x.action.get("type") == kind]


@test("the gates shut and the goblins are held off: the floor's 3 still stand (they fell to 0 at once)")
def _():
    m = Memory()
    s = fort(goblins(), alarm=True)
    DG.note_danger(s, m, CFG)
    assert want(s, m) == 3 and want(s, m, OFF) == 3
    held = fort(goblins(reach=False), day=1, alarm=True)
    assert want(held, m) == 3 and want(held, m, OFF) == 0
    p, _n = run(held, m)
    assert of(p, "make_squad"), "raised while they stand at the gate"
    p, _n = run(held, m, OFF)
    assert not of(p, "make_squad")


@test("kept days after the last goblin, by the last sight of them or the alarm; then the standing guard of two")
def _():
    m = Memory()
    DG.note_danger(fort(goblins()), m, CFG)
    assert want(fort(day=20, bars=0), m) == 3
    assert want(fort(day=29, bars=0), m) == 0 and want(fort(day=29), m) == 2
    m.ai_alert_raised = True
    DG.note_danger(fort(day=20, alarm=True), m, CFG)               # the alarm for them still up: held on
    assert want(fort(day=40, bars=0), m) == 3
    m.ai_alert_raised = False
    DG.note_danger(fort(day=60), m, CFG)
    assert "danger" not in m.ext["gear"]
    # nobody is sent home after it: three stay, though two are wanted
    p, _n = run(fort(day=60, soldiers=3), m)
    assert not of(p, "squad_trim")


@test("a marmot drafts nobody past the cap, not even with a siege remembered; a lone goblin asks the few")
def _():
    m = Memory()
    m.culture = {"sieges": 5}
    m.defence_floor = {"present_tick": 251 * 403200 + 208}
    s = fort([MARMOT], bars=0)
    assert DG.danger_now(s, CFG) == ("", "")
    assert want(s, m) == 0 and want(s, m, OFF) == 3, (want(s, m), want(s, m, OFF))
    assert want(fort(goblins(n=1), bars=0)) == 3                   # one alone is no squad that can fight
    assert want(fort(goblins(), adults=7)) == 2 and want(fort(goblins(), adults=8)) == 2


@test("cursed dwarves of the fort's own: three soldiers before the moon; one sealed in a cell is no danger")
def _():
    s = fort(cursed=3, bars=0)
    assert want(s) == 3 and want(s, None, OFF) == 0
    p, n = run(s, Memory())
    assert of(p, "make_squad") and any("cursed" in x for x in n), n
    s = fort(cursed=1, bars=0)
    s["threats"]["were"]["list"][0]["sealed"] = True
    assert want(s) == 0


@test("a visiting were loose: the guard is drafted (it read as 'a dwarf is berserk'); a berserk dwarf still stops it")
def _():
    were = {"id": 77, "name": "Urist, Werecivet", "transformed": True, "can_reach_dwarves": True, "size": 60000,
            "kinds": ["NightCreature"]}
    assert of(run(fort([were], soldiers=1), Memory())[0], "squad_fill")
    s = fort([were], soldiers=1, adults=20)
    assert of(run(s, Memory())[0], "squad_fill")
    p, n = run(s, Memory(), OFF)
    assert not of(p, "squad_fill") and any("berserk" in x for x in n)
    s["hazards"]["berserk"] = [{"id": 3, "name": "Mad"}]
    assert not of(run(s, Memory())[0], "squad_fill")


@test("peace: two from ten adults on, with weapons or a forge for them; Militarism, a crisis, no iron: none")
def _():
    assert want(fort()) == 2 and want(fort(), None, OFF) == 0
    assert want(fort(adults=9)) == 0 and want(fort(adults=10)) == 2 and want(fort(adults=14)) == 2
    assert want(fort(adults=15)) == 3
    assert want(fort(bars=0)) == 0 and want(fort(mil=-80)) == 0 and want(fort(mil=-60)) == 2
    s = fort(bars=0)
    s["military"]["gear"]["spare_weapons"]["ITEM_WEAPON_AXE_BATTLE"] = 2
    assert want(s) == 2
    s = fort()
    s["supplies"]["fuel"] = 0
    assert want(s) == 0                                             # no charcoal: the forge makes nothing
    m = Memory()
    m.crisis = {"why": "unhappy"}
    assert want(fort(), m) == 0
    # it stands down to eight adults, whatever the bars
    assert want(fort(adults=8, soldiers=2, bars=0)) == 2 and want(fort(adults=7, soldiers=2)) == 0


@test("a small fort's squad trains while many are idle, works otherwise, and isn't stood down days after the danger")
def _():
    m = Memory()
    m.squads_made = [300]
    s = fort(soldiers=2)
    m.idle_avg, m.idle_hands = 0.0, False
    assert [x.action["routine"] for x in of(run(s, m)[0], "squad_routine")] == ["Ready"]      # works, armed
    m.idle_avg, m.idle_hands = 0.5, True
    s["military"]["squads"] = [squad(2, "Ready")]
    m.ext["gear"]["rested_at"] = {"300": 251 * 403200}
    got = of(run(s, m)[0], "squad_routine")
    assert [x.action["routine"] for x in got] == ["Constant training"], got
    m.idle_avg, m.idle_hands, m.squads_trained = 0.0, False, [300]
    s["military"]["squads"] = [squad(2, "Constant training")]
    assert [x.action["routine"] for x in of(run(s, m)[0], "squad_routine")] == ["Ready"]      # (0.107 x3) not off duty: the axe stays on
    assert [x.action["routine"] for x in of(run(s, m, dict(CFG, gear_small_ready_on=False))[0], "squad_routine")] == ["Off duty"]
    m.ext["gear"]["danger"] = {"tick": 251 * 403200, "why": "5 enemies"}
    assert not of(run(s, m)[0], "squad_routine")


def replay(cycles, scene):
    """The whole chain (note_cycle, plan, select, record) over the real fort, a game day a
    cycle, the fort answering: squads made and filled, axes four days after the order."""
    clock, real = [1.8e9], (time.time, time.monotonic)
    time.time, time.monotonic = (lambda: clock[0]), (lambda: clock[0] - 1.7e9)
    m, sq, pool, axes, orders, log = Memory(), [], [16989, 16990], 0, [], []
    try:
        for c in range(cycles):
            clock[0] += 13
            threats = scene(c)
            s = fort(threats, day=c, alarm=0 < c < 20 and bool(threats))
            n = sum(q["members"] for q in sq)
            armed = min(n, axes)
            for q in sq:
                q["power"] = {"armed": armed, "power": 4 * n}
            s["military"].update(squads=copy.deepcopy(sq), soldiers=n, draft_ids=list(pool), draft_pool=len(pool))
            g = s["military"]["gear"]
            g.update(soldiers=n, melee_given=armed, armed=armed, squads=len(sq))
            g["spare_weapons"]["ITEM_WEAPON_AXE_BATTLE"] = axes - armed
            s["orders"] += [{"recipe": "metal_battle_axe", "amount_left": k, "amount_total": k, "by_ai": True,
                             "id": 9000 + at, "jobs": {"n": 1, "working": 1}} for at, k in orders]
            planner.note_cycle(s, m)
            allowed, _held = planner.select(planner.plan(s, m)[0], s, m)
            done = []
            for p in allowed:
                a, r = p.action, {"ok": True}
                t = a.get("type")
                if t == "make_squad":
                    sq.append(dict(squad(1), uniform=False))
                    r["squad_id"] = 300
                elif t == "squad_fill":
                    k, pool = pool[:a["count"]], pool[a["count"]:]
                    sq[0]["members"] += len(k)
                    r = {"ok": bool(k), "added": [{"unit_id": i} for i in k]}
                elif t == "squad_routine":
                    sq[0]["routine"] = a["routine"]
                elif t == "set_uniform":
                    sq[0].update(uniform=True, ai_uniform="AI " + a["kind"])
                elif t == "work_order" and a.get("recipe") == "metal_battle_axe":
                    orders.append((c, a["amount"]))
                done.append((p, r))
                if t in ("make_squad", "squad_fill", "squad_routine", "set_uniform", "squad_trim") or \
                        a.get("recipe") == "metal_battle_axe":
                    log.append((c, t, a.get("routine") or a.get("count") or a.get("amount")))
            planner.record(done, s, m)
            axes += sum(k for at, k in orders if c - at >= 4)
            orders = [x for x in orders if c - x[0] < 4]
    finally:
        time.time, time.monotonic = real
    return sq, axes, log


@test("replay, real: goblins whose reach comes and goes for 20 days, then 50 quiet ones: three soldiers, armed, no flapping")
def _():
    sq, axes, log = replay(70, lambda c: goblins(reach=c % 3 == 0) if c < 20 else [])
    count = {t: sum(1 for x in log if x[1] == t) for t in {x[1] for x in log}}
    assert len(sq) == 1 and sq[0]["members"] == 3 and axes == 3, (sq, axes, log)
    assert count == {"make_squad": 1, "squad_fill": 1, "set_uniform": 1, "work_order": 1, "squad_routine": 2}, log
    first = {t: min(x[0] for x in log if x[1] == t) for t in count}
    assert first["make_squad"] == 0 and first["squad_fill"] <= 2, log
    assert [x for x in log if x[1] == "squad_routine"][1][0] >= 26, log     # training over a week after the last goblin


@test("replay, real: peace, a marmot about: a guard of two, its axes ordered first, nothing after")
def _():
    sq, axes, log = replay(70, lambda c: [MARMOT])
    assert sq[0]["members"] == 2 and axes == 2 and len(log) == 5 and log[0][1] == "work_order", log
    assert max(x[0] for x in log) <= 4, log


finish()
