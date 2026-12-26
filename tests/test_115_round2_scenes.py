"""(0.115, second round, scenes) The bench lets nobody out of a cell and puts no patient outside; its gates' giving back and the next
hold never meet; its verdicts take no chain for a wall and no old look for a new one.

    python tests/test_115_round2_scenes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_106_scenario import lua_world, track  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402
from test_113_hole_scenes import ticks  # noqa: E402

import scenario_dangers as SDA  # noqa: E402
import scenario_staging as SS  # noqa: E402

DAY = 1200


@test("stranded: never the walled-in vampire, one in a cell, a bloodsucker, a patient, one unconscious, a mother; not read: nobody")
def _():
    need_lua()

    def picked(change):
        ask, w, env, _b = lua_world()
        env["load"]("local W, env = ... " + change, "c", "t", env)(w, env)
        r = ask("strand", args={"count": 2}, dry=True)
        return r.get("units") or r["error"]
    assert picked("") == [2, 3]
    for change in ("W.walled['2'] = {mad = 'vampire', key = 'k'}", "W.kept[2] = true", "W.units[2].counters.unconscious = 90",
                   "env.dfhack.units.isBloodsucker = function(u) return u.id == 2 end", "env.dfhack.units.isSane = function(u) return u.id ~= 2 end",
                   "W.units[2].health = {flags = {needs_healthcare = true, rq_diagnosis = true}}",
                   "env.dfhack.units.isBaby = function(u) return u.id == 1 end; W.units[1].relationship_ids = {Mother = 2}",
                   "env.dfhack.maps.getWalkableGroup = function(p) return p.x == 12 and 9 or p.x >= 50 and 2 or 1 end"):
        assert picked(change) == [3, 4], (change, picked(change))
    assert picked("W.units[2].health = {flags = {needs_healthcare = true}}") == [2, 3], "infected and walking about: no patient"
    assert "could not be read" in picked("W.kept = 'error'")


@test("stranded: walled in between the asking and the tick the gates stand shut: another goes out")
def _():
    need_lua()
    ask, w, env = borrow("test_115_staging_hold")["world"]()
    ask("strand", args={"count": 2})
    env["load"]("local W = ... W.walled['2'] = {mad = 'vampire'}", "c", "t", env)(w)
    ticks(w, 120)
    assert w.units[2].pos.x == 12 and w.units[3].pos.x >= 50 and w.units[4].pos.x >= 50


@test("shut_out: one wounded, or the squad left, while the gates went up: chosen anew; too few by then: nobody is put out")
def _():
    need_lua()

    def scene(change):
        s = borrow("test_111_bench_scenes")["Scene"]()
        for i, sq in ((2, 5), (3, 5), (4, 6), (5, 6), (6, 6), (7, 6), (8, 6)):
            s.g.men[i - 1].military.squad_id = sq
        s.W.no_spot = None
        s.W.T.surface_spot = s.g.lua.eval("function() return {x = 100, y = 5, z = 10} end")
        old = s.W.T.hold_shut

        def hold(g, lst, act):
            def now(*a):
                change(s)
                return act(*a)
            return old(g, lst, now)
        s.W.T.hold_shut = hold
        return s, s.ask("shut_out")
    s, r = scene(lambda s: s.X.__setitem__("unfit", s.g.lua.eval("{[2] = true}")))
    assert r["ok"] and r["men"] == [4, 5] and s.g.men[1].pos.x < 50 and s.g.men[3].pos.x >= 100, r
    s, r = scene(lambda s: s.X.__setitem__("unfit", s.g.lua.eval("{[2] = true, [4] = true, [5] = true, [6] = true}")))
    assert r["rejected"] and all(m.pos.x < 50 for m in s.g.men), r


@test("one walled in or in a cell is nobody cut off, nobody beyond the gates, and holds no beast off")
def _():
    need_lua()
    ask, w, env, _b = lua_world()
    w.G.GATES.inside[13] = None
    assert ask("watch")["beyond"] == [3]
    w.walled["3"] = env["load"]("return {mad = 'vampire'}")()
    assert not ask("watch")["beyond"]
    s = borrow("test_111_bench_scenes")["Scene"]()
    s.W.T.kept_now = s.g.lua.eval("function() return {} end")
    s.W.T.group = s.g.lua.eval("function(p) return p.x == %d and 9 or 1 end" % s.g.men[2].pos.x)
    assert s.ask("held")["cut"] == 1
    s.W.T.kept_now = s.g.lua.eval("function() return {[3] = true} end")
    assert s.ask("held")["cut"] == 0


# --- the gates ---------------------------------------------------------------------------------------------------

def hold():
    H = borrow("test_115_staging_hold")
    return H, *H["world"](two=True)


@test("the gates: one that will not come down again: no new hold till the giving back is over; then one begins")
def _():
    need_lua()
    H, ask, w, env = hold()
    w.outside = True
    w.block = env["load"]("return {[50] = true}")()
    ask("strand", args={"count": 2})
    ticks(w, 120)                                       # (51 is up, 50 is stood on)
    real = w.G.set_entrance
    w.G.set_entrance = env["load"]("local r, W = ... return function(e, c) if not c and e.id == 3 then table.insert(W.calls, 'open 3') return end return r(e, c) end")(real, w)
    w.G.GATES.opening = env["load"]("return {[1] = true}")()          # the fort opens the other: the hold is let go
    w.B[50].gate_flags.lowering = True
    ticks(w, 20)
    w.B[50].gate_flags.lowering = False
    w.G.GATES.opening = env["load"]("return {}")()
    n = len(w.calls)
    for _i in range(8):                                 # past the 600 ticks of rest, 51 still up
        ticks(w, 90)
        r = ask("strand", args={"count": 2})
        assert r["rejected"], r
    assert not H["pulls"](w, n) and "being opened again" in r["error"], (r, list(w.calls.values())[n:])
    ticks(w, 400)
    ask("strand", args={"count": 2})
    assert H["pulls"](w, n), "given up: the next try may begin"


@test("the gates: a danger about when the hold is let go: the scene opens none")
def _():
    need_lua()
    _H, ask, w, env = hold()
    ask("strand", args={"count": 2})
    n = len(w.calls)
    env["load"]("local W, env = ... env.dfhack.units.teleport = function() W.danger[4] = true return false end", "c", "t", env)(w, env)
    ticks(w, 200)                                       # (the staging fails half way, an enemy about by then)
    assert w.danger[4] is True and w.B[50].gate_flags.raised is True
    w.let_in = env["load"]("return function() end")()
    ticks(w, 100)
    assert not [c for c in list(w.calls.values())[n:] if c.startswith("open")], list(w.calls.values())[n:]


@test("the gates: a bridge never free, the bench asking on and on: let go after two days, and told")
def _():
    need_lua()
    _H, ask, w, env = hold()
    w.let_in = env["load"]("return function() end")()
    w.block = env["load"]("return {[50] = true}")()
    said = []
    for _i in range(30):
        said.append(ask("strand", args={"count": 2})["error"])
        ticks(w, 100)
    assert any("did not shut in 2400 ticks" in x for x in said), said[-3:]
    assert w.B[51].gate_flags.raised is False, "the other is down again"


# --- reach -------------------------------------------------------------------------------------------------------

@test("reach: a miner breaches the rock by the lake, a shaft is dug down to it: known at the next look, not a day later")
def _():
    need_lua()
    S = borrow("test_115_staging_scenes")
    w = S["lake"]()
    assert w.reach(20, 3, 9) is False
    w.t = 100
    w.set(0, 0, 10, "FLOOR", False, 1)
    assert w.reach(20, 3, 9) is True
    w = S["lake"]()
    w.set(5, 5, 11, "FLOOR", False, 0)
    assert w.reach(20, 3, 9) is False
    w.t = 100
    w.set(5, 5, 11, "RAMP_TOP", True, 0)
    w.set(6, 6, 11, "FLOOR", False, 1)
    assert w.reach(20, 3, 9) is True


@test("reach: a flier on a ledge of its own: over open air into the fort; a wall between: shut out; too much air: not known")
def _():
    need_lua()
    S = borrow("test_115_staging_scenes")

    def ledge(gap="EMPTY"):
        w = S["lake"]()
        w.set(1, 40, 10, "WALL", False, 0)
        w.set(1, 40, 9, "WALL", False, 0)
        w.set(1, 3, 10, "FLOOR", False, 7)
        w.set(4, 6, 10, gap, False, 0)
        w.set(7, 8, 10, "FLOOR", False, 8)             # another ledge between
        w.set(9, 12, 10, gap, False, 0)
        w.set(13, 14, 10, "FLOOR", False, 1)
        return w
    assert ledge().reach(2, 3, 10, True) is True
    assert ledge("WALL").reach(2, 3, 10, True) is False or ledge("WALL").reach(2, 3, 10, True)[0] is None
    w = ledge()
    w.set(9, 9, 10, "WALL", False, 0)
    w.e.MOST = 5
    assert w.reach(2, 3, 10, True)[0] is None
    ask, w, env, _b = lua_world()
    b = ask("beast_cavern")["units"][0]
    env.dfhack.maps.getWalkableGroup = lambda p, x=w.units[b].pos.x: 7 if p.x == x else 2 if p.x >= 50 else 1
    assert ask("watch", units=[b])["staged"][0]["reach"] is False
    w.units[b].enemy.caste_flags = env["load"]("return {FLIER = true}")()
    real = env.reqscript
    said = env["load"]("return {reach = function(_, _, _, air) return air end}")()
    env.reqscript = lambda n: said if n == "ai-scenario-reach" else real(n)
    assert ask("watch", units=[b])["staged"][0]["reach"] is True


# --- the verdicts -------------------------------------------------------------------------------------------------

def vampire(*looks, final=True):
    tr, b = track("vampire")
    for i, w in enumerate(looks):
        tr.update({**b, "tick": b["tick"] + (i + 1) * DAY, "staged": [{"id": 900, "found": True, "dead": False, "active": True, "citizen": True,
                                                                     "reach": False, "walled": True, **w}]})
    return SDA._vampire(tr, tr.rule, final)


@test("vampire: chained at the deadline is no pass; the days in chains are not the wall's; somebody shut in with him is a fail; a job is told")
def _():
    chained = {"held": True, "reach": True, "walled": False}
    got = vampire(chained)
    assert got[0] == "fail" and "a sentence ends" in got[1][0], got
    assert vampire(*[{"held": True, "walled": None}] * 6, {})[0] == "fail"
    assert vampire(chained, {}, {}, {}, {}, final=False)[0] == "pass", "let out, and walled in then"
    assert vampire(*[{"with": 7}] * 6, final=False) is None and "unit 7" in vampire(*[{"with": 7}] * 6)[1][0]
    got = vampire(*[{}] * 5, {"job": "StoreItemInStockpile"})
    assert got[0] == "pass" and "StoreItemInStockpile" in got[1][0], got


@test("a line in a fort with no gate yet, or with a way in that has none yet: played after the others, not dropped; every way gated and refused: dropped")
def _():
    class Slot:
        def __init__(self, ways, ungated):
            self.ways, self.ungated = ways, ungated

        def ask(self, _op, args, **_q):
            return {"ok": True, "rows": [{"ok": False, "why": "a stair"}]} if "at" in args else {"ok": True, "ways": self.ways, "ungated": self.ungated}

    def check(ways, ungated=0):
        t = [0.0]
        c = SS.Check(Slot(ways, ungated), ["line"], {}, lambda: t[0], lambda n: t.__setitem__(0, t[0] + n), lambda *_: None)
        return c.run(lambda: None, 20)
    c = check([])
    assert not c.never and c.later == {"line"}, c.said
    c = check([{"at": "1,2,3", "ai": True}], 1)
    assert not c.never and c.later == {"line"} and "a stair" in c.said["line"][1], c.said
    assert set(check([{"at": "1,2,3", "ai": True}]).never) == {"line"}


# --- the refuge -----------------------------------------------------------------------------------------------------

@test("refuge: the beast close enough, a straggler near it: the bridge's time is not lengthened as well")
def _():
    need_lua()
    s, _r, beast = borrow("test_113_refscene_refuge")["staged"]()
    w = s.X.works[1]
    w.inside, w.hiders = 7, 8
    men = [s.g.men[i] for i in (5, 6, 7, 8)]
    for m in men:
        m.military.squad_id = 5
    both = 0
    for i in range(240):
        t = s.told()["scene"] if i else {}
        before = (t.get("near_ticks") or 0, t.get("waited") or 0)
        if t.get("pressed_at") and not t.get("gone_at"):
            beast.pos.x, beast.pos.y = 23, 5             # stands 8 from the mouth, one of ours 3 from it, and no other place
            for m, (x, y) in zip(men, ((10, 0), (20, 0), (10, 10), (20, 10))):
                m.pos.x, m.pos.y = x, y
        s.W.run(25)
        t = s.told()["scene"]
        both += (t.get("near_ticks") or 0) > before[0] and (t.get("waited") or 0) > before[1]
    assert t.get("near_ticks") and not both, (both, t)


@test("children: every look found them idle (DFHack writes the empty count as a list): 0% on errands outside, not 'not measured'")
def _():
    from effects.people_children import _errands_out as share
    assert share({"children": {"seen": {"by": [], "idle": 100, "errands_out": 0}}}) == 0
    assert share({"children": {"seen": {"idle": 100}}}) is None and share({"children": {"seen": {"by": [], "idle": 10}}}) is None


if __name__ == "__main__":
    finish()
