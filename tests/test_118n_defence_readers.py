"""(0.118 mend 2, defence) What the outside readers found true in the mended 0.118: one test for each finding mended.

    python3 tests/test_118n_defence_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import test_113_hole_mend as H  # noqa: E402
import test_112_cell_shut as C  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402


def rig(name: str) -> SimpleNamespace:
    """Another test file without its tests' last line, a bare finish() that would end this run."""
    f = ROOT / f"tests/{name}.py"
    space = {"__name__": name, "__file__": str(f)}
    exec(compile(f.read_text(encoding="utf-8").rsplit("\nfinish()", 1)[0], str(f), "exec"), space)  # noqa: S102
    return SimpleNamespace(**space)


GW = rig("test_118_gates_whole")
REFUSE = "function(b, on) if not on then return false, false end b.door_flags.forbidden = true return true, true end"


def orders(w):
    return len(list(w.W.orders.values()))


@test("hole: the other way out goes while a dwarf has the last wall in hand: it comes off all the same")
def _():
    for gone in ("'held'", "nil"):
        w = H.hole()
        assert w.act("defence_mend", fast=True)["ok"]
        H.look(w, 2)
        w.W.hold = "building"
        w.lua.execute(f"W.BR.GAME.way_out = function() return {gone} end")
        H.look(w, 8)
        assert orders(w) == 0, gone


@test("hole: held, and the wall would not come off: it is asked again at the next look, not half a day later")
def _():
    w = H.hole()
    assert w.act("defence_mend", fast=True)["ok"]
    H.look(w, 2)
    w.lua.execute("W.BR.GAME.way_out = function() return 'held' end W.asked = 0 W.BR.GAME.take_off = function() W.asked = W.asked + 1 return false end")
    H.look(w, 9)
    assert w.W.asked >= 3, w.W.asked


@test("hole: held with one tile bare: the wall ordered on the other tile comes off too")
def _():
    w = H.hole()
    assert w.act("defence_mend", fast=True)["ok"]
    H.look(w, 1)
    w.lua.execute("""local d = W.BR.GAME.load() local p = d.open.tiles[1]
                     table.insert(d.open.tiles, {x = 25, y = p.y, z = p.z}) W.BR.GAME.save(d)
                     W.BR.GAME.way_out = function() return 'held' end""")
    assert orders(w) == 1
    H.look(w, 1)
    assert orders(w) == 0


@test("hole: a new siege, every way in mapped by the old hole: what is cut elsewhere is still seen")
def _():
    w = H.hole()
    H.look(w, 1)
    w.lua.execute("""local old = W.BR.GAME.ways
                     W.BR.GAME.ways = function() local r = old() local out = {}
                         for _, s in ipairs(r.spots) do if s.y >= 44 and s.y <= 46 or s.y >= 54 then out[#out + 1] = s end end
                         W.spots = #out r.spots = out return r end
                     W.BR.GAME.cuts = function() return {{x = 20, y = 56, z = 100}} end
                     W.BR.GAME.solid = function(p) return W.raw(p.x, p.y, p.z).shape == 'WALL' end""")
    w.W.foe(5, 30, 100)
    H.look(w, 2)
    assert w.W.spots == 1 and w.report()["breach"]["known"] == 0, (w.W.spots, w.report()["breach"])
    w.W.set(20, 30, 56, 56, 100, "FLOOR")
    w.W.changed()
    H.look(w, 15)
    b = w.report()["breach"]
    assert b["open"]["y"] == 44 and b["open"].get("more") == 1, b


@test("the watcher fails, a gate still opening: a close that breaks off keeps the word that it was opening")
def _():
    E, G = GW.B0["bridge_rig"]()
    t = GW.B0["LUA"].table_from
    G.units[1] = GW.B0["unit"](G, 100, 149, 171, own=False, danger=True) or G.units[1]
    e = E.GATES.entrances[1]
    e.outer = t({})
    G.blds[9].gate_flags.raised = True
    E.GATES.closed, E.GATES.opening = t({e.id: True}), t({e.id: True})
    piece = E.ai_piece
    E.ai_piece = GW.B0["LUA"].eval("function() error('unread') end")
    E.close_threatened_gates(False)
    E.ai_piece = piece
    assert E.GATES.opening[e.id], "forgotten: its pull lowers the bridge and nobody looks"
    E.close_threatened_gates(False)
    assert not E.GATES.opening[e.id] and E.GATES.closed[e.id]


@test("cells: wanted no more and the door will not be unlocked: not told as released, and fed in that very call")
def _():
    need_lua()
    lua, env, w = K.world()
    u, d = K.locked_in(lua, env, w)
    U = env.reqscript("ai-util")
    old, U.lock_door = U.lock_door, lua.eval(REFUSE)
    u.counters2.thirst_timer = 46000
    r = K.cell(lua, env, [])
    assert not r.get("released") and "unlock" in str(r.get("error")), r
    assert u.counters2.thirst_timer == 0 and d.door_flags.forbidden
    U.lock_door = old
    assert K.cell(lua, env, [])["released"] == ["Dent"] and not d.door_flags.forbidden


@test("cells: a vampire gone behind his wall while his old door is held by another: the old room's burrow is given back")
def _():
    lua, env, w, u, _doors, ask, cell = C.jail()
    ask(), ask(), ask()
    cleared = []
    B = env.dfhack.burrows
    old = B.clearTiles
    B.clearTiles = lambda b: (cleared.append(str(b.name)), old(b))[1]
    env.reqscript("ai-util").lock_door = lua.eval(REFUSE)
    w.key = "vault:128,158,169"
    ask()
    assert cell()["kind"] == "vault" and cleared, cleared


@test("journal: six throwers with news push the defence's audit out of nothing")
def _():
    import features.f_defence as FD
    keep = FD._a.note_audit, FD._c.note, FD._a.audit_journal, FD._a.thrower_journal
    try:
        FD._a.note_audit = FD._c.note = lambda *a: None
        FD._a.audit_journal = lambda *a: [{"kind": "defence_audit"}]
        FD._a.thrower_journal = lambda *a: [{"kind": "thrower", "id": i} for i in range(8)]
        m = SimpleNamespace(ext={})
        FD._note({}, m, {})
        assert "defence_audit" in [r["kind"] for r in FD._journal({}, m)]
    finally:
        FD._a.note_audit, FD._c.note, FD._a.audit_journal, FD._a.thrower_journal = keep


if __name__ == "__main__":
    finish()
