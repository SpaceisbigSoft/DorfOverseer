"""The ruler's dress rehearsal (0.109.2): no paid door, the owner's caps and his "off" hold at once, a founding's model
that fails doesn't silence the councils, and he is told why there is no answer, what is chosen and how the work stands.

    python tests/test_1092_rulerrev.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from harness import test, finish
from ruler_fake import CHARTER, DAY, Model, World, live, settle, unlive
import backends
import dfhack
import ruler_ask
import ruler_call
import ruler_card as C
import ruler_loop as L
import ruler_purse


class SystemMessage:
    def __init__(self, source=None, **data):
        self.subtype, self.data = "init", {**data, **({} if source is None else {"apiKeySource": source})}


class ResultMessage:
    is_error, result, usage = False, "hello", {"input_tokens": 10, "output_tokens": 5}


PLAN = {"subscriptionType": "Claude Max", "apiProvider": "firstParty"}


def sdk(messages, seen, account=PLAN):
    """A claude_agent_sdk that answers with these messages; `account`: what its handshake says of who pays."""
    m = ModuleType("claude_agent_sdk")

    class ClaudeSDKClient:
        def __init__(self, options):
            self.tools = options.tools

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        async def get_server_info(self):
            return {"account": account} if account is not None else {}
    m.ClaudeSDKClient = ClaudeSDKClient

    async def query(prompt, options):
        for x in messages:
            seen.append(type(x).__name__)
            yield x
    m.query, m.ResultMessage = query, ResultMessage
    m.ClaudeAgentOptions = lambda **kw: SimpleNamespace(**kw)
    return m


def reply(kind, message):
    if kind == "founding":
        return json.dumps(CHARTER)
    menu = [json.loads(x) for x in message.split("\nMENU\n")[1].split("\nNOT NOW")[0].splitlines() if x.startswith("{")]
    return json.dumps({"agenda": [{"row": r["id"], "name": "Bell Hall", "why": "It is asked for.", "params": {}} for r in menu[:1]],
                       "stance": None, "decrees": [], "close": [], "line": "Ring them.", "wish": ""})


@test("money: every name that opens a paid door is kept from the child; the subscription's own sign-in stays")
def _():
    paid = ["ANTHROPIC_API_KEY", "anthropic_auth_token", "ANTHROPIC_BASE_URL", "ANTHROPIC_CUSTOM_HEADERS", "AUTH_TOKEN",
            "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY", "CLAUDE_CODE_API_KEY_FILE_DESCRIPTOR"]
    keep = ["CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR", "PATH_X", "DFAI_LOG_DIR"]
    with patch.dict(os.environ, {k: "x" for k in paid + keep}):
        got = ruler_call._env()
        assert not [k for k in paid if k in got] and all(k in got for k in keep), sorted(got)
        with patch.dict(sys.modules, {"claude_agent_sdk": sdk([], [])}):
            backends.SubscriptionBackend({})
        assert not [k for k in paid if k in os.environ] and os.environ["CLAUDE_CODE_OAUTH_TOKEN"] == "x"


@test("money: a Console sign-in or a key helper (no key in the environment) drops the call before the answer; a claude.ai one goes on")
def _():
    for source, fine in (("none", True), (None, True), ("/login managed key", False), ("apiKeyHelper", False),
                         ("ANTHROPIC_API_KEY", False), ("something new", False)):
        seen = []
        with patch.dict(sys.modules, {"claude_agent_sdk": sdk([SystemMessage(source), ResultMessage()], seen)}):
            got = ruler_call._subscription({"model": "sonnet", "front": "f", "message": "m", "look": False})
        if fine:
            assert got["error"] is None and got["text"] == "hello" and got["used"] == 15, (source, got)
        else:
            assert got["error"] == ruler_call.PAID_KEY and got["text"] == "" and seen == ["SystemMessage"], (source, got, seen)
    assert L.AGAIN_S[ruler_call.PAID_KEY] >= 86400 and "/login" in C.trouble_words(ruler_call.PAID_KEY)


@test("money: who pays is asked before the prompt is sent, and only a claude.ai plan goes on; an answer of another form stops it too")
def _():
    oauth = {"tokenSource": "CLAUDE_CODE_OAUTH_TOKEN", "apiProvider": "firstParty"}
    for account, told in (      # (the first seven: what Claude Code 2.1.345 really answered, 24 Dec, to made-up sign-ins)
            (PLAN, None), (oauth, None),
            ({"tokenSource": "none", "apiKeySource": "/login managed key", "apiProvider": "firstParty"}, ruler_call.PAID_KEY),
            ({"tokenSource": "none", "apiKeySource": "ANTHROPIC_API_KEY", "apiProvider": "firstParty"}, ruler_call.PAID_KEY),
            ({**PLAN, "subscriptionType": "Claude API"}, ruler_call.PAID_KEY),
            ({"apiProvider": "bedrock"}, ruler_call.PAID_KEY),
            ({"tokenSource": "none", "apiProvider": "firstParty"}, "not signed in"),
            ({**PLAN, "apiKeySource": "/login managed key"}, ruler_call.PAID_KEY),
            ({"tokenSource": "apiKeyHelper"}, ruler_call.PAID_KEY), ({"payer": "someone"}, ruler_call.PAID_KEY),
            ({}, ruler_call.PAID_KEY), (None, ruler_call.PAID_KEY)):
        seen = []
        with patch.dict(sys.modules, {"claude_agent_sdk": sdk([ResultMessage()], seen, account)}):
            got = ruler_call._subscription({"model": "sonnet", "front": "f", "message": "m", "look": False})
        assert got["error"] == told and seen == ([] if told else ["ResultMessage"]), (account, got, seen)
    old = sdk([ResultMessage()], seen := [])
    del old.ClaudeSDKClient
    with patch.dict(sys.modules, {"claude_agent_sdk": old}):
        assert ruler_call._subscription({"model": "sonnet", "front": "f", "message": "m", "look": False})["error"] == "backend unavailable" and not seen
    assert {ruler_call.PAID_KEY, "not signed in"} <= ruler_ask.UNSENT        # nothing was sent: the day's budget is given back


@test("money: extra usage in the form the program gives it now (overageInUse) drops the answer")
def _():
    class RateLimitEvent:
        rate_limit_info = SimpleNamespace(status="allowed", rate_limit_type="five_hour", overage_status=None,
                                          raw={"status": "allowed", "isUsingOverage": False, "overageInUse": True})
    assert backends._overage_event(RateLimitEvent())
    RateLimitEvent.rate_limit_info.raw["overageInUse"] = False
    assert not backends._overage_event(RateLimitEvent())


@test("a charter never promises what the settings keep off the menu: the hospital, the great works at 0 rows")
def _():
    import ruler_catalog
    import ruler_works
    from planner_core import PLANNER_CONFIG as base
    assert "stores" not in ruler_catalog.offered_kinds(base) and "mist" in ruler_catalog.offered_kinds(base)
    assert ruler_catalog.offered_kinds({**base, "ruler_stores_on": True, "ruler_arms_on": True, "ruler_trial_works_on": True}) == list(ruler_catalog.ROW_KINDS)
    few = {**base, "ruler_works_rows": 0}
    assert not ({"stores", *ruler_works.KINDS} - set(ruler_works.PROVEN)) & set(ruler_catalog.offered_kinds(few))
    assert L._facts(ruler_catalog, {}, few, [])["row_kinds"] == ruler_catalog.offered_kinds(few)
    w = World().install()                      # the free chooser's own charter, drawn from a list that still has them
    sys.modules["ruler_catalog"].offered_kinds = ruler_catalog.offered_kinds
    w.cfg["ruler_charter"] = "The Hidden"
    try:
        w.day()
        assert w.book["charter"]["plan"] == ["bedrooms", "library"], w.book["charter"]
        assert "hospital" not in C._charter_words(w.book["charter"])
    finally:
        L.reset()
        sys.modules.pop("ruler_catalog", None)


@test("a shop of the menu is named as on the menu once its lease has ended")
def _():
    import ruler_catalog
    assert set(C.SHOPS) == set(ruler_catalog.CRAFTS)
    for shop, (title, _needs) in ruler_catalog.CRAFTS.items():
        assert C.work_of(f"craft:{shop}").casefold() == title.casefold(), shop


@test("a failure is told in words of our own: never the service's text, which may hold a key")
def _():
    for text, told in (("Invalid login sk-ant-api03-SECRET", "not signed in"), ("model opus is not available", "the model was refused"),
                       ("529 overloaded sk-ant-SECRET", "the service is overloaded"), ("sk-ant-SECRET", "backend failed")):
        class Bad:
            def __init__(self, _cfg):
                pass

            def ask(self, *_a):
                e = RuntimeError(text)
                e.unsent = True             # (0.117: asked who pays before the page went)
                raise e
        with patch.object(backends, "SubscriptionBackend", Bad):
            got = ruler_call._subscription({"model": "opus", "front": "f", "message": "m", "look": False})
        assert got["error"] == told and "SECRET" not in json.dumps(got), got
    assert ruler_call._kind_of(asyncio.TimeoutError()) == "timeout"


@test("the panel's real-day cap holds the ruler too: the smaller one; 0 on the panel leaves the PC's")
def _():
    with patch.object(dfhack, "read_config", lambda path=None: {"pc_token_cap": 100_000}):
        assert ruler_ask.purse_cfg({"ruler_panel_cap": 20_000})["pc_token_cap"] == 20_000
        assert ruler_ask.purse_cfg({"ruler_panel_cap": 0})["pc_token_cap"] == 100_000
        assert ruler_ask.purse_cfg({"ruler_panel_cap": 900_000})["pc_token_cap"] == 100_000
    with tempfile.TemporaryDirectory() as tmp:
        model = Model(reply)
        w = live(World().install(), model, tmp)
        state = w.state
        w.state = lambda: {**state(), "settings": {"mode": "autopilot", "real_day_token_cap": 1000}}
        try:
            for _ in range(4):
                w.day()
                settle()
            assert not model.asked and L.LIVE["trouble"] == "daily budget", (model.asked, L.LIVE["trouble"])
        finally:
            unlive()


@test('"ruler_mode": "off" written into config.json stops the calls at once, before any restart')
def _():
    with tempfile.TemporaryDirectory() as tmp:
        model = Model(reply)
        w = live(World().install(), model, tmp)
        try:
            with patch.object(dfhack, "read_config", lambda path=None: {"ruler_mode": "off"}):
                for _ in range(4):
                    w.day()
                    settle()
            assert not model.asked and ruler_purse.today(tmp, time.time())["used"] == 0
            L.LIVE["again_at"] = 0.0
            for _ in range(3):
                w.day()
                settle()
            assert model.asked
        finally:
            unlive()


@test("a founding the plan's big model fails goes to the council's model next, so the councils begin")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        w = World()

        def answer(kind, message):
            if model.models[-1:] and model.models[-1][1] == "opus":
                return {"text": "", "used": 0, "error": "the model was refused", "limit": False}
            return reply(kind, message)

        class Late(Model):
            def start(self, kind, front, message, name, cfg, command=None):
                self.models.append((kind, name))
                self.models.append((kind, name))      # (reply looks at the last)
                t = super().start(kind, front, message, name, cfg, command)
                return t
        model = Late(answer)
        live(w.install(), model, tmp)
        try:
            for _ in range(12):
                w.day()
                settle()
                L.LIVE["again_at"] = 0.0
            kinds = list(dict.fromkeys(model.models))
            assert kinds == [("founding", "opus"), ("founding", "sonnet"), ("council", "sonnet")], kinds
            assert w.book["charter"]["obsession"] == "bells" and L.LIVE["trouble"] == ""
        finally:
            unlive()


@test("the owner is told: the founding, the council with its reasons, a decree, and why no answer came; the work as it stands")
def _():
    founded = C.said({"event": "founded", "by": "live", "charter": CHARTER})
    assert "outlast the mountain" in founded and "no wood furniture" in founded and "bells" in founded, founded
    assert C.said({"event": "founded", "by": "script", "charter": CHARTER}) is None
    said = C.said({"event": "council", "by": "live", "next": ["Bell Hall (a temple)", "Long Table (a large dining hall)"],
                   "orders": ["Name the second tavern: Good Beer"], "line": "Ring them."})
    assert said == ("The ruler's council, next: Bell Hall (a temple), then Long Table (a large dining hall). "
                    'The ruler decrees: Name the second tavern: Good Beer. "Ring them."'), said
    assert C.said({"event": "council", "by": "scripted", "next": ["x"], "orders": [], "line": ""}) is None
    for why in ("stopped", "call in flight", "", None):
        assert C.trouble_words(why) == ""
    assert "midnight" in C.trouble_words("daily budget") and "broke off" in C.trouble_words("worker exited") and "odd (x)" in C.trouble_words("odd (x)")
    lease = {"id": 4, "row": "hall:jail", "name": "Cold Door", "title": "A jail", "why": "w", "start": 2, "last": 2, "target": 4,
             "opened": 0, "deadline": 60 * DAY, "stop_if": [], "state": "open", "did": 1}
    d = C.build({"leases": [lease], "charter": CHARTER, "turns": {"council": 0}}, "live", 5 * DAY, work="being dug, 40 of 90 tiles",
                trouble="rate limit", spent={"used": 4100, "left": 900, "at": "24 Dec"})
    page = C.section(json.loads(json.dumps(d)))
    for x in ("still 2 prison cells, 4 promised", "being dug, 40 of 90 tiles", "No word from the AI:", "limit is reached",
              "outlast the mountain", "Last council 5 days ago", "4,100 tokens used on 24 Dec", "900 left"):
        assert x in page, (x, page)
    assert C.section({"v": 1, "mode": "live", "now": {"name": "Old", "title": "", "last": 1, "target": 2, "days_left": 3}})      # a card of the version before


@test("a limit said once, not again as the wait it starts")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        w = live(World().install(), Model(lambda k, m: {"text": "", "used": 0, "error": "rate limit", "limit": True}), tmp)
        try:
            for _ in range(6):
                w.day()
                settle()
                L.LIVE["again_at"] = 0.0
            assert L.LIVE["trouble"] == "rate limit" and L.LIVE["spent"]["used"] > 0
        finally:
            unlive()


if __name__ == "__main__":
    finish()
