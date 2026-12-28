"""(fix148, after 0.105.147) The cistern's waits and dead ends.

W1: the cistern rule proposed its next step every cycle while the step only
waited ("being dug: N tiles left", "being built", "being linked": C, 163 times
in 7 h). The status now says what the step waits on (dig_left, well_built;
gate/lever/link_pending were there) and the brain doesn't ask meanwhile; the
stuck sweep stays the net (F's "69 tiles left" unchanged for 2 h).
W3: "the cistern's source is gone" is a dead end after CISTERN_DRY_DAYS (the
brain retires it as for a leak); a refill or shut with no lever linked is
said by the bridge and asked of the player, not asked of the bridge for ever;
the stuck sweep books a refused retire (long back-off) and a waiting nudge,
and no retire is asked past the bridge's CISTERN_RETIRE_MAX.

    python3 tests/test_fix148_cistern.py
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, PLANNER_CONFIG, record  # noqa: E402
from planner_core import NEEDS_YOU  # noqa: E402
import planner_wells as PW  # noqa: E402
import planner_stuck as PS  # noqa: E402
from digest import normalize  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

CFG = dict(PLANNER_CONFIG)
DAY = 1200
YEAR = 403200
NOW = 300 * YEAR + 100 * DAY


def cstate(tick=NOW, **st):
    cs = dict({"stage": "digging", "v": 2, "depth": 0, "source": "lake"}, **st)
    return {"date": {"year": tick // YEAR, "tick": tick % YEAR}, "water": {"cistern_status": cs}, "orders": [],
            "wall_time": tick / 20}


def crule(s, m=None):
    props, notes = [], []
    PW._cistern_rule(s, m or Memory(), CFG, props, notes, {})
    return [p for p in props if p.rule == "cistern"], notes


# --- W1: the brain doesn't ask a step that only waits ------------------------------------

@test("W1: a waiting step (digging, building, linking, hole, well) is not proposed; a ready one is")
def _():
    waits = [dict(stage="digging", dig_left=69),
             dict(stage="building", gate="planned", lever="built"),
             dict(stage="building", gate="shut", lever="planned"),
             dict(stage="linking", link_pending=True, linked=None, relinks=0),
             dict(stage="hole", dig_left=1),
             dict(stage="well", well_built=False)]
    for st in waits:
        p, n = crule(cstate(**st))
        assert p == [], (st, [x.action for x in p])
        assert any("waits for the dwarves" in x for x in n), (st, n)
    ready = [dict(stage="digging", dig_left=0),
             dict(stage="digging"),                               # an older bridge: asked as before
             dict(stage="building", gate="shut", lever="built"),
             dict(stage="building", lever="built"),               # the gate gone: the step says so
             dict(stage="linking", relinks=0),
             dict(stage="hole", dig_left=0),
             dict(stage="well", well_built=True),
             dict(stage="filling", gate="open", depth=3),         # the filling step watches the leak: asked
             dict(stage="plug", gate="open")]
    for st in ready:
        p, _ = crule(cstate(**st))
        assert [x.action.get("type") for x in p] == ["cistern_step"] and not p[0].action.get("retire"), (st, p)


@test("W1: the building wait still orders the parts it waits for")
def _():
    s = cstate(stage="building", gate="planned", lever="planned", floodgates_free=0, mechanisms_free=0)
    p, n = crule(s)
    assert all(not (x.action.get("type") == "cistern_step") for x in p), p
    assert any("floodgate and the lever" in x for x in n), n


STUCK_DIG = {"kind": "cistern", "id": "cistern", "state": "digging", "what": "cistern",
             "progress": "0/0/0/dig69", "since": NOW - 100 * DAY, "moved": NOW - 100 * DAY}


def sweep(s, m, props=None):
    props, notes = list(props or []), []
    PS._stuck_rule(s, m, dict(PLANNER_CONFIG), props, notes)
    return [p for p in props if p.rule == PS.STUCK_RULE], notes


def stuck_state(rows, tick=NOW, **cs):
    base = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    base["date"] = {"year": tick // YEAR, "tick": tick % YEAR, "day": 1, "month": "Granite", "season": "spring"}
    base["stuck"] = {"list": rows, "total": len(rows), "tick": tick}
    s = normalize(base)
    s["water"] = dict(s.get("water") or {}, cistern_status=dict({"stage": "digging", "v": 2, "dig_left": 69}, **cs))
    return s


@test("W1: a dig stalled at '69 tiles left' is still caught: the sweep nudges (the rule is quiet), a waiting "
      "answer counts, then it is retired")
def _():
    m = Memory()
    s = stuck_state([STUCK_DIG])
    rule_p, _ = crule(s, m)
    assert rule_p == []                                     # the cistern rule waits
    p, n = sweep(s, m, rule_p)
    assert [x.action for x in p] == [{"type": "cistern_step"}], (p, n)
    # the bridge answers it waits: counted as nudged (it was nudged again every cycle)
    record([(p[0], {"ok": False, "rejected": True, "waiting": True, "error": "the cistern is being dug: 69 tile(s) left"})],
           s, m)
    assert m.stuck_seen["items"]["cistern:cistern"]["step"] == 1
    p, n = sweep(stuck_state([STUCK_DIG], tick=NOW + DAY), m)
    assert p == [] and "nudged" in n[0], n
    p, n = sweep(stuck_state([STUCK_DIG], tick=NOW + 15 * DAY), m)
    assert len(p) == 1 and p[0].action.get("retire") is True, (p, n)
    # a dig that moves (its tiles left in the progress) starts the clock again
    m2 = Memory()
    sweep(stuck_state([STUCK_DIG]), m2)
    moved = dict(STUCK_DIG, progress="0/0/0/dig60", moved=NOW + DAY)
    p, n = sweep(stuck_state([moved], tick=NOW + DAY), m2)
    assert p == [], p


# --- W3 (c): the sweep's refused answers ------------------------------------------------

@test("W3c: a refused retire goes to the long back-off (not proposed every cycle); a lost answer changes nothing")
def _():
    m = Memory()
    s = stuck_state([STUCK_DIG])
    p, _ = sweep(s, m)
    record([(p[0], {"ok": True})], s, m)                   # nudged
    s15 = stuck_state([STUCK_DIG], tick=NOW + 15 * DAY)
    p, _ = sweep(s15, m)
    assert p and p[0].action.get("retire")
    record([(p[0], {"ok": False, "error": "lost"})], s15, m)
    assert m.stuck_seen["items"]["cistern:cistern"]["step"] == 1      # lost: asked again
    p, _ = sweep(s15, m)
    assert p and p[0].action.get("retire")
    record([(p[0], {"ok": False, "rejected": True, "needs_player": True,
                    "error": "the cistern's floodgate is open and no lever is linked to it"})], s15, m)
    it = m.stuck_seen["items"]["cistern:cistern"]
    assert it["step"] == 2 and not m.stuck_seen.get("families", {}).get("cistern"), m.stuck_seen
    for d in (16, 40, 100):
        p, n = sweep(stuck_state([STUCK_DIG], tick=NOW + d * DAY), m)
        assert p == [] and "left" in n[0], (d, n)


@test("W3c: at the bridge's retire cap the sweep proposes no retire and says one Needs-you line, kept")
def _():
    m = Memory()
    s = stuck_state([STUCK_DIG], retired_by_ai=3, retire_max=3)
    p, _ = sweep(s, m)
    record([(p[0], {"ok": True})], s, m)
    for d in (15, 16, 200):
        sd = stuck_state([STUCK_DIG], tick=NOW + d * DAY, retired_by_ai=3, retire_max=3)
        p, n = sweep(sd, m)
        assert p == [], (d, p)
        you = [x for x in n if x.startswith(NEEDS_YOU)]
        assert len(you) == 1 and "retired 3 cisterns" in you[0], (d, n)
    # under the cap: retired as before
    m = Memory()
    p, _ = sweep(s := stuck_state([STUCK_DIG], retired_by_ai=2, retire_max=3), m)
    record([(p[0], {"ok": True})], s, m)
    p, _ = sweep(stuck_state([STUCK_DIG], tick=NOW + 15 * DAY, retired_by_ai=2, retire_max=3), m)
    assert p and p[0].action.get("retire")


# --- W3 (a), (b) and the cap in the cistern rule -----------------------------------------

@test("W3c: the sweep's Needs-you line comes beside the cistern rule's own note (one Needs-you line)")
def _():
    m = Memory()
    s = stuck_state([STUCK_DIG], retired_by_ai=3, retire_max=3, stage="filling", leak="x1 y2 elevation 3", leaks=2,
                    dig_left=None)
    rp, rn = crule(s, m)
    assert rp == [] and any("retired 3 cisterns" in x for x in rn)
    notes = list(rn)
    props = []
    PS._stuck_rule(s, m, dict(PLANNER_CONFIG), props, notes)
    record([(props[0], {"ok": True})], s, m)
    notes = list(rn)
    PS._stuck_rule(stuck_state([STUCK_DIG], tick=NOW + 15 * DAY, retired_by_ai=3, retire_max=3), m,
                   dict(PLANNER_CONFIG), props := [], notes)
    assert props == [] and len([x for x in notes if x.startswith(NEEDS_YOU)]) == 1, notes


@test("W3a: the source gone: waited (a note, no step), then retired as for a leak")
def _():
    p, n = crule(cstate(stage="linking", linked=True, source_gone=5))
    assert p == [] and any("gone beside its plug (5 day(s)" in x for x in n), n
    p, n = crule(cstate(stage="linking", linked=True, source_gone=28, source_dead=True))
    assert len(p) == 1 and p[0].action["retire"] is True and "source is gone" in p[0].action["why"], p
    p, n = crule(cstate(stage="linking", linked=True, source_gone=28, source_dead=True, retired_by_ai=3, retire_max=3))
    assert p == [] and len([x for x in n if "retired 3 cisterns" in x]) == 1, n


@test("W3: a leak's retire at the cap is not asked; said once (a note: the cistern rule asks nothing of the player)")
def _():
    p, n = crule(cstate(stage="filling", leak="x1 y2 elevation 3", leaks=2, retired_by_ai=3, retire_max=3))
    assert p == [], p
    assert len([x for x in n if "retired 3 cisterns" in x]) == 1 and not [x for x in n if x.startswith(NEEDS_YOU)], n
    p, _ = crule(cstate(stage="filling", leak="x1 y2 elevation 3", leaks=2, retired_by_ai=1, retire_max=3))
    assert len(p) == 1 and p[0].action["retire"] is True


@test("W3b: a refill (or shut) with no lever linked is not asked, said why; linked or an older bridge: asked")
def _():
    relink = {"type": "cistern_step", "relink": True}          # (0.109.2) asked for now, no longer only noted
    p, n = crule(cstate(stage="done", gate="shut", depth=1, lever_linked=False, sealed_now=True))
    assert [x.action for x in p] == [relink] and any("no lever is linked" in x and "can't refill it" in x for x in n), n
    p, n = crule(cstate(stage="done", gate="open", depth=7, lever_linked=False, sealed_now=True))
    assert [x.action for x in p] == [relink] and any("can't shut it" in x for x in n), n
    for extra in ({"lever_linked": True}, {}):
        p, _ = crule(cstate(stage="done", gate="shut", depth=1, sealed_now=True, **extra))
        assert [x.action.get("type") for x in p] == ["cistern_step"], (extra, p)
    p, n = crule(cstate(stage="done", gate="shut", depth=5, lever_linked=False))
    assert [x.action for x in p] == [relink] and not any("no lever" in x for x in n), n


# --- the bridge: the status's new fields and the step's answers (lupa) -------------------

def lua_const(test_file: str, name: str) -> str:
    tree = ast.parse((ROOT / "tests" / test_file).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return eval(compile(ast.Expression(node.value), test_file, "eval"), {"__builtins__": {}})
    raise KeyError(name)


if LuaRuntime is not None:
    BL = LuaRuntime(unpack_returned_tuples=True)
    BL.globals().LUA_DIR = str(ROOT / "lua")
    B, BW = BL.execute(lua_const("test_builder.py", "HARNESS"),
                       (ROOT / "lua" / "ai-layouts.lua").read_text(encoding="utf-8"),
                       (ROOT / "lua" / "ai-builder.lua").read_text(encoding="utf-8"))
    CISTERN_GAME = lua_const("test_builder.py", "CISTERN_GAME")

    def T(v):
        return BL.table_from(v)

    def lake_cistern():
        """test_builder's lake fort: a cistern planned and its digging designated."""
        BL.execute("""local W = ...
          W.reset(); W.citizens = {}
          for i = 1, 20 do table.insert(W.citizens, {x = 50 + i % 10, y = 60, z = 80}) end
          for x = 30, 90 do for y = 45, 75 do
            if not (x == 60 and y == 60) then W.set(x, y, 79, {shape = 'WALL', material = 'STONE'}) end
          end end
          for x = 74, 78 do for y = 55, 65 do W.set(x, y, 79, {shape = 'EMPTY', liquid = true, depth = 7}) end end
        """, BW)
        BL.execute(CISTERN_GAME, BW)
        B.CISTERN_HOLD = False
        B.cistern_prefs(T({}))
        r = B.cistern_step(False)
        for _ in range(40):
            if not r.searching:
                break
            r = B.cistern_step(False)
        assert r.ok and r.stage == "digging", dict(r)
        return B.cistern_data().plan

    @test("bridge W1: dig_left as the step counts it, the hole's and the well's waits")
    def _():
        plan = lake_cistern()
        c, z, wx, wy = plan.cistern, plan.cistern.z, plan.well.x, plan.well.y
        st = B.cistern_status()
        r = B.cistern_step(False)
        assert r.waiting and f"{st.dig_left} tile(s) left" in r.error, (st.dig_left, r.error)
        assert st.dig_left > 0
        for x in range(c.x1, c.x2 + 1):
            for y in range(c.y1, c.y2 + 1):
                BW.set(x, y, z, T({"shape": "FLOOR"}))
        tp = plan.tunnel_path
        for i in range(1, len(tp)):
            BW.set(tp[i].x, tp[i].y, z, T({"shape": "FLOOR"}))
        BW.set(wx, wy, z + 1, T({"shape": "STAIR_DOWN"}))
        assert B.cistern_status().dig_left == 0
        assert B.cistern_step(False).stage == "building"
        d = B.cistern_data()
        d.stage = "hole"
        BW.persist["ai-overseer/cistern"] = d
        assert B.cistern_status().dig_left == 1                        # the stair, not yet channelled
        BW.set(wx, wy, z + 1, T({"shape": "EMPTY"}))
        assert B.cistern_status().dig_left == 0
        d.stage = "well"
        BW.persist["ai-overseer/cistern"] = d
        assert B.cistern_status().well_built is None                    # (0.118y) no site there: the step is asked, and places it
        well = BL.globals().MKB(wx, wy, z + 1, 3)
        assert B.cistern_status().well_built is False
        well.built = True
        assert B.cistern_status().well_built is True

    @test("bridge W3a: the source gone waits CISTERN_DRY_DAYS, then is dead; the status says so; its return clears it")
    def _():
        plan = lake_cistern()
        gate = BL.globals().MKB(plan.floodgate.x, plan.floodgate.y, plan.intake_z or plan.cistern.z, 1,
                                T({"gate_flags": T({"closed": True})}))
        gate.built = True
        BL.execute("local g = ... ; LINKS[g] = {5}", gate.id)
        BW.persist["ai-overseer/cistern"] = T({"stage": "linking", "plan": plan, "lever_id": 5, "gate_id": gate.id})
        BW.set(plan.water.x, plan.water.y, plan.intake_z or plan.cistern.z,
               T({"shape": "EMPTY", "liquid": True, "depth": 2}))              # low: no still water
        BL.execute("df = df or {}; df.global = {cur_year = 10, cur_year_tick = 0}")
        try:
            r = B.cistern_step(False)
            assert r.waiting and not r.dead and "source is gone" in r.error and r.source_gone == 0, dict(r)
            st = B.cistern_status()
            assert st.source_gone == 0 and not st.source_dead, (st.source_gone, st.source_dead)
            BL.execute("df.global.cur_year_tick = 30 * 1200")
            st = B.cistern_status()
            assert st.source_gone == 30 and st.source_dead is True
            r = B.cistern_step(False)
            assert r.dead and r.rejected and not r.waiting, dict(r)
            BW.set(plan.water.x, plan.water.y, plan.intake_z or plan.cistern.z,
                   T({"shape": "EMPTY", "liquid": True, "depth": 7}))
            assert B.cistern_status().source_gone is None                   # back: the brain asks again
            r = B.cistern_step(False)
            assert r.ok and r.stage == "opening" and B.cistern_data().source_gone_since is None, dict(r)
        finally:
            BL.execute("df.global = nil")

    @test("bridge W3b/c: done with no lever: lever_linked false, 'no lever linked' said; retired_by_ai and the cap")
    def _():
        plan = lake_cistern()
        gate = BL.globals().MKB(plan.floodgate.x, plan.floodgate.y, plan.intake_z or plan.cistern.z, 1,
                                T({"gate_flags": T({"closed": True})}))
        gate.built = True
        BW.persist["ai-overseer/cistern"] = T({"stage": "done", "plan": plan, "gate_id": gate.id})
        BW.set(plan.well.x, plan.well.y, plan.cistern.z, T({"shape": "FLOOR", "liquid": True, "depth": 1}))
        st = B.cistern_status()
        assert st.lever_linked is False and st.retired_by_ai == 0 and st.retire_max == 3
        r = B.cistern_step(False)
        assert r.rejected and r.no_lever and "no lever linked" in r.error, dict(r)
        BW.set(plan.well.x, plan.well.y, plan.cistern.z, T({"shape": "FLOOR", "liquid": True, "depth": 4}))
        assert "full enough" in B.cistern_step(False).error
        d = B.cistern_data()
        d.lever_id = 5
        BW.persist["ai-overseer/cistern"] = d
        assert B.cistern_status().lever_linked is False                 # (0.109.2) the saved id alone is no link
        BL.execute("local g = ... ; LINKS[g] = {5}", gate.id)
        assert B.cistern_status().lever_linked is True
        BW.persist["ai-overseer/cistern/retired"] = T({1: T({"by_ai": True}), 2: T({"by_ai": True}),
                                                       3: T({"why": "first design"}), 4: T({"by_ai": True})})
        assert B.cistern_status().retired_by_ai == 3


    def built_cistern(depth=1, closed=True, link=True):
        """(0.109.2) A cistern at `done`: its floodgate standing, its lever built and linked (or neither)."""
        plan = lake_cistern()
        zi = plan.intake_z or plan.cistern.z
        gate = BL.globals().MKB(plan.floodgate.x, plan.floodgate.y, zi, 1, T({"gate_flags": T({"closed": closed})}))
        gate.built = True
        BW.set(plan.well.x, plan.well.y, plan.cistern.z, T({"shape": "FLOOR", "liquid": True, "depth": depth}))
        d = T({"stage": "done", "plan": plan, "gate_id": gate.id, "lever_id": 5})
        BW.persist["ai-overseer/cistern"] = d
        if link:
            BL.execute("local g = ... ; LINKS[g] = {5}", gate.id)
        return plan, gate

    RELINKER = """local log = ...
      local req = reqscript
      reqscript = function(name)
        local r = req(name)
        if name == 'ai-gates' then
          r.link_lever = function(l, g) log[#log + 1] = {l, g}; LINKS[g] = {l}; return {ok = true} end
        end
        return r
      end"""

    @test("bridge 0.109.2: a built cistern's toppled lever: seen by the link, placed again, linked, refilled; dry runs write nothing")
    def _():
        plan, gate = built_cistern(link=False)                 # the saved lever 5 is gone
        st = B.cistern_status()
        assert st.lever_linked is False and st.lever is None
        assert B.cistern_step(False).no_lever                  # no pull on a lever that isn't there
        r = B.cistern_relink(True)
        assert r.ok and r.dry_run and not B.cistern_data().relink_at
        r = B.cistern_relink(False)
        assert r.ok and r.placed == "lever", dict(r)
        lv = B.cistern_data().plan.lever
        lever = BL.globals().MKB(lv.x, lv.y, plan.well.z, 2)
        assert B.cistern_status().lever == "planned"
        r = B.cistern_relink(False)
        assert r.waiting and "being built" in r.error, dict(r)
        lever.built = True
        log = T([])
        BL.execute(RELINKER, log)
        r = B.cistern_relink(False)
        assert r.ok and r.linking and r.relinks == 1 and B.cistern_data().lever_id == lever.id, dict(r)
        assert (log[1][1], log[1][2]) == (lever.id, gate.id)
        assert B.cistern_status().lever_linked is True
        r = B.cistern_relink(False)
        assert r.rejected and "linked already" in r.error
        assert B.cistern_step(False).no_lever is None          # the refill's own checks again

    @test("bridge 0.109.2: another lever that works this gate alone is taken over; one that works more is not")
    def _():
        plan, gate = built_cistern(link=False)
        BL.execute("local g = ... ; LINKS[g] = {9}; LINKS[1] = {9}", gate.id)
        r = B.cistern_relink(False)
        assert not r.taken_over, dict(r)
        plan, gate = built_cistern(link=False)
        BL.execute("local g = ... ; LINKS[g] = {9}", gate.id)
        r = B.cistern_relink(False)
        assert r.ok and r.taken_over and B.cistern_data().lever_id == 9, dict(r)

    @test("bridge 0.109.2: water over an open cistern is in every report (leak_now); the shut books the leak and "
          "pulls at once; with no lever linked it says so and pulls nothing")
    def _():
        plan, gate = built_cistern(depth=4, closed=False)
        assert B.cistern_status().leak_now is None
        c = plan.cistern
        BW.set(c.x1 - 1, c.y1, plan.well.z, T({"shape": "FLOOR", "liquid": True, "depth": 2}))
        assert f"x{c.x1 - 1} y{c.y1}" in B.cistern_status().leak_now
        BL.execute("local g = ... ; LINKS[g] = {}", gate.id)
        r = B.cistern_shut(False)
        assert r.rejected and r.no_lever and gate.gate_flags.closed is False and BL.eval("#PULLS") == 0, dict(r)
        BL.execute("local g = ... ; LINKS[g] = {5}", gate.id)
        r = B.cistern_shut(False)
        assert r.ok and r.shut and gate.gate_flags.closed is True and BL.eval("#PULLS") == 1, dict(r)
        assert B.cistern_data().leaks == 1 and r.leak == B.cistern_data().leak
        assert B.cistern_status().leak_now is None                 # shut: the step's own guard has it

    @test("bridge 0.109.2 review: a lever linked anew stands at 0 by an open floodgate: its first instant pull shuts it "
          "(lever.lua sends the state, then turns the lever over)")
    def _():
        plan, gate = built_cistern(depth=4, closed=False)
        c = plan.cistern
        BW.set(c.x1 - 1, c.y1, plan.well.z, T({"shape": "FLOOR", "liquid": True, "depth": 2}))
        lever = BL.execute("""
          local gate = ...
          local lever = {id = 5, state = 0, jobs = {}, linked_mechanisms = setmetatable({[0] = {}}, {__len = function() return 1 end})}
          KEEP = {df.building, dfhack.run_command_silent, dfhack.items, df.general_ref_type}
          df.building = {find = function(id) if id == 5 then return lever end return KEEP[1] and KEEP[1].find(id) end}
          df.general_ref_type = df.general_ref_type or {BUILDING_HOLDER = 1}
          df.building_type.Floodgate = 1
          dfhack.items = setmetatable({getGeneralRef = function() return {getBuilding = function() return gate end} end}, {__index = KEEP[3]})
          dfhack.run_command_silent = function()
            gate.gate_flags.closed = lever.state == 1
            lever.state = lever.state == 1 and 0 or 1
            return '', CR_OK
          end
          return lever""", gate)
        try:
            r = B.cistern_shut(False)
            assert r.ok and gate.gate_flags.closed is True and lever.state == 0, (dict(r), lever.state)
        finally:
            BL.execute("""local gate = ...
              df.building, dfhack.run_command_silent, dfhack.items = KEEP[1], KEEP[2], KEEP[3]
              df.general_ref_type = KEEP[4]""", gate)


finish(None if LuaRuntime is not None else "the bridge's tests need the lupa package (pip install lupa)")
