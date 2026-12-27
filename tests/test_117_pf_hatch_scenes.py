"""(0.117, before the eighth game) The hatches: a grate the beast tried by itself is judged by that, whatever the scene did after;
and a part does not end void because the last part's game, just closing, could not be read for a moment.

    python tests/test_117_pf_hatch_scenes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import dfhack  # noqa: E402
import scenario_bench as SB  # noqa: E402


@test("(lua) a grate the beast stood under for 800 ticks by itself, then set there by the scene, or never but by the scene: void both; its target by DF's word: a pass")
def _():
    need_lua()
    H = borrow("test_113_hatch_lids")
    for alone in (800, 0):
        w, r = H["scene"]("grate")
        p = r.cover_at
        w.game.put = lambda *_a: True
        w.where(p.x, p.y, 19 if alone else 14)
        w.look(800)
        w.where(p.x, p.y, 14)
        assert w.look(400).put == 1                  # (1200: left to itself so long; now the scene sets it there)
        for _i in range(20):
            w.where(p.x, p.y, 14)
            w.look(50)
            w.where(p.x, p.y, 19)
            w.look(50)
        w.look(5200)
        s = w.run.scene
        assert s.put and s.under >= 600 and s.aimed_at is None and s.by_itself == alone, dict(s)
        got = H["judged"](w, "hatch_grate", True, 7)
        assert got[0] == "void", (alone, got)            # (0.118: the eighth game's stood four days under one it did not want through)
        s.aimed_at = 3000
        assert H["judged"](w, "hatch_grate", True, 7)[0] == "pass"


@test("the slot's game can't be read while another closes: looked at again; never readable: void as before; running: void at once")
def _():
    real = SB.time.sleep, dfhack.configured_port, dfhack.port_listening
    slept = []
    SB.time.sleep, dfhack.configured_port, dfhack.port_listening = slept.append, lambda *a: 5090, lambda p: False
    try:
        for answers, says, naps in (([None, []], None, 1), ([None] * 6, "can't be told", 5), ([[12]], "already running", 0), ([[]], None, 0)):
            slot, left = SB.Slot(ROOT, ROOT, "x", "hatch"), list(answers)
            slot.pids = lambda left=left: left.pop(0)
            slept.clear()
            try:
                slot.idle()
                why = None
            except SB.Void as e:
                why = str(e)
            assert (says is None and why is None or says and why and says in why) and len(slept) == naps and not left, (answers, why, slept)
    finally:
        SB.time.sleep, dfhack.configured_port, dfhack.port_listening = real


if __name__ == "__main__":
    finish()
