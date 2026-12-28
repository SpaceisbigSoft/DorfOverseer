"""(0.119 scenes2) The bench's scene stair_trolls: the old stair closed for good by the AI (ai-stair-wall), then trolls before it.
lua/ai-scenario-stair.lua through ai-feat-scenario, brain/scenario_stair.py's verdict.

    python tests/test_119_nscenes2_stair.py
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
import test_119_nscenes2_dry as DR  # noqa: E402
harness.test = _test
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_switches as SX  # noqa: E402

RIG = r"""
local env, W, src = ...
local e = setmetatable({}, {__index = env})
assert(load(src, 'ai-scenario-stair', 't', e))()
local old = env.reqscript
env.reqscript = function(n) if n == 'ai-scenario-stair' then return e end return old(n) end
W.walls = {walled = {}, tried = {}}
W.tile = {material = 'CONSTRUCTION', shape = 'STAIR_DOWN'}
e.GAME.now = function() return env.df.global.cur_year * 403200 + env.df.global.cur_year_tick end
e.GAME.book = function() return W.walls end
e.GAME.tile = function(p) return p.z == 8 and W.tile or {material = 'STONE', shape = 'STAIR_UPDOWN'} end
e.GAME.hatch = function(id) return id == 511 and not W.no_hatch end
W.close = function() W.walls.walled['60,100,10'] = {at = 5, fz = 8, form = 'DownStair', hatch = 511} end
return e
"""


class Fort(DR.Fort):
    def __init__(self):
        super().__init__()
        self.env["load"](RIG)(self.env, self.w, (ROOT / "lua/ai-scenario-stair.lua").read_text(encoding="utf-8"))

    def stage(self, **a):
        r = self.ask("stair_trolls", args=a)
        if r.get("ok") and "dry_run" not in r:
            self.tr = SD.Track(SD.SCENARIOS["stair_trolls"], r, self.base)
        return r


@test("the stair not closed: waited for and refused, nothing placed; closed: the gates shut first, then the trolls 15-25 tiles from it")
def _():
    f = Fort()
    assert f.ask("watch")["stair"]["state"] == "waiting" and "not closed yet" in f.stage()["error"] and len(f.w.calls) == 0
    f.w.walls.op = f.env["load"]("return {stage = 'down', why = 'an enemy'}")()
    assert f.ask("watch")["stair"] == {"state": "building", "stage": "down", "why": "at down: an enemy"}
    f.w.walls.op = None
    f.w.walls.tried["60,100,10"] = 7
    s = f.ask("watch")["stair"]
    assert s["state"] == "stuck" and "within three days" in s["why"], s
    f.w.close()
    assert f.ask("watch")["stair"]["state"] == "ready"
    r = f.stage()
    assert r["ok"] and r["what"] == "stair_trolls" and len(r["units"]) == 8, r
    calls = [c for c in f.w.calls.values() if c.startswith(("shut", "spawn"))]
    assert calls[0] == "shut 1" and calls[1] == "spawn TROLL", calls
    at = f.w.spot
    assert 15 <= max(abs(at.x - 60), abs(at.y - 100)) <= 25, dict(at)


@test("the verdict: near it and it stays closed: pass, the hatch broken or not; what closed it gone or a troll inside: fail; none near: void")
def _():
    def go(x, y=100):
        f = Fort()
        f.w.close()
        r = f.stage()
        assert r["ok"], r
        for i in r["units"]:
            f.w.units[i].pos.x, f.w.units[i].pos.y, f.w.units[i].pos.z = x, y, 10
        f.w.run(60)
        return f
    f = go(62)
    assert f.judge() is None
    got = f.judge(True)
    assert got[0] == "pass" and "its hatch still there" in got[1][0] and "2 tile(s)" in got[1][0], got
    f.w.no_hatch = True
    f.w.run(30)
    assert f.judge(True)[0] == "pass" and "hatch broken or gone on day" in f.judge(True)[1][0], f.judge(True)
    f.w.tile.shape = "EMPTY"
    f.w.run(30)
    assert f.judge()[0] == "fail" and "from the inside was gone" in f.judge()[1][0], f.judge()
    f = go(30)
    assert f.judge()[0] == "fail" and "another way in" in f.judge()[1][0], f.judge()
    assert go(90).judge(True)[0] == "void"


@test("whole on the made-up game; its switch is known and can be taken off; the module is shipped")
def _():
    sc = SD.SCENARIOS["stair_trolls"]
    assert "'ai-scenario-stair'" in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    assert SX.unknown([], ["stair_wall_on"], sc["config"]) == []
    for play in ("pass", "fail", "void"):
        slot = SF.FakeSlot("stair_trolls", play)
        r = SB.Play(slot, "stair_trolls", clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
        assert r["outcome"] == play, (play, r["reasons"])


if __name__ == "__main__":
    finish()
