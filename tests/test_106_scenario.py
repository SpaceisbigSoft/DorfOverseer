"""(f106) The scenario bench: brain/scenario_bench.py, scenario_defs.py,
scenario_fake.py, features/f_scenario.py and lua/ai-feat-scenario.lua.

No game: the judge on made-up facts and on F's were outbreak of 5 Dec, a whole
run on a slot of temporary folders with a fake game and keeper, and the Lua
over strict fakes.

    python tests/test_106_scenario.py
"""

from __future__ import annotations

import atexit
import contextlib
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


@contextlib.contextmanager
def days_to_end(n):
    """The goblins' rule with a last day for them to be gone (until 0.106.1 its own)."""
    rule = SD.SCENARIOS["goblins"]["rule"]
    rule["resolve_days"] = n
    try:
        yield
    finally:
        rule.pop("resolve_days")


@test("the chain of a goblin raid: each step with its day; the deadline of the resolve rule holds")
def _():
    c = play("goblins")["chain"]
    assert c["placed"] == 0 and c["alarm"] <= 0.75 and c["gates_shut"] <= 0.75, c
    assert 2 <= c["resolved"] <= 2.3 and 2.5 <= c["reopened"] <= 2.8, c
    with days_to_end(5):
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
    assert run([True, False], [(1,), (1,)])[0] == "fail"
    assert run([True, False], [(), (1,)]) is None            # (0.117: first seen there at this very look: looked at again)
    assert run([True, True])[0] == "fail"
    assert run([True, None])[0] == "void"
    assert run([True, False], last={"beyond": None})[0] == "void"


@test("a staged beast that can no longer be found is not 'gone': void")
def _():
    tr, b = track("beast_surface", alarm=True)
    for i in range(3):
        tr.update({**b, "tick": 1000 + 1200 * (i + 1), "staged": [{"id": 900, "found": False}]})
    assert SD.judge(tr, GOOD) is None
    got = SD.judge(tr, GOOD, final=True)
    assert got[0] == "void", got


def goblin(**kw):
    return {"id": 900, "found": True, "dead": False, "active": True, "held": False, "reach": False, **kw}


@test("(0.106.2) goblins shut out at the end, nobody out with them: a pass; one still able to walk in, or a dwarf out: a fail")
def _():
    for reach, out, want in ((False, [], "pass"), (True, [], "fail"), (False, [1], "fail")):
        tr, b = track("goblins", alarm=True)
        tr.update({**b, "tick": 1300, "staged": [goblin(reach=True)]})
        for day in range(1, 11):                           # (facts every day: a gap of days is no evidence)
            tr.update({**b, "tick": 1000 + day * DAY, "outside": out, "staged": [goblin(reach=reach)]})
        assert SD.judge(tr, GOOD, final=True)[0] == want, (reach, out, SD.judge(tr, GOOD, final=True))


@test("a goblin chained and loose again is not over; one lost beside one shut out is no pass")
def _():
    tr, b = track("goblins", alarm=True)
    tr.update({**b, "tick": 2000, "staged": [goblin(held=True)]})
    assert "resolved" in tr.steps
    tr.update({**b, "tick": 2300, "staged": [goblin()]})
    assert "resolved" not in tr.steps and not tr.over
    tr.update({**b, "tick": 1000 + 6 * DAY, "staged": [goblin()]})
    with days_to_end(5):
        assert SD.judge(tr, GOOD)[0] == "fail"
    tr, b = track("beast_surface", staged=(900, 901), alarm=True)
    tr.update({**b, "tick": 2000, "staged": [goblin(), {"id": 901, "found": False}]})
    assert SD.judge(tr, GOOD, final=True)[0] == "void"


@test("a gate shut and then unread is not 'reopened'; nor is one never read")
def _():
    gone = [goblin(dead=True)]
    tr, b = track("goblins", alarm=True)
    tr.update({**b, "tick": 1500, "entrances": [{"id": 1, "shut": True}], "staged": [goblin()]})
    for i in range(1, 4):
        tr.update({**b, "tick": 1500 + i * DAY, "entrances": [{"id": 1, "unread": True}], "staged": gone})
    assert "reopened" not in tr.steps and SD.judge(tr, GOOD) is None and SD.judge(tr, GOOD, final=True)[0] == "void"
    tr, b = track("goblins", alarm=True, entrances=None)
    tr.update({**b, "tick": 2000, "staged": gone, "entrances": [{"id": 1, "shut": False}]})
    assert SD.judge(tr, GOOD, final=True)[0] == "void"


@test("late is late, even when first seen after the deadline: the alarm, the danger's end, the last one in")
def _():
    tr, b = track("goblins")
    tr.update({**b, "tick": 1000 + 2 * DAY, "alarm": True, "staged": [goblin(dead=True)]})
    assert "no alarm" in SD.judge(tr, GOOD)[1][0]
    tr, b = track("goblins", alarm=True)
    tr.update({**b, "tick": 1000 + DAY, "staged": [goblin()]})
    tr.update({**b, "tick": 1000 + 6 * DAY, "staged": [goblin(dead=True)]})
    tr.update({**b, "tick": 1000 + 7 * DAY + 1, "staged": [goblin(dead=True)]})
    with days_to_end(5):
        assert SD.judge(tr, GOOD)[0] == "fail"
    tr, b = track("stranded", staged=(1,))
    tr.staged_reply["entrances"] = [1]
    shut = {"entrances": [{"id": 1, "shut": True}]}
    tr.update({**b, "tick": 1300, **shut, "staged": [{"id": 1, "citizen": True, "found": True, "outside": True}]})
    tr.update({**b, "tick": 1300 + 3 * DAY + 5, "staged": [{"id": 1, "citizen": True, "found": True, "outside": False}]})
    assert SD.judge(tr, GOOD)[0] == "fail"


@test("(0.106.4) real, 23 Dec: stranded: one out by choice with the way open is no fail; no way, or a gate shut again, is")
def _():
    def run(reach, shut_at_end=False):
        tr, b = track("stranded", staged=(1, 2))
        tr.staged_reply["entrances"] = [1]
        row = lambda i, **k: {"id": i, "citizen": True, "found": True, "outside": True, "reach": False, **k}  # noqa: E731
        tr.update({**b, "tick": 1070, "entrances": [{"id": 1, "shut": True}], "staged": [row(1), row(2)]})
        for d in range(1, 5):
            tr.update({**b, "tick": 1070 + d * DAY, "entrances": [{"id": 1, "shut": shut_at_end and d > 2}],
                       "staged": [row(1, outside=False), row(2, reach=reach)]})
        return SD.judge(tr, GOOD, final=True)
    assert run(True)[0] == "pass" and "by choice" in run(True)[1][0], run(True)
    assert run(False)[0] == "fail" and run(None)[0] == "fail" and run(True, True)[0] == "fail"


@test("(0.106.4) real, 23 Dec: the alarm is dated by the game's own note, not by the bench's look 300 ticks on")
def _():
    for at, want in ((1070, None), (1000 + DAY, "fail"), (900, "fail")):      # (900: before the staging: not this alarm's)
        tr, b = track("ambush")
        tr.update({**b, "tick": 1024, "staged": [goblin(reach=True)]})
        tr.update({**b, "tick": 1000 + DAY + 1, "alarm": True, "alarm_at": {"year": b["year"], "tick": at},
                   "staged": [goblin(reach=True)]})
        got = SD.judge(tr, GOOD)
        assert (got and got[0]) == want, (at, got)


@test("were_inside needs both its moons: twelve days are void; a fate answer that leaves a name out is no pass")
def _():
    assert SF.play("were_inside", days=12, log=quiet)["outcome"] == "void"
    slot = SF.FakeSlot("goblins", script={"die": [(1, 36)]})
    ask = slot.ask
    slot.ask = lambda op, **q: {"ok": True, "rows": []} if op == "fate" else ask(op, **q)
    r = SB.Play(slot, "goblins", clock=slot.clock, sleep=slot.sleep, log=quiet).run()
    assert r["outcome"] == "void" and r["fate_unknown"] == [36], r["reasons"]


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

    kill = terminate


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
        self.running, self.cmds, self.mark, self.loaded = [], [], None, None
        self.site, self.port_pid, self.at_stage = marked, 4242, None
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
            f = self.game / "save" / str(self.loaded) / "ai-scenario.json"
            d = json.loads(f.read_text()) if f.exists() else {}
            self.mark = d.get("run_id") if self.site and d.get("copy") == self.loaded else None
            return {"ok": True, "loaded": self.loaded is not None, "save_dir": self.loaded, "mark": self.mark,
                    "site_mark": self.site, "df_path": str(self.game),
                    "version": self.version, "refused": None if self.mark == q["run"] else "no"}
        assert q["run"] == self.mark, "asked without the mark"
        if q["op"] == "guard":
            return {"ok": True}
        if q["op"] == "goblins":
            self.staged_in = self.loaded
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
                assert a["type"] == "mark_run" and w.site is None
                w.site = a["run_id"]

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
                    (SB.time, "sleep", SB.time.sleep), (SB.Slot, "listener", SB.Slot.listener), (dfhack.configured_port, "__defaults__",
                                                         dfhack.configured_port.__defaults__)]
        self.env = os.environ.get("DFAI_LOG_DIR")
        dfhack.CONFIG_PATH = self.slot / "config.json"
        dfhack.configured_port.__defaults__ = (dfhack.CONFIG_PATH,)
        dfhack.port_listening = lambda p: False
        SB.Slot.listener = lambda _s: self.port_pid
        bridge.Bridge, revive.Reviver = B, R
        revive._exe_pids = lambda exe, run: list(self.running)
        SB.subprocess.Popen, SB.time.sleep = self.popen, lambda s: None
        return self

    def __exit__(self, *a):
        for obj, k, v in self.old:
            setattr(obj, k, v)
        os.environ.pop("DFAI_LOG_DIR", None)
        if self.env is not None:
            os.environ["DFAI_LOG_DIR"] = self.env
        shutil.rmtree(self.dir, True)

    def run(self, name="goblins", save="region4"):
        slot = SB.Slot(self.slot, self.game, save, name)
        term = FakeProc.kill

        def stop(p):
            term(p)
            if p.pid == 4242:
                self.running = []
                if self.autosave_over:
                    (self.game / "save" / "autosave 1" / "world.sav").write_bytes(b"the run's own")
        FakeProc.kill = stop
        t = [0.0]

        def sleep(s):
            t[0] += s
        try:
            return SB.Play(slot, name, clock=lambda: t[0], sleep=sleep, log=quiet).run(), slot
        finally:
            FakeProc.kill = term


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
        assert json.loads((copy / "ai-scenario.json").read_text())["scenario_copy_of"] == str(src)
        assert not (src / "ai-scenario.json").exists()
        assert w.loaded == w.staged_in == copy.name and w.mark == r["run_id"] == r["mark"]
        assert r["game_closed"] is True and w.running == []
        assert sorted(p.name for p in (w.slot / "logs").iterdir()) == ["keeper.lock", "scenario-runs"]
        assert not (slot.rundir / "keep").exists()
        assert (slot.rundir / "keeper-stop").exists() or slot.keeper.poll() == 0
        lock = folder_lock(w.slot / "logs")            # let go
        assert lock is not None
        lock.close()


@test("DF writing over a player's autosave: void, told, the copy taken first kept; the bench writes no real save")
def _():
    with World(autosave_over=True) as w:
        own = (w.game / "save" / "autosave 1" / "world.sav").read_bytes()
        names = {p.name for p in (w.game / "save").iterdir()}
        r, slot = w.run()
        assert r["outcome"] == "void" and r["autosaves_changed"] == ["autosave 1"], r
        assert (w.game / "save" / "autosave 1" / "world.sav").read_bytes() == b"the run's own"
        assert (slot.rundir / "keep" / "autosave 1" / "world.sav").read_bytes() == own
        assert {p.name for p in (w.game / "save").iterdir()} - names == {Path(r["copy"]).name}


@test("the source is itself a marked copy: the new copy gets a run id of its own, bound to its own folder")
def _():
    with World(marked="old-run") as w:
        src = w.game / "save" / "region4"
        (src / "ai-scenario.json").write_text(json.dumps({"copy": "region4", "run_id": "old-run"}))
        r, _slot = w.run()
        assert r["outcome"] == "pass", r["reasons"]
        assert w.mark == r["run_id"] != "old-run"
        assert json.loads((src / "ai-scenario.json").read_text())["run_id"] == "old-run"


@test("our game gone and another of the same .exe in its place: void, nothing loaded or closed; one whose port is another's too")
def _():
    with World() as w:
        real = w.popen

        def relaunched(cmd, **kw):
            p = real(cmd, **kw)
            if cmd == [w.exe]:
                p.code, w.running = 0, [5150]
            return p
        SB.subprocess.Popen = relaunched
        r, _slot = w.run()
        assert r["outcome"] == "void" and "has ended" in r["reasons"][0] and w.loaded is None, r
        assert w.running == [5150] and r["left_running"] == [5150]
    with World() as w:
        w.port_pid = 5150
        r, _slot = w.run()
        assert r["outcome"] == "void" and "not the one this run started" in r["reasons"][0] and w.loaded is None, r


@test("saves kept outside the game's own folder (shared with other games): refused")
def _():
    with World() as w:
        shared = w.dir / "shared"
        shutil.copytree(w.game / "save", shared)
        cfg = json.loads((w.slot / "config.json").read_text())
        (w.slot / "config.json").write_text(json.dumps({**cfg, "df_save_dir": str(shared)}))
        before = SB.stamps(shared)
        r, _slot = w.run()
        assert r["outcome"] == "void" and "other games may share" in r["reasons"][0], r
        assert w.cmds == [] and SB.stamps(shared) == before


@test("a game that would not close, or a cleanup that broke: never a pass")
def _():
    slot = SF.FakeSlot("goblins")

    def close():
        raise RuntimeError("still there")
    slot.close = close
    r = SB.Play(slot, "goblins", clock=slot.clock, sleep=slot.sleep, log=quiet).run()
    assert r["outcome"] == "void" and "still there" in r["reasons"][0], r["reasons"]


@test("--out never in a save, a folder of saves or the game: refused before anything runs")
def _():
    with World() as w:
        sav = w.game / "save" / "region4" / "world.sav"
        own = sav.read_bytes()
        (w.dir / "elsewhere" / "fort").mkdir(parents=True)
        (w.dir / "elsewhere" / "fort" / "world.sav").write_bytes(b"x")
        for out in (sav, sav.with_name("r.json"), w.game / "save" / "r.json", w.game / "r.json",
                    w.dir / "elsewhere" / "r.json", w.dir / "elsewhere" / "fort" / "r.json", w.dir / "r.txt"):
            assert SB.main(["run", "--scenario", "smoke", "--slot-dir", str(w.slot), "--game-dir", str(w.game),
                            "--save", "region4", "--out", str(out)]) == 3, out
            assert SB.main(["dry-run", "--scenario", "smoke", "--out", str(out)]) == 3 or out == w.game / "r.json", out
        assert sav.read_bytes() == own and w.cmds == [] and SB.bad_out(w.dir / "ok" / "r.json", w.game, "region4") is None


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
        slot.exe, slot.proc = w.exe, FakeProc(4242)
        slot.proc.code = 0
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


@test("defence_test: no mark, no enemies; the mark goes with the call that makes them (it only asked for YES)")
def _():
    import builtins
    import defence_test as DT
    asked, mark = [], [None]

    def run_json(cmd, text):
        q = json.loads(text)
        asked.append((cmd, q))
        return {"ok": True, "mark": mark[0]} if q["op"] == "check" else {"ok": False, "error": "another fort"}

    class B:
        df = SimpleNamespace(run_json=run_json)

        def state(self, **kw):
            return {}

        def _call(self, *a):
            raise AssertionError(a)
    old = DT.Bridge, builtins.input
    DT.Bridge, builtins.input = B, lambda *_: "YES"
    try:
        assert DT.main(["3"]) == 1 and [q["op"] for _c, q in asked] == ["check"], asked
        mark[0] = "r1"
        assert DT.main(["3"]) == 1
        assert asked[-1] == ("ai-feat-scenario", {"op": "goblins", "run": "r1", "args": {"count": 3, "race": "GOBLIN"}})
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
    a = SimpleNamespace(scenarios=None, slots=str(tmp / "slots.json"), out_dir=str(tmp / "out"), scenario="goblins", days=0, args=None,
                        stagger=0)
    assert SB.cmd_batch(a, popen=popen, sleep=quiet) == 1
    b = json.loads(next((tmp / "out").glob("*/batch.json")).read_text())
    assert b["counts"] == {"pass": 1, "fail": 1, "void": 1} and len(b["runs"]) == 3, b
    (tmp / "slots.json").write_text(json.dumps(slots + slots[:1]))
    assert SB.cmd_batch(a, popen=popen, sleep=quiet) == 3
    shutil.rmtree(tmp)


STUB = r"""
import json, sys, time
a = sys.argv
name, out = a[a.index("--scenario") + 1], a[a.index("--out") + 1]
print("stub", name, flush=True)
r = {"scenario": name, "outcome": {"goblins": "fail", "mood": "void"}.get(name, "pass"), "reasons": ["because of " + name],
     "deaths": [], "played_days": 2.5, "argv": a}
try:
    time.sleep(30 if name == "calm" else 0)
except KeyboardInterrupt:
    time.sleep(1.5)                          # the overseer stopped, the game closed
    r.update(outcome="void", reasons=["stopped by hand"], closed=True)
if name != "stranded":
    open(out, "w", encoding="utf-8").write(json.dumps(r))
"""


@contextlib.contextmanager
def stub_slot():
    """A slot in a folder with spaces, whose own bench is a small script."""
    tmp = Path(tempfile.mkdtemp(prefix="dfai scn b\u00e4tch "))
    (tmp / "DF AI" / "brain").mkdir(parents=True)
    (tmp / "DF AI" / "brain" / SB.THIS.name).write_text(STUB, encoding="utf-8")
    cmd = [sys.executable, str(SB.THIS), "batch", "--slot-dir", str(tmp / "DF AI"), "--game-dir", str(tmp / "DF game"),
           "--save", "region 4", "--out-dir", str(tmp / "the results"), "--scenarios"]
    try:
        yield tmp, cmd
    finally:
        shutil.rmtree(tmp, True)


def batch_json(tmp):
    return json.loads(next((tmp / "the results").glob("*/batch.json")).read_text(encoding="utf-8"))


@test("(0.106.2) batch, for real: scenarios one after another, spaces in every path, a fail, a void and no result stop nothing; a table")
def _():
    import subprocess
    with stub_slot() as (tmp, cmd):
        r = subprocess.run([*cmd, "smoke,goblins", "stranded", "mood", "smoke", "--days", "3"], capture_output=True, timeout=300,
                           env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        text = r.stdout.decode("utf-8")                      # (into a pipe: UTF-8 whatever the code page)
        assert r.returncode == 1, (r.returncode, text, r.stderr)
        b = batch_json(tmp)
        assert [(x["scenario"], x["outcome"]) for x in b["runs"]] == [
            ("smoke", "pass"), ("goblins", "fail"), ("stranded", "void"), ("mood", "void"), ("smoke", "pass")], b
        assert b["counts"] == {"pass": 2, "fail": 1, "void": 2}
        end = text[text.index("scenario "):]
        assert "b\u00e4tch" in text and "goblins   FAIL" in end and "because of goblins" in end and "no result was written" in end, end
        assert "2 pass, 1 fail, 2 void" in end, end
        argv = json.loads(Path(b["runs"][1]["result"]).read_text(encoding="utf-8"))["argv"]
        assert argv[argv.index("--save") + 1] == "region 4" and argv[argv.index("--days") + 1] == "3.0", argv


@test("(0.106.2) batch: Ctrl+C lets the run at work close its game, starts no other, and still gives the table")
def _():
    import signal
    import subprocess
    import time
    if os.name == "nt":
        from harness import skip
        skip("a console Ctrl+C can't be sent to these alone")
    with stub_slot() as (tmp, cmd):
        p = subprocess.Popen([*cmd, "smoke", "calm", "mood"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        for ln in p.stdout:
            if b"stub calm" in ln:
                break
        time.sleep(0.3)
        os.killpg(p.pid, signal.SIGINT)
        time.sleep(0.5)
        p.send_signal(signal.SIGINT)                         # (pressed again)
        text = p.communicate(timeout=30)[0].decode("utf-8")
        assert p.returncode == 2 and "Traceback" not in text, text
        rows = batch_json(tmp)["runs"]
        assert [x["outcome"] for x in rows] == ["pass", "void", "not run"], rows
        assert json.loads(Path(rows[1]["result"]).read_text())["closed"] is True
        assert "1 not run" in text and "NOT RUN" in text, text


@test("(0.106.2) batch: wrong use; --args as PowerShell hands it on")
def _():
    base = ["batch", "--out-dir", "x"]
    slot = ["--slot-dir", "a", "--game-dir", "b", "--save", "c"]
    for bad in ([], ["--scenarios", "nope", *slot], ["--scenarios", "mood"], ["--scenario", "mood"],
                ["--scenarios", "mood", "--slots", "s.json", *slot], ["--scenarios", "mood", "smoke", "--args", "count=3", *slot],
                ["--scenario", "mood", "--slots", "no such.json"]):
        assert SB.main(base + bad) == 3, bad
    for text in ('{"count":3,"kind":"fell"}', "{count:3,kind:fell}", "count=3,kind=fell", " count=3 , kind=fell "):
        assert SB.parse_args(text) == {"count": 3, "kind": "fell"}, text
    assert SB.parse_args("flier=true") == {"flier": True} and SB.parse_args("{}") == {}
    for text in ("[1]", "count", "count=3;x"):
        try:
            SB.parse_args(text)
        except ValueError:
            continue
        raise AssertionError(text)


@test("(0.106.2) a copy that broke off (Ctrl+C) is taken away again; the source stays")
def _():
    with World() as w:
        old = SB.md5
        def md5(p):
            if "AI Run" in str(p):
                raise KeyboardInterrupt
            return old(p)
        SB.md5 = md5
        try:
            r, _slot = w.run()
        finally:
            SB.md5 = old
        assert r["outcome"] == "void" and r["reasons"] == ["stopped by hand"] and not w.cmds, r
        assert sorted(p.name for p in (w.game / "save").iterdir()) == ["autosave 1", "region4"]


@test("(0.109.1) whose game answers: 'can't tell' is looked at again; a game that isn't this run's stops it at once")
def _():
    from types import SimpleNamespace as NS
    old = SB.time.sleep

    def ours(pids, port=7):
        looks, naps = iter(pids), []
        SB.time.sleep = naps.append
        me = NS(proc=NS(pid=7, poll=lambda: None), pids=lambda: next(looks), listener=lambda: port)
        try:
            SB.Slot.ours(me)
            return "ours", len(naps)
        except SB.Void:
            return "void", len(naps)
        finally:
            SB.time.sleep = old
    assert ours([[7]]) == ("ours", 0)
    assert ours([None, None, [7]]) == ("ours", 2)          # (24 Dec: another slot's game was starting)
    assert ours([[8]]) == ("void", 0) and ours([[7, 8]]) == ("void", 0) and ours([[7]], 8) == ("void", 0)
    assert ours([None] * 9, None) == ("void", 5)            # never known, nor whose the port is: not played on
    assert ours([None] * 9) == ("ours", 5)                  # (0.118) never known, but the game this run started lives and has the port


@test("(0.106.2) clean: lists with sizes, deletes only on --delete, and only the bench's own marked copies")
def _():
    import scenario_clean as SC
    import scenario_mark as SM
    with World() as w:
        r, _slot = w.run()
        w.running = []
        save = w.game / "save"
        mine = Path(r["copy"])
        assert json.loads((mine / "ai-scenario.json").read_text())["slot"] == str(w.slot.resolve())
        (mine / "deep").mkdir()
        (mine / "deep" / "ro.dat").write_bytes(b"x")
        (mine / "deep" / "ro.dat").chmod(0o400)
        outside = w.dir / "precious"
        outside.mkdir()
        (outside / "world.sav").write_bytes(b"fort")
        with contextlib.suppress(OSError):               # (Windows lets not everybody make links)
            (mine / "link").symlink_to(outside, target_is_directory=True)
        keep = {"AI Run unmarked": None, "AI Run by hand": {"copy": mine.name, "run_id": "scn-1", "scenario": "mood"},
                "AI Run A": {"copy": "AI Run A", "run_id": "202612230101-ab"}, "region5": {"copy": "region5", "run_id": "scn-1", "scenario": "x"},
                "AI Run torn": "{", "ai run lower": {"copy": "ai run lower", "run_id": "scn-1", "scenario": "x"}}
        for name, d in keep.items():
            (save / name).mkdir()
            (save / name / "world.sav").write_bytes(b"s")
            if d is not None:
                (save / name / "ai-scenario.json").write_text(d if isinstance(d, str) else json.dumps(d))
        far = w.dir / "AI Run far"
        far.mkdir()
        SM.write_copy_file(far, "scn-1", scenario="x")
        with contextlib.suppress(OSError):
            (save / "AI Run far").symlink_to(far, target_is_directory=True)
        there = lambda: sorted(p.name for p in save.iterdir())  # noqa: E731
        all_of = there()

        def clean(really=False):
            out = []
            return SC.main(w.game, really, out.append), "\n".join(out)
        code, text = clean()
        assert code == 0 and there() == all_of and f"0 MB  {mine.name}" in text and "1 copy, " in text, text
        assert "Nothing was deleted" in text and "left alone: AI Run unmarked" in text and "region5" not in text, text
        assert SB.main(["clean", "--game-dir", str(w.game)]) == 0 and there() == all_of
        # the game runs, or it can't be told
        w.running = [9]
        code, text = clean(True)
        assert code == 1 and "is running (process 9)" in text and there() == all_of, text
        old, revive._exe_pids = revive._exe_pids, lambda exe, run: None
        code, text = clean(True)
        revive._exe_pids = old
        assert code == 1 and "can't be told" in text and there() == all_of, text
        w.running = []
        # a run or keeper at work in its slot
        lock = folder_lock(w.slot / "logs")
        code, text = clean(True)
        lock.close()
        assert code == 1 and "at work in its slot" in text and there() == all_of, text
        # a mark without its slot (older): not while it is new
        d = json.loads((mine / "ai-scenario.json").read_text())
        SM.write_copy_file(mine, d["run_id"], scenario="goblins")
        assert clean(True)[0] == 1 and there() == all_of
        os.utime(mine / "ai-scenario.json", (1, 1))
        assert SB.main(["clean", "--game-dir", str(w.game), "--delete"]) == 0
        assert there() == [n for n in all_of if n != mine.name]
        assert (outside / "world.sav").read_bytes() == b"fort" and (far / "ai-scenario.json").exists()
        assert (save / "region4" / "world.sav").exists()
        assert SC.main(w.dir / "nowhere") == 3


@test("(0.106.2) clean: a deletion that broke off keeps the mark, so it can be done again")
def _():
    import scenario_clean as SC
    with World() as w:
        r, _slot = w.run()
        w.running = []
        mine = Path(r["copy"])
        (mine / "zz").mkdir()
        old = SC._rmtree

        def broke(p):
            raise OSError("in use")
        SC._rmtree = broke
        try:
            out = []
            assert SC.main(w.game, True, out.append) == 1 and "in use" in out[0], out
        finally:
            SC._rmtree = old
        assert (mine / "ai-scenario.json").exists()
        assert SC.main(w.game, True, quiet) == 0 and not mine.exists()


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
        flags1 = {}, military = {squad_id = o.squad or -1, squad_position = -1}, counters = {death_id = -1, unconscious = 0},
        enemy = {normal_race = o.race or 1}, syndromes = {active = {}}, job = {current_job = nil}})
    W.units[id] = u
    return u
end
W.unit = unit
W.set_job = function(i, holder, special) 
    local j = S('job', {id = i, job_type = 9})
    W.jobs[j] = {who = i, holder = holder, special = special}
    W.units[i].job.current_job = j
end
W.jobs = {}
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
W.dead, W.danger, W.hidden, W.great = dead, danger, {}, {}
local function citizen(u) return u.id < 100 end
W.now, W.timers = 5, {}
env.dfhack = {isMapLoaded = function() return true end, timeout = function(n, _, f) table.insert(W.timers, {at = W.now + n, f = f}) end, getDFPath = function() return 'C:/DF' end,
    df2utf = function(s) return s end,
    persistent = {getSiteData = function(k, d) if W.site[k] == nil then return d end return W.site[k] end},
    maps = {isValidTilePos = function() return true end,
            getTileSize = function() return 288, 288, 190 end,
            getTileFlags = function(x) return {outside = x >= 50} end,
            getWalkableGroup = function(p) return p.x >= 50 and 2 or 1 end,
            canWalkBetween = function() return not W.no_path end},
    units = {isDead = function(u) return dead[u.id] == true end, isActive = function(u) return true end,
             isDanger = function(u) return danger[u.id] == true or u.flags1.marauder == true end,
             isGreatDanger = function(u) return W.great[u.id] == true end, isHidden = function(u) return W.hidden[u.id] == true end,
             isCitizen = citizen, isAdult = function(u) return u.id ~= 1 end, isBloodsucker = function() return false end,
             isSane = function() return true end, isOwnCiv = function() return true end, isOwnGroup = citizen,
             getReadableName = function(u) return 'Uröst ' .. u.id end,
             getCitizens = function() local o = {} for _, u in ipairs(active) do if citizen(u) and not dead[u.id] then o[#o + 1] = u end end return o end,
             teleport = function(u, p) if W.no_teleport then return false end u.pos.x, u.pos.y, u.pos.z = p.x, p.y, p.z return true end},
    run_command_silent = function(...)
        table.insert(W.calls, table.concat({...}, ' '))
        if W.no_mood then return 'ARTIFACTS are not enabled!\n', 1 end
        local u = W.units[tonumber(table.concat({...}, ' '):match('%-%-id (%d+)'))]
        if W.unmoodable == u.id then return 'Selected unit is not eligible to enter a strange mood!\n', 1 end
        if u.job.current_job then return 'Chosen unit has active job, cannot start mood!\n', 1 end
        u.flags1.has_mood, u.flags1.had_mood, u.mood = true, true, 0
        return '', 0
    end,
    -- (as DFHack's Job.cpp: removeWorker is for a building's own job, never a special one)
    job = {removeWorker = function(p) local j = W.jobs[p] if j.holder and not j.special then W.units[j.who].job.current_job = nil return true end return false end,
           removeJob = function(p) if W.stuck_job then return false end W.units[W.jobs[p].who].job.current_job = nil return true end}}
env.dfhack.getSavePath = function() return W.save_path end
env.dfhack_flags = {module = true}
local G = {GATES = {scanned = true, inside = {}, entrances = {{id = 1, kind = 'stair', equipment = {{id = 50, kind = 'bridge'}}},
                                                               {id = 2, kind = 'cavern', equipment = {}}}},
           key = function(x, y, z) return x end, fort_interior = function() return {group = 1} end,
           set_entrance = function(e, c)
               assert(W.G.GATES.pull_now == true, 'a dwarf sent to the lever')
               if not (c and W.on_bridge) then W.bld.gate_flags.raising = c if not W.slow then W.bld.gate_flags.raised = c end end
               table.insert(W.calls, (c and 'shut ' or 'open ') .. e.id)
           end,
           piece_shut = function(g, b) return b.gate_flags.raised or b.gate_flags.raising end,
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
                   site_put = function(k, v) W.site[k] = v end, abs_tick = function() return W.now end},
    -- (ai-last-seen has its own tests: tests/test_1063_beast.py)
    ['ai-last-seen'] = {edge_distance = function(x, y) return math.min(x, y, 287 - x, 287 - y) end,
        follow = function(ids) W.followed = ids end, gone = function(id) return W.gone and W.gone[id] end, last = function() end},
    ['ai-status'] = {is_halted = function() if W.halted == 'error' then error('x') end return W.halted end},
    ['ai-gates'] = G,
    ['ai-threats'] = {were_cursed = function(u) for _, a in ipairs(u.syndromes.active) do if a.type == 77 then return true end end return false end},
    ['ai-siege'] = {edge_spot = function(to, middling) W.edge_to, W.middling = to, middling
        if W.no_edge then return nil end return {x = 0, y = 7, z = 3, distance = 100} end},
    ['ai-military'] = {spawn_test_threat = function(n, race, dry, equip, spot)
        W.equip, W.spot = equip, spot
        if dry then return {ok = true, dry_run = true} end
        local ids = {}
        for _ = 1, n do local i = spawn({race = race, pos = {x = 80}}) if i then ids[#ids + 1] = i[1] danger[i[1]] = true end end
        return {ok = true, units = ids, spawn_info = {route = 'native', equipped = not W.no_gear, armed = W.no_gear and 0 or n,
                                                      equip_error = W.no_gear and 'no item' or nil}}
    end},
    ['ai-spawn'] = {spawn_units = spawn, standable = function(x) return x >= 50 end,
                    spawn_tiles = function(p) local o = {} for i = 0, 5 do o[#o + 1] = {x = p.x + i, y = p.y, z = p.z} end return o end},
    ['ai-beast-invite'] = {beast_races = function() return {{id = 'FORGOTTEN_BEAST_7', flier = false}, {id = 'FORGOTTEN_BEAST_3', flier = true}} end,
                           spot = function() if W.no_way then return nil, 'no AI cavern way planned' end return {x = 30, y = 5, z = 2} end}}
W.kept, W.walled = {}, {}
MODS['ai-feat-weres'] = {kept_ids = function() if W.kept == 'error' then error('x') end return W.kept end, load_state = function() return {inside = W.walled} end}
MODS['ai-water'] = {layer_names = function() return {[7] = {name = 'Underworld'}, [3] = {name = 'Cavern1'}} end,
    feature_kind = function(gid, names) return ({[7] = 'underworld', [3] = 'cavern'})[gid] end}
env.dfhack.maps.getTileBlock = function() return {global_feature = W.gid or -1} end
W.layer = function(g) W.gid = g end
env.reqscript = function(n) return MODS[n] or error('reqscript ' .. n) end
do      -- (0.109) the real drop_job (read here: other test files take this text alone; run from the repo's root)
    local f = assert(io.open('lua/ai-util-helpers.lua', 'rb'))
    local helpers = f:read('a')
    f:close()
    local henv = setmetatable({PARTS = {}}, {__index = env})
    henv.df = {job_type = {[9] = 'StoreItemInStockpile'}}
    assert(load(helpers, 'ai-util-helpers', 't', henv))()
    MODS['ai-util'].drop_job = henv.drop_job
end
env.require = function(n)
    if n == 'json' then return {decode = W.decode} end
    assert(n == 'syndrome-util', n)
    return {ResetPolicy = {DoNothing = 1}, isValidTarget = function(u) return not W.immune end,
            infectWithSyndrome = function(u, s) if not W.no_infect then table.insert(u.syndromes.active, {type = s.id}) end end}
end
assert(load(src, 'ai-feat-scenario', 't', env))()
return env, W
"""


TMPS: list[str] = []
atexit.register(lambda: [shutil.rmtree(t, True) for t in TMPS])


def lua_world(mark="r1"):
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    lua = LuaRuntime(unpack_returned_tuples=True)
    H = lua.table()
    install(lua, H)
    env, w = lua.execute(LUA_WORLD, __import__("lua_modules_util").hub_src("ai-feat-scenario.lua"), H)
    w.decode = lambda t: lua.table_from(json.loads(t))
    tmp = tempfile.mkdtemp(prefix="dfai-scn-lua-")
    TMPS.append(tmp)
    w.save_path = tmp
    if mark:
        w.site["ai-overseer/run"] = lua.table_from({"id": "any"})
        (Path(tmp) / "ai-scenario.json").write_text(json.dumps({"copy": "AI Run X", "run_id": mark}))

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


STAGE = {"goblins": {"count": 2}, "ambush": {"count": 2}, "beast_cavern": {}, "beast_surface": {}, "were_attach": {"count": 2},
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


@test("Lua: the mark is bound to the folder: a real save, the file under another folder's name, no site mark: refused")
def _():
    need_lua()
    def refused(change):
        ask, w, env, back = lua_world()
        change(w, env)
        for op, a in STAGE.items():
            assert ask(op, args=a)["unmarked"] is True, op
        assert len(w.calls) == 0 and ask("check").get("mark") is None
    refused(lambda w, env: (Path(w.save_path) / "ai-scenario.json").unlink())
    refused(lambda w, env: env.df["global"].world.cur_savegame.__setitem__("save_dir", "region4"))
    refused(lambda w, env: w.site.__setitem__("ai-overseer/run", None))
    refused(lambda w, env: (Path(w.save_path) / "ai-scenario.json").write_text("{"))


@test("Lua: a walk group that can't be read is unknown, never 'shut out'; an unread tile leaves 'beyond' out")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    r = ask("beast_cavern")
    assert ask("watch", units=r["units"])["staged"][0]["reach"] is True
    env.dfhack.maps.getWalkableGroup = lambda p: 0
    f = ask("watch", units=r["units"])
    assert "reach" not in f["staged"][0] and f["beyond"] == {}, f
    env.dfhack.maps.getTileFlags = lambda *a: None
    assert "beyond" not in ask("watch")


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
    # what isn't read is never the Underworld
    ask, w, env, back = lua_world()
    w.great[4], w.hidden[4] = True, True
    env.dfhack.maps.getTileBlock = lambda *_a: None
    assert "already about" in ask("beast_cavern")["error"]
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
    assert list(w.calls.values()) == ["strangemood --force --id 2 --type fey --skill bowyer"]
    # (0.106.2) the Underworld's unseen demons are no danger about; an unseen beast elsewhere, or a seen one, is
    for op, gid, hidden, ok in (("beast_surface", 7, True, True), ("beast_surface", 3, True, True),
                                ("beast_surface", 7, False, False), ("beast_cavern", 7, True, True),
                                ("beast_cavern", 3, True, False)):
        ask, w, env, back = lua_world()
        w.great[4], w.hidden[4] = True, hidden
        w.layer(gid)
        r = ask(op)
        assert bool(r.get("units")) is ok, (op, gid, hidden, r)


@test("Lua: strand puts civilians outside and shuts the gates; no gate, or one shut already: refused, nobody moved")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    r = ask("strand", args={"count": 2})
    assert r["entrances"] == [1] and r["units"] == [2, 3], r
    assert w.G.GATES.pull_now is None
    w.bld.gate_flags.raised = True                       # (the bridge is up some ticks later)
    f = ask("watch", units=r["units"])
    assert f["outside"] == [2, 3] and f["entrances"] == [{"id": 1, "kind": "stair", "shut": True}], f
    assert [x["reach"] for x in f["staged"]] == [False, False]
    ask, w, env, back = lua_world()
    w.bld.gate_flags.raised = True
    assert "shut already" in ask("strand", args={"count": 2})["error"] and w.units[2].pos.x == 12
    ask, w, env, back = lua_world()
    w.G.GATES.entrances[1].equipment = None
    assert "no gate" in ask("strand", args={"count": 2})["error"] and w.units[2].pos.x == 12
    ask, w, env, back = lua_world()
    w.G.GATES.entrances[1].sealed = False
    assert "do not shut it off" in ask("strand", args={"count": 2})["error"] and len(w.calls) == 0


@test("(0.106.2) Lua: strand: a gate that will not shut: nobody moved, opened again, asked again later; those out already serve too")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    w.on_bridge = True
    r = ask("strand", args={"count": 2})
    assert r["rejected"] is True and "did not shut" in r["error"] and w.units[2].pos.x == 12, r
    assert list(w.calls.values()) == ["shut 1"] and w.G.GATES.pull_now is None      # (0.113: held, and asked again)
    ask, w, env, back = lua_world()
    w.no_teleport = True
    r = ask("strand", args={"count": 2})
    assert r["ok"] is False and list(w.calls.values()) == ["shut 1", "open 1"], r
    ask, w, env, back = lua_world()
    w.units[2].pos.x = w.units[3].pos.x = 60             # at work outside: only one grown civilian is in
    assert ask("strand", args={"count": 3})["units"] == [4, 2, 3]


@test("(0.106.2) Lua: a mood in a small fort: everybody at a drink, a haul or a bench; one the game won't take; had one before")
def _():
    need_lua()
    def busy(w, **k):
        for i in (2, 3, 4):
            w.set_job(i, *(k.get(x) for x in ("holder", "special")))
    for kw in ({"holder": True}, {"special": True}, {}):
        ask, w, env, back = lua_world()
        busy(w, **kw)
        r = ask("mood", args={"kind": "fey"})
        assert r["ok"] is True and r["units"] == [2], (kw, r)
        assert w.units[3].job.current_job, "only his own job is taken"
    ask, w, env, back = lua_world()
    w.set_job(2)
    assert ask("mood")["units"] == [3]                   # one without a job first
    ask, w, env, back = lua_world()
    w.unmoodable, w.units[3].flags1.had_mood = 2, True
    assert ask("mood")["units"] == [4]
    ask, w, env, back = lua_world()
    busy(w)
    w.stuck_job = True
    r = ask("mood")
    assert r["rejected"] is True and "keeps his job" in r["error"] and len(w.calls) == 0, r


@test("(0.106.2) Lua: the goblins get a weapon and a mail shirt; without them they are staged all the same, and it is told")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    r = ask("goblins", args={"count": 2})
    assert r["equipped"] is True and r["armed"] == 2 and "equip_error" not in r, r
    eq = back(w.equip)
    assert len(eq) == 2 and eq[0].startswith("ITEM_WEAPON_") and eq[1].startswith("ITEM_ARMOR_MAIL_SHIRT"), eq
    ask, w, env, back = lua_world()
    w.no_gear = True
    r = ask("goblins", args={"count": 2})
    assert r["ok"] is True and len(r["units"]) == 2 and r["equipped"] is False and r["equip_error"] == "no item", r
    ask, w, env, back = lua_world()
    assert ask("goblins", args={"count": 1, "equip": False})["ok"] is True and w.equip is None


@test("(0.106.3) Lua: the goblins come at the map's edge, on a tile that walks to the depot (none there: refused); the ambush by the depot")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    assert ask("goblins", args={"count": 2})["ok"] is True
    assert back(w.spot)["x"] == 0 and back(w.edge_to) == {"x": 100, "y": 100, "z": 10} and w.middling is True
    ask, w, env, back = lua_world()
    w.no_edge = True
    r = ask("goblins", args={"count": 2})
    assert r["rejected"] is True and "edge of the map" in r["error"] and len(w.calls) == 0, r
    r = ask("ambush", args={"count": 2})
    assert r["ok"] is True and w.spot is None and w.edge_to is not None and len(back(w.equip)) == 2, r


@test("(0.106.3) the raid lets no civilian die; the ambush two, no third, and wants its alarm in 300 ticks, not a day")
def _():
    raid, amb = SD.SCENARIOS["goblins"]["rule"], SD.SCENARIOS["ambush"]["rule"]
    assert raid["civ_deaths_max"] == 0 and raid["deaths_max"] == 1 and raid["alarm_days"] == 1
    two = [(0.2, 7), (0.3, 8)]
    assert play("goblins", die=two[:1])["outcome"] == "fail" and play("ambush", die=two)["outcome"] == "pass"
    assert play("ambush", die=[*two, (0.4, 9)])["outcome"] == "fail"
    assert play("goblins", alarm=0.6)["outcome"] == "pass"
    r = play("ambush", alarm=0.6)
    assert r["outcome"] == "fail" and "no alarm" in r["reasons"][0], r["reasons"]
    assert play("ambush", gone=99)["outcome"] == "fail" and amb["deaths_max"] == 2


@test("Lua: what isn't there when read back is never ok")
def _():
    need_lua()
    for op, flag in (("goblins", "not_active"), ("goblins", "no_edge"), ("ambush", "not_active"), ("beast_surface", "no_spawn"), ("beast_cavern", "not_active"),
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
    cat = ((ROOT / "lua/ai-bridge-catalog.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua/ai-bridge-dry.lua").read_text(encoding="utf-8"))
    assert "ai-feat-scenario'" not in cat or "were_attach" not in cat


@test("(0.106.1) no Dwarf Fortress at all: Windows' empty answer with exit code 1 means none runs, not 'can't tell'")
def _():
    def windows(listed, code=0):
        def run(cmd, **k):
            if cmd[0] == "powershell":                     # Get-Process -Name found nothing: no text, exit code 1
                return SimpleNamespace(stdout="", returncode=1)
            assert cmd[0] == "tasklist", cmd
            return SimpleNamespace(stdout=listed, returncode=code)
        return run
    none = "INFO: No tasks are running which match the specified criteria.\n"
    game = '"Dwarf Fortress.exe","4100","Console","1","2,000,000 K"\n'
    exe = "D:\\DF-B\\Dwarf Fortress.exe"
    assert revive._exe_pids(exe, windows(none)) == [] and revive.own_game_state(exe, run=windows(none)) is False
    assert revive._exe_pids(exe, windows(game)) is None           # one runs, but whose can't be told
    assert revive._exe_pids(exe, windows("", 1)) is None          # neither command worked


if __name__ == "__main__":
    finish()
