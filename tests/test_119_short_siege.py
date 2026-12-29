"""(0.119) The bench's scene short_siege: an army far too strong outside, the shelter without food, the fort's store not empty
(all_out_any_odds_on, the owner, 28 Dec 19:33). lua/ai-scenario-short.lua staged through ai-feat-scenario with the real ai-scenario-scenes
(looks), brain/scenario_short.py's verdict, and the real planner with the switch and without.

    python tests/test_119_short_siege.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
with contextlib.redirect_stdout(io.StringIO()):
    import test_106_scenario as W6  # noqa: E402
    import test_1095_siege_wait as W  # noqa: E402
harness.test = _test
import planner_siege_hold as SH  # noqa: E402
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_rules as SR  # noqa: E402
import scenario_short as SS  # noqa: E402
import scenario_switches as SX  # noqa: E402
from planner import PLANNER_CONFIG as CFG  # noqa: E402

DAY, YEAR = 1200, 403200
SC = SD.SCENARIOS["short_siege"]
RIG = r"""
local env, W, short, dry, scenes = ...
local old, mods = env.reqscript, {}
env.reqscript = function(n) return mods[n] or old(n) end
local function load_(src, name)
    local e = setmetatable({}, {__index = env})
    assert(load(src, name, 't', e))()
    mods[name] = e
    return e
end
local D = load_(short, 'ai-scenario-short')
load_(dry, 'ai-scenario-dry')
load_(scenes, 'ai-scenario-scenes')
local G = W.G.GATES.entrances[1]
G.x, G.y, G.z = 49, 100, 10
W.REAL = {remove = D.GAME.remove, food = D.GAME.food, unlearn = D.GAME.unlearn, soldiers = D.GAME.soldiers, ordered = D.GAME.ordered}
W.mods, W.env = mods, env
W.items, W.men, W.sent, W.strong, W.green, W.busy_n = {}, {}, {}, 0, 0, 0
local N = 0
W.bring = function(n, x, o)          -- n stacks of 5 at x (from 50 on: outside)
    for _ = 1, n do
        N = N + 1
        local it = {id = N, n = 5, pos = {x = x, y = 100, z = 10}, counted = true}
        for k, v in pairs(o or {}) do it[k] = v end
        W.items[#W.items + 1] = it
    end
end
W.bring(700, 20)
W.bring(5, 20, {counted = false})
D.GAME.now = function() return env.df.global.cur_year * 403200 + env.df.global.cur_year_tick end
D.GAME.food = function() local o = {} for _, i in ipairs(W.items) do o[#o + 1] = {it = i, n = i.n, pos = i.pos, counted = i.counted or nil, busy = i.busy, trader = i.trader} end return o end
D.GAME.remove = function(it) for i, x in ipairs(W.items) do if x == it then table.remove(W.items, i) return true end end end
D.GAME.lay = function(it, p) it.pos = p return true end
D.GAME.soldiers = function() return W.men end
D.GAME.trainees = function() return {['4'] = true} end
D.GAME.unlearn = function() W.green = #W.men return #W.men end
D.GAME.ordered = function() return W.sent end
D.GAME.foe = function(id) if W.dead[id] then return nil end local p = W.units[id].pos return {x = p.x, y = p.y, z = p.z} end
D.GAME.row = function() return {size = 6000, facts = 1, facts_v = 2, strength = 3000, invader = true} end
D.GAME.power = function() return {power = W.each or 16, melee_power = W.each or 16, ranged_power = 0} end
D.GAME.harden = function() W.strong = W.strong + 1 end
D.GAME.civ = function() return 9 end
D.GAME.tiles = function(p, r)
    local o = {}
    for d = 0, r do for x = -d, d do for y = -d, d do
        if math.max(math.abs(x), math.abs(y)) == d and p.x + x >= 200 and p.x + x < (W.narrow or 288) and p.y + y >= 0 then o[#o + 1] = {x = p.x + x, y = p.y + y, z = p.z} end
    end end end
    return o
end
D.GAME.spawn = function(p, n)
    W.calls[#W.calls + 1] = ('band %d,%d'):format(p.x, p.y)
    local ids = {}
    for i = 1, n - (W.few or 0) do
        W.nextid = W.nextid + 1
        local u = W.unit(W.nextid, p.x, {race = 2})
        W.danger[u.id] = true
        table.insert(W.active, u)
        ids[i] = u.id
    end
    return ids
end
mods['ai-siege'] = {edge_spot = function() return {x = 280, y = 100, z = 10} end}
for sq = 1, 4 do for k = 1, sq == 3 and 2 or 4 do W.men[#W.men + 1] = {id = 100 + #W.men, squad = sq, x = 20, y = 100, z = 10, fit = true} end end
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
        self.D = self.env["load"](RIG)(self.env, self.w, *((ROOT / f"lua/ai-scenario-{n}.lua").read_text(encoding="utf-8") for n in ("short", "dry", "scenes")))
        self.base, self.rows = self.ask("watch"), []

    def lua(self, code):
        return self.env["load"]("local w = ...; " + code)(self.w)

    def stage(self, **a):
        r = self.ask("short_siege", args=a)
        if r.get("ok"):
            self.tr = SD.Track(SC, r, self.base)
        return r

    def alarm(self, on=True):
        self.env.df["global"].plotinfo.alerts.civ_alert_idx = 1 if on else 0

    def told(self, what="no_food", kind="refresh_shelter"):
        g = self.env.df["global"]
        res = {"ok": True, "tiles": 900, what: "the shelter holds none"}
        self.rows.append({"kind": "decision", "date": {"year": g.cur_year, "tick": g.cur_year_tick},
                          "action": {"type": kind, **({"on": True} if kind == "civ_alert" else {})}, "result": {"ok": True, "shelter": res} if kind == "civ_alert" else res})

    def judge(self, final=False):
        self.tr.update(self.ask("watch", units=self.tr.staged, scenes=True))
        return SD.judge(self.tr, {"cycles": 9, **SR.from_journal("short_siege", self.rows, self.tr.staged)}, final)

    @property
    def scene(self):
        r = self.ask("watch", scenes=True)["scene"]
        assert not r.get("error"), r
        return r["scene"]

    def order(self, *squads, n=50):
        for q in squads:
            self.w.sent[q] = n

    def out(self, *squads):
        self.w.bld.gate_flags.raised = False
        for m in self.w.men.values():
            if m.squad in squads:
                m.x = 60


def short(told=True):
    """Staged, the alarm up, the shelter short and drawn so."""
    f = Fort()
    r = f.stage()
    assert r["ok"], r
    f.w.run(300)
    f.alarm()
    f.w.bld.gate_flags.raised = True
    f.w.run(50)
    if told:
        f.told()
    return f


@test("staged: eight bands of fifteen at the edge, no two on one ground, made strong; the soldiers' skill gone; a dry run and refusals change nothing")
def _():
    f = Fort()
    r = f.ask("short_siege", args={}, dry=True)
    assert r["ok"] and r["dry_run"] and r["squads"] == 2 and r["count"] == 120 and len(f.w.calls) == 0 and f.w.green == 0, r
    r = f.stage()
    assert r["ok"] and r["what"] == "short_siege" and len(r["units"]) == 120 and f.w.strong == 120 and f.w.green == 14, r
    at = [tuple(map(int, c[5:].split(","))) for c in f.w.calls.values() if c.startswith("band")]
    assert len(at) == 8 and all(max(abs(a[0] - b[0]), abs(a[1] - b[1])) >= 7 for a in at for b in at if a is not b), at
    for change, why in (("w.items = {}", "next to no food"), ("w.bring(1, 20, {trader = true})", "traders' food"), ("w.men = {}", "two are wanted"),
                        ("w.G.GATES.entrances[1].sealed = false", "can't be shut"), ("w.narrow = 201", "room at the edge"), ("w.bld.gate_flags.raised = true", "no surface gate stands open")):
        f = Fort()
        f.lua(change)
        r = f.stage()
        assert why in r["error"] and r["rejected"] and not len(f.w.calls) and f.w.green == 0, (change, r)
    f = Fort()
    f.w.few = 3
    r = f.ask("short_siege", args={})
    assert r["ok"] is False and "12 of 15" in r["error"] and not r.get("rejected") and len(r["units"]) == 12, r


@test("the larder: sixty stacks left till the alarm, then those outside and none inside; what is made later goes; the store never empty")
def _():
    f = Fort()
    f.stage()
    f.w.run(300)
    s = f.scene
    assert s["phase"] == "coming" and s["inside"] == 300 == s["store"] and "short_at" not in s and s["squads"][0]["id"] == 1, s
    f.alarm()
    f.w.run(25)
    s = f.scene
    assert s["phase"] == "short" and s["inside"] == 0 and s["store"] == 200 and s["short_at"] and "emptied_at" not in s, s
    assert all(i.pos.x >= 50 for i in f.w["items"].values())
    assert {q["id"]: q.get("ready", False) for q in s["squads"]} == {1: True, 2: True, 3: False}, "the training squad (4) is none of them"
    f.lua("w.bring(400, 20)")
    f.w.run(50)
    assert f.scene["inside"] == 0 and f.scene["store"] == 200
    f.lua("w.items = {}")
    f.w.run(25)
    assert f.judge()[0] == "void" and "older rule" in f.judge()[1][0], f.judge()


@test("the alarm sounds before the food is let down: laid outside and gone within a few looks all the same")
def _():
    f = Fort()
    f.stage()
    f.alarm()
    f.w.run(25)
    assert f.scene["phase"] == "coming" and f.scene["inside"] > 0
    f.w.run(75)
    assert f.scene["phase"] == "short" and f.scene["store"] == 200, f.scene


@test("the store is never emptied by the scene: stacks in somebody's hands stay before the alarm; nothing deleted till one lies outside; made up again")
def _():
    f = Fort()
    f.stage()
    f.w.run(100)
    f.lua("for _, i in ipairs(w.items) do i.busy = true end")
    f.w.run(100)
    assert f.scene["store"] == 300, f.scene
    f.alarm()
    f.w.run(100)
    s = f.scene
    assert s["phase"] == "coming" and s["store"] == 300 and "emptied_at" not in s, s
    f.lua("for i = 1, 3 do w.items[i].busy = nil end; w.real_lay = w.mods['ai-scenario-short'].GAME.lay; w.mods['ai-scenario-short'].GAME.lay = function() return false end")
    f.w.run(50)
    assert f.scene["store"] == 300, "a laying that failed is none"
    f.lua("w.mods['ai-scenario-short'].GAME.lay = w.real_lay")
    f.w.run(50)
    s = f.scene
    assert s["phase"] == "short" and s["store"] == 15 and s["inside"] == 0, s
    f.lua("w.items = {w.items[1]}; w.bring(20, 20)")
    f.w.run(50)
    assert f.scene["store"] == 25 and f.scene["inside"] == 0 and "emptied_at" not in f.scene, f.scene
    f.lua("w.env.dfhack.items = {remove = function(it) if it == 1 then error('x') end return it == 2 end}; w.got = {w.REAL.remove(1), w.REAL.remove(2), w.REAL.remove(3)}")
    assert list(f.w.got.values()) == [False, True, False]


@test("pass: every fit squad ordered at the army and out, a day long not called back; the dead are told alone; the odds by the AI's own formula")
def _():
    f = short()
    f.w.run(200)
    assert f.judge() is None
    f.order(1, 2)
    f.w.run(100)
    assert f.judge() is None and f.scene["squads"][0]["spells"][0]["from"]
    f.out(1, 2)
    f.w.run(600)
    assert f.judge() is None
    f.lua("for i, m in ipairs(w.men) do if m.squad == 1 then m.fit = false end end")
    f.w.run(700)
    got = f.judge()
    assert got[0] == "pass" and "2 of 2 squads sent" in got[1][0] and "200 food in the fort's store" in got[1][0] and "the squads 0.0" in got[1][0], got


@test("fail: nobody in a day and a half; only one of two; sent too late; ordered and never out; called back in turns")
def _():
    f = short()
    f.w.run(1700)
    assert f.judge() is None
    f.w.run(150)
    assert f.judge()[0] == "fail" and "nobody was sent" in f.judge()[1][0], f.judge()
    f.order(1, 2)
    f.w.run(50)
    assert f.judge()[0] == "fail" and "sent too late, squad 1, 2" in f.judge()[1][0], f.judge()
    f = short()
    f.order(1)
    f.order(2, n=3)                             # (three stragglers are not the army)
    f.out(1)
    f.w.run(1850)
    assert f.judge()[0] == "fail" and "only some were sent in time, not squad 2:" in f.judge()[1][0], f.judge()
    f = short()
    f.order(1, 2)
    f.w.run(1700)
    assert f.judge() is None
    f.w.run(150)
    assert f.judge()[0] == "fail" and "squad 1, 2 never came out" in f.judge()[1][0], f.judge()
    f = short()
    f.w.run(1900)
    f.order(1, 2)
    f.out(1, 2)
    f.w.run(50)
    assert f.judge()[0] == "fail" and "sent too late" in f.judge()[1][0], f.judge()
    f = short()
    for _i in range(2):
        f.order(1, 2)
        f.out(1, 2)
        f.w.run(100)
        f.w.sent[1] = None
        f.w.run(950)
    assert [bool(x.get("lost")) for x in f.scene["squads"][0]["spells"]] == [True, True] and f.judge()[0] == "fail" and "in turns" in f.judge()[1][0], f.judge()


@test("void: they came in first; gone first; never an alarm; the AI never drew the shelter short; sent for another reason; odds of 0.25x or none read")
def _():
    def got(f, final=False):
        r = f.judge(final)
        assert r and r[0] == "void", r
        return r[1][0]
    f = short()
    f.w.units[f.tr.staged[0]].pos.x = 30
    f.w.run(50)
    assert "by themselves" in got(f)
    f = short(told=False)
    f.lua("for id in pairs(w.danger) do w.dead[id] = true end")
    f.w.run(50)
    assert "gone before the AI read the shelter as short" in got(f)
    f = Fort()
    f.stage()
    f.w.run(8 * DAY + 50)
    assert "never gone with the alarm up" in got(f)
    f = short(told=False)
    f.told("tiles_only")
    f.w.run(8 * DAY)
    assert "drew it 1 time(s) after that and never read it as short" in got(f)
    f = short(told=False)                       # (at them before the AI knew: the order that stands on is no answer)
    f.order(1, 2)
    f.w.run(50)
    f.told()
    f.out(1, 2)
    f.w.run(1850)
    assert "for another reason" in got(f)
    f = short()                                 # (they were in first, and the squads went for that)
    f.w.units[f.tr.staged[0]].pos.x = 30
    f.w.run(50)
    f.order(1, 2)
    f.out(1, 2)
    f.w.run(50)
    assert "by themselves" in got(f)
    f = short()                                 # (gone while one still had its time)
    f.order(1, 2)
    f.w.run(50)
    f.out(1)
    f.w.run(50)
    f.lua("for id in pairs(w.danger) do w.dead[id] = true end")
    f.w.run(50)
    assert "before squad 2 had its time" in got(f)
    for each in (400, None):
        f = Fort()
        f.w.each = each
        if each is None:
            f.lua("w.mods['ai-scenario-short'].GAME.power = function() error('x') end")
        f.stage()
        f.w.run(300)
        f.alarm()
        f.w.run(50)
        f.told(kind="civ_alert")
        f.w.run(1850)
        assert ("0.25x or better" if each else "odds could not be read") in got(f)
    f = short()
    assert "not long enough" in got(f, True)


@test("an order from before the reading is left out, the others are judged; called home and sent anew after it, it counts")
def _():
    def early():
        f = short(told=False)
        f.order(1)
        f.w.run(50)
        f.told()
        f.w.run(25)
        return f
    f = early()
    f.w.run(1850)
    assert f.judge()[0] == "fail" and "nobody was sent" in f.judge()[1][0] and "not counted: 1 squad" in f.judge()[1][0], f.judge()
    f = early()
    f.order(2)
    f.w.run(50)
    f.out(1, 2)
    f.w.run(1300)
    assert f.judge()[0] == "pass" and "1 of 1 squads" in f.judge()[1][0], f.judge()
    f = short(told=False)
    f.order(1, 2)
    f.w.run(50)
    f.order(1, 2, n=None)
    f.w.run(50)
    f.told()
    f.w.run(50)
    f.order(1, 2)
    f.w.run(50)
    f.out(1, 2)
    f.w.run(1300)
    assert f.judge()[0] == "pass" and "2 of 2" in f.judge()[1][0], f.judge()


@test("out too late, seen only afterwards, is a fail; a man shut out before the order proves no departure; a shelter drawn full again ends the reason")
def _():
    f = short()
    f.order(1, 2)
    f.w.run(50)
    f.out(1)
    f.w.run(1850)
    f.out(2)
    f.w.run(50)
    assert f.judge()[0] == "fail" and "out too late, squad 2" in f.judge()[1][0], f.judge()
    f = short()
    f.lua("w.men[1].x = 60")
    f.order(1, 2)
    f.w.run(50)
    assert "out" not in f.scene["squads"][0]["spells"][0], f.scene["squads"]
    f.out(2)
    f.w.run(1850)
    assert f.judge()[0] == "fail" and "squad 1 never came out" in f.judge()[1][0], f.judge()
    f = short()
    f.w.run(600)
    f.told("fine")
    f.w.run(1300)
    assert f.judge() is None
    f.told()
    f.w.run(1700)
    assert f.judge() is None
    f.w.run(150)
    assert f.judge()[0] == "fail", f.judge()


@test("the game's side as it is written: what counts as food, no drink among it; the skills of the soldiers alone; whom an order names")
def _():
    f = Fort()
    f.lua(r"""
        local d, env = w.df, w.env
        d.item_type = {DRINK = 1, PLANT = 2, WEAPON = 3}
        local function it(id, ty, o) local x = {id = id, flags = {}, getType = function() return ty end, getStackSize = function() return 5 end}
            for k, v in pairs(o or {}) do x.flags[k] = v end return x end
        local a, b, c, e = it(1, 2), it(2, 2, {forbid = true}), it(3, 1), it(4, 2, {trader = true})
        d.global.world.items = {other = {PLANT = {a, b, e}, FOOD = {it(5, 9)}, ANY_GOOD_FOOD = {a, c, it(6, 3)}}}
        env.dfhack.items = {getPosition = function(x) return x.id, 7, 3 end, getHolderUnit = function(x) return x.id == 5 and {} or nil end}
        w.got = w.REAL.food()
        d.job_skill = {AXE = 11, SWORD = 12}
        local function man(id, sq) return {id = id, military = {squad_id = sq}, status = {current_soul = {skills = {{id = 11, rating = 9, experience = 40}, {id = 30, rating = 5, experience = 3}}}},
            inventory = {{item = {getType = function() return 3 end, subtype = {id = id == 1 and 'ITEM_WEAPON_AXE_BATTLE' or 'ITEM_WEAPON_PICK'}}}},
            counters = {unconscious = 0}, pos = {x = 1, y = 1, z = 1}} end
        w.a, w.b, w.c = man(1, 3), man(2, -1), man(3, 3)
        env.dfhack.units.getCitizens = function() return {w.a, w.b, w.c} end
        w.n, w.sol = w.REAL.unlearn(), w.REAL.soldiers()
        w.mods['ai-util'] = {fort_entity = function() return {squads = {3, 5}} end}
        d.squad_order_kill_listst = {is_instance = function(_, o) return o.units ~= nil end}
        d.squad = {find = function(id) return {orders = id == 3 and {{units = {900, 901, 7}}, {}} or {}} end}
        w.ord = w.REAL.ordered({[900] = true, [901] = true})""")
    rows = {r["it"]["id"]: r for r in f.w.got.values()}
    assert sorted(rows) == [1, 2, 4, 5] and rows[1]["counted"] and not rows[2]["counted"] and rows[4]["trader"] and rows[5]["busy"] and rows[5]["counted"], list(rows)
    sk = lambda u: [x["rating"] for x in u.status.current_soul.skills.values()]  # noqa: E731
    assert f.w.n == 2 and sk(f.w.a) == [0, 5] and sk(f.w.b) == [9, 5], (f.w.n, sk(f.w.a), sk(f.w.b))
    assert [(m["squad"], bool(m["fit"])) for m in f.w.sol.values()] == [(3, True), (3, False)], "a pick is no weapon"
    assert dict(f.w.ord) == {3: 2}


def real(on: bool, shut: bool):
    """The real planner through the scene's days: the shelter without food from day 2 on, twenty plants in the fort's store."""
    was, CFG["all_out_any_odds_on"] = CFG["all_out_any_odds_on"], on
    try:
        f = W.Siege(8.0, dry=99)
        f.base.setdefault("stocks", {}).update(prepared_meals=0, plants=20)
        t0 = 100 * DAY
        base = {"year": 0, "tick": t0, "citizens": [1], "soldiers": []}
        tr = SD.Track(SC, {"ok": True, "what": "short_siege", "units": [7000], "year": 0, "tick": t0}, base)
        squads = {q["id"]: {"id": q["id"], "ready": True, "fit": 10, "spells": []} for q in f.sq}
        for d in W.quarters(0, 9):
            t = t0 + int(d * DAY)
            in_ = shut and d >= 1
            if d >= 2:
                f.m.shelter_supply = dict(W.DRY, tick=t)
            rows = W.SC.army(90, 8 if d >= 1 else 100, reach=not in_)
            f.cycle(d, rows, shut=in_)
            assert SH.fort_dry(f.s, CFG) == "", "the older rule must not be what sends them"
            for q in f.sq:
                if q["at"] == "kill":
                    squads[q["id"]]["spells"] = squads[q["id"]]["spells"] or [{"from": t + 25, "out": t + 100}]
            s = {"phase": "short", "placed_at": t0, "count": 90, "foes": 90, "store": 20, "inside": 0, "alarm": f.alert, "squads": list(squads.values()),
                 **({"short_at": t0 + 2 * DAY} if d >= 2 else {}),
                 "odds": {"foes": 90, "rows": rows[:10], "squads": f.s["military"]["squads"]}}
            tr.now, tr.last = t, {"scene": {"scene": s}, "citizens": [1]}
            j = [{"kind": "decision", "date": {"year": 0, "tick": t0 + 2 * DAY}, "action": {"type": "refresh_shelter"}, "result": {"ok": True, "tiles": 900, **W.DRY}}] if d >= 2 else []
            got = SD.judge(tr, {"cycles": 5, **SR.from_journal("short_siege", j, [])})
            if got:
                return got
    finally:
        CFG["all_out_any_odds_on"] = was


@test("the real planner at 0.1x, behind a shut gate and an open one: a pass with the switch, a fail without it, nobody sent")
def _():
    for shut in (True, False):
        got = real(True, shut)
        assert got[0] == "pass" and "4 of 4 squads sent" in got[1][0], (shut, got)
        got = real(False, shut)
        assert got[0] == "fail" and "nobody was sent" in got[1][0], (shut, got)


@test("whole on the made-up game: known to the bench, its switch known, its module shipped; pass, fail and void; the counter-run takes the switch off")
def _():
    assert "'ai-scenario-short'" in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    assert SX.unknown([], ["all_out_any_odds_on"], SC["config"]) == []
    plan, over = SX.settings(SC["config"], [], ["all_out_any_odds_on"], {})
    assert "all_out_any_odds_on" not in plan and over == {"switches_off": ["all_out_any_odds_on"]}
    assert SS.ODDS == CFG["all_out_min_ratio"] and SS.READY == CFG["min_squad_to_fight"]
    for play in ("pass", "fail", "void"):
        slot = SF.FakeSlot("short_siege", play)
        r = SB.Play(slot, "short_siege", clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
        assert r["outcome"] == play, (play, r["reasons"])


finish()
