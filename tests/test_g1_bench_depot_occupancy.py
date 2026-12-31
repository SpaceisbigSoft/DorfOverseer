"""The drawing bench reads depot occupancy from the positions used by its actions."""
from __future__ import annotations

import gzip
import json
import sys
from types import SimpleNamespace

from harness import ROOT, finish, need_lua, test

sys.path[:0] = [str(ROOT / name) for name in ("tools", "brain")]
import plan_years as P  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG  # noqa: E402
from planner_depot import depot_rule  # noqa: E402

LAND = ROOT / "tests" / "fixtures" / "f120" / "brook1.embark.json.gz"
ACTION = {"type": "inner_depot"}


@test("Brook1 War-hold waits for the last dwarf to leave the depot hall")
def _():
    need_lua()
    with gzip.open(P.GY.FIRST, "rt", encoding="utf-8") as source:
        fort = P.Fort(P.dressed(json.load(source), "War-hold", {}), str(LAND))
    fort.day = 391
    e = fort.E
    y, z = 145, 171

    def at(x):
        return {"x": x, "y": y, "z": z}

    # Build the placed, linked state on one connected floor.
    floor = e.table({"mat": "STONE", "sub": True, "hidden": False, "outside": False, "water": 0, "magma": False})
    for x in range(144, 172):
        e.W.set(x, y, z, "FLOOR", floor)
    e.W.people(144, y, z)
    bridge = e.W.building("Bridge", 160, y, 160, y, z, e.table({"text_": "ga(1x1)"}))
    lever = e.W.building("Trap", 146, y, 146, y, z, e.table({"trap_type": e.g.df.trap_type.Lever}))
    e.W.building("TradeDepot", 164, y, 164, y, z, e.table({"accessible": True}))
    e.W.add_mechanisms(2)
    link = e.call(e.mod("ai-gates").link_lever, lever.id, bridge.id, False)
    assert link["ok"], link
    e.work()

    b = e.mod("ai-builder")
    e.mod("ai-util").site_put("ai-overseer/founded", e.table(at(148)), True)
    # The passage has been planned and its first tile is still solid.
    for x in range(166, 169):
        e.W.set(x, y, z, "WALL", floor)
    b.site_put(b.DEEP_DEPOT_KEY, e.table({
        "stage": "placed", "inside": True, "levels": 1, "start": at(157), "dir": [1, 0],
        "gate": at(160), "lever": at(146), "depot": at(164), "tiles": [at(164), at(165)],
        "hall": {"x1": 164, "x2": 165, "y1": y, "y2": y, "z": z},
        "passage": [at(x) for x in range(166, 169)],
    }), True)
    occupant = e.W.units[4]
    occupant.pos = e.table(at(165))

    ctx = SimpleNamespace(cfg=PLANNER_CONFIG, traits={}, memory=Memory(), citizens=24)

    def report():
        fort.sections()
        return fort.w["inner_depot"]

    def proposed(depot):
        proposals = []
        state = {"inner_depot": depot, "civ_alert": False, "others_on_map": {"threats": []}}
        depot_rule(state, ctx, proposals, [])
        return [proposal.action for proposal in proposals]

    seen = report()
    blocked = fort.answer(ACTION, None)
    assert blocked["waiting"] and blocked["error"] == "someone is in the hall", blocked
    assert occupant.pos.x == 165 and not bridge.gate_flags.raised
    assert seen["step"] == "raise" and seen.get("waiting") and seen["why"] == blocked["error"], seen
    assert proposed(seen) == []

    occupant.pos = e.table(at(144))
    ready = report()
    assert ready["step"] == "raise" and not ready.get("waiting"), ready
    assert proposed(ready) == [ACTION]
    raised = fort.answer(ACTION, None)
    assert raised["ok"] and raised["step"] == "raise", raised
    assert report()["step"] == "passage" and bridge.gate_flags.raised


if __name__ == "__main__":
    sys.exit(finish())
