"""(0.105.151 item13) Strange moods stop failing for want of leather, and the
yarn reserve stops wasting shearing and spinning.

D, 5 Dec 19:00-19:31: a fey mood needed 1 leather; a goat, a dog and an
alpaca went to the butcher, none of their hides tanned; the fort's last
leather went into the AI's own leather_quiver order (cancelled too late);
catatonic, dead of thirst. 19:23: a waterskin order of 2 and a quiver order
of 2 each capped at "the 4 leather kept (a reserve of 2)". A: 44 spin_thread
and 8 shear orders in ~6 h while "2 yarn cloth, a reserve of 2" never moved.

    python tests/test_0105151_item13_mood_leather.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish, skip  # noqa: E402

import planner_moods as PM  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory, select  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
WHO = {"name": "Onul", "unit_id": 16971}


def av(**kw):
    a = {"free": 0, "reach": 0, "forbidden": 0, "forbidden_reach": 0, "dump": 0, "job": 0, "other": 0,
         "held": 0, "trader": 0, "hospital": 0}
    a.update(kw)
    return a


def fort() -> dict:
    s = copy.deepcopy(BASE)
    s["orders"] = []
    s["buildings"]["workshops"].update(Butchers=1, Tanners=1, Leatherworks=1)
    s["others_on_map"] = dict(s.get("others_on_map") or {}, tame_animals=22)
    s["herd"] = {"marked": 0, "marked_waiting": 0}
    s["provisions"] = {"butchery": {"butchers": 5, "tanners": 5, "hides": 0, "corpses": 0}}
    s.setdefault("supplies", {}).update({"cloth_kinds": {"plant": 9, "silk": 9, "yarn": 9},
                                         "thread_kinds": {"plant": 0}, "thread_plants": 0, "hides": 0})
    return s


def leather_mood(s, **avail):
    s["moods"] = {"list": [{"unit_id": 16971, "name": "Onul", "craft": True, "missing": [
        {"index": 0, "item": "SKIN_TANNED", "quantity": 1, "flags": [], "avail": av(**avail)}]}]}
    return s["moods"]["list"][0]["missing"]


def ai_order(oid, recipe, left):
    return {"id": oid, "recipe": recipe, "amount_left": left, "amount_total": left, "by_ai": True}


def order(rule, recipe, n):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": n}, rule, 4, True)


# ---- (1) the AI's own leather orders and the reserve ----------------------------------------

@test("(1) a mood wanting leather with 1 'in the dwarf's walk': the AI's quiver order is still held (D 19:15)")
def _():
    s = fort()
    s["stocks"]["leather"] = 3
    leather_mood(s, free=1, reach=1)                      # on hand by the count
    recipes, _ = PM.mood_blocked(s)
    assert "leather_quiver" in recipes and "leather_waterskin" in recipes, recipes
    allowed, held = select([order("arms", "leather_quiver", 1)], s, Memory())
    assert not allowed and any("strange mood waits" in h for h in held), held
    # the dwarf carries it: nothing held for it
    leather_mood(s, held=1)
    assert "leather_quiver" not in PM.mood_blocked(s)[0]


@test("(1) a mood wanting leather cancels the AI's open leather orders at once, on hand or not")
def _():
    s = fort()
    s["orders"] = [ai_order(598, "leather_quiver", 1), ai_order(599, "leather_waterskin", 2),
                   dict(ai_order(600, "leather_armor", 1), by_ai=False),       # the player's: left be
                   ai_order(601, "leather_cap", 0)]                             # done: nothing to cancel
    missing = leather_mood(s, free=1, reach=1)
    props: list = []
    PM._mood_materials(s, "Onul", "Fey", missing, 2, props, [], CFG, Memory(), 16971, 0, 100)
    cancels = sorted(p.action["order_id"] for p in props if p.action.get("type") == "cancel_work_order")
    assert cancels == [598, 599], [p.action for p in props]
    # nothing cancelled twice when another job also holds the fort's last
    missing = leather_mood(s, free=1, reach=0, job=1)
    props = []
    PM._mood_materials(s, "Onul", "Fey", missing, 2, props, [], CFG, Memory(), 16971, 0, 100)
    cancels = [p.action["order_id"] for p in props if p.action.get("type") == "cancel_work_order"]
    assert len(cancels) == len(set(cancels)) and {598, 599} <= set(cancels), cancels


@test("(1) the reserve counts the leather no job holds, net of the AI's open leather orders")
def _():
    s = fort()
    s["stocks"].update(leather=4, leather_free=3)
    assert PM.mood_reserve_counts(s)["leather"] == 3
    del s["stocks"]["leather_free"]                       # an older bridge
    assert PM.mood_reserve_counts(s)["leather"] == 4
    s["orders"] = [ai_order(625, "leather_waterskin", 2)]
    # (0.105.152 moods) the standing kit keeps 5 from 40 citizens; off, the old reserve
    import planner_mood_kit as MK
    assert PM.reserve_room(s, CFG)["leather_quiver"][0] == 4 - 2 - MK.kit_want(s, CFG, "leather", 2)
    room = PM.reserve_room(s, dict(CFG, moods_on=False))["leather_quiver"]
    assert room[0] == 4 - 2 - CFG["reserve_leather"] and "claimed" in room[1], room
    allowed, held = select([order("arms", "leather_quiver", 2)], s, Memory())
    assert not allowed and any("would use up" in h for h in held), held


@test("(1) D 19:23: a waterskin order and a quiver order in one cycle share the leather over the line")
def _():
    s = fort()
    s["stocks"]["leather"] = 4                            # reserve 2: room for 2 in all
    ps = [order("flasks_order", "leather_waterskin", 2), order("arms", "leather_quiver", 2)]
    allowed, held = select(ps, s, Memory())
    total = sum(p.action["amount"] for p in allowed if str(p.action.get("recipe")).startswith("leather_"))
    assert total <= 4 - CFG["reserve_leather"], ([p.action for p in allowed], held)
    rooms = {"a": (2, "w"), "b": (2, "w"), "c": (5, "x")}
    PM.reserve_spend(rooms, {"recipe": "a", "amount": 2})
    assert rooms == {"a": (0, "w"), "b": (0, "w"), "c": (5, "x")}, rooms


# ---- (2) the mood's slaughter and its tanning -------------------------------------------------

@test("(2) a mood's slaughter queues tan_hide too (with a tanner's); none without a tanner's")
def _():
    s = fort()
    x = leather_mood(s)[0]
    acts, why = PM._mood_make(s, x, "leather", Memory(), CFG, mood=WHO)
    kinds = [a.get("recipe") or a.get("type") for a, _ in acts]
    assert "slaughter_one" in kinds and "tan_hide" in kinds and why is None, (kinds, why)
    s["orders"] = [ai_order(700, "tan_hide", 1)]          # already on order: not again
    acts, _ = PM._mood_make(s, x, "leather", Memory(), CFG, mood=WHO)
    assert "tan_hide" not in [a.get("recipe") for a, _ in acts], acts
    s = fort()
    del s["buildings"]["workshops"]["Tanners"]
    acts, _ = PM._mood_make(s, leather_mood(s)[0], "leather", Memory(), CFG, mood=WHO)
    assert "tan_hide" not in [a.get("recipe") for a, _ in acts], acts


@test("(2) the first animal still being butchered or tanned: no second slaughter (D: goat, dog, alpaca)")
def _():
    s = fort()
    x = leather_mood(s)[0]
    m = Memory()
    m.mood_slaughter["16971"] = PM.abs_tick(s)
    s["date"]["tick"] += 10 * TICKS_PER_DAY                # past g6_mood_slaughter_again_days (8)
    for state in ({"orders": [ai_order(700, "tan_hide", 1)]},
                  {"provisions": {"butchery": {"butchers": 5, "hides": 0, "corpses": 1}}},
                  {"provisions": {"butchery": {"butchers": 5, "hides": 1, "corpses": 0}}}):
        t = copy.deepcopy(s)
        t.update(state)
        acts, why = PM._mood_make(t, x, "leather", m, CFG, mood=WHO)
        assert "slaughter_one" not in [a.get("type") for a, _ in acts] and why is None, (state, acts)
    # nothing on its way: another animal after the wait
    acts, _ = PM._mood_make(s, x, "leather", m, CFG, mood=WHO)
    assert "slaughter_one" in [a.get("type") for a, _ in acts], acts
    # a tan order that never ran holds the next animal only so long (3 x the wait)
    t = copy.deepcopy(s)
    t["orders"] = [ai_order(700, "tan_hide", 1)]
    t["date"]["tick"] += 20 * TICKS_PER_DAY
    acts, _ = PM._mood_make(t, x, "leather", m, CFG, mood=WHO)
    assert "slaughter_one" in [a.get("type") for a, _ in acts], acts


@test("(2) a hide cut since the tan_hide jobs were cancelled: tanned (the cancels made no dead route)")
def _():
    s = fort()
    x = leather_mood(s)[0]
    import planner_mood_help
    orig = planner_mood_help.dead_order

    def dead(s_, recipe, cfg=None):
        return "DF cancels the tan hide jobs" if recipe == "tan_hide" else orig(s_, recipe, cfg)
    PM.dead_order = dead
    try:
        s["provisions"]["butchery"]["hides"] = 1
        acts, why = PM._mood_make(s, x, "leather", Memory(), CFG, mood=WHO)
        assert [a.get("recipe") for a, _ in acts] == ["tan_hide"] and why is None, (acts, why)
    finally:
        PM.dead_order = orig


# ---- (3) trader's goods out of the leather count ----------------------------------------------

@test("(3) Lua: the stock walk leaves out a trader's leather and leather in a trader's bin; (0.118) bought leather is ours, but for the switch")
def _():
    if LuaRuntime is None:
        skip("lupa not installed")
    src = (ROOT / "lua" / "ai-bridge-report.lua").read_text(encoding="utf-8")
    assert "skin and traders_goods(item)" in src
    lua = LuaRuntime(unpack_returned_tuples=True)
    start = src.index("function traders_goods(item)")
    end = src.index("\nend\n", start) + 5
    lua.execute("dfhack = {items = {getContainer = function(it) return it.bin end}}\n" + src[start:end])
    f = lua.eval("traders_goods")
    t = lua.eval("function(tr, fo, btr) local bin = btr ~= nil and {flags = {trader = btr}} or nil "
                 "return {flags = {trader = tr, foreign = fo}, bin = bin} end")
    lua.execute("OURS = true  function reqscript() return {imports_ours = function() return OURS end} end")
    assert f(t(True, False, None)) and f(t(False, False, True)) and not f(t(False, True, None))
    lua.execute("OURS = false")
    assert f(t(False, True, None)) and f(t(True, False, None))
    assert not f(t(False, False, None)) and not f(t(False, False, False))
    assert not f(lua.eval("{}"))                          # an odd item fails open
    civic = (ROOT / "lua" / "ai-bridge-report-civic.lua").read_text(encoding="utf-8")
    assert "leather = true}" in civic                     # stocks.leather_free reported


# ---- (4) shear / spin fruitless counter --------------------------------------------------------

def placed_reserve(s, m, props, notes):
    """The reserve rule, each order taken by the bridge (record books what it is judged against)."""
    PM._mood_reserve_rule(s, m, CFG, props, notes)
    for p in props:
        PM.note_reserve_order(p, {"ok": True}, s, m)


def yarn_fort(cloth: int) -> dict:
    s = fort()
    s["supplies"]["cloth_kinds"]["yarn"] = cloth
    s["supplies"].update({"shearable": 3, "shearable_ready": 3, "thread_kinds": {"plant": 0, "yarn": 0}})
    s["buildings"]["workshops"].update(Farmers=1, Loom=1)
    s["stocks"]["leather"] = 20
    return s


@test("(4) A: shear+spin orders in a row raising no yarn thread or cloth: paused, one note; again after the pause")
def _():
    want = CFG["reserve_yarn_cloth"]
    if not want:
        skip("no yarn reserve configured")
    m = Memory()
    s = yarn_fort(want)
    placed, said = 0, []
    for _ in range(8):                                    # each order done, no yarn ever seen
        props, notes = [], []
        placed_reserve(s, m, props, notes)
        placed += sum(1 for p in props if p.action.get("recipe") == "spin_thread")
        said += notes
        s["date"]["tick"] += 100
    assert placed == 3, (placed, said)
    yarn = [n for n in said if "shear and spin" in n]
    assert len(yarn) == 1 and "28 days" in yarn[0], said
    assert isinstance(m.reserve_process["yarn"].get("paused_until"), int)
    assert Memory.from_dict(m.to_dict()).reserve_process == m.reserve_process
    s["date"]["tick"] += 29 * TICKS_PER_DAY
    props = []
    placed_reserve(s, m, props, [])
    assert "spin_thread" in [p.action.get("recipe") for p in props], props


@test("(4) yarn thread rising resets the count; a shear or spin still on order: nothing placed again")
def _():
    want = CFG["reserve_yarn_cloth"]
    if not want:
        skip("no yarn reserve configured")
    m = Memory()
    s = yarn_fort(want)
    for i in range(6):
        props = []
        placed_reserve(s, m, props, [])
        s["supplies"]["cloth_kinds"]["yarn"] = want       # the woven cloth used up elsewhere
        s["supplies"]["thread_kinds"]["yarn"] = 0
        s["date"]["tick"] += 100
        if i % 2 == 0:
            # thread came of the last spin, then woven away: each judged fruitful
            m.reserve_process["yarn"]["last"] = [-1, -1]
    assert int(m.reserve_process["yarn"].get("fruitless") or 0) == 0
    assert "paused_until" not in m.reserve_process["yarn"]
    s["orders"] = [ai_order(800, "shear_creature", 1)]
    props = []
    PM._mood_reserve_rule(s, Memory(), CFG, props, [])
    assert not [p for p in props if p.action.get("recipe") in ("spin_thread", "shear_creature")], props


finish()
