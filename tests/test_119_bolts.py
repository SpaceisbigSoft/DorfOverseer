"""The siege store's planner and the old bridge's treatment of range bolts.

    python tests/test_119_bolts.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402

with patch.object(harness, "test", lambda name: (lambda f: f)):
    import test_114_bolts_supply as BS  # noqa: E402

import planner_bolt_store as ST  # noqa: E402
import planner_bolt_supply as S  # noqa: E402
import planner_bolts as PB  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_provisions import hunters_wanted  # noqa: E402
from planner_quiet import _bolts  # noqa: E402


CFG = {**PLANNER_CONFIG, **ST.CONFIG}


def fort(held=0, units=500, kept=250, throwers=0, **kw):
    s, g = BS.fort_b(units=units, kept=kept, **kw)
    s["dwarves"]["total"] = 100
    s.setdefault("settings", {})["traits"] = {}
    s["buildings"]["workshops"].update(Bowyers=1, Craftsdwarfs=1)
    g.update(bolts=units + held, bolts_free=0, bolt_store={"units": held, "throwers": throwers})
    return s, g


def ask(s, m=None, before=(), engines_only=False, **cfg):
    p = list(before)
    cfg = {**CFG, "gear_bolts_after_armour_on": False, **cfg}
    with patch.object(PB, "bolts_held", return_value=""), \
            patch("planner_core.food_per_dwarf", return_value=100), \
            patch("planner_farms.drink_known_short", return_value=False), \
            patch("planner_siege_watch.invaders", return_value=[]), \
            patch("planner_core.held_off_threats", return_value=[]):
        ST.rule(s, cfg, p, m if m is not None else Memory(), engines_only=engines_only)
    return [x for x in p if x.rule == "bolt_store"]


@test("the fort's part grows from 30 to 100 citizens, and the engines each add 100")
def _():
    assert CFG["gear_bolt_store_on"] is True
    assert ST.wanted(29, True, 0, {}, CFG) == 0
    assert ST.wanted(30, True, 0, {}, CFG) == 25
    assert 25 < ST.wanted(65, True, 0, {}, CFG) < 500
    assert ST.wanted(100, True, 0, {}, CFG) == 500
    assert ST.wanted(150, True, 0, {"militarism": 50}, CFG) + 500 == 1250
    assert ST.wanted(100, True, 1, {"fortification": 50}, CFG) == 850
    assert ST.wanted(100, True, 2, {"militarism": -50}, CFG) == 450
    assert ST.wanted(10, False, 2, {}, CFG) == 200
    assert ST.wanted(100, False, 0, {"militarism": 50}, CFG) == 0


@test("begin below 80 percent, keep filling past it, and stop at the target")
def _():
    m = Memory()
    got = [bool(ask(fort(held=n)[0], m)) for n in (400, 399, 475, 500, 475, 399)]
    assert got == [False, True, True, False, False, True], got
    p, = ask(fort(held=475)[0], m)
    assert p.action == {"type": "work_order", "recipe": "metal_bolts", "amount": 1, "material": "INORGANIC:IRON"}
    PB.record_practice(p.action, {"ok": True}, m, 0)
    assert "bolt_practice" not in m.ext
    assert ask(fort()[0], m, gear_bolt_store_on=False) == []
    assert ask(fort(held=475)[0], m) == []


@test("free bolts are on their way to the store and only the remaining gap is ordered")
def _():
    s, g = fort(held=350)
    m = Memory()
    for free, lots in ((0, 6), (25, 5), (149, 1)):
        g["bolts_free"] = free
        p, = ask(s, m)
        assert p.action["recipe"] == "metal_bolts" and p.action["amount"] == lots
    for free in (150, 175, 500):
        g["bolts_free"] = free
        assert ask(s, m) == []
    g["bolts_free"] = 125
    assert ask(s, m)[0].action["amount"] == 1
    g["bolt_store"]["units"] = 500
    g["bolts_free"] = 0
    assert ask(s, m) == [] and "bolt_store_fill" not in m.ext


@test("store wood has its own allowance and a reported order is booked only once")
def _():
    s, _ = fort(bars=CFG["bolt_bars_keep"], bones=5, bone_units=75, wood=150)
    s["settings"]["traits"]["militarism"] = 50
    s.setdefault("date", {})["year"] = 250
    s["orders"] = []
    m = Memory()
    cfg = {**CFG, "gear_bolts_stock_on": False, "bolts_wood_free": 3}
    PB.note_wood(s, m)
    p, = ask(s, m, gear_bolts_stock_on=False, bolts_wood_free=3)
    assert p.action["recipe"] == "wooden_bolts" and p.action["bolt_store"] is True
    assert p.action["amount"] == 3
    reply = {"ok": True, "order_id": 71, "amount": 3}
    PB.book_wood(p.action, reply, m, 250 * 403200)
    PB.book_wood(p.action, reply, m, 250 * 403200)
    s["orders"] = [BS.order(71, "wooden_bolts", 3)]
    PB.note_wood(s, m)
    assert PB.wood_book(m)["now"] == {"all": 3, "store": 3}
    assert PB.wood_share(m) is None
    assert PB.wood_lots(m, cfg) == 3
    assert PB.wood_lots(m, cfg, share=0.4, store=True) == 0

    squad = {"type": "work_order", "recipe": "wooden_bolts", "amount": 2}
    PB.book_wood(squad, {"ok": True, "order_id": 72}, m, 250 * 403200)
    assert PB.wood_book(m)["now"] == {"all": 5, "store": 3, "bolts": 2}
    assert PB.wood_share(m) == 1 and PB.wood_lots(m, cfg) == 1
    assert PB.wood_lots(m, cfg, share=0.4, store=True) == 0

    s["date"]["year"] = 251
    s["orders"] = []
    PB.note_wood(s, m)
    assert PB.wood_book(m)["last"]["store"] == 3
    assert PB.wood_lots(m, cfg) == 3
    assert PB.wood_lots(m, cfg, share=0.4, store=True) == 3


@test("store orders charged against rich stock leave the squads' share unchanged")
def _():
    m = Memory()
    m.ext["bolt_wood"] = {"year": 250, "now": {"all": 100, "bolts": 10}, "last": {}, "ids": []}
    before = PB.wood_lots(m, CFG), PB.wood_share(m)
    action = {"type": "work_order", "recipe": "wooden_bolts", "amount": 34, "bolt_store": True}
    PB.book_wood(action, {"ok": True, "order_id": 81}, m, 250 * 403200)
    assert PB.wood_book(m)["now"]["store"] == 34
    assert (PB.wood_lots(m, CFG), PB.wood_share(m)) == before


@test("squad orders, open orders and an alarm with ordinary bolt stocks all hold the store")
def _():
    s, g = fort(held=300, units=260)
    p = []
    PB.bolts_order(s, g, {**CFG, "gear_metal_on": False}, p, Memory(), 10, 500, True, s["stocks"]["wood"])
    assert any(x.action.get("recipe") == "bone_bolts" and x.action.get("practice") for x in p)
    assert ask(s, before=p) == []
    s["orders"] = [BS.order(1, "bone_bolts", 2)]
    assert ask(s) == []
    s["orders"] = []
    s["civ_alert"] = True
    assert ask(s) == []
    s, _ = fort(held=300, units=50, kept=50)
    s["civ_alert"] = True
    assert ask(s)


@test("armour and weapons keep their metal, moods keep their bones, and the wood floor holds")
def _():
    s, g = fort()
    assert ask(s)[0].action["recipe"] == "metal_bolts"
    with patch.object(PB, "bars_first", return_value=True):
        assert ask(s)[0].action["recipe"] == "bone_bolts"
    g["weapon_gaps"] = 1
    assert ask(s)[0].action["recipe"] == "bone_bolts"

    s, _ = fort(bars=CFG["bolt_bars_keep"], bones=5, bone_units=75, wood=121)
    assert ask(s) == []
    s["settings"]["traits"]["militarism"] = 50
    m = Memory()
    assert ask(s, m)[0].action["recipe"] == "wooden_bolts"
    s["stocks"]["wood"] = 61
    assert ask(s, m)[0].action["amount"] == 1
    s["stocks"]["wood"] = 60
    assert ask(s, m) == []


@test("protected bolts are neither spares nor part of the squads' supply")
def _():
    s, g = fort(held=350)
    g.update(spare_crossbows=2, ranged_armed=10)
    cfg = {**CFG, "hunt_bolts_per_hunter": 20, "hunters_max": 2}
    assert hunters_wanted(s, cfg)[0] == 0
    g["bolts"] += 25
    assert hunters_wanted(s, cfg)[0] == 1

    s, g = fort(held=350, units=50, kept=50)
    m = Memory()
    S.note_idle(s, m)
    assert m.ext["bolt_idle"]["low"] == 0
    assert PB.bolts_low(s, m, CFG)
    s["military"]["squads"][1]["ammo"].pop("reserve_metal")
    assert _bolts(s, CFG).startswith("50 bolts for 10")


@test("a thrower can ask on its own, and an older report leaves store orders off")
def _():
    s, g = fort(held=0, units=0, kept=0, throwers=1)
    s["military"]["squads"].clear()
    s["dwarves"]["total"] = 20
    p, = ask(s, engines_only=True)
    assert p.action["amount"] == 4
    g.pop("bolt_store")
    assert ask(s, engines_only=True) == []


@test("lua: the existing sort puts soft stacks on the range entry")
def _():
    from harness import have_lua, skip
    if not have_lua():
        skip("no lupa")
    with patch.object(harness, "test", lambda name: (lambda f: f)):
        from test_r2_h4 import ammo_env
    lua, n, env, _eq, _sq7, sq8 = ammo_env()
    lua.execute("""local env = ...
        env.dfhack.matinfo = {decode = function(it) return (it.id == 92 or it.id == 94)
            and {inorganic = {id = 'IRON'}, material = {flags = {IS_METAL = true}}} or nil end}""", env)
    env.set_bolts(sq8, 500)
    assert env.assign_bolts(False, 20).ok
    assert env.split_bolts(8, 100, False).ok
    assert env.sort_bolts(8, 50, False).ok
    practice = sq8.ammo.ammunition[1].assigned
    assert [practice[i] for i in range(n(practice))] == [91, 93, 98]


if __name__ == "__main__":
    raise SystemExit(finish())
