"""(0.118y y-waterworks) Works that waited for ever, or were given up for a winter.

The Deep mine of 27 Dec: its cistern stood 31 days without a floodgate (ordered only once all was dug), was told its source was gone
while the pool lay under ice, and at last its plug would not be dug, four times, with no word why and nobody giving it up.

    python tests/test_118y_y-waterworks_waits.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import harness  # noqa: E402
import test_fix148_cistern as TC  # noqa: E402
import test_waterworks as TW  # noqa: E402

harness.RESULTS.clear()
B, BW, BL, T = TC.B, TC.BW, TC.BL, TC.T
ICE = {"shape": "WALL", "material": "FROZEN_LIQUID", "liquid": False, "depth": 0}
WATER = {"shape": "EMPTY", "material": "STONE", "liquid": True, "depth": 7}


def tick(day):
    BL.execute("df = df or {}; df.global = {cur_year = 10, cur_year_tick = ...}", day * 1200)


def place(x, y, z, kind, **more):
    b = BL.globals().MKB(x, y, z, kind, T(more))
    return b


def placed(text):
    return [c for c in BW.placed.values() if c.mode == "build" and c.text == text]


def cistern(stage, dug=True, **more):
    """The lake fort's cistern at a stage: {plan, zi, zw}; its gate shut and linked to lever 5 from `linking` on."""
    plan = TC.lake_cistern()
    c, z = plan.cistern, plan.cistern.z
    zi = plan.intake_z or z
    if dug:
        for x in range(c.x1, c.x2 + 1):
            for y in range(c.y1, c.y2 + 1):
                BW.set(x, y, z, T({"shape": "FLOOR", "designated": False}))
        for i in range(1, len(plan.tunnel_path)):
            q = plan.tunnel_path[i]
            BW.set(q.x, q.y, zi, T({"shape": "FLOOR", "designated": False}))
        BW.set(plan.well.x, plan.well.y, plan.well.z, T({"shape": "STAIR_DOWN", "designated": False}))
    d = dict({"stage": stage, "plan": plan}, **more)
    if stage not in ("digging", "building"):
        gate = place(plan.floodgate.x, plan.floodgate.y, zi, 1, gate_flags=T({"closed": True}))
        gate.built = True
        BL.execute("local g = ... ; LINKS[g] = {5}", gate.id)
        d.update(lever_id=5, gate_id=gate.id)
    BW.persist["ai-overseer/cistern"] = T(d)
    tick(0)
    return plan, zi, plan.well.z


@test("cistern: a pool under ice is no source gone, neither before the plug nor while it fills")
def _():
    plan, zi, _zw = cistern("linking")
    w = plan.water
    BW.set(w.x, w.y, zi, T(ICE))
    for day in (0, 40, 80):
        tick(day)
        r = B.cistern_step(False)
        assert r.waiting and not r.dead and "frozen" in r.error, (day, dict(r))
        assert B.cistern_status().source_gone is None
    BW.set(w.x, w.y, zi, T(WATER))
    assert B.cistern_step(False).stage == "opening"
    plan, zi, _zw = cistern("filling")
    BL.execute("for _, b in pairs(BLD) do if b.gate_flags then b.gate_flags.closed = false end end")
    BW.set(plan.water.x, plan.water.y, zi, T(ICE))
    for day in (0, 40, 80):
        tick(day)
        r = B.cistern_step(False)
        assert r.waiting and not r.retired and "frozen" in r.error, (day, dict(r))


@test("cistern: a plug that can't be dug: why is said, and after three tries it is given up; one tries on")
def _():
    plan, zi, _zw = cistern("opening")
    plan.shaft = T({"x": plan.floodgate.x, "y": plan.floodgate.y})
    was = B.cistern_sealed
    B.cistern_sealed = lambda *a: True
    try:
        BL.execute("dfhack.run_command_silent = function() return 'no', 0 end")
        BW.set(plan.plug.x, plan.plug.y, zi, T({"material": "ROOT"}))
        for n in (1, 2, 3):
            assert not B.cistern_status().plug_dead
            r = B.cistern_step(False)
            assert not r.ok and "didn't dig the plug" in r.error and "wall of root" in r.error and r.plug_fails == n, dict(r)
        st = B.cistern_status()
        assert st.plug_dead is True and "root" in st.plug_why
    finally:
        B.cistern_sealed = was
    p, _ = TC.crule(TC.cstate(stage="opening", gate="shut", lever_linked=True, plug_dead=True, plug_why="wall of root at x1 y2"))
    assert [x.action.get("retire") for x in p] == [True] and "root" in p[0].action["why"], [x.action for x in p]
    p, _ = TC.crule(TC.cstate(stage="opening", gate="shut", lever_linked=True, plug_why="wall of root at x1 y2"))
    assert len(p) == 1 and not p[0].action.get("retire"), [x.action for x in p]


@test("cistern: the floodgate or the lever gone while they are built: placed again, only the one that is gone")
def _():
    plan, zi, zw = cistern("building")
    r = B.cistern_step(False)
    assert r.waiting and "placed again" in r.error and len(placed("x")) == 1 and len(placed("Tl")) == 1, dict(r)
    place(plan.floodgate.x, plan.floodgate.y, zi, 1, gate_flags=T({"closed": True})).built = True
    r = B.cistern_step(False)
    assert r.waiting and len(placed("x")) == 1 and len(placed("Tl")) == 2, dict(r)


@test("cistern: its lever's floor taken while it was dug: the floodgate stands, another spot is found for the lever")
def _():
    plan, zi, zw = cistern("digging")
    old = (plan.lever.x, plan.lever.y)
    was = B.designate

    def designate(cells, z, mode):
        c = cells[1]
        if c.text == "Tl" and (c.x, c.y) == old:
            return False
        return was(cells, z, mode)
    B.designate = designate
    BW.set(old[0], old[1], zw, T({"building": True}))
    try:
        r = B.cistern_step(False)
    finally:
        B.designate = was
    lv = B.cistern_data().plan.lever
    assert r.ok and r.stage == "building" and (lv.x, lv.y) != old, dict(r)
    assert len(placed("x")) == 1 and [(c.x, c.y) for c in placed("Tl")] == [(lv.x, lv.y)]


@test("cistern: a well whose site is gone is placed again, not waited for; one being built is left alone")
def _():
    plan, zi, zw = cistern("well")
    assert B.cistern_status().well_built is None
    r = B.cistern_step(False)
    assert r.waiting and "placed again" in r.error and len(placed("l")) == 1, dict(r)
    place(plan.well.x, plan.well.y, zw, 3)
    assert B.cistern_status().well_built is False
    assert B.cistern_step(False).waiting and len(placed("l")) == 1


@test("cistern: tiles the game took the mark off are told, the step is asked and marks them again")
def _():
    plan, zi, zw = cistern("digging", dug=False)
    BL.execute("""WAS_REQ = reqscript
      reqscript = function(n) if n == 'ai-waterworks' then return {marks_again = function() return true end} end return WAS_REQ(n) end""")
    try:
        st = B.cistern_status()
        assert st.dig_left > 0 and st.dig_again is None, (st.dig_left, st.dig_again)
        q = plan.tunnel_path[1]
        BW.set(q.x, q.y, zi, T({"designated": False}))
        assert B.cistern_status().dig_again == 1
        assert B.cistern_step(False).waiting
        t = BW.get(q.x, q.y, zi)
        assert t.designated and t.dig_text == "d" and B.cistern_status().dig_again is None
        BW.set(q.x, q.y, zi, T({"designated": False}))
        BW.jobs[f"{q.x},{q.y},{zi}"] = True                  # one a miner is at is his
        assert B.cistern_status().dig_again is None
    finally:
        BL.execute("reqscript = WAS_REQ")
    assert not TC.crule(TC.cstate(dig_left=5))[0]
    assert [x.action["type"] for x in TC.crule(TC.cstate(dig_left=5, dig_again=2))[0]] == ["cistern_step"]


PULLS = """PULLED = {}
  dfhack.run_command_silent = function(...)
    local a, now_ = {...}, false
    for _, v in ipairs(a) do if v == '--instant' then now_ = true end end
    if a[1] == 'lever' then table.insert(PULLED, now_ and 'now' or 'dwarf') end
    return 'ok', 0
  end"""


def pulled():
    return list(BL.globals().PULLED.values())


def gate_open(yes):
    BL.execute("local y = ... ; for _, b in pairs(BLD) do if b.gate_flags then b.gate_flags.closed = not y end end", yes)


@test("cistern: a pull nobody may drop where nothing asks again: full, reopened after a flood, given up dry; a refused one stays")
def _():
    def look(stage, depth, opened, day=0, source=None, **more):
        plan, zi, _zw = cistern(stage, **more)
        BW.set(plan.well.x, plan.well.y, plan.cistern.z, T({"liquid": depth > 0, "depth": depth}))
        BW.set(plan.water.x, plan.water.y, zi, T(source or WATER))
        BW.set(plan.well.x, plan.well.y, plan.well.z, T({"shape": "FLOOR"}))      # (the fake Quickfort channels no stair)
        gate_open(opened)
        BL.execute(PULLS)
        tick(day)
        return B.cistern_step(False)
    was, B.citizens_in_deep_water = B.citizens_in_deep_water, lambda: 0
    sealed, B.cistern_sealed = B.cistern_sealed, lambda *a: True
    gone = {"shape": "EMPTY", "liquid": False, "depth": 0}
    try:
        r = look("filling", 7, True)
        assert r.stage == "hole" and pulled() == ["now"], (dict(r), pulled())
        r = look("filling", 5, False, day=4, shut_seen=10 * 403200)
        assert r.reopened and pulled() == ["now"] and B.cistern_data().reopens == 1, dict(r)
        r = look("filling", 2, True, day=5, source=gone, dry_since=10 * 403200)
        assert r.waiting and "2/7" in r.error and "dry for 5" in r.error, dict(r)
        r = look("filling", 2, True, day=29, source=gone, dry_since=10 * 403200)
        assert r.retired and pulled() == ["now"], dict(r)
        assert BW.persist["ai-overseer/cistern/retired"][1].tunnel_path is not None        # (its items stay forbidden)
        plan, zi, _zw = cistern("filling", dry_since=10 * 403200)
        BW.set(plan.water.x, plan.water.y, zi, T(gone))
        gate_open(True)
        BL.execute("dfhack.run_command_silent = function() return 'no', 1 end")
        tick(29)
        r = B.cistern_step(False)
        assert not r.ok and not r.retired and B.cistern_data() is not None, dict(r)
        # the plug left to a miner, the gate's pull lost: asked again
        assert look("opening", 0, False, plug_by_hand=True).waiting and pulled() == ["dwarf"]
    finally:
        B.citizens_in_deep_water, B.cistern_sealed = was, sealed


def parts(s):
    props, notes = [], []
    TC.PW._cistern_rule(s, TC.Memory(), TC.CFG, props, notes, {})
    return [p.action["recipe"] for p in props if p.rule == "cistern_parts"]


@test("a floodgate is ordered while the cistern or the water work is still dug, once, and none where one lies free")
def _():
    assert parts(TC.cstate(dig_left=30, floodgates_free=0, floodgates_reserved=0)) == ["stone_floodgate"]
    assert parts(TC.cstate(dig_left=30, floodgates_free=1, floodgates_reserved=0)) == []
    assert parts(TC.cstate(dig_left=30)) == []                  # an older game script: not told

    def works(kind="irrigation", **row):
        s = TW.state(orders=[], waterworks={"works": {kind: dict({"kind": kind, "stage": "digging", "dig_left": 9}, **row)}, "refused": {}})
        return [p.action["recipe"] for p in TW.run(s)[0] if p.action.get("type") == "work_order"]
    assert works(floodgates_free=0, floodgates_reserved=0) == ["stone_floodgate"]
    assert works(floodgates_free=1, floodgates_reserved=0) == works() == works("mist", floodgates_free=0, floodgates_reserved=0) == []


@test("farm room and moat: the days its water lies under ice are no stall; after the thaw the 28 days count")
def _():
    env, W = TW.irrigation_world()
    for _i in range(2):
        TW.step(env, "irrigation")
    p = W.saved["ai-overseer/waterworks"].works.irrigation.plan
    W.dig_all(p.dig)
    TW.step(env, "irrigation")
    W.build_all()
    for _i in range(4):
        r = TW.step(env, "irrigation")
    assert "on its way" in r.error, dict(r)
    src = p.src
    W.set(src.x, src.y, src.z, TW.T(material="FROZEN_LIQUID", liquid=False, depth=0))
    for _i in range(4):
        W.tick += 20 * 1200
        r = TW.step(env, "irrigation")
        assert r.waiting and r.stage != "held", dict(r)
    W.set(src.x, src.y, src.z, TW.T(material="STONE", liquid=True, depth=7))
    W.tick += 29 * 1200
    assert TW.step(env, "irrigation").stage == "held"


@test("a work's lever goes where the citizens can walk, not on the nearest floor of a hollow; none known: the nearest")
def _():
    env, W = TW.irrigation_world()
    near = env.lever_spot(60, 60, 95)
    env.citizen_groups = lambda: TW.LUA.table_from({7: True})
    env.walk_group = lambda x, y, z: 7 if x >= 65 else 3
    far = env.lever_spot(60, 60, 95)
    assert (near.x, near.y) == (60, 60) and far.x == 65, (near.x, far.x)


@test("farm room: still water seen under ice is no fact of the map; none at all still is")
def _():
    env, W = TW.irrigation_world()
    W.set(70, 60, 94, TW.T(material="FROZEN_LIQUID", shape="WALL", liquid=False, depth=0))
    r = TW.step(env, "irrigation")
    assert not r.ok and "frozen" in r.error and not r.permanent, dict(r)
    W.set(70, 60, 94, TW.T(material="STONE"))
    r = TW.step(env, "irrigation")
    assert not r.ok and r.permanent, dict(r)


if __name__ == "__main__":
    finish()
