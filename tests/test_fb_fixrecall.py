"""(fb-round fix, 29 Nov) The 0.105.141 verifier's findings on the cavern
recall and the seal's wait (lua/ai-cavern-recall.lua, lua/ai-threats-seal.lua,
lua/ai-threats-survey.lua, lua/ai-society-burrows-weather.lua,
brain/planner_threats.py):

  #1  the recall burrow released on every path: when the seal locks, when it
      opens with nothing sealed, when the watcher finds no plan or drops one,
      when the report finds no live plan (a reload), when the AI stands down;
      members gone, dead or in a mood let out (sweep);
  #2  no stale wait: the brain drops memory.cavern_seal["wait"] when nobody is
      below or no great beast is about (an earlier beast's wait shut the next
      beast's dwarves out at once), the bridge drops d.seal_wait with the plan;
  #5  a seal already on record waits on no recall: a door found unlocked is
      locked again at once;
  minors: only those the burrow can hold hold the wait; a burrow deleted
      mid-recall is drawn again.

    python tests/test_fb_fixrecall.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, skip  # noqa: E402

import test_r138_g2 as g2  # noqa: E402
import test_fb_workers as fw  # noqa: E402
import planner_cavern_seal as pcs  # noqa: E402
from planner_core import Memory, abs_tick  # noqa: E402

MINER = fw.MINER


# --- the brain (#2) -------------------------------------------------------------------

@test("#2 the verifier's proof: a wait begun for beast 1, the beast gone before the lock; 30 days later "
      "beast 2 with a dwarf below: no shut_out at once, the recall waits afresh")
def _():
    s = g2.fort(dangers=[fw.WICKED], down=[MINER], threats=[{"id": 60, "destroyer": True}])
    props, notes, m = g2.run(s)
    assert isinstance(m.cavern_seal.get("wait"), int), m.cavern_seal
    # beast 1 gone (died or lured) before the lock: the planner's cycle with no great beast
    s1 = g2.fort(dangers=[], down=[MINER])
    s1["date"]["tick"] = s["date"]["tick"] + 10
    props, notes, m = g2.run(s1, m)
    assert "wait" not in m.cavern_seal, m.cavern_seal
    # 30 days later: beast 2, the miner below again
    s2 = g2.fort(dangers=[fw.WICKED], down=[MINER], threats=[{"id": 60, "destroyer": True}])
    s2["date"]["tick"] = s["date"]["tick"] + 30 * 1200
    props, notes, m = g2.run(s2, m)
    sl = g2.seals(props)
    assert sl and not sl[0].action.get("shut_out") and sl[0].action.get("recall"), [(p.rule, p.action) for p in props]
    assert m.cavern_seal.get("wait") == abs_tick(s2), m.cavern_seal


@test("#2 a great beast about and nobody below: an old wait is dropped (the next dwarf below waits afresh)")
def _():
    s = g2.fort()
    m = Memory()
    m.cavern_seal = {"wait": abs_tick(s) - 5000}
    props, notes, m = g2.run(s, m)
    assert "wait" not in m.cavern_seal, m.cavern_seal
    assert g2.seals(props), props


# --- the bridge -------------------------------------------------------------------------

def _seal_args(L, ticks=300, near=25):
    tiles = g2.T(L, [{"x": 5, "y": 5, "z": 21}])
    opts = g2.T(L, {"beast_zs": [[2, 8]], "beast_ids": [50], "recall": True, "recall_ticks": ticks,
                    "recall_near": near})
    return tiles, opts


def _recalling(L, E):
    """Kib below (Cavern2), the beast far from the way down: called up, the seal waiting."""
    tiles, opts = _seal_args(L)
    fw.citizens(L, E, [g2.DWARF2, dict(g2.FB, x=60, y=60, z=4), g2.HOME])
    E.df["global"].cur_year_tick = 100
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.waiting and r.recalling and E.G.recall.assigned[2], dict(r)
    return tiles, opts


@test("lua #1: the seal locks (the wait over): the recall released at once, said on the result")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    tiles, opts = _recalling(L, E)
    E.df["global"].cur_year_tick = 420
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.ok and r.locked == 1 and r.shut_out_who == "Kib", dict(r)
    assert not E.G.recall.assigned[2] and not R.status().on, dict(E.G.recall.assigned)
    assert r.recall_released == 1, dict(r)


@test("lua #1/#2: opened with nothing sealed (a kill plan's open): the recall released, the plan and its "
      "wait dropped, the watcher stopped")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    _recalling(L, E)
    assert E.load_state().seal_plan and E.load_state().seal_wait
    r = E.seal_cavern("all caverns", g2.T(L, []), True, False)
    assert r.nothing_to_do, dict(r)
    d = E.load_state()
    assert d.seal_plan is None and d.seal_wait is None and not E.SEAL_WATCH.on
    assert not E.G.recall.assigned[2] and not R.status().on
    # a dry run of the same changes nothing
    L, E, R = fw.rig()
    _recalling(L, E)
    E.seal_cavern("all caverns", g2.T(L, []), True, True)
    assert E.load_state().seal_plan and E.G.recall.assigned[2]


@test("lua #1/#2: the watcher with no plan on record (a reload, or dropped): its wait cleared, the recall "
      "released; a stale plan dropped releases it too")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    _recalling(L, E)
    d = E.load_state()
    d.seal_plan = None
    E.PART_LOCALS.save_state(d)
    r = E.seal_watch_beat()
    assert r.skipped == "no seal on record", dict(r)
    assert E.load_state().seal_wait is None and not E.G.recall.assigned[2] and not R.status().on


@test("lua #1: the report after a reload: no plan on record -> released; a live plan with its watcher gone "
      "-> the watcher started again and the recall kept (with its status)")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    _recalling(L, E)
    E.SEAL_WATCH = L.table_from({"on": False})           # a reload: the timer is gone
    E.df["global"].cur_year_tick = 150
    out = E.recall_report(E.load_state())
    assert out.on and out.members == 1 and out.since is not None, dict(out)
    assert E.SEAL_WATCH.on, "the watcher started again"
    d = E.load_state()
    d.seal_plan = None
    E.PART_LOCALS.save_state(d)
    out = E.recall_report(E.load_state())
    assert not out.on and out.released == 1 and "no seal plan" in out.why, dict(out)
    assert not E.G.recall.assigned[2]
    out = E.recall_report(E.load_state())
    assert not out.on, dict(out)


@test("lua #5: a seal already on record, a door found unlocked, a dwarf below with recall: locked again at "
      "once (no second wait)")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    tiles, opts = _recalling(L, E)
    door = E.G.tiles["5,5,21"]
    E.df["global"].cur_year_tick = 420
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.ok and door.door_flags.forbidden
    door.door_flags.forbidden = False                      # B 15:46: door 609 found unlocked
    E.df["global"].cur_year_tick = 430
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.ok and door.door_flags.forbidden and not r.waiting, dict(r)
    assert not E.G.recall.assigned[2], "nobody burrowed again"


@test("lua minor: nobody below the burrow can hold (a soldier on duty): no wait, locked with shut_out, "
      "the reason said")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    tiles, opts = _seal_args(L, ticks=1200)
    fw.citizens(L, E, [g2.DWARF2, dict(g2.FB, x=60, y=60, z=4), g2.HOME])
    for i in range(1, len(E.G.units) + 1):
        u = E.G.units[i]
        if u is not None and u.id == 2:
            u.military = L.table_from({"squad_id": 3})
    E.df["global"].cur_year_tick = 100
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.ok and r.locked == 1 and r.shut_out_who == "Kib", dict(r)
    assert r.recall.recallable == 0 and "nobody below" in r.recall.lock_why, dict(r.recall)


@test("lua minor: sweep lets a member in a strange mood out; the last one out releases the recall")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    _recalling(L, E)
    for i in range(1, len(E.G.units) + 1):
        u = E.G.units[i]
        if u is not None and u.id == 2:
            u.mood = 1
    r = R.sweep(False)
    assert r.out == 1 and r.left == 0 and r.released is not None, dict(r)
    assert not E.G.recall.assigned[2] and not R.status().on
    assert R.member_verdict(g2.T(L, {"member": True, "mood": True})) == "out"


@test("lua minor: the burrow deleted mid-recall is made and drawn again at the next call")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    tiles, opts = _recalling(L, E)
    filled = E.G.recall.filled
    E.G.recall.burrows["AI cavern recall"] = None          # the player deleted it
    fw.citizens(L, E, [g2.DWARF2, dict(g2.FB, x=60, y=60, z=4), g2.HOME])
    E.df["global"].cur_year_tick = 150
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.waiting and E.G.recall.filled == filled + 1, (dict(r), E.G.recall.filled)


@test("stand down: release_ai_burrows lets the cavern recall's members out too")
def _():
    src = (ROOT / "lua" / "ai-society-burrows-weather.lua").read_text(encoding="utf-8")
    i = src.index("function release_ai_burrows")
    body = src[i:src.index("\nend", i)]
    assert "'cavern_recall'" in body and "ai-cavern-recall" in body and ".release(dry_run" in body, body[-600:]


@test("(0.109.1) stand down: the near gates burrow (the leash's, the danger's) let go too, only when it holds someone")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    src = (ROOT / "lua" / "ai-society-burrows-weather.lua").read_text(encoding="utf-8")
    i = src.index("function release_ai_burrows")
    L = g2.LuaRuntime(unpack_returned_tuples=True)
    run = L.execute("""local body = ...
        return function(held, dry)
            local none = function() return {members = {}} end
            local calls = {}
            local e = setmetatable({rec_state = none, hb_state = none, calm_state = none, wk_state = none,
                reqscript = function(n)
                    if n == 'ai-cavern-recall' then return {status = function() return {members = 0} end} end
                    return {held = function() return held end,
                            set = function(on, r, d) table.insert(calls, tostring(on) .. tostring(d)); return {ok = true, released = held} end}
                end}, {__index = _G})
            assert(load(body, 'w', 't', e))()
            return e.release_ai_burrows(dry).near_gates, calls[1]
        end""", src[i:src.index("\nend", i) + 4])
    assert run(7, False) == (7, "falsefalse") and run(7, True) == (7, "falsetrue") and run(0, False) == (None, None)


if __name__ == "__main__":
    finish()
