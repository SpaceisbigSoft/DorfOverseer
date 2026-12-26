"""(0.114, nightready) A night with six forts: the network gone (nothing charged, asked again soon, the big model still founds),
two forts asking at once, a full disk, and docs/night-check.md names only files that are there. No model, no token.

    python tests/test_114_nightready_night.py
"""

from __future__ import annotations

import errno
import json
import os
import re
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
harness._SHARD = _all
import dfhack
import overseer
import ruler_ask
import tokens
import ruler_call
import ruler_card
import ruler_loop as L
import ruler_purse

RESULTS.clear()
CFG = {"pc_token_cap": 150_000, "ruler_day_share": 0.9, "ruler_window_h": 20, "ruler_margin": 3}
OFF = {"text": "", "used": 0, "error": ruler_call.NO_NET, "limit": False}


@test("the look before a call: no line in two tries is no network; one that opens is; behind a proxy it can't be told")
def _():
    asked, shut = [], []

    def gone(where, timeout):
        asked.append(where)
        raise OSError(errno.ENETUNREACH, "no way there")

    def there(where, timeout):
        return SimpleNamespace(close=lambda: shut.append(where))
    assert ruler_call.reachable(gone, {}) is False and asked == [("api.anthropic.com", 443)] * 2
    assert ruler_call.reachable(there, {}) is True and len(shut) == 1
    assert ruler_call.reachable(gone, {"HTTPS_PROXY": "http://x:1"}) is True and len(asked) == 2
    with patch.object(ruler_call, "reachable", lambda: False), patch.dict(sys.modules, {"backends": None}):
        assert ruler_call._subscription({"model": "opus", "front": "", "message": ""}) == OFF, "no backend is touched"
        assert ruler_call._subscription({"look": False, "model": "x"})["error"] == "backend unavailable"
    for said in ("API Error: Unable to connect to API (ECONNRESET)", "Connection dropped (ECONNRESET)", "No internet route (ENETUNREACH)"):
        assert ruler_call._kind_of(RuntimeError(said)) == "the connection failed"
    assert ruler_card.trouble_words(ruler_call.NO_NET) and "failed (" not in ruler_card.trouble_words("the connection failed")


@test("the real road without a network: the child looks, sends nothing, and the purse has its whole room again")
def _():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        script = Path(tmp) / "ruler_call.py"
        text = (ROOT / "brain" / "ruler_call.py").read_text(encoding="utf-8")
        assert 'HOST = "api.anthropic.com"' in text
        script.write_text(text.replace('HOST = "api.anthropic.com"', 'HOST = "no-such-host.invalid"'), encoding="utf-8")
        (Path(tmp) / "backends.py").write_text("raise SystemExit('a call went out')\n")
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
        cfg = {"ruler_mode": "live", "ruler_dir": str(Path(tmp) / "purse"), "ruler_call_dir": str(Path(tmp) / "queue"), "ruler_call_s": 60}
        with patch.object(ruler_call, "_SCRIPT", script), patch.dict(os.environ, env, clear=True), \
                patch.object(tokens, "DAY_FILE", Path(tmp) / "purse" / "t.json"), patch.object(ruler_ask, "COMMAND", None), patch.object(ruler_ask, "CALL", ruler_call), \
                patch.object(dfhack, "read_config", lambda path=None: {"pc_token_cap": 150_000}):
            job = ruler_ask.start("council", "front", "message", "sonnet", 4000, cfg)
            job.thread.join(90)
        assert job.result and job.result["error"] == ruler_call.NO_NET, job.result
        got = ruler_purse.today(Path(tmp) / "purse", time.time())
        assert got["used"] == 0 and got["calls"] == 0, got


@test("the network gone for hours: every ten minutes, never longer, no failure of the AI's; back again: the big model founds")
def _():
    L.reset()
    L.LIVE["bad"] = 5
    assert L._wait_s(ruler_call.NO_NET, SimpleNamespace(model="opus"), {}) == 600
    n = []

    def reply(kind, message):
        n.append(kind)
        return OFF if len(n) <= 12 else night.agenda(kind, message)
    seen = []

    class Model(night.Model):
        def start(self, kind, front, message, model, cfg, command=None):
            seen.append((kind, model, L.LIVE["bad"]))
            return super().start(kind, front, message, model, cfg, command)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, patch.object(night, "Model", Model):
        _logs, w, _m = night.play(Path(tmp), reply, 60)
        book = ruler_purse._read(Path(tmp) / night.HOME / "purse" / ruler_purse.BOOK_NAME)[0]
    assert seen[:13] == [("founding", "opus", 0)] * 13, seen[:15]
    assert sum(d["calls"] for d in book["days"].values()) == len(n) - 12, book
    assert w.book["ledger"] or w.book["leases"], "the ruler is at work again"


@test("two forts ask at once: the second is told to wait a minute, no trouble and no failure, and then has its turn")
def _():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        now = 1_800_000_000
        a = ruler_purse.ask(tmp, "DF-AI-B", "council", 4000, now, CFG)
        b = ruler_purse.ask(tmp, "DF-AI-F", "council", 4000, now + 1, CFG)
        assert a["ok"] and not b["ok"] and b["why"] == "call in flight", b
        L.reset()
        book = {"pending": {"ticket": "t", "kind": "council", "asked": 5000, "run": "r", "rows": []}, "turns": {}}
        L.LIVE["job"] = SimpleNamespace(id="t", result={"denied": b["why"]}, model="sonnet", stop=lambda: None)
        before = time.monotonic()
        L._harvest(book, None, None, {}, None, {}, 5000, "r", "live", [])
        assert L.LIVE["bad"] == 0 and L.LIVE["trouble"] == "" and 55 < L.LIVE["again_at"] - before < 65, L.LIVE
        ruler_purse.done(tmp, a["ticket"], 9000, now + 20, "ok")
        assert ruler_purse.ask(tmp, "DF-AI-F", "council", 4000, now + 61, CFG)["ok"]
    L.reset()


@test("a full disk: the heartbeat's time still moves (the keeper would end a healthy overseer); a file not written keeps its old text; the purse asks nothing")
def _():
    full = OSError(errno.ENOSPC, "No space left on device")
    with tempfile.TemporaryDirectory() as tmp:
        beat = Path(tmp) / "heartbeat"

        def no_room(*_a, **_k):
            raise full
        with patch.object(overseer, "HEARTBEAT", beat), patch.object(overseer, "LOG_DIR", Path(tmp)), \
                patch.object(Path, "write_text", no_room):
            overseer.heartbeat()
            assert beat.exists(), "a keeper takes the old one away before each start"
            os.utime(beat, (1000, 1000))
            overseer.heartbeat()
            assert time.time() - beat.stat().st_mtime < 60
        f = Path(tmp) / "last-fort.json"
        f.write_text("whole")
        with patch.object(dfhack.os, "fsync", lambda _n: None), patch.object(dfhack, "open", create=True) as opened:
            opened.return_value.__enter__.return_value.write.side_effect = full
            opened.return_value.__exit__.return_value = False
            try:
                dfhack.write_atomic(f, "new", sure=True)
                raise AssertionError("it must say so")
            except OSError as e:
                assert e.errno == errno.ENOSPC
        assert f.read_text() == "whole"
        with patch.object(ruler_purse, "_atomic_write", no_room):
            got = ruler_purse.ask(Path(tmp) / "purse", "DF-AI-F", "council", 10, 1_800_000_000, CFG)
        assert not got["ok"] and got["why"] == "purse unavailable"


@test("docs/night-check.md: every launcher and script it names is there, and it names no version that would grow old")
def _():
    text = (ROOT / "docs" / "night-check.md").read_text(encoding="utf-8")
    names = set(re.findall(r"C:\\Users\\skulr\\Documents\\([A-Z][^\\`'\"\n]*?\.bat)", text))
    assert {"Start keepers.bat", "Start keeper F.bat"} <= names, names
    for n in names:
        assert (ROOT / "tools" / "launch" / n).is_file(), n
    for n in re.findall(r"brain\\(\w+\.py)", text):
        assert (ROOT / "brain" / n).is_file(), n
    assert not re.search(r"\b0\.1\d\d\.\d", text), "the version is asked for, not written"
    for words in ("extra usage", '"ruler_mode": "off"', "forts-on.txt", "150000"):
        assert words in text, words
    overnight = (ROOT / "docs" / "overnight.md").read_text(encoding="utf-8")
    for head in re.findall(r'"(\d\. [^"]+)" in `overnight\.md`', text):
        assert f"## {head}" in overnight, head


if __name__ == "__main__":
    finish()
