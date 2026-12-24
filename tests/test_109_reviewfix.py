"""What two outside reviews found in the ruler's joining and card (0.109, 23 Dec): each case failed before.

    python tests/test_109_reviewfix.py
"""

from __future__ import annotations

import json
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from harness import test, finish
from ruler_fake import CHARTER, DAY, YEAR, Model, World, live, settle, unlive
import ruler_ask
import ruler_call
import ruler_lease
import ruler_loop as L
import ruler_purse
from planner_core import PLANNER_CONFIG, Proposal


def council(message, n=2):
    rows = [json.loads(x) for x in message.split("\nMENU\n")[1].split("\nDECREES")[0].splitlines() if x.startswith("{")]
    return json.dumps({"agenda": [{"row": r["id"], "name": "Hall", "why": "x", "params": {}} for r in rows[:n]],
                       "stance": None, "decrees": [], "close": [], "line": "", "wish": ""})


def founded(tmp, model, **cfg):
    w = live(World().install(), model, tmp, **cfg)
    w.memory.ext["ruler"] = {"charter": CHARTER, "turns": {"founding": w.now}}
    return w


def asked(w):
    """Days until a call is out: the spotlight's look, beside the cycle, takes one or more."""
    for _ in range(500):
        w.day()
        if w.book["pending"]:
            return
        time.sleep(0.01)
    raise AssertionError("no call")


def stopped():
    """The call under way ended before its folder goes."""
    job = L.LIVE["job"]
    if job is not None:
        job.stop()
        job.thread.join(10)
    unlive()


@test("a catalogue that changes the fort's own proposals in place changes only its copies")
def _():
    import sys
    w = World().install()
    try:
        w.run(2)

        def rewrites(lease, s, ctx, proposals, notes):
            proposals[0].action["type"] = "polish"
            proposals[0].priority = 99
            proposals.append(Proposal("ruler", {"type": "polish"}, "more", 90))
        sys.modules["ruler_catalog"].push = rewrites
        food = Proposal("food", {"type": "work_order"}, "hungry", 5)
        ps = [food]
        L.push(w.state(), SimpleNamespace(memory=w.memory, cfg=w.cfg, now=w.now), ps, [])
        assert ps[0] is food and food.action == {"type": "work_order"} and food.priority == 5, vars(food)
        assert len(ps) == 2 and ps[1].rule == "ruler"
    finally:
        unlive()


@test("a disk that stands still: the card is written beside the cycle, the newest one last")
def _():
    import dfhack
    with tempfile.TemporaryDirectory() as tmp:
        gate, wrote = threading.Event(), []

        def slow(path, text):
            gate.wait(5)
            wrote.append(json.loads(text)["run"])
        book = ruler_lease.book({})
        with patch.object(L, "own_cycle", lambda s: True), patch.object(dfhack, "write_atomic", slow), \
                patch.object(L, "_card_path", lambda: Path(tmp) / "ruler.json"):
            began = time.monotonic()
            for run in ("a", "b", "c"):
                L._write_card(book, {}, run, "scripted", 5)
            took = time.monotonic() - began
            thread = L._CARD["thread"]
            gate.set()
            thread.join(10)
        assert took < 2 and wrote[-1] == "c" and L._CARD == {"next": None, "thread": None}, (took, wrote)


@test("a reservation outlives its call, whatever the config says: no second call beside the first")
def _():
    def ttl(**cfg):
        return ruler_ask.purse_cfg(cfg)["ruler_flight_s"]
    assert ttl(ruler_flight_s=1, ruler_call_s=180) >= 300 and ttl(ruler_flight_s=600, ruler_call_s=900) >= 1020
    assert ttl(ruler_flight_s=600, ruler_call_s=180) == 600 and ttl() == 600 and ttl(ruler_flight_s=float("nan")) == 600
    with tempfile.TemporaryDirectory() as tmp:
        cfg = ruler_ask.purse_cfg({"ruler_flight_s": 1, "ruler_call_s": 180})
        assert ruler_purse.ask(tmp, "A", "council", 100, 1766491200.0, cfg)["ok"]
        assert ruler_purse.ask(tmp, "B", "council", 100, 1766491202.0, cfg)["why"] == "call in flight"


@test("a call given up by its waiting thread is killed too")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        model = Model(lambda kind, m: None)
        try:
            w = founded(tmp, model)
            with patch.object(ruler_call, "timeout_s", lambda cfg: -61, create=True):
                job = ruler_ask.start("council", "f", "m", "sonnet", 900, dict(w.cfg, ruler_call_s=1e-9))
                with patch.object(ruler_ask.time, "monotonic", lambda c=iter(range(0, 10 ** 9, 500)): next(c)):
                    job.thread.join(10)
            assert job.result["error"] == "timeout" and model.killed == ["1"], (job.result, model.killed)
        finally:
            unlive()


@test("the queue's lock held elsewhere: the call still ends at its limit, and nothing is left running")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        queue = Path(tmp) / "queue"
        queue.mkdir()
        with ruler_call._lock(queue / ".ruler.lock"):
            t = ruler_call.start("council", "f", "m", "sonnet", {"ruler_call_dir": queue, "ruler_call_s": 1.5},
                                 command=["/no/such/program"])
            end = time.monotonic() + 12
            while (r := ruler_call.poll(t)) is None and time.monotonic() < end:
                time.sleep(0.02)
        assert r and r["error"] == "timeout", r


@test("a watchdog that can't be started was never sent: the reservation goes back")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        w = founded(tmp, ruler_call, ruler_call_dir=str(Path(tmp) / "q"))
        try:
            with patch.object(ruler_call.subprocess, "Popen", side_effect=PermissionError("no")):
                job = ruler_ask.start("council", "f", "m", "sonnet", 900, w.cfg)
                job.thread.join(10)
            assert job.result["error"] == "could not start call", job.result
            assert ruler_purse.today(tmp, time.time())["used"] == 0
        finally:
            unlive()


@test("the owner changes the mode while a council is out: its answer is dropped, the call stopped")
def _():
    for mode in ("scripted", "frozen"):
        with tempfile.TemporaryDirectory() as tmp:
            w = founded(tmp, Model(lambda kind, m: council(m)))
            try:
                asked(w)
                settle()
                assert w.book["pending"]["kind"] == "council"
                w.cfg["ruler_mode"] = mode
                w.day()
                assert w.what("dropped")[0]["why"] == "the ruler's mode was changed" and not w.what("answer"), w.log
                assert L.LIVE["job"] is None and all(x["by"] == mode for x in w.what("council"))
            finally:
                unlive()


@test("only the rows the council was shown may be chosen")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        w = founded(tmp, Model(lambda kind, m: None))
        import sys
        cat = sys.modules["ruler_catalog"]
        menu = cat.menu
        cat.menu = lambda s, memory, cfg, now: [dict(r, id=f"{r['id']}:{i}", why_now="w" * 100)
                                                for i in range(4) for r in menu(s, memory, cfg, now)]
        try:
            asked(w)
            for _ in range(1000):
                if L.ask.CALL.asked:
                    break
                time.sleep(0.01)
            text, rows = L.ask.CALL.asked[0][1], w.book["pending"]["rows"]
            assert 0 < len(rows) < 4 * len(menu(None, None, None, None)) and all(f'"id":"{r}"' in text for r in rows), rows
        finally:
            stopped()


@test("an older save loaded: the closed leases move back with everything else")
def _():
    t = 260 * YEAR
    ext = {"ruler": {"_tick": t, "turns": {"council": t}, "ledger": [
        {"id": 1, "row": "hall:jail", "name": "C", "opened": t - 30 * DAY, "closed": t - DAY, "from": 0, "to": 2, "got": 2,
         "result": "met", "why": "", "did": 1}]}}
    b = ruler_lease.book(ext)
    now = t - 2 * YEAR
    ruler_lease.clock_back(b, now)
    assert (b["ledger"][0]["opened"], b["ledger"][0]["closed"]) == (now - 30 * DAY, now - DAY), b["ledger"]
    assert not L.council_due(b, "live", now + 60 * DAY, dict(PLANNER_CONFIG), True)


@test("an older save with a call of its own: the call under way is stopped the same cycle")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        w = founded(tmp, Model(lambda kind, m: None))
        try:
            asked(w)
            job = L.LIVE["job"]
            w.book["pending"]["ticket"] = "an older one"
            L.LIVE["again_at"] = float("inf")
            w.day()
            assert job._stop.is_set() and L.LIVE["job"] is None
        finally:
            job.thread.join(10)
            unlive()


@test("a fort that may hold no council takes no day in the spotlight from one that may")
def _():
    noon = 1766491200.0
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        assert ruler_ask.spotlight(t, "DF-AI", noon, {"obsession": "bells"}, False) == (False, {})
        assert ruler_ask.spotlight(t, "DF-AI-B", noon + 5, None, True) == (True, {"DF-AI": {"obsession": "bells"}})
        assert ruler_ask.spotlight(t, "DF-AI", noon + 9, None, False)[0] is False
        assert ruler_ask.spotlight(t, "DF-AI-B", noon + 12, None, True)[0] is True
        assert ruler_ask.spotlight(t, "DF-AI-B", noon + 20, None, False)[0] is False      # switched to the free chooser
        assert ruler_ask.spotlight(t, "DF-AI", noon + 21, None, True)[0] is True
    asked = []
    w = World().install()
    try:
        with patch.object(ruler_ask, "refresh", lambda *a: asked.append(a[3:])), patch.object(L, "CALLS", True):
            for mode in ("scripted", "live"):
                L.LIVE["spot_at"] = None
                L._look_up(w.state(), ruler_lease.book({}), w.cfg, mode)
        assert asked == [(False,), (True,)], asked
    finally:
        unlive()


@test("odd values: 0.0 in the config, a duration with a point, a long foreign run name, a strange error field")
def _():
    import dfhack
    from features import f_ruler
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "config.json"
        p.write_text(json.dumps({"ruler_max_open": 0.0, "ruler_push_max": 0.0, "ruler_call_s": 90.5}))
        with patch.object(dfhack, "CONFIG_PATH", p):
            c = f_ruler._config()
    assert type(c["ruler_max_open"]) is int and (c["ruler_max_open"], c["ruler_push_max"], c["ruler_call_s"]) == (0, 0, 90.5)
    assert type(L._days({"ruler_stance_days": 84.0}, "ruler_stance_days")) is int
    run = L.run_of({}, SimpleNamespace(fort_run="界" * 30))
    b = ruler_lease.book({"ruler": {"pending": {"ticket": "t", "kind": "council", "asked": 5, "run": run, "rows": []}}})
    assert b["pending"] and b["pending"]["run"] == run
    assert L._tick({"date": {"year": 2, "tick": 3}, "_errors": True}) == 2 * YEAR + 3
    assert L._tick({"date": {"year": 2, "tick": 3}, "_errors": {"date": "x"}}) is None


@test("suspended too long is danger, no failure of the row, even with food low that day; the owner's word stands")
def _():
    row = {"id": "hall:jail", "kind": "jail", "title": "J", "levers": ["b"], "measure": "m", "now_value": 0, "target": 2,
           "deadline_days": 90, "stop_if": ["food_low", "owner_off"]}
    for flag, result in (("food_low", "danger"), ("owner_off", "owner")):
        b = ruler_lease.book({})
        ruler_lease.open_lease(b, row, {}, 0, "live", {})
        ruler_lease.suspend(b, DAY)
        ruler_lease.step(b, {}, {flag: True}, 122 * DAY + 1, {})
        assert b["ledger"][0]["result"] == result and not b["locked"] and not b["streaks"], b["ledger"]


@test("the saga: a kept promise of a day an older save has undone is not told")
def _():
    import saga
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        s = {"date": {"year": 252, "tick": 40000}, "fort": {"name": "T"}, "dwarves": {"total": 9}}
        (d / "journal.jsonl").write_text("")
        saga.note(s, d, d / "journal.jsonl", "k")
        line = {"kind": "ruler", "what": "closed", "id": 1, "name": "Cells", "result": "met", "did": 1}
        (d / "journal.jsonl").write_text("".join(json.dumps({**line, "id": i, "date": {"year": 252, "tick": t}}) + "\n"
                                                 for i, t in ((1, 40000), (2, 40000 + DAY))), encoding="utf-8")
        saga.note(s, d, d / "journal.jsonl", "k")
        assert [r["id"].split(":")[1] for r in saga.read(d) if r["kind"] == "work"] == ["1"], saga.read(d)


@test("the page as of an hour ago: a card written since says that it can't show it")
def _():
    import dashboard_data as D
    r = D.FortReader.__new__(D.FortReader)
    r.events, r.did = [], []
    r.logs = lambda: (None, False)
    assert r.later_than({"word": 100, "ruler": {"written": 110}}, 100) and not r.later_than({"word": 100, "ruler": None}, 100)


if __name__ == "__main__":
    finish()
