"""(0.119 night bridge) The armies game of 28 Dec at its wagon road's gate (mouth x137 y123 z165, bridge x142 y123..125 z163).

- the squads told to hold the gate "inside it" stood before its raised bridge and on it: shut out for 9 days, two crushed;
- one of ours ahead of the enemy keeps the bridge down some 100 ticks, a pack at the gate never;
- a gate with a bridge opens for those shut out only with the enemy well beyond the 12 tiles it shuts at;
- the hatch at x133 y127 held 41 days by a forbidden thing on its site;
- a hammerman five tiles before the bridge was a breach "though every gate was shut".

    python3 tests/test_119_nbridge_gate.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()


def rig(name, stop):
    ns = {"__file__": str(ROOT / "tests" / name), "__name__": "rig"}
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    exec(compile(src[:src.index(stop)], name, "exec"), ns)
    return ns


C = rig("test_115_crush_bridge.py", '\n@test("the child of game 6')
RACE = rig("test_111_gatekeep_race.py", '\n@test("today')
LUA, t, unit, world, go, walk_in, shut = (C[k] for k in ("LUA", "t", "unit", "world", "go", "walk_in", "shut"))

GUARD = r"""
local src = ...
local got, ent = {}, {id = 1, kind = 'surface', x = 137, y = 123, z = 165, deep_road = true, porch = {}, outer = {},
    equipment = {{id = 1154, kind = 'bridge'}}}
local GTS = {scanned = true, entrances = {ent}, closed = {}}
-- the road: mouth 137 at z165, a ramp a tile, the bridge at 142 and the way on from there at z163
for y = 123, 125 do
    for x = 137, 141 do ent.porch[('%d,%d,%d'):format(x, y, x < 138 and 165 or x < 140 and 164 or 163)] = true end
end
local G = {GATES = GTS, unkey = function(k) local a, b, c = k:match('(%d+),(%d+),(%d+)') return tonumber(a), tonumber(b), tonumber(c) end}
local function road(p)
    if p.y >= 123 and p.y <= 125 and p.x >= 137 and p.x <= 148 then return p.z == (p.x < 138 and 165 or p.x < 140 and 164 or 163) end
    return p.z == 163 and p.x >= 144 and p.x <= 148 and p.y >= 118 and p.y <= 125
end
local env = setmetatable({
    xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end,
    find_burrow = function() return {id = 6} end,
    df = {building = {find = function(id) return id == 1154 and {x1 = 142, x2 = 142, y1 = 123, y2 = 125, z = 163} or nil end}},
    dfhack = {maps = {getTileFlags = function(p) return {outside = false, flow_size = 0} end,
                      getWalkableGroup = function(p) return road(p) and 7 or 0 end},
              burrows = {listBlocks = function() return {} end, setAssignedTile = function(_, p) table.insert(got, p) end,
                         isAssignedTile = function(_, p) return p == got[#got] end}},
    reqscript = function(n)
        if n == 'ai-gates' then return G end
        if n == 'ai-muster-call' then return {post = function(_, e) return e == ent and {x = 146, y = 120, z = 163} or nil end} end
        if n == 'ai-siege-way' then return {fronts = function() return {} end} end
        if n == 'ai-military' then return {gate_guard_check = function(ids) return ids, {} end,
                                           defend = function() return {ok = true} end} end
        return {send_home = function() return 0 end}
    end}, {__index = _G})
assert(load(src, 'guard', 't', env))()
return function() local a = env.guard_gate({192, 203, 206, 214, 215}, 137, 123, 165, 5) return a.ok, got end
"""


@test("the squads that hold the wagon road's gate stand behind its bridge, never before it nor on it")
def _():
    src = (ROOT / "lua" / "ai-society-animals.lua").read_text(encoding="utf-8")
    part = re.search(r"(?ms)^GUARD_NAME = .*?^function guard_gate\(.*?^end$", src).group(0)
    ok, got = LUA.execute(GUARD, part)()
    xs = [(p.x, p.y, p.z) for p in got.values()]
    assert ok is True and xs, xs
    assert min(x for x, _y, _z in xs) > 142, sorted(xs)[:8]


def foe(G, x, flier=False):
    u = unit(G, x, 145, 171, own=False, danger=True)
    u.enemy = t({"caste_flags": t({"FLIER": flier})})
    return u


def play(E, W, G, ticks=400):
    """the watcher shuts it once; what follows is the gate's own: the tick it began to rise"""
    E.GATES.armed = True
    E.GATES.closed[1] = True
    W.feat.set_now = LUA.eval("""function(E) return function(G, e, close)
        E.GATES.pull_now = true E.set_entrance(e, close) E.GATES.pull_now = nil end end""")(E)
    E.dfhack.units.isGreatDanger = LUA.eval("function() return false end")
    shut(E)
    for i in range(ticks):
        if W.n:
            return i
        go(W, 1)
    return None


@test("one of ours eight steps off, the enemy at eleven: the bridge waits for him and goes up behind him, soon")
def _():
    E, G, W = world()
    x, path = walk_in(8)
    u = unit(G, x, 149, 171, path=path)
    foe(G, 97)
    at = play(E, W, G)
    assert at is not None and 40 <= at <= 130, at
    go(W, 150)
    assert list(W.dead.values()) == [] and G.blds[9].gate_flags.raised and u.pos.x > 108, (list(W.dead.values()), u.pos.x)


@test("never a gate held into an army, for one behind the enemy, before a flier, nor longer than about 100 ticks")
def _():
    def case(steps, foes, flier=False, still=False):
        E, G, W = world()
        x, path = walk_in(steps)
        unit(G, x, 149, 171, path=path)
        for f in foes:
            foe(G, f, flier)
        if still:           # (he does not come: held up on his way)
            W.step = LUA.eval("function(W) local s = W.step return function() return s(100000) end end")(W)
        return play(E, W, G)
    assert case(8, [97, 97, 97, 97]) == 0, "a pack"
    assert case(8, [99]) == 0, "the enemy as near as he"
    assert case(1, [103]) == 0, "five tiles off"
    assert case(8, [97], flier=True) == 0, "a flier"
    late = case(8, [97], still=True)
    assert 90 <= late <= 130, late


@test("a gate with a bridge is not opened at 13 tiles to be shut at 12; with nobody near, or for one ahead, it is")
def _():
    def futile(far, own, bridge=True):
        E, G, F, R = RACE["rig"](own=own, foe=far, comes=False)
        if bridge:
            E.GATES.entrances[1].outer = RACE["t"]([RACE["t"]({"id": 88, "kind": "bridge", "x1": 111, "y1": 148, "x2": 113, "y2": 150, "z": 171})])
        return R.futile(E, E.GATES.entrances[1], E.visible_dangers()[0])
    assert futile(16, 12) is True
    assert futile(16, 12, bridge=False) is False, "a hatch: as before"
    assert futile(60, 30) is False
    assert futile(36, 3) is False, "he is at the gate, the enemy far enough for a bridge down and up"


@test("the hatch's site: the forbidden thing on it is let go, not one on a job, an artifact, or one beside it")
def _():
    g = rig("test_118v_bridge_effect.py", '\n@test("free_gate_jobs')
    lua, tt = g["R36"]["LUA"], g["R36"]["t"]
    real = g["R36"]["_ns"]["rig"]

    def with_items():
        E, G = real()
        lua.execute("""local E, made = ...
          local its = {}
          local function it(id, x, f) f.on_ground = true its[id] = {id = id, pos = {x = x, y = 31, z = 170}, flags = f} end
          it(1, 30, {forbid = true}) it(2, 30, {forbid = true, in_job = true}) it(3, 30, {forbid = true, artifact = true}) it(4, 29, {forbid = true})
          E.df.item = {find = function(id) return its[id] end}
          E.dfhack.maps.getTileBlock = function() return {items = {1, 2, 3, 4}} end
          made.its = its""", E, BOX)
        return E, G
    BOX = tt({})
    g["R36"]["_ns"]["rig"] = with_items
    try:
        r, job = g["gate"](False)
    finally:
        g["R36"]["_ns"]["rig"] = real
    assert r.ok and r.unsuspended == 1 and job.flags.suspend is False, dict(r)
    assert [bool(BOX.its[i].flags.forbid) for i in (1, 2, 3, 4)] == [False, True, True, True]
    assert r.cleared == 1


@test("before a gate that is shut is not in the fort; before an open one it counts as it did")
def _():
    src = (ROOT / "lua" / "ai-gates-watch.lua").read_text(encoding="utf-8")
    fn = re.search(r"(?ms)^function before_shut\(.*?^end$", src).group(0)
    f = LUA.execute("""local src = ...
      local env = setmetatable({key = function(x, y, z) return x .. ',' .. y .. ',' .. z end}, {__index = _G})
      env.GATES = {closed = {[1] = true}, entrances = {{id = 1, porch = {['137,124,165'] = true}}}}
      assert(load(src, 'before', 't', env))()
      return function(x, shut) env.GATES.closed[1] = shut or nil return env.before_shut({x = x, y = 124, z = 165}) end""", fn)
    assert f(137, True) is True and f(143, True) is False and f(137, False) is False


@test("the brain's words: seen inside in the look that first read the gate shut, he slipped in as it shut; a day later he broke in")
def _():
    import planner_siege_watch as SW
    from planner import Memory, PLANNER_CONFIG

    def state(tick, inside, closed):
        gob = {"id": 20129, "invader": True, "name": "Azstrog, Goblin Hammerman", "pos": {"x": 137, "y": 124, "z": 165}}
        rows = [dict(gob, in_fort=True) if inside else gob] + [{"id": i, "invader": True, "name": "Goblin"} for i in range(1, 6)]
        return {"date": {"year": 258, "tick": tick}, "dwarves": {"total": 92}, "military": {"squads": []}, "others_on_map": {"threats": rows},
                "entrances": {"entrances": [{"id": 1, "x": 137, "y": 123, "z": 165, "kind": "surface", "closed": closed,
                                             "equipment": [{"id": 1154, "kind": "bridge"}]}]}}

    def told(first, then):
        m = Memory()
        for s in (first, then):
            SW.note_siege_watch(s, m, dict(PLANNER_CONFIG))
            es = [e for e in SW.siege_journal(m) if e["what"] == "siege_breach"]
        return es[0]
    e = told(state(132900, False, False), state(133342, True, True))
    assert "dug" not in e["text"] and "as a gate was shutting" in e["text"] and e["gates_shut"] is False, e
    e = told(state(133342, False, True), state(134542, True, True))
    assert "they dug, broke or built a way in" in e["text"] and e["gates_shut"] is True, e


finish()
