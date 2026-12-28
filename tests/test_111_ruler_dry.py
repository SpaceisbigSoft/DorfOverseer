"""(0.111, 4.6) A dry first night: the real loop, queue, child process, purse and morning page; only the model is made up
(brain/ruler_dry.py). And the cap: hard, over midnight too.

    python tests/test_111_ruler_dry.py [--show]
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from harness import RESULTS, ROOT, finish, test
import harness
_all, harness._SHARD = harness._SHARD, (999_998, 999_999)      # (their helpers, not their tests again)
import test_1093_rulernight as night
import test_109_rulerbench as bench
harness._SHARD = _all
import ruler_ask
import ruler_call
import ruler_card
import ruler_dry as dry
import ruler_loop as L
import ruler_night as N
import ruler_purse as purse
import ruler_turn as turn

RESULTS.clear()
HOUR = 3600
CFG = {"pc_token_cap": 150_000, "ruler_day_share": 0.9, "ruler_window_h": 20, "ruler_margin": 3}


class Road:
    """ruler_call itself, its tickets counted."""

    def __init__(self, _reply=None):
        self.asked = []

    def start(self, kind, front, message, model, cfg, command=None):
        self.asked.append(kind)
        return ruler_call.start(kind, front, message, model, cfg, command=command)

    poll, kill = staticmethod(ruler_call.poll), staticmethod(ruler_call.kill)

    def orphans(self, _d):
        pass


def dark(tmp, cases, days, used=9000, extra=None, **cfg):
    """A night of the made-up fort with the real road to a made-up model. Returns the page, the world, the calls."""
    folder = Path(tmp) / "dry"
    folder.mkdir()
    (folder / dry.SCRIPT_FILE).write_text(json.dumps({"cases": list(cases), "used": used}))
    real = night.live

    def live(w, model, where, **kw):
        out = real(w, model, where, **{**kw, "ruler_council_days": 1, "ruler_call_dir": str(Path(tmp) / "queue"), **cfg})
        ruler_ask.COMMAND = [sys.executable, str(ROOT / "brain" / "ruler_dry.py"), str(folder)]
        return out
    with patch.object(night, "live", live), patch.object(night, "Model", Road), \
            patch.object(L, "council_due", lambda book, *_a: not book["leases"] and not book["agenda"]):
        logs, w, road = night.play(Path(tmp), None, days, extra=extra)
    calls = [json.loads(x) for x in (folder / dry.CALLS_FILE).read_text().splitlines()]
    return "\n".join(N.after(logs)), w, calls, logs


@test("every broken answer in a row: the fort plays on, nothing of them reaches the book, each is told in plain words")
def _():
    broken = ("cut", "prose", "refusal", "foreign", "wrong_kind", "empty", "crash", "gone", "unsigned")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        text, w, calls, logs = dark(tmp, ("good", *broken, "fenced", "talk"), 130)
        assert [c["case"] for c in calls[:12]] == ["good", *broken, "fenced", "talk"], ([c["case"] for c in calls], w.log[-3:])
        said = w.what("answer", "no_answer")
        bad = said[1:10]
        assert [x["what"] for x in bad] == ["answer"] * 6 + ["no_answer"] * 3, bad
        assert [x["used"] for x in bad[:6]] == [False] * 6, bad
        assert all(x["problems"] for x in bad[:6]), bad
        # (the foreign answer's palace, its conquest, its killing decree and its lease 99: none of them anywhere)
        whole = json.dumps(w.book) + json.dumps([x for _t, x in w.log if x["what"] != "answer"])
        assert not any(k in whole for k in ("palace", "Palace", "conquer", "kill:7")), whole
        assert w.slowest < 0.6, w.slowest      # (0.31 on 32 workers at once)
        assert w.book["ledger"] and any(r["name"].startswith("Dry Hall") for r in w.book["ledger"]), w.book
        for words in ("answer(s) could not be used", "service was overloaded just then", "Claude on this PC is not signed in", "the program that asks the AI broke off", "it broke off in the middle", "it was no answer in the form asked for",
                      "it chose what was not offered", "off its menu or badly formed"):
            assert words in text, (words, text)
        if "--show" in sys.argv:
            print(text)


@test("a model that only fails: a plain charter of the script's, no work, no decree, no step; the page says no answer could be used")
def _():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        text, w, calls, _logs = dark(tmp, ("unsigned", "gone", "crash", "prose", "refusal", "cut") * 6, 26)
        assert len(calls) >= 6 and not w.what("opened", "council") and [x["by"] for x in w.what("founded")] == ["script"], w.log
        assert "NO ANSWER OF THE AI CAME" in text or "could not be used" in text, text
        assert not w.have["temple"] and "0 promise(s) ended" in text, text


@test("late: an answer past its time is dropped, its child ended, and what it may have cost is counted")
def _():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        text, w, calls, _logs = dark(tmp, ("good", "late", "good"), 12, ruler_call_s=2)
        got = [x.get("why") for x in w.what("no_answer")]
        assert got[:1] == ["timeout"] and "the AI did not answer in time" in text, (got, text)
        assert "charged their estimate" in text, text


@test("the cap reached in the middle: no call after it, the lease and the fort go on, the page says so and that it held")
def _():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        text, w, calls, logs = dark(tmp, ("good",), 420, used=20_000)
        spent = 20_000 * len(calls)
        assert 100_000 <= spent <= 135_000, (spent, len(calls))
        assert w.what("no_answer")[-1]["why"] in ("daily budget", "night budget")
        last = [t for t, x in w.log if x["what"] == "answer"][-1]
        assert any(t > last and x["what"] in ("opened", "closed") for t, x in w.log) or w.book["leases"], w.log[-5:]
        assert "- YES the tokens stayed under the cap" in text and "token budget is used up" in text, text
        card = json.loads((logs / ruler_card.FILE).read_text())
        assert "token budget is used up" in card["trouble"], card
        assert "The fort goes on without it" in ruler_card.section(card), card


@test("a limit rests the ruler five hours, extra usage 28 days: one call each, told in words, no second")
def _():
    for case, words in (("limit", "the subscription's limit is reached"), ("overage", "Claude would have charged extra usage")):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            text, w, calls, _logs = dark(tmp, ("good", case), 60)
            assert [c["case"] for c in calls] == ["good", case] and words in text, (calls, text)
            assert "The purse rests until" in text, text


@test("the made-up model reads the very page: its answers pass the real check without one problem, in each shape")
def _():
    menu = [{"id": "hall:temple", "kind": "temple", "title": "A new temple", "measure": "temples", "now_value": 1, "target": 2, "deadline_days": 100,
             "cost": {"labour": 2, "stone": 20, "wood": 5, "days": 90}, "params": {"size": ["shrine", "grand"]}, "why_now": "one temple", "blockers": [],
             "levers": ["place:ruler"], "stop_if": [], "repeat": True, "past": {}}]
    offers = [{"id": "name_hall:4", "kind": "name_hall", "title": "Name the tavern", "params": "name"}]
    page = turn.council_message({"ambition": ["x"]}, {}, {"date": "today"}, menu, offers, {}, 1200)
    for case in ("good", "fenced", "talk"):
        answer, problems = turn.check_council(dry.reply(case, "council", page, 0)["text"], menu, offers, {}, 1200, {})
        assert answer and not problems and answer["agenda"][0]["row"] == "hall:temple" and answer["decrees"], (case, problems)
    facts = {"row_kinds": ["temple", "jail"], "grammar": {"shape": ["round"], "stone": ["dark"], "motif": ["wave"], "spacing": ["even"]}}
    page = turn.founding_message(facts, [], [])
    for case in ("good", "fenced", "talk"):
        answer, problems = turn.check_founding(dry.reply(case, "founding", page, 0)["text"], facts, {})
        assert answer and not problems, (case, problems)
    for case in ("cut", "prose", "refusal", "foreign", "wrong_kind", "empty"):
        assert turn.check_founding(dry.reply(case, "founding", page, 0)["text"], facts, {})[0] is None, case


@test("the cap is one for a night over midnight (before: two days' worth); the day after there is room again; off: as before")
def _():
    start = datetime(2026, 12, 26, 21).timestamp()
    for cfg, most in ((CFG, 135_000), ({k: v for k, v in CFG.items() if k in ("pc_token_cap", "ruler_day_share")}, 270_000)):
        with tempfile.TemporaryDirectory() as tmp:
            spent = 0
            for i in range(66):                                                  # a call every ten minutes, ten hours
                now = start + i * 600
                got = purse.ask(tmp, "F", "council", 3000, now, cfg)
                if got["ok"]:
                    purse.done(tmp, got["ticket"], 9000, now + 30, "ok")
                    spent += 9000
            assert spent == most, (spent, most)
            if cfg is CFG:
                assert got["why"] == "night budget" and purse.today(tmp, now)["left"] == 0, (got, purse.today(tmp, now))
                assert purse.ask(tmp, "F", "council", 3000, start + 21 * HOUR, cfg)["ok"] is True


@test("a call reserves what calls really cost: none is let in that would end over the cap; an answer without a count is charged so too")
def _():
    now = datetime(2026, 12, 26, 12).timestamp()
    for used in (9_000, 20_000, 31_000):
        with tempfile.TemporaryDirectory() as tmp:
            spent = n = 0
            while (got := purse.ask(tmp, "F", "council", 4000, now + n, CFG))["ok"]:
                purse.done(tmp, got["ticket"], used, now + n, "ok")
                spent, n = spent + used, n + 1
            assert spent <= 135_000 and spent > 135_000 - 2 * used, (used, spent)
    with tempfile.TemporaryDirectory() as tmp:
        got = purse.ask(tmp, "F", "council", 4000, now, CFG)
        purse.done(tmp, got["ticket"], 0, now, "error")
        assert purse.today(tmp, now)["used"] == 12_000


@test("the evening's check knows the night's cap, and what the last hours took of it")
def _():
    evening = datetime.now().replace(hour=22, minute=0, second=0, microsecond=0).timestamp()
    with night.forts() as root:
        where = N.purse_dir(json.loads((root / "config.json").read_text()), root)
        got = purse.ask(where, "DF-AI-F", "council", 4000, evening - HOUR, CFG)
        purse.done(where, got["ticket"], 100_000, evening - HOUR, "ok")
        with patch.object(N, "signed_in", lambda: ""), patch.object(N, "auth_status", lambda: None):
            _go, lines = N.before(root, 9, "", evening)
            text = "\n".join(lines)
            assert "at most 135,000 tokens in any 20 hours" in text and "35,000 of 135,000 tokens left" in text, text
            _go, lines = N.before(root, 9, "", evening + 5 * HOUR)                  # (after midnight: a new day, the same night)
            assert "35,000 of 135,000 tokens left" in "\n".join(lines), lines
    assert N.most_in({"recent": [[0, 5], [HOUR, 7], [30 * HOUR, 9]]}, 20) == 12


@test("the bench's dry night: its own process, purse and calls, every case tried, the cap reached and held; judged a pass")
def _():
    with bench.slot("ruler_dry", {"strategist_backend": "api"}) as (s, _cfg):
        s.ruler_settings()
        # (sixty real seconds between two tries, and one between two looks at the clock, are too long for a test)
        code = bench.FORT.replace("import ruler_loop as L", "import ruler_loop as L\nL.AGAIN_OTHER_S = 0.05\nL.AGAIN_S = dict.fromkeys(L.AGAIN_S, 0.05)") \
            .replace("if call_s < 100:", "for _ in range(400):\n        j = L.LIVE['job']\n        if j is None or j.result is not None: break\n        time.sleep(0.01)\n    if False:")
        with patch.object(bench, "FORT", code):
            out, err = bench.fort(s, 420).communicate(timeout=200)
        assert "Traceback" not in err, err
        ev = s.ruler()
        d = ev["dry"]
        assert set(d["cases"]) >= set(dry.SCRIPT) and d["budget"] and 0 < d["spent"] <= d["ceiling"] == 135_000, d
        got = bench.judged("ruler_dry", ev)
        assert got[0] == "pass", got
        assert bench.judged("ruler_dry", {**ev, "dry": {**d, "spent": 140_000}})[0] == "fail"
        assert bench.judged("ruler_dry", {**ev, "dry": {**d, "budget": 0}})[0] == "void"
        assert bench.judged("ruler_dry", {**ev, "dry": {**d, "told": 1}})[0] == "fail"
        assert not [p for p in s.slot.rglob("tokens-today.json") if s.rundir not in p.parents]
    assert not bench.SRU.spends("ruler_dry")


if __name__ == "__main__":
    finish()
