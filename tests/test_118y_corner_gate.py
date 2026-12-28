"""(0.118y corner) A cistern planned before 0.118 whose tunnel turns right behind its floodgate: water goes round the shut gate
over the corner. Its gate goes to the first tile of the tunnel where it holds, or, nothing dug yet, another cistern is planned;
nothing is touched once a lever works the gate, the plug is dug or water stands there.

    python tests/test_118y_corner_gate.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import harness  # noqa: E402
import planner_wells_water as WW  # noqa: E402
from planner_cistern_wait import cistern_waits  # noqa: E402
import test_117_speed_cistern as TC  # noqa: E402
import test_planner as TP  # noqa: E402

harness.RESULTS.clear()
RH = TC.RH
KEY = "ai-overseer/cistern"
# a room at z79 (x 40-44, y 58-62), its shaft at 45,57 up to z81; the way in from there, the source at its end
BEND = [(45, 56), (46, 56), (47, 56), (48, 56)]          # turns at the corner; from its second tile on it holds
SHORT = [(45, 56), (46, 56)]                             # the plug itself is the corner's tile
STRAIGHT = [(45, 56), (45, 55), (45, 54)]

GAME = r"""local W = ...
UNDIG, REMOVED, MARKED = 0, 0, {}
dfhack.buildings.markedForRemoval = function(b) return MARKED[b.id] == true end
dfhack.buildings.deconstruct = function(b)
  REMOVED = REMOVED + 1
  if b.built then MARKED[b.id] = true return false end
  for k, v in pairs(BLD) do if v == b then BLD[k] = nil end end
  return true
end
local inner = reqscript
reqscript = function(n)
  if n == 'ai-waterworks' then
    return {load_state = function() return {works = {}} end, undesignate = function(c) UNDIG = UNDIG + #c return #c end,
            cancel_dig_jobs = function() return 0 end}
  end
  return inner(n)
end"""


def fort(path, stage, dug=True, shaft=True):
    lua, B, W = RH.BL, RH.B, RH.BW
    RH.river_fort()
    RH.B.CISTERN_GATE_HOLDS = True
    lua.execute("""local W = ...
      for z = 79, 82 do for x = 30, 60 do for y = 45, 70 do
        if z ~= 80 or not (x >= 38 and x <= 44 and y >= 59 and y <= 62) then W.set(x, y, z, {shape = 'WALL', material = 'STONE'})
        else W.set(x, y, z, {shape = 'FLOOR'}) end
      end end end""", W)
    lua.execute(RH.CISTERN_GAME, W)
    lua.execute(GAME, W)
    zi = 81 if shaft else 79

    def put(x, y, z, **kw):
        W.set(x, y, z, lua.table_from(kw))
    wx, wy = (2 * path[-1][i] - path[-2][i] for i in (0, 1))          # the source: straight on from the plug
    put(wx, wy, zi, shape="EMPTY", liquid=True, depth=7)
    if dug:
        for x in range(40, 45):
            for y in range(58, 63):
                put(x, y, 79, shape="FLOOR")
        for x, y in path[:-1]:
            put(x, y, zi, shape="FLOOR")
        put(42, 60, 80, shape="STAIR_DOWN")
        if shaft:
            for z, s in ((79, "STAIR_UP"), (80, "STAIR_UPDOWN"), (81, "STAIR_DOWN")):
                put(45, 57, z, shape=s)

    def xy(t):
        return lua.table_from({"x": t[0], "y": t[1]})
    plan = lua.table_from({
        "v": 2, "cistern": lua.table_from({"x1": 40, "y1": 58, "x2": 44, "y2": 62, "z": 79}),
        "well": lua.table_from({"x": 42, "y": 60, "z": 80}), "lever": lua.table_from({"x": 40, "y": 60, "z": 80}),
        "floodgate": xy(path[0]), "plug": xy(path[-1]), "tunnel_path": lua.table_from([xy(t) for t in path]), "tunnel": len(path),
        "water": xy((wx, wy)), "intake_z": zi, "shaft": xy((45, 57)) if shaft else None,
        "corner": xy((44, 58)) if shaft else None, "source": "underground pool"})
    W.persist[KEY] = lua.table_from({"stage": stage, "plan": plan})
    return lua, B, W, zi


def gates(lua, B, zi, at, built=True):
    p = B.cistern_data().plan
    gate = lua.globals().MKB(at[0], at[1], zi, 1, lua.table_from({"gate_flags": lua.table_from({"closed": True})}))
    gate.built = built
    if p.lever:
        lua.globals().MKB(p.lever.x, p.lever.y, 80, 2).built = True
    return gate


def where(B):
    f = B.cistern_data().plan.floodgate
    return f.x, f.y


@test("where a gate holds: not where the tunnel turns at the corner right behind it; down a shaft and beside a room")
def _():
    for path, want in ((BEND, (46, 56)), (SHORT, None), (STRAIGHT, (45, 56)),
                       ([(45, 56), (45, 55), (46, 55), (46, 54), (47, 54), (48, 54), (49, 54)], (45, 56))):
        _lua, B, _W, _z = fort(path, "digging")
        spot, other = B.cistern_gate_spot(B.cistern_data().plan)
        assert (spot and (spot.x, spot.y)) == want and other is (want not in (None, path[0])), (path, want, other)
    _lua, B, _W, _z = fort([(44, 57), (45, 57), (46, 57), (47, 57)], "digging", shaft=False)      # a level one: round the room's corner
    spot, other = B.cistern_gate_spot(B.cistern_data().plan)
    assert (spot.x, spot.y) == (45, 57) and other is True


@test("being dug: the gate is planned further down, the digging goes on, and it is placed there")
def _():
    lua, B, W, zi = fort(BEND, "digging")
    r = B.cistern_step(False)
    assert r.ok and r.stage == "building" and where(B) == (46, 56), (dict(r), where(B))
    lua, B, W, zi = fort(STRAIGHT, "digging")
    assert B.cistern_step(False).stage == "building" and where(B) == (45, 56)


@test("nothing dug and no tile that holds: given up for another plan, its digging orders taken back; one tile dug: left as it is")
def _():
    lua, B, W, zi = fort(SHORT, "digging", dug=False)
    assert cistern_waits(dict(B.cistern_status())) is None              # (the brain asks the step though all is still to dig)
    r = B.cistern_step(True)
    assert r.dry_run and r.replan and B.cistern_data() is not None and lua.globals().UNDIG == 0
    r = B.cistern_step(False)
    assert r.ok and r.replan and B.cistern_data() is None and lua.globals().UNDIG == 1 + 25 + 2 + 3, (dict(r), lua.globals().UNDIG)
    lua, B, W, zi = fort(SHORT, "digging", dug=False)
    W.set(42, 61, 79, lua.table_from({"shape": "FLOOR"}))
    assert "left to dig" in cistern_waits(dict(B.cistern_status()))
    r = B.cistern_step(False)
    assert r.waiting and "being dug" in r.error and B.cistern_data() is not None and lua.globals().UNDIG == 0, dict(r)


@test("the gate stands and no lever works it yet: taken down, then placed where it holds, then linked as ever")
def _():
    lua, B, W, zi = fort(BEND, "building")
    old = gates(lua, B, zi, BEND[0])
    assert B.cistern_status().gate_round is True
    r = B.cistern_step(True)
    assert r.dry_run and lua.globals().REMOVED == 0
    for _i in range(3):
        r = B.cistern_step(False)
        assert r.waiting and r.gate_moves and where(B) == BEND[0] and lua.globals().REMOVED == 1, dict(r)      # ordered once
    lua.execute("BLD['45,56,81'] = nil")
    r = B.cistern_step(False)
    assert r.ok and r.gate_moved and where(B) == BEND[1] and B.cistern_data().stage == "building", dict(r)
    gates(lua, B, zi, BEND[1])
    assert B.cistern_step(False).stage == "linking" and B.cistern_data().gate_id != old.id
    assert B.cistern_status().gate_round is None


@test("only marked, not built: gone at once and placed further down in the same step")
def _():
    lua, B, W, zi = fort(BEND, "building")
    gates(lua, B, zi, BEND[0], built=False)
    r = B.cistern_step(False)
    assert r.ok and r.gate_moved and where(B) == BEND[1] and lua.globals().REMOVED == 1, dict(r)


@test("left alone: a lever works it (the player's too), the plug is dug, water or a building on the new tile, the switch off, any later stage")
def _():
    def lever(lua, B, W, g):
        lua.globals().LINKS[g.id] = lua.table_from([77])

    def plug(lua, B, W, g):
        W.set(48, 56, 81, lua.table_from({"shape": "FLOOR"}))

    def water(lua, B, W, g):
        W.set(46, 56, 81, lua.table_from({"shape": "FLOOR", "liquid": True, "depth": 1}))

    def taken(lua, B, W, g):
        W.set(46, 56, 81, lua.table_from({"shape": "FLOOR", "building": True}))

    def off(lua, B, W, g):
        B.CISTERN_GATE_MEND = False
    for case in (lever, plug, water, taken, off):
        lua, B, W, zi = fort(BEND, "building")
        case(lua, B, W, gates(lua, B, zi, BEND[0]))
        try:
            r = B.cistern_step(False)
        finally:
            B.CISTERN_GATE_MEND = True
        assert not r.gate_moves and where(B) == BEND[0] and lua.globals().REMOVED == 0, (case.__name__, dict(r))
    for stage in ("linking", "opening", "plug", "filling", "hole", "well", "done"):
        lua, B, W, zi = fort(BEND, stage)
        gates(lua, B, zi, BEND[0])
        assert B.cistern_gate_mend(B.cistern_data(), False) is None and where(B) == BEND[0] and lua.globals().REMOVED == 0, stage


@test("a survey's plan of before: taken with its gate further down, refused where no tile holds")
def _():
    for path, want in ((BEND, BEND[1]), (SHORT, None), (STRAIGHT, STRAIGHT[0])):
        lua, B, W, zi = fort(path, "digging", dug=False)
        p = B.cistern_data().plan
        r = B.cistern_plan_valid(p)
        good, why = r if isinstance(r, tuple) else (r, None)
        assert good is (want is not None), (path, why)
        assert ((p.floodgate.x, p.floodgate.y) == want) if want else "round its floodgate" in why, (path, why)


@test("the brain does not call a gate proven that the water goes round")
def _():
    s = TP.fort()
    s["water"] = {"bodies": [], "waters": [], "cistern_status": {"stage": "done", "gate": "shut", "gate_proven": {"at": {"x": 1}, "depth": 6}}}

    def notes():
        out = []
        WW._water_rules(s, dict(TP.planner.PLANNER_CONFIG), [], out)
        return " ".join(out)
    assert "emergency gate proven" in notes()
    s["water"]["cistern_status"]["gate_round"] = True
    assert "gate proven" not in notes() and "still goes round it" in notes()


if __name__ == "__main__":
    finish()
