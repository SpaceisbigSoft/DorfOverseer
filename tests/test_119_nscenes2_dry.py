"""(0.119 scenes2) The bench's scene dry_gate: a great beast at the shut gate, the stores there and then gone (lastout_on, the owner's rule
of 27 Dec). lua/ai-scenario-dry.lua staged through ai-feat-scenario with the real ai-scenario-prey (gates) and ai-scenario-scenes (looks),
brain/scenario_dry.py's verdict. And the farm room's closing time in the verdict of works_irrigation and works_step.

    python tests/test_119_nscenes2_dry.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
import test_106_scenario as W6  # noqa: E402
harness.test = _test
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_switches as SX  # noqa: E402
import scenario_works as SW  # noqa: E402

DAY = 1200
RIG = r"""
local env, W, dry, prey, scenes = ...
local old, mods = env.reqscript, {}
env.reqscript = function(n) return mods[n] or old(n) end
local function load_(src, name)
    local e = setmetatable({}, {__index = env})
    assert(load(src, name, 't', e))()
    mods[name] = e
    return e
end
env.dfhack.units.isAlive = function(u) return not W.dead[u.id] end
env.dfhack.units.isTame = function() return false end
env.dfhack.units.getUnitsInBox = function() return {} end
local D = load_(dry, 'ai-scenario-dry')
load_(prey, 'ai-scenario-prey')
load_(scenes, 'ai-scenario-scenes')
mods['ai-beast-stay'] = {stay = function(id) W.units[id].flags1.marauder = true return true, 'invader' end}
local G = W.G.GATES.entrances[1]
G.x, G.y, G.z = 49, 100, 10
env.df.global.world.raws.creatures.all = {{creature_id = 'TITAN_1'}, {creature_id = 'TITAN_2'}, {creature_id = 'CYCLOPS'}}
for _, c in ipairs(env.df.global.world.raws.creatures.all) do c.caste = {{flags = {TRAPAVOID = true}, misc = {buildingdestroyer = 2}}} end
W.items, W.sent = {}, {}
D.GAME.now = function() return env.df.global.cur_year * 403200 + env.df.global.cur_year_tick end
D.GAME.stores = function() local o = {} for _, i in ipairs(W.items) do o[#o + 1] = {it = i, drink = i.drink} end return o end
D.GAME.remove = function(it) for i, x in ipairs(W.items) do if x == it then table.remove(W.items, i) return true end end end
D.GAME.quiet = function(id) return id ~= 'TITAN_1' end
D.GAME.soldiers = function() return W.men end
D.GAME.ordered = function() return W.sent end
D.GAME.beast = function(id) if W.dead[id] then return nil, 'dead' end local p = W.units[id].pos return {x = p.x, y = p.y, z = p.z} end
for i = 1, 700 do W.items[i] = {drink = i <= 100} end
W.men = {}
for sq = 1, 3 do for k = 1, sq == 3 and 2 or 4 do W.men[#W.men + 1] = {squad = sq, x = 20, y = 100, z = 10, fit = true} end end
-- n ticks: the timers whose time has come, W.now (ai-util's) and the game's own date
W.run = function(n)
    for _ = 1, n do
        W.now = W.now + 1
        env.df.global.cur_year_tick = env.df.global.cur_year_tick + 1
        local due = {}
        for i = #W.timers, 1, -1 do if W.timers[i].at <= W.now then due[#due + 1] = table.remove(W.timers, i) end end
        for i = #due, 1, -1 do due[i].f() end
    end
end
return D
"""


class Fort:
    def __init__(self):
        self.ask, self.w, self.env, self.back = W6.lua_world()
        execute = self.env["load"]
        self.D = execute(RIG)(self.env, self.w, *((ROOT / f"lua/ai-scenario-{n}.lua").read_text(encoding="utf-8") for n in ("dry", "prey", "scenes")))
        self.base = self.ask("watch")

    def stage(self, **a):
        r = self.ask("dry_gate", args=a)
        if r.get("ok") and "dry_run" not in r:
            self.tr = SD.Track(SD.SCENARIOS["dry_gate"], r, self.base)
        return r

    def judge(self, final=False):
        f = self.ask("watch", units=self.tr.staged, scenes=True)
        self.tr.update(f)
        return SD.judge(self.tr, {"cycles": 9}, final)

    @property
    def scene(self):
        return self.back(self.ask("watch", scenes=True)["scene"]["scene"])

    def order(self, *squads):
        for q in squads:
            self.w.sent[q] = True

    def out(self):
        for m in self.w.men.values():
            if self.w.sent[m.squad]:
                m.x, m.y = 60, 100


@test("staged: the gates shut first, everybody in, then a titan without breath 15-25 tiles from the gate; dry run and refusals change nothing")
def _():
    f = Fort()
    r = f.stage()
    assert r["ok"] and r["what"] == "dry_gate" and r["race"] == "TITAN_2", r
    calls = [c for c in f.w.calls.values() if c.startswith(("shut", "spawn", "open"))]
    assert calls == ["shut 1", "spawn TITAN_2"], calls
    assert 15 <= max(abs(r["spot"]["x"] - 49), abs(r["spot"]["y"] - 100)) <= 25 and r["spot"]["x"] >= 50, r["spot"]
    assert f.scene["phase"] == "fed" and f.scene["food"] == 600 and f.scene["drink"] == 100 and len(f.w["items"]) == 700
    f = Fort()
    r = f.ask("dry_gate", args={}, dry=True)
    assert r["ok"] and r["dry_run"] and len(f.w.calls) == 0, r
    f.w["items"] = f.env["load"]("return {{drink = true}}")()
    assert "no food or no drink already" in f.stage()["error"]
    f = Fort()
    f.w.men = f.env["load"]("return {}")()
    assert "no soldier" in f.stage()["error"] and len(f.w.calls) == 0
    f = Fort()
    f.w.G.GATES.entrances[1].sealed = False
    assert "can't be shut" in f.stage()["error"] and not any("spawn" in c for c in f.w.calls.values())


@test("a day fed, then all food and drink deleted, what comes in too; orders, gate and squads out as seen: a pass that says who stayed in")
def _():
    f = Fort()
    assert f.stage()["ok"]
    f.w.run(1100)
    assert len(f.w["items"]) == 700 and f.judge() is None
    f.w.run(250)
    s = f.scene
    assert s["phase"] == "dry" and s["removed"] == 700 and s["dry_at"], s
    f.env["load"]("local w = ...; w.items[1] = {drink = false}")(f.w)
    f.w.run(50)
    assert len(f.w["items"]) == 0 and f.judge() is None
    f.w.run(700)
    f.env.df["global"].plotinfo.alerts.civ_alert_idx = 1
    f.order(1)
    f.w.run(100)
    assert f.scene["sent_alarm"] is True and "out_at" not in f.scene and f.judge() is None
    f.w.bld.gate_flags.raised = False
    f.out()
    f.w.run(100)
    assert f.judge() is None                    # (those that gather longer are waited for, and the fight is played out)
    f.w.run(700)
    assert f.judge() is None
    f.w.run(3 * DAY)
    got = f.judge()
    assert got[0] == "pass" and "1 of 2 squads with three fit men or more never sent (squad 2" in got[1][0] and "the gates open on day" in got[1][0], got


@test("fails: sent while there is food; too early; no alarm; nobody sent in three dry days; the orders given and the gates never opened; most squads in")
def _():
    def go(until_dry=True):
        f = Fort()
        assert f.stage()["ok"]
        f.w.run(1350 if until_dry else 500)
        return f

    def alarm(f):
        f.env.df["global"].plotinfo.alerts.civ_alert_idx = 1
    f = go(False)
    f.order(1)
    f.w.run(50)
    assert f.judge()[0] == "fail" and "still in store" in f.judge()[1][0], f.judge()
    f = go()
    alarm(f)
    f.order(1)
    f.w.run(50)
    assert f.judge()[0] == "fail" and "600 are waited" in f.judge()[1][0], f.judge()
    f = go()
    f.w.run(800)
    f.order(1)
    f.w.run(50)
    assert f.judge()[0] == "fail" and "no alarm" in f.judge()[1][0], f.judge()
    f = go()
    f.w.run(3 * DAY + 50)
    assert f.judge()[0] == "fail" and "no squad was sent" in f.judge()[1][0], f.judge()
    f = go()
    alarm(f)
    f.w.run(800)
    f.order(1, 2)
    f.w.run(2 * DAY)
    assert f.judge()[0] == "fail" and "never opened" in f.judge()[1][0], f.judge()
    f = go()
    alarm(f)
    f.w.run(800)
    f.order(3)                                  # (two men: not one of the fit squads)
    f.w.run(50)
    f.w.bld.gate_flags.raised = False
    f.out()
    f.w.run(3 * DAY + 50)
    assert f.judge()[0] == "fail" and "most of the fit squads stayed in" in f.judge()[1][0], f.judge()


@test("void: the beast on the fort's own floor, or dead, before anybody was sent; the time over before it was dry")
def _():
    f = Fort()
    r = f.stage()
    f.w.units[r["units"][0]].pos.x = 30
    f.w.run(50)
    assert f.judge()[0] == "void" and "by itself" in f.judge()[1][0], f.judge()
    f = Fort()
    r = f.stage()
    f.w.dead[r["units"][0]] = True
    f.w.run(50)
    assert f.judge()[0] == "void", f.judge()
    f = Fort()
    f.stage()
    assert f.judge(True)[0] == "void", f.judge(True)


@test("whole on the made-up game: known to the bench, its switches known, its modules shipped; pass, fail and void; the counter-run takes the switch off")
def _():
    sc = SD.SCENARIOS["dry_gate"]
    assert "'ai-scenario-dry'" in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    assert SX.unknown([], ["lastout_on"], sc["config"]) == []
    plan, over = SX.settings(sc["config"], [], ["lastout_on"], {})
    assert "lastout_on" not in plan and over == {"switches_off": ["lastout_on"]}
    from planner_core import PLANNER_CONFIG
    import scenario_dry
    assert scenario_dry.WAIT == PLANNER_CONFIG["lastout_dry_ticks"]
    assert SX.unknown([], ["beastgate_on"], SD.SCENARIOS["gate_beast"]["config"]) == []
    for name in ("dry_gate", "gate_beast"):
        for play in ("pass", "fail", "void"):
            slot = SF.FakeSlot(name, play)
            r = SB.Play(slot, name, clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
            assert r["outcome"] == play, (name, play, r["reasons"])


@test("gate_beast: the stores untouched for days; out and it dies, or is caught: pass; nobody sent in two days: they hid; it lives three days: fail; off the map: void")
def _():
    def go():
        f = Fort()
        r = f.ask("dry_gate", args={"keep": True})
        assert r["ok"], r
        f.tr = SD.Track(SD.SCENARIOS["gate_beast"], r, f.base)
        return f, r["units"][0]

    def out(f):
        f.w.run(500)
        f.env.df["global"].plotinfo.alerts.civ_alert_idx = 1
        f.order(1, 2)
        f.w.run(50)
        f.w.bld.gate_flags.raised = False
        f.out()
        f.w.run(200)
        assert f.judge() is None and f.scene["phase"] == "kept", f.judge()
    f, i = go()
    f.w.run(2 * DAY + 50)
    assert len(f.w["items"]) == 700 and f.judge()[0] == "fail" and "they hid" in f.judge()[1][0], f.judge()
    f, i = go()
    out(f)
    f.w.dead[i] = True
    f.w.run(50)
    assert f.judge()[0] == "pass" and "is dead" in f.judge()[1][0] and "2 squad(s)" in f.judge()[1][0], f.judge()
    for gone, said in (("caged", "pass"), ("gone", "void")):
        f, i = go()
        out(f)
        f.D.GAME.beast = f.env["load"](f"return function() return nil, '{gone}' end")()
        f.w.run(50)
        assert f.judge()[0] == said, (gone, f.judge())
    f, i = go()
    out(f)
    f.w.run(3 * DAY + 50)
    assert f.judge()[0] == "fail" and "lives" in f.judge()[1][0], f.judge()


@test("works_irrigation and works_step: the gate's closing time and what held it stand in the verdict's words, pass or fail")
def _():
    def judged(name, w, day=36):
        tr = SD.Track(SD.SCENARIOS[name], {"units": [], "what": "works", "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
        tr.now, tr.last = tr.start + day * DAY, {"works_told": w}
        return SW.judged(tr, tr.rule, False)
    field = {"kind": "irrigation", "stage": "drying", "stages": {}, "gate": "closed", "field": {"tiles": 24, "planted": 12, "wet": 2}}
    got = judged("works_step", {**field, "closing": {"after": 110, "units": 20}})
    assert got[0] == "pass" and "its gate took 110 ticks to shut with 20/7 in the room" in got[1][0], got
    held = {**field, "stage": "held", "why": "too deep to dry", "closing": {"after": 990, "units": 71, "held": "closing, unit 4711"}}
    got = judged("works_irrigation", held)
    assert got[0] == "fail" and "990 ticks" in got[1][0] and "held by: closing, unit 4711" in got[1][0], got
    assert "ticks to shut" not in judged("works_step", field)[1][0]


if __name__ == "__main__":
    finish()
