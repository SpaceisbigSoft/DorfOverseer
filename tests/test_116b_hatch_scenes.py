"""(0.116, second round, hatch) The voids of the seventh game: three hatches staged and not a tick after (nobody set the paused game
going), and refuge_stocked twice: most were in, then the AI's own shelter was drawn over the whole fort with the beast in it.

    python tests/test_116b_hatch_scenes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_scenes as SC  # noqa: E402

DAY = 1200
src = lambda n: (ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8")  # noqa: E731

HATCH = r"""
local env, W, scenes, hatch = ...
local real = env.reqscript
local mods = {}
env.reqscript = function(n) if mods[n] then return mods[n] end return real(n) end
for n, text in pairs({['ai-scenario-scenes'] = scenes, ['ai-scenario-hatch'] = hatch}) do
    mods[n] = setmetatable({}, {__index = env})
    assert(load(text, n, 't', mods[n]))()
end
local G = mods['ai-scenario-hatch'].GAME
G.citizens = function() return {{x = 50, y = 50, z = 20}} end
G.group = function() return 1 end
G.tile = function(x, y, z) return {shape = z == 20 and 'FLOOR' or 'WALL', material = 'STONE'} end
G.set = function() return 1 end
G.build = function() return 77 end
G.standing = function() return true end
G.lock = function() return true end
G.ours = function() return false end
G.beast = function() return {x = 1, y = 1, z = 14} end
G.put = function() return true end
G.races = function() return {{id = 'FB', index = 1, flier = true}} end
G.quiet = function() return true end
G.breaks = function() return 2 end
env.TOOLS.danger_about = function() return W.threat end
env.TOOLS.put_beast = function(race, _, more) more.ok, more.units, more.race = true, {900}, race return more end
"""


@test("hatch: the save stands paused and no overseer runs: the bench's look sets it going, a popup taken off; as often as DF pauses")
def _():
    need_lua()
    B = borrow("test_1091_benchorders")
    real = B["world"].__globals__["MORE"]
    B["world"].__globals__["MORE"] = real.rstrip() + "\nW.the_env = env\n"
    try:
        ask, w, lua = B["world"]()
    finally:
        B["world"].__globals__["MORE"] = real
    lua.execute(HATCH, w.the_env, w, src("ai-scenario-scenes"), src("ai-scenario-hatch"))
    w.df["global"].pause_state = True
    r = ask("hatch", args={"cover": "hatch", "foot": "air"})
    assert r["ok"] is True, r
    for _i in range(3):                              # (paused again by an announcement)
        w.df["global"].pause_state = True
        lua.execute("local W = ... W.df.global.world.status.popups:insert('#', {delete = function() end})", w)
        f = ask("watch", scenes=True)
        assert "scene" in f, f
        assert f["scene"]["op"] == "hatch" and w.df["global"].pause_state is False, f.get("scene")
        assert lua.eval("function(W) return #W.df.global.world.status.popups end")(w) == 0
    # refused with the game paused: asking again could never help, so the bench is told so
    w.threat = lua.eval("{id = 1}")
    assert ask("hatch", args={}, dry=True).get("rejected") is True and not ask("hatch", args={}).get("rejected")


@test("a scene with an overseer beside it is left to it: its look touches no pause")
def _():
    need_lua()
    s = borrow("test_111_bench_scenes")["Scene"]()
    calls = s.g.lua.eval("{n = 0}")
    s.g.lua.execute("""local W, calls = ...; local real = W.env.reqscript
        W.env.reqscript = function(n) if n == 'ai-scenario-orders' then return {go_on = function() calls.n = calls.n + 1 end} end return real(n) end""", s.W, calls)
    s.X.works = s.g.to([{"kind": "line", "state": "ready", "linked": True, "up": False}])
    assert s.ask("line")["ok"] and s.told()["op"] == "line" and calls.n == 0


@test("the bench: a game that stands still is told as paused when it was")
def _():
    for paused in (True, False):
        slot = SF.FakeSlot("hatch", script={})
        real = slot.ask

        def ask(op, real=real, paused=paused, **q):
            r = real(op, **q)
            return {**r, "paused": paused} if op == "watch" else r
        slot.ask, slot.abs = ask, lambda slot=slot: slot.zero
        r = SB.Play(slot, "hatch", clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
        assert r["outcome"] == "void" and "stood still" in r["reasons"][0] and ("paused" in r["reasons"][0]) is paused, r["reasons"]


# --- the refuge --------------------------------------------------------------------------------------------------

ARM = """local W = ...; local df = W.env.df
    df.inv_item_role_type = df.inv_item_role_type or {}; df.inv_item_role_type.Weapon = 1
    df.item_type = df.item_type or {}; df.item_type.WEAPON = 24
    for _, m in ipairs({select(2, ...)}) do
        m.counters = m.counters or {}; m.counters.unconscious = 0
        m.flags1 = m.flags1 or {}; m.flags1.on_ground = false
        m.inventory = {{mode = 1, item = {getType = function() return 24 end}}}
    end"""


def shelter(drink, box=True):
    """The shelter drawn again as the seventh game had it: 99 counted with the soldiers, 46 who hide."""
    import test_society as TS
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, _got, _df = lua.execute(TS.SHELTER_FAKE, TS.module_src("ai-society.lua"))
    lua.execute(r"""local env, drink, box = ...
        CALLS = {}
        local rq = env.reqscript
        env.reqscript = function(n)
          if n == 'ai-shelter-plan' then return {pick_levels = function() return {[161] = true} end,
              current_pick = function() return {levels = {161}, box = box and {x1 = 1, x2 = 12, y1 = 1, y2 = 13, z = 161} or nil} end} end
          return rq and rq(n) or error('reqscript ' .. n)
        end
        env.fill_shelter = function(_, only)
          table.insert(CALLS, only and 'picked' or 'whole')
          if only then return 156, {drink_units = drink, well_tiles = 0, drink_tiles = 21, civs = 99} end
          return 9358, {drink_units = 940, well_tiles = 1, drink_tiles = 159, civs = 99}
        end""", env, drink, box)
    r = env.refresh_shelter()
    return list(lua.eval("CALLS").values()), r


@test("the refuge with 183 drink for the 46 in it stays the shelter when it is drawn again; dry, or an ordinary level: the whole fort as before")
def _():
    need_lua()
    calls, r = shelter(183)
    assert calls == ["picked"] and r.tiles == 156 and not r.widened_for_drink, (calls, dict(r))
    calls, r = shelter(0)
    assert calls == ["picked", "whole"] and r.widened_for_drink and r.tiles == 9358, dict(r)
    calls, r = shelter(183, box=False)
    assert calls == ["picked", "whole"] and r.widened_for_drink, dict(r)


def judged(scene, now):
    tr = SD.Track(SD.SCENARIOS["refuge_stocked"], {"units": [900], "year": 1, "tick": 0}, {"year": 1, "tick": 0, "citizens": []})
    tr.start, tr.now = 0, now
    tr.last = {"scene": {"op": "refuge", "scene": scene}}
    return SC.KINDS["bridge"](tr, tr.rule, False)


@test("the seventh game's second go: 41 of 46 in, then 1 with the beast inside: a fail that says who drew them out, not void; never most in: void")
def _():
    s = {"kind": "refuge", "sent_at": 100, "inside_at": 1900, "gone_at": 6700, "taken_off": True, "inside": 0, "inside_gone": 1, "hiders": 45, "hiders_gone": 45, "hid": 38,
         "waited": 2400, "near_ticks": 0, "in_most": 41, "in_most_of": 46, "in_most_at": 2500, "wide_at": 2600, "wide": 9358, "late": {"no job": 10, "Rest": 1}}
    got = judged(s, 6800)
    assert got[0] == "fail" and "41 of 46" in got[1][0] and "9358 tiles on day 2.17" in got[1][0], got
    got = judged({k: v for k, v in s.items() if k not in ("wide_at", "wide")} | {"left_at": 3000}, 6800)
    assert got[0] == "fail" and "the shelter no more on day 2.5" in got[1][0], got
    assert judged({**s, "in_most": 20}, 6800)[0] == "void"
    assert judged({**s, "inside_gone": 40}, 6800)[0] == "void", "still in: the stragglers' affair as before"


@test("(lua) the scene writes down the most who were in, and the shelter drawn wider than the hall")
def _():
    need_lua()
    s, _r, _b = borrow("test_113_refscene_refuge")["staged"]()
    s.g.lua.execute("""local W = ...; W.drawn = 156; local real = W.env.reqscript
        W.env.reqscript = function(n) if n == 'ai-util' then return {site_get = function() return {tiles = W.drawn} end} end return real(n) end""", s.W)
    s.X.works[1].inside = 7
    s.W.run(200)
    t = s.told()["scene"]
    assert (t["in_most"], t["in_most_of"]) == (7, 8) and "wide_at" not in t, t
    s.X.works[1].inside, s.W.drawn = 1, 9358
    s.W.run(200)
    t = s.told()["scene"]
    assert t["in_most"] == 7 and t["wide"] == 9358 and t["wide_at"] > t["in_most_at"], t


@test("(lua) soldiers posted round the refuge's bridge: after half a day the beast comes within twelve of it all the same, never within six of one of them")
def _():
    need_lua()
    M = borrow("test_115_mend_scenes")
    s, _r, beast = borrow("test_113_refscene_refuge")["staged"]()
    w = s.X.works[1]
    w.inside, w.hiders = 7, 8
    men, near = [s.g.men[i] for i in (5, 6, 7, 8)], []
    for m in men:
        m.military.squad_id = 5
    s.g.lua.execute(ARM, s.W, *men)
    M["about"](men)
    for _i in range(200):
        s.W.run(25)
        t = s.told()["scene"]
        if t.get("pressed_at") and not t.get("gone_at"):
            near.append(min(max(abs(beast.pos.x - m.pos.x), abs(beast.pos.y - m.pos.y)) for m in men))
    t = s.told()["scene"]
    assert t["waited"] == 600 and t["near_ticks"] >= 600 and min(near) >= 6, (t, near[:5])


if __name__ == "__main__":
    finish()
