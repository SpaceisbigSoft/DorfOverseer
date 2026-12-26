"""(0.115 staging) Seven of thirteen scenes of the sixth game (0.114, fort B, 25 Dec 2026) were void because the bench could not
stage or judge them. Each is replayed here as its log shows it, and the staging check that asks all of them before the first.

    python tests/test_115_staging_scenes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import hub_src  # noqa: E402
from test_106_scenario import lua_world, track  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402
from test_113_hole_scenes import ticks  # noqa: E402

import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402
import scenario_scenes as SC  # noqa: E402

DAY = 1200


# --- stranded ------------------------------------------------------------------------------------------------

def anew():
    """The world of test_106, but each asking runs the file anew in its kept environment, as DFHack's run_script does."""
    ask, w, env, back = lua_world()
    src = hub_src("ai-feat-scenario.lua")

    def again(*a, **kw):
        env["load"](src, "ai-feat-scenario", "t", env)()
        return ask(*a, **kw)
    return again, w, env


@test("stranded: 'did not shut yet', then 21 times 'is shut already': each asking runs the file anew, and the hold was forgotten")
def _():
    need_lua()
    ask, w, env = anew()
    w.slow = True
    r = ask("strand", args={"count": 2})
    assert r["rejected"] is True and "did not shut yet" in r["error"], r
    w.bld.gate_flags.raised = True
    ticks(w, 460)                                        # (the bench asks every five seconds)
    r = ask("strand", args={"count": 2})
    assert r["ok"] is True and r["entrances"] == [1] and w.units[2].pos.x >= 50, r


@test("stranded: nobody asks any more: the gates the scene pulled are opened, though the file ran anew; kept over a load it holds nothing")
def _():
    need_lua()
    ask, w, env = anew()
    w.on_bridge = True
    ask("strand", args={"count": 2})
    ticks(w, 100)
    ask("strand", args={"count": 2})
    ticks(w, 4000)
    assert list(w.calls.values())[-1] == "open 1" and list(w.calls.values()).count("open 1") == 1, list(w.calls.values())
    ask, w, env = anew()
    w.slow = True
    ask("strand", args={"count": 2})
    for i in list(w.timers.keys()):
        w.timers[i] = None                               # another save is loaded: DFHack drops the timers
    w.now += 400
    assert env.holding() is False
    w.bld.gate_flags.raised = w.bld.gate_flags.raising = False
    n = len(w.calls)
    ask("strand", args={"count": 2})
    assert len(w.calls) > n, "pulled anew"


@test("stranded: one way in shut by the fort beside an open one is no hindrance; an unread one is, and is called that")
def _():
    need_lua()
    for shut, word in ((True, None), (None, "could not be read")):
        ask, w, env = anew()
        second = env["load"]("""local w, shut = ...
            local G, b = w.G.GATES, {id = 77, gate_flags = {raised = shut}, door_flags = {}}
            local find = df.building.find
            df.building.find = function(id) if id == 77 then if shut == nil then return nil end return b end return find(id) end
            table.insert(G.entrances, 1, {id = 9, kind = 'surface', x = 60, y = 9, z = 10, sealed = true, equipment = {{id = 77, kind = 'bridge'}}})
            """, "t", "t", env)
        second(w, shut)
        r = ask("strand", args={"count": 2})
        if word:
            assert word in r["error"] and w.units[2].pos.x == 12, r
        else:
            assert r["ok"] is True and sorted(r["entrances"]) == [1, 9], r


# --- beast_cavern --------------------------------------------------------------------------------------------

LAKE = r"""
local src = ...
local W = {t = 0, home = 1, reads = 0, tiles = {}, groups = {}}
local e = setmetatable({}, {__index = _G})
assert(load(src, 'ai-scenario-reach', 't', e))()
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.set = function(x1, x2, z, shape, wet, group, occ, shut)
    for x = x1, x2 do for y = 1, 5 do W.tiles[k(x, y, z)] = {shape = shape, wet = wet, occ = occ, shut = shut}; W.groups[k(x, y, z)] = group end end
end
e.GAME.now = function() return W.t end
e.GAME.tile = function(x, y, z) W.reads = W.reads + 1; if W.blind == k(x, y, z) then return nil end return W.tiles[k(x, y, z)] or {shape = 'WALL', wet = false} end
e.GAME.group = function(x, y, z) return W.groups[k(x, y, z)] or 0 end
W.reach = function(x, y, z, air) return e.reach(1, {x = x, y = y, z = z}, W.home, air) end
W.e = e
return W
"""


def lake():
    from lupa.lua53 import LuaRuntime
    w = LuaRuntime(unpack_returned_tuples=True).execute(LAKE, (ROOT / "lua/ai-scenario-reach.lua").read_text(encoding="utf-8"))
    w.set(1, 30, 10, "EMPTY", True, 0)                   # deep water over a bed one level down
    w.set(1, 30, 9, "FLOOR", True, 0)
    w.set(31, 40, 10, "FLOOR", False, 7)                 # its shore
    return w


@test("beast_cavern: set down on the shore (137), last seen in the lake (136), DF's walk area there is none: judged by the lake's shores")
def _():
    need_lua()
    w = lake()
    assert w.reach(20, 3, 9) is False, "every shore is the cavern's own: shut out"
    w.home = 7
    assert w.reach(20, 3, 9) is True, "the shore's area has become the fort's: it can walk in"
    w = lake()
    w.set(30, 30, 10, "EMPTY", True, 0, "Dynamic", True)       # (a shut floodgate ends the water as it ends a walk)
    w.home = 7
    assert w.reach(20, 3, 9) is False
    w = lake()                                           # up a shaft of open air into the fort: a flier's way alone
    w.set(5, 5, 11, "EMPTY", False, 0)
    w.set(6, 6, 11, "FLOOR", False, 1)
    assert w.reach(20, 3, 9) is False
    w = lake()
    w.set(5, 5, 11, "EMPTY", False, 0)
    w.set(6, 6, 11, "FLOOR", False, 1)
    assert w.reach(20, 3, 9, True) is True


@test("beast_cavern: what is not known stays unknown, and says why: too much water, an unread tile, no water and no floor beside it")
def _():
    need_lua()
    w = lake()
    w.e.MOST = 50
    got = w.reach(20, 3, 9)
    assert got[0] is None and "could not be followed" in got[1], got
    w = lake()
    w.blind = "25,3,9"
    assert w.reach(20, 3, 9)[0] is None
    w = lake()
    got = w.reach(90, 3, 9)
    assert got[0] is None and "no walk area" in got[1], got
    w = lake()                                           # the flood is kept while the beast stays in it, the shores are asked anew
    assert w.reach(20, 3, 9) is False
    n = w.reads
    w.home, w.t = 7, 300
    assert w.reach(10, 3, 9) is True and w.reads < 2 * n      # (0.115 review: what ended the flood is looked at anew, no more)


@test("(lua) the bench's own look asks it for the beast alone; the fort's own area unread is said; the verdicts by it: pass, fail, void with the reason")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    r = ask("beast_cavern")
    beast = r["units"][0]
    said = env["load"]("local a, b = ... return {reach = function(id, pos, home, air) return a, b end}", "t", "t", env)
    real = env.reqscript
    for answer, why, key, want in ((False, None, "reach", False), (True, None, "reach", True), (None, "the water", "unread", "the water")):
        env.reqscript = lambda n, m=said(answer, why): m if n == "ai-scenario-reach" else real(n)
        env.dfhack.maps.getWalkableGroup = lambda p, x=w.units[beast].pos.x: 0 if p.x == x else 2 if p.x >= 50 else 1
        row = ask("watch", units=[beast])["staged"][0]
        assert row.get(key) == want, (answer, row)
    w.G.fort_interior = lambda: None
    assert "own walk area" in ask("watch", units=[beast])["staged"][0]["unread"]
    assert "own walk area" in ask("beast_cavern")["error"] or "already about" in ask("beast_cavern")["error"]

    def judged(**row):
        tr, b = track("beast_cavern")
        tr.staged_reply["beside"] = ["Alu, Forgotten Beast"]
        tr.last = {**b, "beyond": [], "staged": [{"id": tr.staged[0], "found": True, "dead": False, **row}]}
        tr.now = tr.start + 12 * DAY
        tr.about = tr.shut_out = 12 * DAY
        for k in ("in_reach", "alarm"):
            tr.steps.pop(k, None)
        return SD._threat(tr, tr.rule, True)
    assert judged(reach=False)[0] == "pass" and judged(reach=True)[0] == "fail"
    got = judged(unread="the water it is in")
    assert got[0] == "void" and "the water it is in" in got[1][0], got


# --- refuge_stocked -----------------------------------------------------------------------------------------

RULE = SD.SCENARIOS["refuge_stocked"]["rule"]


def refuge_run(up_when_close: bool):
    s, r, beast = borrow("test_113_refscene_refuge")["staged"]()
    w = s.X.works[1]
    w.inside, w.hiders = 7, 8                            # (44 of 47 in: three still out, no danger near the bridge)
    for m in s.g.men:
        m.pos.x = m.pos.x if m.pos.x <= 14 else 60       # (0.117: far off: one before the bridge itself is waited for)
    near = []
    for _i in range(110):
        s.W.run(25)
        t = s.told()["scene"]
        if t.get("inside_at") and not t.get("gone_at"):
            d = abs(beast.pos.x - 15)
            near.append(d)
            if up_when_close and d <= 12:
                w.up = True
    return s, w, beast, near, s.told()


def verdict(t, now, final=False):
    tr = SD.Track(SD.SCENARIOS["refuge_stocked"], {"units": [900], "year": 1, "tick": 0}, {"year": 1, "tick": 0, "citizens": []})
    tr.start, tr.now = 0, now
    tr.last = {"scene": {"op": "refuge", "scene": t}}
    return SC.KINDS["bridge"](tr, RULE, final)


@test("refuge_stocked: both voids 'the danger was gone before the bridge could be up' were the scene's own doing: it took the beast off before the rule's time")
def _():
    need_lua()
    s, w, beast, near, told = refuge_run(False)
    t = told["scene"]
    assert not told.get("error") and t["taken_off"] and "up_at" not in t, told
    assert t["gone_at"] - t["inside_at"] > RULE["up_days"] * DAY, "the scene waits longer than the rule"
    got = verdict({**t, "hid": 7}, t["gone_at"] + 60)
    assert got[0] == "fail" and "not up" in got[1][0] and "set down before it" in got[1][0] and "7 of 8" in got[1][0], got


@test("refuge_stocked: not all are in, and the beast was kept 27 tiles off: neither of the bridge's two reasons. Now it is brought within twelve, never on the bridge")
def _():
    need_lua()
    s, w, beast, near, told = refuge_run(True)
    t = told["scene"]
    assert not told.get("error") and t["pressed_at"] - t["inside_at"] >= 600 and t["up_at"] >= t["pressed_at"], told
    assert min(near) >= 7 and near[0] >= 27, near[:30]
    assert t["up_at"] - t["inside_at"] < RULE["up_days"] * DAY
    s.W.run(200)
    assert abs(beast.pos.x - 15) >= 12, "its bridge up: kept away from everybody again"


# --- hatch --------------------------------------------------------------------------------------------------

HATCH = r"""
local src = ...
local W = {log = {}}
local job = {job_type = 7, flags = {suspend = true}, items = {{item = {id = 5, flags = {in_building = false}}}}}
local b = {id = 77, jobs = {job}, stage = 0, needsDesign = function() return false end}
function b:getBuildStage() return self.stage end
function b:getMaxBuildStage() return 1 end
function b:setBuildStage(n) self.stage = n end
local e = setmetatable({}, {__index = _G})
e.df = {job_type = {ConstructBuilding = 7}, item_type = {HATCH_COVER = 1}, building_type = {Hatch = 2}, global = {world = {}}}
e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
e.require = function() return {constructBuilding = function() return b end} end
e.dfhack = {
    units = {getCitizens = function() return {{}} end, isAdult = function() return true end},
    matinfo = {find = function() return {type = 0, index = 0} end},
    items = {createItem = function() return {{}} end, moveToBuilding = function(it) if W.stuck then return false end it.flags.in_building = true return true end},
    job = {removeJob = function() table.insert(W.log, 'job') return true end},
    buildings = {completeBuild = function() table.insert(W.log, 'complete') end, deconstruct = function() table.insert(W.log, 'down') end},
    -- build-now with suspendmanager on: the job is suspended again and passed over
    run_command_silent = function() return 'Skipped 1 suspended building', 0 end,
}
assert(load(src, 'ai-scenario-hatch', 't', e))()
W.e, W.b = e, b
return W
"""


@test("hatch: its job suspended by suspendmanager, build-now passes it over: the piece is put in by the scene itself; what fails says what")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua/ai-scenario-hatch.lua").read_text(encoding="utf-8")

    def world():
        L = LuaRuntime(unpack_returned_tuples=True)
        return L.execute(HATCH, src), L.table_from({"x": 5, "y": 5, "z": 5})
    w, p = world()
    assert w.e.GAME.build(p, "hatch") == 77 and w.b.stage == 1 and list(w.log.values()) == ["job", "complete"]
    assert w.e.df["global"].world.reindex_pathfinding is True
    w, p = world()
    w.stuck = True
    got = w.e.GAME.build(p, "hatch")
    assert got[0] is None and "piece could not be put in" in got[1] and "stage 0 of 1" in got[1] and list(w.log.values())[-1] == "down", got


@test("hatch: refused at one place, all put back and another tried, three at most, each told; a tile marked for smoothing or with a thing on it is not chosen")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    H = borrow("test_113_hatch_lids")
    src = (ROOT / "lua/ai-scenario-hatch.lua").read_text(encoding="utf-8")

    def world(change):
        L = LuaRuntime(unpack_returned_tuples=True)
        w = L.execute(H["SIM"], src)
        L.execute("local W = ... " + change, w)
        return w
    w = world("W.n_build = 0; W.game.build = function(p) W.n_build = W.n_build + 1; if W.n_build < 3 then return nil, 'no' end return 77 end")
    r = w.stage("hatch", "air")
    assert r.ok is True and w.n_build == 3
    dug = [k for k in w.tiles if w.tiles[k] not in ("WALL", "FLOOR")]
    assert len(dug) == 55, "the two tried before are whole again"
    w = world("W.n_build = 0; W.game.build = function(p) W.n_build = W.n_build + 1 return nil, 'why ' .. W.n_build end")
    r = w.stage("hatch", "air")
    assert not r.ok and w.n_build == 3 and "why 1" in r.error and "why 3" in r.error and all(w.tiles[k] in ("WALL", "FLOOR") for k in w.tiles), r.error
    for key in ("smoothing", "items", "designated"):
        w = world("local real = W.game.tile; W.game.tile = function(x, y, z) local t = real(x, y, z); if z == 20 then t.%s = true end return t end" % key)
        r = w.stage("hatch", "air", True)
        assert not r.ok and "no such place" in r.error or "no floor" in r.error, (key, dict(r))


# --- line, and the check before the first scene --------------------------------------------------------------

STAIR = "no second line: the narrow place behind it is a stair, a ramp or built over"


@test("(lua) sites: every gated way in, the AI's own choice first; one place an asking, by the AI's own search, dry")
def _():
    need_lua()
    s = borrow("test_111_bench_scenes")["Scene"]()
    lua = s.g.lua
    s.W.gt.GATES.entrances = s.g.to([
        {"id": 2, "kind": "surface", "x": 108, "y": 149, "z": 170, "equipment": [{"id": 6, "kind": "hatch"}], "outer": [{"id": 88, "kind": "bridge"}]},
        {"id": 1, "kind": "surface", "x": 133, "y": 127, "z": 165, "equipment": [{"id": 511, "kind": "hatch"}]},
        {"id": 4, "kind": "cavern", "x": 1, "y": 1, "z": 1, "equipment": [{"id": 9, "kind": "door"}]}])
    log = lua.table()
    lua.execute("""local X, log, stair = ...
        local real = X.ops.reqscript
        X.ops.reqscript = function(n)
            if n ~= 'ai-defence-works' then return real(n) end
            return {report = function() return {works = X.works or {}} end, step = function(kind, spot, opts, dry)
                log[#log + 1] = kind .. ' ' .. tostring(spot) .. ' ' .. tostring(dry) .. ' ' .. tostring(opts.n)
                if spot == '133,127,165' then return {ok = false, rejected = true, refused = true, error = stair} end
                return {ok = true, searching = true} end} end""", s.X, log, STAIR)
    r = s.ask("sites", what="line")
    assert r["ways"] == [{"at": "133,127,165", "ai": True}, {"at": "108,149,170", "ai": False}] and len(log) == 0, r
    assert s.ask("sites", what="line", at="133,127,165")["rows"] == [{"ok": False, "why": STAIR}]
    assert s.ask("sites", what="line", at="108,149,170")["rows"][0]["searching"] is True
    s.ask("sites", what="refuge")
    assert [x.split()[2] for x in log.values()] == ["true"] * 3 and list(log.values())[-1].startswith("refuge nil true ")
    s.X.works = s.g.to([{"kind": "line", "state": "building"}])
    assert s.ask("sites", what="line")["stands"] is True and s.ask("sites", what="moat")["rejected"] is True


class Fort(SF.LongFake):
    """Fort B of the sixth game, as its dry answers would be."""
    other = "the narrow place behind it is a stair, a ramp or built over"      # what the search says at the second way in; "" : a place
    refused: dict = {}

    def ask(self, op, **q):
        if op != "watch":
            self.asked = [*getattr(self, "asked", []), (op, q)]
        if op == "sites":
            a = q["args"]
            assert q["dry"] is True
            if a["what"] == "refuge":
                return {"ok": True, "rows": [{"ok": True}]}
            if "at" not in a:
                return {"ok": True, "ways": [{"at": "133,127,165", "ai": True}, {"at": "108,149,170", "ai": False}]}
            why = STAIR if a["at"].startswith("133") else self.other
            return {"ok": True, "rows": [{"ok": False, "why": why} if why else {"ok": True}]}
        if q.get("dry") and op in self.refused:
            return {"ok": False, "rejected": True, "error": self.refused[op]}
        return super().ask(op, **q)

    def begin_part(self, name):
        keep = getattr(self, "asked", [])
        super().begin_part(name)
        self.asked = keep


def play(slot, names):
    said = []
    g = SG.Gauntlet(SB, slot, names=names, repeat=False, clock=slot.clock, sleep=slot.sleep, log=said.append)
    return g.run(), said, g


@test("line: no place behind either way in: void at once with both reasons, not played, no second go; the others keep their order")
def _():
    s = Fort()
    res, said, _g = play(s, ["line", "goblins", "refuge"])
    assert s.begun == ["goblins", "refuge"], s.begun
    row = res["parts"][-1]
    assert row["name"] == "line" and row["outcome"] == "void" and row["unstageable"] is True, row
    assert "133,127,165" in row["reasons"][0] and "108,149,170" in row["reasons"][0] and "stair" in row["reasons"][0], row
    assert "void: line" in "; ".join(res["reasons"]) and res["outcome"] != "pass", res["reasons"]
    first = next(i for i, x in enumerate(said) if x.startswith("--- "))
    assert any("line: cannot be staged on this save" in x for x in said[:first]), said
    assert res["staging"]["line"]["says"] == "never" and res["staging"]["goblins"] == {"says": "can"}


@test("line: a place behind the other way in: built there by the bench's order, and played")
def _():
    s = Fort()
    s.other = ""
    res, said, g = play(s, ["line", "goblins"])
    assert g.elsewhere == {"line": "108,149,170"} and "line" in s.begun, (g.elsewhere, s.begun)
    assert not g.never and any("built at 108,149,170" in x for x in said), said
    p = g.Part("line")
    p.hurry("line", 0)
    assert s.asked[-1][1]["args"] == {"what": "line", "clear": True, "at": "108,149,170"}
    assert SG.Gauntlet(SB, Fort(), names=["line"], repeat=False).Part.places == {}, "this game's own"


@test("the check: one refused for now is played last, all the same; an answer it can't read counts as can; it touches nothing and ends within its time")
def _():
    s = Fort()
    s.refused = {"strand": "no open ground"}
    began = s.clock()
    g = SG.Gauntlet(SB, s, names=["stranded", "goblins", "birds"], repeat=False, clock=s.clock, sleep=s.sleep, log=lambda *_: None)
    g.away = []
    g.check()
    assert g.names == ["goblins", "birds", "stranded"] and not g.never, g.names
    assert s.clock() - began <= SG.CHECK_S + 2 * SB.POLL_S and all(q.get("dry") for op, q in s.asked), s.asked

    class Odd(Fort):
        def ask(self, op, **q):
            if op != "watch" and q.get("dry"):
                raise ValueError("a slow frame")
            return super().ask(op, **q)
    s = Odd()
    g = SG.Gauntlet(SB, s, names=["stranded", "line", "goblins"], repeat=False, clock=s.clock, sleep=s.sleep, log=lambda *_: None)
    g.check()
    assert g.names == ["stranded", "line", "goblins"] and not g.never and g.staging["line"]["says"] == "looking"


@test("the real dry answers: every scene of the gauntlet that stages something answers dry, and stages nothing")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    for op in ("goblins", "ambush", "beast_cavern", "beast_surface", "strand"):
        r = ask(op, args=dict(next(sc["stage"][1] for sc in SD.SCENARIOS.values() if sc.get("stage") and sc["stage"][0] == op)), dry=True)
        assert r["ok"] is True and r["dry_run"] is True, (op, r)
    assert len(w.calls) == 0


if __name__ == "__main__":
    finish()
