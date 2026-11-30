"""(fix148, orders) Three order loops: the stuck hold lifted by any +1 (O3),
the fruit brew placed by the drink rule and cancelled by drink_fruit (O4),
and mood_reserve's plant cloth swapped for silk cloth for good (O5).

    python tests/test_fix148_order_loops.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

from planner import PLANNER_CONFIG, Memory, Proposal, plan, record, select, abs_tick, TICKS_PER_DAY  # noqa: E402
import order_check  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
TPD = TICKS_PER_DAY
CFG = dict(PLANNER_CONFIG, max_actions_per_cycle=50, max_orders_per_game_day=50)
IRON = "INORGANIC:IRON"


def fort() -> dict:
    s = copy.deepcopy(BASE)
    s["bridge_version"] = "0.105.46"
    s["military"]["gear"] = {"on_duty": 10, "soldiers": 10, "bars": {"IRON": 40}, "all_bars": {"IRON": 8},
                             "forges": 3, "spare": {}}
    s["supplies"] = dict(s["supplies"], fuel=10, thread_plants=12,
                         thread_kinds={"plant": 10, "yarn": 0, "silk": 30},
                         cloth_kinds={"plant": 0, "yarn": 0, "silk": 0})
    s["stone_use"] = {"usable": 300}
    s["order_desk"] = {"workshops": [{"id": i, "type": t, "jobs": 1, "built": True}
                                     for i, t in enumerate(("Masons", "Carpenters", "MetalsmithsForge", "Loom",
                                                            "Clothiers", "Craftsdwarfs"), 1)]}
    s["orders"] = []
    return s


def wo(rule, recipe, material=None, amount=2):
    a = {"type": "work_order", "recipe": recipe, "amount": amount}
    if material:
        a["material"] = material
    return Proposal(rule, a, "x", 4, True)


def placed(s, p, m):
    a, h = select([p], s, m, CFG)
    return [q.action for q in a], h


def ai_order(oid, recipe, left, material=None, **kw):
    o = {"id": oid, "recipe": recipe, "amount_left": left, "amount_total": left,
         "repeats": False, "by_ai": True, "validated": True, "active": True}
    if material:
        o["material"] = material
    o.update(kw)
    return o


def cancel(s, m, oid, stuck=None, rule="stuck_order"):
    a = {"type": "cancel_work_order", "order_id": oid}
    if stuck:
        a["stuck"] = stuck
    record([(Proposal(rule, a, "x", 6), {"ok": True})], s, m, CFG)


def later(s, days):
    s["date"] = dict(s["date"], tick=s["date"]["tick"] + int(days * TPD))
    if s["date"]["tick"] >= 403200:
        s["date"] = dict(s["date"], year=s["date"]["year"] + 1, tick=s["date"]["tick"] - 403200)


# --- O3 -------------------------------------------------------------------------------------------

@test("O3: a stuck cancel with nothing visibly missing: fuel 10 -> 11 stays held, a new forge lifts it")
def _():
    s = fort()
    s["orders"] = [ai_order(900, "metal_helm", 2, IRON)]
    m = Memory()
    cancel(s, m, 900, stuck="metal_helm")
    rec = m.order_loop["misses"]["metal_helm|INORGANIC:IRON"]
    assert rec["missing"] is None and rec["snap"]["fuel"] == 10 and rec["snap"]["shops"] == 1, rec
    assert rec["n"] == 1, rec
    s["orders"] = []
    later(s, 1)
    a, h = placed(s, wo("arms", "metal_helm", IRON), m)
    assert not a, h
    s["supplies"]["fuel"] = 11                         # a bar of fuel more: no change
    a, h = placed(s, wo("arms", "metal_helm", IRON), m)
    assert not a, h
    s["military"]["gear"]["all_bars"] = {"IRON": 9}    # a bar more: no change either
    a, h = placed(s, wo("arms", "metal_helm", IRON), m)
    assert not a, h
    s["order_desk"]["workshops"].append({"id": 50, "type": "MetalsmithsForge", "jobs": 0, "built": True})
    a, h = placed(s, wo("arms", "metal_helm", IRON), m)   # a new forge: a real change
    assert a, h


@test("O3: a busy workshop coming free is no change (nothing visibly missing)")
def _():
    rec = {"missing": None, "snap": {"inputs": 8, "fuel": 10, "workshop": 0, "shops": 1, "labour": 3}, "n": 1}
    assert not order_check._changed(rec, {"inputs": 8, "fuel": 10, "workshop": 1, "shops": 1, "labour": 3})
    assert not order_check._changed(rec, {"inputs": 8, "fuel": 11, "workshop": 1, "shops": 1, "labour": 4})
    assert order_check._changed(rec, {"inputs": 8, "fuel": 14, "workshop": 1, "shops": 1, "labour": 3})
    assert order_check._changed(rec, {"inputs": 8, "fuel": 10, "workshop": 1, "shops": 2, "labour": 3})
    # an older record (no shops in its snapshot) is never lifted by the shop count
    old = {"missing": None, "snap": {"inputs": 8, "fuel": 10, "workshop": 0, "labour": 3}}
    assert not order_check._changed(old, {"inputs": 8, "fuel": 10, "workshop": 1, "shops": 5, "labour": 3})
    # a miss that named what it lacked still lifts when that comes
    assert order_check._changed({"missing": "inputs", "snap": {"inputs": 0}}, {"inputs": 3})


@test("O3: stuck twice running: no lift at all, not even by a new forge (the hold runs its time)")
def _():
    s = fort()
    s["orders"] = [ai_order(900, "metal_helm", 2, IRON)]
    m = Memory()
    cancel(s, m, 900, stuck="metal_helm")
    later(s, 3)
    s["orders"] = [ai_order(901, "metal_helm", 2, IRON)]
    cancel(s, m, 901, stuck="metal_helm")
    rec = m.order_loop["misses"]["metal_helm|INORGANIC:IRON"]
    assert rec["n"] == 2 and m.stuck_cancelled["metal_helm"]["n"] == 2, (rec, m.stuck_cancelled)
    s["orders"] = []
    s["order_desk"]["workshops"].append({"id": 50, "type": "MetalsmithsForge", "jobs": 0, "built": True})
    s["military"]["gear"]["all_bars"] = {"IRON": 40}
    s["supplies"]["fuel"] = 100
    a, h = placed(s, wo("arms", "metal_helm", IRON), m)
    assert not a and any("stuck" in x for x in h), h
    assert not order_check._changed(rec, {"inputs": 40, "fuel": 100, "workshop": 2, "shops": 2, "labour": 9})


@test("O3: a stuck cancel long ago starts the count again")
def _():
    s = fort()
    s["orders"] = [ai_order(900, "metal_helm", 2, IRON)]
    m = Memory()
    cancel(s, m, 900, stuck="metal_helm")
    later(s, CFG["stuck_again_days"] + 5)
    s["orders"] = [ai_order(901, "metal_helm", 2, IRON)]
    cancel(s, m, 901, stuck="metal_helm")
    assert m.order_loop["misses"]["metal_helm|INORGANIC:IRON"]["n"] == 1


@test("O3: weave_plant_cloth (mood_reserve): thread +1 after a stuck cancel doesn't lift the hold")
def _():
    s = fort()
    s["orders"] = [ai_order(900, "weave_plant_cloth", 2)]
    m = Memory()
    cancel(s, m, 900, stuck="weave_plant_cloth")
    s["orders"] = []
    later(s, 1)
    s["supplies"]["thread_kinds"] = dict(s["supplies"]["thread_kinds"], plant=11)
    a, h = placed(s, wo("mood_reserve", "weave_plant_cloth"), m)
    assert not a, h
    # (the mood rule's own cloth, for a mood waiting on it, is never held)
    from planner_core import STUCK_HOLD_EXEMPT
    assert "mood" in STUCK_HOLD_EXEMPT and "mood_reserve" not in STUCK_HOLD_EXEMPT


# --- O5 -------------------------------------------------------------------------------------------

@test("O5: mood_reserve's stuck plant cloth gets no silk fallback: held, with a note; other rules still swap")
def _():
    s = fort()
    m = Memory()
    m.stuck_cancelled = {"weave_plant_cloth": {"tick": abs_tick(s) - TPD, "n": 1}}
    a, h = placed(s, wo("mood_reserve", "weave_plant_cloth"), m)
    assert not a, a
    assert any("mood_reserve" in x and "no other cloth" in x for x in h), h
    # control: another rule's plant cloth still falls back to silk (silk thread at hand)
    a, h = placed(s, wo("hospital_stock", "weave_plant_cloth"), m)
    assert [x.get("recipe") for x in a] == ["weave_silk_cloth"], (a, h)


# --- O4 -------------------------------------------------------------------------------------------

def drink_fort():
    s = copy.deepcopy(BASE)
    s["date"]["season"] = "spring"
    s["stocks"]["drink"] = 500                      # short of the target, not urgent
    s["supplies"].update(brewable_plants=0, brewable_growths=30)
    s["orders"] = []
    return s


def fruit_cancels(props):
    return [p for p in props if p.rule == "drink_fruit"]


@test("O4: brewable_growths 0 with the AI fruit brew's jobs holding the fruit: no cancel")
def _():
    s = drink_fort()
    s["supplies"]["brewable_growths"] = 0
    s["orders"] = [ai_order(2291, "brew_drink_from_fruit", 5, jobs={"n": 2, "working": 1})]
    props = plan(copy.deepcopy(s), Memory())[0]
    assert not fruit_cancels(props), [(p.rule, p.action) for p in fruit_cancels(props)]
    # no jobs open and not placed lately: cancelled, as stuck (the drink rule's wait applies)
    s["orders"] = [ai_order(2291, "brew_drink_from_fruit", 5)]
    c = fruit_cancels(plan(copy.deepcopy(s), Memory())[0])
    assert c and c[0].action.get("stuck") == "brew_drink_from_fruit", [p.action for p in c]


@test("O4: a fruit brew the drink rule placed lately isn't cancelled (before its jobs show)")
def _():
    s = drink_fort()
    s["supplies"]["brewable_growths"] = 0
    s["orders"] = [ai_order(2291, "brew_drink_from_fruit", 5)]
    m = Memory()
    m.last_fired["drink"] = abs_tick(s) - 100
    assert not fruit_cancels(plan(copy.deepcopy(s), m)[0])


@test("O4: no place/cancel loop over several cycles")
def _():
    s = drink_fort()
    m = Memory()
    placed_n, cancelled_n, oid = 0, 0, 2290
    for cyc in range(8):
        props, _notes = plan(copy.deepcopy(s), m)
        acts, _h = select(props, s, m)
        results = []
        for p in acts:
            a = p.action
            if a.get("type") == "work_order" and a.get("recipe") == "brew_drink_from_fruit":
                placed_n += 1
                oid += 1
                # the game makes jobs at once; the bridge then counts no free fruit
                s["orders"] = [o for o in s["orders"] if o.get("recipe") != "brew_drink_from_fruit"]
                s["orders"].append(ai_order(oid, "brew_drink_from_fruit", a.get("amount", 1),
                                            jobs={"n": 1}))
                s["supplies"]["brewable_growths"] = 0
            elif a.get("type") == "cancel_work_order" and p.rule == "drink_fruit":
                cancelled_n += 1
                s["orders"] = [o for o in s["orders"] if o.get("id") != a.get("order_id")]
                s["supplies"]["brewable_growths"] = 30
            results.append((p, {"ok": True}))
        record(results, s, m)
        later(s, 0.05)                              # a cycle: ~minutes of game time
    assert placed_n == 1 and cancelled_n == 0, (placed_n, cancelled_n)


@test("O4: the fruit really gone (no jobs, not lately placed): one cancel, then the drink rule's stuck wait")
def _():
    s = drink_fort()
    s["supplies"]["brewable_growths"] = 0
    s["orders"] = [ai_order(2291, "brew_drink_from_fruit", 5)]
    m = Memory()
    props, _n = plan(copy.deepcopy(s), m)
    acts, _h = select(props, s, m)
    c = [p for p in acts if p.rule == "drink_fruit"]
    assert c, [p.rule for p in acts]
    record([(p, {"ok": True}) for p in acts], s, m)
    assert "brew_drink_from_fruit" in m.stuck_cancelled, m.stuck_cancelled
    s["orders"] = []
    s["supplies"]["brewable_growths"] = 30          # the next cycle reads fruit again
    later(s, 0.05)
    props, _n = plan(copy.deepcopy(s), m)
    assert not [p for p in props if p.action.get("recipe") == "brew_drink_from_fruit"], \
        [(p.rule, p.action) for p in props if p.action.get("recipe") == "brew_drink_from_fruit"]


finish()
