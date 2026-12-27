"""(0.109 w2) Long searches spread over several calls (lua/ai-slices.lua hunt): the mist work's place and last trial, the
magma hall, the wagon road, the ambush's and bait room's place, the renewal's look round. Each search gives the
answer it gives in one go, no call works longer than its slice, and it ends: an older save, changed ground and a
search without end included. pip install lupa.

    python tests/test_109_slices.py
"""

from __future__ import annotations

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

SLICES = (ROOT / "lua" / "ai-slices.lua").read_text(encoding="utf-8")
# a clock of its own: `step` seconds a look, so that a slice is so many looks on any computer
LOAD = r"""
local src, step = ...
local C = {t = 0, frames = {}}
local os_ = setmetatable({clock = function() C.t = C.t + step return C.t end}, {__index = os})
local S = setmetatable({os = os_, dfhack = {timeout = function(n, unit, f) assert(unit == 'frames') table.insert(C.frames, f) return #C.frames end}},
                       {__index = _G})
assert(load(src, 'ai-slices', 't', S))()
S.C = C
function S.frame() local l = C.frames; C.frames = {}; for _, f in ipairs(l) do f() end return #l end
return S
"""
GIVE = """local env, S = ...
local old = env.reqscript
env.reqscript = function(n) if n == 'ai-slices' then return S end return old(n) end"""


def slices(lua, step=0.004):
    S = lua.execute(LOAD, SLICES, step)
    S.HUNT_MOST_S = 10 ** 9           # (its clock runs fast)
    return S


def back(v):
    if type(v).__name__ != "_LuaTable":
        return v
    d = {k: back(w) for k, w in v.items()}
    return [d[i] for i in range(1, len(d) + 1)] if d and set(d) == set(range(1, len(d) + 1)) else d


def ask(f, most=3000):
    """The search asked again until it answers: (the answer, how many calls)."""
    for n in range(1, most):
        r = back(f())
        if not r.get("searching"):
            return r, n
        assert r["ok"] is False and r.get("rejected") is True and r["error"], r
    raise AssertionError("it never ended")


# --- the hunt itself -------------------------------------------------------------------------------

COUNT = """local S, n, check = ...
return function(now, key) return S.hunt('x', {key = key or 'k', now = now, check = check, fn = function(breath)
    S.began = (S.began or 0) + 1
    for i = 1, n do if breath then breath(true) end end
    return n, nil, 'third' end}) end"""


@test("a hunt pauses at its budget and goes on where it was; the results come whole, once; frames finish it between calls")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    S = slices(lua)
    go = lua.execute(COUNT, S, 100)
    got = [go(10) for _ in range(4)]
    assert got[0][0] == "looking" and got[-1] == ("done", 100, None, "third") and S.began == 1, got
    S.HUNT_ON = False
    assert go(10) == ("done", 100, None, "third") and S.began == 2
    S.HUNT_ON = True
    assert go(10)[0] == "looking"
    n = 0
    while S.frame():
        n += 1
    assert n > 5 and go(11) == ("done", 100, None, "third") and S.began == 3, n


@test("an older save, another question or two weeks gone: begun afresh; changed ground: twice more, then given up; no end: given up")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    S = slices(lua)
    go = lua.execute(COUNT, S, 60)
    for args in ((1000, "k"), (990, "k"), (991, "other"), (991 + 15 * 1200, "other")):
        before = S.began or 0
        assert go(*args)[0] == "looking" and S.began == before + 1, args
    S.reset()
    S.HUNTS = lua.table()
    S.began = 0
    go = lua.execute(COUNT, S, 60, lua.eval("function() return false end"))
    seen = [go(5) for _ in range(12)]
    first = next(i for i, r in enumerate(seen) if (r if isinstance(r, str) else r[0]) == "changed")
    assert first >= 5, seen
    S.HUNTS, S.HUNT_MOST_S = lua.table(), 1
    go = lua.execute(COUNT, S, 10 ** 9)
    seen = []
    while not seen or seen[-1] != "late":
        r = go(5)
        seen.append(r if isinstance(r, str) else r[0])
        assert len(seen) < 30
    assert set(seen[:-1]) == {"looking"}


@test("an error in a slice comes out as it did in one go, and the next call begins again")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    S = slices(lua)
    f = lua.execute("local S = ... return function() return pcall(S.hunt, 'e', {key = 'k', now = 1, fn = function() error('bad', 0) end}) end", S)
    assert f() == (False, "bad") == f()


# --- the searches, whole and in slices ------------------------------------------------------------

def same(whole, sliced, label, least=2):
    (a, _n), (b, n) = whole, sliced
    assert a == b, (label, a, b)
    assert n >= least, (label, "never paused", n)


def mist(code="", step=None):
    import mist_world as M
    lua, env, W = M.world()
    lua.execute("local env, W = ...; env.MIST_SECONDS = 1000 " + code, env, W)
    S = None
    if step:
        S = slices(lua, step)
        lua.execute(GIVE, env, S)
    return lua, env, W, S, lambda **kw: M.step(lua, env, **{"dry_run": True, **kw})


@test("the mist work: the same place, form, trial and refusals; the wait is kept for the brain as a search cut short")
def _():
    for code in ("", "env.MIST_CHAMBER_MAX = -1", "env.lever_spot = function() end", "env.MIST_DRAIN_MAX = 20"):
        a, b = mist(code), mist(code, 0.004)
        same(ask(a[4]), ask(b[4]), code or "found", 1 if "DRAIN" in code else 2)
    lua, env, W, S, go = mist("", 0.004)
    r = back(go(dry_run=False))
    kept = back(env.load_state())["refused"]["mist"]
    assert r["searching"] and kept["later"] is True and kept["times"] == 1, (r, kept)
    r, _n = ask(lambda: go(dry_run=False))
    assert r["ok"] and r["stage"] == "planned" and "mist" not in back(env.load_state())["refused"], r


@test("the mist work: rock dug in its way while it was looked for: not taken; the search begun again finds another")
def _():
    plan = ask(mist()[4])[0]["plan"]
    lua, env, W, S, go = mist("", 0.004)
    assert back(go())["searching"]
    while S.frame():
        pass
    c = plan["drain_tiles"] and plan["wet"][len(plan["wet"]) // 2]
    W.set(c["x"], c["y"], c["z"], lua.table_from({"shape": "FLOOR"}))
    r, _n = ask(go)
    assert r["ok"] and c not in r["plan"]["wet"], (c, r.get("error"))


def forge(cut, step=None):
    src = (ROOT / "tests" / "test_109_magma_forge.py").read_text(encoding="utf-8")
    ns = {"__file__": str(ROOT / "tests" / "test_109_magma_forge.py"), "__name__": "x"}
    exec(compile(src[:src.index('@test("the simulation fills')], "forge", "exec"), ns)  # noqa: S102  (its world, not its tests)
    site = ns["volcano"]()
    if cut:                                            # wet rock all over the hall's level
        for x, y, z in site.tiles():
            if z == 129 and (x + y) % 5 == 0:
                site.over[x, y, z] = {"aquifer": True}
    d, env = ns["works"](site)
    if cut:
        env.FORGE_LEVELS = 0
    if step:
        site.S = slices(d.lua, step)
        d.lua.execute(GIVE, env, site.S)
    opts = {"dry_run": True, "shop": "MagmaForge", "forge": {"shops": ns["ALL"][:2], "forms": ["row"], "place": "fort"}, "segment": 30}
    return site, env, lambda: env.step("magma", ns["lay"](d, opts))


@test("the magma hall: the same plan, or the same refusal where the old search ran out of time; this call's settings hold")
def _():
    whole, sliced = forge(False), forge(False, 0.004)
    same(ask(whole[2]), ask(sliced[2]), "hall")
    site, env, go = forge(False, 0.004)
    assert back(go())["searching"]
    env.FAR.segment = 7                                # another work was asked for meanwhile, with its own settings
    while site.S.frame():
        pass
    assert env.FAR.segment == 7
    assert ask(go)[0]["plan"]["stages"] == ask(whole[2])[0]["plan"]["stages"]
    whole, sliced = forge(True), forge(True, 0.004)
    a = ask(whole[2])
    assert a[0]["ok"] is False and not a[0].get("later"), a
    same(a, ask(sliced[2]), "refused")
    # the old way out of time: a refusal for a season, though there is a place
    site, env, go = forge(False)
    env.FORGE_SECONDS = 0
    assert "ran out of time" in back(go())["error"]


def pit(kind, code="", step=None):
    name = {"bait": "test_109_beast_bait", "ambush": "test_109_ambush"}[kind]
    src = (ROOT / "tests" / f"{name}.py").read_text(encoding="utf-8")
    ns = {"__file__": str(ROOT / "tests" / f"{name}.py"), "__name__": "x"}
    exec(compile(src[:src.index("@test(")], name, "exec"), ns)  # noqa: S102
    lua, W = ns["world"]()[:2]
    bait = W.env if kind == "bait" else W.env.reqscript("ai-bait")
    bait.SEARCH_SECONDS = 1000
    lua.execute("local W, reader = ...; " + code, W, bait.GAME if kind == "bait" else W.drop.GAME)
    if step:
        lua.execute(GIVE, bait, slices(lua, step))
    act = W.F.actions.bait_room if kind == "bait" else W.F.actions.beast_ambush
    return W, lambda dry=True: act(lua.table_from({"step": "build", "dry_run": dry}))


WET = """local old = reader.read
reader.read = function(x, y, z)
    if z < 100 and z > 90 and (x + y) % 2 == 0 and not (%s) then return {shape = 'WALL', material = 'STONE', aquifer = true} end
    return old(x, y, z) end"""


@test("the bait room and the ambush: the same place, far out too, and the same refusal; nothing is refused while it looks")
def _():
    for kind in ("bait", "ambush"):
        for spare in ("x > 115", "false"):
            code = (WET if kind == "ambush" else WET.replace("z < 100 and z > 90", "z == 100").replace("shape = 'WALL', material = 'STONE'", "shape = 'FLOOR', outside = true, material = 'SOIL'")).replace("%s", spare)
            same(ask(pit(kind, code)[1]), ask(pit(kind, code, 0.01)[1]), (kind, spare))
        W, go = pit(kind, code, 0.01)
        assert back(go(False))["searching"] and not back(W.store)
        r, _n = ask(lambda: go(False))
        assert r["ok"] is False and back(W.store)["refused"]["why"], r


def depot(code="", step=None):
    src = (ROOT / "tests" / "test_109_depot.py").read_text(encoding="utf-8")
    ns = {"__file__": str(ROOT / "tests" / "test_109_depot.py"), "__name__": "x"}
    exec(compile(src[:src.index("@test(")], "depot", "exec"), ns)  # noqa: S102
    lua, B, W, P = ns["world"]()
    lua.execute("local B, W = ...; " + code, B, W)
    if step:
        lua.execute("local S = ...; local old = reqscript; reqscript = function(n) if n == 'ai-slices' then return S end return old(n) end",
                    slices(lua, step))
    return lua, B, W, lambda **kw: P.F.actions.inner_depot(lua.table_from({"dry_run": True, **kw}))


@test("the wagon road and depot hall: the same plan, or the same refusal; no year's refusal is kept while it looks")
def _():
    ring = "for x = 44, 76 do for y = 44, 76 do W.set(x, y, 78, {shape = 'WALL', material = 'STONE', aquifer = true}) end end"
    same(ask(depot()[3]), ask(depot("", 0.004)[3]), "found")
    near = ring + " B.DEEP_DEPOT_REACH = 5 B.DEEP_DEPOT_SECONDS = 1000"
    same(ask(depot(near)[3]), ask(depot(near, 0.01)[3]), "refused")
    lua, B, W, go = depot(ring, 0.01)
    assert back(go(dry_run=False))["searching"] and B.deep_depot_data() is None
    # every dig numbers the walking areas anew
    lua, B, W, go = depot("local n, old = 0, B.walk_group; B.renumber = function() n = n + 100 end; "
                          "B.walk_group = function(x, y, z) local g = old(x, y, z) return g ~= 0 and g + n or 0 end", 0.004)
    lua.execute("local B = ...; reqscript('ai-gates').fort_interior = function() return {x = 60, y = 60, z = 75, group = B.walk_group(60, 60, 75)} end", B)

    def shifted():
        r = go()
        B.renumber()
        return r
    r, n = ask(shifted)
    want = ask(depot()[3])[0]
    assert n >= 2 and (r["ok"], r.get("x"), r.get("y")) == (True, want["x"], want["y"]), (n, r, want)


@test("renewal: the look round pauses between two kinds and ends as before; meanwhile the last answers stand")
def _():
    src = (ROOT / "tests" / "test_109_s15_renewal.py").read_text(encoding="utf-8")
    ns = {"__file__": str(ROOT / "tests" / "test_109_s15_renewal.py"), "__name__": "x"}
    cut = src.index('    @test("', src.index("    def refused("))
    exec(compile(src[:cut], "renewal", "exec"), ns)  # noqa: S102
    code = """for i = 2, 5 do W.shop(i, 'Craftsdwarfs', 10 * i, 40) end
        W.plots = {{id = 90, tiles = 9, dead = true, crops = {'', '', '', ''}}}"""
    a, b = ns["world"](code), ns["world"](code)
    ns["lua"].execute(GIVE, b.env, slices(ns["lua"], 0.2))
    b.env.report()
    assert not back(b.site)                            # nothing saved before the look is whole
    for w in (a, b):
        for _i in range(60):
            w.tick += 1200
            for _k in range(6):
                r = back(w.env.report())
    ra, rb = back(a.env.report()), back(b.env.report())
    assert ra["can"] == rb["can"] and ra["can"]["workshop"], (ra, rb)


if __name__ == "__main__":
    finish()
