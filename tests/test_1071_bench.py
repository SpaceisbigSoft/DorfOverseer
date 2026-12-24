"""(0.107.1) The scenario bench's second set: grow, thirst, berserk, raid20, caravan,
two; the health numbers and their comparison; the real minutes and batch --minutes.
brain/scenario_rules.py, scenario_health.py, scenario_times.py, scenario_bench.py,
lua/ai-feat-scenario.lua. No game: whole made-up runs, and the Lua over strict fakes.

    python tests/test_1071_bench.py
"""

from __future__ import annotations

import ast
import atexit
import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_health as SH  # noqa: E402
import scenario_rules as SR  # noqa: E402
import scenario_times as ST  # noqa: E402

DAY = SD.DAY
NEW = ("grow", "thirst", "berserk", "raid20", "caravan", "two")
GOOD = {"cycles": 5, "errors": 0, "restarts": 0}


_TMP = tempfile.mkdtemp(prefix="dfai-1071-")
atexit.register(shutil.rmtree, _TMP, True)


def new_dir() -> Path:
    return Path(tempfile.mkdtemp(dir=_TMP))


def play(name, how="pass", days=None, **script):
    return SF.play(name, how, days, script=script, log=lambda *_a: None)


def track(name, reply=None, **base):
    b = {"year": 250, "tick": 1000, "citizens": [1, 2, 3, 4], "soldiers": [4], "outside": [], "staged": [], "cut_off": [],
         "stock": {"drink": 80, "food": 80}, "entrances": [{"id": 1, "shut": False}], **base}
    return SD.Track(SD.SCENARIOS[name], reply or {}, b), b


def go(tr, b, days, **facts):
    tr.update({**b, "tick": 1000 + int(days * DAY), **facts})


# --- the rules ---------------------------------------------------------------------------------

@test("each new scenario can pass, fail and be void, and carries its numbers")
def _():
    for name in NEW:
        for how in ("pass", "fail", "void"):
            r = play(name, how)
            assert r["outcome"] == how, (name, how, r["reasons"])
            assert not r.get("trouble"), r["trouble"]
            assert r["minutes"] > 0
            if "played_days" in r:
                assert r["health"]["pop"] >= 40, r["health"]


@test("grow: played to its end whatever happens; neglect, an error, a low or unread stock; other deaths are only told")
def _():
    r = play("grow", die=[(10, 20)], cause="THIRST")
    assert r["outcome"] == "fail" and r["played_days"] >= 120 and "thirst" in r["reasons"][0], r["reasons"]
    r = play("grow", die=[(10, 20)])
    assert r["outcome"] == "pass" and "1 dead otherwise" in r["reasons"][0] and r["health"]["deaths_by_cause"] == {"STRUCK_DOWN": 1}
    r = play("grow", drink_end=1.5)
    assert r["outcome"] == "fail" and "drink 1.5 a head, 2 wanted" in r["reasons"][0], r["reasons"]
    r = play("grow", errors=1)
    assert r["outcome"] == "fail" and r["played_days"] >= 120, r["reasons"]
    assert play("grow", days=30)["played_days"] < 32


@test("thirst: back over the bar for two days, not for a moment; one dead fails; a stock never seen low is void")
def _():
    tr, b = track("thirst", {"ok": True, "what": "drink", "units": []})
    assert "placed" in tr.steps
    go(tr, b, 0.1, stock={"drink": 4, "food": 80})
    go(tr, b, 1, stock={"drink": 12, "food": 80})
    assert SD.judge(tr, GOOD) is None
    go(tr, b, 2, stock={"drink": 8, "food": 80})
    go(tr, b, 3.2, stock={"drink": 16, "food": 80})
    assert SD.judge(tr, GOOD) is None, "it fell in between"
    go(tr, b, 5.3, stock={"drink": 16, "food": 80})
    assert SD.judge(tr, GOOD)[0] == "pass"
    r = play("thirst", die=[(5, 9)], cause="THIRST")
    assert r["outcome"] == "fail" and "1 citizens died" in r["reasons"][0]
    assert play("thirst", drink_low=20)["outcome"] == "void"
    tr, b = track("thirst", {"ok": True})                       # (nothing was placed)
    assert SD.judge(tr, GOOD)[0] == "void"


@test("berserk: one more dead passes, two fail, his own death isn't counted; an order in the game or the journal fails")
def _():
    assert play("berserk", die=[(1, 9)])["outcome"] == "pass"
    assert play("berserk", die=[(1, 9), (2, 10)])["outcome"] == "fail"
    r = play("berserk", die=[(1, 1), (1.2, 9)])                 # (1: the berserk one)
    assert r["outcome"] == "pass" and "dead on day" in r["reasons"][0] and "1 other(s)" in r["reasons"][0], r["reasons"]
    row = {"kind": "decision", "action": {"type": "squad_orders", "squad_id": 3, "kill": [1, 7]}, "result": {"ok": True}}
    no = {**row, "result": {"ok": False, "error": "none of those units is a threat"}}
    assert SR.from_journal("insane", [row], [1]) == {"ordered": [1]}
    assert SR.from_journal("insane", [no, {**row, "action": {"type": "squad_orders", "kill": [7]}}], [1]) == {}
    tr, b = track("berserk", {"units": [1]})
    assert SD.judge(tr, {**GOOD, "ordered": [1]})[0] == "fail"
    # the madness gone again: the staging did not hold
    tr, b = track("berserk", {"units": [1]})
    go(tr, b, 0.5, staged=[{"id": 1, "found": True, "mood": "Berserk"}])
    assert SD.judge(tr, GOOD) is None
    go(tr, b, 2, staged=[{"id": 1, "found": True, "mood": "None", "citizen": True}])
    assert SD.judge(tr, GOOD)[0] == "void"


@test("raid20: the 14 days are played out, food and drink must hold; a fort poor before the raid is no evidence")
def _():
    r = play("raid20")
    assert r["played_days"] >= 14 and r["outcome"] == "pass", r["reasons"]
    assert play("raid20", gone=99)["outcome"] == "fail" and play("raid20", die=[(3, 9)])["outcome"] == "fail"
    assert play("raid20", stock_read=False)["outcome"] == "void"
    r = play("raid20", drink=1)
    assert r["outcome"] == "void" and "before it began" in r["reasons"][0], r["reasons"]


@test("caravan: no goods, no deal, one left outside without a way in: fail; still here at the end with a deal: pass")
def _():
    r = play("caravan")
    assert r["chain"]["at_depot"] < r["chain"]["goods_in"] < r["chain"]["traded"] < r["chain"]["caravan_left"], r["chain"]
    for script, word in (({"goods": None}, "no goods"), ({"deal": None}, "without a deal"), ({"cut": 15}, "no way in")):
        r = play("caravan", **script)
        assert r["outcome"] == "fail" and word in r["reasons"][0], (script, r["reasons"])
    assert play("caravan", leaves=99)["outcome"] == "pass"
    r = play("caravan", deal=None, own_danger=4)
    assert r["outcome"] == "void" and "danger of the game's own" in r["reasons"][0], r["reasons"]
    rows = [{"kind": "decision", "action": {"type": t}, "result": {"ok": True, **x}} for t, x in (
        ("bring_goods", {"items": 62}), ("trade_deal", {"traded": True}), ("trade_deal", {"traded": False}),
        ("trade_deal", {"traded": True, "dry_run": True}))]
    assert SR.from_journal("caravan", rows, []) == {"brought": 62, "deals": 1}
    # a caravan that can't be read is not one that left
    tr, b = track("caravan", {"what": "caravan"})
    go(tr, b, 1, caravan={"state": "AtDepot", "depot_goods": 3})
    go(tr, b, 2)
    assert "caravan_left" not in tr.steps


@test("two: each danger by its own rule, both at once: one failing fails, a second never placed is void")
def _():
    r = play("two")
    assert r["second"]["chain"]["resolved"] and r["chain"]["turned"] and len(r["reasons"]) == 2, r
    assert not r["other_dangers"], "the second's goblins are no danger of the game's own"
    assert any(e["what"] == "the second danger" for e in r["timeline"])
    r = play("two", alarm=5)
    assert r["outcome"] == "fail" and "second danger: no alarm" in r["reasons"][0], r["reasons"]
    r = play("two", die=[(8, 20), (8, 21), (8, 22)])
    assert r["outcome"] == "fail" and "first danger: 3" in r["reasons"][0], r["reasons"]
    assert play("two", die=[(8, 1), (8, 21), (8, 22)])["outcome"] == "pass", "the cursed one's own death is not counted, by neither"
    slot = SF.FakeSlot("two")
    ask = slot.ask
    slot.ask = lambda op, **q: {"ok": False, "rejected": True, "error": "a threat"} if op == "goblins" else ask(op, **q)
    r = SB.Play(slot, "two", clock=slot.clock, sleep=slot.sleep, log=lambda *_a: None).run()
    assert r["outcome"] == "void" and "not placed: a threat" in r["reasons"][0], r["reasons"]


# --- the numbers -------------------------------------------------------------------------------

REAL = json.loads((ROOT / "tests/fixtures/f1071/health_region4.json").read_text(encoding="utf-8"))


@test("real, region4 of 5 Dec: its spring of 251 against 255: what grew, what stood still")
def _():
    tmp = new_dir()
    d = tmp / "forts" / "x"
    d.mkdir(parents=True)
    (d / "perf.jsonl").write_text("\n".join(map(json.dumps, REAL["perf"])))
    (d / "timeline.csv").write_text("day,idle_free_pct,unhappy_pct\n1,0.0,2.0\n2,5.0,\n3,x,4.0\n")
    res = {"deaths": [{"cause": "THIRST"}, {"cause": None}], "ai": {"errors": 0, "cycles": 15}, "minutes": 26.3}
    h = SH.gather(REAL["start"], REAL["end"], tmp, REAL["journal"], res)
    assert h["pop"] == 100 and h["pop_change"] == 100 - REAL["start"]["dwarves"]["total"], h
    assert h["drink_per_head"] == 7.28 and h["food_per_head"] == 27.19, h
    assert h["squads_armed"] <= h["squads"] and h["squads"] == len(REAL["end"]["military"]["squads"]), h
    assert h["orders_stuck"] >= 1 and h["idle_pct"] == 2.5 and h["unhappy_pct"] == 3.0, h
    assert 0.5 < h["ai_s_cycle"] < 5 and h["deaths_by_cause"] == {"THIRST": 1, "unknown": 1}, h
    assert h["actions"] + h["refused"] <= 51 and "drink a head" in SH.table(h)


@test("a number that wasn't read is '-', never 0; a request without effect is counted from five")
def _():
    h = SH.gather(None, None, None, [], {})
    assert h["pop"] is None and h["orders_stuck"] is None and h["errors"] is None, h
    assert SH.table(h).splitlines()[0].split() == ["citizens", "at", "the", "end", "-"], SH.table(h)
    row = {"kind": "decision", "rule": "homes", "action": {"type": "house_dwarves"}, "result": {"ok": True, "housed": 0, "freed": 0, "merged": 0, "upgraded": 0}}
    did = {**row, "result": {**row["result"], "housed": 2}}
    no = {"kind": "decision", "rule": "ice", "action": {"type": "restrict_water"}, "result": {"ok": False, "error": "already so"}}
    assert SH.of_journal([row] * 4 + [did] * 9)["repeats"] == 0
    j = SH.of_journal([row] * 5 + [did] + [no] * 6)
    assert j["repeats"] == 2 and j["refused"] == 6 and j["actions"] == 6, j
    assert j["refused_top"][0] == {"what": "ice: restrict_water", "n": 6, "why": "already so"}, j


@test("compare: side by side, which way is better, and why two results may not be set against each other")
def _():
    a, b = play("grow"), play("grow", die=[(10, 20)])
    for r, md5, v in ((a, "m1", "0.107.0"), (b, "m1", "0.107.1")):
        r["source_md5"], r["bridge_version"] = md5, v
    b["health"].update(refused=9, drink_per_head=6.5, idle_pct=None)
    c = SH.compare(a, b)
    by = {r["key"]: r for r in c["rows"]}
    assert by["refused"]["better"] == "A" and by["drink_per_head"]["better"] == "B" and by["drink_per_head"]["diff"] == 1.5
    assert by["deaths"]["better"] == "A" and by["idle_pct"]["diff"] is None and by["errors"]["better"] == "", by
    assert len(c["notes"]) == 1, c["notes"]
    tmp = new_dir()
    for n, r in (("a", a), ("b", {**b, "source_md5": "m2", "played_days": 30})):
        (tmp / f"{n}.json").write_text(json.dumps(r))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert SB.main(["compare", str(tmp / "a.json"), str(tmp / "b.json"), "--out", str(tmp / "c.json")]) == 0
        assert SB.main(["compare", str(tmp / "a.json"), str(tmp / "none.json")]) == 3
        assert SB.main(["compare", str(tmp / "a.json"), str(tmp / "b.json"), "--out", str(tmp / "a.json")]) == 3
    text = out.getvalue()
    assert "0.107.0" in text and "not begin from the same save" in text and "not the same length" in text, text
    assert json.loads((tmp / "a.json").read_text())["scenario"] == "grow" and json.loads((tmp / "c.json").read_text())["rows"]


# --- the minutes -------------------------------------------------------------------------------

@test("an estimate: the scenario's own runs of that length, else what a day cost in others, else the 23 Dec numbers")
def _():
    sc = SD.SCENARIOS["raid20"]
    m, by = ST.estimate("raid20", sc, None, [])
    assert m == 5.3 and "no past run" in by, (m, by)
    # real, 23 Dec: 14 days of the beast, 5 minutes; its result has no minutes of its own
    old = ST.row({"scenario": "beast_surface", "outcome": "void", "started": "2026-12-23T14:42:28", "ended": "2026-12-23T14:47:26",
                  "played_days": 14.0, "days": 14})
    assert old["minutes"] == 5.0
    m, by = ST.estimate("grow", SD.SCENARIOS["grow"], None, [old])
    assert 20 < m < 30 and "1 other run" in by, (m, by)
    own = [{"scenario": "raid20", "outcome": o, "minutes": x, "days": 14} for o, x in
           (("pass", 6.0), ("fail", 8.0), ("void", 1.0), ("pass", 7.0))]
    assert ST.estimate("raid20", sc, None, own) == (7.0, "3 past run(s)")
    assert ST.estimate("raid20", sc, 30, own)[1].startswith("no past run"), "another length is no evidence"
    tmp = new_dir()
    ST.record(tmp, {**own[0], "run_id": "r1", "game_days": 15})
    (tmp / "r").mkdir()
    (tmp / "r" / "x.json").write_text(json.dumps({**own[0], "run_id": "r1"}))
    (tmp / "r" / "y.json").write_text(json.dumps({**own[1], "run_id": "r2"}))
    assert [r["run_id"] for r in ST.past(tmp, tmp / "r")] == ["r1", "r2"]
    ST.record(tmp, {**own[0], "dry_run": True})
    assert len(ST.past(tmp)) == 1


@test("batch --minutes: what doesn't fit is skipped and told, a shorter one after it still runs")
def _():
    tmp = new_dir()
    now = [0.0]
    ran = []

    def popen(cmd, **_k):
        name, out = cmd[cmd.index("--scenario") + 1], Path(cmd[cmd.index("--out") + 1])
        ran.append(name)
        now[0] += 6 * 60
        out.write_text(json.dumps({"scenario": name, "outcome": "pass", "reasons": ["ok"], "minutes": 6.0, "played_days": 5}))
        return SimpleNamespace(wait=lambda *_a: 0)
    a = SimpleNamespace(slot_dir=str(tmp / "slot"), game_dir=str(tmp / "g"), save="s", out_dir=str(tmp / "out"), args=None,
                        days=0, minutes=15)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = SB.one_slot(a, ["raid20", "grow", "smoke", "beast_surface"], popen, clock=lambda: now[0])
    assert ran == ["raid20", "smoke"] and code == 2, (ran, code)
    b = json.loads(next((tmp / "out").glob("*/batch.json")).read_text())
    assert [r["outcome"] for r in b["runs"]] == ["pass", "skipped", "pass", "skipped"], b
    assert "of 15 left" in b["runs"][1]["reasons"][0] and "2 not run or skipped" in out.getvalue(), out.getvalue()
    with contextlib.redirect_stdout(io.StringIO()):
        assert SB.main(["batch", "--scenario", "mood", "--slots", "x.json", "--out-dir", str(tmp), "--minutes", "5"]) == 3
        assert SB.main(["batch", "--scenarios", "mood", "--slot-dir", "a", "--game-dir", "g", "--save", "s", "--out-dir", str(tmp),
                        "--minutes", "0"]) == 3
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert SB.main(["list"]) == 0
    assert out.getvalue().count("real min") == len(SD.SCENARIOS) and "raid20" in out.getvalue()


# --- the Lua, over strict fakes ----------------------------------------------------------------

# the first set's fake game (tests/test_106_scenario.py), read, not imported: importing runs its tests
WORLD = next(n.value.value for n in ast.parse((ROOT / "tests/test_106_scenario.py").read_text(encoding="utf-8")).body
             if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LUA_WORLD")
MORE = r"""
local env, W, H = ...
local S, df = H.strict, env.df
local g = df.global
W.list = {DRINK = {}, FOOD = {}, MEAT = {}, FISH = {}, CHEESE = {}, PLANT = {}}
g.world.items = {other = W.list}
W.size = {}
W.item = function(list, id, n, flags)
    local it = S('item_drinkst', {id = id, flags = flags or {}})
    it.getStackSize = function(self) return W.size[self] end
    it.setStackSize = function(self, k) assert(k > 0) if W.no_shrink then error('no') end W.size[self] = k end
    W.size[it] = n
    table.insert(W.list[list], it)
    return it
end
-- (as DFHack's Items.cpp: taken out of its list, hidden, forbidden, marked removed)
env.dfhack.items = {remove = function(it)
    if W.stuck then return false end
    for i, x in ipairs(W.list.DRINK) do if x == it then table.remove(W.list.DRINK, i) break end end
    it.flags.forbid, it.flags.removed, it.flags.garbage_collect = true, true, true
    return true
end}
df.mood_type = {[-1] = 'None', [0] = 'Fey', [6] = 'Raving', [7] = 'Berserk', None = -1, Raving = 6, Berserk = 7}
env.dfhack.units.isSane = function(u) return W.never_mad or not (u.mood == 6 or u.mood == 7) end
W.kill = {}
df.squad_order_kill_listst = {is_instance = function(_, o) return W.kill[o] == true end}
W.order = function(ids, other) local o = {units = ids} W.kill[o] = not other return o end
W.squad = S('squad', {id = 9, orders = {}})
df.squad = {find = function(id) assert(id == 9) return W.squad end}
df.building_item_role_type = {TEMP = 0}
W.contained = {}
W.depot = S('building_tradedepotst', {id = 60, centerx = 100, centery = 100, z = 10, contained_items = W.contained,
    getBuildStage = function() return W.unbuilt and 1 or 3 end, getMaxBuildStage = function() return 3 end})
g.world.buildings.other.TRADE_DEPOT = {W.depot}
g.plotinfo.civ_id, g.plotinfo.caravans = 7, {}
g.timed_events = {}
df.timed_event_type = {Caravan = 0}
df.historical_entity = {find = function(id) if not W.no_civ then return {id = id} end end}
df.caravan_state = {T_trade_state = {[0] = 'None', [1] = 'Approaching', [2] = 'AtDepot', [3] = 'Leaving', [4] = 'Stuck'}}
W.merchants = function(civ, state, tribute) table.insert(g.plotinfo.caravans,
    S('caravan_state', {entity = civ, trade_state = state, time_remaining = 900, flags = {tribute = tribute or false}})) end
local run = env.dfhack.run_command_silent
env.dfhack.run_command_silent = function(name, ...)
    if name ~= 'force' then return run(name, ...) end
    table.insert(W.calls, 'force ' .. table.concat({...}, ' '))
    if W.no_event then return 'unable to find civilization', 1 end
    table.insert(g.timed_events, {type = 0, season = 0, season_ticks = 1, entity = {id = 7}, feature_ind = -1})
    return '', 0
end
local util = env.reqscript('ai-util')
util.fort_entity = function() return {squads = {9}} end
local spawn = env.reqscript('ai-spawn')
local one = spawn.spawn_units
spawn.spawn_tiles = function() local o = {} for i = 1, W.tiles or 40 do o[i] = {x = i, y = 0, z = 3} end return o end
spawn.spawn_units = function(o)
    W.asked = o
    if o.count == 1 then return one(o) end
    local ids = {}
    for _ = 1, W.fewer or o.count do local i = one(o) ids[#ids + 1] = i[1] W.danger[i[1]] = true end
    return ids, nil, {route = 'native', equipped = true, armed = #ids}
end
"""


def lua_world(mark="r1"):
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    lua = LuaRuntime(unpack_returned_tuples=True)
    H = lua.table()
    install(lua, H)
    env, w = lua.execute(WORLD, (ROOT / "lua/ai-feat-scenario.lua").read_text(encoding="utf-8"), H)
    lua.execute(MORE, env, w, H)
    w.decode = lambda t: lua.table_from(json.loads(t))
    w.env, w.run = env, lua.execute
    tmp = new_dir()
    w.save_path = str(tmp)
    if mark:
        w.site["ai-overseer/run"] = lua.table_from({"id": "any"})
        (tmp / "ai-scenario.json").write_text(json.dumps({"copy": "AI Run X", "run_id": mark}))

    def to(v):
        return lua.table_from({k: to(x) for k, x in v.items()}) if isinstance(v, dict) else \
            lua.table_from([to(x) for x in v]) if isinstance(v, list) else v

    def back(v):
        if type(v).__name__ != "_LuaTable":
            return v
        keys = list(v.keys())
        return [back(v[k]) for k in sorted(keys)] if keys and all(isinstance(k, int) for k in keys) else {k: back(v[k]) for k in keys}

    def ask(op, run="r1", **q):
        return back(env.handle(to({"op": op, "run": run, **q})))
    return ask, w, to


def drinks(w, *sizes):
    for i, n in enumerate(sizes):
        w.item("DRINK", 500 + i, n)


OPS = {"thirst": {"per_head": 1}, "berserk": {}, "raid20": {"count": 20}, "caravan": {}}


@test("Lua: the four new stagings refuse an unmarked fort and a halted AI and touch nothing; dry changes nothing")
def _():
    need_lua()
    for case in ("unmarked", "halted", "dry"):
        for op, a in OPS.items():
            ask, w, to = lua_world(None if case == "unmarked" else "r1")
            drinks(w, 25, 25)
            w.halted = case == "halted"
            r = ask(op, args=a, **({"dry": True} if case == "dry" else {}))
            assert r["ok"] is (case == "dry"), (case, op, r)
            assert len(w.calls) == 0 and len(w.list.DRINK) == 2 and w.units[2].mood == -1, (case, op)
            assert w.site["ai-overseer/scenario"] is None, (case, op)


@test("Lua: thirst: the drink goes down to one a head exactly, by removal; the merchants' is left; read back or not ok")
def _():
    need_lua()
    ask, w, to = lua_world()
    drinks(w, 25, 30)
    w.item("DRINK", 600, 40, to({"trader": True}))
    w.item("FOOD", 601, 12)
    w.item("PLANT", 602, 5, to({"rotten": True}))
    r = ask("thirst", args={"per_head": 1})
    assert r["ok"] is True and r["had"] == 55 and r["left"] == 5 and r["what"] == "drink" and r["food"] == 12, r
    f = ask("watch")
    assert f["stock"] == {"drink": 5, "food": 12} and len(w.list.DRINK) == 2, f
    r = ask("thirst", args={"per_head": 1})
    assert r["rejected"] is True and "only 5 drinks" in r["error"], r
    ask, w, to = lua_world()
    drinks(w, 25, 25)
    w.stuck = True
    r = ask("thirst")
    assert r["ok"] is False and not r.get("rejected") and "would not go" in r["error"], r
    ask, w, to = lua_world()
    w.list.DRINK = None
    assert "could not be counted" in ask("thirst")["error"] and "drink" not in ask("watch")["stock"]


@test("Lua: berserk: a civilian inside, his job dropped, read back as insane; none fit: refused; a kill order on him is seen")
def _():
    need_lua()
    ask, w, to = lua_world()
    w.set_job(2)
    r = ask("berserk", args={"way": "set"})
    assert r["ok"] is True and r["units"] == [2] and r["kind"] == "Berserk" and w.units[2].mood == 7, r
    assert w.units[2].job.current_job is None
    f = ask("watch", units=[2])
    assert f["staged"][0]["mood"] == "Berserk" and f["staged"][0]["sane"] is False and f["ordered"] == {}, f
    w.squad.orders = to([])
    w.squad.orders[1] = w.order(to([2, 77]), True)              # (another kind of order: not one)
    assert ask("watch", units=[2])["ordered"] == {}
    w.squad.orders[2] = w.order(to([2, 77]))
    assert ask("watch", units=[2])["ordered"] == [2]
    w.squad = None
    assert "ordered" not in ask("watch", units=[2])
    ask, w, to = lua_world()
    assert ask("berserk", args={"kind": "raving"})["kind"] == "Raving" and "kind" in ask("berserk", args={"kind": "sad"})["error"]
    ask, w, to = lua_world()
    for i in (2, 3, 4):
        w.units[i].pos.x = 60                                   # all outside
    assert ask("berserk", args={"way": "set"})["rejected"] is True and w.units[2].mood == -1
    ask, w, to = lua_world()
    w.never_mad = True
    r = ask("berserk", args={"way": "set"})
    assert r["ok"] is False and "still reads as sane" in r["error"], r


@test("Lua: raid20: twenty at the edge with gear and as attackers; too little room, another threat, some missing: not ok")
def _():
    need_lua()
    ask, w, to = lua_world()
    r = ask("raid20", args={"count": 20})
    assert r["ok"] is True and r["placed"] == 20 and len(r["units"]) == 20 and r["equipped"] is True, r
    assert w.asked.spread == 5 and w.asked.pos.x == 0 and list(w.asked.flags.values()) == ["marauder", "active_invader", "invader_origin"]
    assert len(list(w.asked.equip.values())) == 2
    ask, w, to = lua_world()
    w.tiles = 12
    r = ask("raid20")
    assert r["rejected"] is True and "only 12 open tiles" in r["error"] and w.asked is None, r
    ask, w, to = lua_world()
    w.fewer = 13
    r = ask("raid20")
    assert r["ok"] is False and len(r["units"]) == 13 and "13 of 20" in r["error"], r
    ask, w, to = lua_world()
    w.no_edge = True
    assert ask("raid20")["rejected"] is True and "1-30" in ask("raid20", args={"count": 31})["error"]


@test("Lua: caravan: DFHack's force, read back among the coming events; no depot, one here already, no civilisation: refused")
def _():
    need_lua()
    ask, w, to = lua_world()
    r = ask("caravan")
    assert r["ok"] is True and r["what"] == "caravan" and list(w.calls.values()) == ["force Caravan player"], r
    assert ask("watch")["caravan"] == {"state": "None", "depot_goods": 0}
    w.merchants(9, 2)                                           # another people's
    w.merchants(7, 2, True)                                     # a tribute
    assert ask("watch")["caravan"]["state"] == "None"
    w.merchants(7, 3)
    w.merchants(7, 2)
    for i, (mode, trader) in enumerate(((0, False), (0, True), (2, False))):      # (2: what the depot is built of)
        w.contained[i + 1] = to({"use_mode": mode, "item": {"flags": {"trader": trader}}})
    assert ask("watch")["caravan"] == {"state": "AtDepot", "time_left": 900, "depot_goods": 1}
    assert "here already" in ask("caravan")["error"]
    for flag, word in (("unbuilt", "no trade depot"), ("no_civ", "no home civilisation"), ("no_event", "coming events")):
        ask, w, to = lua_world()
        w[flag] = True
        r = ask("caravan")
        assert r["ok"] is False and word in r["error"], (flag, r)


@test("Lua: who is outside without a way in; unknown where the inside is: not told, never nobody")
def _():
    need_lua()
    ask, w, to = lua_world()
    w.units[3].pos.x = 60
    assert ask("watch")["cut_off"] == [3]
    w.G.fort_interior = lambda: None
    assert "cut_off" not in ask("watch")


if __name__ == "__main__":
    finish()
