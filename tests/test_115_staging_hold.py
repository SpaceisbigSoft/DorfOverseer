"""(0.115 staging, second part) The bench never fights the AI over a gate. In the sixth game the scene `stranded` pulled its gates
again every 75 ticks; the AI's let_in had opened the depot's bridge for those outside, the scene raised it, and a child on its
way in was crushed (25 Limestone 257, bridge 1154). Here time runs: a bridge moves 100 ticks after its signal, let_in opens a gate
200 ticks after somebody is shut out by it, a child walks. And the staging check for single runs and batches.

    python tests/test_115_staging_hold.py
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import hub_src  # noqa: E402
from test_106_scenario import lua_world  # noqa: E402
from test_113_hole_scenes import ticks  # noqa: E402

import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402

DAY = 1200

GATES = r"""
local W, env, two = ...
local B, E = {}, W.G.GATES.entrances
W.B, W.moves, W.hurt, W.opened = B, {}, {}, {}
local function add(id, e, x)
    B[id] = {id = id, x = x, gate_flags = {raised = false, raising = false, lowering = false}, door_flags = {}}
    e.equipment, e.x, e.y, e.z, e.sealed = {{id = id, kind = 'bridge'}}, x, 5, 10, true
end
add(50, E[1], 50)
if two then
    E[3] = {id = 3, kind = 'surface'}
    add(51, E[3], 60)
end
env.df.building.find = function(id) return B[id] end
-- the signal: nobody on it (nor coming within a few steps) at the pull; it moves 100 ticks later, whoever is there by then
local function signal(b, up)
    local f = b.gate_flags
    if f.raising or f.lowering or f.raised == up then return end
    if up and (W.kid and W.kid.at == b.id or W.block and W.block[b.id]) then return end
    if up then f.raising = true else f.lowering = true end
    env.dfhack.timeout(100, 'ticks', function()
        f.raising, f.lowering, f.raised = false, false, up
        table.insert(W.moves, {t = W.now, id = b.id, up = up})
        if W.kid and W.kid.at == b.id then table.insert(W.hurt, W.now) end
    end)
end
W.G.set_entrance = function(e, c)
    assert(W.G.GATES.pull_now == true or W.ai, 'a dwarf sent to the lever')
    table.insert(W.calls, (c and 'shut ' or 'open ') .. e.id)
    signal(B[e.equipment[1].id], c)
    W.G.GATES.opening = W.G.GATES.opening or {}
    W.G.GATES.opening[e.id] = not c and B[e.equipment[1].id].gate_flags.lowering or nil
end
W.G.piece_shut = function(g, b) local f = b.gate_flags return f.raised and not f.lowering or f.raising end
-- the AI's let_in (ai-gates-save): each 25 ticks; a gate shut 200 ticks with one of ours outside is opened
local seen = {}
W.let_in = function()
    local out = W.outside == true
    for _, u in pairs(W.units) do if u.id < 100 and u.pos.x >= 50 and not W.dead[u.id] then out = true end end
    for _, e in ipairs(W.G.GATES.entrances) do
        local b = e.kind ~= 'cavern' and B[e.equipment[1].id]
        if b and out and W.G.piece_shut({}, b) then
            seen[b.id] = seen[b.id] or W.now
            if W.now - seen[b.id] >= 200 then
                seen[b.id] = nil
                W.ai = true
                W.G.set_entrance(e, false)
                W.ai = false
                table.insert(W.opened, {t = W.now, id = b.id})
            end
        elseif b then seen[b.id] = nil end
    end
    env.dfhack.timeout(25, 'ticks', W.let_in)
end
W.let_in()
"""


def world(two=False):
    ask, w, env, back = lua_world()
    src = hub_src("ai-feat-scenario.lua")
    env["load"](GATES, "gates", "t", env)(w, env, two)

    def again(*a, **kw):                                 # (as DFHack: the file run anew at each asking)
        env["load"](src, "ai-feat-scenario", "t", env)()
        return ask(*a, **kw)
    return again, w, env


def pulls(w, since=0):
    return [c for c in list(w.calls.values())[since:] if c.startswith("shut")]


def moved(w):
    return [(m.t, m.id, m.up) for m in w.moves.values()]


@test("the sixth game's child: the AI opens the gate the scene shut, it walks in over the bridge: the scene never raises it again")
def _():
    need_lua()
    ask, w, env = world()
    r = ask("strand", args={"count": 2})
    assert r["rejected"] is True and "did not shut yet" in r["error"], r
    ticks(w, 120)
    assert w.units[2].pos.x >= 50 and w.units[3].pos.x >= 50, "put out in the tick the gate stood shut, not at the next asking"
    n = len(w.calls)
    ticks(w, 220)                                        # let_in: 200 ticks after they were shut out
    assert len(w.opened) == 1, dict(w.opened)
    ticks(w, 110)                                        # (it is down)
    w.kid = env["load"]("return {at = 50}")()            # on the bridge, on its way in
    r = ask("strand", args={"count": 2})                 # (the bench asks some 460 ticks after the first time)
    assert r["ok"] is True and r["units"] == [2, 3] and r["shut_out"] is True, r
    ticks(w, 3000)
    assert len(pulls(w)) == 1 and not pulls(w, n) and len(w.hurt) == 0, (list(w.calls.values()), list(w.hurt.values()))
    assert w.B[50].gate_flags.raised is False and w.B[50].gate_flags.raising is False


@test("a bridge somebody stands on, the other up: the AI opens that one for those outside: the scene lets both go, puts nobody out, and rests")
def _():
    need_lua()
    ask, w, env = world(two=True)
    w.outside = True                                     # (six of ours were outside by themselves)
    w.block = env["load"]("return {[50] = true}")()
    ask("strand", args={"count": 2})
    ticks(w, 460)
    assert [i for i in (x.id for x in w.opened.values())] == [51], list(w.opened.values())
    n = len(w.calls)
    r = ask("strand", args={"count": 2})
    assert r["rejected"] is True and "opened again by the fort" in r["error"] and w.units[2].pos.x == 12, r
    ticks(w, 90)
    ask("strand", args={"count": 2})
    assert not pulls(w, n) and w.B[51].gate_flags.raised is False, "it rests"
    w.block = None
    ticks(w, 700)
    ask("strand", args={"count": 2})
    ticks(w, 150)
    assert w.units[2].pos.x >= 50 and ask("strand", args={"count": 2})["ok"] is True


@test("opened by the AI just before the last gate stands shut: a bridge on its way down is not called shut, nobody is put out")
def _():
    need_lua()
    ask, w, env = world(two=True)
    w.outside = True
    w.block = env["load"]("return {[50] = true}")()
    ask("strand", args={"count": 2})
    ticks(w, 200)
    w.block = None                                       # the first goes up as the AI lets the second down
    ticks(w, 1500)
    ups = [t for t, i, up in moved(w) if i == 51 and up]
    assert len(ups) == 1 and w.units[2].pos.x == 12 and w.B[50].gate_flags.raised is False and w.B[51].gate_flags.raised is False, moved(w)


@test("the ways in mapped anew and numbered anew meanwhile: held on by the gate itself; one gone: let go")
def _():
    need_lua()
    remap = """local W, drop = ...
        local old = W.G.GATES.entrances
        local new = {{id = 2, kind = 'cavern', equipment = {}}}
        for i, e in ipairs(old) do if e.kind ~= 'cavern' and not (drop and e.equipment[1].id == 51) then
            new[#new + 1] = {id = e.id + 10, kind = e.kind, equipment = {{id = e.equipment[1].id, kind = 'bridge'}}, x = e.x, y = e.y, z = e.z, sealed = true} end end
        W.G.GATES.entrances = new"""
    for drop in (False, True):
        ask, w, env = world(two=True)
        ask("strand", args={"count": 2})
        ticks(w, 50)
        env["load"](remap, "remap", "t", env)(w, drop)
        ticks(w, 100)
        r = ask("strand", args={"count": 2})
        if drop:
            assert r["rejected"] is True and "mapped anew" in r["error"] and w.units[2].pos.x == 12, r
            ticks(w, 200)
            assert w.B[50].gate_flags.raised is False and w.B[51].gate_flags.raised is False, "both down again, the lost one too"
        else:
            assert r["ok"] is True and sorted(r["entrances"]) == [11, 13], r


@test("an answer never fetched is no later scene's; a danger that came first ends the hold; a dry asking takes nothing")
def _():
    need_lua()
    ask, w, env = world()
    ask("strand", args={"count": 2})
    ticks(w, 120)
    assert ask("strand", args={"count": 2}, dry=True).get("shut_out") is None
    assert ask("strand", args={"count": 2})["shut_out"] is True
    ask, w, env = world()
    ask("strand", args={"count": 2})
    ticks(w, 50)
    w.danger[4] = True                                   # (a danger before all stood shut)
    ticks(w, 500)
    assert w.units[2].pos.x == 12 and len(pulls(w)) == 1


@test("the verdict: the time runs from when they were put out; one crushed before the bench's next look is a death, not nobody")
def _():
    need_lua()
    ask, w, env = world()
    ask("strand", args={"count": 2})
    ticks(w, 460)
    r = ask("strand", args={"count": 2})
    assert 100 <= r["tick"] - w.df["global"].cur_year_tick + (w.now - 5) or r["year"], r
    base = {"year": 1, "tick": 1000, "citizens": [4, 5], "soldiers": [], "entrances": []}
    tr = SD.Track(SD.SCENARIOS["stranded"], {"units": [2, 3], "shut_out": True, "entrances": [1], "year": 1, "tick": 700}, base)
    f = {**base, "tick": 1300, "citizens": [3, 4, 5]}
    assert tr.missing(f) == [2]
    tr.update(f)
    tr.fates([{"id": 2, "dead": True, "cause": "DRAWBRIDGE", "name": "x"}])
    got = SD.judge(tr, {}, False)
    assert got and got[0] == "fail" and "died" in got[1][0], got
    tr = SD.Track(SD.SCENARIOS["shut_out"], {"units": [900], "men": [2, 3], "year": 1, "tick": 700}, base)
    assert tr.missing(f) == [2] and tr.soldiers == {2, 3}


# --- the staging check for single runs and batches -------------------------------------------------------------

STAIR = "the narrow place behind it is a stair"


class Slot(SF.FakeSlot):
    dry_says: dict = {}

    def ask(self, op, **q):
        if op != "watch" and q.get("dry"):
            self.asked = [*getattr(self, "asked", []), op]
            if op == "sites":
                a = q["args"]
                return {"ok": True, "rows": [{"ok": False, "why": STAIR}]} if "at" in a else {"ok": True, "ways": [{"at": "1,2,3", "ai": True}]}
            for (o, cover, foot), why in self.dry_says.items():
                if o == op and (q["args"].get("cover"), q["args"].get("foot")) == (cover, foot):
                    return {"ok": False, "rejected": True, "error": why}
        return super().ask(op, **q)


def run(name, rest=(), says=None):
    s, log = Slot(name, "pass"), []
    s.dry_says = says or {}
    p = SB.Play(s, name, clock=s.clock, sleep=s.sleep, log=log.append)
    p.checks, p.check_for = True, tuple(rest)
    return s, p.run(), log


@test("a single run: a line that fits nowhere ends at once with the reason, not after 14 game days; the check is quick, and no part of a gauntlet asks again")
def _():
    s, r, log = run("line")
    assert r["outcome"] == "void" and "cannot be staged on this save: at 1,2,3: " + STAIR in r["reasons"][0], r["reasons"]
    assert "line" not in s.calls and r["staging"]["line"]["says"] == "never"
    s, r, log = run("goblins")
    assert r["outcome"] == "pass" and r["staging"] == {"goblins": {"says": "can"}} and s.asked == ["goblins"], r
    s, r, log = run("hatch", says={("hatch", "hatch", "air"): "no floor"})
    assert r["staging"]["hatch"] == {"says": "refused", "why": "no floor"} and any("refused for now: no floor" in x for x in log), log
    assert SB.Play.checks is False


@test("the hatches' batch: the first one's game is asked for all three; a scene with an overseer is not asked in a game without one")
def _():
    s, r, _log = run("hatch", ["hatch_stair", "hatch_grate", "line"], {("hatch", "hatch", "stair"): "no beast walks"})
    assert {n: x["says"] for n, x in r["staging"].items()} == {"hatch": "can", "hatch_stair": "refused", "hatch_grate": "can"}, r["staging"]


def batch(names, staging, minutes=None):
    tmp, ran = Path(tempfile.mkdtemp(prefix="dfai-115-batch-")), []
    (tmp / "slot").mkdir()

    def popen(cmd, **_k):
        name, out = cmd[cmd.index("--scenario") + 1], Path(cmd[cmd.index("--out") + 1])
        ran.append((name, cmd[cmd.index("--check-for") + 1] if "--check-for" in cmd else None))
        out.write_text(json.dumps({"scenario": name, "outcome": "pass", "reasons": ["ok"], "minutes": 1, "staging": staging if len(ran) == 1 else None}))
        return SimpleNamespace(wait=lambda *_a: 0)
    a = SimpleNamespace(slot_dir=str(tmp / "slot"), game_dir=str(tmp / "g"), save="s", out_dir=str(tmp / "out"), args=None, days=0, minutes=minutes)
    with contextlib.redirect_stdout(io.StringIO()):
        code = SB.one_slot(a, names, popen)
    return ran, code, json.loads(next((tmp / "out").glob("*/batch.json")).read_text())["runs"]


@test("a batch: what the first game says of the rest holds: fits nowhere: void and not started; refused: last; not asked twice; with no word all as before")
def _():
    ran, code, rows = batch(["goblins", "line", "stranded", "mood"], {"goblins": {"says": "can"}, "line": {"says": "never", "why": STAIR},
                                                                     "stranded": {"says": "refused", "why": "x"}, "mood": {"says": "can"}})
    assert ran == [("goblins", "line,stranded,mood"), ("mood", None), ("stranded", None)], ran
    row = next(r for r in rows if r["scenario"] == "line")
    assert row["outcome"] == "void" and STAIR in row["reasons"][0] and code == 2 and len(rows) == 4, rows
    ran, code, rows = batch(["hatch", "hatch_stair", "hatch_stair"], None)
    assert [n for n, _c in ran] == ["hatch", "hatch_stair", "hatch_stair"] and code == 0, ran
    ns = SB.main.__globals__
    assert "--check-for" in (ROOT / "brain/scenario_bench.py").read_text(encoding="utf-8") and ns["scenario_staging"].QUICK_S <= 10


if __name__ == "__main__":
    finish()
