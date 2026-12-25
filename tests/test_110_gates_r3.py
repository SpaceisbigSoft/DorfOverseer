"""(0.110 r3) The gates after the merge: the outside review's faults that were real, and three rules that asked without end
(the cavern way's next step, the archers' wall, the siege workshop).

    python tests/test_110_gates_r3.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as N

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import effect_ledger as L  # noqa: E402
import effects  # noqa: E402
import planner_attempts as att  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
import test_110_caverns_review as CR  # noqa: E402
import test_110_defence_works as DW  # noqa: E402
import test_110_defence_breach as DB  # noqa: E402

DAY, SITE, py = 1200, CR.SITE, CR.py


# ---- the outside review ------------------------------------------------------------------------------------------

@test("gates 1: a dig job the game keeps without an error (removeJob false) is not said to be gone: the plan and its pieces stay")
def _():
    f = CR.Joined(lag=99)
    f.play(6)
    f.W.mods["ai-cavern-way"].dfhack.job.removeJob = f.lua.eval("function() return false end")
    f.W.mods["ai-builder"].qf_try = f.lua.eval("function() return false end")
    d = f.W.site[SITE]
    cell = f.lua.table_from([f.lua.table_from({"x": 0, "y": 0, "text": "i"})])
    for _i in range(4):
        r = py(f.W.mods["ai-cavern-dig"].refused(d, cell, d.plan.top.z - 3, False, f.W.now, 0))
    assert not r.get("given_up") and "would not come off" in r["error"] and f.W.site[SITE].plan is not None, r


@test("gates 5: a raised bridge with its lever lost is ordered down once a day, not at every beat, and again if it still stands")
def _():
    w = DW.line()
    DW.shut(w)
    w.W.foe(*DW.FOE)
    DW.look(w)
    assert DW.bridge(w) is True
    next(b for b in w.W.bld.values() if b.n == "lever").gone = True
    w.lua.execute("local W = ...; W.asked = 0; W.WK.GAME.unbuild = function() W.asked = W.asked + 1 return true end", w.W)
    t = w.W.tick
    DW.look(w, 10)
    assert w.W.asked == 1, w.W.asked
    w.W.tick = t + DAY + 1
    DW.look(w)
    assert w.W.asked == 2, w.W.asked


@test("gates 6: while its plug is taken away the way is shut for a danger near it, whoever is out; for one farther off or a beast below "
      "only with nobody beyond; else left open")
def _():
    import planner_cavern_plug as PP
    s = {"date": {"year": 1, "tick": 0}, "threats": {}, "others_on_map": {}, "deep": {}, "lures": {}, "settings": {}}
    plug = {"x": 1, "y": 1, "z": 1, "elevation": 1, "state": "removing"}

    def steps(d=None, beyond=0, **more):
        w = {"state": "ready", "breached": True, "gate": "open", "open_for": "plug", "plug": plug, "beyond": beyond,
             "dangers": [{"id": 7, "name": "a troll", "d": d}] if d else []}
        out = []
        assert PP.plug_rule({**s, **more}, dict(PLANNER_CONFIG), w, out, [], Memory()) is True
        return [(p.rule, p.action["step"], p.priority) for p in out]
    shut = [("cavern_way_shut", "shut", 0)]
    assert steps() == [] and steps(35) == []
    assert steps(8) == shut and steps(8, 2) == shut
    assert steps(20) == shut and steps(20, 1) == []
    beast = {"deep": {"dangers": [{"name": "Fire Eye", "layer": "Cavern1"}]}}
    assert steps(**beast) == shut and steps(beyond=1, **beast) == []


@test("gates 6: somebody under the raised drawbridge: the plug's builders wait, no failure is booked and no lever pulled")
def _():
    f = CR.Joined()
    assert f.play(336, CR.READY) is not None
    p, d, plug = f.plan(), f.W.site[SITE], f.W.mods["ai-cavern-plug"]
    t2 = p["tunnel"][1]
    f.tiles[t2["x"], t2["y"], t2["z"]] = f.lua.table_from({"shape": "WALL", "material": "CONSTRUCTION"})
    d.plug = f.lua.table_from(t2)
    f.groups = None
    f.W.mods["ai-gates"].bridge_hold = f.lua.eval("function() return true, 'own on it' end")
    r = py(plug.step(d, f.W.env.status(d), False, f.W.now))
    assert r["ok"] is False and r.get("waiting") and "own on it" in r["error"] and f.report()["bridge_up"], r
    f.W.mods["ai-gates"].bridge_hold = f.lua.eval("function() return false end")
    assert py(plug.step(d, f.W.env.status(d), False, f.W.now))["stage"] == "open_for_plug"


@test("gates 7: the game takes no reinforced wall: a plain one closes the hole at the same step")
def _():
    w = DB.staged()
    w.W.foe()
    DB.shut(w, "open")
    w.W.bars = 60
    real = w.W.BR.GAME.wall
    w.W.BR.GAME.wall = lambda p, strong: False if strong else real(p, strong)
    r = w.act("defence_mend")
    assert r["ok"] is True and r["walls"] >= 1, r


@test("gates 11, 12: a report walks the job list once for all the seal's walls; a wall that can't be marked for removal is said")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    r = lua.execute(r"""
local src = ...
local walks, memo = 0, {}
local e = setmetatable({}, {__index = _G})
e.df = {tile_dig_designation = {No = 0}, job_type = {RemoveConstruction = 5}, global = {world = {jobs = {list = {}}}}}
e.dfhack = {maps = {getTileFlags = function() return {dig = 0} end}}
e.require = function() return {listpairs = function() walks = walks + 1; return ipairs({{job_type = 5, pos = {x = 3, y = 1, z = 1}}}) end} end
e.reqscript = function() return {report_memo = function(key, fn) memo[key] = memo[key] or fn(); return memo[key] end} end
local F = setmetatable({}, {__index = e})
assert(load(src, 'seal', 't', F))()
local out = {}
for x = 1, 5 do out[x] = F.GAME.removing({x = x, y = 1, z = 1}) end
return {walks = walks, out = out}""", (ROOT / "lua" / "ai-feat-seal.lua").read_text(encoding="utf-8"))
    assert r.walks == 1 and [r.out[i] for i in range(1, 6)] == [False, False, True, False, False], r.walks
    import planner_seal_proof as SP
    for failed, said in ((2, 1), (None, 0)):
        notes, out = [], []
        SP.down_rule({"threats": {"sealed": {}}, "seal_walls": {"walls": 2, "down_failed": failed}}, None, out, notes)
        assert len(out) == 1 and len(notes) == said, notes


# ---- the loops ---------------------------------------------------------------------------------------------------

@test("the archers' wall: a step done and undone again counts on (it was asked for without end); each rest is twice the last")
def _():
    import planner_fortify as F
    m, now, cfg = Memory(), 100_000_000, dict(PLANNER_CONFIG)
    e = {"id": 1, "x": 1, "y": 2, "z": 3, "carve": 0, "smooth": 1, "dig": 0, "fortifications": 0}
    turns, asked, t = [e, dict(e, smooth=0, carve=1)], [], now
    for i in range(0, 700, 4):
        q = turns[(i // 4) % 2]
        t = now + i * DAY
        if not F.resting(q, F.step_of(q), m, cfg, t):
            asked.append(i)
            F.note_fortify(N(action={"type": "fortify_post", "entrance_id": 1}), {"ok": True, "step": "smooth"}, {"siege": {"entrances": [q]}}, m, t)
    assert len(asked) <= 12 and asked[5] <= 24 and asked[6] >= 84, asked
    rests = [b - a for a, b in zip(asked[4::2], asked[6::2])]
    assert rests[1] >= 1.8 * rests[0], (asked, rests)
    done = dict(e, fortifications=1)
    assert not F.resting(done, "smooth", m, cfg, t), "an opening more: begun again"
    old = Memory()                                          # (a save of before)
    old.repeat_book["fortify"] = {"1,2,3": {"sig": "smooth 0", "n": 3, "at": now}}
    assert F.resting(e, "smooth", old, cfg, now + 80 * DAY) and not F.resting(e, "smooth", old, cfg, now + 85 * DAY)


def play(action, check, days=336, lose=(), rule="r"):
    """A rule that asks each day it may; the days it was let go. lose: days on which the attempt ledger's record is gone."""
    q = {"file": "t.py", "package": "1", "title": "", "done": "", "switches": [], "base": False, "survival": None, "needs": [], "measures": [], "effects": [
        {"action": action["type"], "what": "it is so", "check": check, "when": None, "rule": None, "within_days": 28.0, "hold_days": 3.0, "class": "works"}]}
    real, m, went, key, cfg = effects.load, Memory(), [], f"R3#{id(action)}#{len(lose)}", {}
    effects.load = lambda *a, **k: [q]
    p = N(action=action, rule=rule, priority=5, reason="")
    try:
        for d in range(days):
            s = {"date": {"year": 250, "tick": d * DAY}, "tier": "daily", "dwarves": {"total": 7}, "day": d, "asked": len(went)}
            L.cycle(s, key, cfg, m)
            if d in lose:
                att.ledger_book(m).clear()
            now = 250 * 336 * DAY + d * DAY
            if att.ledger_wait(m, p, s, now, cfg):
                continue
            went.append(d)
            att.record_attempt(m, p, {"ok": True}, now, s, cfg)
            L.note_actions([(p, {"ok": True})], s, key, cfg)
        return went
    finally:
        effects.load = real
        L._FORTS.pop(key, None)


NEVER = lambda b, n, a, r: False  # noqa: E731


@test("ordered and never seen: after the rest one ask, not three, and the next rest is twice as long, also when the attempt ledger's record was lost")
def _():
    went = play({"type": "place_siege_shop", "entrance_spot": "1,2,3"}, NEVER)
    assert len(went) <= 8, went
    after = [b - a for a, b in zip(went, went[1:]) if b - a > 7]
    assert after[0] <= 32 and after[1] >= 50 and after[2] >= 80, (went, after)
    lost = play({"type": "place_siege_shop", "entrance_spot": "1,2,3"}, NEVER, lose=(after[0] + 3,))
    assert len(lost) <= len(went) + 1, (went, lost)
    # it came after all: nothing is held against it any more
    came = play({"type": "place_siege_shop", "entrance_spot": "1,2,3"}, lambda b, n, a, r: n["day"] >= 60, days=200)
    assert len([d for d in came if d > 110]) > 60, came


@test("the cavern way: a step before the rock is open rests, named; what shuts, plugs, opens or stands past the breach never does")
def _():
    import planner_cavern_way as CW
    assert "cavern_way" not in L.HOLD
    assert len(play({"type": "cavern_way", "step": "build", "next": "breach 9"}, NEVER)) <= 8
    for a in ({"step": "build"}, {"step": "shut", "shut": True}, {"step": "plug"}, {"step": "open", "why": "stranded"}):
        assert len(play({"type": "cavern_way", **a}, NEVER, days=60)) == 60, a
    w = {"breached": False, "bridge_id": 9}
    assert CW._next(w, "breach")["next"] == "breach 9" and CW._next({**w, "bridge_id": 10}, "breach")["next"] == "breach 10"
    for x, st in ((w, "dig"), ({**w, "breached": True}, "bridge"), ({}, "breach"), (w, "door")):       # (dig: a call a level; open rock: it guards)
        assert "next" not in CW._next(x, st), (x, st)


@test("a siege workshop that stands and is gone again within two weeks was never 'seen done'")
def _():
    e = next(x for x in effects.load(again=True) if x["base"] and any(q["action"] == "place_siege_shop" for q in x["effects"]))
    assert next(q for q in e["effects"] if q["action"] == "place_siege_shop")["hold_days"] >= 14


if __name__ == "__main__":
    finish()
