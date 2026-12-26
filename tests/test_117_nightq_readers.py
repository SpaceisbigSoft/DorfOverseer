"""(0.117) What two outside readers found in the night's tools: one job's trouble that cost the others (a file held open, a
runner that can't be ended, a deaf log), a fort's game nobody can tell for the night's, ends called good that were not, and
two sums of the morning page.   python tests/test_117_nightq_readers.py
"""

from __future__ import annotations

import contextlib
import json
import sys
import tempfile
import time
from pathlib import Path

import harness
from harness import RESULTS, ROOT, finish, test

_all, harness._SHARD = harness._SHARD, (999_998, 999_999)          # (their helpers, not their tests again)
import test_110_night_long as NLT  # noqa: E402
import test_110_night_queue as T  # noqa: E402
harness._SHARD = _all
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
import morning_read  # noqa: E402
import morning_report as R  # noqa: E402
import night_long as NL  # noqa: E402
import night_queue as Q  # noqa: E402
import night_rehearsal as H  # noqa: E402
RESULTS.clear()
OK = {"ends": 60, "result": {"outcome": "done", "why": "ok"}}


@test("a marker held open, a result nobody can read: that slot rests and says so, the other slot plays on and the night ends")
@T.with_pc(2)
def _(pc):
    a, b = pc.slots
    a["jobs"], b["jobs"] = [T.long(), T.long()], [T.long(), T.long()]
    pc.plans = [{"ends": 300, "exit": 1}, OK, OK, OK]
    d = pc.tmp / "logs-of-a"
    d.mkdir()
    n = pc.night()
    n.slots[0].rundirs = lambda every=False: [d]
    (d / "keeper-wanted.json").mkdir()                                # (unlink fails on it, as on Windows on a file held open)
    assert n.run() == 0
    r = {(x["slot"], x["job"]): x for x in T.rows(pc)}
    assert r["C", 1]["outcome"] == "broke" and "could not be taken away" in str(r["C", 1]["trouble"]) and r["C", 2]["outcome"] == "not run", r
    assert r["D", 1]["outcome"] == r["D", 2]["outcome"] == "done"
    pc.procs.clear()
    pc.plans = [OK, OK, OK, OK]
    n = pc.night()

    def torn(*_a):
        raise TypeError("torn")
    n.slots[0].row = torn
    assert n.run() == 0
    r = {(x["slot"], x["job"]): x for x in T.rows(pc)}
    assert "could not be cleared up: TypeError" in r["C", 1]["why"] and r["C", 2]["outcome"] == "not run" and r["D", 2]["outcome"] == "done", r


@test("a runner that can't be ended: nothing is started beside it, a copy's or a real fort's")
@T.with_pc()
def _(pc):
    for kind in ("long", "fort"):
        pc.procs.clear()
        pc.slots[0]["jobs"] = [{"kind": kind, "years": 2}, T.long()]
        pc.plans = [{"pulse": False, "hears": False}, OK]
        n = pc.night()
        n.kill = n.kill_one = lambda pid: False
        n.run()
        r = T.rows(pc)
        assert len(pc.procs) == 1 and r[0]["outcome"] == "broke" and "could not be ended" in str(r[0]["trouble"]) and r[1]["outcome"] == "not run", (kind, r)


@test("a real fort taken up again: a game the night never saw as its own is left alone, one it knows is saved and closed")
@T.with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [{"kind": "fort"}]
    for known in (False, True):
        pc.procs.clear()
        pc.games.clear()
        T.KILLED.clear()
        pc.plans = [{}, {"ends": 60, "result": {"outcome": "broke", "why": "ended in order"}}]
        d = T.broken_off(pc)
        pc.procs[0].code = -9
        pc.games.append(4242)
        d["slots"]["C"]["job"]["games"] = [[4242, 7]] if known else []
        n = pc.night(slots=d["slots"], stopping="cleared up")
        n.take_up()
        n.run()
        r = T.rows(pc)
        assert len(pc.procs) == (2 if known else 1) and T.KILLED == [] and pc.games == [4242], (known, r)
        assert known or "can't tell for its own" in r[0]["why"], r


@test("the log that can't be written does not stop the night; the clock is read anew for each slot; A and a are one name on Windows")
@T.with_pc(2)
def _(pc):
    class Deaf:
        def write(self, _s):
            raise OSError("no space left")
        flush = write
    a, b = pc.slots
    a["jobs"], b["jobs"] = [T.long()], [T.long()]
    pc.plans = [OK, OK]
    with contextlib.redirect_stdout(Deaf()):
        assert pc.night().run() == 0
    assert [x["outcome"] for x in T.rows(pc)] == ["done", "done"]
    pc.procs.clear()
    n = pc.night(hours=1, stagger_s=0)
    n.slots[0].start = lambda now, **k: (setattr(pc, "now", pc.now + 3500), n.slots[0].d.update(next=1))      # (a save hashed for an hour)
    n.run()
    assert [x["outcome"] for x in T.rows(pc)] == ["not run"] and pc.procs == [], T.rows(pc)
    a["name"], b["name"] = "A", "a"
    assert any("a name of its own" in w for w in Q.check_plan(pc.plan()))


@test("a command that ended while the queue was taken up again is not called broken")
@T.with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [{"kind": "command", "command": ["x"]}]
    n = pc.night()
    row = n.slots[0].row({"i": 0, "kind": "command", "dir": str(pc.dir), "started": pc.now}, None)
    assert row["outcome"] == "void" and "nobody saw" in row["why"], row


@test("the time is up: no play is no success, an unfinished drill neither, a fallen fort is a fallen fort")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        x = NLT.play({"told": lambda self: None}, tmp, until=time.time() - 1, years=None)
        assert x.over()[0] == "void"
        x.last = 5
        assert x.over() == ("done", "its time was up")
        x.drill = type("D", (), {"finished": False, "rows": []})()
        assert x.over() == ("void", "its time was up, the drill is not over")
        x.s.told = lambda: "the fort has fallen"
        assert x.over()[0] == "fell"


@test("a copy whose last save failed says so, and one whose keeper lives on is not closed under it; the rehearsal takes neither for well")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "run.json").write_text("{}")
        shut = []

        def stuck(self, *_a):
            raise RuntimeError("a keeper is still at work")

        def unsaved(self):
            self.info.update(save_ok=False, last_save="none within 10 minutes")
        r = NLT.play({"real": False, "save_or_keep": unsaved, "close": lambda self: shut.append(1) or self.info.update(game_closed=True)}, tmp).run()
        assert r["outcome"] == "done" and shut and "its last save failed" in str(r["trouble"]), r
        shut.clear()
        r = NLT.play({"real": False, "stop_keeper": stuck, "close": lambda self: shut.append(1)}, tmp).run()
        assert shut == [] and r["game_closed"] is False, r
    st = {**H.fresh([], 60), "ended_in_order": True}
    good = {"outcome": "done", "game_closed": True, "save_ok": True}
    assert H.judged({**st, "long": good})[0] == "well"
    for bad in ({"save_ok": False}, {"game_closed": False}, {"outcome": "void"}):
        assert H.judged({**st, "long": {**good, **bad}})[0] == "wrong", bad
    assert NL.Common.real is False


@test("the rehearsal: no long run is planned into a time the queue starts none in, and none is asked for again and again")
def _():
    p = {"slot": "s", "game": "g", "save": "x", "out": Path("o")}
    for minutes in (12, 20, 26, 40, 60, 90):
        st = H.fresh(["goblins"], minutes)
        jobs = H.plan_of(st, p)["slots"][0]["jobs"]
        g = int(jobs[0]["args"][jobs[0]["args"].index("--minutes") + 1])
        assert g >= 12 and (len(jobs) == 1 or minutes - g >= H.LONG_MIN or minutes < 38), (minutes, g, jobs)
    st = {**H.fresh(["goblins"], 60), "told": {"goblins": {"outcome": "pass"}}, "used": 40}
    assert H.finished(st) and H.judged({**st, "ended_in_order": True})[0] == "open"
    assert not H.finished({**st, "used": 30}) and H.LONG_MIN * 60 > Q.SHORT_S + Q.END_BEFORE_S


def fort(label, **more):
    return {"label": label, "errors": {}, "failed_steps": {}, "deaths": [], "effects": {}, "rules": {}, "same": [], "toggles": [], "overdue": {}, "orders": {},
            "missions": {}, "packages": {}, "measures": [], "off": [], "ledger": True, "years": 1.0, "rows": 1, "versions": [], **more}


@test("the morning page: the same sum whichever fort is read first; a package switched in the middle stands on neither side")
def _():
    good = fort("A", effects={"x": {"dig": {"what": "w", "class": "works", "seen": 10}}})
    bad = fort("B", effects={"x": {"dig": {"what": "w", "class": "works", "never": 1}}})
    one, two = R.findings([good, bad]), R.findings([bad, good])
    assert one == two and "came true 10 times, 1 never" in one[0]["text"] and R.findings([good]) == [], (one, two)
    reg = {"file": "x", "package": "9", "title": "t", "done": "d", "switches": ["s_on"], "base": False, "effects": [], "measures": [{"name": "m", "good": ">= 1", "over": "last"}]}
    m = lambda v: [{"file": "x", "name": "m", "days": [[v, 5, 5]]}]      # noqa: E731
    fs = [fort("on", packages={"x": {"on": True}}, measures=m(4)), fort("off", packages={"x": {"on": False}}, measures=m(1)),
          fort("both", packages={"x": {"on": False, "changed": True}}, measures=m(90), deaths=[{}] * 9)]
    q = R.packages(fs, [reg])[0]
    assert q["off"] == ["off"] and q["mixed"] == ["both"] and q["measures"][0]["pure"] == {"on": 4} and q["deaths_on"] == 0, q


@test("the morning page finds a night's settings: a fort's by its folder's name, a copy's own list, else its slot's")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        slot = Path(tmp) / "DF-AI-B"
        run = slot / "logs" / "scenario-runs" / "scn-1"
        for base in (slot / "logs", run):
            (base / "forts" / "f-7").mkdir(parents=True)
            (base / "forts" / "f-7" / "journal.jsonl").write_text('{"kind": "x"}\n')
        (slot / "config.json").write_text('{"switches_off": ["a_on"]}')
        f = [morning_read.read_fort(morning_read.find_forts(x)[0]) for x in (slot / "logs", run)]
        assert (f[0]["label"], f[0]["off"], f[1]["label"], f[1]["off"]) == ("DF-AI-B", ["a_on"], "scn-1", ["a_on"]), f
        (run / "bench-config.json").write_text(json.dumps({"config": {"switches_off": []}}))
        assert morning_read.read_fort(morning_read.find_forts(run)[0])["off"] == []


if __name__ == "__main__":
    finish()
