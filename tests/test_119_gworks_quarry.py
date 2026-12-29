"""(0.119 review, works) A way to new rock: never joined to a way that a gate shuts off from the fort (claim 1); searches for a stair only
hold back none for stone (7); a stalled way's dig jobs go with its marks (8); one dug out is not read tile by tile (10). And: the reserve's
place looked at again with what lies beside it (5), the search tunnels' tiles as they are (11), a beast dead before anybody was out (12).

    python3 tests/test_119_gworks_quarry.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402

REAL = harness.test
harness.test = lambda name, *_a, **_k: (lambda f: f)
import test_119_fquarry_way as F  # noqa: E402
import test_110_water_reserve as R110  # noqa: E402
harness.test = REAL
from lua_modules_util import module_src  # noqa: E402

B, W, T, LUA, Q, Memory, DAY = F.B, F.W, F.T, F.LUA, F.Q, F.Memory, F.DAY
STUB = B.quarry_home
FRESH = LUA.execute(r"""return function(path, G)
    local E = setmetatable({df = G.df, reqscript = function() return G end}, {__index = _G})
    local f = assert(io.open(path)); local s = f:read('a'); f:close()
    local home = s:match('\nfunction quarry_home.-\nend\n')
    if home then assert(load(home, 'home', 't', E))() end
    return E.quarry_home end""")
GATES = LUA.execute(r"""
local src, B, W = ...
local G = setmetatable({}, {__index = _G})
G.reqscript = function() return setmetatable({}, {__index = function() return function() end end}) end
G.df = {building = {find = function(id) return W.bld and W.bld[id] end}, global = {world = {buildings = {other = {BRIDGE = {}}}}}}
G.dfhack = {onStateChange = {}, units = {}, maps = {}, timeout = function() end, persistent = {}}
assert(load(src, 'ai-gates', 't', G))()
G.tile = function(x, y, z)
    local t = W.peek(x, y, z)
    if not t then return nil end
    return {walk = t.shape ~= 'WALL' and t.shape ~= 'EMPTY', shape = t.shape, material = t.material or 'STONE', outside = t.outside}
end
G.map_size = function() return 120, 120, 100 end
return G
""", module_src("ai-gates.lua"), B, W)


def real_home():
    """the module's own quarry_home, over the real ai-gates' walk"""
    fn = FRESH(str(ROOT / "lua" / "ai-builder-quarryway.lua"), GATES)
    if fn is not None:
        B.quarry_home = fn


def gate(e):
    GATES.GATES = LUA.eval("function(e) return {scanned = true, entrances = {e}} end")(LUA.eval(e))


@test("claim 1: the roofed way beyond a drawbridge, down now: no stair is joined to it; before the bridge it is")
def _():
    real_home()
    try:
        for bridge, ok in ((63, False), (71, True)):
            F.world()
            for x in range(50, 60):             # (west of the stair nothing can be opened on the upper level)
                W.set(x, 60, 61, T({"shape": "FLOOR", "taken": True}))
            W.bld = LUA.eval(f"{{[7] = {{id = 7, x1 = {bridge}, x2 = {bridge}, y1 = 60, y2 = 60, z = 61}}}}")
            for e in ("{equipment = {{id = 7}}}", "{equipment = {}, outer = {{id = 7}}}", "{equipment = {}, pending_ids = {7}}"):
                gate(e)
                r = B.quarry_way(T({"stair": True}), True)
                assert r.ok is ok, (bridge, e, dict(r))
                if not ok:
                    assert "no way to it on two levels" in r.error, r.error
        GATES.GATES = T({"scanned": False})
        r = B.quarry_way(T({"count": 26}), False)
        assert not r.ok and r.waiting and not r.rejected and "not mapped" in r.error and not F.marks(), dict(r)
    finally:
        B.quarry_home = STUB


@test("claim 7: four searches for a stair in vain hold back no search for stone; a stone search in vain does")
def _():
    m, no = Memory(), {"ok": False, "rejected": True, "error": "no way to new rock: ..."}
    F.refused(m, 1000, "start_project", F.LEVEL), F.refused(m, 5000, "start_project", F.LEVEL)
    a = F.ask(F.fort(6000, 141), m)[0][0].action
    assert a["stair"] is True
    for _i in range(4):
        Q.record(a, no, m, 253 * 403200 + 6000)
    assert not F.ask(F.fort(7000, 141), m)[0], "the stair rests"
    F.refused(m, 8000), F.refused(m, 9000)
    got = F.ask(F.fort(9500, 0), m)[0]
    assert got and "stair" not in got[0].action and "longer" not in got[0].action, got
    Q.record(got[0].action, no, m, 253 * 403200 + 9500)
    assert not F.ask(F.fort(9500 + 55 * DAY, 0), m)[0] and F.ask(F.fort(9500 + 56 * DAY, 0), m)[0]


def jobs(rows):
    W.jobs = T({f"{x},{y},{z}": T({"job_type": 1, "k": f"{x},{y},{z}"}) for x, y, z in rows})


@test("claim 8: a tile whose mark became a miner's job is dropped with its job; one that will not come off stays on the books once more")
def _():
    F.world(suite=False)
    r = B.quarry_way(T({"count": 26}), False)
    got = list(F.marks())
    x, y, z = got[0]
    W.get(x, y, z).designated = False
    jobs([got[0]])
    dig = B.dig_job
    B.dig_job = LUA.eval("function(j) return j ~= nil end")
    LUA.globals().dfhack.job = LUA.eval("function(W) return {removeJob = function(j) if not W.stuck then W.jobs[j.k] = nil end return true end} end")(W)
    try:
        assert B.quarry_way_status().pending == r.tiles
        W.stuck = True
        d = B.quarry_way(T({"drop": True}), False)
        assert d.ok and d.dropped == r.tiles - 1 and d.left == 1 and B.quarry_way_status().pending == 1, dict(d)
        W.stuck = False
        d = B.quarry_way(T({"drop": True}), False)
        assert d.ok and d.dropped == 1 and not list(W.jobs.keys()) and B.quarry_way_status() is None, dict(d)
    finally:
        B.dig_job = dig
        W.jobs = T({})


@test("claim 10: dug out: its end is kept, neither the job list nor its tiles are read again")
def _():
    F.world(suite=False)
    r = B.quarry_way(T({"count": 26}), False)
    LUA.globals().N = 0
    was, tile = B.job_tiles, B.tile_info
    B.job_tiles = LUA.eval("function() N = N + 1 return {} end")
    try:
        assert B.quarry_way_status().pending == r.tiles and LUA.globals().N == 0, "marks alone: no walk over the jobs"
        for x, y, z in F.marks():
            W.set(x, y, z, T({"shape": "FLOOR"}))
        assert B.quarry_way_status().dug == r.tiles
        B.tile_info = LUA.eval("function() error('read again') end")
        st = B.quarry_way_status()
        assert st.pending == 0 and st.dug == r.tiles and st.kind == "drift" and LUA.globals().N == 0
    finally:
        B.job_tiles, B.tile_info = was, tile


@test("claim 5: a place found, and before it is taken a dig lets a cavern in beside its gallery, or its end is cut off: not taken")
def _():
    for change in ("cavern", "cut", None):
        Rm, G, bed, _U, _p = R110.rig(plan=False)
        bed.lua.globals().HELD = change
        Z = bed.lua.eval("""{HUNT_ON = true, HUNTS = {}, HUNT_DAYS = 9, hunt = function(_n, o)
            KEPT_PLAN = KEPT_PLAN or o.fn()
            CHANGE(KEPT_PLAN)
            if not o.check(KEPT_PLAN) then return 'looking' end
            return 'done', KEPT_PLAN end}""")
        old = Rm.reqscript
        Rm.reqscript = bed.lua.eval("function(old, Z) return function(n) if n == 'ai-slices' then return Z end return old(n) end end")(old, Z)

        def alter(plan):
            g = list(plan.gallery.values())
            c = g[len(g) // 2]
            if change == "cavern":
                x, y = next((c.x + dx, c.y + dy) for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0))
                            if bed.W.peek(c.x + dx, c.y + dy, plan.zw).shape == "WALL" and not any(q.x == c.x + dx and q.y == c.y + dy for q in g))
                G.set(x, y, plan.zw, bed.lua.table_from({"shape": "FLOOR", "feature": True, "hidden": True}))
            elif change == "cut":
                bed.lua.execute("""local B, x, y, z = ...; local w = B.walk_group
                    B.walk_group = function(a, b, c) if a == x and b == y and c == z then return 99 end return w(a, b, c) end""",
                                bed.B, plan["from"].x, plan["from"].y, plan.zw)
        bed.lua.globals().CHANGE = alter
        r = Rm.step(bed.lua.table_from({}))
        assert (r.ok is True) == (change is None), (change, dict(r))
        if change:
            assert r.searching and not list(G.orders.keys()), (change, dict(r))


@test("claim 11: a tunnel nearly dug (3 tiles) hides three tiles of digging, not a new one's twelve")
def _():
    from planner_core import PLANNER_CONFIG as CFG
    from planner_ownworks import search_tiles
    s = {"labor": {"miners": 12, "dig": 30, "explore_open": 1, "explore_tiles": 3}, "settings": {"traits": {}}}
    assert search_tiles(s, CFG) == 3
    del s["labor"]["explore_tiles"]
    assert search_tiles(s, CFG) > 3, "an older bridge"
    from test_r34a_miners import ROOM, run_lua
    run_lua(ROOM, """function(env, dig, dug)
        local X = env.reqscript('ai-industry-explore')
        local r = env.explore(16, 2, false)
        local n, tiles = X.still_open()
        assert(n == 2 and tiles == r.tiles, tostring(tiles) .. ' of ' .. tostring(r.tiles))
    end""")


@test("claim 12: the beast dead or caught before a soldier was outside: not tested, never a pass; out first: a pass")
def _():
    from types import SimpleNamespace as NS
    import scenario_dry as D
    rule = D.SCENARIOS["gate_beast"]["rule"]
    tr = NS(now=9000, deaths=[], steps={}, zero=0)
    D._on = lambda tr, t: f"at {t}"
    for s, want in (({"dead_at": 3000}, "void"), ({"caged_at": 3000}, "void"), ({"dead_at": 3000, "out_at": 3500}, "void"),
                    ({"dead_at": 3000, "out_at": 2500}, "pass"), ({"caged_at": 2500, "out_at": 2500}, "pass")):
        got = D._beat(tr, rule, False, {"placed_at": 0, "sent_at": 2000, **s})
        assert got[0] == want, (s, got)


@test("Gemini 1: a drift through a neck of the masons' own stone to a wide bed: no tile marked twice, the way is dug")
def _():
    # ordinary stone: veins one tile wide from the passage's wall (y 59) north, and the bed they lead to, from y 47 on
    for odd in (0, 1):
        F.world(suite=False, rock=LUA.eval(f"function(x, y) return y <= 47 or x % 2 == {odd} end"))
        B.level_areas = LUA.eval("function() return {} end")
        r = B.quarry_way(T({"count": 12}), False)
        assert r.ok and r.kind == "drift" and r.drift > 1, dict(r)
        assert len(F.marks()) == r.tiles == r.drift + r.chamber, (len(F.marks()), dict(r))


finish()
