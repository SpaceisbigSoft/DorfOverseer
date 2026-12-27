"""(0.118, launch) The tenth game's first part whole, but for DF: `gauntlet --dangers thrower archers`, both scenes' own Lua on one clock
under the real record of ai-scenario-scenes (begin_scene, facts, end_run), its answers as JSON, the bench's own gauntlet to the verdict.

    python tests/test_118c_launch_whole.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, _make = harness.test, harness.make_test
harness.test, harness.make_test = (lambda name: (lambda f: f)), (lambda **k: (lambda name: (lambda f: f)))
import test_118_archers_dose as TA  # noqa: E402
import test_118o_thrower_chain as TT  # noqa: E402
harness.test, harness.make_test = _test, _make
from harness import finish, need_lua  # noqa: E402

import scenario_bench as SB  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402

lua_test = _make(before=need_lua)
YEAR = 403200

# the clock and DF's timeouts; ai-scenario-scenes on them
CLOCK = r"""
local src = ...
local K = {t = 0, due = {}}
local env = setmetatable({}, {__index = _G})
env.df = {global = setmetatable({}, {__index = function(_, k)
    return k == 'cur_year' and K.t // 403200 or k == 'cur_year_tick' and K.t % 403200 or nil end})}
env.dfhack = {isMapLoaded = function() return true end, timeout = function(n, _, f) K.due[#K.due + 1] = {at = K.t + n, f = f} end}
assert(load(src, 'ai-scenario-scenes', 't', env))()
K.S = env
function K.to(t, game)
    while true do
        local best
        for i, d in ipairs(K.due) do if d.at <= t and (not best or d.at < K.due[best].at) then best = i end end
        if not best then break end
        local d = table.remove(K.due, best)
        K.t = math.max(K.t, d.at)
        game(K.t)
        d.f()
    end
    K.t = t
end
return K
"""


def plain(v):
    """As it comes out of json.encode: an empty table is []."""
    if not hasattr(v, "items"):
        return v
    keys = list(v.keys())
    if all(isinstance(k, int) for k in keys):
        return [plain(v[k]) for k in sorted(keys)]
    return {str(k): plain(v[k]) for k in keys if not callable(v[k]) or hasattr(v[k], "items")}


class Slot(SF.LongFake):
    """The made-up slot, but both scenes are staged, looked at and ended by their own Lua."""

    def __init__(self, rule, used=400, points=600):
        super().__init__("pass")
        src = (ROOT / "lua" / "ai-scenario-scenes.lua").read_text(encoding="utf-8")
        self.W, (self.LA, self.A) = TT.world(rule), TA.world()
        self.KW, self.KA = self.W.L.execute(CLOCK, src), self.LA.execute(CLOCK, src)
        self.used, self.points, self.at0 = used, points, None
        self.W.S.GAME.begin = self.W.L.eval("function(K, W) return function(s, fn, T) W.run = K.S.begin_scene('thrower', s, 25, fn, T) return W.run end end")(self.KW, self.W)
        self.A.e.GAME.begin = self.LA.eval("function(K, X) return function(op, s, beat, fn, T) X.run = K.S.begin_scene(op, s, beat, fn, T) return X.run end end")(self.KA, self.A)
        self.W.man()
        self.ended = []

    def game(self, t):
        self.W.t = t
        if self.W.run and not self.W.run.scene.loaded_at:
            self.W.game()

    def range(self, t):
        self.A.t = t
        if self.at0 is not None:
            part = min(1.0, (t - self.at0) / (30 * 1200))
            self.A.soft = 900 - self.used * part
            for i in range(1, 6):
                self.A.who[i] = "RangedPractice" if i < 3 else None
                self.A.men[i].skills[1].ip = 100 + self.points * part

    def ask(self, op, **q):
        now = self.abs()
        self.KW.to(now, self.game)
        self.KA.to(now, self.range)
        self.W.t = self.A.t = now
        if op in ("thrower", "archers"):
            super().ask(op, **q)
            L, m, T = (self.W.L, self.W.S, self.W.T) if op == "thrower" else (self.LA, self.A.e, self.A.T)
            r = plain(m.stage(L.table_from(q.get("args") or {}), q.get("dry") is True, T))
            if not q.get("dry"):
                self.staged = []
                r.update(year=now // YEAR, tick=now % YEAR)
                self.at0 = now if op == "archers" else None
            return json.loads(json.dumps(r))
        r = super().ask(op, **q)
        if op == "watch":
            told = (self.KA if self.name == "archers" else self.KW).S.facts()
            r["scene"] = json.loads(json.dumps(plain(told))) if told else None
        elif op == "tidy" and not q.get("dry"):
            self.KW.S.end_run()
            self.KA.S.end_run()
            self.ended.append((self.W.entry.amount, self.A.train.amount))
        return r


def play(rule, **kw):
    slot = Slot(rule, **kw)
    res = SG.Gauntlet(SB, slot, ["thrower", "archers"], clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
    return slot, res, {r["name"]: r for r in res["parts"]}


@lua_test("both pass: placed though no unit is named, the cause said, the range's 30 days whole, every wish of the squads put back between the parts")
def _():
    slot, res, by = play("function(it, claimed) return not claimed end")
    assert res["outcome"] == "pass" and not res.get("trouble"), (res["reasons"], res.get("trouble"))
    t, a = by["thrower"], by["archers"]
    assert "the claim is the cause" in t["reasons"][0] and 5 <= t["days"] <= 6, t["reasons"]
    assert "a man used up" in a["reasons"][0] and a["days"] >= 30, a["reasons"]
    assert (500, 250) in slot.ended and slot.ended[-1] == (500, 250), slot.ended


@lua_test("both fail: four stretches told, few shot told; the gauntlet goes on after the first")
def _():
    _slot, res, by = play("function() return false end", used=60, points=90)
    assert res["outcome"] == "fail" and [r["outcome"] for r in by.values()] == ["fail", "fail"], res["reasons"]
    assert "never loaded" in by["thrower"]["reasons"][0] and "few shot" in by["archers"]["reasons"][0], by


@lua_test("archers: the bolts are made at the feet of one inside; none inside: asked again later, nothing made")
def _():
    lua, X = TA.world()
    X.T.outside = lua.eval("function(p) return p.out == true end")
    for i in range(1, 6):
        X.men[i].pos = lua.table_from({"out": i < 3})
    X.e.GAME.make = lua.eval("function(X) local m = X.e.GAME.make; return function(u, n) X.by = u.id; return m(u, n) end end")(X)
    assert X.e.stage(lua.table(), False, X.T).ok and X.by == 3, X.by
    lua, X = TA.world()
    X.T.group = lua.eval("function() return 2 end")
    r = X.e.stage(lua.table(), False, X.T)
    assert r.rejected and "inside" in r.error and X.made is None and X.train.amount == 250, dict(r)


if __name__ == "__main__":
    finish()
