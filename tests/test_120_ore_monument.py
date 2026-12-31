"""Offer preservation only when the working fort can spare that ore."""

import sys
from pathlib import Path
from types import SimpleNamespace

from harness import finish, test

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))
from planner_core import PLANNER_CONFIG, Proposal
from planner_ore_monument import offer, off


def example(**traits):
    candidate = {"inorganic": 17, "tiles": [{"x": x, "y": 20, "z": 30} for x in range(4)]}
    state = {"civ_alert": False, "others_on_map": {"threats": []}, "threats": {"were": []},
             "ore_monument": {"eligible": True, "enabled": True, "candidate": candidate, "metals": ["IRON"]},
             "industry": {"ore_stock": 20}, "dwarves": {"in_squads": 4},
             "military": {"gear": {"bars": {"IRON": 52}, "all_bars": {"IRON": 52}, "forges": 1}}}
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), traits=dict({"grandeur": 40, "wonder": 40}, **traits), memory=None)
    return state, ctx


@test("surplus actual bars and forge capacity enable one exact monument offer")
def _():
    state, ctx = example()
    proposals = []
    offer(state, ctx, proposals, [])
    assert len(proposals) == 1, proposals
    action = proposals[0].action
    assert action == {"type": "preserve_ore_monument", "candidate": state["ore_monument"]["candidate"], "bar_floor": 50}, action


@test("potential bars, low gear stock, material demand and an urgent mining offer all veto the monument")
def _():
    for bad in ({"bars": {"IRON": 49}}, {"all_bars": {"IRON": 49}}, {"forges": 0}, {"bars": {"GOLD": 99}}):
        state, ctx = example()
        state["military"]["gear"].update(bad)
        proposals = []
        offer(state, ctx, proposals, [])
        assert proposals == [], bad
    state, ctx = example()
    demand = Proposal("gear_ore", {"type": "mine_ore", "metal": "IRON", "count": 10}, "gear reserve", 4)
    proposals = [demand]
    offer(state, ctx, proposals, [])
    assert proposals == [demand]


@test("Deep Mine can preserve at Grandeur 20, with the same Wonder and completion requirements")
def _():
    state, ctx = example(grandeur=20, surface=-80)
    state["ore_monument"].update(active=True, remaining_unsmoothed=True)
    proposals = []
    offer(state, ctx, proposals, [])
    assert len(proposals) == 1
    for changes in ({"remaining_unsmoothed": False}, {"eligible": False}):
        proposals.clear()
        offer(dict(state, ore_monument=dict(state["ore_monument"], **changes)), ctx, proposals, [])
        assert proposals == []
    ctx.traits["wonder"] = 39
    proposals.clear()
    offer(state, ctx, proposals, [])
    assert proposals == []


@test("the switch off asks only to release the live reserve")
def _():
    state, ctx = example()
    ctx.cfg["ore_monument_on"] = False
    proposals, notes = [], []
    offer(state, ctx, proposals, notes)
    assert proposals == [] and notes == []
    off(state, ctx, proposals, notes)
    assert [p.action for p in proposals] == [{"type": "ore_monument_mode", "on": False}]


if __name__ == "__main__":
    finish()
