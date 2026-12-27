"""(0.118) What the outside readers found in the mended 0.118, the people's part: each finding that held, as a test.

    python tests/test_118n_people_findings.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import planner_moods as PM  # noqa: E402
import planner_visitors as V  # noqa: E402
import test_109_moodguard as TG  # noqa: E402
import test_118c_weight_limit as TW  # noqa: E402
import test_118m_people_findings as T8  # noqa: E402
from planner import PLANNER_CONFIG as CFG  # noqa: E402
from test_118_moods_round2 import fort as mood_fort, helpers  # noqa: E402
from test_118_openfort_petition_code import Game  # noqa: E402


# two crafts of 6 and two cloths of 1 (or one craft too heavy for any), the carts bear 5 over what they get
PAIR = r"""
local env, craft_w = ...
local t, T = env.df.global.game.main_interface.trade, env.df.item_type
local function vec(l) local v = {}; for i, x in ipairs(l) do v[i - 1] = x end
    return setmetatable(v, {__len = function() return #l end}) end
local function good(ty, value, w, mat)
    return {t = T[ty], value = value, getType = function(s) return s.t end, getMaterial = function() return mat end,
            getStackSize = function() return 1 end, inside = {}, token = 'X', flags = {weight_computed = true},
            weight = {whole = w, fraction = 0}, getVolume = function() return w * 100 end, getSolidDensity = function() return 1000 end}
end
local function flags() return {selected = false, contained = false} end
t.good = {[0] = vec({good('CLOTH', 10, 1, 420), good('CLOTH', 10, 1, 420)}),
          [1] = vec({good('FIGURINE', 20, craft_w, 0), good('FIGURINE', 20, craft_w, 0)})}
t.goodflag = {[0] = vec({flags(), flags()}), [1] = vec({flags(), flags()})}
t.mer = {entity = 300, import_value = 18992, haggle_fail_count = 0, total_capacity = {whole = 7, fraction = 0}}
env.df.global.plotinfo.caravans = {t.mer}
"""


@test("Codex 1: a craft of 6 for a cloth of 1 fits a room of 5, though no craft does alone; one of 7 does not")
def _():
    for craft_w, ok in ((6, True), (7, False)):
        lua = TW.LuaRuntime(unpack_returned_tuples=True)
        env, *_ = lua.execute(TW.SCREEN, TW.SRC)
        lua.execute(PAIR, env, craft_w)
        cloth = lua.table_from([lua.table_from({"key": "CLOTH", "count": 2})])
        none = lua.table_from([])
        for wants, extra in ((cloth, none), (none, cloth)):            # what it needs, and what any fort can use
            r = env.deal(wants, 1.5, False, None, extra, 5)
            assert bool(r.ok) is ok, (craft_w, dict(r))
            assert not ok or (r.give_weight, r.buy_weight, r.given) == (6, 1, 1), dict(r)


@test("Gemini 2: the carts' room refused is not offered again for a hundredth of rounding: the other reading of it is next")
def _():
    lua = TW.LuaRuntime(unpack_returned_tuples=True)
    env, *_ = lua.execute(TW.SCREEN, TW.SRC)
    asked = lua.execute("""local env = ...
        local asked, mer = {}, {haggle_fail_count = 0}
        env.trade_screen = function() return {mer = mer, goodflag = {[0] = {}, [1] = {}}} end
        local carts = {capacity = 500.004, theirs = 100, weighed = true}
        env.deal = function(_, _, _, _, _, most)
            table.insert(asked, most)
            return {ok = true, give_weight = math.floor((most + 10.004) * 100 + 0.9999) / 100, buy_weight = 10, max_weight = most, carts = carts}
        end
        env.press = function() return asked[#asked] <= 400.01 and {traded = true} or {too_heavy = true, answer = 'Weight1'} end
        env.close_screen = function() return {closed = true} end
        local _, p = env.press_lighter({give_weight = 700, buy_weight = 10, carts = carts}, {too_heavy = true}, {}, 1.5)
        return table.concat(asked, ' ') .. ' ' .. tostring(p.traded)""", env)
    assert asked == "500.004 400.004 true", asked


@test("Gemini 1, Codex 2: two requests, one piece he walks to: behind the locked doors it is no new one; a second one is")
def _():
    w, lack = T8.locked([("ROUGH", 1, 1, 1, True), ("ROUGH", 1, 0, 0, False)])
    for free, shut in ((1, True), (1, True), (2, False)):
        lack(*[("ROUGH", 1, free, 0, False)] * 2)
        w.W.t = w.W.t + 100
        TG.look(w, 1)
        assert bool(TG.guard(w).shut) is shut, free


@test("Codex 5: a count that can't be read opens the doors, and the next one that can shuts them again")
def _():
    w, _ = T8.locked([("ROUGH", 3, 0, 0, False)])
    for unread in (True, False):
        w.W.unread = unread
        w.W.t = w.W.t + 100
        TG.look(w, 1)
        assert bool(TG.guard(w).shut) is not unread


@test("Codex 3: a piece in a job behind a shut gate is no hope: it is bought; one in a job near is on its way")
def _():
    TM = helpers("test_moods")

    def avail(*xs):
        TM.W.reset()
        for x in xs:
            TM.W.item(TM.ROUGH, "gem", x, TM.t({"in_job": True}))
        j = TM.job([{"t": TM.ROUGH, "kind": "gem", "q": 1}] * 2)
        r = TM.M.mood_report(j, TM.W.unit(5, j))
        return [{k: r[i].avail[k] for k in ("reach", "job", "job_far") if r[i].avail[k]} for i in (1, 2)]

    def bought(rows):
        s = mood_fort()
        s["moods"]["list"] = [{"unit_id": 7, "craft": True, "workshop": "Clothiers", "missing": [
            {"item": "CLOTH", "quantity": 1, "flags": ["silk"], "avail": a} for a in rows]}]
        return sum(x["count"] for x in PM.mood_trade_wants(s) if x["key"] == "CLOTH:SILK")
    assert [bought(avail(*xs)) for xs in ((), (200,), (2,), (200, 2), (2, 200), (2, 2))] == [2, 2, 1, 1, 1, 0]


@test("Codex 6, Gemini 3: a danger near does not keep the AI's own accept standing once its reading is switched off; "
      "nor does a number of the player's on another kind")
def _():
    for other in (None, 2):
        g = Game()
        g.run(12)
        orders = g.s["petitions"]["orders"]
        assert orders["performer"] == 2
        danger = V._petition_danger
        CFG["taverns_petitions_on"], V._petition_danger = False, lambda *a: True
        try:
            if other:
                k = next(k for k in V.PETITION_KINDS if orders.get(k) != 2)
                orders[k] = other
            g.step()
            assert g.s["petitions"]["orders"]["performer"] == 1, g.s["petitions"]["orders"]
            assert not other or g.s["petitions"]["orders"][k] == other
        finally:
            CFG["taverns_petitions_on"], V._petition_danger = True, danger


@test("Codex 9: a mood that names clear or crystal glass leaves the green put by; green, or any, has it")
def _():
    TK = helpers("test_118_moods_kinds")
    for mat, kept in ((3, False), (-1, False), (4, True), (5, True), (0, True)):
        lua, w, t = TK.world()
        K = w["ai-mood-keep"]
        glass = w.item(None, "GLASS_GREEN", t({}))
        assert K.keep(t({"silk": 0, "glass": 1})).kept == 1
        w.unit(t({"id": 1, "mood": 0, "reqs": [{"item_type": 2, "mat_type": mat, "flags2": {}}]}))
        K.ensure()
        assert glass.flags.forbid is kept, mat


@test("Codex 11: rock mugs on order and the last stone gone: the wooden goods are ordered all the same, once")
def _():
    F = helpers("test_1071_outside")

    def first(usable, *recipes):
        kw = {"stocks": {"drink": 100, "prepared_meals": 80, "wood": 60}, "stone_use": {"usable": usable},
              "orders": [{"id": i, "by_ai": True, "recipe": r, "amount_left": 9} for i, r in enumerate(recipes)]}
        return [p.action["recipe"] for p in F.first(110, **kw)[1]]
    assert first(0) == first(0, "stone_mugs") == ["wood_crafts"]
    assert first(0, "stone_mugs", "wood_crafts") == [] and first(60, "stone_mugs") == []


if __name__ == "__main__":
    finish()
