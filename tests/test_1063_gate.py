"""(0.106.3, the 'stranded' bench of 23 Dec) Three citizens outside, the surface
gate shut by lever: the hatch (building 6, here 7) opened at once, the gatehouse
bridge (88) left to a dwarf's pull nobody came to do. open_entrance then said
ok, opened 0, still_shut; two days on the bridge was still up. Those before the
raised bridge read "no path" (a stair asked for, no gate opened). Here: the
bridge lowered at once with citizens outside, who is shut out by it known, a way
still shut told as not done, and the game's own look letting them in within
hours, with no enemy near.

    python tests/test_1063_gate.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import strict_fakes  # noqa: E402

_g: dict = {"__file__": str(ROOT / "tests" / "test_106_gates.py"), "__name__": "gates_rig"}
_src = (ROOT / "tests" / "test_106_gates.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index("# --- 1. the danger's distance")], "106rig", "exec"), _g)
LUA, t = _g["LUA"], _g["t"]
strict_fakes.install(LUA, LUA.globals())

# the bridge 88 (x111-113 y148-150) on lever 105, in front of the hatch on lever
# 137; a dwarf's pull is a job at the lever that nobody does; an instant pull
# sets the bridge moving, down (or up) 100 ticks later. The walk groups follow.
BRIDGE = r"""
local E, UP = ...
local G = E.G
E.pull_instant = E.pull_instant_real
E.CR_OK = 0
G.instant, G.queued = {}, {}
G.blds[105] = strict('building_trapst', {id = 105, name = 'AI gate lever', jobs = {}, linked_mechanisms = {}})
G.blds[88] = strict('building_bridgest', {id = 88, name = 'AI gatehouse bridge', x1 = 111, x2 = 113, y1 = 148, y2 = 150,
    z = 171, jobs = {}, gate_flags = {raised = UP}})
G.done_at = nil
E.dfhack.job = {removeJob = function(j)
    for _, id in ipairs({105, 137}) do
        local js = G.blds[id].jobs
        for i, x in ipairs(js) do if x == j then table.remove(js, i) return true end end
    end
end}
E.dfhack.run_command_silent = function(_, _, _, id, how)
    id = tonumber(id)
    if how ~= '--instant' then
        table.insert(G.queued, id)
        table.insert(G.blds[id].jobs, {job_type = 'PullLever'})
        return '', 0
    end
    table.insert(G.instant, id)
    if id == 137 then G.blds[7].door_flags.closed = not G.blds[7].door_flags.closed return '', 0 end
    local f = G.blds[88].gate_flags
    if f.raised then f.lowering = true else f.raising = true end
    G.done_at = G.t + 100
    return '', 0
end
E.dfhack.units.isDead = function() return false end
E.dfhack.units.isCrazed = function() return false end
E.dfhack.units.isCitizen = function(u) return u.id < 100 end
function G.walk()
    local f, shut = G.blds[88].gate_flags, G.blds[7].door_flags.closed
    local up = f.raised or f.raising
    local pocket = shut and 4000 or 1702
    for _, k in ipairs({'108,149,171', '109,149,171', '110,149,171'}) do G.groups[k] = pocket end
    local world = (up or shut) and 5151 or 1702
    if not up and shut then for _, k in ipairs({'108,149,171', '109,149,171', '110,149,171'}) do G.groups[k] = 5151 end end
    for _, k in ipairs({'114,149,171', '120,140,171', '300,149,171'}) do G.groups[k] = world end
end
G.on_tick = function()
    if G.done_at and G.t >= G.done_at then
        local f = G.blds[88].gate_flags
        f.raised, f.raising, f.lowering, G.done_at = f.raising, false, false, nil
    end
    G.walk()
end
G.fault = 'none'
G.walk()
"""


def person(i, x, y, z, **kw):
    return LUA.eval("function(i, x, y, z, was) return strict('unit', {id = i, name = 'Dwarf ' .. i, race = 1, civ_id = 7, "
                    "pos = {x = x, y = y, z = z}, flags1 = {}, flags2 = {}, enemy = {normal_race = was}}) end")(
                        i, x, y, z, kw.get("was", -1))


def rig(up=True, hatch_shut=True, booked=True, armed=False):
    """As the bench left it: hatch and bridge shut by the AI and booked, no
    watcher armed, one citizen out in the open, one inside."""
    E, G, F = _g["rig"](closed=hatch_shut)
    E.pull_instant_real = LUA.eval("""function(E) return function(l)
        local lv = E.G.blds[l]
        for i = #lv.jobs, 1, -1 do if lv.jobs[i].job_type == 'PullLever' then E.dfhack.job.removeJob(lv.jobs[i]) end end
        local _, rv = E.dfhack.run_command_silent('lever', 'pull', '--id', l, '--instant')
        return rv == 0 end end""")(E)
    LUA.execute(BRIDGE, E, up)
    E.GATES.entrances[1].outer = t([t({"id": 88, "kind": "bridge", "lever_id": 105, "x1": 111, "y1": 148, "x2": 113,
                                       "y2": 150, "z": 171})])
    E.GATES.closed = t({1: True}) if booked else t({})
    E.GATES.mine = t({7: True, 88: True})
    E.GATES.armed = armed
    for k in list(G.citizens.keys()):
        G.citizens[k] = None
    G.citizens[1] = person(1, 120, 140, 171)
    G.citizens[2] = person(3, 100, 100, 170)
    return E, G, F


def up(G):
    return bool(G.blds[88].gate_flags.raised)


def pack(G, x, n=5, great=False):
    for i in range(1, n + 1):
        _g["beast"](G, x, great=great, i=i)


def pulls(G):
    return list(G.instant.values()), list(G.queued.values())


@test("the bench's gate: open_entrance opens the hatch and lowers the bridge at once, the dwarf's queued pull taken off; "
      "it isn't pulled back up while it moves, and the entrance is let go once it is down")
def _():
    E, G, F = rig()
    LUA.execute("local G = ... table.insert(G.blds[105].jobs, {job_type = 'PullLever'})", G)
    r = E.open_entrance(1)
    assert r.ok and r.opened == 2 and r.parts is None, dict(r)
    assert pulls(G) == ([137, 105], []) and len(G.blds[105].jobs) == 0
    G.advance(60)
    E.set_entrance(E.GATES.entrances[1], False)          # another rule's opening meanwhile
    assert pulls(G) == ([137, 105], [])
    G.advance(400)
    assert not up(G) and not _g["shut"](G) and not E.GATES.closed[1] and pulls(G) == ([137, 105], [])


@test("open_gates (the brain's answer with no enemy about) lowers the bridge at once too; with nobody outside a dwarf does it")
def _():
    E, G, F = rig()
    E.open_all()
    assert pulls(G) == ([137, 105], [])
    E, G, F = rig()
    G.citizens[1] = None
    E.open_all()
    assert pulls(G) == ([137], [105])


@test("a flag the game sets late: a bridge just pulled that reads raised still is on its way, not pulled again")
def _():
    E, G, F = rig()
    LUA.execute("local E, G = ... local real = E.pull_instant E.pull_instant = function(l) local r = real(l) "
                "if l == 105 then G.blds[88].gate_flags.lowering = false end return r end", E, G)
    assert E.open_entrance(1).ok
    E.open_entrance(1)
    assert pulls(G)[0].count(105) == 1


@test("somebody beside the bridge: not ok, waiting, the part and why named; opened by the waiter once they are gone")
def _():
    E, G, F = rig()
    G.units[1] = person(9, 114, 149, 171)
    r = E.open_entrance(1)
    assert not r.ok and r.waiting and r.still_shut and r.opened == 1, dict(r)
    assert r.parts[1].id == 88 and "beside it" in r.error and up(G)
    G.units[1] = None
    G.advance(200)
    assert not up(G)


@test("who stands before the raised bridge is shut out by the gate, not 'no path' (a stair was asked for)")
def _():
    E, G, F = rig()
    for shut_hatch in (True, False):
        G.blds[7].door_flags.closed = shut_hatch
        G.walk()
        G.t += 1
        E.df["global"].cur_year_tick = G.t
        rows = list(E.stranded_citizens().list.values())
        assert [(x.cause, x.entrance and x.entrance.id, x.by_ai) for x in rows] == [("gate_shut", 1, True)], shut_hatch


@test("nobody asks: the game's own look lets them in within a few hours; the pack 130 tiles off: the same, and the "
      "watcher armed, which shuts the gate when it comes")
def _():
    for far in (False, True):
        E, G, F = rig()
        if far:
            pack(G, 300)
        E.summary()
        G.advance(150)
        assert up(G)
        G.advance(400)                                    # (under half a day in all)
        assert not up(G) and not _g["shut"](G), far
        assert E.LETIN.n == 1 and [r.kind for r in F.ST.log.values()].count("let_in") == 1, E.LETIN.error
        assert bool(E.GATES.armed) == far
        if far:
            for u in G.units.values():
                u.pos.x = 118
            G.advance(250)
            assert _g["shut"](G) and E.GATES.closed[1]
            G.advance(1500)
            assert _g["shut"](G)                          # and it stays shut with them there


@test("left shut: an enemy within 60 tiles, an invader or a great beast anywhere, a creature unread, one seen that hid "
      "again, a changed citizen outside, the AI's switch off, the player's gate, nobody outside")
def _():
    def shut_after(change, **kw):
        E, G, F = rig(**kw)
        change(E, G, F)
        E.summary()
        G.advance(900)
        return up(G) and _g["shut"](G) and len(G.instant) == 0

    def hid(E, G, F):
        E.GATES.peak = 5
        E.GATES.clear_looks = t({})
        E.brain_away = LUA.eval("function() return false end")

    def invader(E, G, F):
        pack(G, 300, 1)
        G.units[1].invader = True

    def theirs(E, G, F):
        E.GATES.closed, E.GATES.mine = t({}), t({})

    def were(E, G, F):
        G.citizens[1].enemy.normal_race = 2

    def unread(E, G, F):
        G.units[1] = t({"id": 905, "pos": t({"x": 300, "y": 149, "z": 171})})

    assert shut_after(lambda E, G, F: pack(G, 160))
    assert shut_after(invader) and shut_after(lambda E, G, F: pack(G, 308, 1, True))
    assert shut_after(unread) and shut_after(hid, armed=True) and shut_after(were)
    assert shut_after(lambda E, G, F: F.switch(t({"let_in": False})))
    E, G, F = rig()                                       # (the hatch on an "AI gate" lever has its own old rule)
    theirs(E, G, F)
    E.summary()
    G.advance(900)
    assert up(G) and 105 not in sum(pulls(G), [])
    assert shut_after(lambda E, G, F: G.citizens.__setitem__(1, None))


@test("arming keeps an entrance the AI's pieces still shut booked (forgotten, its bridge stayed up as nobody's)")
def _():
    E, G, F = rig()
    pack(G, 300)
    assert E.arm().ok
    assert E.GATES.closed[1] is True and up(G)
    E.summary()
    G.advance(500)
    assert not up(G) and E.GATES.armed                   # let in, the watcher still armed
    # opened, then armed at once (the bench: arm_gates in the same second): the opening goes on
    E, G, F = rig()
    pack(G, 300)
    assert E.open_entrance(1).ok and E.arm().ok
    G.advance(300)
    assert not up(G) and not _g["shut"](G)


@test("opening with no watcher armed and an enemy at the gate: armed, and shut")
def _():
    E, G, F = rig()
    G.units[1] = person(9, 114, 149, 171)
    E.open_entrance(1)
    F.ST.wait = t({})
    pack(G, 118)
    G.advance(200)
    assert E.GATES.armed and up(G) and _g["shut"](G) and 105 not in pulls(G)[0]


@test("way_out: open_way after the watcher's opening doesn't pull the moving bridge again")
def _():
    way = module_src("ai-way-out.lua")
    src = way[way.index("local busy = "):way.index("elseif not okoc or occ then")]
    assert "just_pulled" in src and src.index("just_pulled") < src.index("if busy or")
    E, G, F = rig()
    env = LUA.eval("function(E, src) local env = setmetatable({reqscript = function(n) if n == 'ai-gates' then return E end "
                   "return E.reqscript(n) end}, {__index = E}) assert(load(src, 'way', 't', env))() return env end")(E, way)
    E.lever_links = LUA.eval("function() return {[7] = {137}, [88] = {105}}, {} end")
    # (flags set late: the case where only just_pulled tells)
    LUA.execute("local E, G = ... local real = E.pull_instant E.pull_instant = function(l) local r = real(l) "
                "if l == 105 then G.blds[88].gate_flags.lowering = false end return r end", E, G)
    r = env.open_way(1, t({"instant": True}))
    assert r.ok and r.via_watcher and r.waiting == 1, dict(r)
    assert pulls(G) == ([137, 105], [])


@test("brain: way_out pulls at once on the first try with citizens shut out; the switch sent; a part on its way said")
def _():
    import planner_way_out as pw
    from features import f_gates
    s = {"date": {"year": 251, "tick": 5521}, "missions": {}, "others_on_map": {"threats_that_can_reach_dwarves": 0},
         "settings": {"traits": {}}, "entrances": {"entrances": [], "stranded": [{"id": 1, "cause": "gate_shut"}]},
         "way_out": {"known": True, "open": False, "inside_group": 1500, "edge_groups": 1, "nearest_entrances": [1],
                     "shut_by": [{"entrance": 1, "id": 88, "kind": "bridge", "raised": True, "ai": True}],
                     "cause": {"invaders": 0, "great": 0, "seen": 0}}}
    for out, want in ((s["entrances"]["stranded"], True), ([], None)):
        s["entrances"]["stranded"] = out
        props = []
        pw._way_out_rule(s, pw.PLANNER_CONFIG, props, [], SimpleNamespace(way_out={}, way_in={}, second_way={}))
        assert props[0].action.get("instant") is want
    s["entrances"]["gates_watch"] = {"on": True, "pulse_on": True, "split_on": True}
    ctx = SimpleNamespace(cfg={"gates_let_in_on": False})
    props = []
    f_gates.switch_rule(s, ctx, props, [])
    assert props == []                                    # an older bridge has no such switch
    s["entrances"]["gates_watch"]["let_in_on"] = True
    f_gates.switch_rule(s, ctx, props, [])
    assert props[0].action["let_in"] is False
    text = (ROOT / "brain" / "overseer_cycle.py").read_text(encoding="utf-8")
    assert "waiting: {r.get('error')}\"" not in text


if __name__ == "__main__":
    finish()
