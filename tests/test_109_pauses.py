"""(0.109 pauses) The calls that stood the game still, spread over its frames or not done twice, with the same answers:
the cistern's search (survey_water, cistern_step) and the water survey's scan on lua/ai-slices.lua hunt; a search's
share of a frame by the frame's own time; the shelter plan's walks kept while nothing they read has changed.
pip install lupa.

    python tests/test_109_pauses.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import test_r2_h1 as RH  # noqa: E402
import test_r5_p4 as SP  # noqa: E402

# those files' own results are not this one's
import harness  # noqa: E402
harness.RESULTS.clear()


def const(file, name):
    """A string constant of another test file, unrun."""
    tree = ast.parse((ROOT / "tests" / file).read_text(encoding="utf-8"))
    return next(ast.literal_eval(n.value) for n in ast.walk(tree)
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == name)


class TS:
    SLICES = (ROOT / "lua" / "ai-slices.lua").read_text(encoding="utf-8")
    LOAD = const("test_109_slices.py", "LOAD")
    COUNT = const("test_109_slices.py", "COUNT")

POOL = """local W = ...
W.reset(); W.citizens = {}
for i = 1, 20 do table.insert(W.citizens, {x = 50 + i % 10, y = 60, z = 80}) end
for x = 30, 90 do for y = 45, 75 do
  if not (x == 60 and y == 60) then W.set(x, y, 79, {shape = 'WALL', material = 'STONE'}) end
end end
for x = 74, 78 do for y = 55, 65 do W.set(x, y, 79, {shape = 'EMPTY', liquid = true, depth = 7}) end end
FAKEW, WORKS = nil, nil"""


# a small fort (three rows of floor): a search without a deadline looks at every site
SMALL = """local W = ...
for x = 30, 90 do for y = 45, 75 do
  if not (x >= 50 and x <= 62 and y >= 59 and y <= 61) then W.set(x, y, 80, {shape = 'WALL', material = 'STONE'}) end
end end"""


def fort(kind):
    lua, B = RH.BL, RH.B
    RH.river_fort()
    if kind == "pool":
        lua.execute(POOL, RH.BW)
    lua.execute(SMALL, RH.BW)
    return lua, B


def with_slices(lua, step=0.004):
    """ai-slices in reach of the builder, on a clock of its own: `step` seconds a look."""
    S = lua.execute(TS.LOAD, TS.SLICES, step)
    S.HUNT_MOST_S = 10 ** 9
    lua.execute("""local S = ...; local old = reqscript
        _G.reqscript = function(n) if n == 'ai-slices' then return S end return old(n) end""", S)
    return S


def whole_plan(B, tunnel=None):
    r = B.plan_cistern(1, 1, RH.BL.table_from({"tunnel": tunnel, "seconds": 1e9}))
    return RH.plain(RH.plan_of(r)[0]), RH.plan_of(r)[1]


@test("cistern: the search spread over the frames gives the plan of the search in one go (a pool; a river down the shaft; "
      "none in reach, the same words); cistern_plan_valid takes each plan")
def _():
    for kind, tunnel in (("pool", None), ("river", None), ("pool", 3)):
        lua, B = fort(kind)
        want, why = whole_plan(B, tunnel)
        assert (want is None) == (tunnel == 3), (kind, why)
        assert want is None or B.cistern_plan_valid(B.plan_cistern(1, 1, None)) is True
        S = with_slices(lua)
        n = 0
        while True:
            r = B.cistern_hunt("t", 1, 1, tunnel)
            n += 1
            if r[0] != "looking":
                break
        assert r[0] == "done" and n > 5, (kind, r[0], n)
        got = RH.plain(r[1]) if r[1] is not None else None
        assert got == want and (want is not None or r[2] == why), (kind, got, want, r[2:], why)
        # and between the calls alone
        assert B.cistern_hunt("t", 1, 1, tunnel)[0] == "looking"
        while S.frame():
            pass
        r = B.cistern_hunt("t", 1, 1, tunnel)
        assert r[0] == "done" and (RH.plain(r[1]) if r[1] is not None else None) == want, kind


@test("cistern: rock dug away where the plan stands, while it is looked for: not taken, looked for again")
def _():
    lua, B = fort("pool")
    want, _why = whole_plan(B)
    S = with_slices(lua)
    assert B.cistern_hunt("t", 1, 1, None)[0] == "looking"
    while S.frame():
        pass
    c = want["cistern"]
    RH.BW.set(c["x1"], c["y1"], c["z"], lua.table_from({"shape": "FLOOR"}))
    seen = []
    for _ in range(5000):
        r = B.cistern_hunt("t", 1, 1, None)
        seen.append(r[0])
        if r[0] != "looking":
            break
    assert seen[0] == "looking" and r[0] == "done", seen[-3:]
    assert r[1] is None or RH.plain(r[1])["cistern"] != c


@test("cistern_step: its own search too: 'searching' while it goes on, then the plan it found in one go; "
      "CISTERN_HUNT_ON false: as before")
def _():
    lua, B = fort("pool")
    lua.execute("local W = ...; W.saved = W.saved or {}", RH.BW)
    B.CISTERN_SEARCH = None
    B.CISTERN_HUNT_ON = False
    with_slices(lua)
    want = B.cistern_step(True)
    assert want.ok and want.plan, want.error
    B.CISTERN_HUNT_ON = True
    n = 0
    while True:
        r = B.cistern_step(True)
        n += 1
        if not r.searching:
            break
        assert r.waiting and r.rejected and "being searched" in r.error, r.error
    assert r.ok and n > 5 and RH.plain(r.plan) == RH.plain(want.plan), (n, r.error)


@test("survey_water: a level's search goes on between the calls and its answer stands; changed or late: the level is cut "
      "short and the next one asked; no hunts: test_106_built's way")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-bridge-actions-trade.lua").read_text(encoding="utf-8")
    survey = const("test_106_built.py", "SURVEY")
    hunt = """local env, fn = ...
      local B = env.reqscript('ai-builder'); local n = 0
      B.cistern_hunt = function(name, i, last, tun) n = n + 1; return fn(n, i) end"""

    def go(fn):
        env = lua.execute(survey, src, lua.eval("function() error('not asked') end"))
        lua.execute(hunt, env, lua.eval(fn))
        out = []
        for _ in range(40):
            r = env.act_survey_water(lua.table_from({"cistern": True}))
            out.append(r)
            if r.done:
                return env.SAVED.cistern, out
        raise AssertionError("never done")
    c, out = go("function(n, i) if n < 4 then return 'looking', 1 end if i == 1 then return 'done', {score = 3} end "
                "return 'done', nil, 'no tunnel' end")
    assert c.score == 3 and [r.looking for r in out[:4]] == [True] * 3 + [None] and all(r.ok for r in out)
    for st in ("late", "changed"):
        c, out = go(f"function(n, i) if i == 1 then return '{st}' end return 'done', nil, 'no tunnel' end")
        assert c.none and "cut short" in c.why and len(out) == 2, (c.why, len(out))


@test("water scan: spread over the frames it finds what the whole scan finds, in fewer calls")
def _():
    env = RH.world()
    RH.df_river(env)
    want = RH.plain(env.scan_step(7, 1e9))
    lua = RH.LUA
    env = RH.world()
    RH.df_river(env)
    S = lua.execute(TS.LOAD, TS.SLICES, 0.02)
    S.HUNT_MOST_S = 10 ** 9
    lua.execute("""local env, S = ...; local old = env.reqscript
        env.reqscript = function(n) if n == 'ai-slices' then return S end return old(n) end""", env, S)
    n = 0
    while True:
        r = env.scan_step(7, 0.001)
        n += 1
        if r.done:
            break
        assert r.ok and r.left >= 1 and env.scanning()
        for _ in range(20):
            S.frame()
    assert n >= 2 and RH.plain(r) == want and not env.scanning(), n


@test("a search's share of a frame: 100 FPS keeps over 75 of 100 frames (12 ms a frame left 45); slow frames, a pause "
      "and an old search take the whole 12 ms; HUNT_MOST_S is still reached before a search is too old")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    S = lua.execute(TS.LOAD, TS.SLICES, 0.004)
    ms = lambda frames, gap, paused=False: S.frame_ms(lua.table_from({"frames": frames}), gap, paused)
    assert ms(0, 10) == 2.5 and ms(0, 4) == 2 and ms(0, None) == 2 and ms(0, 80) == 12 and ms(0, 700) == 12
    assert ms(0, 10, True) == 12 and ms(S.HUNT_GENTLE_FRAMES + 1, 10) == 12
    assert 10 / (10 + ms(0, 10)) > 0.75
    days = S.HUNT_DAYS * 1200
    most = LuaRuntime().execute(TS.SLICES + "\nreturn HUNT_MOST_S")
    work = (S.HUNT_GENTLE_FRAMES * 2.5 + (days - S.HUNT_GENTLE_FRAMES) * 12) / 1000
    assert work >= most, (work, most)
    S.HUNT_GENTLE_ON = False
    assert ms(0, 10) == 12
    S.HUNT_GENTLE_ON = True
    # in the beat itself: the game's 10 ms a frame, a look at the clock 0.1 ms
    lua.execute("""local S = ...; S.C.looks = 0
        S.os.clock = function() S.C.t = S.C.t + 0.0001 return S.C.t end""", S)
    go = lua.execute(TS.COUNT, S, 10 ** 6)
    assert go(1)[0] == "looking"
    S.frame()
    spent = []
    for _ in range(50):
        S.C.t += 0.010
        t = S.C.t
        S.frame()
        spent.append((S.C.t - t) * 1000)
    assert 2 <= sum(spent) / len(spent) <= 3.5, spent[:5]


def shelter():
    lua, env, w = SP.shelter_fort()
    return lua, env, w, SP.people(lua, w)


def later(lua, env, ticks):
    lua.execute("local env, n = ...; env.df.global.cur_year_tick = env.df.global.cur_year_tick + n", env, ticks)


def answer(r):
    r = SP.py(r)
    r.pop("walked_tick", None)
    return r


@test("shelter plan: nothing its walks read has changed: not a tile walked again, and the plan a fresh one gives "
      "(citizens moved; the fort's tiles read again after a day)")
def _():
    lua, env, w, _b = shelter()
    env.report(None, "daily")
    for ticks in (700, 1300):
        c = w.cits[1]
        c.pos.x = c.pos.x + 2
        SP.civ(lua, w, 7, 7, 98)
        later(lua, env, ticks)
        env.SHELTER_PLAN_KEEP_TICKS = 0
        walked, used = env.TILES_WALKED, env.KEPT_USED
        got = answer(env.report(None, "daily"))
        assert env.TILES_WALKED == walked and env.KEPT_USED > used, (ticks, env.TILES_WALKED - walked)
        assert got.get("candidates") and not got.get("stale")
        env.SHELTER_KEEP_ON = False
        later(lua, env, 700)
        fresh = answer(env.report(None, "daily"))
        assert env.TILES_WALKED > walked and got == fresh, (got, fresh)
        env.SHELTER_KEEP_ON = True
        later(lua, env, 1300)
        env.report(None, "daily")


@test("shelter plan: a wall dug through, the beast inside: walked again; the beast a step on: always the plan a fresh one gives")
def _():
    for change in ("dig", "move", "inside"):
        lua, env, w, b = shelter()
        env.SHELTER_PLAN_KEEP_TICKS = 0
        env.report(None, "daily")
        if change == "dig":
            lua.execute("""local env, W = ...
                local rows = {'', ' .............X'}
                for i = 1, 14 do table.insert(rows, ' ..............') end
                W.block(98, rows)""", env, w)
        else:
            b.pos.x, b.pos.y = (0, 2) if change == "move" else (6, 6)
            b.pos.z = 100 if change == "move" else 98
        later(lua, env, 1300)
        walked = env.TILES_WALKED
        got = answer(env.report(None, "daily"))
        # (a step outside over the same open ground changes no tile the walks read)
        assert env.TILES_WALKED > walked or change == "move", change
        env.SHELTER_KEEP_ON = False
        later(lua, env, 1300)
        assert got == answer(env.report(None, "daily")), change


if __name__ == "__main__":
    finish()
