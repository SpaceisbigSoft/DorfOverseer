"""(0.119 cross-check bench) dry_gate's verdict where the bench's clock and the AI's differ, and a beast that got in before anybody was sent.

    python tests/test_119_xbench_dry.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
import test_119_nscenes2_dry as N  # noqa: E402
harness.test = _test


@test("thousands of forbidden things go last: the AI's half day runs from the last it counts, and a squad sent then is in time")
def _():
    f = N.Fort()
    f.env["load"]("local w = ...; for i = 701, 6700 do w.items[i] = {drink = false, lost = true} end "
                  "for i = 101, 700 do w.items[i].lost = nil end")(f.w)
    f.D.GAME.stores = f.env["load"]("local w = ...; return function() local o = {} for _, i in ipairs(w.items) do "
                                    "o[#o + 1] = {it = i, drink = i.drink, lost = i.lost} end return o end")(f.w)
    assert f.stage()["ok"] and f.scene["food"] == 600, f.scene
    f.w.run(1275 + 675)
    s = f.scene
    assert s["dry_at"] - s["none_at"] > 300, s
    f.env.df["global"].plotinfo.alerts.civ_alert_idx = 1
    f.order(1, 2)
    f.w.run(25)
    s = f.scene
    assert s["sent_at"] - s["none_at"] >= 600 > s["sent_at"] - s["dry_at"], s
    assert f.judge() is None, f.judge()
    f.w.bld.gate_flags.raised = False
    f.out()
    for _day in range(3):
        f.w.run(N.DAY)
        assert f.judge() is None
    f.w.run(50)
    assert f.judge()[0] == "pass", f.judge()


@test("only forbidden food at home is no food: refused, nothing touched")
def _():
    f = N.Fort()
    f.D.GAME.stores = f.env["load"]("return function() return {{drink = true}, {lost = true}} end")()
    assert "no food or no drink already" in f.stage()["error"] and len(f.w.calls) == 0


@test("the beast on the fort's own floor, then an order at it, fed or dry, in the same look too: void, neither pass nor fail")
def _():
    for wait, same in ((50, False), (1400, False), (50, True), (1400, True)):
        f = N.Fort()
        r = f.stage()
        f.w.run(wait)
        f.w.units[r["units"][0]].pos.x = 30
        if not same:
            f.w.run(50)
        f.order(1)
        f.w.run(800)
        got = f.judge()
        assert got and got[0] == "void" and "by itself" in got[1][0], (wait, same, got)
    # sent first, and it comes in by the opened gate: judged as before
    f = N.Fort()
    r = f.stage()
    f.w.run(500)
    f.order(1)
    f.w.run(50)
    f.w.units[r["units"][0]].pos.x = 30
    f.w.run(50)
    assert f.judge()[0] == "fail", f.judge()


if __name__ == "__main__":
    finish()
