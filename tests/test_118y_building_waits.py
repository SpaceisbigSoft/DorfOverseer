#!/usr/bin/env python3
"""0.118y building: a keep whose last tile nobody builds holds the hall no more; a refused level gives its turn to the
next need; ten groups of buildings tried in vain do not keep the eleventh from being helped.

    python tests/test_118y_building_waits.py
"""
from __future__ import annotations
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, need_lua, test  # noqa: E402
need_lua()
import planner_built as PBT  # noqa: E402
import planner_construct as PC  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory, abs_tick, plan  # noqa: E402
from planner_core import Proposal, refusal_key  # noqa: E402
from planner_industry_crafts import _keep_rule  # noqa: E402
from test_builder import B, LUA, W  # noqa: E402
from test_planner import builds, settled_fort  # noqa: E402

T = LUA.table_from
Y = 100 * 403200


@test("the keep's roof: one tile nobody builds: waited for 60 days, then the keep is done with that tile still planned")
def _():
    W.reset()
    LUA.globals().NOW = Y
    B.now_tick = LUA.eval("function() return NOW end")
    B.ROOF_STAIR = False
    try:
        for x in range(40, 81):
            for y in range(40, 81):
                if (x, y) != (60, 60):
                    W.set(x, y, 80, T({"shape": "FLOOR", "material": "SOIL", "outside": True}))
                W.set(x, y, 81, T({"shape": "EMPTY", "outside": True}))
        assert B.place_keep(False).stage == "walls"
        for c in list(W.placed.values()):
            if c.text == "Cw":
                W.set(c.x, c.y, 80, T({"shape": "WALL", "material": "CONSTRUCTION"}))
        W.placed = T([])
        assert B.place_keep(False).stage == "roof"
        for i, c in enumerate(list(W.placed.values())):
            W.set(c.x, c.y, 81, T({"shape": "FLOOR", "material": "CONSTRUCTION"} if i else {"building": True}))
        LUA.globals().NOW = Y + 59 * 1200
        st = B.keep_status()
        assert st.roof_planned == 1 and st.stage_days == 59 and not st.wait_over, dict(st)
        assert B.place_keep(False).waiting
        LUA.globals().NOW = Y + 60 * 1200
        assert B.keep_status().wait_over is True
        r = B.place_keep(False)
        assert r.ok and r.stage == "done", dict(r)
    finally:
        B.ROOF_STAIR = True


@test("the brain: a keep's roof waited for is asked on with; 120 days at one stage hold the surface hall no more")
def _():
    s = settled_fort()
    s["dwarves"]["total"] = 60
    s["stocks"].update(boulders=500, wood=200)
    keep = {"stage": "roof", "roof_planned": 1, "stage_days": 30}
    s["buildings"]["keep"] = keep

    def asked():
        out = []
        _keep_rule(s, CFG, 60, {"surface": 90}, out, [], Memory())
        return bool(out)
    assert not asked() and PC.keep_open(s) == "roof"
    keep.update(stage_days=61, wait_over=True)
    assert asked()
    keep.update(stage="walls", walls_planned=1, stage_days=121, wait_over=None)
    assert not asked() and PC.keep_open(s) is None


@test("a bedrooms level refused lately: the dining hall the fort lacks too gets the place (nothing was begun at all)")
def _():
    s = settled_fort()
    s["buildings"]["other"]["Bed"] = 0
    s["buildings"]["zones"].pop("DiningHall", None)
    s["projects"] = {"open": [], "max_open": 2, "decorating": []}
    m = Memory()
    first = [p for p in builds(plan(copy.deepcopy(s), m)[0]) if p.rule == "build"]
    assert first and first[0].action["kind"] == "bedrooms", [p.action for p in first]
    m = Memory()
    now = abs_tick(s)
    key = refusal_key(Proposal("build", {"type": "start_project", "kind": "bedrooms"}, "", 6))
    m.refusals = {key: {"n": 2, "at": now, "until": now + 7 * 1200, "v": s.get("bridge_version"), "error": "no safe level"}}
    ps, notes = plan(copy.deepcopy(s), m)
    kinds = [p.action["kind"] for p in builds(ps) if p.rule == "build"]
    assert "dining" in kinds, (kinds, [n for n in notes if "refused" in n])


@test("ten kinds of building tried twice in vain: the eleventh is helped")
def _():
    kinds = ["WeaponTrap", "Door", "Hatch", "Well", "Bridge", "Floodgate", "StoneFallTrap", "CageTrap", "Statue", "Table"]
    rows, tried, i = [], {}, 0
    for k in kinds:
        for _ in range(2):
            i += 1
            rows.append({"id": i, "kind": k, "days": 90, "suspended": True, "reach": True, "own": True, "x": 1, "y": 1, "e": 1})
            tried[str(i)] = [2, 0]
    rows.append({"id": 99, "kind": "Cabinet", "days": 90, "suspended": True, "reach": True, "own": True, "x": 1, "y": 1, "e": 1})
    s = settled_fort()
    s["built_watch"] = {"n": len(rows), "list": rows}
    m = Memory()
    m.ext = {"built": {"t": tried}}
    ctx = type("C", (), {"cfg": CFG, "memory": m})()
    out: list = []
    PBT.follow_rule(s, ctx, out, [])
    assert [p.action.get("ids") for p in out] == [[99]], [p.action for p in out]


if __name__ == "__main__":
    finish()
