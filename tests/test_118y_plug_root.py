"""(0.118y plug) 27 Dec 2026, scn-20261227163719-99de: "DFHack's dig-now didn't dig the plug" four times, and no log said
what the tile was. dig-now never digs a tree's root (dig-now.cpp, is_diggable), but the cistern's search took one for solid
rock. No plug is planned there now; the refusal says what the tile was; a plug that can never be dug has the cistern
retired (no water has come in) instead of asked for 84 days. No miner is ever sent, and the floodgate stays shut.

    python tests/test_118y_plug_root.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import harness  # noqa: E402
import test_builder as TB  # noqa: E402
import test_fix148_cistern as TF  # noqa: E402

harness.RESULTS.clear()
LUA, W, B = TB.LUA, TB.W, TB.B
KEY = "ai-overseer/cistern"


def root(plan, material="ROOT"):
    W.set(plan.plug.x, plan.plug.y, plan.intake_z, LUA.table_from({"shape": "WALL", "material": material}))


def replan():
    r = B.plan_cistern()
    return r if hasattr(r, "cistern") else r[0]


def opening(plan, dig_now):
    """The cistern at `opening`, its gate shut and linked; dig_now: the body of DFHack's command. The step's answer, the gate."""
    TB._cistern_game()
    fg, lv = plan.floodgate, plan.lever
    g = LUA.globals()
    gate = g.MKB(fg.x, fg.y, plan.intake_z, 1, LUA.table_from({"gate_flags": LUA.table_from({"closed": True}), "built": True}))
    lever = g.MKB(lv.x, lv.y, plan.well.z, 2, LUA.table_from({"built": True}))
    g.LINKS[gate.id] = LUA.table_from([lever.id])
    W.persist[KEY] = LUA.table_from({"stage": "opening", "plan": plan, "lever_id": lever.id, "gate_id": gate.id})
    LUA.execute("dfhack.run_command_silent = function(cmd, a, b, id) " + dig_now + " end")
    return gate


@test("the search takes no tree's root for its plug, and a plan whose plug has become one is no longer valid")
def _():
    plan = TB._shaft_plan()[0]
    ok = B.cistern_plan_valid(plan)
    assert (ok[0] if isinstance(ok, tuple) else ok) is True, ok
    root(plan)
    ok = B.cistern_plan_valid(plan)
    assert isinstance(ok, tuple) and ok[0] is False and "root" in ok[1], ok
    new = replan()
    assert new is not None and (new.plug.x, new.plug.y) != (plan.plug.x, plan.plug.y), "the root planned as the plug again"
    k = W.get(new.plug.x, new.plug.y, new.intake_z or new.cistern.z)
    assert k.material != "ROOT", dict(k)


@test("dig-now leaves a root: the refusal says what the tile is, the gate stays shut, no order stays; the state says it is dead")
def _():
    plan = TB._shaft_plan()[0]
    root(plan)
    gate = opening(plan, "return '', CR_OK")
    try:
        for n in (1, 2):
            r = B.cistern_step(False)
            assert not r.ok and "didn't dig the plug" in r.error and "root wall" in r.error, dict(r)
            assert gate.gate_flags.closed is True
            f = B.cistern_status().plug_fail
            assert f.n == n and f.dead is True and "root" in f.why, dict(f)
    finally:
        W.persist[KEY] = None


@test("dig-now fails on plain rock: its answer is in the refusal, and the cistern is not called dead")
def _():
    plan = TB._shaft_plan()[0]
    opening(plan, "return 'Map is not available!', 1")
    try:
        r = B.cistern_step(False)
        assert not r.ok and "stone wall" in r.error and "Map is not available" in r.error, dict(r)
        f = B.cistern_status().plug_fail
        assert f.n == 1 and not f.dead, dict(f)
    finally:
        W.persist[KEY] = None


@test("the brain retires a cistern whose plug can never be dug; another failure is asked again; the cap holds")
def _():
    bad = {"n": 1, "why": "root wall", "dead": True}
    p, _n = TF.crule(TF.cstate(stage="opening", gate="shut", lever_linked=True, plug_fail=bad))
    assert len(p) == 1 and p[0].action.get("retire") is True and "root wall" in p[0].action["why"], p
    p, _n = TF.crule(TF.cstate(stage="opening", gate="shut", lever_linked=True, plug_fail={"n": 4, "why": "stone wall"}))
    assert len(p) == 1 and "retire" not in p[0].action, p
    p, _n = TF.crule(TF.cstate(stage="opening", plug_fail=bad, retired_by_ai=3, retire_max=3))
    assert p == [], p


if __name__ == "__main__":
    finish()
