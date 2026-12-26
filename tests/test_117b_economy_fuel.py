"""(0.117, second round) The fuel's share and the ore: orders that wait for bars nobody has claim no fuel of the smelting that makes them; coke the order gate
holds keeps no charcoal off.

    python tests/test_117b_economy_fuel.py
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner_fuel_share as F  # noqa: E402
from order_check import order_gate  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, Proposal  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402

FORT_C = ROOT / "tests" / "fixtures" / "f106" / "states" / "c-y254-spring.json.gz"


def fort(fuel: int, **bars) -> dict:
    """Fort C, spring 254: 11 iron shields on order, not a bar of iron, ore in store. Its coal and its smelting order taken away."""
    s = json.loads(gzip.decompress(FORT_C.read_bytes()))
    s["supplies"]["fuel"] = fuel
    s["orders"] = [o for o in s["orders"] if o.get("recipe") not in ("smelt_ore", "coke_lignite", "steel")]
    for k in ("bars", "all_bars"):
        s["military"]["gear"][k] = {"STEEL": 4, **bars}
    return s


def smelt(s, amount=2):
    p = Proposal("smelt", {"type": "work_order", "recipe": "smelt_ore", "amount": amount, "material": "INORGANIC:HEMATITE"}, "why", 4)
    return order_gate(p, s, Memory(), CFG, abs_tick(s)), p.action["amount"]


@test("11 shields wait for iron and there is none: the ore is smelted with the 11 fuel (held for 40 days in the model)")
def _():
    s = fort(11)
    assert sum(o["amount_left"] for o in s["orders"] if o.get("recipe") == "metal_shield") == 11
    assert smelt(s) == (None, 2), smelt(s)


@test("with iron there the shields' fuel is theirs again: as many as the bars make")
def _():
    assert smelt(fort(11, IRON=20))[0]
    assert F.claimed(fort(11, IRON=3), CFG) == 4            # (of the one shield and the ten: 1 and 3)


@test("a job at the forge has its bar in hand, bars not read: counted as before")
def _():
    s = fort(11)
    for o in s["orders"]:
        if o.get("recipe") == "metal_shield":
            o["jobs"] = {"n": 1, "working": 1}
    assert F.claimed(s, CFG) == 11
    s = fort(11)
    s["military"]["gear"] = {"error": "x"}
    assert F.claimed(s, CFG) == 11


def asked(days: int, fuel=1) -> dict:
    """What is asked for fuel so many days after a coke order was cancelled as stuck: {recipe: amount}."""
    from order_check import miss_key, snapshot
    from planner_industry_stone import _industry_rules
    s, m = fort(fuel, IRON=40), Memory()
    s["stone_use"]["economic"] = {"COAL_BITUMINOUS": {"n": 20}}
    s["orders"], at = [], abs_tick(s) - days * 1200
    a = {"type": "work_order", "recipe": "coke_bituminous", "amount": 1}
    m.stuck_cancelled = {"coke_bituminous": {"tick": at, "n": 1}}
    m.order_loop = {"misses": {miss_key("coke_bituminous"): {"tick": at, "n": 1, "missing": None, "snap": snapshot("coke_bituminous", s, a, CFG)}}}
    out = []
    _industry_rules(s, m, CFG, 93, out, [])
    return {p.action["recipe"]: p.action["amount"] for p in out if p.rule == "fuel"}


@test("coke stuck 40 days ago: select()'s 28 days are over, the order gate's 56 not: charcoal meanwhile, not one fuel kept for nothing")
def _():
    assert "make_charcoal" in asked(10) and "make_charcoal" in asked(40), (asked(10), asked(40))
    late = asked(60)
    assert "coke_bituminous" in late and "make_charcoal" not in late, late


if __name__ == "__main__":
    finish()
