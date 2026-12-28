"""(0.118v) What watches the forts must not lose what it knew, nor call a look at nothing a look.

    python tests/test_118v_supervise_unseen.py
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import dashboard_data as D  # noqa: E402
import run_digest as RD  # noqa: E402
import suggest_inbox as SI  # noqa: E402
import test_110_report_morning as TM  # noqa: E402

T0 = datetime(2026, 12, 24, 9, 0, 0)


def quietly(*argv):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return SI.main([str(a) for a in argv])


@test("an inbox that can't be read is left as it is; a torn one is set aside, not written over; none yet: a new one")
def _():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        assert SI.load(d / "none") == {"version": 1, "entries": {}}
        held = d / "held" / "suggestions.json"
        held.mkdir(parents=True)                         # (reading it raises OSError, as a file held by another program does)
        try:
            SI.load(d / "held")
            read = True
        except OSError:
            read = False
        assert not read and held.is_dir()
        (d / "suggestions.json").write_text('{"entries": {"a": {"state": "bu')
        assert SI.load(d)["entries"] == {}
        aside = list(d.glob("suggestions.broken-*.json"))
        assert len(aside) == 1 and '"bu' in aside[0].read_text() and not (d / "suggestions.json").exists()


@test("a scan that could read no fort says so with its exit code and leaves the time of the last true look")
def _():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "in").mkdir()
        (d / "in" / "suggestions.json").write_text(json.dumps({"version": 1, "entries": {}, "scanned": "2026-12-24T10:32:24"}))
        assert quietly("scan", "--fort-root", f"A={d / 'gone'}", "--inbox", d / "in") == 1
        assert SI.load(d / "in")["scanned"] == "2026-12-24T10:32:24"
        (d / "A" / "logs" / "forts" / "x#1").mkdir(parents=True)
        assert quietly("scan", "--fort-root", f"A={d / 'A'}", "--fort-root", f"B={d / 'gone'}", "--inbox", d / "in") == 0      # one is enough
        assert SI.load(d / "in")["scanned"] != "2026-12-24T10:32:24"


@test("a fort that played a year on a newer version and then rests: its entries go stale by all the forts' years; one that still runs keeps its own count")
def _():
    def go(last_look):
        e = {"key": "k", "id": "i", "detector": "flip", "forts": ["D"], "state": "open", "last_version": "0.105.150", "history": []}
        store = {"entries": {"k": e}, "watched": {"D": {"upto": last_look, "years": {"0.109.0": 1.0}},
                                                  "A": {"upto": "2026-12-24T10:00:00", "years": {"0.109.0": 12.0}}}}
        SI.close_stale(store, T0)
        return e
    rests = go("2026-12-05T10:00:00")
    assert rests["state"] == "stale" and "no longer run" in rests["why"] and "13.0" in rests["why"], rests
    assert go("2026-12-24T09:00:00")["state"] == "open"


@test("two doors of one answer, told by their number only, are two things: neither goes to and fro")
def _():
    r = {"ok": True, "doors": [{"door": 11, "state": "walled"}, {"door": 12, "state": "way_open"}]}
    subs = [json.dumps(s, sort_keys=True) for s, _st, _was in SI._result_stages(r)]
    assert len(set(subs)) == 2, subs


@test("the quiet lines of a log turned over inside the window are read, oldest first; one turned over before it is not opened")
def _():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)

        def log(name, t, what):
            (d / name).write_text(f"[{t:%Y-%m-%d %H:%M:%S}]   note: quiet rule: {what}\n", encoding="utf-8")
            os.utime(d / name, (t.timestamp(), t.timestamp()))
        log("unattended.old10.log", T0 - timedelta(days=2), "long ago")
        log("unattended.old2.log", T0 + timedelta(minutes=5), "first")
        log("unattended.old.log", T0 + timedelta(minutes=10), "second")
        log("unattended.log", T0 + timedelta(minutes=15), "third")
        got = [x for _, x in RD.quiet_lines(d / "unattended.log", T0)]
        assert [g.split(": ")[1] for g in got] == ["first", "second", "third"], got
        assert len(RD.quiet_lines(d / "unattended.log")) == 4 and RD.quiet_lines(d / "none.log") == [] == RD.quiet_lines(None)


@test("the page counts a death however many stories came after it; an older save loaded takes it back")
def _():
    with tempfile.TemporaryDirectory() as d:
        fort = Path(d) / "logs" / "forts" / "x#1"
        fort.mkdir(parents=True)

        def ev(n, **e):
            return json.dumps({"time": f"2026-12-24T09:00:{n % 60:02d}", "kind": "event", "date": {"year": 250, "tick": 1200 * n}, "event": {"year": 250, "tick": 1200 * n, **e}}) + "\n"
        births = [ev(n, kind="report", topic="birth", type="BIRTH", text=f"Urist {n} has given birth to a girl.") for n in range(2, 300)]
        (fort / "journal.jsonl").write_text(ev(1, kind="death", own_civ=True, name="Kulet", unit_id=1, cause="THIRST") + "".join(births))
        keep, D.KEEP_EVENTS = D.KEEP_EVENTS, 5
        try:
            r = D.FortReader("A", Path(d))
            got = r.read()
            assert len(got["events"]) == 5, len(got["events"])
            assert got["died"] == 1 and "Kulet" in got["deaths"][0]["text"], got["deaths"]
            with (fort / "journal.jsonl").open("a") as f:
                f.write(json.dumps({"time": "2026-12-24T10:00:00", "kind": "decision", "date": {"year": 249, "tick": 1200}, "rule": "x", "action": {"type": "x"}, "result": {"ok": True}}) + "\n")
            assert r.read()["died"] == 0
        finally:
            D.KEEP_EVENTS = keep


@test("a package whose one deed never came true is not \"met\"")
def _():
    reg = [{**TM.REG[0], "measures": []}]
    for verdicts, want in ((["never"], "not met"), (["undone"], "not met"), (["seen"], "met"), (["seen", "seen", "never"], "met")):
        with TM.run_folder("A", TM.rows_of(True, 4, verdicts)) as a:
            q = TM.R.packages(TM.morning.read_all([a])[0], reg)[0]
            assert q["verdict"] == want, (verdicts, q["verdict"])


if __name__ == "__main__":
    finish()
