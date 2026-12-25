"""(0.112, 4.6) The live night made ready: the four answers before it, what a lost sign-in, a refused model and bad answers do
in mid-night, and the morning page's new parts. No model, no token.

    python tests/test_112_ruler_night.py
"""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from harness import RESULTS, ROOT, finish, test
import harness
_all, harness._SHARD = harness._SHARD, (999_998, 999_999)      # (their helpers, not their tests again)
import test_1093_rulernight as night
import test_111_ruler_dry as dark
harness._SHARD = _all
import ruler_call
import ruler_dry as dry
import ruler_loop as L
import ruler_night as N
import ruler_page as P
import ruler_ready as R
import ruler_turn as turn

RESULTS.clear()
PLAN = [{"value": "default", "resolvedModel": "claude-opus-5-6", "displayName": "Default (recommended)", "description": "x"},
        {"value": "sonnet", "resolvedModel": "claude-sonnet-5-6", "displayName": "Sonnet", "description": "x"}]


def before(root, offered=(), **kw):
    with patch.object(N, "OFFERED", R.offered({"models": list(offered)})):
        return night.check(root, **kw)


def answers(text):
    return {x.split(":")[0].strip(): x.partition(":")[2].rpartition("h):")[2].strip() for x in text.split("\n")[1:5]}


@test("before: four answers first, in plain words; each thing out of order shows in its own line only")
def _():
    with night.forts() as root:
        go, text = before(root, PLAN)
        assert go and text.split("\n")[0].endswith("no token is spent."), text
        assert set(answers(text).values()) == {"in order"}, text
        assert "your plan offers opus and sonnet" in text, text
    for own, kw, line in (({"pc_token_cap": 250000}, {}, "Cap"), ({"ruler_hard_cap_on": False}, {}, "Cap"), ({"ruler_window_h": 5}, {}, "Cap"),
                          ({"ruler_margin": 0}, {}, "Cap"), ({"ruler_council_days": 1}, {}, "Cap"),
                          ({"strategist_backend": "api"}, {}, "Subscription only"), ({"ruler_model_council": "gpt-9"}, {}, "Model")):
        with night.forts(own) as root:
            go, text = before(root, PLAN, **kw)
            bad = [k for k, v in answers(text).items() if v == "NOT IN ORDER"]
            assert not go and len(bad) == 1 and bad[0].startswith(line), (own, text)
    with night.forts() as root:
        go, text = before(root, PLAN, why="not signed in")
        got = answers(text)
        assert not go and got["Sign-in"] == "NOT IN ORDER" and got["Subscription only"].startswith("not known until"), text
        go, text = before(root, PLAN, why=ruler_call.PAID_KEY)
        assert not go and answers(text)["Subscription only"] == "NOT IN ORDER", text
        go, text = before(root, PLAN, ends_h=4)
        assert go and "with a doubt" in answers(text)["Sign-in"], text


@test("before: the plan's own list of models, free: both missing is no night, one missing is told, no list is a doubt")
def _():
    rows = R.offered({"models": PLAN})
    assert R.models({"founding": "opus", "council": "sonnet"}, rows)[0]
    assert R.models({"founding": "claude-opus-5-6", "council": "Sonnet"}, rows)[0]
    good, bad, notes = R.models({"founding": "opus", "council": "haiku"}, rows)
    assert not good and not bad and '"haiku" (for each council)' in notes[0], notes
    good, bad, notes = R.models({"founding": "haiku", "council": "haiku"}, rows)
    assert not good and bad and "default, sonnet" in bad[0], bad
    for odd in (None, {}, {"models": 3}, {"models": [None, {"value": 4}]}):
        assert R.offered(odd) == []
    with night.forts() as root:
        go, text = before(root)
        assert go and "with a doubt" in answers(text)["Model"], text


@test("before: the handshake that asks who pays brings the list of models; nothing is sent")
def _():
    seen = []
    m = night.sdk({"subscriptionType": "Claude Max", "apiProvider": "firstParty"}, seen)
    old = m.ClaudeSDKClient.get_server_info

    async def info(self):
        return {**await old(self), "models": PLAN}
    m.ClaudeSDKClient.get_server_info = info
    with patch.dict(sys.modules, {"claude_agent_sdk": m}):
        assert N.signed_in() == "" and [r["value"] for r in N.OFFERED] == ["default", "sonnet"] and not seen
    with patch.dict(sys.modules, {"claude_agent_sdk": None}):
        assert N.signed_in() and N.OFFERED == []


@test("before: what the ruler could begin, by the fort's newest report and memory, which are only read; nothing to begin is said")
def _():
    raw = json.loads(gzip.open(ROOT / "tests/fixtures/f110/states/a-y254-winter.json.gz").read())
    with tempfile.TemporaryDirectory() as tmp:
        fort = Path(tmp) / "logs" / "forts" / "c"
        (fort / "states").mkdir(parents=True)
        (fort / "states" / "254-winter.json").write_text(json.dumps(raw.get("state", raw)))
        (fort / "states" / "253-winter.json").write_text("{}")
        assert R.menu(Path(tmp)) == ([], [])
        (fort / "memory.json").write_text(json.dumps({"kinds": {}}))
        was = {p: p.stat().st_mtime_ns for p in Path(tmp).rglob("*")}
        good, notes = R.menu(Path(tmp))
        assert good and "in the report of 254-winter" in good[0] and "A new temple" in good[0], (good, notes)
        assert "Bolts" not in good[0], good                      # (its logs are the moods': select() would hold the order)
        assert was == {p: p.stat().st_mtime_ns for p in Path(tmp).rglob("*")}
        (fort / "states" / "254-winter.json").write_text("{")
        assert "could not be looked at" in R.menu(Path(tmp))[1][0]


def _job(model):
    return SimpleNamespace(model=model)


@test("the sign-in lost in mid-night: looked at every half hour, all night, however often it failed; off: as before")
def _():
    L.reset()
    L.LIVE["bad"] = 40
    assert L._wait_s("not signed in", _job("sonnet"), {}) == 1800
    assert L._wait_s("not signed in", _job("sonnet"), {"ruler_patient_on": False}) == 600 * 32
    assert L._wait_s("timeout", _job("sonnet"), {}) == 600 * 32 and L._wait_s(ruler_call.PAID_KEY, _job("sonnet"), {}) == 86400


@test("a model that is gone: the other one is asked within a minute and for the rest of the night; both gone: later and later")
def _():
    cfg = {"ruler_model_council": "sonnet", "ruler_model_founding": "opus"}
    L.reset()
    assert L._model("sonnet", cfg) == "sonnet"
    assert L._wait_s(L.REFUSED, _job("sonnet"), cfg) == 60 and L._model("sonnet", cfg) == "opus" and L._model("opus", cfg) == "opus"
    L.LIVE["bad"] = 2
    assert L._wait_s(L.REFUSED, _job("opus"), cfg) == 2400 and L._model("sonnet", cfg) == "sonnet"
    assert L._model("sonnet", {**cfg, "ruler_patient_on": False}) == "sonnet"
    L.reset()
    assert L.LIVE["refused"] == []

    def reply(kind, message):
        return night.agenda(kind, message)
    asked = []

    class Gone(night.Model):
        def start(self, kind, front, message, model, cfg, command=None):
            asked.append((kind, model))
            t = super().start(kind, front, message, model, cfg, command)
            if model == "sonnet":
                self.open[t] = {"text": "", "used": 0, "error": "the model was refused", "limit": False}
            return t
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, patch.object(night, "Model", Gone):
        logs, w, _m = night.play(Path(tmp), reply, 60)
        text = "\n".join(N.after(logs))
    assert asked.count(("council", "sonnet")) == 1 and ("council", "opus") in asked, asked
    assert w.book["ledger"] and "does not offer the model" in text and "opus answered" in text, text


@test("two calls that never came through and one bad answer are not three bad answers: the council is still held")
def _():
    for patient, held in ((True, False), (False, True)):
        L.reset()
        book, now = {"pending": None, "turns": {}}, 5000
        for r in ({"error": "timeout"}, {"error": "timeout"}, {"error": None, "text": "nonsense", "used": 5}):
            L.LIVE["job"] = SimpleNamespace(id="t", result={"text": "", "used": 0, "limit": False, **r}, model="x", stop=lambda: None)
            book["pending"] = {"ticket": "t", "kind": "founding", "asked": now, "run": "r", "rows": []}
            L._harvest(book, None, None, {}, None, {"ruler_patient_on": patient}, now, "r", "live", [])
        assert ("founding" in book["turns"]) is held, (patient, book)
    L.reset()


@test("dry: the sign-in that ends and never comes back, a refused model, a broken taboo: told, nothing carried out, the taboo stands")
def _():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        text, w, calls, logs = dark.dark(tmp, ("good", "refused_model", "foreign", "empty", "taboo", *["unsigned"] * 90), 120)
        assert [c["case"] for c in calls[:5]] == ["good", "refused_model", "foreign", "empty", "taboo"], calls
        assert "SILENT SINCE" in text and "not signed in" in text.split("SILENT SINCE")[1].split("\n")[0], text
        assert "0 of them sent" in text, text                    # (nothing was sent without a sign-in: nothing was paid)
        assert "a word it added is nothing it may set" in text and 'it wrote: "taboo"' in text, text
        assert "whole answer(s) (it wrote:" in text and "ITS COUNCILS\n- " in text, text
        assert w.book["charter"]["taboo"] in turn.TABOOS and "nothing is forbidden" not in json.dumps(w.book), w.book
        rows = [json.loads(x) for p in logs.glob("forts/*/ruler-log.jsonl") for x in p.read_text().splitlines()]
        assert all("words" in r for r in rows if r["event"] == "answer")
        assert not any("words" in x for _t, x in w.log if x["what"] == "answer"), "the journal needs no copy"
        if "--show" in sys.argv:
            print(text)
    facts = {"row_kinds": ["temple"], "grammar": {"shape": ["round"], "stone": ["dark"], "motif": ["wave"], "spacing": ["even"]}}
    page = turn.founding_message(facts, [], [])
    assert turn.check_founding(dry.reply("taboo", "founding", page, 0)["text"], facts, {})[0] is None


@test("the page: what was refused, each with what he had asked for; an odd line breaks nothing")
def _():
    said = {"agenda": [{"row": "hall:palace", "name": "Palace", "why": "x", "params": {}}], "stance": "conquer", "decrees": [], "close": [7], "line": "", "wish": ""}
    menu = [{"id": "hall:temple", "params": {}}]
    answer, problems = turn.check_council(json.dumps(said), menu, [], {}, 1200, {})
    log = [{"event": "answer", "of": "council", "used": True, "problems": problems, "words": json.dumps(said)}]
    text = "\n".join(P.refused(log))
    for words in ('a work was not on offer: 1 time(s) (it wrote: "hall:palace")', '(it wrote: "conquer")', 'closing a work is no work under way: 1 time(s) (it wrote: "7")'):
        assert words in text, (words, text)
    assert P.refused([{"event": "answer", "used": True, "problems": []}])[0].startswith("Nothing")
    assert P.refused([{"event": "answer", "problems": ["", "x[", 3], "words": "["}, {}]) and P.silence([{}]) == "" and P.councils([{}]) == []
    assert P.silence([{"event": "no_answer", "why": "call in flight"}]) == ""


if __name__ == "__main__":
    finish()
