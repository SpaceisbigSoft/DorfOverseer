"""(0.115, the last reading of the second round's mends) A way in gated since is asked for again; dry ground that is flooded and a
floor that opens over a shaft make the beast's walk be looked at anew; each crossing has a clock of its own; a load in a hauler's
hands is not taken off the fort's share twice; the first dug step never opens the cavern; a hatch over the fort's own ground is
known harmless; berserk since, behind his wall: kept.

    python tests/test_115_last_reading.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import scenario_staging as SS  # noqa: E402

DAY = 1200


@test("a line: the way in with no gate yet gets one: it is asked about, and the scene can be played")
def _():
    class Slot:
        ways, ungated = [{"at": "1,2,3", "ai": True}], 1

        def ask(self, _op, args, **_q):
            if "at" in args:
                return {"ok": True, "rows": [{"ok": args["at"] == "9,9,9", "why": "a stair"}]}
            return {"ok": True, "ways": self.ways, "ungated": self.ungated}
    slot, t = Slot(), [0.0]
    c = SS.Check(slot, ["line"], {}, lambda: t[0], lambda n: t.__setitem__(0, t[0] + n), lambda *_: None)
    for _i in range(4):
        said = c.ask_sites("line")
    assert said[0] == "refused", said
    slot.ways, slot.ungated = slot.ways + [{"at": "9,9,9", "ai": True}], 0
    asked = []
    c.row_says = lambda kind, at, found: (asked.append(at), ("looking", ""))[1]
    for _i in range(4):
        c.ask_sites("line")
    assert "9,9,9" in asked, asked


@test("reach: a dry pit beside the lake is flooded; the bridge over a shaft is raised: looked at anew at once")
def _():
    need_lua()
    S = borrow("test_115_staging_scenes")
    w = S["lake"]()
    w.set(31, 31, 10, "EMPTY", False, 0)
    w.set(32, 40, 10, "FLOOR", False, 1)
    assert w.reach(20, 3, 9) is False
    w.set(31, 31, 10, "EMPTY", True, 0)
    w.t = 100
    assert w.reach(20, 3, 9) is True
    w = S["lake"]()
    w.set(5, 5, 11, "EMPTY", False, 0, "Floored")
    w.set(6, 6, 11, "FLOOR", False, 1)
    assert w.reach(20, 3, 9, True) is False
    w.set(5, 5, 11, "EMPTY", False, 0, "None")
    w.t = 100
    assert w.reach(20, 3, 9, True) is True


@test("one who hauls back and forth over the bridge all day: each walk over it holds the gate")
def _():
    need_lua()
    B = borrow("test_115_round2_bridges")
    E, G, W = B["world"]()
    u = B["unit"](G, 99, 149, 171, dest=(108, 149, 171))
    for i in range(12):
        for x in (100, 103, 106):
            u.pos.x = x
            assert B["held"](E) is True, (i, x)
            W.t += 50
        u.pos.x = 108
        assert B["held"](E) is True
        W.t += 50


@test("(lua) a well whose one rock step comes before two that open the cavern: refused")
def _():
    s = (ROOT / "lua/ai-far-rescue.lua").read_text(encoding="utf-8")
    assert "if #blind == 1 then return nil, 'no step to bring the miner in with" in s
    assert "\n    table.insert(rest, 1, table.remove(blind))" in s


@test("(lua) a hatch over the fort's own ground: round, and known harmless")
def _():
    need_lua()
    M = borrow("test_115_mend_caverns")
    w = M["SR"].world()
    w.G.door(77, 15, 21, "Hatch")
    w.G.tiles["15,21,5"] = "STAIR_DOWN"
    w.G.tiles["15,21,4"] = "FLOOR"
    real = w.F.GAME.group
    w.F.GAME.group = lambda x, y, z: real(x, y, 5) if (x, y, z) != (15, 21, 4) else real(14, 21, 5) or 1
    w.seal([77])
    w.F.found_open(77)
    for _i in range(3):
        r = w.look()[0]
        w.G.t += 400
    assert r["state"] == "round" and r["known"] is True, r


@test("(lua) a vampire gone berserk behind his wall, off the killers' record: he stays, on record as berserk")
def _():
    need_lua()
    V = borrow("test_115_vampwall_cells")
    g, him = V["world"]()
    g.run(68000)
    assert g.held(9) and g.state().inside["9"].mad == "vampire"
    him.mood = 7
    assert g.E.L.wall_out(him) is False and g.held(9) and g.state().inside["9"].mad is True, g.log()
    him.mood = -1


@test("(lua) loads picked up are off the fort's piles already: not taken off its share again, the links stay")
def _():
    need_lua()
    H = borrow("test_115_refloads_hands")
    f = H["crew"]()
    f.fill()
    lie = f.lua.eval("""function(W, b, held)
        W.A.dfhack.items.getHolderUnit = function() return held and {} or nil end
        local h = W.A.FILL.heading(b, 'DRINK')
        return h.units, h.lie end""")
    units, there = lie(f.W, f.d, False)
    assert units == there > 0, (units, there)
    assert lie(f.W, f.d, True) == (units, 0)
    s = (ROOT / "lua/ai-defence-audit.lua").read_text(encoding="utf-8")
    assert s.count("h.lie") == 3 and "keep, h.units" not in s


@test("a small squad: the big one has one place only: into the small one with room")
def _():
    L = borrow("test_111_soldiers_life")
    m = L["mem"]()
    men = {192: 10, 201: 2, 214: 9, 215: 2}
    m.squads_made = list(men)
    L["run"](L["L"].merge_rule, L["fort"](0, men), m)
    got = L["run"](L["L"].merge_rule, L["fort"](6, men), m)[0]
    assert got and {214, 215, 201} >= set(got[0].action["into"]) != {214}, got


if __name__ == "__main__":
    finish(__file__)
