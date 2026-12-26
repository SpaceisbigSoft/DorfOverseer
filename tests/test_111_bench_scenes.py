"""(0.111) The scenes for what no game has shown (brain/scenario_scenes.py, lua/ai-scenario-scenes.lua), a run's own switches
(brain/scenario_switches.py), one load for more dangers and the way back in a gauntlet (scenario_gauntlet, scenario_wayback).

    python tests/test_111_bench_scenes.py
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

from harness import ROOT, finish, need_lua, test

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402
import scenario_long as SL  # noqa: E402
import scenario_scenes as SC  # noqa: E402
import scenario_switches as SW  # noqa: E402
import scenario_wayback as WB  # noqa: E402

DAY = SD.DAY


def quiet(*_a):
    pass


def borrow(name: str) -> dict:
    """Another test file's helpers without its tests."""
    f = ROOT / f"tests/{name}.py"
    tree = ast.parse(f.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "_")]
    space = {"__name__": name, "__file__": str(f)}
    exec(compile(tree, str(f), "exec"), space)  # noqa: S102
    return space


def gauntlet(slot, **kw):
    g = SG.Gauntlet(SB, slot, clock=slot.clock, sleep=slot.sleep, log=quiet, **kw)
    return g, g.run()


# --- the scenes' rules -----------------------------------------------------------------------------

@test("each scene can pass, fail and be void in the made-up game, and `all` leaves them out")
def _():
    for name in SC.GROUP:
        for how in ("pass", "fail", "void"):
            r = SF.play(name, how, log=quiet)
            assert r["outcome"] == how and not r.get("trouble"), (name, how, r["reasons"], r.get("trouble"))


def relief_run(cfg: dict) -> tuple:
    """The first game's fault played on by the AI's own rule: the gates open the cycle after `relief` names the goblins."""
    F = borrow("test_110_first_game")
    import planner_alarm_held as H
    from planner import Memory
    sc = SD.SCENARIOS["shut_out"]
    base = {"year": 257, "tick": 1000, "citizens": list(range(1, 41)), "soldiers": list(range(30, 41)), "entrances": [{"id": 1, "shut": True}],
            "outside": [], "staged": []}
    tr = SD.Track(sc, {"units": [900, 901], "year": 257, "tick": 1000}, base)
    s = {"men": 2, "alive": 2, "ordered": 6, "stuck": 0, "gates": "shut"}
    got = None
    for t in range(1300, 1000 + 8 * DAY, 300):
        if (t - 1000) % DAY == 0 and "opened_at" not in s and H.relief(F["night"](), Memory(), cfg):
            s["opened_at"] = tr.start + t - 1000
        if "opened_at" in s:
            s.setdefault("helped_at", tr.start + t - 1000 + 100)
            if t > 1000 + 3 * DAY:
                s["over_at"] = tr.start + 3 * DAY
        else:
            s["stuck"] += 300
        gone = "over_at" in s
        tr.update({**base, "tick": t, "scene": {"scene": dict(s)},
                   "staged": [{"id": i, "found": True, "dead": gone, "active": True, "reach": False} for i in (900, 901)]})
        got = SD.judge(tr, {"cycles": 5, "errors": 0})
        if got:
            break
    return got, F["CFG"]


@test("today's fault as a scene: with alarm_relief_on the help gets out and it passes; without it, it must fail")
def _():
    from planner_core import PLANNER_CONFIG
    got, cfg = relief_run(dict(PLANNER_CONFIG))
    assert got[0] == "pass", got
    got, _c = relief_run(dict(cfg, alarm_relief_on=False))
    assert got[0] == "fail" and "stood behind the fort's own shut gates" in got[1][0], got


@test("a bridge: late up, late down, people cut off, half of them not in: each a fail; the danger gone too soon: void")
def _():
    rule = SD.SCENARIOS["refuge"]["rule"]

    class T:
        start, now, tr = 0, 5 * DAY, None
        last: dict = {}

        def day(self, t=None):
            return round((self.now if t is None else t) / DAY, 2)
    tr = T()

    def one(final=False, **kw):
        tr.last = {"scene": {"scene": {"kind": "refuge", "sent_at": 100, "inside_at": DAY, "up_at": DAY + 100, "gone_at": 2 * DAY, "down_at": 2 * DAY + 200,
                                       "hid": 30, "hiders": 30, "cut": 0, "cut_long": 0, **kw}}}
        return SC.KINDS["bridge"](tr, rule, final)
    assert one()[0] == "pass"
    assert one(up_at=None, gone_at=None, down_at=None)[0] == "fail" and one(down_at=None)[0] == "fail"
    assert one(cut=2, cut_most=2)[0] == "fail" and one(cut_long=900, cut_most=1)[0] == "fail" and one(hid=10)[0] == "fail"
    assert one(sent_at=None)[0] == "void" and one(sent_at=None, gone_at=None)[0] == "fail"
    tr.last = {"scene": {"broken": True, "error": "x"}}
    assert SC.KINDS["bridge"](tr, rule, False)[0] == "void"


@test("the outside findings: a chained vampire is held, a squad on a mission was not stolen, no fail for a gate the time was too short for")
def _():
    sc = SD.SCENARIOS["vampire"]
    base = {"year": 1, "tick": 0, "citizens": [1, 2], "soldiers": [], "entrances": [{"id": 1, "shut": False}]}
    tr = SD.Track(sc, {"units": [1]}, base)
    tr.update({**base, "tick": 300, "staged": [{"id": 1, "found": True, "dead": False, "active": True, "citizen": True, "held": True, "reach": True}]})
    assert tr.over == {1: "held"}
    kinds = {**SD.KINDS}
    assert kinds["vampire"](tr, sc["rule"], False) is None and kinds["vampire"](tr, sc["rule"], True)[0] == "fail"      # (0.115: a sentence ends)
    th = SD.SCENARIOS["thief"]
    tr = SD.Track(th, {"units": [900]}, base)
    tr.fates([{"id": 2, "found": False, "away": True}])
    tr.over[900] = "dead"
    tr.last = {**base, "dangers_told": {"thief": {"moved": 50}}}
    assert kinds["thief"](tr, th["rule"], True)[0] == "pass", kinds["thief"](tr, th["rule"], True)
    tr.gone.add(1)
    assert kinds["thief"](tr, th["rule"], True)[0] == "fail"
    go = SD.SCENARIOS["goblins"]
    tr = SD.Track(go, {"units": [900]}, base)
    tr.now, tr.steps, tr.over = 10 * DAY, {"resolved": 10 * DAY - 600, "gates_shut": DAY, "alarm": 100}, {900: "dead"}
    tr.last = {**base, "entrances": [{"id": 1, "shut": True}]}
    assert kinds["threat"](tr, go["rule"], True)[0] == "void"
    f = SD.SCENARIOS["surface_fire"]
    tr = SD.Track(f, {"units": [], "what": "fire"}, base)
    tr.now = 14 * DAY
    tr.last = {**base, "cut_off": [], "dangers_told": {"fire": {"now": 1657, "most": 1657}}}
    assert kinds["fire"](tr, f["rule"], True)[0] == "pass"
    tr.last["cut_off"] = [2]
    assert kinds["fire"](tr, f["rule"], True)[0] == "fail" and kinds["fire"](tr, f["rule"], False) is None


# --- the switches of one run ----------------------------------------------------------------------------

@test("a run's own switches: over the entry's, over config.json's off list, which is only read; an unknown name is told")
def _():
    plan, over = SW.settings({"defence_line_on": True, "x": 7}, ["grandplan_on"], [], {"switches_off": ["defence_line_on", "taverns_on"]})
    assert plan == {"defence_line_on": True, "x": 7, "grandplan_on": True} and over == {"switches_off": ["taverns_on"]}
    plan, over = SW.settings({"drop_on": True}, [], ["drop_on", "taverns_on"], {})
    assert plan == {} and over == {"switches_off": ["drop_on", "taverns_on"]} and SW.settings(None, [], [], {"switches_off": ["a_on"]}) == ({}, {})
    assert SW.names(["a_on,b_on", "a_on"]) == ["a_on", "b_on"]
    try:
        SW.settings({}, ["a_on"], ["a_on"], {})
        raise AssertionError("on and off at once")
    except ValueError:
        pass
    assert SW.unknown(["grandplan_on", "wild_fliers_on", "alarm_relief_on"], ["taverns_on"], SD.SCENARIOS["refuge"]["config"]) == []
    assert SW.unknown(["no_such_on", "arrivals_leash_citizens"], [], {"y": 1}) == ["no_such_on", "arrivals_leash_citizens", "y"]
    for n, sc in SD.SCENARIOS.items():
        assert SW.unknown([], [], sc.get("config") or {}) == [], n


@test("...and the overseer of that run has them, by its own reading: on although config.json says off, off although it is on")
def _():
    import dfhack
    import overseer
    import scenario_ruler
    import switches_off
    P = overseer.PLANNER_CONFIG
    was, real = {k: P[k] for k in ("defence_line_on", "taverns_on", "alarm_relief_on")}, dfhack.read_config
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        tmp = Path(tmp)
        theirs = {"switches_off": ["defence_line_on", "taverns_on"], "dfhack_port": 5}
        s = SB.Slot.__new__(SB.Slot)
        s.spend, s.on, s.off, s.scenario, s.slot, s.rundir, s.info = False, ["defence_line_on"], ["alarm_relief_on"], "goblins", tmp, tmp, {}
        try:
            dfhack.read_config = lambda path=None: dict(theirs)
            s.ruler_settings()
            scenario_ruler.install(tmp, SB.THIS)
            SB.run_config(tmp, P)
            switches_off.apply()
            assert P["defence_line_on"] is True and P["alarm_relief_on"] is False and P["taverns_on"] is False
            assert s.info["switches"] == {"on": ["defence_line_on"], "off": ["taverns_on", "alarm_relief_on"]}, s.info
        finally:
            dfhack.read_config = real
            P.update(was)
            switches_off.APPLIED.clear()


@test("the command lines hand them on: run, batch, gauntlet, and a failed danger played alone")
def _():
    from types import SimpleNamespace
    a = SimpleNamespace(switches_on=["a_on", "b_on"], switches_off=None)
    assert SB.switch_args(a) == ["--switches-on", "a_on,b_on"]
    p = SL.parser("gauntlet").parse_args(["--switches-on", "a_on,b_on", "--dangers", "walls", "--together"])
    assert SW.names(p.switches_on) == ["a_on", "b_on"] and p.together and SG.checked(p.dangers) == ["refuge", "line"]
    slot = SF.LongFake("pass", plays={"goblins": "fail"})
    slot.on, slot.off = ["a_on"], []
    cmds = []

    def popen(cmd, **_k):
        cmds.append(cmd)
        out = Path(cmd[cmd.index("--out") + 1])
        out.write_text(json.dumps({"scenario": "goblins", "outcome": "pass", "reasons": []}))
        return SimpleNamespace(wait=lambda *_a: 0)
    with tempfile.TemporaryDirectory() as tmp:
        slot.slot, slot.game = Path(tmp), Path(tmp)
        SG.Gauntlet(SB, slot, names=["patient", "goblins"], popen=popen, out=Path(tmp) / "g.json", clock=slot.clock, sleep=slot.sleep, log=quiet).run()
    assert cmds and cmds[0][-2:] == ["--switches-on", "a_on"], cmds


# --- one load for more -------------------------------------------------------------------------------------

@test("the plain ones first, then those with settings of their own in one group: the overseer starts again once, the game never")
def _():
    slot = SF.LongFake("pass")
    g, r = gauntlet(slot, names=["refuge", "goblins", "line", "shut_out"], repeat=False)
    assert [p["name"] for p in r["parts"]][:2] == ["goblins", "shut_out"] and {p["name"] for p in r["parts"]} == set(g.names), r["table"]
    assert r["outcome"] == "pass", r["reasons"]
    assert slot.calls.count("launch") == 1 and slot.calls.count("start_ai") == 2, [c for c in slot.calls if "ai" in c]
    assert g.group["defence_refuge_on"] is True and g.group["defence_line_on"] is True and r["parts"][-1]["settings"] == g.group
    slot = SF.LongFake("pass")
    g, r = gauntlet(slot, names=["goblins", "refuge"], repeat=False, together=True)
    assert slot.calls.count("start_ai") == 1 and slot.parts_config["config"]["defence_refuge_on"] is True and r["outcome"] == "pass"


@test("one waited for comes when it stands, the others meanwhile")
def _():
    slot = SF.LongFake("pass")
    real, ready = slot.watch, {"refuge": 40, "line": 3}

    def watch():
        r = real()
        for k, d in ready.items():
            r[k] = {"state": "ready" if slot.past_start(d) else "building"}
        return r
    slot.watch = watch
    _g, r = gauntlet(slot, names=["refuge", "line"], repeat=False)
    assert [p["name"] for p in r["parts"]] == ["line", "refuge"], [p["name"] for p in r["parts"]]


@test("a danger several times in one game, and the sets by name; clashing settings and doubles are refused")
def _():
    slot = SF.LongFake("pass")
    _g, r = gauntlet(slot, names=["goblins", "goblins:2", "goblins:3"], repeat=False)
    assert r["outcome"] == "pass" and [p["name"] for p in r["parts"]] == ["goblins", "goblins:2", "goblins:3"] and slot.begun == ["goblins"] * 3
    assert SG.checked(["way_back", "short"]) == ["goblins", "patient", "bodies", "overseer_killed", "way_back"]
    for names in SG.SETS.values():
        assert SG.checked(names)
    for bad in (["goblins", "goblins"], ["goblinz"]):
        try:
            SG.checked(bad)
        except ValueError:
            continue
        raise AssertionError(bad)


# --- the way back ----------------------------------------------------------------------------------------------

def held(**kw):
    return {"ok": True, "only_assigned": [5], "bridges_up": [], "cut": 0, "alarm": False, "zones_asleep": 1, "forbidden": 9, "burrows": {}, **kw}


def way(after: dict, code=0, older=None, popen=None):
    slot = SF.LongFake("pass")
    slot.held_first, real = held(), slot.ask
    slot.ask = lambda op, **q: dict(after) if op == "held" else real(op, **q)
    slot.way_back = lambda say: (say("after 0 day(s):\n  done: bench crew, 2 held, 0 left"), code)[1]
    return slot, *gauntlet(slot, names=["way_back", "goblins"], repeat=True, older=older, popen=popen or (lambda *a, **k: None))


@test("the way back comes last, with the overseer stopped; what the game's own fields still hold is a fail, whatever it says itself")
def _():
    slot, _g, r = way(held())
    row = r["parts"][-1]
    assert [p["name"] for p in r["parts"]] == ["goblins", "way_back"] and row["outcome"] == "pass" and row["kept"], row
    assert slot.want_held is True and slot.calls.index("stop_ai") > slot.calls.index("goblins")
    for bad, word in ((held(only_assigned=[5, 9]), "only assigned jobs"), (held(bridges_up=[77]), "77 still up"), (held(cut=2), "cut off"),
                      (held(alarm=True), "alarm"), (held(cut=None), "could not be read")):
        row = way(bad)[2]["parts"][-1]
        assert row["outcome"] == "fail" and word in row["reasons"][0], row
    row = way(held(), code=1)[2]["parts"][-1]
    assert row["outcome"] == "fail" and "left by its own word" in row["reasons"][0]
    assert way({"ok": False, "error": "x"})[2]["parts"][-1]["outcome"] == "void"
    bad, said = WB.against(held(), held(zones_asleep=4))
    assert not bad and said == ["zones asleep: 1 before, 4 now"]


@test("the older version then plays the very save the way back left, with its own bench; a fail of it fails the way back")
def _():
    from types import SimpleNamespace
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp) / "DFBench-0.109.3"
        (old / "brain").mkdir(parents=True)
        (old / "brain" / "scenario_bench.py").write_text("")
        cmds = []

        def popen(cmd, **k):
            cmds.append((cmd, k))
            Path(cmd[cmd.index("--out") + 1]).write_text(json.dumps({"scenario": "smoke", "outcome": "fail", "reasons": ["the overseer logged 3 error(s)"]}))
            return SimpleNamespace(wait=lambda *_a: 1)
        slot = SF.LongFake("pass")
        slot.held_first, real = held(), slot.ask
        slot.ask = lambda op, **q: held() if op == "held" else real(op, **q)
        slot.way_back, slot.game = (lambda say: 0), Path(tmp)
        _g, r = gauntlet(slot, names=["way_back"], older=str(old), popen=popen, out=Path(tmp) / "g.json")
        (cmd, k), row = cmds[0], r["parts"][-1]
        assert cmd[2] == str(old / "brain" / "scenario_bench.py") and cmd[cmd.index("--scenario") + 1] == "smoke" and cmd[cmd.index("--save") + 1] == row["kept"], cmd
        assert "DFAI_LOG_DIR" not in k["env"] and k["cwd"] == str(old)
        assert row["outcome"] == "fail" and "older version" in row["reasons"][0] and r["outcome"] == "fail", row


# --- the game's side ---------------------------------------------------------------------------------------------

EXTRA = r"""
return function(W, src)
  local env = W.env
  local e = setmetatable({}, {__index = env})
  assert(load(src, 'ai-scenario-scenes', 't', e))()
  local T, X = W.T, {ops = e, said = {}}
  local shut = {}
  X.shut = shut
  W.rows = {{id = 1, kind = 'stair', shut = false}, {id = 4, kind = 'surface', shut = false}}
  W.gt = {GATES = {scanned = true, entrances = {{id = 1, kind = 'stair', equipment = {{}}, x = 60, y = 5, z = 10}, {id = 4, kind = 'surface', equipment = {{}}, x = 60, y = 5, z = 10}},
                   inside = {}}, gates_persist = function() end, unkey = function(k) return k, 5, 10 end}
  T.shut_all = function(_, l) for _, r in ipairs(W.rows) do r.shut = true end end
  T.hold_shut = function(_, l, act) T.shut_all(_, l) return act() end
  T.hold_result = function() end
  T.may_go_out = function() return function(u) return not (X.unfit and X.unfit[u.id]) and T.outside(u.pos) == false and T.group(u.pos) == T.interior_group() end end
  T.holding = function() return false end
  T.open_all_of = function(_, l) for _, r in ipairs(W.rows) do r.shut = false end end
  T.near_spot = function() return {x = 60, y = 5, z = 10} end
  T.goblins = function(a, dry)
    if dry then return {ok = true, dry_run = true} end
    X.goblins_at = a.spot
    local ids = {}
    for i = 1, a.count do W.next = W.next + 1; W.unit(W.next, 75, {race = 2}); ids[i] = W.next end
    return {ok = true, units = ids}
  end
  env.dfhack.units.teleport = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z} return true end
  local SP = env.reqscript('ai-spawn')
  SP.standable = function(x, y, z, sky) return z == 10 and x > 0 and x < 200 and (not sky or T.outside({x = x})) and not (X.wall and X.wall[x]) end
  SP.spawn_tiles = function(p) return {{x = p.x, y = p.y, z = p.z}, {x = p.x + 1, y = p.y, z = p.z}} end
  W.orders = {}
  local real = env.reqscript
  env.reqscript = function(n)
    if n == 'ai-util' then return {fort_entity = function() return {squads = {5, 6}} end} end
    if n == 'ai-defence-works' then return {report = function() return {works = X.works or {}} end} end
    if n == 'ai-defence-breach' then return {report = function() return X.breach or {} end} end
    return real(n)
  end
  env.df.squad = {find = function(id) return {orders = W.orders[id] or {}} end}
  env.df.squad_order_kill_listst = {is_instance = function() return true end}
  X.ask = function(op, a, dry) return e.stage(op, a, dry == true, T) end
  return X
end
"""


class Scene:
    def __init__(self):
        need_lua()
        G = borrow("test_110_gauntlet_lua")
        self.g = G["Game"](folk=9)
        self.py = G["py"]
        self.W = self.g.W
        self.X = self.g.lua.execute(EXTRA)(self.W, (ROOT / "lua/ai-scenario-scenes.lua").read_text(encoding="utf-8"))

    def ask(self, op, dry=False, **a):
        return self.py(self.X.ask(op, self.g.to(a), dry))

    def told(self):
        return self.py(self.X.ops.facts())


@test("shut_out: two of one squad outside, the gates shut, goblins 18-28 tiles off; soldiers with orders behind shut gates are counted")
def _():
    s = Scene()
    for i, sq in ((2, 5), (3, 5), (4, 6), (5, 6), (6, 6)):
        s.g.men[i - 1].military.squad_id = sq
    assert s.ask("shut_out", dry=True)["ok"] and s.g.men[1].pos.x < 50, "dry: nobody moved"
    s.W.no_spot = None
    s.W.T.surface_spot = s.g.lua.eval("function() return {x = 100, y = 5, z = 10} end")
    r = s.ask("shut_out")
    assert r["ok"] and r["men"] == [2, 3] and len(r["units"]) == 5, r
    assert s.g.men[1].pos.x >= 100 and s.W.rows[1].shut is True and 18 <= abs(s.X.goblins_at.x - 100) <= 28, dict(s.X.goblins_at)
    s.W.run(500)
    t = s.told()["scene"]
    assert t["stuck"] == 0 and t["alive"] == 2 and t["out"] == 2 and t["gates"] == "shut", t
    s.W.orders[6] = s.g.to([{"units": r["units"]}])
    s.W.run(1000)
    t = s.told()["scene"]
    assert 950 <= t["stuck"] <= 1050 and t["ordered"] == 3 and "opened_at" not in t, t
    for x in (1, 2):
        s.W.rows[x].shut = False
    s.g.men[3].pos.x = 60
    s.W.run(100)
    t2 = s.told()["scene"]
    assert t2["opened_at"] and t2["helped_at"] and t2["stuck"] <= t["stuck"] + 25, t2
    for i in r["units"]:
        s.W.dead[i] = True
    s.W.run(100)
    assert s.told()["scene"]["over_at"] and not s.told().get("broken"), s.told()


@test("shut_out is refused without a second lot of soldiers inside, and with the gates shut already")
def _():
    s = Scene()
    for i in (2, 3):
        s.g.men[i - 1].military.squad_id = 5
    assert "three more" in s.ask("shut_out")["error"]
    s.W.rows[1].shut = s.W.rows[2].shut = True
    assert "no surface gate stands open" in s.ask("shut_out")["error"]


@test("the second line: up seen, held for half a day, the goblins taken off, down seen, nobody cut off")
def _():
    s = Scene()
    assert "no second line" in s.ask("line")["error"]
    work = s.g.to([{"kind": "line", "state": "ready", "linked": True, "up": False}])
    s.X.works = work
    assert s.py(s.X.ops.bench())["line"]["state"] == "ready"
    r = s.ask("line")
    s.W.run(100)
    for x in (1, 2):
        s.W.rows[x].shut = True
    work[1].up = True
    s.W.run(400)
    t = s.told()["scene"]
    assert t["shut_at"] and t["up_at"] and "gone_at" not in t, t
    s.W.run(400)
    t = s.told()["scene"]
    assert t["gone_at"] and t["taken_off"] and sorted(s.g.gone()) == sorted(r["units"]), t
    work[1].up = False
    s.W.run(100)
    t = s.told()["scene"]
    assert t["down_at"] >= t["gone_at"] and t["cut"] == 0, t


@test("bench(): a refuge without its stores is not ready yet, and says so")
def _():
    s = Scene()
    s.X.works = s.g.to([{"kind": "refuge", "state": "ready", "linked": True, "up": False, "drink": 10, "meals": 50, "hiders": 30}])
    got = s.py(s.X.ops.bench())
    assert got["refuge"]["state"] == "building" and got["refuge"]["stage"] == "stores" and got["line"]["state"] == "none", got


@test("the refuge: the beast stands outside until those who hide are in, is set down inside far from the bridge, taken off once it was up")
def _():
    s = Scene()
    lua = s.g.lua
    s.W.g.world.raws.creatures = lua.eval("{all = {{creature_id = 'CYCLOPS'}, {creature_id = 'MINOTAUR'}}}")
    s.W.T.put_beast = lua.eval("function(W) return function(race, p) W.next = W.next + 1; W.unit(W.next, p.x, {race = 2}); return {ok = true, race = race, units = {W.next}} end end")(s.W)
    for x in range(1, 50):
        s.W.gt.GATES.inside[x] = True
    assert "no refuge" in s.ask("refuge")["error"]
    row = {"kind": "refuge", "state": "ready", "linked": True, "up": False, "drink": 99, "meals": 99, "hiders": 8, "inside": 0, "in_use": False,
           "box": {"x1": 1, "x2": 4, "y1": 1, "y2": 9, "z": 10}, "mouth": {"x": 5, "y": 5, "z": 10}}
    work = s.g.to([row])
    s.X.works = work
    r = s.ask("refuge")
    beast = s.W.units[r["units"][0]]
    assert r["ok"] and r["race"] == "MINOTAUR" and beast.pos.x == 60, r
    s.W.run(300)
    assert beast.pos.x == 60 and "inside_at" not in s.told()["scene"]
    work[1].in_use, work[1].inside = True, 7
    s.W.run(100)
    t = s.told()["scene"]
    assert t["inside_at"] and t["hid"] == 7 and 32 <= beast.pos.x < 50, (t, beast.pos.x)
    work[1].up = True
    s.W.run(700)
    assert "gone_at" not in s.told()["scene"], "(0.113) four days, not half a one"
    s.W.run(4800)
    t = s.told()["scene"]
    assert t["up_at"] and t["gone_at"] and t["taken_off"] and s.g.gone() == r["units"], t
    work[1].up = False
    s.W.run(100)
    t = s.told()["scene"]
    assert t["down_at"] and not s.told().get("broken") and not s.told().get("error"), s.told()


@test("the breach: no hole while a gate is open; one wall tile between the fort's floor and open ground opened, then found and closed")
def _():
    s = Scene()
    lua = s.g.lua
    lua.execute("""local W, X = ...
      local env = W.env
      X.wall = {[49] = true}
      local E = {[0] = 'NONE', 'FLOOR', 'WALL'}
      env.df.tiletype_shape = {[1] = 'FLOOR', [2] = 'WALL'}
      env.df.tiletype_material = {[1] = 'STONE', [2] = 'SOIL'}
      env.df.tiletype = {attrs = {[7] = {shape = 2, material = 1}, [8] = {shape = 1, material = 1}}, StoneFloor1 = 8, SoilFloor1 = 8}
      env.dfhack.maps.getTileType = function(x) return X.wall[x] and 7 or 8 end
      env.dfhack.maps.enableBlockUpdates = function() end
      env.dfhack.maps.getTileBlock = function(x)
        local col = setmetatable({}, {__newindex = function(_, _, v) assert(v == 8) X.wall[49] = nil end})
        return {tiletype = {[x % 16] = col}, designation = {[x % 16] = {[5] = {hidden = true}}}}
      end""", s.W, s.X)
    for x in (47, 48):
        s.W.gt.GATES.inside[x] = True
    for x in (1, 2):
        s.W.gt.GATES.entrances[x].x = 20
    r = s.ask("breach")
    assert r["ok"] and r["hole"]["how"] == "floor" and r["hole"]["wall"]["x"] == 49, r
    s.W.run(600)
    assert "opened_at" not in s.told()["scene"] and s.X.wall[49]
    for x in (1, 2):
        s.W.rows[x].shut = True
    s.W.run(500)
    t = s.told()
    assert t["scene"]["opened_at"] and not s.X.wall[49] and s.W.g.world.reindex_pathfinding is True and not t.get("error"), t
    s.X.breach = s.g.to({"open": {"x": 50, "y": 5, "z": 10}})
    s.W.run(100)
    assert s.told()["scene"]["found_at"]
    s.X.wall[49] = True
    s.W.run(100)
    assert s.told()["scene"]["closed_at"] and not s.told().get("broken")


LAKE = r"""
return function(s_W, X, row)
  local env = s_W.env
  X.row, X.flow = row, {}
  local p = {x = 20, y = 5, zr = 10, zb = 9, zw = 14, stair = {x = 21, y = 5}, gate = {x = 26, y = 5}, water = {x = 32, y = 5}}
  local L = {HALF = 2, report = function() return X.row end, load_state = function() return {plan = p} end}
  local real = env.reqscript
  env.reqscript = function(n)
    if n == 'ai-lake-cistern' then return L end
    if n == 'ai-beast-invite' then return {beast_races = function() return {{id = 'FB_WALKS', index = 0}, {id = 'FB_SWIMS', index = 1}} end} end
    return real(n)
  end
  s_W.g.world.raws.creatures = {all = {[0] = {caste = {{flags = {}, misc = {buildingdestroyer = 2}}}}, {caste = {{flags = {CAN_SWIM_INNATE = true}, misc = {buildingdestroyer = 2}}}}}}
  env.dfhack.maps.getTileFlags = function(x, y, z) return {flow_size = X.flow[x .. ',' .. y .. ',' .. z] or 0} end
  env.dfhack.maps.getTileBlock = function(bx, by, z)
    return {designation = setmetatable({}, {__index = function(_, x) return setmetatable({}, {__index = function(_, y)
      return setmetatable({}, {__newindex = function(_, k, v) assert(k == 'flow_size') X.flow[bx .. ',' .. by .. ',' .. z] = v end}) end}) end})}
  end
  s_W.T.group = function(q) return q.x > 40 and 7 or 1 end
  s_W.T.put_beast = function(race, q) s_W.next = s_W.next + 1; s_W.unit(s_W.next, q.x, {race = 2, y = q.y}); X.race = race; return {ok = true, units = {s_W.next}} end
  s_W.T.outside = function() return false end
end
"""


def lake(row):
    s = Scene()
    s.g.lua.execute(LAKE)(s.W, s.X, s.g.to(row))
    return s


@test("the reserve: its stages written down; a swimming beast as it fills, the gate seen shut before it is near; done; water too high told")
def _():
    s = lake({"searching": True})
    r = s.ask("reserve", beasts=["filling"])
    assert r["ok"] and r["what"] == "reserve", r
    s.W.run(300)
    s.X.row = s.g.to({"stage": "filling", "gate": "open", "depth": 1, "sealed": False})
    s.W.run(300)
    t = s.told()["scene"]
    b = t["beasts"][0]
    assert s.X.race == "FB_SWIMS" and b["swims"] and b["off"] >= 45 and "shut_at" not in b and [x["stage"] for x in t["stages"]] == ["search", "filling"], t
    s.X.row = s.g.to({"stage": "filling", "gate": "shut", "held": "a beast, 40 tiles off", "depth": 1})
    s.W.units[b["id"]].pos.x, s.W.units[b["id"]].pos.y = 40, 5
    s.W.run(300)
    b = s.told()["scene"]["beasts"][0]
    assert b["shut_at"] and b["near"] <= 10 and "open_near" not in b and "beast" in b["held"], b
    s.W.run(4000)
    assert s.told()["scene"]["beasts"][0]["taken_off"]
    s.X.row = s.g.to({"stage": "done", "gate": "shut", "depth": 5, "sealed": True, "well_built": True})
    s.W.run(200)
    t = s.told()["scene"]
    assert t["done_at"] and t["most"] == 5 and "high_at" not in t and s.py(s.X.ops.bench())["reserve"]["state"] == "ready", t
    s.X.flow["20,5,12"] = 3
    s.W.run(200)
    assert s.told()["scene"]["high"] == "x20 y5 z12" and not s.told().get("error"), s.told()


@test("the reserve that stands: the destroyer set into its lake; its room let down to 2/7 and followed until it is sealed again")
def _():
    done = {"stage": "done", "gate": "shut", "depth": 5, "sealed": True, "well_built": True}
    assert "does not stand" in lake({"stage": "dig"}).ask("reserve_after", what="low")["error"]
    s = lake(done)
    r = s.ask("reserve_after", what="destroyer")
    t = s.W.units[r["units"][0]]
    assert r["ok"] and (t.pos.x, t.pos.z) == (32, 10), r
    s.W.run(300)
    assert s.told()["scene"]["in_lake"] and "inside_at" not in s.told()["scene"]
    t.pos.x, t.pos.z = 20, 9
    s.W.run(200)
    assert s.told()["scene"]["inside_at"]
    s = lake(done)
    assert s.ask("reserve_after", what="low")["ok"] and s.X.flow["20,5,9"] == 2
    s.W.run(200)
    assert "done_at" not in s.told()["scene"], "the old done is no refill"
    s.X.row = s.g.to({"stage": "filling", "gate": "open", "depth": 3})
    s.W.run(200)
    s.X.row = s.g.to(done)
    s.W.run(200)
    assert s.told()["scene"]["done_at"] and not s.told().get("error"), s.told()


@test("names: tiles, flags and lists the scenes use are DFHack 53.17's; every tool is handed over; the file sizes")
def _():
    N = json.loads((ROOT / "tests/fixtures/df-names.json").read_text(encoding="utf-8"))["types"]
    src = (ROOT / "lua/ai-scenario-scenes.lua").read_text(encoding="utf-8")
    f = (ROOT / "lua/ai-feat-scenario.lua").read_text(encoding="utf-8")
    assert not [t for t in re.findall(r"'((?:Soil|Stone)\w+)'", src) if t not in N["tiletype"]["v"]]
    assert {"ANY_ZONE", "BRIDGE", "STOCKPILE"} <= set(N["buildings_other_id"]["v"]) and "IN_PLAY" in N["items_other_id"]["v"]
    assert "only_do_assigned_jobs" in N["unit_flags4"]["v"] and "active" in N["civzone_activity_flag"]["v"]
    tools = set(re.findall(r"(\w+) = \w+", f[f.index("TOOLS = {"):f.index("}", f.index("TOOLS = {"))]))
    used = set(re.findall(r"\bT\.(\w+)", re.sub(r"--[^\n]*", "", src)))
    assert used <= tools, used - tools
    ops = set(re.findall(r"(\w+) = \w+", re.search(r"^OPS = \{(.*?)\}", src, re.M | re.S)[1]))
    assert ops == set(re.findall(r"'(\w+)'", re.search(r"ipairs\(\{('shut_out'.*?)\}\)", f)[1]))
    assert len(src.encode()) < 60000 and len(f.encode()) < 60000


if __name__ == "__main__":
    finish()
