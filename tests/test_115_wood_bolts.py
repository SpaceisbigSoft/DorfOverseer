"""(0.115) More wood for the range while the stock is good: the owner's yes of 25 Dec 2026, for military forts.

    python3 tests/test_115_wood_bolts.py
"""
from __future__ import annotations

import test_114_bolts_supply as BS
from harness import finish, test
from planner import Memory


def fort(wood, militarism=140, ordered=100, bolts=15, **kw):
    s, g = BS.fort_b(bones=0, bone_units=0, wood=wood, **kw)
    s.setdefault("settings", {}).setdefault("traits", {})["militarism"] = militarism
    m = Memory()
    m.ext["bolt_wood"] = {"year": s["date"]["year"], "now": {"all": ordered, "bolts": bolts}, "last": {}}
    return s, g, m


def lots(s, g, m, **cfg):
    return sum(n for r, n, _p in BS.orders(s, g, m, **cfg) if r == "wooden_bolts")


@test("the 15% used up: a War-hold with much wood shoots on, a peaceful fort and one with little wood do not; the number 0 turns it off")
def _():
    assert lots(*fort(227)) > 0
    assert lots(*fort(227, militarism=0)) == 0 == lots(*fort(100))
    assert lots(*fort(227), bolts_wood_rich_share=0) == 0


@test("it ends at 40% of the wood ordered, and always leaves 60 logs")
def _():
    assert lots(*fort(227, bolts=40)) == 0
    s, g, m = fort(227)
    assert lots(s, g, m) > 0
    s["stocks"]["wood"] = 63
    assert 0 < lots(s, g, m) <= 3


@test("no to and fro: begun at more than 120 logs, it goes on at 90, ends at 60, and at 90 does not begin again")
def _():
    s, g, m = fort(121)
    got = []
    for wood in (121, 90, 60, 90, 121):
        s["stocks"]["wood"] = wood
        got.append(lots(s, g, m) > 0)
    assert got == [True, True, False, False, True], got


@test("the fight's own want of bolts takes no more wood for it")
def _():
    s, g, m = fort(227, units=100, kept=100, kept_metal=0, bars=0)
    a = [x for x in BS.ask(s, g, m) if x.get("recipe") == "wooden_bolts"]
    assert not a, a


if __name__ == "__main__":
    finish()
