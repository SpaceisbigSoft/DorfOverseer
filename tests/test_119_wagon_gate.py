"""(0.119) A caravan's wagon keeps a gate's bridge down until an enemy is within 12 tiles (the owner, 28 Dec: four crushed).

An enemy merely coming (within 60 tiles) lifted the caravan's hold, so the bridge rose under a wagon. Now it waits for the
wagon, a day at most, never with an enemy within 12 tiles or a great beast on the map, and is asked again every 10 ticks.

    python3 tests/test_119_wagon_gate.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_src = (ROOT / "tests" / "test_115_crush_bridge.py").read_text(encoding="utf-8")
C = {"__file__": str(ROOT / "tests" / "test_115_crush_bridge.py"), "__name__": "rig"}
exec(compile(_src[:_src.index('\n@test("the child of game 6')], "rig", "exec"), C)
LUA, unit, base, go, walk_in, shut = (C[k] for k in ("LUA", "unit", "world", "go", "walk_in", "shut"))
WAGON, HORSE = 7, 8


def world():
    E, G, W = base()
    E.GATES.armed = True
    E.df.creature_raw = LUA.eval("""{find = function(r) return {creature_id = r == 7 and 'EQUIPMENT_WAGON' or 'HORSE',
        caste = {[0] = {misc = {buildingdestroyer = 0}}}} end}""")
    un = E.dfhack.units
    un.isAlive = LUA.eval("function(u) return not u.dead end")
    un.isHidden = LUA.eval("function() return false end")
    un.isGreatDanger = LUA.eval("function(u) return u.great == true end")
    un.isSemiMegabeast = LUA.eval("function() return false end")
    W.feat.set_now = LUA.eval("""function(E) return function(G, e, close)
        E.GATES.pull_now = true E.set_entrance(e, close) E.GATES.pull_now = nil end end""")(E)
    return E, G, W


def trader(G, x, path=(), race=WAGON):
    u = unit(G, x, 149, 171, own=False, path=path)
    u.flags1.merchant, u.race, u.caste = True, race, 0
    return u


def foe(G, far, great=False):
    """an enemy so many tiles west of the bridge (x108)"""
    u = unit(G, 108 - far, 149, 171, own=False, danger=True)
    u.great, u.race, u.caste = great, HORSE, 0
    return u


def rises(E, W, ticks):
    """the watcher shuts it once; the tick the signal went out, or None"""
    shut(E)
    for i in range(ticks):
        if W.n:
            return i
        go(W, 1)
    return None


@test("a wagon on the bridge, its edge on it, or on its way over it, an enemy coming 20 tiles off: the bridge waits")
def _():
    for x, path in ((108, ()), (109, ()), walk_in(12)):
        E, G, W = world()
        trader(G, x, path)
        foe(G, 20)
        shut(E)
        assert W.n == 0, x
        assert E.GATES.closed[1], "still to be shut"


@test("the enemy at 13 tiles: it waits; at 12, on the bridge or not: it goes up as before")
def _():
    for far, n in ((13, 0), (12, 1), (5, 1)):
        for x in (108, 109):
            E, G, W = world()
            trader(G, x)
            foe(G, far)
            shut(E)
            assert W.n == n, (far, x, W.n)


@test("the enemy comes to 12 while it waits: up within 10 ticks, with no look of the watcher's")
def _():
    E, G, W = world()
    trader(G, 108)
    f = foe(G, 30)
    assert rises(E, W, 95) is None
    f.pos.x = 108 - 12
    go(W, 11)
    assert W.n == 1


@test("12 tiles of the gate count too, not of its bridge alone")
def _():
    E, G, W = world()
    trader(G, 108)
    foe(G, 20)
    E.distance_to = LUA.eval("function() return 12 end")
    shut(E)
    assert W.n == 1


@test("a wagon that rolls in: nobody crushed, and the bridge goes up behind it by itself")
def _():
    for steps in range(1, 20):
        E, G, W = world()
        x, path = walk_in(steps)
        trader(G, x, path)
        foe(G, 40)
        at = rises(E, W, 600)
        assert at is not None and at > 0, steps
        go(W, 150)
        assert list(W.dead.values()) == [] and G.blds[9].gate_flags.raised, steps


@test("a great beast on the map: as before, up at once with an enemy coming, however far the beast is")
def _():
    for beast in (30, 100):
        E, G, W = world()
        trader(G, 108)
        foe(G, 20)
        foe(G, beast, great=True)
        shut(E)
        assert W.n == 1, beast


@test("a stuck wagon holds it a day, no longer, and gets no second day while the gate is still to be shut")
def _():
    E, G, W = world()
    trader(G, 108)
    foe(G, 20)
    at = rises(E, W, 2000)
    assert at is not None and 1190 <= at <= 1220, at
    for _i in range(30):
        assert E.caravan_holds(G.blds[9], LUA.table_from({"coming": True, "merchant": True}), True) is None
        W.t += 100
    # one that stands still on its way over it lets go sooner (no_headway)
    E, G, W = world()
    x, path = walk_in(9)
    trader(G, x, path)
    foe(G, 20)
    W.step = LUA.eval("function(W) local s = W.step return function() return s(100000) end end")(W)
    at = rises(E, W, 2000)
    assert at is not None and 290 <= at <= 330, at


@test("no to and fro at the threshold: once at 12 no wagon holds it again until the enemy is 20 tiles off and 200 ticks went by")
def _():
    E, G, W = world()
    trader(G, 108)
    f = foe(G, 13)
    b = G.blds[9]

    def holds(far):
        f.pos.x = 108 - far
        W.t += 10
        return bool(E.bridge_hold(b, True))
    assert holds(13) is True
    assert [holds(d) for d in (12, 13, 12, 13, 14, 19, 13)] == [False] * 7
    assert holds(25) is False, "200 ticks first"
    W.t += 200
    assert holds(19) is False and holds(20) is True and holds(13) is True
    # a dwarf's pull asked for at 12 is not taken off at 13
    E, G, W = world()
    trader(G, 108)
    f = foe(G, 12)
    E.set_entrance(E.GATES.entrances[1], True)
    assert len(W.lever.jobs) == 1
    f.pos.x = 108 - 13
    E.hold_queued_bridge_pulls()
    go(W, 20)
    assert len(W.lever.jobs) == 1


@test("a dwarf's pull waiting at the lever as a wagon comes: taken off, and the bridge goes up behind the wagon")
def _():
    E, G, W = world()
    foe(G, 40)
    E.set_entrance(E.GATES.entrances[1], True)
    assert len(W.lever.jobs) == 1
    x, path = walk_in(8)
    trader(G, x, path)
    go(W, 6)
    assert len(W.lever.jobs) == 0
    W.dwarf_pulls()
    go(W, 500)
    assert list(W.dead.values()) == [] and G.blds[9].gate_flags.raised


@test("merchants and pack animals hold nothing with an enemy coming, and all of a caravan do with none, as before")
def _():
    for race, far, n in ((HORSE, 20, 1), (HORSE, None, 0), (WAGON, None, 0)):
        E, G, W = world()
        trader(G, 108, race=race)
        if far:
            foe(G, far)
        shut(E)
        assert W.n == n, (race, far)


@test("the AI halted while a wagon waits: nothing is shut any more")
def _():
    E, G, W = world()
    w = trader(G, 108)
    foe(G, 20)
    shut(E)
    E.ai_halted = LUA.eval("function() return true end")
    w.pos.x = 150
    go(W, 100)
    assert W.n == 0


# --- what two outside readers found, 28 Dec ---------------------------------


@test("our own civ's caravan (the autumn one): its wagon holds the gate as any other's, and no longer; its people as before")
def _():
    for far, x, n in ((20, 108, 0), (20, 109, 0), (12, 108, 1), (5, 109, 1)):
        E, G, W = world()
        trader(G, x).civ_id = 1
        foe(G, far)
        shut(E)
        assert W.n == n, (far, x)
    E, G, W = world()           # stuck beside it: a day
    trader(G, 109).civ_id = 1
    foe(G, 20)
    at = rises(E, W, 2000)
    assert at is not None and 1190 <= at <= 1220, at
    E, G, W = world()           # a dwarf's pull is no way round it
    trader(G, 109).civ_id = 1
    foe(G, 40)
    assert E.pull_instant(137)[0] is False and W.n == 0
    E, G, W = world()           # one of its merchants on it: as before, a person of ours
    trader(G, 108, race=HORSE).civ_id = 1
    foe(G, 5)
    shut(E)
    assert W.n == 0


@test("one of ours on the bridge beside the wagon for a while: it is still asked for every 10 ticks")
def _():
    E, G, W = world()
    trader(G, 109)
    f = foe(G, 20)
    shut(E)
    u = unit(G, 108, 149, 171)
    go(W, 25)
    u.pos.x = 150
    f.pos.x = 108 - 12
    go(W, 11)
    assert W.n == 1


@test("an enemy at the gate's mouth, far from its bridge: within 12 of the gate it goes up under any of the caravan")
def _():
    for race in (WAGON, HORSE):
        for away, n in ((12, 1), (30, 0)):
            E, G, W = world()
            trader(G, 108, race=race)
            foe(G, 100)
            E.distance_to = LUA.eval("function(n) return function() return n end end")(away)
            shut(E)
            assert W.n == n, (race, away)


@test("a hostile pack counts as the watcher counts it, though DF calls none of them a danger")
def _():
    for far, n in ((8, 1), (20, 0)):
        E, G, W = world()
        trader(G, 108)
        foe(G, 40)
        wolf = unit(G, 108 - far, 149, 171, own=False)
        E.wild_pack_ids = LUA.eval("function(id) return function() return {[id] = true}, 0 end end")(wolf.id)
        shut(E)
        assert W.n == n, far


@test("a danger that can't be read: no wait for a wagon")
def _():
    E, G, W = world()
    trader(G, 108)
    foe(G, 20)
    E.dfhack.units.isGreatDanger = LUA.eval("function() error('unread') end")
    shut(E)
    assert W.n == 1


@test("an enemy coming at another bridge of the same lever: a wagon on this one is waited for all the same")
def _():
    E, G, W = world()
    trader(G, 108)
    w = E.bridge_watch(G.blds[9])
    assert w.merchant and not w.coming
    assert E.caravan_holds(G.blds[9], w, True, True) == "a wagon on it"


@test("the enemy was at 12 before any wagon came: a dwarf's pull is not taken off for one that comes with him at 13")
def _():
    E, G, W = world()
    f = foe(G, 12)
    E.set_entrance(E.GATES.entrances[1], True)
    assert len(W.lever.jobs) == 1
    f.pos.x = 108 - 13
    x, path = walk_in(8)
    trader(G, x, path)
    go(W, 20)
    assert len(W.lever.jobs) == 1


@test("a wagon out again within the day has a day of its own")
def _():
    E, G, W = world()
    w = trader(G, 108)
    foe(G, 30)
    b = G.blds[9]
    for t in range(0, 600, 100):
        W.t = 1000 + t
        assert E.bridge_hold(b, True) == (True, "a wagon on it")
    w.pos.x = 140
    W.t = 2000
    E.bridge_hold(b, True)
    w.pos.x = 108
    for t in range(2190, 2900, 100):
        W.t = t
        assert E.bridge_hold(b, True) == (True, "a wagon on it"), t


@test("up a hill 13 levels over the gate the enemy is not 20 tiles off: no wagon holds it again")
def _():
    E, G, W = world()
    trader(G, 108)
    foe(G, 40)
    f = foe(G, 10)
    b = G.blds[9]
    E.distance_to = LUA.eval("function(e, p) return math.max(math.abs(p.x - 108), math.abs(p.z - 171)) end")
    f.pos.z = 171 + 12
    assert E.bridge_hold(b, True) is False
    f.pos.z = 171 + 13
    W.t += 300
    assert E.bridge_hold(b, True) is False


@test("the brain away: a bridge kept down for a wagon is not \"found open\", its gate not opened and shut at every look")
def _():
    E, G, W = world()
    trader(G, 108)
    f = foe(G, 40)
    E.GATES.brain_tick = 1
    E.brain_away = LUA.eval("function() return true end")
    E.citizens_outside = LUA.eval("function() return 0 end")
    E.now_tick_abs = LUA.eval("function(W) return function() return W.t end end")(W)
    said = LUA.eval("""function(E) local n = {n = 0} E.dfhack.gui = {showAnnouncement = function() n.n = n.n + 1 end}
        E.lead_distance = function() return 20, 5 end return n end""")(E)
    f.pos.x = 108 - 20
    for _i in range(5):
        E.check()
        go(W, 100)
    assert W.n == 0 and E.GATES.closed[1]
    assert not E.GATES.let_open and said.n == 1, (E.GATES.let_open, said.n)


@test("a great beast 100 tiles off and nobody near: the gate shuts, whatever of a caravan's is on it or stuck there")
def _():
    for race in (WAGON, HORSE):
        for civ in (99, 1):
            if race == HORSE and civ == 1:
                continue                # (a merchant of our own civ: one of ours, as before)
            E, G, W = world()
            trader(G, 108, race=race).civ_id = civ
            foe(G, 100, great=True)
            shut(E)
            assert W.n == 1, (race, civ)
    E, G, W = world()                   # it comes while they stand there
    trader(G, 108)
    shut(E)
    assert W.n == 0
    foe(G, 100, great=True)
    shut(E)
    assert W.n == 1
    E, G, W = world()                   # an army as far off is no reason
    trader(G, 108)
    foe(G, 100)
    shut(E)
    assert W.n == 0


@test("a danger far off that can't be read may be a great one: no hold; a creature unread with no danger about is none")
def _():
    E, G, W = world()
    trader(G, 108)
    foe(G, 100)
    E.dfhack.units.isGreatDanger = LUA.eval("function() error('unread') end")
    shut(E)
    assert W.n == 1
    E, G, W = world()
    trader(G, 108)
    E.visible_dangers = LUA.eval("function() return {}, 1 end")
    shut(E)
    assert W.n == 0
    E.visible_dangers = LUA.eval("function() error('not read') end")
    shut(E)
    assert W.n == 1


finish()
