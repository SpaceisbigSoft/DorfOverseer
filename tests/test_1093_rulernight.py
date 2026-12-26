"""brain/ruler_night.py: the check before the ruler's first live night, and the page after it. The logs are written by the
real writers (ruler_loop, ruler_ask, ruler_purse, memstore) with a made-up model; no call is made.

    python tests/test_1093_rulernight.py
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from harness import test, finish, ROOT
from ruler_fake import CHARTER, DAY, YEAR, Model, World, live, settle, unlive
import dfhack
import memstore
import overseer_cycle
import ruler_ask
import ruler_call
import ruler_card
import ruler_loop as L
import ruler_night as N
import ruler_purse
import ruler_turn
import tokens
from tokens import TokenBank

ruler_turn._COUNCIL_LIMIT = 9000        # (0.117: only an order that stood on the page is taken; the made-up menu of 19 rows crowds them out at 4,000)

GOOD = {"ruler_mode": "live", "strategist_backend": "subscription", "pc_token_cap": 150000, "ruler_works_rows": 0}
HOME = "Claude Project Logs"                  # (a path with spaces, as on the owner's PC)


@contextlib.contextmanager
def forts(cfg=None, others=None, version="0.109.2"):
    """Three fort folders side by side; yields the live one's."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home = Path(tmp) / HOME
        for name in ("DF-AI", "DF-AI-B", "DF-AI-F", "DF-AI-old"):
            r = home / name
            for d in ("brain", "lua", "logs"):
                (r / d).mkdir(parents=True)
            (r / "brain" / "expected_bridge.py").write_text(f'EXPECTED_BRIDGE_VERSION = "{version}"\n')
            (r / "lua" / "ai-bridge.lua").write_text(f"BRIDGE_VERSION = '{version}'\n")
            own = GOOD if name == "DF-AI-F" else {"df_launch": "x", "ruler_mode": "live"} if name == "DF-AI-old" else {"df_launch": "x"}
            own = {**own, "pc_token_file": str(home / "purse" / "tokens-today.json")}
            own.update((cfg if name == "DF-AI-F" else others if name == "DF-AI-B" else None) or {})
            (r / "config.json").write_text(json.dumps({k: v for k, v in own.items() if v is not None}), encoding="utf-8")
        yield home / "DF-AI-F"


def sdk(account, seen):
    """A claude_agent_sdk whose handshake says `account` of who pays; a prompt sent to it is written down in `seen`."""
    m = ModuleType("claude_agent_sdk")

    class ClaudeSDKClient:
        def __init__(self, options):
            assert options.tools == [] and options.setting_sources == []

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        async def get_server_info(self):
            return {"account": account}

        async def query(self, prompt):
            seen.append(prompt)
    m.ClaudeSDKClient, m.ClaudeAgentOptions = ClaudeSDKClient, lambda **kw: SimpleNamespace(**kw)
    m.query = lambda prompt, options: seen.append(prompt)
    return m


STATUS = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "subscriptionType": "max"}


def check(root, why="", status=None, ends_h=26.0, now=None, **kw):
    now = time.time() if now is None else now
    st = {**STATUS, "loginExpiresAt": datetime.fromtimestamp(now + ends_h * 3600, timezone.utc).isoformat().replace("+00:00", "Z"),
          **(status or {})}
    with patch.object(N, "signed_in", lambda: why), patch.object(N, "auth_status", lambda: st):
        go, lines = N.before(root, now=now, **kw)
    return go, "\n".join(lines)


@test("before: the advised fort gets GO, and nothing is written")
def _():
    with forts() as root:
        was = sorted(p for p in root.parent.rglob("*"))
        go, text = check(root, want="0.109.2")
        assert go and text.endswith("GO") and "MISSING" not in text, text
        assert "models: opus for the founding, sonnet for each council" in text, text
        assert "135,000 of 135,000" in text and "0.109.2 in 3 folder(s)" in text and "the other 2 fort(s): no ruler" in text, text
        assert was == sorted(p for p in root.parent.rglob("*"))


@test("before: each thing missing is named, and only GO without any")
def _():
    for own, others, words in (
            ({"ruler_mode": "off"}, None, '"ruler_mode": "live"'), ({"ruler_mode": None}, None, '"ruler_mode": "live"'),
            ({"ruler_on": False}, None, "ruler_on"), ({"strategist_backend": "api"}, None, '"strategist_backend": "subscription"'),
            ({"pc_token_cap": 0}, None, '"pc_token_cap": 150000'), ({"pc_token_cap": None}, None, '"pc_token_cap": 150000'),
            ({"pc_token_cap": 250000}, None, '"pc_token_cap": 150000'), ({"ruler_works_rows": None}, None, '"ruler_works_rows": 0'),
            ({"ruler_model_council": "gpt-9"}, None, 'ruler_model_council": "gpt-9"'), ({"ruler_model_founding": ""}, None, "no model's name"),
            ({"ruler_day_share": 1}, None, "ruler_day_share"), ({"switches_off": ["ruler_place_on"]}, None, "ruler_place_on"),
            (None, {"ruler_mode": "live"}, 'DF-AI-B: "ruler_mode" is "live"'), (None, {"ruler_mode": "scripted"}, 'is "scripted"')):
        with forts(own, others) as root:
            go, text = check(root)
            assert not go and "NOT YET: 1 thing(s)" in text and words in text.split("MISSING")[1], (own, others, text)
    with forts() as root:
        assert not check(root, want="0.110.0")[0]
        (root.parent / "DF-AI" / "lua" / "ai-bridge.lua").write_text("BRIDGE_VERSION = '0.109.1'\n")
        go, text = check(root)
        assert not go and "DF-AI 0.109.2 with 0.109.1 on the game's side" in text, text


@test("before: a config.json the overseer could not read is no config (Notepad's BOM, a lost comma)")
def _():
    for raw, words in ((b"\xef\xbb\xbf" + json.dumps(GOOD).encode(), "BOM"), (b'{"ruler_mode": "live" "x": 1}', "comma")):
        for name in ("DF-AI-F", "DF-AI-B"):
            with forts() as root:
                path = root.parent / name / "config.json"
                path.write_bytes(raw)
                assert dfhack.read_config(path) == {}
                go, text = check(root)
                assert not go and f"{name}: config.json" in text and words in text, text


@test("before: a keeper that runs already, a purse that rests or is spent, and a night over midnight")
def _():
    now = datetime.now().replace(hour=22, minute=0, second=0, microsecond=0).timestamp()
    with forts() as root:
        (root / "logs" / "heartbeat").write_text("x")
        os.utime(root / "logs" / "heartbeat", (now - 5, now - 5))
        assert "keeper is running" in check(root, now=now)[1]
        os.utime(root / "logs" / "heartbeat", (now - 900, now - 900))
        go, text = check(root, now=now)
        assert go and "at most 135,000 tokens in any 20 hours" in text, text      # (0.111; two days' worth before)
        purse = root.parent / "purse"
        t = ruler_purse.ask(purse, "DF-AI-F", "council", 4000, now, GOOD)["ticket"]
        ruler_purse.done(purse, t, 120_000, now, "limit")
        was = (purse / "ruler-purse.json").read_bytes()
        go, text = check(root, now=now + 60)
        assert not go and "rests until" in text and "only 15,000 tokens left today" in text, text
        assert was == (purse / "ruler-purse.json").read_bytes()
        (purse / "tokens-today.json").write_text(json.dumps({"day": datetime.fromtimestamp(now).date().isoformat(), "used": 129_000,
                                                             "forts": {"DF-AI": 9_000, "ruler:DF-AI-F": 120_000}}))
        assert "only 6,000 tokens left" in check(root, now=now + 60)[1]


@test("before: the sign-in's end: past stops it, inside the night is told and not known to renew; no name or address shown")
def _():
    with forts() as root:
        go, text = check(root, ends_h=5, status={"email": "x@example.com", "orgId": "abc-org"})
        assert go and "BEFORE the night is over" in text and "not known" in text and "example.com" not in text and "abc-org" not in text, text
        assert not check(root, ends_h=-1)[0]
        assert "good until" in check(root, ends_h=26)[1]
        go, text = check(root, status={"loginExpiresAt": None})
        assert go and "does not say when" in text
        assert not check(root, status={"authMethod": "console"})[0] and not check(root, status={"loggedIn": False})[0]
        go, text = check(root, why=ruler_call.PAID_KEY)
        assert not go and "bill an API key" in text and text.count("MISSING") == 1, text


@test("before: who pays is asked as each call asks it, and nothing is sent to a model")
def _():
    for account, told in (({"subscriptionType": "Claude Max", "apiProvider": "firstParty"}, ""), ({"apiProvider": "bedrock"}, ruler_call.PAID_KEY), (None, ruler_call.PAID_KEY),
                          ({"tokenSource": "none", "apiProvider": "firstParty"}, "not signed in")):
        with patch.dict(sys.modules, {"claude_agent_sdk": sdk(account, seen := [])}):
            assert N.signed_in() == told and not seen, (account, seen)
    with patch.dict(sys.modules, {"claude_agent_sdk": None}):
        assert N.signed_in() == "backend unavailable"


@test("before: `claude auth status` from a program in a path with spaces; only the harmless fields are kept, no key reaches it")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "Program Files"
        d.mkdir()
        body = {**STATUS, "email": "x@example.com", "orgId": "abc", "loginExpiresAt": "2026-12-26T02:03:32.756Z"}
        (d / "say.py").write_text("import json, os\nd = " + repr(body) + "\nd['subscriptionType'] = os.environ.get('ANTHROPIC_API_KEY', 'max')\nprint(json.dumps(d))\n")
        if os.name == "nt":
            exe = d / "claude.cmd"
            exe.write_text(f'@"{sys.executable}" "{d / "say.py"}" %*\n')
        else:
            exe = d / "claude"
            exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{d / "say.py"}" "$@"\n')
            exe.chmod(0o755)
        with patch("shutil.which", lambda _n: str(exe)), patch.dict(os.environ, {"ANTHROPIC_API_KEY": "SECRET"}):
            got = N.auth_status()
        assert got == {**STATUS, "loginExpiresAt": "2026-12-26T02:03:32.756Z"}, got
    with patch("shutil.which", lambda _n: None):
        assert N.auth_status() is None


# --- after ----------------------------------------------------------------------------------------

def play(home, reply, days, mode="live", refuse=(), extra=None, back=None, usable=True, shows=True):
    """World's fort under the real loop in a fort folder, every line written by its own writer. Returns the logs folder."""
    root = home / HOME / "DF-AI-C"
    logs, fort = root / "logs", root / "logs" / "forts" / "k-1"
    fort.mkdir(parents=True)
    purse_ = home / HOME / "purse"
    (root / "config.json").write_text(json.dumps({**GOOD, "ruler_mode": mode, "pc_token_file": str(purse_ / "tokens-today.json")}))
    model = Model(reply)
    w = World(broken=refuse).install()
    w.shows = shows
    live(w, model, purse_, ruler_council_days=20, ruler_min_age_days=5)
    w.cfg["ruler_mode"] = mode
    ov = SimpleNamespace(LAST_FORT={"key": "k#1", "acting": True}, fort_key=lambda _s: "k#1", say=lambda *_a: None,
                         JOURNAL=fort / "journal.jsonl", STOP_FILE=home / "STOP")

    lines, append, saved = [], memstore.append_journal, None

    def write(path, entry):
        """Both logs' own writer, a second a line (a real cycle takes 12 s; this fort plays a night in one)."""
        lines.append(path)
        noon = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        append(path, {**entry, "time": (noon + timedelta(seconds=len(lines))).isoformat(timespec="seconds")})
    try:
        with patch.object(overseer_cycle, "_ov", ov), patch.object(L, "_card_path", lambda: logs / ruler_card.FILE), \
                patch.object(dfhack, "read_config", lambda path=None: json.loads((root / "config.json").read_text())), \
                patch.object(memstore, "fort_dir", lambda _k: fort), patch.object(memstore, "append_journal", write):
            for i in range(days):
                if back and i == back[0] - back[1]:
                    saved = copy.deepcopy(w.memory)
                if back and i == back[0]:                     # that older save is loaded: its memory too, the call under way is not
                    w.now, w.memory = w.now - back[1] * DAY, saved
                date = ov.LAST_FORT["date"] = w.state()["date"]
                L.LIVE["again_at"] = 0.0
                n = len(w.log)
                _notes, ps = w.day()
                settle()
                for _t, line in w.log[n:]:
                    memstore.append_journal(ov.JOURNAL, {"fort": "k#1", "date": date, **line})
                for p in ps:                                   # (as overseer_cycle writes a decision)
                    ok = p.action.get("kind") not in w.broken
                    memstore.append_journal(ov.JOURNAL, {
                        "kind": "decision", "fort": "k#1", "date": date, "rule": p.rule, "reason": p.reason, "action": p.action,
                        "mode": "autopilot", "result": {"ok": ok, **({} if ok else {"error": "the ruler's building waits: a danger is about"})}})
                for line in (extra or {}).get(i, ()):
                    line = {"fort": "k#1", **line}
                    if "event" in line:                        # (an event line carries its own tick)
                        line["event"] = {"year": date["year"], "tick": date["tick"], **line["event"]}
                    else:
                        line["date"] = date
                    memstore.append_journal(ov.JOURNAL, line)
            memstore.save("k#1", w.memory, TokenBank())
            end = time.monotonic() + 10
            while L._CARD["thread"] is not None and time.monotonic() < end:
                time.sleep(0.01)
    finally:
        unlive()
    return logs, w, model


def agenda(kind, message):
    if kind == "founding":
        return json.dumps(CHARTER)
    menu = [json.loads(x) for x in message.split("\nMENU\n")[1].split("\nNOT NOW")[0].splitlines() if x.startswith("{")]
    return json.dumps({"agenda": [{"row": menu[0]["id"], "name": "Bell Hall", "why": "Asked for.", "params": {}}], "stance": None,
                       "decrees": [{"id": f"room:{250}", "param": "Urist"}], "close": [], "line": "Ring.", "wish": ""})


def no(rule, kind, why, ok=False):
    return {"kind": "decision", "rule": rule, "reason": "r", "action": {"type": kind}, "mode": "autopilot",
            "result": {"ok": ok, **({} if ok else {"error": why})}}


@test("after: a live night: calls, tokens by the purse, a lease kept by its own work, a decree, a death, a refused survival step")
def _():
    dead = {"kind": "event", "event": {"kind": "death", "own_civ": True, "animal": False, "unit_id": 7, "name": "Urist Oak, Miner",
                                       "cause": "THIRST"}}
    calf = {"kind": "event", "event": {**dead["event"], "animal": True, "name": "Calf (tame)", "unit_id": 8}}
    extra = {30: [dead, calf, no("drink", "work_order", "no barrel"), no("gate_lever", "pull_lever", "stuck"), no("mission", "mission_send", "x")],
             32: [no("gate_lever", "pull_lever", "", ok=True)]}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        logs, w, model = play(Path(tmp), agenda, 70, extra=extra)
        text = "\n".join(N.after(logs))
        n = len(model.asked)
        assert n >= 2 and w.book["ledger"], text
        assert f"{n} call(s) made, {n} answered: 1 founding (3,500 tokens), {n - 1} council" in text, text
        assert f"{n * 3500:,} of 135,000 tokens" in text and f"{n} call(s) (DF-AI-C" in text and "OVER THE CAP" not in text, text
        assert "Bell Hall (" in text and "kept: 2 " in text and "step(s) of the ruler's own taken by the game" in text, text
        assert "(1 by its own work, 0 by the everyday" in text, text
        assert "A room for Urist: Urist" in text and "): carried out" in text and "NOT CARRIED" not in text, text
        assert "THE DEAD: 1" in text and "Urist Oak, Miner: thirst inside, thirst (a lease was open)" in text and "Calf" not in text, text
        assert "- drink (work_order), 1 time(s): no barrel" in text and "gate_lever" not in text and "mission" not in text, text
        assert len(text.splitlines()) < 75
        assert "Models: opus answered 1 founding call(s), sonnet answered" in text, text
        assert f"- NO  6 councils answered: {n - 1}" in text and f"- YES 9 answers of 10 could be used: {n} of {n}" in text, text
        assert "- NO  2 works finished by his own steps: 1" in text and "- YES the tokens stayed under the cap" in text, text
        assert "- NO  no step for survival or defence refused while he had a work open: 1 kind(s)" in text, text
        assert "None ended a work. Watched for: " in text and "food_low (food runs low)" in text and "deaths (too many" in text, text
        if "--show" in sys.argv:
            print(text)


@test("after: which signs stopped his works, by their codes; the check of the models asks nobody without its second word")
def _():
    text = "\n".join(N._stops([{"result": "stopped", "why": "food_low"}, {"result": "danger", "why": "deaths"}, {"result": "danger", "why": "suspended too long"},
                               {"result": "met", "why": "target held"}], [{"event": "suspended"}]))
    assert "- food_low: food runs low: ended 1" in text and "- deaths: too many" in text and "- suspended too long: held back" in text, text
    assert "Not once: clothes_low" in text and "held a work back 1 time(s)" in text, text
    import check_ai
    asked, out = [], io.StringIO()
    fake = lambda r: asked.append(r["model"]) or {"error": None, "text": "ok", "used": 5}      # noqa: E731
    # (0.117: the test's own calls go through the purse: one of its own here)
    with tempfile.TemporaryDirectory() as tmp, patch.object(tokens, "DAY_FILE", Path(tmp) / "tokens-today.json"), \
            patch.object(ruler_call, "_subscription", fake), patch.object(dfhack, "read_config", lambda *_a: {"ruler_model_council": "haiku"}), \
            patch.object(check_ai, "get_backend", lambda: asked.append("backend")), contextlib.redirect_stdout(out):
        with patch.object(sys, "argv", ["check_ai.py", "--ruler"]):
            assert check_ai.main() == 2 and not asked
        with patch.object(sys, "argv", ["check_ai.py", "--ruler", "--spend-tokens"]):
            assert check_ai.main() == 0 and asked == ["opus", "haiku"]
    assert "founding: opus" in out.getvalue() and "no token spent" in out.getvalue()


@test("one command, evening and morning: the check alone before the first night, the page and then the check after one")
def _():
    def run(root):
        out = io.StringIO()
        with patch.object(N, "signed_in", lambda: ""), patch.object(N, "auth_status", lambda: STATUS), contextlib.redirect_stdout(out):
            return N.main(["--fort", str(root)]), out.getvalue()
    with forts() as root:
        code, text = run(root)
        assert code == 0 and text.startswith("Before the night") and "The ruler's night" not in text, text
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        logs, _w, _m = play(Path(tmp), agenda, 25)
        text = run(logs.parent)[1]
        assert text.startswith("The ruler's night") and "Before the night" in text, text


@test("after: a decree's end in the game's own terms: shown, lost, refused, not to be read, the same id a second time")
def _():
    def at(day, **r):
        return {"date": {"year": 250, "tick": day * DAY, "day": day, "month": "Slate"}, **r}
    log = [at(1, event="council", orders=["Name it: Old", "A room: bedroom", "Slabs"], decrees=[["name_hall:7", "Old"], ["room:3", "bedroom"],
                                                                                            ["slab:raise", 2]]),
           at(4, event="decree", id="name_hall:7", what="Old", result="seen"),
           at(5, event="decree", id="room:3", what="bedroom", result="refused", why="already has one"),
           at(20, event="council", orders=["Name it: New", "A room: tomb"], decrees=[["name_hall:7", "New"], ["room:4", "tomb"]]),
           at(30, event="decree", id="slab:raise", what=2, result="unread"),
           at(50, event="decree", id="name_hall:7", what="New", result="lost")]
    got = [x.partition("): ")[2] for x in N._decrees(log, [], {"decrees": [{"id": "room:4", "what": "tomb", "seen": None}]})]
    assert got[0] == "carried out" and got[1] == "REFUSED by the game: already has one" and "no report can show" in got[2], got
    assert got[3].startswith("NOT CARRIED OUT") and got[4] == "not seen carried out", got
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        logs, _w, _m = play(Path(tmp), agenda, 40, shows=False)
        text = "\n".join(N.after(logs))
        assert "NOT CARRIED OUT" not in text and "no report can show whether it was done" in text, text


@test("after: calls that failed or never left say why; a night without one answer says so")
def _():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        logs, _w, model = play(Path(tmp), lambda k, m: {"text": "", "used": 0, "error": "not signed in", "limit": False}, 6)
        text = "\n".join(N.after(logs))
        assert model.asked and "0 call(s) made, 0 answered" in text and "NO ANSWER OF THE AI CAME" in text, text
        assert "held back before anything was sent: Claude on this PC is not signed in" in text, text
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        logs, _w, model = play(Path(tmp), lambda k, m: {"text": "", "used": 0, "error": "timeout", "limit": False}, 6)
        text = "\n".join(N.after(logs))
        told = int(text.split(" call(s) made, 0 answered")[0].split()[-1])       # (the last one may still be out)
        assert 0 <= len(model.asked) - told <= 1 and told and "failed: the AI did not answer in time" in text, text
        assert "charged their estimate" in text, text
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        logs, _w, _m = play(Path(tmp), lambda k, m: agenda(k, m) if k == "founding" else "garbage", 12)
        assert "answer(s) could not be used" in "\n".join(N.after(logs))


@test("after: a scripted run costs nothing; leases whose every step the game refused are shouted")
def _():
    from ruler_fake import KINDS
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        logs, w, model = play(Path(tmp), agenda, 60, mode="scripted", refuse=set(KINDS))
        text = "\n".join(N.after(logs))
        assert not model.asked and "never asked" in text and "NOTHING IT CHOSE WAS EVER BEGUN" in text, text
        assert "refused (" in text and "a danger is about" in text and "Purse" not in text, text


@test("after: an older save undoes the leases begun since; the calls stay counted")
def _():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        logs, w, model = play(Path(tmp), agenda, 60, back=(40, 39))
        text = "\n".join(N.after(logs))
        # (a call that was out at the reload has no line: then the report says so itself)
        made, lost = (int(text.split(x)[0].split()[-1]) if x in text else 0 for x in (" call(s) made", " MORE CALL(S) PAID FOR"))
        assert "UNDONE" in text and made + lost == len(model.asked), (len(model.asked), text)
        # a call whose answer came to a save that never asked: ruler_loop._harvest drops it without a word, the purse has it
        purse_, now = logs.parent.parent / "purse", time.time()
        ruler_purse.done(purse_, ruler_purse.ask(purse_, "DF-AI-C", "council", 4000, now, GOOD)["ticket"], 3500, now, "ok")
        text = "\n".join(N.after(logs))
        assert f"{lost + 1} MORE CALL(S) PAID FOR" in text and f"{made} call(s) made" in text, text
    # the older save still waits for a call that was answered before it was loaded: told as dropped, no second call
    twice = [{"event": "answer", "of": "founding", "tokens": 9}, {"event": "dropped", "why": "the call was lost at a restart"}]
    assert N._calls(twice, True, {})[0].startswith("1 call(s) made, 1 answered") and "1 given up" in N._calls(twice, True, {})[1]
    a = {"time": "2026-12-24T20:00:00", "date": {"year": 250, "tick": 0}, "event": "opened", "lease": {"id": 1}}
    b = {"time": "2026-12-24T21:00:00", "date": {"year": 250, "tick": 50 * DAY}, "event": "closed", "row": {"id": 1}}
    c = {"time": "2026-12-24T21:10:00", "date": {"year": 250, "tick": 20 * DAY}, "event": "check"}
    assert [bool(x["close"]) for x in N.leases([a, b, c, b])] == [True] and N.leases([a, b, c])[0]["close"] is None


@test("the command itself, from a folder with spaces: exit 0 and 1, no logs at all is told")
def _():
    with forts() as root:
        for argv, code in ((["before", "--fort", str(root)], 0), (["before", "--fort", str(root), "--want", "9"], 1), (["after", "--fort", str(root)], 0)):
            with patch.object(N, "signed_in", lambda: ""), patch.object(N, "auth_status", lambda: None), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                assert N.main(argv) == code, out.getvalue()
        assert "No fort's journal" in out.getvalue()
    import subprocess
    got = subprocess.run([sys.executable, str(ROOT / "brain" / "ruler_night.py"), "after", "--logs", tempfile.gettempdir()],
                         capture_output=True, text=True, timeout=60)
    assert got.returncode == 0 and "No fort's journal" in got.stdout, got


if __name__ == "__main__":
    finish()
