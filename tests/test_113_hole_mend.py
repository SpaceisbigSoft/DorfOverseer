"""(0.113 hole) The hole of the fourth game (0.112, 25 Dec 2026, scene `breach`): the goblins dead on day 0.91, "the other
gates are still shut" till day 3.7, then a reinforced wall nobody hurried: open on day 10.9. Now: walled at once.

    python tests/test_113_hole_mend.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "brain"))
from defence_world import World  # noqa: E402
from harness import finish, test  # noqa: E402
import planner_defence as D  # noqa: E402

OUT, HALL = (10, 50, 100), (36, 46, 100)


def shut(w, now="shut"):
    w.W.gate = now
    w.W.changed()
    w.W.scan()


def look(w, n=1):
    for _ in range(n):
        w.W.BR.look()
        w.W.tick += 100


def hole():
    w = World()
    look(w)
    shut(w)
    w.W.foe(5, 30, 100)
    look(w, 2)
    w.W.set(20, 30, 44, 44, 100, "FLOOR")
    w.W.changed()
    look(w)
    w.W.foe()
    w.W.bars = 60                       # the fort of the fourth game had 140
    # what the drawn fort has no jobs for
    w.lua.globals().W = w.W
    w.lua.execute("""
        W.seen = {first = 0, unmark = 0, off = 0}
        W.BR.GAME.first = function(t) W.seen.first = W.seen.first + 1 return W.hold or 'nobody has come' end
        W.BR.GAME.unmark = function() W.seen.unmark = W.seen.unmark + 1 end
        W.BR.GAME.building = function(p) return W.hold == 'building' or W.busy ~= nil and W.busy(p) end
        W.BR.GAME.halted = function() return W.halt == true end
        W.BR.GAME.take_off = function(p)
            for i, o in ipairs(W.orders) do if o.x == p.x and o.y == p.y and o.z == p.z then table.remove(W.orders, i) W.seen.off = W.seen.off + 1 return true end end
        end
        local built = W.BR.GAME.standing
        W.BR.GAME.standing = function(p)
            local b = built(p)
            if b then return b end
            for _, o in ipairs(W.orders) do if o.x == p.x and o.y == p.y and o.z == p.z then return 'planned' end end
        end""")
    return w


@test("the gates still held shut by the watcher: the hole is walled at once, a plain wall, its job first, its mark gone")
def _():
    w = hole()
    old = w.act("defence_mend")
    assert old.get("waiting") and "gates" in old["error"], ("switched off: as before", old)
    r = w.act("defence_mend", fast=True)
    assert r["ok"] and r["walls"] == 1 and not r.get("reinforced"), r
    assert w.W.seen.first == 1 and w.W.seen.unmark == 1
    b = w.report()["breach"]["open"]
    assert b["fast"] is True and b["begun"] is True


@test("the wall stands: the game's own look sees it and the hole is off the list, no brain asked")
def _():
    w = hole()
    w.act("defence_mend", fast=True)
    look(w, 3)
    assert w.report()["breach"]["open"]["why"] == "nobody has come"
    w.W.work()
    look(w)
    b = w.report()["breach"]
    assert not b.get("open") and b["mended"], b
    assert w.group(*OUT) != w.group(*HALL)


@test("nobody came for a day: taken off and placed anew; not while a dwarf builds, nor with the fort halted")
def _():
    w = hole()
    w.act("defence_mend", fast=True)
    look(w, 14)
    b = w.report()["breach"]["open"]
    assert w.W.seen.off == 1 and b["late"] == 1 and len(list(w.W.orders.values())) == 1, b
    w = hole()
    w.act("defence_mend", fast=True)
    w.W.hold = "building"
    look(w, 30)
    assert w.W.seen.off == 0
    w = hole()
    w.act("defence_mend", fast=True)
    w.W.halt = True
    n = w.W.seen.first
    look(w, 30)
    assert w.W.seen.off == 0 and w.W.seen.first == n


@test("invaders again before it stands: nobody is sent, it goes on after them")
def _():
    w = hole()
    w.act("defence_mend", fast=True)
    look(w)
    n = w.W.seen.first
    w.W.foe(5, 30, 100)
    look(w, 3)
    assert w.W.seen.first == n and w.report()["breach"]["open"]
    w.W.foe()
    look(w)
    assert w.W.seen.first == n + 1


@test("the only way out is still never walled, whatever the haste")
def _():
    w = hole()
    w.W.set(21, 21, 50, 50, 100, "WALL")
    shut(w, "open")
    r = w.act("defence_mend", fast=True)
    assert r.get("given_up") and w.group(*OUT) == w.group(*HALL), r


@test("on the game's own fields: a suspended wall job let go and handed to the do-now ledger as `holes`; a built one is no job")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    got = lua.execute("""
        local src = ...
        local job = {id = 7, job_type = 3, flags = {suspend = true}}
        local b = {jobs = {job}, getType = function() return 5 end}
        local out = {}
        local env = setmetatable({reqscript = function(n)
                if n == 'ai-feat-donow' then return {want = function(c, jobs, o) out.class, out.n, out.whole = c, #jobs, o.whole end} end
                if n == 'ai-feat-marks' then return {clear_under = function(x) out.cleared = x == b end} end
                return {clear_smooth = function(x, y, z) out.smooth = x + y + z end} end,
            xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end,
            df = {building_type = {[5] = 'Construction'}, job_type = {[3] = 'ConstructBuilding'}},
            dfhack = {buildings = {findAtTile = function(p) return p.x == 1 and b or nil end, deconstruct = function() return true end},
                      job = {getWorker = function(j) return out.worker end}}}, {__index = _G})
        assert(load(src, 'breach', 't', env))()
        out.why = env.GAME.first({{x = 1, y = 1, z = 1}, {x = 2, y = 1, z = 1}})
        out.suspend = job.flags.suspend
        out.worker = {}
        out.why2 = env.GAME.first({{x = 1, y = 1, z = 1}})
        env.GAME.unmark({x = 1, y = 1, z = 1})
        out.off, out.none = env.GAME.take_off({x = 1, y = 1, z = 1}), env.GAME.take_off({x = 2, y = 1, z = 1})
        out.busy = env.GAME.building({x = 1, y = 1, z = 1})
        env.dfhack.buildings.deconstruct = function() return false end
        out.still = env.GAME.take_off({x = 1, y = 1, z = 1})
        return out""", (ROOT / "lua" / "ai-defence-breach.lua").read_text(encoding="utf-8"))
    assert (got["class"], got.n, got.whole, got.why, got.why2, got.suspend) == ("holes", 1, True, "suspended", "building", False)
    assert got.cleared is True and got.smooth == 3 and got.off is True and got.none is False
    assert got.busy is True and got.still is False, "a refusal of the game is no wall taken off"
    assert "holes   = {rank = 2.5" in (ROOT / "lua" / "ai-feat-donow.lua").read_text(encoding="utf-8")


class Ctx:
    def __init__(self, now=10000, **kw):
        self.cfg, self.now = {**D.DEFENCE_CONFIG, **kw} if hasattr(D, "DEFENCE_CONFIG") else {**D.CONFIG, **kw}, now
        self.memory = type("M", (), {"ext": {}})()


@test("the brain asks once, a stray beast about or not; then the game's side has it, and after a day the note says why")
def _():
    s = {"others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 1},
         "defence": {"breach": {"open": {"x": 117, "y": 135, "z": 166, "tick": 5, "tiles": 1}}}}

    def ask(**kw):
        got, notes = [], []
        D.breach_rule(s, Ctx(**kw), got, notes)
        return [p.action for p in got], notes
    assert ask()[0] == [{"type": "defence_mend", "fast": True}]
    assert ask(defence_mend_fast_on=False)[0] == []
    s["civ_alert"] = True
    assert ask()[0] == []
    del s["civ_alert"]
    s["defence"]["breach"]["open"].update(begun=True, fast=True, placed=9900)
    assert ask() == ([], [])
    s["defence"]["breach"]["open"].update(late=1, why="nobody has come")
    acts, notes = ask()
    assert acts == [] and "nobody has come" in notes[0]


@test("(review) two tiles, one in a mason's hands: only the other is placed anew; a tile that takes no wall is given up, not asked for ever")
def _():
    def two():
        w = hole()
        w.lua.execute("""
            local d = W.BR.GAME.load()
            local o = d.open.tiles[1]
            W.one, W.two = {x = o.x, y = o.y, z = o.z}, {x = o.x, y = o.y + 40, z = o.z}
            d.open = {x = o.x, y = o.y, z = o.z, tick = d.open.tick, tiles = {W.one, W.two}, begun = true, fast = true, placed = W.tick, why = 'nobody has come'}
            W.BR.GAME.save(d)
            W.orders = {{x = W.one.x, y = W.one.y, z = W.one.z}}
            W.stand, W.asked = {}, 0
            W.BR.GAME.standing = function(p) for _, q in ipairs(W.orders) do if q.x == p.x and q.y == p.y then return 'planned' end end end
            W.BR.GAME.wall = function(p) W.asked = W.asked + 1 if W.nowall then return false end table.insert(W.orders, {x = p.x, y = p.y, z = p.z}) return true end
            W.off = {}
            local off = W.BR.GAME.take_off
            W.BR.GAME.take_off = function(p) table.insert(W.off, p.y) return off(p) end
            W.busy = function(p) return p.y == W.two.y end""")
        return w
    w = two()
    look(w, 16)
    assert list(w.W.off.values()) == [w.W.one.y], list(w.W.off.values())
    w = two()
    w.W.nowall = True
    look(w, 6)
    assert w.report()["breach"]["open"], "not at the first refusals"
    look(w, 10)
    assert not w.report()["breach"].get("open") and w.W.asked <= 12, w.W.asked


if __name__ == "__main__":
    finish()
