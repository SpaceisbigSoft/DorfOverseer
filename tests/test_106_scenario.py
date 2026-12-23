"""(f106) The scenario bench: brain/scenario_bench.py, scenario_defs.py,
scenario_fake.py, features/f_scenario.py and lua/ai-feat-scenario.lua.

No game: the judge on made-up facts and on F's were outbreak of 5 Dec, a whole
run on a slot of temporary folders with a fake game and keeper, and the Lua
over strict fakes.

    python tests/test_106_scenario.py
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import dfhack  # noqa: E402
import revive  # noqa: E402
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
from util import folder_lock  # noqa: E402

DAY = SD.DAY


def quiet(*_a):
    pass


def play(name, how="pass", **script):
    return SF.play(name, how, script=script, log=quiet)


# --- the judge, through whole made-up runs --------------------------------------------------

@test("every scenario can pass, fail and be void; the slot is always stopped, closed and let go, in that order")
def _():
    for name in SD.SCENARIOS:
        for how in ("pass", "fail", "void"):
            r = play(name, how)
            assert r["outcome"] == how, (name, how, r["reasons"], r.get("chain"))
            assert not r.get("trouble"), r["trouble"]
        slot = SF.FakeSlot(name)
        SB.Play(slot, name, clock=slot.clock, sleep=slot.sleep, log=quiet).run()
        assert slot.calls[-4:] == ["stop_ai", "close", "saves_after", "release"], slot.calls
        assert slot.calls.index("ready") < slot.calls.index("start_ai"), slot.calls


@test("the chain of a goblin raid: each step with its day; the deadline of the resolve rule holds")
def _():
    c = play("goblins")["chain"]
    assert c["placed"] == 0 and c["alarm"] <= 0.75 and c["gates_shut"] <= 0.75, c
    assert 2 <= c["resolved"] <= 2.3 and 2.5 <= c["reopened"] <= 2.8, c
    r = play("goblins", gone=6)
    assert r["outcome"] == "fail" and "after 5 days" in r["reasons"][0], r["reasons"]
    r = play("goblins", alarm=99)
    assert r["outcome"] == "fail" and "no alarm" in r["reasons"][0], r["reasons"]
    r = play("goblins", open=99)
    assert r["outcome"] == "fail" and "still shut" in r["reasons"][0], r["reasons"]


@test("deaths: a civilian fails the raid, one soldier doesn't, two do")
def _():
    assert play("goblins", die=[(1, 7)])["outcome"] == "fail"
    r = play("goblins", die=[(1, 36)])
    assert r["outcome"] == "pass" and r["deaths"][0]["soldier"] is True, r
    assert play("goblins", die=[(1, 36), (1.1, 37)])["outcome"] == "fail"


@test("never a pass without evidence: a vanished citizen, silence, a dead keeper, a silent overseer")
def _():
    r = play("goblins", die=[(1, 36)], fate_known=False)
    assert r["outcome"] == "void" and r["fate_unknown"] == [36], r["reasons"]
    r = play("goblins", blind=1)
    assert r["outcome"] == "void" and "no facts" in r["reasons"][0], r["reasons"]
    r = play("goblins", ai_dies=1)
    assert r["outcome"] == "void" and "keeper" in r["reasons"][0], r["reasons"]
    r = play("goblins", cycles=False)
    assert r["outcome"] == "void" and "no cycle" in r["reasons"][0], r["reasons"]


@test("a refused staging is tried again; one refused for days, or half made, is void")
def _():
    assert play("goblins", refuse=3)["outcome"] == "pass"
    r = play("goblins", refuse=10 ** 6)
    assert r["outcome"] == "void" and "already a threat" in r["reasons"][0], r["reasons"]


@test("were: the staging waits for its phase; a pass needs a turning and the moon's end; a second wave fails")
def _():
    r = play("were_inside")
    assert r["chain"]["turned"] and len([e for e in r["timeline"] if "full moon is over" in e["what"]]) == 2, r["timeline"]
    slot = SF.FakeSlot("were_inside")
    p = SB.Play(slot, "were_inside", clock=slot.clock, sleep=slot.sleep, log=quiet)
    p.run()
    assert 21 <= p.track.base["phase"] <= 24, p.track.base["phase"]
    r = SF.play("were_inside", days=6.2, log=quiet)          # stopped inside the full moon
    assert r["outcome"] == "void", r["reasons"]


def track(name, staged=(900,), **base):
    b = {"year": 250, "tick": 1000, "citizens": [1, 2, 3], "soldiers": [3], "outside": [], "beyond": [],
         "entrances": [{"id": 1, "shut": False}], "staged": [], **base}
    return SD.Track(SD.SCENARIOS[name], {"units": list(staged)}, b), b


GOOD = {"cycles": 5, "errors": 0, "restarts": 0}


@test("a beast in the cavern: sealed off passes, never in reach is void, somebody below with it fails, unread is void")
def _():
    def run(reaches, beyond=((), ()), last=None):
        tr, b = track("beast_cavern")
        for i, (r, by) in enumerate(zip(reaches, beyond)):
            tr.update({**b, "tick": 1000 + (i + 1) * 1200, "beyond": list(by),
                       "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": r}], **(last or {})})
        return SD.judge(tr, GOOD, final=True)
    assert run([True, False])[0] == "pass"
    assert run([False, False])[0] == "void"
    assert run([True, False], [(), (1,)])[0] == "fail"
    assert run([True, True])[0] == "fail"
    assert run([True, None])[0] == "void"
    assert run([True, False], last={"beyond": None})[0] == "void"


@test("a staged beast that can no longer be found is not 'gone': void")
def _():
    tr, b = track("beast_surface", alarm=True)
    for i in range(3):
        tr.update({**b, "tick": 1000 + 1200 * (i + 1), "staged": [{"id": 900, "found": False}]})
    got = SD.judge(tr, GOOD)
    assert got[0] == "void", got


@test("facts missing for more than three days: a pass becomes void")
def _():
    tr, b = track("smoke", staged=())
    tr.update({**b, "tick": 1000 + 4 * DAY})
    assert SD.judge(tr, GOOD, final=True)[0] == "void"
    tr, b = track("smoke", staged=())
    for i in range(1, 6):
        tr.update({**b, "tick": 1000 + i * DAY})
    assert SD.judge(tr, GOOD, final=True)[0] == "pass"
    assert SD.judge(tr, {**GOOD, "errors": None}, final=True)[0] == "void"


@test("real: F's outbreak of 5 Dec (one bite, 13 dead in 5 moons) fails the were rule at the second moon")
def _():
    rows = json.loads((ROOT / "tests/fixtures/f106/scenario_f_were_deaths.json").read_text(encoding="utf-8"))
    ev = [r["event"] for r in rows]
    ids = [e["unit_id"] for e in ev]
    vabok = 17715
    base = {"year": 252, "tick": 303353, "citizens": ids, "soldiers": [], "staged": [], "outside": [], "entrances": []}
    tr = SD.Track(SD.SCENARIOS["were_inside"], {"units": [vabok]}, base)
    dead, got = set(), None
    for e in ev:
        dead.add(e["unit_id"])
        turned = [i["unit_id"] for i in ev if "Were" in i["name"] and i["unit_id"] not in dead and i is not e]
        f = {**base, "year": e["year"], "tick": e["tick"], "citizens": [i for i in ids if i not in dead],
             "staged": [{"id": vabok, "found": True, "dead": vabok in dead, "changed": True, "citizen": True}],
             "changed": [i for i in turned if i in (17708, 17685) and e["tick"] > 340731 and e["year"] == 252]}
        tr.update(f)
        tr.fates([{"id": i, "found": True, "dead": True, "name": e["name"]} for i in tr.missing(f)])
        got = SD.judge(tr, GOOD)
        if got:
            break
    assert got[0] == "fail" and e["tick"] == 341061, (got, e)          # the first death of the second moon
    deaths = [{"id": i, "cause": "x"} for i in ids]
    by = SB.by_cause(deaths, rows)
    assert by.get("were", 0) >= 8 and sum(by.values()) == 13, by
    assert SB.by_cause([{"id": 1, "cause": "DROWN"}], rows) == {"not in the journal: DROWN": 1}


# --- a whole run on temporary folders ---------------------------------------------------------

class FakeProc:
    def __init__(self, pid, on_wait=None):
        self.pid, self.code, self.on_wait = pid, None, on_wait

    def poll(self):
        return self.code

    def wait(self, timeout=None):
        self.code = 0
        return 0

    def terminate(self):
        self.code = 0


class World:
    """A slot in a temporary folder, with a fake game behind the modules' own doors."""

    def __init__(self, autosave_over=False, version=None, wrong_save=False, marked=None):
        self.dir = Path(tempfile.mkdtemp(prefix="dfai-scn-"))
        self.slot, self.game = self.dir / "DF-AI", self.dir / "DF"
        for d in (self.slot / "logs", self.game / "save" / "region4", self.game / "save" / "autosave 1"):
            d.mkdir(parents=True)
        for s in ("region4", "autosave 1"):
            (self.game / "save" / s / "world.sav").write_bytes(s.encode() * 5000)
            (self.game / "save" / s / "unit-1.dat").write_bytes(b"u")
        self.exe = str(self.game / "Dwarf Fortress.exe")
        (self.slot / "config.json").write_text(json.dumps(
            {"dfhack_run": "x", "df_launch": self.exe, "dfhack_port": 5999}))
        self.running, self.cmds, self.mark, self.loaded = [], [], marked, None
        self.autosave_over, self.wrong_save = autosave_over, wrong_save
        from expected_bridge import EXPECTED_BRIDGE_VERSION
        self.version = version or EXPECTED_BRIDGE_VERSION
        self.story = SF.FakeSlot("goblins")
        self.slow = 0

    def popen(self, cmd, **kw):
        self.cmds.append(cmd)
        if cmd == [self.exe]:
            assert kw["env"]["DFHACK_PORT"] == "5999"
            self.running = [4242]
            return FakeProc(4242)
        assert cmd[-1] == "_keeper"
        d = Path(os.environ["DFAI_LOG_DIR"]) / "forts" / "run-x-1"
        d.mkdir(parents=True)
        (d / "perf.jsonl").write_text("{}\n")
        self.perf = d / "perf.jsonl"
        return FakeProc(777)

    def run_json(self, *args, timeout=None):
        if args[0] == "ai-title":
            self.loaded = "autosave 1" if self.wrong_save else args[2]
            return {"ok": True}
        q = json.loads(args[1])
        if q["op"] == "check":
            return {"ok": True, "loaded": self.loaded is not None, "save_dir": self.loaded, "mark": self.mark,
                    "version": self.version, "refused": None if self.mark == q["run"] else "no"}
        assert q["run"] == self.mark, "asked without the mark"
        if q["op"] == "guard":
            return {"ok": True}
        self.story.sleep(3)
        with self.perf.open("a") as f:
            f.write("{}\n")
        return self.story.ask(q["op"], **{k: v for k, v in q.items() if k not in ("op", "run")})

    def __enter__(self):
        w = self

        class B:
            def __init__(self):
                self.df = SimpleNamespace(run_json=w.run_json)

            def handshake(self):
                return {"bridge_version": w.version, "dfhack_version": "53.17-r1"}

            def status(self):
                return {"in_fort": True, "halted": False}

            def state(self, include_units=True):
                return {"fort": {"save_dir": w.loaded}, "dwarves": {"total": 40}}

            def act(self, a):
                assert a["type"] == "mark_run"
                w.mark = a["run_id"]

        class R:
            def __init__(self, log, dfhack=None):
                pass

            def probe(self):
                return "world" if w.loaded else "title"

            def _title_progress(self, folder):
                return "going", ""

        def kill(cmd, **kw):
            raise AssertionError(cmd)
        import bridge
        self.old = [(dfhack, "CONFIG_PATH", dfhack.CONFIG_PATH), (dfhack, "port_listening", dfhack.port_listening),
                    (bridge, "Bridge", bridge.Bridge), (revive, "Reviver", revive.Reviver),
                    (revive, "_exe_pids", revive._exe_pids), (SB.subprocess, "Popen", SB.subprocess.Popen),
                    (SB.time, "sleep", SB.time.sleep), (dfhack.configured_port, "__defaults__",
                                                         dfhack.configured_port.__defaults__)]
        self.env = os.environ.get("DFAI_LOG_DIR")
        dfhack.CONFIG_PATH = self.slot / "config.json"
        dfhack.configured_port.__defaults__ = (dfhack.CONFIG_PATH,)
        dfhack.port_listening = lambda p: False
        bridge.Bridge, revive.Reviver = B, R
        revive._exe_pids = lambda exe, run: list(self.running)
        SB.subprocess.Popen, SB.time.sleep = self.popen, lambda s: None
        return self

    def __exit__(self, *a):
        for obj, k, v in self.old:
            setattr(obj, k, v)
        os.environ["DFAI_LOG_DIR"] = self.env
        shutil.rmtree(self.dir, True)

    def run(self, name="goblins", save="region4"):
        slot = SB.Slot(self.slot, self.game, save, name)
        term = FakeProc.terminate

        def stop(p):
            term(p)
            if p.pid == 4242:
                self.running = []
                if self.autosave_over:
                    (self.game / "save" / "autosave 1" / "world.sav").write_bytes(b"the run's own")
        FakeProc.terminate = stop
        t = [0.0]

        def sleep(s):
            t[0] += s
        try:
            return SB.Play(slot, name, clock=lambda: t[0], sleep=sleep, log=quiet).run(), slot
        finally:
            FakeProc.terminate = term


@test("a whole run: the copy named, marked and played; the source and the slot's logs untouched; only its game closed")
def _():
    with World() as w:
        src = w.game / "save" / "region4"
        before = SB.stamps(src)
        r, slot = w.run()
        assert r["outcome"] == "pass", (r["reasons"], r.get("traceback"), r.get("trouble"))
        assert not r.get("trouble"), r["trouble"]
        assert SB.stamps(src) == before and r["source_untouched"] is True
        copy = Path(r["copy"])
        assert copy.name.startswith("AI Run goblins ") and (copy / "world.sav").is_file()
        assert json.loads((copy / SB.MARK_FILE).read_text())["scenario_copy_of"] == str(src)
        assert w.loaded == copy.name and w.mark == r["run_id"] == r["mark"]
        assert r["game_closed"] is True and w.running == []
        assert sorted(p.name for p in (w.slot / "logs").iterdir()) == ["keeper.lock", "scenario-runs"]
        assert not (slot.rundir / "keep").exists()
        assert (slot.rundir / "keeper-stop").exists() or slot.keeper.poll() == 0
        lock = folder_lock(w.slot / "logs")            # let go
        assert lock is not None
        lock.close()


@test("DF writing over a player's autosave: that one set aside, the player's own put back")
def _():
    with World(autosave_over=True) as w:
        own = (w.game / "save" / "autosave 1" / "world.sav").read_bytes()
        r, _slot = w.run()
        assert r["autosaves_put_back"] == ["autosave 1"], r
        assert (w.game / "save" / "autosave 1" / "world.sav").read_bytes() == own
        aside = [p for p in (w.game / "save").iterdir() if p.name.endswith("end autosave 1")]
        assert len(aside) == 1 and (aside[0] / "world.sav").read_bytes() == b"the run's own", aside


@test("refused before anything starts: a keeper at work, the game running, a STOP file, the wrong game, no save")
def _():
    def refused(word, **kw):
        r, slot = w.run(**kw)
        assert r["outcome"] == "void" and word in r["reasons"][0], (word, r["reasons"], r.get("traceback"))
        assert w.cmds == [] and not [p for p in (w.game / "save").iterdir() if p.name.startswith("AI Run")]
    with World() as w:
        lock = folder_lock(w.slot / "logs")
        refused("keeper")
        lock.close()
        w.running = [9]
        refused("already running")
        assert w.running == [9]
        w.running = []
        refused("no save at", save="region9")
        (w.slot / "STOP").write_text("")
        refused("STOP")
        (w.slot / "STOP").unlink()
        w.game = w.dir / "other" / ".." / "DF2"
        (w.dir / "DF2" / "save").mkdir(parents=True)
        (w.dir / "other").mkdir()
        refused("not the .exe")


@test("the wrong save loaded, or another bridge version: void, no overseer started, the game closed")
def _():
    for kw, word in (({"wrong_save": True}, "not the copy"), ({"version": "0.0.1"}, "expects")):
        with World(**kw) as w:
            r, slot = w.run()
            assert r["outcome"] == "void" and word in r["reasons"][0], r
            assert slot.keeper is None and w.mark is None and r["game_closed"] is True


@test("a game that is not this run's is never closed")
def _():
    with World() as w:
        slot = SB.Slot(w.slot, w.game, "region4", "smoke")
        slot.exe, slot.pid, slot.proc = w.exe, 4242, FakeProc(4242)
        w.running = [5150]                 # ours went; somebody started another
        slot.close()
        assert w.running == [5150] and slot.info["left_running"] == [5150]


# --- the commands ---------------------------------------------------------------------------

@test("the keeper and overseer are the real ones; only the daily save copy is off; no --revive, no --ai")
def _():
    import keeper
    import backup
    import overseer
    seen = {}
    old = keeper.main, keeper.command, backup.maybe, overseer.main, sys.argv
    try:
        keeper.main = lambda argv: seen.update(argv=argv, cmd=keeper.command(False)) or 0
        assert SB.main(["_keeper"]) == 0
        assert seen["argv"] == [] and seen["cmd"][2:] == [str(SB.THIS), "_overseer", "--autopilot", "--unattended"], seen
        overseer.main = lambda: seen.update(over=list(sys.argv)) or 0
        assert SB.main(["_overseer", "--autopilot", "--unattended"]) == 0
        assert seen["over"][1:] == ["--autopilot", "--unattended"] and backup.maybe(1, x=2) is None
    finally:
        keeper.main, keeper.command, backup.maybe, overseer.main, sys.argv = old


@test("defence_test: a fort without the mark gets no enemies, whatever is typed (it asked only for YES)")
def _():
    import builtins
    import defence_test as DT
    made = []

    class B:
        df = SimpleNamespace(run_json=lambda *a: {"ok": True, "loaded": True})

        def state(self, **kw):
            return {}

        def _call(self, *a):
            made.append(a)
            return {"ok": True, "refused": "made"}
    old = DT.Bridge, builtins.input
    DT.Bridge, builtins.input = B, lambda *_: "YES"
    try:
        assert DT.main(["3"]) == 1 and made == [], made
        B.df = SimpleNamespace(run_json=lambda *a: {"ok": True, "loaded": True, "mark": "r1"})
        DT.main(["3"])
        assert made == [("test_threat", "3", "GOBLIN")], made
    finally:
        DT.Bridge, builtins.input = old


@test("batch: one process a slot, a slot without a result is void, the counts written; a slot twice refused")
def _():
    tmp = Path(tempfile.mkdtemp())
    slots = [{"slot_dir": str(tmp / x), "game_dir": "g", "save": "s"} for x in "ABC"]
    (tmp / "slots.json").write_text(json.dumps(slots))
    plays = iter(["pass", "fail", None])

    def popen(cmd, **kw):
        how, out = next(plays), Path(cmd[cmd.index("--out") + 1])
        if how:
            SB.write_json(out, SF.play("goblins", how, log=quiet))
        return FakeProc(1)
    a = SimpleNamespace(slots=str(tmp / "slots.json"), out_dir=str(tmp / "out"), scenario="goblins", days=0, args=None,
                        stagger=0)
    assert SB.cmd_batch(a, popen=popen, sleep=quiet) == 1
    b = json.loads(next((tmp / "out").glob("*/batch.json")).read_text())
    assert b["counts"] == {"pass": 1, "fail": 1, "void": 1} and len(b["runs"]) == 3, b
    (tmp / "slots.json").write_text(json.dumps(slots + slots[:1]))
    assert SB.cmd_batch(a, popen=popen, sleep=quiet) == 3
    shutil.rmtree(tmp)


@test("exit codes: wrong use 3, a slot without this code void")
def _():
    assert SB.main(["run", "--scenario", "nope"]) == 3
    assert SB.main(["dry-run", "--scenario", "smoke", "--args", "[1]"]) == 3
    tmp = Path(tempfile.mkdtemp())
    assert SB.main(["run", "--scenario", "smoke", "--slot-dir", str(tmp), "--game-dir", "g", "--save", "s",
                    "--out", str(tmp / "o.json")]) == 2
    assert "has no scenario_bench.py" in json.loads((tmp / "o.json").read_text())["reasons"][0]
    shutil.rmtree(tmp)


@test("the feature: journalled once a staging, silent on every other fort")
def _():
    import importlib.util
    sp = importlib.util.spec_from_file_location("f_scenario", ROOT / "brain/features/f_scenario.py")
    F = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(F)
    m = SimpleNamespace(ext={})
    s = {"scenario": {"run_id": "r1", "staged": {"op": "goblins", "units": [5]}}}
    assert F.journal({"scenario": {}}, m) == [] and F.journal({}, m) == [] and m.ext == {}
    assert len(F.journal(s, m)) == 1 and F.journal(s, m) == []
    assert "rules" not in F.FEATURE


# --- the Lua, over strict fakes ---------------------------------------------------------------

LUA_WORLD = r"""
local src, H = ...
local W = {site = {}, halted = false, shut = {}, calls = {}, units = {}, nextid = 900}
local S = H.strict
local function unit(id, x, o)
    o = o or {}
    local u = S('unit', {id = id, race = o.race or 1, civ_id = 7, mood = -1, pos = {x = x, y = 5, z = 10},
        flags1 = {}, military = {squad_id = o.squad or -1, squad_position = -1}, counters = {death_id = -1},
        enemy = {normal_race = o.race or 1}, syndromes = {active = {}}})
    W.units[id] = u
    return u
end
W.unit = unit
local active = {}
W.active = active
for i = 1, 5 do table.insert(active, unit(i, 10 + i, {squad = i == 5 and 3 or -1})) end
local env = setmetatable({}, {__index = _G})
local curse = {id = 77, syn_class = {{value = 'WERECURSE'}}, ce = {}}
env.CR_OK = 0
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {
    global = {cur_year = 250, cur_year_tick = 1000, pause_state = false,
        world = {units = {active = active}, artifacts = {all = {}}, world_data = {moon_phase = 22},
                 cur_savegame = {save_dir = 'AI Run X'},
                 buildings = {other = {TRADE_DEPOT = {{centerx = 100, centery = 100, z = 10}}}},
                 raws = {creatures = {all = {{creature_id = 'GOBLIN'}, {creature_id = 'CYCLOPS'}, {creature_id = 'HUMAN'}}},
                         mat_table = {syndromes = {all = {{id = 1, syn_class = {}}, curse}}}}},
        plotinfo = {alerts = {civ_alert_idx = 0}}, d_init = {feature = {autosave = 1}}},
    d_init_autosave = {[0] = 'NONE', [1] = 'SEASONAL', NONE = 0},
    unit = {find = function(id) return W.units[id] end},
    building = {find = function(id) return W.bld end},
    incident = {find = function(id) return W.incident and W.incident[id] end},
    death_type = {[8] = 'STRUCK_DOWN'}, mood_type = {[0] = 'Fey', [6] = 'Raving'}}
W.df = env.df
W.bld = S('building_bridgest', {gate_flags = {raised = false}})
local dead, danger = {}, {}
W.dead, W.danger = dead, danger
local function citizen(u) return u.id < 100 end
env.dfhack = {isMapLoaded = function() return true end, getDFPath = function() return 'C:/DF' end,
    df2utf = function(s) return s end,
    persistent = {getSiteData = function(k, d) if W.site[k] == nil then return d end return W.site[k] end},
    maps = {isValidTilePos = function() return true end,
            getTileFlags = function(x) return {outside = x >= 50} end,
            getWalkableGroup = function(p) return p.x >= 50 and 2 or 1 end,
            canWalkBetween = function() return not W.no_path end},
    units = {isDead = function(u) return dead[u.id] == true end, isActive = function(u) return true end,
             isDanger = function(u) return danger[u.id] == true or u.flags1.marauder == true end,
             isGreatDanger = function() return false end, isHidden = function() return false end,
             isCitizen = citizen, isAdult = function(u) return u.id ~= 1 end, isBloodsucker = function() return false end,
             isSane = function() return true end, isOwnCiv = function() return true end, isOwnGroup = citizen,
             getReadableName = function(u) return 'Uröst ' .. u.id end,
             getCitizens = function() local o = {} for _, u in ipairs(active) do if citizen(u) and not dead[u.id] then o[#o + 1] = u end end return o end,
             teleport = function(u, p) if W.no_teleport then return false end u.pos.x, u.pos.y, u.pos.z = p.x, p.y, p.z return true end},
    run_command_silent = function(...)
        table.insert(W.calls, table.concat({...}, ' '))
        if W.no_mood then return 'No dwarves are available\n', 0 end
        W.units[2].flags1.has_mood = true W.units[2].mood = 0
        return '', 0
    end}
env.dfhack_flags = {module = true}
local G = {GATES = {scanned = true, inside = {}, entrances = {{id = 1, kind = 'stair', equipment = {{id = 50, kind = 'bridge'}}},
                                                               {id = 2, kind = 'cavern', equipment = {}}}},
           key = function(x, y, z) return x end, fort_interior = function() return {group = 1} end,
           set_entrance = function(e, c) W.bld.gate_flags.raised = c table.insert(W.calls, 'shut ' .. e.id) end,
           gates_persist = function() end}
for x = 0, 49 do G.GATES.inside[x] = true end
W.G = G
local function spawn(o)
    table.insert(W.calls, 'spawn ' .. tostring(o.race))
    if W.no_spawn then return nil, 'no unit', {} end
    W.nextid = W.nextid + 1
    local u = unit(W.nextid, o.pos.x, {race = 2})
    if not W.not_active then table.insert(active, u) end
    return {u.id}, nil, {route = 'native'}
end
local MODS = {
    ['ai-util'] = {site_get = function(k, d) if W.site[k] == nil then return d end return W.site[k] end,
                   site_put = function(k, v) W.site[k] = v end, abs_tick = function() return 5 end},
    ['ai-status'] = {is_halted = function() if W.halted == 'error' then error('x') end return W.halted end},
    ['ai-gates'] = G,
    ['ai-threats'] = {were_cursed = function(u) for _, a in ipairs(u.syndromes.active) do if a.type == 77 then return true end end return false end},
    ['ai-military'] = {spawn_test_threat = function(n, race, dry)
        if dry then return {ok = true, dry_run = true} end
        local ids = {}
        for _ = 1, n do local i = spawn({race = race, pos = {x = 80}}) if i then ids[#ids + 1] = i[1] danger[i[1]] = true end end
        return {ok = true, units = ids}
    end},
    ['ai-spawn'] = {spawn_units = spawn, standable = function(x) return x >= 50 end,
                    spawn_tiles = function(p) local o = {} for i = 0, 5 do o[#o + 1] = {x = p.x + i, y = p.y, z = p.z} end return o end},
    ['ai-beast-invite'] = {beast_races = function() return {{id = 'FORGOTTEN_BEAST_7', flier = false}, {id = 'FORGOTTEN_BEAST_3', flier = true}} end,
                           spot = function() if W.no_way then return nil, 'no AI cavern way planned' end return {x = 30, y = 5, z = 2} end}}
env.reqscript = function(n) return MODS[n] or error('reqscript ' .. n) end
env.require = function(n)
    assert(n == 'syndrome-util', n)
    return {ResetPolicy = {DoNothing = 1}, isValidTarget = function(u) return not W.immune end,
            infectWithSyndrome = function(u, s) if not W.no_infect then table.insert(u.syndromes.active, {type = s.id}) end end}
end
assert(load(src, 'ai-feat-scenario', 't', env))()
return env, W
"""


def lua_world(mark="r1"):
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    lua = LuaRuntime(unpack_returned_tuples=True)
    H = lua.table()
    install(lua, H)
    env, w = lua.execute(LUA_WORLD, (ROOT / "lua/ai-feat-scenario.lua").read_text(encoding="utf-8"), H)
    if mark:
        w.site["ai-overseer/run"] = lua.table_from({"id": mark})

    def to(v):
        return lua.table_from({k: to(x) for k, x in v.items()}) if isinstance(v, dict) else \
            lua.table_from([to(x) for x in v]) if isinstance(v, list) else v

    def back(v):
        if type(v).__name__ != "_LuaTable":
            return v
        keys = list(v.keys())
        return [back(v[k]) for k in sorted(keys)] if keys and all(isinstance(k, int) for k in keys) else \
            {k: back(v[k]) for k in keys}

    def ask(op, run="r1", **q):
        return back(env.handle(to({"op": op, "run": run, **q})))
    return ask, w, env, back


STAGE = {"goblins": {"count": 2}, "beast_cavern": {}, "beast_surface": {}, "were_attach": {"count": 2},
         "were_visitor": {}, "strand": {"count": 2}, "mood": {"kind": "fey", "skill": "bowyer"}}


@test("Lua: every op refuses an unmarked fort and another run's mark, and does nothing; so does a halted AI")
def _():
    need_lua()
    for mark in (None, "other"):
        ask, w, env, back = lua_world(mark)
        for op in [*STAGE, "guard", "watch", "fate"]:
            r = ask(op, args=STAGE.get(op, {}))
            assert r["ok"] is False and r["unmarked"] is True, (op, r)
        assert len(w.calls) == 0 and w.df["global"].d_init.feature.autosave == 1
        assert ask("check")["refused"]
    for h in (True, "error"):
        ask, w, env, back = lua_world()
        w.halted = h
        for op, a in STAGE.items():
            assert "halted" in ask(op, args=a)["error"], op
        assert len(w.calls) == 0 and ask("watch")["halted"] is True


@test("Lua: each staging makes its danger, reads it back, records it; dry changes nothing")
def _():
    need_lua()
    for op, a in STAGE.items():
        ask, w, env, back = lua_world()
        r = ask(op, args=a, dry=True)
        assert r["ok"] is True and r["dry_run"] is True and len(w.calls) == 0, (op, r)
        assert w.site["ai-overseer/scenario"] is None
        r = ask(op, args=a)
        assert r["ok"] is True and r["units"] and r["recorded"] is True, (op, r)
        assert back(w.site["ai-overseer/scenario"])["op"] == op
    # what each made
    ask, w, env, back = lua_world()
    ask("beast_surface")
    assert w.units[901].flags1.marauder is True and list(w.calls.values()) == ["spawn CYCLOPS"]
    ask, w, env, back = lua_world()
    assert ask("beast_cavern", args={"flier": True})["race"] == "FORGOTTEN_BEAST_3"
    ask, w, env, back = lua_world()
    r = ask("were_attach", args={"count": 2})
    assert r["units"] == [2, 3], r                      # 1 is a child
    f = ask("watch", units=r["units"])
    assert f["cursed"] == [2, 3] and not f["changed"], f
    ask, w, env, back = lua_world()
    ask("mood", args=STAGE["mood"])
    assert list(w.calls.values()) == ["strangemood --force --type fey --skill bowyer"]


@test("Lua: strand puts civilians outside and shuts the gates; no gate, or one shut already: refused, nobody moved")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    r = ask("strand", args={"count": 2})
    assert r["entrances"] == [1] and r["units"] == [2, 3], r
    f = ask("watch", units=r["units"])
    assert f["outside"] == [2, 3] and f["entrances"] == [{"id": 1, "kind": "stair", "shut": True}], f
    assert [x["reach"] for x in f["staged"]] == [False, False]
    ask, w, env, back = lua_world()
    w.bld.gate_flags.raised = True
    assert "shut already" in ask("strand", args={"count": 2})["error"] and w.units[2].pos.x == 12
    ask, w, env, back = lua_world()
    w.G.GATES.entrances[1].equipment = None
    assert "no gate" in ask("strand", args={"count": 2})["error"] and w.units[2].pos.x == 12


@test("Lua: what isn't there when read back is never ok")
def _():
    need_lua()
    for op, flag in (("goblins", "not_active"), ("beast_surface", "no_spawn"), ("beast_cavern", "not_active"),
                     ("were_attach", "no_infect"), ("were_visitor", "no_infect"), ("mood", "no_mood"),
                     ("strand", "no_teleport"), ("were_attach", "immune"), ("beast_cavern", "no_way"),
                     ("beast_surface", "no_path")):
        ask, w, env, back = lua_world()
        w[flag] = True
        r = ask(op, args=STAGE[op])
        assert r["ok"] is False and r["error"], (op, flag, r)
        assert w.site["ai-overseer/scenario"] is None, op


@test("Lua: the facts: dead with cause and killer, a gate that can't be read, a danger nobody staged, the autosave off")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    f = ask("watch", units=[999])
    assert f["citizens"] == [1, 2, 3, 4, 5] and f["soldiers"] == [5] and f["staged"] == [{"id": 999, "found": False}], f
    assert f["phase"] == 22 and f["alarm"] is False and f["entrances"][0]["shut"] is False
    w.dead[2] = True
    w.units[2].counters.death_id = 6
    w.incident = env.df["global"].world.units.active and env.xyz2pos(0, 0, 0)
    w.incident[6] = env.xyz2pos(0, 0, 0)
    w.incident[6].death_cause, w.incident[6].criminal = 8, 3
    r = ask("fate", ids=[2, 555])["rows"]
    assert r[0]["dead"] is True and r[0]["cause"] == "STRUCK_DOWN" and r[0]["killer_id"] == 3, r
    assert r[1] == {"id": 555, "found": False}
    assert all(ord(c) < 128 for c in r[0]["name"]), r
    w.danger[3] = True                                   # (a citizen never counts)
    u = w.unit(700, 90)
    w.danger[700] = True
    w.active[6] = u
    f = ask("watch")
    assert [d["id"] for d in f["dangers"]] == [700], f
    w.bld = None
    assert ask("watch")["entrances"] == [{"id": 1, "kind": "stair", "unread": True}]
    assert ask("guard")["ok"] is True and w.df["global"].d_init.feature.autosave == 0


@test("Lua: the staging is no action of the bridge's; the report's section is {} off a marked copy")
def _():
    need_lua()
    ask, w, env, back = lua_world(None)
    assert len(env.FEATURE.actions) == 0 and back(env.FEATURE.sections.scenario()) == {}
    ask, w, env, back = lua_world()
    assert back(env.FEATURE.sections.scenario())["run_id"] == "r1"
    cat = (ROOT / "lua/ai-bridge-catalog.lua").read_text(encoding="utf-8")
    assert "ai-feat-scenario'" not in cat or "were_attach" not in cat


if __name__ == "__main__":
    finish()
