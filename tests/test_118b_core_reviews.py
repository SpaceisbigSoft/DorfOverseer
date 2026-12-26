"""(0.118, second round, core) What the joined whole and Gemini's reading of it showed.

    python3 tests/test_118b_core_reviews.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402
import harness  # noqa: E402
import test_110_gauntlet_lua as GL  # noqa: E402


def borrow(name):
    """Its helpers; some of those files empty the list of results as they load: ours is kept."""
    had = list(harness.RESULTS)
    out = GL.borrow(name)
    harness.RESULTS[:] = had
    return out


@test("(lua) glass_mine: DFHack gives nil, not an empty list, for one without an office: he gets the pick all the same")
def _():
    need_lua()
    H = borrow("test_118_moods_kinds")
    lua, w, t = H["world"]()
    G = w["ai-glass-draft"]
    G.dfhack.units.getNoblePositions = lua.eval("function(u) return u.noble and {1} or nil end")
    glass = [{"id": 1, "rating": 4}]
    w.unit(t({"id": 1, "noble": True, "skills": glass}))
    w.unit(t({"id": 2, "skills": glass}))
    r = G.to_mine(t({}))
    assert r.ok and r.unit_id == 2 and list(w.gave.values()) == [2]


@test("(lua) wild folk: another map, and what was known of the last one's fights is gone")
def _():
    need_lua()
    g = borrow("test_118_care_folk")["Game"]()
    K, env = g.W.K, g.W.env
    env.dfhack.onStateChange = env.dfhack.onStateChange or g.L.table()
    src = (ROOT / "lua" / "ai-wild-folk.lua").read_text(encoding="utf-8")
    K = g.L.eval("function(src, env) local e = setmetatable({reqscript = function() return {} end}, {__index = env}); assert(load(src, 'k', 't', e))(); return e end")(src, env)
    K.BOOK[9], K.READ = 500, g.L.table_from({"tick": 1000, "hit": 1})
    env.dfhack.onStateChange["ai-wild-folk"](env.SC_MAP_UNLOADED)
    assert not dict(K.BOOK) and K.READ is None


@test("the ledger: an animal trained to hunt within the days counts, though its order is tidied away")
def _():
    from effects.ledger_118 import _trained

    def rep(training, war, hunters):
        return {"herd": {"in_training": training, "war": war, "hunters": hunters}}
    assert _trained(rep(0, 0, 0), rep(0, 0, 1), {}, {}) is True and _trained(rep(1, 0, 0), rep(1, 0, 0), {}, {}) is False
    assert _trained({"herd": {"in_training": 0, "war": 0}}, {"herd": {"in_training": 1, "war": 0}}, {}, {}) is True


@test("(lua) the camera: one at work who was shown long ago before one never shown who only goes about the day")
def _():
    need_lua()
    H = borrow("test_110_story_camera")
    lua, env, W, T = H["fresh"]()
    H["people"](lua, W, 2)
    H["job"](lua, W, 101, 3)
    lua.globals().T = T
    C = lua.table_from({"taste": lua.table()})
    help_ = lua.table_from({"pos_of": lambda u: u.pos, "short_name": lambda u: u.name, "district_of": lambda z: None})
    first = T.anyone(C, help_)
    assert first.unit == 101, first.unit
    C.taste.person = lua.table_from({101: 1_790_000_000})
    env.os = lua.eval("setmetatable({time = function() return 1800000000 end}, {__index = os})")
    assert T.anyone(C, help_).unit == 101


@test("(lua) a grate that opens between two looks with the flier through it before the next: its four days held, a pass")
def _():
    need_lua()
    H = borrow("test_118_scenes2_hatch")
    B, w, p, st = H["staged"]("grate")
    s = H["play"](w, p, 7 * 1200, comes=lambda s: st["asked"] and w.t - st["asked"] >= 25)
    assert s.passed_at and s.control_at == s.opened_at < s.passed_at, dict(s)
    got = B["judged"](w, "hatch_grate", False, 4.2)
    assert got[0] == "pass", (got, dict(s))


@test("(lua) cavern_lost: the last reading waits its 400 ticks after he is set back; seal_round: the door's own layer is looked at, not another sealed one")
def _():
    need_lua()
    H = borrow("test_118_scenes2_waited")
    c = H["cavern"]()
    assert c.X.stage("lost_below").ok
    s = c.X.run.scene
    while not s.after and c.clock["t"] < 5000 + 4 * 1200:
        c.play(25 / 1200)
    assert s.after and c.clock["t"] - s.back_at >= 400, (c.clock["t"], s.back_at)
    for other in ("Cavern1", "Cavern2", "a", "zz"):
        w, X = H["hall"]()
        w.G.td.sealed[other] = w.lua.eval("{ids = {1267}}")
        assert X.stage("seal_door").ok
        w.G.td.sealed[X.run.scene.layer] = None
        X.look()
        assert X.run.scene.ended_at, (other, X.run.scene.layer)


@test("(lua) why a bridge moved: the pull between two looks that began the scene's own is written down, one of before is not")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    how = lua.execute("""local src = ...
        LAST = nil
        local e = setmetatable({reqscript = function() return {LAST = LAST} end, dfhack = {units = {}}, df = {}}, {__index = _G})
        assert(load(src, 'how', 't', e))() return e""", (ROOT / "lua" / "ai-scenario-how.lua").read_text(encoding="utf-8"))
    for tick, n in ((990, 1), (900, 0)):
        lua.globals().LAST = lua.table_from({"id": "refuge:1", "tick": tick, "up": True, "why": "the alarm"})
        s = lua.table_from({"sent_at": 1000})
        how.pulls(s, "refuge", 1000)
        assert len(s.pulls or []) == n, tick
    src = (ROOT / "lua" / "ai-scenario-scenes.lua").read_text(encoding="utf-8")
    assert src.index("if sent and not s.sent_at then s.sent_at = t end") < src.index("').pulls(s, kind, t)")


if __name__ == "__main__":
    finish()
