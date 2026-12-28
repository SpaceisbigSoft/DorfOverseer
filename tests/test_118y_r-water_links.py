"""(0.118y r-water) What the readers of 0.118w's water left open: a toppled lever's link asked for for ever, a waterwork's link in no
sum of the mechanisms that wait, and a survey's old cistern plan whose tunnel goes round its floodgate.

    python tests/test_118y_r-water_links.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import harness  # noqa: E402
import planner_mechanisms as PM  # noqa: E402
import test_112_power_pump as PP  # noqa: E402
import test_117_speed_cistern as TC  # noqa: E402
import test_waterworks as TW  # noqa: E402
from test_item30_mechanisms import fort  # noqa: E402

harness.RESULTS.clear()

GONE = """local env, W = ...
  W.asked = 0
  env.is_linked = function() return false end
  env.link_pending = function() return false end
  env.link = function() W.asked = W.asked + 1 return {ok = false, rejected = true, error = 'no lever with id 7'} end"""


@test("power and moat: a lever that is gone gives the work up after three tries, as before 0.118w")
def _():
    g, seen, r = PP.built()
    seen, r = g.run("power", days=90, until=("linking",), source="wheel")
    assert seen[-1] == "linking", (seen, dict(r))
    g.lua.execute(GONE, g.env, g.W)
    for _i in range(4):
        r = g.step("power")
    assert g.wk("power").stage == "held" and "lost 3 times" in r.error and g.W.asked == 3, (dict(r), g.W.asked)

    env, W = TW.moat_world()
    TW.step(env, "moat"); TW.step(env, "moat")
    wk = W.saved["ai-overseer/waterworks"].works.moat
    W.dig_all(wk.plan.dig)
    TW.step(env, "moat")
    W.dig_all(wk.plan.dig2)
    TW.step(env, "moat")
    W.build_all()
    assert TW.step(env, "moat").stage == "linking"
    TW.LUA.execute(GONE, env, W)
    for _i in range(4):
        r = TW.step(env, "moat")
    assert r.stage == "held" and "lost 3 times" in r.error and W.asked == 3, (dict(r), W.asked)


@test("a waterwork's link counts among the links that wait; one linked, on its way, shut or unbuilt does not")
def _():
    def need(**row):
        s = fort(0, waterworks={"works": {"moat": dict({"kind": "moat"}, **row)}, "refused": {}})
        return sum(n for what, n, _ in PM.mechanism_demand(s) if what == "the waterworks")
    assert need(stage="linking", linked=False) == 2 and need(stage="linking") == 2 and need(stage="building", build_left=0) == 2
    for row in ({"stage": "linking", "linked": True}, {"stage": "linking", "link_pending": True}, {"stage": "linking", "shut": "a flood"},
                {"stage": "building", "build_left": 1}, {"stage": "building"}, {"stage": "digging"}, {"stage": "done"}):
        assert need(**row) == 0, row


@test("cistern: a plan made before 0.118w whose tunnel turns round its floodgate is not taken; the new ones are")
def _():
    old_bad = new_ok = 0
    try:
        for seed in range(24):
            lua, B = TC.fort(seed, seed % 9, seed % 3 == 0)
            for holds in (False, True):
                B.CISTERN_GATE_HOLDS = holds
                p = lua.eval("function(B) return (B.plan_cistern(1, 6, {tunnel = 30, seconds = 60})) end")(B)
                if p is None:
                    continue
                c = p.shaft and (p.shaft.x, p.shaft.y, p.shaft.x, p.shaft.y) or (p.cistern.x1, p.cistern.y1, p.cistern.x2, p.cistern.y2)
                q = p.tunnel_path[2]
                turns = q is not None and q.x in (c[0] - 1, c[2] + 1) and q.y in (c[1] - 1, c[3] + 1)
                B.CISTERN_GATE_HOLDS = False
                good = B.cistern_plan_valid(p)
                good = good if isinstance(good, bool) else good[0]
                B.CISTERN_GATE_HOLDS = True
                r = B.cistern_plan_valid(p)
                if turns:
                    assert not holds and good and r is not True and r[0] is False and "corner" in r[1], (seed, r)
                    old_bad += 1
                elif good:
                    assert r is True, (seed, r)
                    new_ok += holds
    finally:
        TC.RH.B.CISTERN_GATE_HOLDS = False
    assert old_bad and new_ok, (old_bad, new_ok)


if __name__ == "__main__":
    finish()
