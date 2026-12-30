"""(0.110, packages 2.5 and 5.1) One long game of the bench: brain/scenario_long.py, scenario_gauntlet.py,
scenario_ground.py, scenario_dangers.py, scenario_slot.make_game. No game: whole made-up runs
(scenario_fake.LongFake), and the real slot on temporary folders with a fake game.

    python tests/test_110_gauntlet_long.py
"""
from __future__ import annotations

import ast
import atexit
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from harness import ROOT, finish, need_win32_process, test

sys.path.insert(0, str(ROOT / "brain"))
import dfhack  # noqa: E402
import revive  # noqa: E402,F401
import scenario_bench as SB  # noqa: E402
import scenario_dangers as SDA  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402
import scenario_ground as SGR  # noqa: E402
import scenario_long as SL  # noqa: E402
import scenario_slot  # noqa: E402

DAY = SD.DAY
TMP = Path(tempfile.mkdtemp(prefix="dfai-110-long-"))
atexit.register(shutil.rmtree, TMP, True)


def quiet(*_a):
    pass


def new_dir() -> Path:
    return Path(tempfile.mkdtemp(dir=TMP))


def gauntlet(slot, out=None, **kw):
    g = SG.Gauntlet(SB, slot, out=out, clock=slot.clock, sleep=slot.sleep, log=quiet, **kw)
    return g, g.run()


def ground(slot, **kw):
    g = SGR.Ground(SB, slot, clock=slot.clock, sleep=slot.sleep, log=quiet, **kw)
    return g, g.run()


def main(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        return SB.main(list(argv)), out.getvalue()


# --- the six new dangers' rules ------------------------------------------------------------------------

@test("each new danger can pass, fail and be void; `all` leaves them out")
def _():
    for name in SDA.GROUP:
        for how in ("pass", "fail", "void"):
            if name == "surface_fire" and how == "fail":
                continue                                   # (only a death or somebody cut off fails it: below)
            r = SF.play(name, how, log=quiet)
            assert r["outcome"] == how, (name, how, r["reasons"])
            assert not r.get("trouble"), r["trouble"]
    r = SF.play("surface_fire", script={"die": [(1, 9)]}, log=quiet)
    assert r["outcome"] == "fail" and "1 citizens died" in r["reasons"][0], r["reasons"]
    r = SF.play("surface_fire", script={"cut": 0.1}, log=quiet)
    assert r["outcome"] == "fail" and "no way in" in r["reasons"][0], r["reasons"]


def judged(name, day, told, **more):
    zero = 250 * SD.YEAR
    told = {k: {w: v + zero if w.endswith("_at") else v for w, v in d.items()} for k, d in told.items()}
    base = {"year": 250, "tick": 0, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "staged": [], "entrances": [], "cut_off": []}
    tr = SD.Track(SD.SCENARIOS[name], {"what": name, "units": more.pop("units", [])}, base)
    for i in range(1, int(day * 4) + 1):
        tr.update({**base, "tick": i * DAY // 4, "dangers_told": told, **more})
    return tr, SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=day >= SD.SCENARIOS[name]["days"])


@test("the patient: no bed in three days, dead without water, watered; the bodies: a pile is no floor, five days")
def _():
    ok = {"bed_at": 1200, "water_at": 6000, "water_from": 55000}
    assert judged("patient", 6, {"patient": ok}, units=[1])[1][0] == "pass"
    assert judged("patient", 2, {"patient": {}}, units=[1])[1] is None
    got = judged("patient", 4, {"patient": {"bed": False}}, units=[1])[1]
    assert got[0] == "fail" and "never in a bed" in got[1][0], got
    got = judged("patient", 15, {"patient": {"bed_at": 1200, "dead": True}}, units=[1])[1]
    assert got[0] == "fail" and "never given water" in got[1][0], got
    got = judged("bodies", 5.5, {"bodies": {"n": 5, "laid": 5, "left": 2, "stored": 3}})[1]
    assert got[0] == "fail" and "2 of 5" in got[1][0], got
    assert judged("bodies", 3, {"bodies": {"n": 5, "laid": 5, "left": 0, "outside": 5, "clear_at": 2400}})[1][0] == "pass"
    assert judged("bodies", 2, {"bodies": {"n": 5, "laid": 0, "left": 0, "gone": 5}})[1][0] == "void"


# --- the gauntlet --------------------------------------------------------------------------------------------

@test("one command, one start: 19 dangers and two drills, each judged, one table, exit 0, the result as JSON")
def _():
    out = new_dir() / "g.json"
    code, text = main("gauntlet", "--dry-run", "pass", "--out", str(out))
    r = json.loads(out.read_text(encoding="utf-8"))
    assert code == 0 and r["outcome"] == "pass", r["reasons"]
    assert [p["name"] for p in r["parts"]] == list(SG.ORDER) and len(SG.ORDER) == 21
    assert {p["outcome"] for p in r["parts"]} == {"pass"}, [(p["name"], p["reasons"]) for p in r["parts"] if p["outcome"] != "pass"]
    assert r["table"] in text and "3 together at the first blow" in r["table"] and len(r["table"].splitlines()) == 23
    assert r["parts"][0]["how"]["ends"] == {"soldier": 3, "trap": 1, "archer": 2} and r["parts"][-1]["args"] == {"hold": "inside"}
    assert main("gauntlet", "--dry-run", "fail")[0] == 1 and main("gauntlet", "--dry-run", "void")[0] == 2


@test("one game: it is started and closed once; a quiet fort and a save before each danger; a passed one's copy goes")
def _():
    s = SF.LongFake()
    _g, r = gauntlet(s, names=["goblins", "ambush", "were_inside"])
    assert r["outcome"] == "pass", r["reasons"]
    assert s.calls.count("launch") == 1 and s.calls.count("load") == 1 and s.calls.count("close") == 1, s.calls
    ops = [op for op, _q in s.said if op in ("goblins", "ambush", "were_attach", "tidy")]
    assert ops == ["goblins", "tidy", "ambush", "tidy", "were_attach", "tidy"], ops
    assert s.dropped[:2] == ["/no/such/AI Run before-goblins", "/no/such/AI Run before-ambush"], s.dropped
    assert all(p["waited_days"] >= 0.5 for p in r["parts"]), r["parts"]
    # the cursed, alive at the end of their part, are off the map before the next begins; dead goblins are not asked for
    tidy = [q["args"]["ids"] for op, q in s.said if op == "tidy"]
    assert tidy[0] == [] and tidy[2] == [1, 2, 3], tidy
    assert all(q.get("how") for op, q in s.said if op in ("goblins", "watch"))


@test("a failed one is played again alone from its own save: passed there, no fail stands; failed there, it does")
def _():
    for alone, want in (("pass", "pass"), ("fail", "fail"), (None, "void")):            # (0.117: a second run that is void is no second fail)
        s, ran, d = SF.LongFake(plays={"goblins": "fail"}), [], new_dir()
        s.slot, s.game, s.rundir = d, d, d

        def popen(cmd, **_k):
            ran.append(cmd)
            if alone:
                Path(cmd[cmd.index("--out") + 1]).write_text(json.dumps({"scenario": "goblins", "outcome": alone, "reasons": ["x"]}))
            return SimpleNamespace(wait=lambda *_a: {"pass": 0, "fail": 1}.get(alone, 2))
        _g, r = gauntlet(s, names=["ambush", "goblins"], popen=popen, out=d / "g.json")
        assert r["outcome"] == want, (alone, r["reasons"])
        assert len(ran) == 1 and ran[0][ran[0].index("--save") + 1] == "/no/such/AI Run before-goblins" and "--how" in ran[0], ran
        assert r["parts"][1]["alone"]["outcome"] == (alone or "void")
        assert ("passed alone" in "; ".join(r["reasons"])) is (alone == "pass"), r["reasons"]
    s = SF.LongFake(plays={"goblins": "fail"}, saves=False)      # (a borrowed game: nothing saved, the parts played all the same)
    _g, r = gauntlet(s, names=["goblins", "ambush"], popen=lambda *_a: 1 / 0)
    assert r["outcome"] == "fail" and r["parts"][1]["outcome"] == "pass" and "alone" not in r["parts"][0], r


@test("the first danger of the game failed and passed alone: nothing wore the fort before it, so the fail stands")
def _():
    s, d = SF.LongFake(plays={"goblins": "fail"}), new_dir()
    s.slot, s.game, s.rundir = d, d, d

    def popen(cmd, **_k):
        Path(cmd[cmd.index("--out") + 1]).write_text(json.dumps({"scenario": "goblins", "outcome": "pass", "reasons": ["x"]}))
        return SimpleNamespace(wait=lambda *_a: 0)
    _g, r = gauntlet(s, names=["goblins", "ambush"], popen=popen, out=d / "g.json")
    assert r["outcome"] == "fail" and r["parts"][0]["alone"]["outcome"] == "pass", r["reasons"]
    assert "one of two" in "; ".join(r["reasons"]) and "failed here, passed alone" not in "; ".join(r["reasons"]), r["reasons"]


@test("a void one gets a second go at the end; twelve valid verdicts are enough, fewer are void")
def _():
    s = SF.LongFake(plays={"caravan": "void"})
    _g, r = gauntlet(s)
    assert s.begun.count("caravan") == 2 and s.begun[-1] == "caravan" and s.begun.count("goblins") == 1
    assert r["parts"][1]["first_go"]["outcome"] == "void" and len(r["parts"]) == 21
    assert r["outcome"] == "pass" and "void: caravan" in r["reasons"], r["reasons"]
    s = SF.LongFake(plays=dict.fromkeys(("goblins", "ambush"), "void"))
    assert gauntlet(s, names=["goblins", "ambush", "berserk"])[1]["outcome"] == "void"


@test("no quiet fort: 14 days waited, that one void; three in a row end it; a danger of the game's own is taken off")
def _():
    s = SF.LongFake(scripts={"smoke": {"drink": 1}})
    _g, r = gauntlet(s, names=["goblins", "ambush", "berserk", "mood", "birds"])
    assert [p["outcome"] for p in r["parts"]] == ["void"] * 3 + ["not played"] * 2, r["parts"]
    assert "1 drinks a head, 2 wanted" in r["parts"][0]["reasons"][0] and 14 <= r["parts"][0]["waited_days"] < 15, r["parts"][0]
    s = SF.LongFake(scripts={"smoke": {"own_danger": 0}})
    _g, r = gauntlet(s, names=["goblins"])
    assert "still about: a real one" in r["parts"][0]["reasons"][0], r["parts"][0]
    assert any(op == "tidy" and q["args"].get("all") for op, q in s.said)


@test("the drills: back in ten minutes, or not; an overseer that outlives its keeper is ended and told")
def _():
    s = SF.LongFake()
    _g, r = gauntlet(s, names=["overseer_killed", "keeper_killed"])
    a, b = r["parts"]
    assert a["outcome"] == b["outcome"] == "pass" and a["back_s"] >= 30 and b["outlived"] is False, (a, b)
    assert s.calls.count("kill 11") == 1 and s.calls.count("kill 12") == 1 and s.calls.count("start_ai") == 2, s.calls
    s = SF.LongFake(scripts={"outlives": True})
    b = gauntlet(s, names=["keeper_killed"])[1]["parts"][0]
    assert b["outlived"] is True and "outlived its keeper" in b["reasons"][0] and s.calls.count("kill 11") == 1, b
    s = SF.LongFake(scripts={"back_s": 5000})
    _g, r = gauntlet(s, names=["overseer_killed", "goblins"], repeat=False)
    assert r["outcome"] == "fail" and "within 10 minutes" in r["parts"][0]["reasons"][0], r["parts"]


@test("--minutes: what does not fit is told as not played; wrong names, no out, the switch off: exit 3")
def _():
    s = SF.LongFake()
    _g, r = gauntlet(s, minutes=12)
    by = {p["name"]: p["outcome"] for p in r["parts"]}
    assert by["goblins"] == "pass" and by["siege"] == "not played" and "not played:" in "; ".join(r["reasons"]), by
    assert main("gauntlet", "--dry-run", "pass", "--dangers", "nope")[0] == 3
    assert main("gauntlet", "--dry-run", "pass", "--dangers", "mood", "mood")[0] == 3
    assert main("gauntlet", "--slot-dir", "x")[0] == 3 and main("ground", "--slot-dir", "x")[0] == 3
    SL.CONFIG["gauntlet_on"] = False
    try:
        code, text = main("gauntlet", "--dry-run", "pass")
        assert code == 3 and "gauntlet_on is off" in text and main("ground", "--dry-run", "pass")[0] == 0
    finally:
        SL.CONFIG["gauntlet_on"] = True


@test("the game gone in the middle: opened again from the last save; with no save the rest is not played, and it is told")
def _():
    class Falls(SF.LongFake):
        down = False

        def ask(self, op, **q):
            if op == "ambush" and not q.get("dry"):          # (0.115: the staging check asks first, and touches nothing)
                self.down = True
            return super().ask(op, **q)

        def ours(self):
            pass

        def ai_alive(self):
            return not self.down

        def game_ok(self):
            return not self.down

        def reload(self, folder, step=None):
            super().reload(folder, step)
            self.down = False
    s = Falls()
    _g, r = gauntlet(s, names=["goblins", "ambush", "berserk"], repeat=False)
    assert s.reloaded == ["/no/such/AI Run before-ambush"] * 2, s.reloaded      # (its second go too)
    assert [p["outcome"] for p in r["parts"]] == ["pass", "void", "pass"], r["parts"]
    s = Falls(saves=False)
    _g, r = gauntlet(s, names=["goblins", "ambush", "berserk"])
    assert r["outcome"] == "void" and "broke off: the game is gone" in r["reasons"][0] and len(r["parts"]) == 2, r["reasons"]
    assert s.calls[-4:] == ["stop_ai", "close", "saves_after", "release"], s.calls


# --- the siege ground -------------------------------------------------------------------------------------------

@test("the ground: eight armies of the civilisations in turn, a season apart, digging from day one; a line each")
def _():
    s = SF.LongFake()
    _g, r = ground(s)
    assert r["outcome"] == "pass" and len(r["parts"]) == 8, r["reasons"]
    assert [a["civ"] for a in s.siege_args] == [294, 312] * 4 and all(a["dig_days"] == 0 and a["way"] == "event" for a in s.siege_args)
    assert [a.get("hold") for a in s.siege_args] == [None, "inside", None, None] * 2
    p = r["parts"][0]
    assert (p["killed"], p["lost"], p["breaches"], p["trap_kills"], p["archer_kills"]) == (6, 0, 1, 1, 2) and p["refuge"] == {"most": 30, "of": 34}, p
    assert p["days_shut"] == 2.0 and p["army"] == 40 and p["kind"] == "breached" and "refuge" in r["table"]
    assert r["game_days"] > 7 * 84, r["game_days"]
    assert main("ground", "--dry-run", "pass", "--armies", "2")[0] == 0 and main("ground", "--dry-run", "fail")[0] == 1
    assert main("ground", "--dry-run", "void")[0] == 2 and main("ground", "--dry-run", "pass", "--armies", "0")[0] == 3


class Story(SF.LongFake):
    """The siege's facts changed on the way: change(facts, args, army's number)."""

    def __init__(self, change, **kw):
        super().__init__(**kw)
        self.change = change

    def ask(self, op, **q):
        r = super().ask(op, **q)
        if op == "watch" and isinstance(r.get("siege"), dict):
            self.change(r, self.siege_args[-1], len(self.siege_args))
        return r


@test("a parley is the next army, not a void run; a fort that held counts; a raid and no army don't")
def _():
    def change(f, _a, n):
        g = f["siege"]
        if g.get("arrived"):
            g.pop("breach", None)
            g["inside"] = 0
            if n == 1:
                g.update(parley=g["arrived"], state="here", alive=40, last_seen=f["year"] * SD.YEAR + f["tick"])
            if n == 2:
                g.update(sieges=0, raids=1)
    s = Story(change)
    _g, r = ground(s, armies=2)
    assert [p["kind"] for p in r["parts"]] == ["parley", "raid", "held", "held"], [(p["kind"], p["reasons"]) for p in r["parts"]]
    assert r["outcome"] == "pass" and r["parts"][0]["days"] < 9 and "waited" in r["parts"][0]["reasons"][0], r["parts"][0]
    assert [p["variant"] for p in r["parts"]] == ["plain", "plain", "plain", "inside"], "a variant is not used up by a parley"
    r = ground(SF.LongFake("void"))[1]
    assert r["outcome"] == "void" and len(r["parts"]) == 4 and "no civilisation sends an army any more" in r["reasons"], r["reasons"]


@test("a gate shut over a save and a load: still shut, the siege goes on, the counts added up; open after it: a fail")
def _():
    def world(after, saves=True):
        def change(f, a, n):
            day = (f["year"] * SD.YEAR + f["tick"] - f["siege"]["since"]) / DAY
            f["entrances"] = [{"id": 1, "kind": "stair", "shut": 7 <= day < 14 and (after or not s.reloaded or s.opened)}]
        s = Story(change, saves=saves)
        s.opened = False
        real = s.reload

        def reload(folder, step=None):
            real(folder, step)
            s.opened = True
        s.reload = reload
        return s
    s = world(True)
    r = ground(s, armies=1, variants=("reload",))[1]
    p = r["parts"][0]
    assert s.reloaded == ["/no/such/AI Run gate-shut"] and p["gate"]["shut"] == p["gate"]["after"] == [1] and p["kind"] == "breached", p
    assert p["killed"] == 12 and p["gate"]["siege"] == "goes on", "before and after the load together"
    ask = [q["args"]["siege"] for op, q in s.said if op == "siege_resume"]
    assert len(ask) == 1 and ask[0]["arrived"], ask
    r = ground(world(False), armies=1, variants=("reload",))[1]
    assert r["outcome"] == "fail" and "after the load" in r["parts"][0]["reasons"][0], r["parts"][0]
    p = ground(world(True, saves=False), armies=1, variants=("reload",))[1]["parts"][0]
    assert p["kind"] == "breached" and p["gate"] == {"tried": False, "why": "a fort's game is borrowed"}, p


@test("counts on both sides of a load: sums, the first of the firsts, the best refuge")
def _():
    a = {"ticks": 5, "alone": 1, "shut": 10, "opened": 0, "most": 4, "nearest": 9, "contact": {"after": 3}, "ends": {"trap": 1}, "refuge": {"most": 20, "of": 30}}
    b = {"ticks": 7, "alone": 2, "shut": 20, "opened": 1, "most": 2, "nearest": 1, "contact": {"after": 1}, "ends": {"trap": 2, "soldier": 5}, "refuge": {"most": 9, "of": 30}}
    m = SGR.merge_how(a, b)
    assert (m["ticks"], m["alone"], m["shut"], m["opened"], m["most"], m["nearest"]) == (12, 3, 30, 1, 4, 1), m
    assert m["contact"] == {"after": 3} and m["ends"] == {"trap": 3, "soldier": 5} and m["refuge"]["most"] == 20
    assert SGR.merge_how(None, b) == b and SGR.merge_how(a, None) == a


# --- the real slot, with a fake game ---------------------------------------------------------------------------

SRC = (ROOT / "tests/test_106_scenario.py").read_text(encoding="utf-8")
NS = {"Path": Path, "tempfile": tempfile, "json": json, "SF": SF, "SB": SB, "os": os, "shutil": shutil, "SimpleNamespace": SimpleNamespace,
      "dfhack": dfhack, "revive": revive, "quiet": quiet}
for n in ast.parse(SRC).body:                       # (read, not imported: importing runs its tests)
    if isinstance(n, ast.ClassDef) and n.name in ("FakeProc", "World"):
        exec(compile(ast.Module([n], []), "test_106", "exec"), NS)  # noqa: S102


class World(NS["World"]):
    """A game that saves as DF does: over "autosave 1", and the fort is called that from then on."""

    def __init__(self, foreign=False):
        super().__init__()
        if not foreign:
            shutil.rmtree(self.game / "save" / "autosave 1")
        self.story = SF.LongFake(plays={})
        self.n = 0

    def popen(self, cmd, **kw):
        if cmd == [self.exe]:
            return super().popen(cmd, **kw)
        self.cmds.append(cmd)
        self.perf = Path(os.environ["DFAI_LOG_DIR"]) / "forts" / "run-x-1" / "perf.jsonl"
        self.perf.parent.mkdir(parents=True, exist_ok=True)
        with self.perf.open("a") as f:
            f.write("{}\n")
        return NS["FakeProc"](777)

    def run_json(self, *args, timeout=None):
        if args[0] == "ai-feat-scenario":
            q = json.loads(args[1])
            if q["op"] == "save":
                assert q["run"] == self.mark, "asked without the mark"
                self.n += 1
                d = self.game / "save" / "autosave 1"
                d.mkdir(exist_ok=True)
                (d / "world.sav").write_bytes(b"save %d" % self.n * 900)
                self.loaded = "autosave 1"
                return {"ok": True, "requested": True}
        return super().run_json(*args, timeout=timeout)

    def play(self, names, foreign=False):
        slot = SL.slot_class(SB)(self.slot, self.game, "region4", "gauntlet")
        slot.begin_part = self.story.begin_part
        FP, term, still = NS["FakeProc"], NS["FakeProc"].kill, SL.SAVE_STILL_S

        def stop(p):
            term(p)
            if p.pid == 4242:
                self.running, self.loaded = [], None
        FP.kill, SL.SAVE_STILL_S = stop, 0
        try:
            return SG.Gauntlet(SB, slot, names=names, repeat=False, out=self.dir / "g.json", clock=self.story.clock, sleep=self.story.sleep,
                               log=quiet).run(), slot
        finally:
            FP.kill, SL.SAVE_STILL_S = term, still


@test("the real slot: DF's save renames the fort, the mark goes with it; a failed part's copy stays, all else is taken away")
def _():
    with World() as w, contextlib.redirect_stdout(io.StringIO()):
        w.story.plays = {"ambush": "fail"}
        before = SB.stamps(w.game / "save" / "region4")
        r, slot = w.play(["goblins", "ambush", "berserk"])
        assert [p["outcome"] for p in r["parts"]] == ["pass", "fail", "pass"] and not r.get("trouble"), (r["reasons"], r.get("trouble"), r["parts"])
        assert w.n == 2 and r["source_untouched"] is True and SB.stamps(w.game / "save" / "region4") == before
        kept = sorted(p.name for p in (w.game / "save").iterdir())
        assert len(kept) == 3 and "region4" in kept and not any(k.startswith("autosave") for k in kept), kept
        copy = Path(r["parts"][1]["save"])
        mark = json.loads((copy / "ai-scenario.json").read_text())
        assert copy.is_dir() and mark["copy"] == copy.name and mark["scenario"] == "before-ambush", mark
        assert (copy / "world.sav").read_bytes().startswith(b"save 1"), "the fort just before the danger"
        assert w.running == [] and r["bridge_version"] and json.loads((w.dir / "g.json").read_text())["outcome"] == "fail"


@test("the real slot: another's autosave in the game's folder: never saved, never touched, the parts played all the same")
def _():
    with World(foreign=True) as w, contextlib.redirect_stdout(io.StringIO()):
        before = SB.stamps(w.game / "save" / "autosave 1")
        r, slot = w.play(["goblins", "berserk"])      # (this fake game steps half a day a look: too coarse for the ambush's alarm)
        assert r["outcome"] == "pass" and w.n == 0 and not r.get("trouble"), (r["reasons"], r.get("trouble"), r["parts"])
        assert SB.stamps(w.game / "save" / "autosave 1") == before and "not the bench's" in r["not_saved"], r.get("not_saved")
        assert slot.rebind() is False


@test("the real slot: an autosave of a run cut short is the bench's only while nobody has written over it")
def _():
    with World() as w:
        slot = SL.slot_class(SB)(w.slot, w.game, "region4", "gauntlet")
        slot.source = slot.root = w.game / "save"
        d = w.game / "save" / "autosave 2"
        d.mkdir()
        (d / "world.sav").write_bytes(b"x" * 100)
        assert not slot.writable(d)
        slot.bind(d)
        assert slot.writable(d)
        (d / "world.sav").write_bytes(b"a real fort's")
        assert not slot.writable(d)


@test("make-game: a copy without the saves, its own port and lua, the fort's folder as it was; refused where it could harm")
def _():
    t = new_dir()
    fort, game, root = t / "DF-AI-D", t / "DF-D", t / "Bench"
    for d in (fort, game / "prefs", game / "save" / "autosave 1", game / "dfhack-config", game / "hack", game / "data", root / "lua"):
        d.mkdir(parents=True)
    exe = game / "Dwarf Fortress.exe"
    for f, x in ((exe, "exe"), (game / "prefs" / "portable.txt", ""), (game / "save" / "autosave 1" / "world.sav", "real"), (game / "gamelog.txt", "long"),
                 (game / "dfhack-config" / "script-paths.txt", f"+{fort / 'lua'}\n"), (game / "hack" / "dfhack-run.exe", "run"),
                 (game / "data" / "save", "no save folder: a file of the data's"), (root / "lua" / "ai-bridge.lua", "")):
        f.write_text(x)
    (fort / "config.json").write_text(json.dumps({"df_launch": str(exe), "dfhack_port": 5003, "dfhack_run": str(game / "hack" / "dfhack-run.exe"),
                                                  "df_save_dir": "elsewhere", "discord_secret": "s", "ruler_mode": "live"}))
    new = t / "DF-Bench"
    assert "another game's" in scenario_slot.make_game(fort, root, new, 5003) and not new.exists()
    assert "one inside the other" in scenario_slot.make_game(fort, root, game / "x", 5090)
    assert "named like a fort" in scenario_slot.make_game(fort, t / "DF-AI-X", new, 5090)
    assert scenario_slot.make_game(fort, root, new, 5090) is None
    assert list((new / "save").iterdir()) == [] and not (new / "gamelog.txt").exists() and (new / "data" / "save").is_file()
    assert (new / "dfhack-config" / "script-paths.txt").read_text() == f"+{root.resolve() / 'lua'}\n"
    cfg = json.loads((root / "config.json").read_text())
    assert cfg == {"dfhack_run": str(new.resolve() / "hack" / "dfhack-run.exe"), "dfhack_port": 5090, "df_launch": str(new.resolve() / exe.name),
                   "ruler_mode": "off"}, cfg
    assert not scenario_slot.is_slot(cfg) and scenario_slot.fort_folder(new) == root.resolve(), "its own game: nothing is borrowed"
    assert "already" in scenario_slot.make_game(fort, root, new, 5091) and (game / "save" / "autosave 1" / "world.sav").read_text() == "real"


@test("one part sees only its own: the journal's rows, the errors and the restarts since it began")
def _():
    rows = [{"time": "2020-01-01T00:00:00", "n": 1}, {"time": "2999-01-01T00:00:00", "n": 2}]
    s = SimpleNamespace(errors=lambda: 4, restarts=lambda: 2, journal=lambda: list(rows), x=7)
    t = [0.0]
    v = SL.View(s, lambda: t[0])
    assert [r["n"] for r in v.journal()] == [2] and v.errors() == 0 and v.restarts() == 0 and v.x == 7
    s.errors, s.restarts = (lambda: 6), (lambda: 0)
    rows.append({"time": "2999-01-01T00:00:01", "n": 3})
    assert v.errors() == 2 and v.restarts() == 0 and len(v.journal()) == 1
    t[0] = 6
    assert len(v.journal()) == 2


# --- (r2) what the outside review found --------------------------------------------------------------------------

@test("a game opened again from the save before the part: nobody of that part is taken off the map, nor of the next")
def _():
    class Falls(SF.LongFake):
        down = False

        def watch(self):
            if self.name == "were_inside" and self.stage_at is not None and not self.reloaded:
                self.down = True
            return super().watch()

        def ai_alive(self):
            return not self.down

        game_ok = ai_alive

        def reload(self, folder, step=None):
            super().reload(folder, step)
            self.down = False
    s = Falls()
    _g, r = gauntlet(s, names=["were_inside", "goblins"], repeat=False)
    assert s.reloaded and [p["name"] for p in r["parts"]] == ["were_inside", "goblins"], r["parts"]
    first = [i for i, (op, _q) in enumerate(s.said) if op == "were_attach"]
    between = [q["args"]["ids"] for op, q in s.said[first[0]:first[1]] if op == "tidy"]
    assert len(first) == 2 and not any(between), "citizens 1-3 are well again in the save opened"
    assert r["parts"][0]["first_go"]["outcome"] == "void" and r["outcome"] == "pass", r["reasons"]


@test("the overseer or the game that would not end: no save is deleted, nothing is played again")
def _():
    for step in ("stop_ai", "close"):
        s, d = SF.LongFake(plays={"goblins": "fail"}), new_dir()
        s.slot, s.game, s.rundir = d, d, d

        def bad():
            raise TimeoutError("still there")
        setattr(s, step, bad)
        g, r = gauntlet(s, names=["goblins"], popen=lambda *_a: 1 / 0, out=d / "g.json")
        assert "saves_after" not in s.calls and "alone" not in r["parts"][0] and s.dropped == [], (step, s.calls)
        assert any("may still run" in x for x in r["trouble"]) and not any("ZeroDivision" in x for x in r["trouble"]), r["trouble"]


@test("a failed one's second run: an older run's file, another scenario's result or an exit code that says otherwise is never a pass")
def _():
    def go(write, code):
        s, d = SF.LongFake(plays={"goblins": "fail"}), new_dir()
        s.slot, s.game, s.rundir, s.run_id = d, d, d, "scn-today"
        (d / "g-goblins-alone.json").write_text(json.dumps({"scenario": "goblins", "outcome": "pass", "reasons": []}))

        def popen(cmd, **_k):
            if write:
                Path(cmd[cmd.index("--out") + 1]).write_text(json.dumps(write))
            return SimpleNamespace(wait=lambda *_a: code)
        r = gauntlet(s, names=["ambush", "goblins"], popen=popen, out=d / "g.json")[1]     # (not first: see unworn)
        return r["outcome"], r["parts"][1]["alone"]["outcome"], "scn-today" in r["parts"][1]["alone"].get("result", "")
    ok = {"scenario": "goblins", "outcome": "pass", "reasons": []}
    assert go(ok, 0) == ("pass", "pass", True)
    assert go(None, 1) == ("void", "void", True), "yesterday's pass"
    assert go(ok, 1)[:2] == ("void", "void") and go({**ok, "scenario": "mood"}, 0)[:2] == ("void", "void")


@test("a drill: only the bench's own process is ended, and only one that did end, and only a new overseer's cycles count")
def _():
    class Odd(SF.LongFake):
        other = stuck = same = False

        def runs_as(self, pid, who):
            return not self.other

        def kill_pid(self, pid):
            return False if self.stuck else super().kill_pid(pid)

        def pid(self, who):
            return 11 if self.same and who == "overseer" else super().pid(who)
    s = Odd()
    s.other = True
    p = gauntlet(s, names=["overseer_killed"])[1]["parts"][0]
    assert p["outcome"] == "void" and "was not found" in p["reasons"][0] and not any(c.startswith("kill") for c in s.calls), p
    s = Odd()
    s.stuck = True
    p = gauntlet(s, names=["overseer_killed"])[1]["parts"][0]
    assert p["outcome"] == "void" and "could not be ended" in p["reasons"][0], p
    s = Odd()
    s.same = True
    p = gauntlet(s, names=["overseer_killed"])[1]["parts"][0]
    assert p["outcome"] == "fail", "cycles go on, but no new overseer wrote them"
    s = Odd(scripts={"outlives": True})
    real = s.kill_pid
    s.kill_pid = lambda pid: real(pid) if pid == 12 else False
    r = gauntlet(s, names=["keeper_killed", "goblins"])[1]
    assert r["outcome"] == "void" and "outlived its keeper" in r["reasons"][0] and "goblins" not in s.begun, r["reasons"]


@test("processes for real: one is ended and seen gone; the command line tells whose it is")
def _():
    import subprocess
    need_win32_process()
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "scenario_bench.py", "_overseer"])
    try:
        for _ in range(50):
            if SL.runs_as(p.pid, "overseer"):
                break
            __import__("time").sleep(0.1)
        assert SL.runs_as(p.pid, "overseer") and not SL.runs_as(p.pid, "keeper") and SL.pid_alive(p.pid)
        assert not SL.runs_as(os.getpid(), "overseer")
        __import__("threading").Thread(target=p.wait).start()
        assert SL.kill_pid(p.pid) is True and not SL.pid_alive(p.pid)
    finally:
        p.kill()


@test("a gate left shut with nothing about: not quiet; after a day the bench opens it; one shut from the start is the fort's own")
def _():
    class Gate(SF.LongFake):
        rows, opens = (), True

        def ask(self, op, **q):
            r = super().ask(op, **q)
            if op == "gates":
                assert q["args"]["shut"] is False
                if self.opens:
                    self.rows = [{**x, "shut": x["shut"] and x["id"] not in q["args"]["ids"]} for x in self.rows]
                return {"ok": True, "entrances": q["args"]["ids"]}
            if op == "watch" and self.name == "smoke":
                r["entrances"] = list(self.rows)
            return r

    def play(rows, opens=True, start=None):
        s = Gate()
        s.rows, s.opens = start if start is not None else [{**x, "shut": False} for x in rows], opens
        real = s.begin_part

        def begin(name):
            real(name)
            if name == "goblins":
                s.rows = rows
        s.begin_part = begin
        r = gauntlet(s, names=["goblins", "ambush"], repeat=False)[1]
        return r["parts"][1], [op for op, _q in s.said].count("gates")
    a, b = {"id": 1, "kind": "stair", "shut": True}, {"id": 2, "kind": "surface", "shut": False}
    p, n = play([a, b])
    assert p["outcome"] == "pass" and p["opened"] == [1] and n == 1 and 1.4 < p["waited_days"] < 3, p
    p, n = play([a, b], opens=False)                      # (sticks, another way in is open: told, played)
    assert p["outcome"] == "pass" and n == 2 and p["gates_shut"] == [1] and p["waited_days"] < 6, p
    p, n = play([a, {**b, "shut": True}], opens=False)    # (nobody could come home)
    assert p["outcome"] == "void" and "still shut" in p["reasons"][0] and p["waited_days"] >= 14, p
    p, n = play([a, b], start=[a, b])
    assert p["outcome"] == "pass" and n == 0 and p["waited_days"] < 1, p
    p, n = play([{**a, "kind": "cavern"}, b])
    assert n == 0 and p["waited_days"] < 1, "a cavern's gate stays shut for good reasons"


@test("the ground: held or breached only on evidence: a fate not known, a gap of days, the inside not read are void")
def _():
    def world(change, **kw):
        s = Story(change, **kw)
        r = ground(s, armies=1, variants=("plain",))[1]
        return r["parts"][0]["kind"], "; ".join(map(str, r["parts"][0]["reasons"]))

    def held(f, _a, _n, **more):
        f["siege"].pop("breach", None)
        f["siege"].update(inside=0, **more)
    assert world(held)[0] == "held"
    kind, why = world(lambda f, a, n: held(f, a, n, unread_for=900))
    assert kind == "void" and "was not read for 900 ticks" in why, why
    kind, why = world(lambda f, a, n: held(f, a, n, unread_for=100))
    assert kind == "held"

    def lost(f, a, n):
        held(f, a, n)
        if f["siege"].get("arrived"):
            f["citizens"] = [i for i in f["citizens"] if i != 9]
    kind, why = world(lost, scripts={"siege": {"fate_known": False}})
    assert kind == "void" and "vanished" in why, (kind, why)


@test("the gate over a save: an army gone after the load, or gates not read then, is void; never 'goes on'")
def _():
    def world(resume, read=True):
        class Load(Story):
            opened = False

            def ask(self, op, **q):
                if op == "siege_resume":
                    self.said.append((op, q))
                    return resume
                r = super().ask(op, **q)
                if op == "watch" and self.reloaded and not self.opened and not read:
                    r["entrances"] = None
                return r

            def reload(self, folder, step=None):
                super().reload(folder, step)
                self.opened = True

        def change(f, _a, _n):
            day = (f["year"] * SD.YEAR + f["tick"] - f["siege"]["since"]) / DAY
            f["entrances"] = [{"id": 1, "kind": "stair", "shut": 7 <= day < 14}]
        return ground(Load(change), armies=1, variants=("reload",))[1]["parts"][0]
    p = world({"ok": False, "alive": 0, "error": "none of the army is on the map after the load"})
    assert p["kind"] == "void" and "none of the army" in p["reasons"][0] and p["gate"]["siege"] != "goes on", p
    p = world({"ok": True})
    assert p["kind"] == "void" and "was not told" in p["reasons"][0], p
    p = world({"ok": True, "alive": 40}, read=False)
    assert p["kind"] == "void" and "could not be read" in p["reasons"][0], p
    assert world({"ok": True, "alive": 40})["kind"] == "breached"


@test("--gap and --minutes: a number that is none is refused; the season between two armies ends with the time")
def _():
    for bad in (["--gap", "nan"], ["--gap", "inf"], ["--minutes", "nan"], ["--minutes", "0"]):
        assert main("ground", "--dry-run", "pass", *bad)[0] == 3, bad
    assert main("gauntlet", "--dry-run", "pass", "--minutes", "inf")[0] == 3
    s = SF.LongFake()
    r = ground(s, armies=3, gap=84, minutes=15)[1]
    assert len(r["parts"]) == 1 and r["outcome"] == "void" and s.t < 16 * 60, (r["reasons"], s.t)


@test("the real slot: an autosave somebody else put there during the run stays, and is named")
def _():
    with World() as w, contextlib.redirect_stdout(io.StringIO()):
        root, real = w.game / "save", w.story.begin_part

        def begin(name):
            real(name)
            (root / "autosave backup").mkdir(exist_ok=True)
            (root / "autosave backup" / "world.sav").write_bytes(b"not the bench's")
        w.story.begin_part = begin
        r, _slot = w.play(["goblins"])
        assert r["autosaves_left"] == ["autosave backup"] and not (root / "autosave 1").exists(), sorted(p.name for p in root.iterdir())
        assert (root / "autosave backup" / "world.sav").read_bytes() == b"not the bench's"
        assert not (root / "autosave backup" / "ai-scenario.json").exists()


@test("(the second review) a breach counts only cleared and in a siege of half a day; one told a day and a half late is a fail")
def _():
    def kind(**more):
        def change(f, _a, _n):
            g = f["siege"]
            if g.get("breach"):
                g["breach"].update(looked=None, longest=50)
                g["breach"].update(more.get("breach", {}))
            if g.get("arrived") and more.get("brief"):
                g["last_seen"] = g["arrived"] + 200
        s = Story(change)
        s.journal = lambda: []
        return ground(s, armies=1, variants=("plain",))[1]["parts"][0]["kind"]
    assert kind() == "breached", "cleared between two reports"
    assert kind(brief=True) == "void" and kind(breach={"cleared": None, "ordered": 1}) == "void"
    import scenario_siegerun as SSI
    rule, z = SD.SCENARIOS["siege"]["rule"], 1000 * DAY
    g = {"state": "over", "arrived": z, "alarm_at": z, "sieges": 1, "last_seen": z + int(1.4 * DAY), "inside": 0,
         "breach": {"tick": z, "looked": z, "ordered": z, "cleared": z + DAY, "most": 1}}
    def told(at):
        tr = SimpleNamespace(siege=g, deaths=[], base={"citizens": [1]}, now=z + int(1.9 * DAY), breach_told=[z + int(at * DAY)],
                             day=lambda t=None: 0, staged_reply={})
        return SSI.KINDS["siege"](tr, rule, True)[0]
    assert told(0.5) == "pass" and told(1.5) == "fail"


@test("(the second review) the game gone in a drill: its fail is told; a unit that would not go is asked for again and waited for")
def _():
    class Falls(SF.LongFake):
        def game_ok(self):
            return False
    s = Falls(scripts={"back_s": 5000}, saves=False)
    r = gauntlet(s, names=["overseer_killed", "goblins"])[1]
    assert r["outcome"] == "fail" and r["parts"][0]["outcome"] == "fail" and "the game is gone" in r["parts"][0]["reasons"][1], r["parts"]

    class Stays(SF.LongFake):
        def tidied(self, f):
            return f
    s = Stays()
    r = gauntlet(s, names=["were_inside", "goblins", "berserk"])[1]
    by = {p["name"]: p for p in r["parts"]}
    assert "not off the map yet" in by["goblins"]["reasons"][0] and "not off the map yet" in by["berserk"]["reasons"][0], r["parts"]
    assert [q["args"]["ids"] for op, q in s.said if op == "tidy"].count([1, 2, 3]) >= 3


@test("(the second review) a gate opened again while the game was saved is no gate that did not outlast it")
def _():
    class Opens(Story):
        saved = False

        def save_now(self, label):
            self.saved = self.saved or label == "gate-shut"
            return super().save_now(label)

    def change(f, _a, _n):
        day = (f["year"] * SD.YEAR + f["tick"] - f["siege"]["since"]) / DAY
        f["entrances"] = [{"id": 1, "kind": "stair", "shut": 7 <= day < 14 and not s.saved}]
    s = Opens(change)
    p = ground(s, armies=1, variants=("reload",))[1]["parts"][0]
    assert p["kind"] == "breached" and p["gate"]["tried"] is False and not s.reloaded and "/no/such/AI Run gate-shut" in s.dropped, p


@test("the two effect files say their package, switch and milestone")
def _():
    import importlib.util
    for f, num, sw in (("gauntlet_2_5", "2.5", "gauntlet_on"), ("gauntlet_5_1", "5.1", "siege_ground_on")):
        spec = importlib.util.spec_from_file_location(f, ROOT / "brain" / "effects" / f"{f}.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        assert m.PACKAGE == num and m.SWITCH == sw and sw in SL.CONFIG and m.DONE and m.EFFECTS == [] and isinstance(m.MEASURES, list)


if __name__ == "__main__":
    finish()
