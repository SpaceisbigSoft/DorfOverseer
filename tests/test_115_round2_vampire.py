"""(0.115, second review) Nobody else stays behind the vampire's wall; one in a cell for the moon is made over to his own; berserk
and hungry he is fed; no wall read as shut that could not be read; cells enough beside nine cursed; no office for him.

    python tests/test_115_round2_vampire.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
import test_112_cell_shut as C  # noqa: E402
import test_115_vampwall_cells as V  # noqa: E402

CAT = ("F.GAME.occupied = function() return false end for _, v in pairs(F.load_state().vaults) do "
       "G.unit(20 + #G.units, 'Cat', 30, {guest = true}).pos = {x = v.x, y = v.y, z = v.z} end")


def in_cells(g):
    """Whoever stands in a vault with its wall up."""
    out = []
    for v in g.state().vaults.values():
        if g.F.GAME.shape(v.door.x, v.door.y, v.z) == "WALL":
            out += [u.name for u in g.G.cit.values() if (u.pos.x, u.pos.y, u.pos.z) == (v.x, v.y, v.z)]
    return out


def used(g):
    """The cell the failed move went to: the nearest one."""
    return min(g.state().vaults.values(), key=lambda v: (abs(v.x - 30), v.y))


@test("fight 4: somebody stood in it: he is out, and so is the other one; the watcher sees an animal too")
def _():
    g, him = V.world(cell=False)
    g.run(68000)
    g.x(CAT)
    v = used(g)
    got = g.E.L.wall_in(him)
    assert got[0] is None and "somebody else" in got[1] and not g.held(9), got
    there = [u.name for u in g.G.cit.values() if (u.pos.x, u.pos.y) == (v.x, v.y)]
    assert there == [], (there, g.log())
    g.run(68600)
    assert in_cells(g) == [], g.log()


@test("fight 4: neither can be moved: the wall comes down, and his going out is tried again until it works")
def _():
    g, him = V.world(cell=False)
    g.run(68000)
    g.x(CAT)
    v = used(g)
    g.x("G.refuse = function(u, p) return p.y == 50 end")          # nobody comes out to the corridor
    got = g.E.L.wall_in(him)
    assert got[0] is None and v.phase == "open" and g.G.removals >= 1, g.log()
    assert g.state().inside["9"].out and g.E.L.wall_in(him)[0] is None
    g.x("G.refuse = nil")
    g.run(68600)
    assert g.state().inside["9"] is None and him.pos.y == 50 and not g.held(9), g.log()


@test("fight 6: in a cell for the moon already: made over to his own, no job, no squad, no time limit; a baby in there is put out")
def _():
    g, him = V.world(cell=False)
    g.run(68000)
    g.x("""G.unit(12, 'Baby', 30, {baby = true, carried = 9, relationship_ids = {Mother = 9}})
        local d = F.load_state() local key = next(d.vaults)
        assert(F.enter(d, '9', G.cit[9], key, {G.cit[12]}, F.GAME.tick())) G.cit[12].carried = nil
        G.cit[9].military.squad_id = -1 G.cit[9].dropped = nil""")
    key = g.state().inside["9"].key
    assert g.held(9) and sorted(in_cells(g)) == ["Baby", "Inod"] and g.state().inside["9"].mad is None
    assert g.E.L.wall_in(him) == key
    r = g.state().inside["9"]
    assert r.mad == "vampire" and len(r.babies) == 0 and in_cells(g) == ["Inod"] and him.dropped is True, dict(r)
    g.run(68000 + 2 * 31015)
    assert g.held(9) and not g.log("out")


@test("fight 6: berserk when she was shut in with her baby: the baby does not stay")
def _():
    g, him = V.world(known=False, cell=False)
    g.run(68000)
    g.x("""G.unit(12, 'Baby', 30, {baby = true, carried = 9, relationship_ids = {Mother = 9}})
        local d = F.load_state() local key = next(d.vaults)
        assert(F.enter(d, '9', G.cit[9], key, {G.cit[12]}, F.GAME.tick())) G.cit[12].carried = nil
        G.cit[9].mood = 7 F.GAME.mad = function() return {G.cit[9]} end F.mad_look()""")
    assert g.held(9) and in_cells(g) == ["Inod"], g.log()


@test("fight 7: berserk behind his wall and hungry: he stays in, fed; never let out, never a vampire's wall again")
def _():
    g, him = V.world()
    g.run(68000)
    assert g.held(9)
    him.mood = 7
    him.counters2.thirst_timer = 41000
    g.run(68300)
    assert g.held(9) and him.counters2.thirst_timer == 0 and g.E.L.hungered(9) is True, g.log()
    assert g.state().inside["9"].mad is True
    assert g.E.L.wall_out(him) is False and g.held(9), "the killers' record going lets out no berserk"
    him.counters2.hunger_timer = 61000
    g.run(100000)
    assert g.held(9) and him.counters2.hunger_timer == 0 and g.state().inside["9"].mad is True


@test("a wall that can't be read is no reason to move him, nor a word that it is shut")
def _():
    g, him = V.world()
    g.run(68000)
    assert g.E.L.in_wall(him) is True
    g.G.unread = True
    assert g.E.L.in_wall(him) is None and g.F.holds(9, him) is False
    assert g.E.L.wall_in(him)[0] is None and g.state().inside["9"].mad == "vampire"
    _l, env, w, u, _doors, ask, cell = C.jail(wall="vault:128,158,169")
    ask()
    assert cell()["kind"] == "vault" and cell()["shut"] is True
    w.in_wall = None
    assert "shut" not in cell()
    w.key, w.out = None, None
    ask()
    assert cell()["kind"] == "vault" and w.out is None


@test("fight 3, brain: a berserk one counts as shut away only when the wall was read as shut; his cell is kept meanwhile")
def _():
    from planner_military_weres import berserk_unseen, loose_berserk
    from planner_lurkers import walled_ids
    cell = {"unit_id": 1, "locked": True, "kind": "vault", "shut": True}
    s = {"hazards": {"berserk": [{"id": 1}]}, "tantrums": {"berserk": 1}, "killers": {"cells": [cell]}}
    assert loose_berserk(s) == [] and berserk_unseen(s) == 0
    del cell["shut"]
    assert len(loose_berserk(s)) == 1 and berserk_unseen(s) == 1 and walled_ids(s) == {1}


@test("fight 12: nine cursed and one vampire: as many cells asked for as the way in wants")
def _():
    g, _him = V.world(want=0, cell=False)
    g.x("for i = 101, 109 do G.unit(i, 'C' .. i, 15 + i % 9, {cursed = true}) end "
        "local old = F.build F.build = function(d, l, want, ...) G.want = want return old(d, l, want, ...) end")
    g.run(60400)
    assert g.G.want - 1 >= g.F.for_cursed(g.state(), 9) and g.G.want >= 10, g.G.want


@test("people 1: one walled in is held for every rule that asks, his record with the killers lost or not")
def _():
    lua, env, _w, _u, _doors, _ask, _cell = C.jail()
    lua.execute("local L = ... L.walled_ids = function() return {[77] = true} end", env.reqscript("ai-lurkers"))
    assert dict(env.held_ids()).get(77) is True


@test("people 1: an office that could not be taken off him the day he went in goes at a later look")
def _():
    lua, env, _w, _u, _doors, ask, cell = C.jail(wall="vault:128,158,169")
    ask()
    assert cell()["kind"] == "vault"
    lua.execute("""local env = ... local L = env.reqscript('ai-lurkers')
        L.walls_on, L.walled, L.walled_ids = function() return true end, function() return true end, function() return {[3] = true} end
        env.offices_off = function(u) env.off = u.id end""", env)
    env.to_walls(5)
    assert env.off == 3


if __name__ == "__main__":
    finish()
