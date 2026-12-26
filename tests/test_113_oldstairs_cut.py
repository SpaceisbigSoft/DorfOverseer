"""0.113: the ways out of a cavern that 0.112 left open: old rescue stairs, new ones with no rock beside the well, wells given
up in a hall. Their stairs are cut at the top step, on the fort's level, and floored over; nobody of ours is left below.

    python tests/test_113_oldstairs_cut.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, need_lua, test  # noqa: E402

import test_106_caverns as C6  # noqa: E402
import test_112_apart as A  # noqa: E402

A.NAMES = (*A.NAMES, "ai-stair-cut")
TOP, SHAFT = "134,131,166", "135,131,166"
YEAR = 403200


class Well(A.Well):
    """B's well 18 with its old rescue stair (its own column made longer), a gallery to its top step, a landing beyond the shaft."""

    def __init__(self, phase="done", hall=False, old=True, **kw):
        super().__init__(gallery=not hall, phase=phase, **kw)
        w, L = self.w, self.L
        w.C.set_switches(C6.T(L, {"cut": True}), False)       # (on trial: off as shipped)
        self.cut = w.stub and L.eval("function(w) return w.C and w end")(w) and self.mod("ai-stair-cut")
        w.now = 260 * YEAR
        self.tile(134, 131, 166, "STAIR_DOWN", 1)
        self.tile(135, 131, 166, "EMPTY", 0)
        self.tile(135, 130, 166, "FLOOR", 1)                        # (the landing: reached over the top step)
        if hall:
            for x in range(128, 142):
                for y in range(125, 138):
                    if (x, y) not in ((134, 131), (135, 131)):
                        self.tile(x, y, 166, "FLOOR", 1)
        if old:
            for z in range(138, 144):
                self.tile(134, 131, z, "STAIR_UPDOWN", 5)
            self.tile(134, 131, 137, "STAIR_UP", 5)
            for z in range(138, 143):
                self.tile(135, 131, z, "EMPTY", 0, True)
            w.list[1].rescue = C6.T(L, {"cells": [{"x": 134, "y": 131, "z": z} for z in range(143, 136, -1)], "tick": 5,
                                        "hatch": {"x": 134, "y": 131, "z": 143}})
            w.bld["134,131,143"] = C6.T(L, {"type": "Hatch", "id": 9, "built": True, "locked": True})
        w.list[2] = C6.T(L, {"id": 51, "kind": "well", "phase": "done"})
        w.unmarked = C6.T(L, [])
        self.cut.UNMARK_FN = L.eval("function(w) return function(c) w.unmarked[#w.unmarked + 1] = w.k(c.x, c.y, c.z) "
                                    "w.tiles[w.k(c.x, c.y, c.z)].designated = nil end end")(w)
        self.cut.DECONSTRUCT_FN = L.eval("function(w) return function(c) w.bld[w.k(c.x, c.y, c.z)] = nil return true end end")(w)
        w.texts = C6.T(L, [])
        L.execute("""local W = ...
          local old = W.B.quickfort_apply
          W.B.quickfort_apply = function(mode, cells, z, x, y, cmd, dry)
              if mode == 'build' and dry ~= true then W.texts[#W.texts + 1] = cells[1].text .. ' ' .. W.k(x, y, z) end
              return old(mode, cells, z, x, y, cmd, dry)
          end""", w)

    def mod(self, name):
        return self.w.req(name)

    def step(self):
        """The cut's own step (the walls at the foot are asked after it, as ever)."""
        r = self.cut.step(self.data(), False)
        return r and r.stage

    def beat(self):
        self.w.F.watch(self.data())

    def built(self, key, shape):
        x, y, z = (int(v) for v in key.split(","))
        self.w.bld[key] = None
        self.tile(x, y, z, shape, 1, material="CONSTRUCTION")

    def channelled(self):
        self.tile(134, 131, 166, "EMPTY", 0)

    def floored(self):
        """The whole cut, nobody about."""
        assert self.step() == "cut_cut"
        self.channelled()
        self.beat()
        self.built(TOP, "FLOOR")
        self.beat()

    def row(self):
        return next(dict(r) for r in self.w.F.report(self.data()).values() if r.kind == "top")

    def last(self):
        return list(self.w.texts.values())[-1:]


C6.WORLD = C6.WORLD.replace("W.WS, W.F, W.C, W.stub = WS, F, C, stub", "W.WS, W.F, W.C, W.stub, W.req = WS, F, C, stub, env.reqscript")


@test("(lua) B's old stair: its well's top step channelled from the fort's level, then a floor over it; a great beast in another cavern "
      "and the seal hold nothing back (nothing is opened)")
def _():
    f = Well()
    f.at(("Urist", 100, 100, 166))
    f.w.beasts = C6.T(f.L, [{"name": "Alu", "cavern": True, "x": 278, "y": 262, "z": 117}])
    f.w.sealed = C6.T(f.L, {"all caverns": {"ids": []}})
    assert f.row()["due"] == "cut" and "feet" in list(f.w.WS.report().todo.values())
    assert f.w.F.step(f.data(), False).stage == "cut_cut", "by the wells' own step"
    assert [(g.x, g.y, g.z, g.key[0]) for g in f.w.digs.values()] == [(134, 131, 166, "h")] and not f.last()
    assert f.step() is None and f.w.F.active()
    f.channelled()
    f.beat()
    assert f.last() == [f"Cf {TOP}"]
    f.built(TOP, "FLOOR")
    f.beat()
    r = f.row()
    assert r["closed"] is True and r["left"] == "shaft" and f.step() is None and not f.w.F.active(), r


@test("(lua) nobody left below: on the step, on the stairs, in the shaft, stranded in the cavern: it waits; one who walks home another way "
      "holds nothing back; one with the stair's hatch open does")
def _():
    f = Well()
    f.w.groups["130,140,137"] = 1                                    # (out by the cavern way: the fort's own walk)
    for who in (("Likot, Dwarven Child", 134, 131, 166), ("Dodok", 134, 131, 150), ("Onul", 135, 131, 150), ("Fikod", 134, 131, 139),
                ("Stinthad", 121, 144, 137)):
        f.at(who)
        assert f.step() is None and who[0] in f.row()["why"], (who, f.row())
    f.at(("Mosus, Hunter", 130, 140, 137))
    f.w.bld["134,131,143"].locked = False
    assert f.step() is None
    f.w.bld["134,131,143"].locked = True
    assert f.step() == "cut_cut"


@test("(lua) somebody goes down after the look: the mark comes off; under the hole or the floor: a stair down at once, and floored again "
      "after they are up")
def _():
    f = Well()
    f.at()
    assert f.step() == "cut_cut"
    f.tile(134, 131, 166, "STAIR_DOWN", 1, designated=True)
    f.at(("Likot", 134, 131, 160))
    f.beat()
    assert list(f.w.unmarked.values()) == [TOP] and not f.w.F.active()       # (the step is as it was: nothing of ours left to watch)
    f.at()
    assert f.step() == "cut_cut"
    f.channelled()
    f.at(("Momuz, miner", 134, 131, 165))                            # (fell one step)
    f.beat()
    assert f.last() == [f"Cd {TOP}"], f.last()
    f.built(TOP, "STAIR_DOWN")
    f.beat()
    assert f.step() is None
    f.at()
    assert f.step() is None, "not at once"
    f.w.now += 4 * 1200
    assert f.step() == "cut_unstair" and list(f.w.removed.values()) == [TOP]
    f.channelled()
    f.beat()
    assert f.last() == [f"Cf {TOP}"]
    f.at(("Momuz, mason", 134, 131, 165))                            # (under a floor only planned: the plan goes, a stair instead)
    f.beat()
    f.beat()
    assert f.last() == [f"Cd {TOP}"], f.last()


@test("(lua) stranded months later: the rescue opens the top first, then digs or unlocks as ever; the hole is floored with the switch off too")
def _():
    f = Well()
    f.at()
    f.floored()
    f.w.now += 100 * 1200
    f.at(("Stinthad", 131, 135, 137))
    r = f.w.WS.rescue(131, 135, 137, 18, False)
    assert r.ok and f.last() == [f"Cd {TOP}"], dict(r)
    r = f.w.WS.rescue(131, 135, 137, 18, False)
    assert not r.ok and r.digging
    f.built(TOP, "STAIR_DOWN")
    r = f.w.WS.rescue(131, 135, 137, 18, False)
    assert r.ok and r.unlocked == 1, dict(r)
    f.beat()
    f.w.now += 10 * 1200
    assert f.step() is None, "he is still below"
    g = Well()
    g.at()
    assert g.step() == "cut_cut"
    g.channelled()
    g.w.C.set_switches(C6.T(g.L, {"cut": False}), False)
    g.beat()
    assert g.last() == [f"Cf {TOP}"]


@test("(lua) not begun: a danger near, no stone, the gate still being built, the fort's only well reached over that step; switched off")
def _():
    f = Well()
    f.at()
    f.w.dangers = C6.T(f.L, [{"id": 3, "name": "a troll", "x": 130, "y": 131, "z": 166}])
    assert f.step() is None
    f.w.dangers = C6.T(f.L, [])
    f.w.stones = 1
    assert f.step() is None
    f.w.stones = 30
    f.w.list[1].gate_state = "building"
    assert f.step() is None
    f.w.list[1].gate_state = "open"
    f.w.list[2] = None
    assert f.step() is None and "only well" in f.row()["why"], f.row()
    f.tile(134, 130, 166, "FLOOR", 1)                                # (a way round the step to the landing)
    assert f.row()["due"] == "cut"
    f.w.C.set_switches(C6.T(f.L, {"cut": False}), False)
    assert f.step() is None and not [r for r in f.w.F.report(f.data()).values() if r.kind == "top"]


@test("(lua) its shaft gate lost later: a stair down again for the mender, never with a danger about")
def _():
    f = Well()
    f.at()
    f.floored()
    f.w.list[1].gate_state = "no_hatch"
    f.w.beasts = C6.T(f.L, [{"name": "Smoxspu"}])
    assert f.step() is None and "gate is lost" in f.row()["why"]
    f.w.beasts = C6.T(f.L, [])
    assert f.step() == "cut_stair" and f.last() == [f"Cd {TOP}"]
    f.built(TOP, "STAIR_DOWN")
    f.w.now += 10 * 1200
    assert f.step() is None
    f.w.list[1].gate_state = "open"
    assert f.step() == "cut_unstair"


@test("(lua) a well given up in a hall: a floor over its shaft first, then its stairs; its hatch comes off only with caverns_cut_lids_on; "
      "both shut: no way in any more. One lately given up is left to be taken up again")
def _():
    f = Well(phase="cancelled", hall=True, old=False)
    f.at()
    f.w.list[1].cancelled_tick = f.w.now - 1200
    assert f.step() is None
    f.w.now += 90 * 1200
    f.w.list[1].fort_door = C6.T(f.L, {"x": 134, "y": 131, "z": 166, "kind": "hatch"})
    f.w.bld[TOP] = C6.T(f.L, {"type": "Hatch", "id": 955, "built": True, "locked": True})
    assert f.step() == "cut_cap" and f.last() == [f"Cf {SHAFT}"]
    f.built(SHAFT, "FLOOR")
    assert f.step() is None and "caverns_cut_lids_on" in f.row()["why"] and not f.cut.closed(f.w.list[1])
    assert len(f.w.WS.fort_doors(f.data())) == 1
    f.w.C.set_switches(C6.T(f.L, {"cut": True, "cutlids": True}), False)
    f.w.beasts = C6.T(f.L, [{"name": "Alu"}])
    assert f.step() is None
    f.w.beasts = C6.T(f.L, [])
    assert f.step() == "cut_lid"
    f.floored()
    assert f.row()["closed"] and f.cut.closed(f.w.list[1]) is True and len(f.w.WS.fort_doors(f.data())) == 0


@test("(lua) left alone: a stair with its own wall in rock (0.112), a well with no rescue stair, one walled whole at the foot")
def _():
    f = Well(old=False)
    f.at()
    assert f.step() is None and not [r for r in f.w.F.report(f.data()).values() if r.kind == "top"]
    f = Well()
    f.at()
    f.w.list[1].rescue.plug = C6.T(f.L, {"x": 133, "y": 131, "z": 143})
    assert not [r for r in f.w.F.report(f.data()).values() if r.kind == "top"]


@test("(lua) the seal's record forgets a well that has no way in any more (A's 51, B's 62: given up before their shafts were open), "
      "keeps those that have, and a stair or a way beside them")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-threats-survey.lua").read_text(encoding="utf-8")
    a = src.index("function prune_well_rows")
    L.execute(src[a:src.index("\nend\n", a) + 5])
    rows = {"a": {"kind": "well", "source": "cavern well 51"}, "b": {"kind": "well", "source": "cavern well 32"},
            "c": {"kind": "gate", "source": "cavern well 51 door"}, "d": {"kind": "gate", "source": "cavern way door"}}
    d = C6.T(L, {"openings": rows})
    assert L.globals().prune_well_rows(d, C6.T(L, {"b": True}), "well") == 1
    assert sorted(d.openings.keys()) == ["b", "c", "d"]
    assert L.globals().prune_well_rows(d, C6.T(L, {}), "gate") == 1 and sorted(d.openings.keys()) == ["b", "d"]


@test("the tool lists every way of a fort: B's two old stairs, E's two, C's one and D's one; no shaft that was never open")
def _():
    import json

    import cavern_doors as D
    five = json.loads((ROOT / "tests/fixtures/f106/caverns.json").read_text(encoding="utf-8"))
    old = {k: [(r["x"], r["y"]) for r in D.ways(five[k]) if r["kind"] == "rescue"] for k in "CDE"}
    assert old == {"C": [(130, 128)], "D": [(131, 131)], "E": [(128, 128), (134, 131)]}, old
    states = ROOT / "tests/fixtures/f110/states"
    a = D.fort_table([D.load(p) for p in states.glob("a-*")])
    assert not [r for r in a if r["project_id"] == 51] and {r["project_id"] for r in a if r["kind"] == "shaft"} == {32, 70, 74}
    assert next(r for r in a if r["project_id"] == 32)["since"][0] == 252
    f = [r for r in D.fort_table([D.load(p) for p in states.glob("f-*")]) if r["project_id"] == 72]
    assert f and all("caverns_cut" in r["now"] for r in f), f


@test("the effect: seen once the step is gone, not told for the wells' other steps")
def _():
    from effects import oldstairs_cut as E
    now = {"caverns": {"feet": [{"kind": "top", "project_id": 18, "state": "hole", "closed": False}]}}
    did = {"feet": {"stage": "cut_cut", "project_id": 18}}
    assert E.top_gone({}, now, {}, did) is True and E.top_gone({}, now, {}, {"feet": {"stage": "plug"}}) is None
    assert E.open_tops(now) == 1 and E.holes(now) == 1 and E.open_tops({}) is None


if __name__ == "__main__":
    finish()
